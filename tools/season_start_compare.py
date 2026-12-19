#!/usr/bin/env python3
"""FL-283: compare GW1-3 projections, old (positional average 0 before anyone has 180 minutes) against the fix.

bench.py and backtest.py start at GW3 (this season) and GW4 (archive seasons), so they can't see GW1-2, where the
positional-prior fix acts. This scores the 1-GW projection at as_of 1, 2 and 3 for every player who played that week:
squared miss, bias (projected minus real), average xP and the real points of the top 20 by xP.

    python3 tools/season_start_compare.py                       # 2024-25, 2025-26 and this season (raw/)
    python3 tools/season_start_compare.py 2025-26 --params '{"pos_last": false}'   # any two param sets: --base / --params

Needs raw/ (scripts/fetch_raw.py) for this season and the archive download for past seasons, as bench.py does.
Missing: a season that can't load is reported and skipped, never scored as 0. A player who played but has no
projection counts as 0 xP (the model left him out), as in bench.py's all-players line.
"""
import argparse
import json
import os
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bench  # noqa: E402
from fplmodel import project  # noqa: E402


def season_ctx(season, k):
    if season == "current":
        return bench.current_ctx()
    ctx, team_at = bench._season(season)
    cx = dict(ctx)
    cx["elements"] = {pid: dict(e, team=team_at(pid, k) or e["team"]) for pid, e in ctx["elements"].items()}
    cx["team_gw_xg"] = bench._xg_at(ctx, team_at, k)
    return cx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("seasons", nargs="*", default=["2024-25", "2025-26", "current"])
    ap.add_argument("--base", default='{"pos_last": false}', help="base params (default: the pre-FL-283 behaviour)")
    ap.add_argument("--params", default="{}", help="candidate params (default: the current model)")
    args = ap.parse_args()
    variants = {"base": json.loads(args.base), "candidate": json.loads(args.params)}
    for season in args.seasons:
        for k in (1, 2, 3):
            try:
                cx = season_ctx(season, k)
            except Exception as ex:   # missing download or raw/: say so, never score it
                print(f"{season}: can't load ({ex}); skipped")
                break
            pids = [p for p, gs in cx["pstats"].items() if gs.get(k, {}).get("minutes", 0) > 0]
            real = {p: cx["pstats"][p][k]["total_points"] for p in pids}
            line = [f"{season} GW{k} n={len(pids)} real {st.mean(real.values()):.2f}"]
            for name, params in variants.items():
                res = project(cx, k, 1, dict(params, use_flags=False))
                xp = {p: r["xp"].get(k, 0.0) for p, r in res["players"].items()}
                top = sorted(xp, key=lambda p: -xp[p])[:20]
                line.append(f"{name}: sq miss {st.mean((xp.get(p, 0.0) - real[p]) ** 2 for p in pids):.3f} "
                            f"bias {st.mean(xp.get(p, 0.0) - real[p] for p in pids):+.2f} "
                            f"top20 real {st.mean(cx['pstats'].get(p, {}).get(k, {}).get('total_points', 0) for p in top):.2f}")
            print(" | ".join(line), flush=True)


if __name__ == "__main__":
    main()
