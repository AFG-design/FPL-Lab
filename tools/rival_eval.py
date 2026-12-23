#!/usr/bin/env python3
"""FL-308: does playing against one rival make you more likely to finish ahead of them? (pre-registered test)

Reads strategy_replay.py results run with --save-picks: for each "you" seed, a file with the teams balanced,
rivalchase and rivalprotect (played against rival seed + offset), and the rival's own file with its balanced team.

    python3 tools/rival_eval.py --you 'runs/you_s{seed}.json' --rival 'runs/rival_s{seed}.json' --seeds 1-10 --offset 10

For every pair (you seed s, rival seed s + offset) and season: D = your points minus the rival's over the window. From a
starting gap G you finish ahead when G + D > 0 (a tie counts as half). Behind (G < 0) the rival-aware team is
rivalchase; ahead (G > 0) it is rivalprotect. Per gap: its win rate minus Balanced's, paired by pair, with a 95%
bootstrap likely range over pairs. The rule (docs/model-log.md, FL-308): a situation is adopted only if that range is
wholly above zero here and again on fresh seeds.

Missing data fails loudly: a file, season, team or gameweek that isn't there stops the tool with its name. The rival's
and your weeks must match exactly; nothing is filled in.
"""
import argparse
import json
import random
import sys

GAPS = (-30, -20, -10, 10, 20, 30)
BOOT = 10000


def parse_seeds(text):
    """'1-10' or '1,2,5' to a list of ints."""
    out = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b) + 1)) if b else [int(a)]
    return out


def load(path, label):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        raise SystemExit(f"rival_eval: {label}: {path} not found")


def weekly(res, season, team, label):
    """{gw: points} for one team in one season, from --save-picks output."""
    if season not in res or team not in res[season]:
        raise SystemExit(f"rival_eval: {label}: no {team!r} team for {season}")
    rbg = res[season][team].get("real_by_gw")
    if not rbg:
        raise SystemExit(f"rival_eval: {label}: {season} {team} has no real_by_gw (run the replay with --save-picks)")
    return {int(g): v for g, v in rbg.items()}


def win(gap, d):
    total = gap + d
    return 1.0 if total > 0 else 0.5 if total == 0 else 0.0


def pair_diffs(you, rival, seasons, label):
    """{team: D} for one pair and season list: [(season, {team: D})]."""
    out = []
    for season in seasons:
        r = weekly(rival, season, "balanced", f"{label} rival")
        row = {}
        for team in ("balanced", "rivalchase", "rivalprotect"):
            y = weekly(you, season, team, f"{label} you")
            if sorted(y) != sorted(r):
                raise SystemExit(f"rival_eval: {label} {season} {team}: weeks {sorted(y)} don't match the rival's "
                                 f"{sorted(r)}")
            row[team] = sum(y.values()) - sum(r.values())
        out.append((season, row))
    return out


def evaluate(rows, gaps=GAPS, boot=BOOT, seed=0):
    """rows: [{team: D}] one per pair. {gap: {aware, balanced, diff, lo, hi, n}}; diff is the rival-aware win rate minus
    Balanced's, with a 95% bootstrap range over pairs."""
    rng = random.Random(seed)
    n = len(rows)
    if n == 0:
        raise SystemExit("rival_eval: no pairs to evaluate")
    out = {}
    for g in gaps:
        team = "rivalchase" if g < 0 else "rivalprotect"
        per = [win(g, r[team]) - win(g, r["balanced"]) for r in rows]
        means = sorted(sum(per[rng.randrange(n)] for _ in range(n)) / n for _ in range(boot))
        out[g] = {
            "team": team, "n": n,
            "aware": sum(win(g, r[team]) for r in rows) / n,
            "balanced": sum(win(g, r["balanced"]) for r in rows) / n,
            "diff": sum(per) / n,
            "lo": means[int(0.025 * boot)], "hi": means[int(0.975 * boot) - 1],
        }
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--you", required=True, help="pattern with {seed}: your replay results")
    ap.add_argument("--rival", required=True, help="pattern with {seed}: the rival's replay results")
    ap.add_argument("--seeds", required=True, help="your seeds, e.g. 1-10")
    ap.add_argument("--offset", type=int, default=10, help="rival seed = your seed + offset (default 10)")
    ap.add_argument("--seasons", default="2024-25,2025-26")
    ap.add_argument("--json", help="write the result here")
    a = ap.parse_args()
    seasons = a.seasons.split(",")
    rows, mean_d = [], {"balanced": [], "rivalchase": [], "rivalprotect": []}
    for s in parse_seeds(a.seeds):
        you = load(a.you.format(seed=s), f"you seed {s}")
        rival = load(a.rival.format(seed=s + a.offset), f"rival seed {s + a.offset}")
        for _, row in pair_diffs(you, rival, seasons, f"pair {s}/{s + a.offset}"):
            rows.append(row)
            for k, v in row.items():
                mean_d[k].append(v)
    res = evaluate(rows)
    print(f"FL-308: {len(rows)} pairs ({a.seeds} vs +{a.offset}, {', '.join(seasons)})")
    print("Your points minus the rival's over the window, mean: "
          + ", ".join(f"{k} {sum(v) / len(v):+.1f}" for k, v in mean_d.items()))
    print(f"{'gap':>5s}  {'plays':13s} {'win aware':>9s} {'win bal':>8s} {'diff':>7s}  likely range")
    for g, r in res.items():
        verdict = "above zero" if r["lo"] > 0 else "below zero" if r["hi"] < 0 else "crosses zero"
        print(f"{g:+5d}  {r['team']:13s} {r['aware']:9.2f} {r['balanced']:8.2f} {r['diff']:+7.2f}  "
              f"[{r['lo']:+.2f}, {r['hi']:+.2f}] {verdict}")
    if a.json:
        json.dump({"pairs": len(rows), "mean_d": {k: sum(v) / len(v) for k, v in mean_d.items()},
                   "gaps": {str(g): r for g, r in res.items()}}, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    sys.exit(main())
