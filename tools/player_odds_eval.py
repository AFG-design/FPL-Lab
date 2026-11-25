"""FL-021: read-only evaluation of collected player odds (history/player_odds_gw*.json) against model projections.

Evaluates:
  1. Anytime scorer odds (p_score -> -ln(1 - p_score) * xmin/90, raw and mean-de-vigged) vs model goals (Poisson dev.)
  2. 1+ assist odds (p_assist_raw -> -ln(1 - p_assist_raw) * xmin/90, raw and mean-de-vigged) vs model assists
  3. Bookmaker listing / books count vs actual start rate and model pred_ps

Uses only completed gameweeks present in both raw/live{k}.json and history/player_odds_gw{k}.json.
"""
import glob
import json
import math
import os
import random
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import fplmodel


def _pois_dev(lam, y):
    lam = max(1e-9, lam)
    return 2.0 * (lam - y + (y * math.log(y / lam) if y > 0 else 0.0))


def _boot_ci(diffs, n=2000, seed=1):
    rng = random.Random(seed)
    ms = sorted(sum(diffs[rng.randrange(len(diffs))] for _ in diffs) / len(diffs) for _ in range(n))
    return sum(diffs) / len(diffs), ms[int(0.025 * n)], ms[int(0.975 * n) - 1]


def _load_po(path):
    d = json.load(open(path))
    out = {}
    for fx in (d.get("fixtures") or {}).values():
        for pid_s, v in (fx.get("players") or {}).items():
            out[int(pid_s)] = v
    return out


def main():
    raw_dir = os.path.join(ROOT, "raw")
    boot = json.load(open(os.path.join(raw_dir, "bootstrap.json")))
    fixtures = json.load(open(os.path.join(raw_dir, "fixtures.json")))
    cur = max(e["id"] for e in boot["events"] if e["finished"])
    live = {g: json.load(open(os.path.join(raw_dir, f"live{g}.json"))) for g in range(1, cur + 1)}
    priors = json.load(open(os.path.join(ROOT, "priors.json")))
    slog = json.load(open(os.path.join(ROOT, "history", "status.json")))
    ctx = fplmodel.prepare(boot, fixtures, live, priors=priors, status_log=slog)

    po_files = {}
    for p in sorted(glob.glob(os.path.join(ROOT, "history", "player_odds_gw*.json"))):
        m = re.search(r"player_odds_gw(\d+)\.json$", p)
        if m:
            g = int(m.group(1))
            if g <= cur:
                po_files[g] = p
    if not po_files:
        sys.exit("No completed gameweeks with history/player_odds_gw*.json found")

    rows_g, rows_a, rows_st = [], [], []
    for k, path in sorted(po_files.items()):
        po = _load_po(path)
        res = fplmodel.project(ctx, k, horizon=1, params={"use_flags": False})["players"]
        for pid, r in res.items():
            if sum(ctx["pstats"].get(pid, {}).get(g, {}).get("minutes", 0) for g in range(max(1, k - 3), k)) == 0:
                continue
            s = ctx["pstats"].get(pid, {}).get(k, {})
            det = r.get("detail", {}).get(k, {})
            pos = fplmodel.POS[ctx["elements"][pid]["element_type"]]
            g_pts = ctx["scoring"]["goals_scored"][pos]
            eg = det.get("goals", 0.0) / g_pts if g_pts else 0.0
            ea = det.get("assists", 0.0) / ctx["scoring"]["assists"]
            xm = r.get("xmin", 0.0) / 90.0
            yg, ya = s.get("goals_scored", 0), s.get("assists", 0)
            st = 1.0 if s.get("starts", 0) > 0 else 0.0
            v = po.get(pid)
            rows_st.append((k, pid, r["ps_next"], st, bool(v), (v or {}).get("books", 0)))
            if v and v.get("p_score"):
                lam_s = -math.log(1.0 - min(0.95, float(v["p_score"])))
                rows_g.append((k, pid, eg, lam_s * xm, yg))
            if v and v.get("p_assist_raw"):
                lam_a = -math.log(1.0 - min(0.95, float(v["p_assist_raw"])))
                rows_a.append((k, pid, ea, lam_a * xm, ya))

    print(f"Completed GWs with player odds: {sorted(po_files)}")
    for g in sorted(po_files):
        print(f"  GW{g}: score_odds={sum(1 for r in rows_g if r[0] == g)}, assist_odds={sum(1 for r in rows_a if r[0] == g)}")

    for name, rows in (("Goals (odds_lam * xmin/90)", rows_g), ("Assists (odds_lam * xmin/90)", rows_a)):
        if not rows:
            continue
        act = sum(r[4] for r in rows)
        mod = sum(r[2] for r in rows)
        odd = sum(r[3] for r in rows)
        sc = mod / odd if odd else 1.0
        print(f"\n=== {name} (n={len(rows)}) ===")
        print(f"  actual={act:.1f}  model={mod:.1f}  odds*xm={odd:.1f}  ratio(actual/odds*xm)={act / odd:.3f}  de-vig(model/odds*xm)={sc:.3f}")
        for tag, mult in (("raw", 1.0), ("de-vigged", sc)):
            base_ds = [_pois_dev(r[2], r[4]) for r in rows]
            print(f"  [{tag}] base dev={sum(base_ds) / len(base_ds):.5f}:")
            for w in (0.15, 0.30, 0.50, 0.75, 1.00):
                cand_ds = [_pois_dev((1 - w) * r[2] + w * (r[3] * mult), r[4]) for r in rows]
                mu, lo, hi = _boot_ci([c - b for c, b in zip(cand_ds, base_ds)])
                print(f"    w={w:.2f}: Δdev={mu:+.5f} [{lo:+.5f}, {hi:+.5f}]")

    print("\nStart rate by bookmaker listing (pool):")
    for b in (0, 1, 2, 3, 4, 5):
        sub = [r for r in rows_st if (r[5] == b if b < 5 else r[5] >= 5)]
        if sub:
            lbl = f"books={b}{'+' if b == 5 else ' '}"
            print(f"  {lbl} (n={len(sub):4d}): actual_start={sum(r[3] for r in sub) / len(sub):.1%}  pred_ps={sum(r[2] for r in sub) / len(sub):.1%}")


if __name__ == "__main__":
    main()
