#!/usr/bin/env python3
"""FL-306: judge Play safe and Chase rank by situation, not by season average.

A strategy's risk can pay in a situation even when it loses points on average: well behind with weeks left (you need a
big gain on the field) or protecting a lead (you need to avoid a big loss). Rank against the field moves with your
points minus a rank threshold that moves like the field, so the question is about the tails of your lead over the field
across a stretch of weeks.

From strategy_replay.py JSON results (weekly lead over the field, vs_field_by_gw), for every stretch of H weeks that fits
in each season, per seed: the lead over the stretch. Per strategy and seed: the 95th percentile (a top 1-in-20 stretch,
what a manager who is behind needs) and the 5th (a bottom 1-in-20 stretch, what a manager protecting a lead must
avoid), minus Balanced's on the same seed, with a likely range (95% bootstrap over seeds). Pre-registered rule in
docs/model-log.md (FL-306): Chase rank helps when it's behind if its 95th-percentile difference is wholly above zero;
Play safe helps protect a lead if its 5th-percentile difference is wholly above zero.

    python3 tools/rank_situations.py --base 'runs/base_s{seed}.json' \\
        --cand 'chase now=runs/base_s{seed}.json:chase' --cand 'chase b4=runs/c4_s{seed}.json:chase' --seeds 0-9

--base names Balanced's result files ({seed} is replaced); each --cand is LABEL=PATTERN:STRATEGY. Balanced is read from
the base files. Missing data fails loudly: a file, season or strategy that isn't there stops the tool with its name;
nothing is filled in. A season shorter than H weeks has no stretch and is left out of that seed with a note; a seed
with no stretch at all stops the tool.
"""
import argparse, json, random, statistics, sys

QUANTS = (5, 50, 95)


def stretches(lead, h):
    """Every H-week sum of a season's weekly lead (stretches overlap). Shorter than H: none."""
    return [sum(lead[i:i + h]) for i in range(len(lead) - h + 1)]


def pct(xs, q):
    """The q-th percentile, linear between closest ranks (statistics.quantiles' 'inclusive' method)."""
    xs = sorted(xs)
    if len(xs) == 1:
        return float(xs[0])
    pos = (len(xs) - 1) * q / 100
    lo = int(pos)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def seed_quantiles(res, strategy, h, notes, label):
    """res: one strategy_replay JSON. {q: value} over every H-week stretch of every season in it."""
    seasons = [k for k, v in res.items() if isinstance(v, dict) and strategy in v]
    if not seasons:
        raise SystemExit(f"rank_situations: {label}: no '{strategy}' result in this file")
    all_s = []
    for s in sorted(seasons):
        lead = res[s][strategy]["vs_field_by_gw"]
        st = stretches(lead, h)
        if not st:
            notes.append(f"{label} {s}: {len(lead)} weeks, shorter than {h}: left out")
        all_s += st
    if not all_s:
        raise SystemExit(f"rank_situations: {label}: no {h}-week stretch in any season")
    return {q: pct(all_s, q) for q in QUANTS}, sorted(seasons)


def likely_range(diffs, n=5000, seed=1):
    r = random.Random(seed)
    means = sorted(statistics.mean(r.choices(diffs, k=len(diffs))) for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n) - 1]


def compare(base, cands, h):
    """base: {seed: json}; cands: {label: ({seed: json}, strategy)}. -> rows and notes."""
    notes, rows = [], []
    bal, seasons_of = {}, {}
    for s, res in base.items():
        bal[s], seasons_of[s] = seed_quantiles(res, "balanced", h, notes, f"balanced seed {s}")
    rows.append(("balanced", {q: statistics.mean(bal[s][q] for s in bal) for q in QUANTS}, None))
    for label, (by_seed, strat) in cands.items():
        mine, d = {}, {q: [] for q in QUANTS}
        for s, res in by_seed.items():
            mine[s], seasons = seed_quantiles(res, strat, h, notes, f"{label} seed {s}")
            if seasons != seasons_of[s]:
                raise SystemExit(f"rank_situations: {label} seed {s} has seasons {seasons}, Balanced has "
                                 f"{seasons_of[s]}: not comparable")
            for q in QUANTS:
                d[q].append(mine[s][q] - bal[s][q])
        avg = {q: statistics.mean(mine[s][q] for s in mine) for q in QUANTS}
        rows.append((label, avg, {q: (statistics.mean(d[q]), *likely_range(d[q])) for q in QUANTS}))
    return rows, notes


def verdicts(rows):
    """The pre-registered reading: a Chase row helps when behind if its 95th-percentile difference is wholly above
    zero; a Safe row helps protect a lead if its 5th-percentile difference is. Labels say which kind: 'chase' or
    'safe' at the start."""
    out = {}
    for label, _, diff in rows:
        if diff is None:
            continue
        kind = "chase" if label.lower().startswith("chase") else "safe" if label.lower().startswith("safe") else None
        if kind is None:
            continue
        q = 95 if kind == "chase" else 5
        out[label] = (q, diff[q][1] > 0)
    return out


def table(rows, h, seeds):
    sg = lambda x: f"{x:+.1f}".replace("-", "−")
    lines = [f"| Strategy ({h}-week stretches) | Bottom 1-in-20 | Middle | Top 1-in-20 | Bottom vs Balanced | "
             "Top vs Balanced |", "|---|---|---|---|---|---|"]
    for label, avg, diff in rows:
        dv = (lambda q: f"{sg(diff[q][0])} [{sg(diff[q][1])}, {sg(diff[q][2])}]") if diff else (lambda q: "—")
        lines.append(f"| {label} | {sg(avg[5])} | {sg(avg[50])} | {sg(avg[95])} | {dv(5)} | {dv(95)} |")
    lines.append("")
    lines.append(f"Lead over the field across {h}-week stretches, points; percentiles per seed then averaged over "
                 f"{len(seeds)} seeds; differences paired by seed with a 95% likely range.")
    return "\n".join(lines)


def parse_seeds(text):
    if "-" in text:
        a, b = text.split("-")
        return list(range(int(a), int(b) + 1))
    return [int(x) for x in text.split(",")]


def load(pattern, seeds):
    out = {}
    for s in seeds:
        path = pattern.format(seed=s)
        try:
            with open(path) as f:
                out[s] = json.load(f)
        except FileNotFoundError:
            raise SystemExit(f"rank_situations: missing {path}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", required=True, help="Balanced's replay JSON per seed, with {seed}")
    ap.add_argument("--cand", action="append", default=[], help="LABEL=PATTERN:STRATEGY (repeatable)")
    ap.add_argument("--seeds", default="0-9")
    ap.add_argument("--weeks", default="8,4", help="stretch lengths; the first decides (default 8,4)")
    a = ap.parse_args(argv)
    seeds = parse_seeds(a.seeds)
    base = load(a.base, seeds)
    cands = {}
    for c in a.cand:
        label, _, rest = c.partition("=")
        pattern, _, strat = rest.rpartition(":")
        if not (label and pattern and strat):
            raise SystemExit(f"rank_situations: --cand needs LABEL=PATTERN:STRATEGY, got {c!r}")
        cands[label] = (load(pattern, seeds), strat)
    for i, h in enumerate(int(x) for x in a.weeks.split(",")):
        rows, notes = compare(base, cands, h)
        print(table(rows, h, seeds))
        for n in notes:
            print("note:", n)
        if i == 0:
            print()
            for label, (q, ok) in verdicts(rows).items():
                need = "behind (top 1-in-20)" if q == 95 else "protecting a lead (bottom 1-in-20)"
                print(f"{label}: {'HELPS' if ok else 'does not help'} when {need}")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
