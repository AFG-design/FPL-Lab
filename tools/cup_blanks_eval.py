#!/usr/bin/env python3
"""FL-358: check cup_blanks.py on past seasons, using only what was known before each date.

    python3 tools/cup_blanks_eval.py       # about 20 seconds; downloads the free sources

Prints (1) single cup ties from the third round on, 2024/25 to now: how often the favourite won against the chance given,
and (2) for 2024/25 and 2025/26, the chance given to each league match in the League Cup final and FA Cup semi-final
weekends at several dates, against the matches really moved (replay_fixture_dates.json). Two-legged ties are left out of
(1). Any source failing stops the script.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import bench
import cup_blanks as C
import odds

WEEKENDS = {2024: ("2024-25", {"league_cup_final": 29, "fa_cup_semis": 34}, ("2024-12-24", "2025-01-20", "2025-02-15", "2025-03-20")),
            2025: ("2025-26", {"league_cup_final": 31, "fa_cup_semis": 34}, ("2025-12-24", "2026-01-20", "2026-02-20", "2026-03-30"))}


def main():
    data = {y: C.collect(y) for y in (2025, 2026)}
    league = sorted({g for lg, _ in data.values() for g in lg})
    ties = list({t["id"]: t for _, ts in data.values() for t in ts}.values())
    rows, seen = [], {}
    for t in ties:
        if t["season"] < 2024 or t["round"] not in (*C.ROUNDS, "final") or not t["won"] or (t["comp"] == C.LC and t["round"] == "semifinals"):
            continue
        R = seen.setdefault(t["date"], None) or C.ratings(league, ties, t["date"])
        seen[t["date"]] = R
        p = C.win_chance(R, t["h"], t["a"], 0 if t["neutral"] else C.HOME)
        rows.append((max(p, 1 - p), (t["won"] == "h") == (p >= 0.5)))
    print(f"{len(rows)} ties, Brier {sum((p - w) ** 2 for p, w in rows) / len(rows):.3f} (a coin toss is 0.250)")
    for lo in (0.5, 0.6, 0.7, 0.8, 0.9):
        b = [(p, w) for p, w in rows if lo <= p < lo + 0.1 + (lo == 0.9)]
        print(f"  favourite {lo:.0%}-{lo + 0.1:.0%}: {len(b)} ties, predicted {sum(p for p, _ in b) / len(b):.0%}, won {sum(w for _, w in b) / len(b):.0%}")
    dates = json.load(open(os.path.join(HERE, "..", "replay_fixture_dates.json")))["moved_fixtures"]
    name = {s: n for n, s in odds.NAMES.items()}
    for y, (label, gws, days) in WEEKENDS.items():
        ctx = bench._season(label)[0]
        moved = {m["fixture_id"]: m for m in dates[label]}
        short = {t["id"]: name[t["short_name"]] for t in ctx["boot"]["teams"]}
        for key, gw in gws.items():
            fx = [f for f in ctx["fixtures"] if moved.get(f["id"], {}).get("orig_gw", f["event"]) == gw]
            for day in days:
                runs = C.play(C.ratings(league, ties, day), C.cup_state(ties, y, day), 6000).get(key)
                if not runs:
                    print(f"{label} GW{gw} {key} on {day}: not drawn")
                    continue
                p = {f["id"]: sum(short[f["team_h"]] in s or short[f["team_a"]] in s for s in runs) / len(runs) for f in fx}
                real = {i: i in moved for i in p}
                flat = sum(real.values()) / len(real)
                print(f"{label} GW{gw} {key} on {day}: expected {sum(p.values()):.1f}, moved {sum(real.values())}, "
                      f"Brier {sum((p[i] - real[i]) ** 2 for i in p) / len(p):.3f} (same chance for all: {flat * (1 - flat):.3f}), "
                      f"chance given to the moved ones {[round(p[i], 2) for i in p if real[i]]}")


if __name__ == "__main__":
    main()
