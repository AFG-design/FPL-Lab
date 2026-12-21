"""FL-321: read-only evaluation of saved PitchAPI pre-deadline predicted lineups against xmins v2.

Reads every completed gameweek present in both `raw/live{k}.json` and `history/pred_lineups_gw{k}.json`
and reports:
  1. Fixture and player coverage at each pre-deadline checkpoint (24h, 3h, 1h).
  2. Actual start rate for players listed in a predicted XI vs not listed (overall and by xmins band).
  3. Paired bootstrap 95% CI on start-chance Brier score for blending predicted-XI status with xmins v2.

Usage: python3 tools/pred_lineups_eval.py [--checkpoint 1]
"""
import argparse
import glob
import json
import os
import random
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import fplmodel


def _boot_ci(diffs, n=2000, seed=1):
    rng = random.Random(seed)
    ms = sorted(sum(diffs[rng.randrange(len(diffs))] for _ in diffs) / len(diffs) for _ in range(n))
    return sum(diffs) / len(diffs), ms[int(0.025 * n)], ms[int(0.975 * n) - 1]


def _pick_snap(doc, want_cp=None):
    snaps = doc.get("snapshots") or {}
    if want_cp and want_cp in snaps:
        return want_cp, snaps[want_cp]
    for cp in ("1", "3", "24", "early"):
        if cp in snaps:
            return cp, snaps[cp]
    return None, None


def main(argv=None):
    ap = argparse.ArgumentParser(description="Evaluate saved PitchAPI predicted lineups vs xmins v2")
    ap.add_argument("--checkpoint", help="specific checkpoint key to evaluate (1, 3, 24); default: tightest saved")
    args = ap.parse_args(argv)

    raw_dir = os.path.join(ROOT, "raw")
    boot = json.load(open(os.path.join(raw_dir, "bootstrap.json")))
    fixtures = json.load(open(os.path.join(raw_dir, "fixtures.json")))
    cur = max(e["id"] for e in boot["events"] if e["finished"])
    live = {g: json.load(open(os.path.join(raw_dir, f"live{g}.json"))) for g in range(1, cur + 1)}
    priors = json.load(open(os.path.join(ROOT, "priors.json")))
    slog = json.load(open(os.path.join(ROOT, "history", "status.json")))
    ctx = fplmodel.prepare(boot, fixtures, live, priors=priors, status_log=slog)

    files = {}
    for p in sorted(glob.glob(os.path.join(ROOT, "history", "pred_lineups_gw*.json"))):
        m = re.search(r"pred_lineups_gw(\d+)\.json$", p)
        if m and int(m.group(1)) <= cur:
            files[int(m.group(1))] = p
    if not files:
        sys.exit("No completed gameweeks with history/pred_lineups_gw*.json found yet.")

    rows = []  # (gw, pid, pred_ps, in_pred_xi, actual_start)
    for k, path in sorted(files.items()):
        doc = json.load(open(path))
        cp, snap = _pick_snap(doc, args.checkpoint)
        if not snap:
            continue
        covered_teams = set()
        pred_starters = set()
        for fx in (snap.get("fixtures") or {}).values():
            for side, tid in (("home", fx["team_h"]), ("away", fx["team_a"])):
                st = (fx.get(side) or {}).get("starters") or []
                if st:
                    covered_teams.add(tid)
                    for p in st:
                        if p.get("fpl_id") is not None:
                            pred_starters.add(int(p["fpl_id"]))
        print(f"GW{k} (cp={cp}h, {snap.get('hours_to_deadline')}h before deadline): "
              f"{snap.get('fixtures_with_lineups')}/{snap.get('fixtures_total')} fixtures covered "
              f"({len(covered_teams)} teams, {len(pred_starters)} matched starters)")
        if not covered_teams:
            continue
        res = fplmodel.project(ctx, k, horizon=1, params={"use_flags": False})["players"]
        for pid, r in res.items():
            e = ctx["elements"][pid]
            if e["team"] not in covered_teams:
                continue
            if sum(ctx["pstats"].get(pid, {}).get(g, {}).get("minutes", 0) for g in range(max(1, k - 3), k)) == 0:
                continue
            s = ctx["pstats"].get(pid, {}).get(k, {})
            st = 1.0 if s.get("starts", 0) > 0 else 0.0
            rows.append((k, pid, float(r["ps_next"]), 1.0 if pid in pred_starters else 0.0, st))

    if not rows:
        sys.exit("No covered pool player-weeks to evaluate yet.")

    in_xi = [r for r in rows if r[3] == 1.0]
    out_xi = [r for r in rows if r[3] == 0.0]
    print(f"\nPool rows on covered clubs (n={len(rows)}):")
    print(f"  In predicted XI  (n={len(in_xi):4d}): actual_start={sum(r[4] for r in in_xi)/max(1,len(in_xi)):.1%}  "
          f"xmins_avg={sum(r[2] for r in in_xi)/max(1,len(in_xi)):.1%}")
    print(f"  Not in pred XI   (n={len(out_xi):4d}): actual_start={sum(r[4] for r in out_xi)/max(1,len(out_xi)):.1%}  "
          f"xmins_avg={sum(r[2] for r in out_xi)/max(1,len(out_xi)):.1%}")

    base_brier = [(r[2] - r[4]) ** 2 for r in rows]
    print(f"\nStart-chance Brier (base={sum(base_brier)/len(base_brier):.5f}, negative = better):")
    for w in (0.10, 0.20, 0.30, 0.50):
        cand = [((1 - w) * r[2] + w * r[3] - r[4]) ** 2 for r in rows]
        mu, lo, hi = _boot_ci([c - b for c, b in zip(cand, base_brier)])
        print(f"  w={w:.2f}: ΔBrier={mu:+.5f} [{lo:+.5f}, {hi:+.5f}]")


if __name__ == "__main__":
    main()
