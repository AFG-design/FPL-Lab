"""FL-174 diagnostic: split 0-minute strong-prior regulars by causal status-log reason.

Read-only analysis tool (no model changes). Splits strong-prior regulars (start_rate >= 0.40 or
last-season mins >= 1,500) who had 0 minutes in the last 3 GWs (and 0 minutes all season) into:
  - status_return (back): flagged in an earlier GW < k, cleared ('a', no <100% chance) at GW k deadline
  - never_flagged (out_of_favour): available ('a') at GW k and never flagged in any prior GW < k
  - flagged_now: still flagged at GW k deadline

Uses strictly causal history/status.json entries (GWs <= k only, zero hindsight).
"""
import collections
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import fplmodel


def run_diagnostic(raw_dir=None, priors_path=None, status_path=None):
    raw_dir = raw_dir or os.path.join(ROOT, "raw")
    priors_path = priors_path or os.path.join(ROOT, "priors.json")
    status_path = status_path or os.path.join(ROOT, "history", "status.json")

    boot = json.load(open(os.path.join(raw_dir, "bootstrap.json")))
    fixtures = json.load(open(os.path.join(raw_dir, "fixtures.json")))
    cur = max(e["id"] for e in boot["events"] if e["finished"])
    live = {g: json.load(open(os.path.join(raw_dir, f"live{g}.json"))) for g in range(1, cur + 1)}
    priors = json.load(open(priors_path))
    slog = json.load(open(status_path))
    ctx = fplmodel.prepare(boot, fixtures, live, priors=priors, status_log=slog)
    gws_slog = slog.get("gws", {})

    has_fix = set()
    for f in ctx["fixtures"]:
        if f["event"]:
            has_fix.add((f["team_h"], f["event"]))
            has_fix.add((f["team_a"], f["event"]))

    buckets = collections.defaultdict(list)
    for k in range(3, cur + 1):
        res = fplmodel.project(ctx, k, horizon=1, params={"use_flags": False})["players"]
        sl_k = gws_slog.get(str(k), {})
        for pid, e in ctx["elements"].items():
            if e["status"] == "u" or (e["team"], k) not in has_fix:
                continue
            pr = ctx["priors"].get(str(pid)) or {}
            sr = pr.get("start_rate", min(1.0, pr.get("mins", 0) / 3230.0))
            if sr < 0.4 and pr.get("mins", 0) < 1500:
                continue
            last3 = sum(ctx["pstats"].get(pid, {}).get(g, {}).get("minutes", 0) for g in range(max(1, k - 3), k))
            if last3 > 0:
                continue
            all_prev = sum(ctx["pstats"].get(pid, {}).get(g, {}).get("minutes", 0) for g in range(1, k))
            st_k, ch_k = sl_k.get(str(pid), ("a", None))
            flagged_now = (st_k != "a") or (ch_k is not None and ch_k < 100)
            flagged_before = any(
                (gws_slog.get(str(gp), {}).get(str(pid), ("a", None))[0] != "a")
                or (
                    gws_slog.get(str(gp), {}).get(str(pid), ("a", None))[1] is not None
                    and gws_slog.get(str(gp), {}).get(str(pid), ("a", None))[1] < 100
                )
                for gp in range(1, k)
            )
            s_now = ctx["pstats"].get(pid, {}).get(k, {})
            started = 1 if s_now.get("starts", 0) > 0 else 0
            mins = s_now.get("minutes", 0)
            ps_pred = res.get(pid, {}).get("ps_next", 0.0)
            cat = "flagged_now" if flagged_now else ("status_return (back)" if flagged_before else "never_flagged (out_of_favour)")
            row = {"gw": k, "pid": pid, "name": e["web_name"], "prior_sr": sr, "pred_ps": ps_pred,
                   "started": started, "mins": mins, "prev_mins": all_prev}
            buckets[(cat, "0_in_last3")].append(row)
            if all_prev == 0:
                buckets[(cat, "0_all_season")].append(row)
    return cur, buckets


def main():
    cur, buckets = run_diagnostic()
    for scope in ("0_in_last3", "0_all_season"):
        print(f"\n=== Strong-prior regulars ({scope}) in GW3..{cur} ===")
        for cat in ("status_return (back)", "never_flagged (out_of_favour)", "flagged_now"):
            rows = buckets[(cat, scope)]
            n = len(rows)
            if not n:
                print(f"  {cat:30s}: n=0")
                continue
            st_rate = sum(r["started"] for r in rows) / n
            pred_rate = sum(r["pred_ps"] for r in rows) / n
            mean_sr = sum(r["prior_sr"] for r in rows) / n
            brier = sum((r["pred_ps"] - r["started"]) ** 2 for r in rows) / n
            brier_prior = sum((r["prior_sr"] - r["started"]) ** 2 for r in rows) / n
            print(f"  {cat:30s}: n={n:3d}  actual_start={st_rate:5.1%}  pred_ps={pred_rate:5.1%}  prior_sr={mean_sr:5.1%}  brier={brier:.4f} (at prior_sr: {brier_prior:.4f})")
            if cat == "status_return (back)" and scope == "0_in_last3":
                for r in rows:
                    print(f"      GW{r['gw']:2d} {r['name']:18s} prior={r['prior_sr']:.2f} pred={r['pred_ps']:.2f} started={r['started']} mins={r['mins']} prev_mins={r['prev_mins']}")


if __name__ == "__main__":
    main()
