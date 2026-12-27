"""FL-321: do PitchAPI's predicted line-ups make our start chances truer? Read-only; the rules were agreed on 27 Dec 2026,
before GW18 (docs/model-log.md, "FL-321: predicted line-ups, the test agreed before the data").

    python3 scripts/fetch_raw.py                # raw/ first
    python3 tools/pred_lineups_eval.py          # coverage, and the verdict once a look is due
    python3 tools/pred_lineups_eval.py --null 200   # how often line-ups that change nothing would pass by luck

The test, for the next gameweek only:
  - Two versions, WEIGHTS: that share of the start chance comes from the predicted line-up, the rest is ours. In the
    line-up counts as RATE_IN, left out as RATE_OUT: how often each started in GW17, which is why GW17 isn't scored.
    Being in it never lowers a chance and being left out never raises one (blend).
  - FPL's flag wins: a flagged player keeps his chance. Then each club is made to add up to one XI, as live (one_xi).
  - The line-up saved 3 hours before the deadline, else the one saved 24 hours before.
  - Scored on the bench's pool: players with minutes in one of the 3 gameweeks before.
  - Passes when the start-chance Brier's 95% range is wholly below zero and next-gameweek squared miss is no worse on
    average. Fails when both versions' ranges are wholly above zero. If both pass, the lower Brier wins.
  - Looks at 6 counted gameweeks (GW18-23 if none is missed) and, only if that is unclear, at 12. Unclear then: fail.
    No scores are printed before a look is due, so nobody can stop on a lucky week.

A club can only start eleven, so its players' misses are linked: the range resamples whole club-matches, never players.

Missing, late or ambiguous data:
  - No 3 h or 24 h save, or no club with a full line-up in it: the gameweek isn't counted, so the test runs one longer.
  - A club's line-up isn't eleven different matched players at that club: the club is left out that week and counted.
    A starter who has changed clubs since counts as unmatched, because the projection files him under his new club.
  - A club without exactly one finished match (blank, double, postponed): left out and counted. The API gives starts
    per gameweek, so a double can't say which line-up was right.
  - A save stamped at or after its deadline, or a missing raw/, status log or odds file: raises. The live model uses
    all of them, so a score without them would judge a different model.
"""
import argparse
import datetime as dt
import json
import math
import os
import random
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import fplmodel  # noqa: E402

FIRST_GW = 18
LOOKS = (6, 12)              # counted gameweeks at each look
CHECKPOINTS = ("3", "24")    # hours before the deadline, first choice first
WEIGHTS = (0.25, 0.50)
RATE_IN, RATE_OUT = 0.86, 0.11   # GW17, 14 clubs, players with no flag: 132 of 154 in it started, 22 of 199 left out
PARAMS = {"use_flags": False}    # the flags come from the status log as saved at each deadline, never today's
DRAWS = 4000


def _iso(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def pick_snapshot(doc):
    """(checkpoint, snapshot) to judge on, or (None, None). Raises if it was saved at or after the deadline."""
    snaps = doc.get("snapshots") or {}
    for cp in CHECKPOINTS:
        if cp in snaps:
            if _iso(snaps[cp]["captured_at"]) >= _iso(doc["deadline"]):
                raise ValueError(f"GW{doc.get('gw')}: the {cp} h line-ups were saved after the deadline")
            return cp, snaps[cp]
    return None, None


def club_lineups(snap):
    """{club: [the set of FPL ids in each line-up saved for it, or None where it isn't eleven different matched players]}"""
    out = defaultdict(list)
    for fx in (snap.get("fixtures") or {}).values():
        for side, club in (("home", fx["team_h"]), ("away", fx["team_a"])):
            ids = [p.get("fpl_id") for p in (fx.get(side) or {}).get("starters") or []]
            full = len(ids) == 11 and None not in ids and len(set(ids)) == 11
            out[club].append(set(ids) if full else None)
    return dict(out)


def blend(ps, listed, w):
    """Our start chance moved a share w toward the rate for players in (or left out of) a predicted line-up. Only ever in
    the direction the line-up points: a 95% player who is in it isn't marked down to 86%, nor a 2% one left out marked up."""
    if listed:
        return max(ps, (1 - w) * ps + w * RATE_IN)
    return min(ps, (1 - w) * ps + w * RATE_OUT)


def club_chances(rows, listed, w):
    """{pid: start chance} for one club's match. rows: fplmodel's [(pid, element type, chance, movable)], where movable
    means FPL has no doubt over him. listed None or w 0: today's model."""
    if listed is not None and w:
        rows = [(p, et, blend(ps, p in listed, w) if mv else ps, mv) for p, et, ps, mv in rows]
    out = {p: ps for p, _et, ps, _mv in rows}
    out.update(fplmodel.one_xi(rows, [({1}, 1.0), ({2, 3, 4}, 10.0)], fplmodel.DEFAULTS["xi_w"]))
    return out


def in_pool(ctx, pid, k):
    return any(ctx["pstats"].get(pid, {}).get(g, {}).get("minutes", 0) > 0 for g in range(k - 3, k))


def usable_clubs(ctx, k, lineups, seen):
    """({club: line-up}, Counter of why the others are left out)."""
    good, why = {}, Counter()
    for club in ctx["teams"]:
        matches = [x for x in ctx["team_fix"].get(club, ()) if x[0] == k]
        lus = lineups.get(club) or [None]
        if len(matches) != 1 or not matches[0][3].get("finished"):
            why["not one finished match"] += 1
        elif len(lus) != 1 or lus[0] is None:
            why["no full line-up"] += 1
        elif not lus[0] <= {r[0] for r in seen.get((club, k), ())}:
            why["a starter has changed clubs since"] += 1
        else:
            good[club] = lus[0]
    return good, why


def read_chances(ctx, k):
    """{(club, k): rows}: every start chance after flags, rotation and return ramps, before the one-XI step."""
    seen = {}
    fplmodel._project(ctx, k, 1, dict(PARAMS, sim=0, fx_out=False), xi_seen=seen)
    return seen


def score_gw(ctx, k, clubs, seen):
    """[{club, start, base: (start chance, xP), <weight>: (...), pts}] for the pool's players at the usable clubs."""
    res = {"base": fplmodel.project(ctx, k, 1, PARAMS)["players"]}
    for w in WEIGHTS:
        fixed = {(pid, k): ps for (club, g), rows in seen.items() if g == k
                 for pid, ps in club_chances(rows, clubs.get(club), w).items()}
        res[w] = fplmodel._project(ctx, k, 1, PARAMS, xi_ps=fixed)["players"]
    out = []
    for club in clubs:
        for pid, *_ in seen[(club, k)]:
            if pid in res["base"] and in_pool(ctx, pid, k):
                row = {"unit": (k, club), "start": 1.0 if ctx["pstats"].get(pid, {}).get(k, {}).get("starts", 0) else 0.0,
                       "pts": ctx["pts_gw"].get(pid, {}).get(k, 0)}
                for v, r in res.items():
                    row[v] = (r[pid]["start_next"] or 0.0, r[pid]["xp"][k])
                out.append(row)
    return out


def unit_ci(diffs, seed=1, draws=DRAWS):
    """(mean, low, high) of per-player differences [(unit, diff)], resampling whole units (one club's match)."""
    units = defaultdict(lambda: [0.0, 0])
    for u, d in diffs:
        units[u][0] += d
        units[u][1] += 1
    vals = [units[u] for u in sorted(units)]
    rng = random.Random(seed)
    ms = []
    for _ in range(draws):
        pick = [vals[rng.randrange(len(vals))] for _ in vals]
        ms.append(sum(s for s, _ in pick) / sum(n for _, n in pick))
    ms.sort()
    return sum(s for s, _ in vals) / sum(n for _, n in vals), ms[int(0.025 * draws)], ms[int(0.975 * draws) - 1]


def compare(rows, w):
    """{brier: (mean, low, high), xp: (mean, low, high)}: version w minus today's model, below zero = better."""
    return {"brier": unit_ci([(r["unit"], (r[w][0] - r["start"]) ** 2 - (r["base"][0] - r["start"]) ** 2) for r in rows]),
            "xp": unit_ci([(r["unit"], (r[w][1] - r["pts"]) ** 2 - (r["base"][1] - r["pts"]) ** 2) for r in rows])}


def decide(results, last_look):
    """("PASS", weight), ("FAIL", None) or ("UNCLEAR", None) from {weight: compare()}. Unclear at the last look is a fail."""
    passed = [w for w, r in results.items() if r["brier"][2] < 0 and r["xp"][0] <= 0]
    if passed:
        return "PASS", min(passed, key=lambda w: results[w]["brier"][0])
    if last_look or all(r["brier"][1] > 0 for r in results.values()):
        return "FAIL", None
    return "UNCLEAR", None


def judge(rows_by_gw):
    """(verdict, weight, gameweeks used, results) from the counted gameweeks' rows in order. Each look uses exactly its
    first LOOKS[i] gameweeks, so running it late gives the same answer. Results stay None until a look is due."""
    gws = sorted(rows_by_gw)
    for i, n in enumerate(LOOKS):
        if len(gws) < n:
            return ("UNCLEAR" if i else "PENDING"), None, gws, None
        rows = [r for g in gws[:n] for r in rows_by_gw[g]]
        results = {w: compare(rows, w) for w in WEIGHTS}
        verdict, w = decide(results, i == len(LOOKS) - 1)
        if verdict != "UNCLEAR":
            return verdict, w, gws[:n], results


def load_ctx(root=ROOT):
    """The model as it runs live, on what was known at each deadline (as backtest.py --status-log)."""
    def read(*p):
        with open(os.path.join(root, *p)) as f:
            return json.load(f)
    boot, fixtures = read("raw", "bootstrap.json"), read("raw", "fixtures.json")
    done = [e["id"] for e in boot["events"] if e["finished"] and e.get("data_checked")]
    live = {g: read("raw", f"live{g}.json") for g in range(1, max(done) + 1)}
    ctx = fplmodel.prepare(boot, fixtures, live, read("priors.json"), read("odds", "odds.json"),
                           status_log=read("history", "status.json"))
    ctx["congestion"] = fplmodel.euro_weeks(fixtures, fplmodel.europe_dates(os.path.join(root, "europe.json"), boot["teams"]))
    ctx["news_log"] = read("history", "news.json")
    return ctx, set(done)


def null_rate(ctx, gws, n, seed=1):
    """{weight or "either": share of n made-up tests whose start-chance range is wholly below zero} when the line-ups
    truly change nothing. Each made-up line-up is drawn from our own chances, which gives differences of a realistic
    size, then each club-match's difference is given a random sign, so the true gain is exactly nil: a pass is luck.
    About 2.5% a version is what a 95% range should give."""
    rng = random.Random(seed)
    weeks = []
    for k in gws:
        for (club, _g), rows in read_chances(ctx, k).items():
            if len([x for x in ctx["team_fix"][club] if x[0] == k]) == 1:
                started = {p: 1.0 if ctx["pstats"].get(p, {}).get(k, {}).get("starts", 0) else 0.0 for p, *_ in rows}
                pool = [p for p, *_ in rows if in_pool(ctx, p, k)]
                weeks.append(((k, club), rows, started, club_chances(rows, None, 0), pool))
    hits = Counter()
    for _ in range(n):
        diffs = {w: [] for w in WEIGHTS}
        for unit, rows, started, base, pool in weeks:
            noise = {p: math.log(ps / (1 - ps)) + math.log(u / (1 - u)) for p, _et, ps, _mv in rows if 0 < ps < 1
                     for u in [rng.uniform(1e-9, 1 - 1e-9)]}
            order = sorted(noise, key=noise.get, reverse=True)
            keepers = {p for p, et, *_ in rows if et == 1}
            listed = set([p for p in order if p in keepers][:1] + [p for p in order if p not in keepers][:10])
            sign = rng.choice((-1, 1))
            for w in WEIGHTS:
                new = club_chances(rows, listed, w)
                diffs[w] += [(unit, sign * ((new[p] - started[p]) ** 2 - (base[p] - started[p]) ** 2)) for p in pool]
        won = [w for w in WEIGHTS if unit_ci(diffs[w], seed=rng.random(), draws=400)[2] < 0]
        hits.update(won + (["either"] if won else []))
    return {w: hits[w] / n for w in (*WEIGHTS, "either")}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Judge saved predicted line-ups against our start chances (FL-321)")
    ap.add_argument("--null", type=int, metavar="N", help="instead: false-pass rate over N made-up tests on GW11-16")
    args = ap.parse_args(argv)
    ctx, done = load_ctx()
    if args.null:
        for w, share in null_rate(ctx, range(11, 17), args.null).items():
            name = "either version" if w == "either" else f"{w:.0%} line-up"
            print(f"  {name}: {share:.1%} of {args.null} made-up tests passed on start chance")
        return 0
    rows_by_gw = {}
    for k in range(FIRST_GW, 39):
        if k not in done or len(rows_by_gw) == LOOKS[-1]:
            break
        path = os.path.join(ROOT, "history", f"pred_lineups_gw{k}.json")
        cp, snap = None, None
        if os.path.exists(path):
            with open(path) as f:
                cp, snap = pick_snapshot(json.load(f))
        if not snap:
            print(f"GW{k}: not counted, no line-ups saved 3 or 24 hours before the deadline")
            continue
        seen = read_chances(ctx, k)
        clubs, why = usable_clubs(ctx, k, club_lineups(snap), seen)
        left = "".join(f"; {n} left out: {r}" for r, n in why.items())
        if not clubs:
            print(f"GW{k}: not counted, no club can be judged ({cp} h save){left}")
            continue
        print(f"GW{k}: counted, {len(clubs)} clubs ({cp} h save){left}")
        rows_by_gw[k] = score_gw(ctx, k, clubs, seen)
    verdict, w, gws, results = judge(rows_by_gw)
    if results is None:
        need = LOOKS[0] if verdict == "PENDING" else LOOKS[1]
        note = "" if verdict == "PENDING" else f"The look at {LOOKS[0]} gameweeks was unclear. "
        print(f"{verdict}: {note}{len(gws)} of {need} gameweeks counted. No scores until then.")
        return 0
    print(f"\nGW{gws[0]}-{gws[-1]}, {len(gws)} gameweeks; version minus today's model, below zero = better:")
    for v, r in results.items():
        print(f"  {v:.0%} line-up: start-chance Brier {r['brier'][0]:+.5f} [{r['brier'][1]:+.5f}, {r['brier'][2]:+.5f}], "
              f"squared miss {r['xp'][0]:+.4f} [{r['xp'][1]:+.4f}, {r['xp'][2]:+.4f}]")
    print(f"{verdict}" + (f": the {w:.0%} version" if w else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
