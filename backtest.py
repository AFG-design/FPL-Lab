#!/usr/bin/env python3
"""Backtest the projection model: for each finished gameweek k, project it from
data before k only and compare with real points."""
import json, math, random, sys
from collections import defaultdict
from fplmodel import prepare, project

# Return bands, as in the OpenFPL paper (Groos 2025), so figures line up with published ones
BANDS = [("zero", "Didn't play"), ("blank", "Played, 2 pts or fewer"), ("ticker", "3-4 pts"), ("haul", "5+ pts")]


def band(pts, mins):
    if mins <= 0:
        return "zero"
    return "blank" if pts <= 2 else "ticker" if pts <= 4 else "haul"


def errors(rows):
    """rows: (predicted, actual, band). Overall and per-band MAE, RMSE and bias."""
    def stats(rs):
        n = len(rs)
        if not n:
            return {"n": 0, "mae": None, "rmse": None, "bias": None}
        return {"n": n, "mae": sum(abs(p - a) for p, a, _ in rs) / n,
                "rmse": math.sqrt(sum((p - a) ** 2 for p, a, _ in rs) / n),
                "bias": sum(p - a for p, a, _ in rs) / n}
    out = stats(rows)
    out["bands"] = {b: stats([r for r in rows if r[2] == b]) for b, _ in BANDS}
    return out


def corr(xs, ys):
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs); syy = sum((y - my) ** 2 for y in ys)
    if not sxx or not syy:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / math.sqrt(sxx * syy)


def head_to_head(rows):
    """rows: dicts with ours, fpl, pts, band. Both projections scored on the same players."""
    out = {"n": len(rows)}
    for key in ("ours", "fpl"):
        e = errors([(r[key], r["pts"], r["band"]) for r in rows])
        e["corr"] = corr([r[key] for r in rows], [r["pts"] for r in rows])
        out[key] = e
    return out


def _mins(ctx, pid, g):
    return ctx["pstats"].get(pid, {}).get(g, {}).get("minutes", 0)


def _in_pool(ctx, pid, k):
    """a-priori pool: anyone who played in the previous 3 gameweeks"""
    return any(_mins(ctx, pid, g) > 0 for g in range(k - 3, k))


def in_regular_pool(ctx, pid, k):
    """FL-163 reporting pool: recent players OR 5 starts in the previous 10 GWs
    OR 1,500 minutes in the immediately preceding season. Never uses GW k's result.
    Registration must be observed before k (a live row, including zero minutes, or
    the deadline status log). A new arrival without either is not yet observable.
    Missing starts/prior/season dates provide no evidence for that criterion.
    The 10-GW window deliberately includes blanks and sums starts in doubles.
    """
    gs = ctx["pstats"].get(pid, {})
    if _in_pool(ctx, pid, k):
        return True
    if not any(g < k for g in gs) and pid not in ctx.get("status_rows", {}).get(k, {}):
        return False
    if sum(gs.get(g, {}).get("starts", 0) for g in range(max(1, k - 10), k)) >= 5:
        return True
    pr = ctx.get("priors", {}).get(str(pid), {})
    dates = [f.get("kickoff_time") for f in ctx.get("fixtures", []) if f.get("kickoff_time")]
    if not dates or not pr.get("season"):
        return False
    first = min(dates)
    start_year = int(first[:4]) - (int(first[5:7]) < 7)
    return str(pr["season"])[:4] == str(start_year - 1) and pr.get("last_mins", 0) >= 1500


def regular_rows(ctx, k, pred, horizon=1):
    """Extra a-priori pool, also including its non-appearances. Missing actuals are
    skipped for 1 GW (coverage is unknown); horizon blanks count as zero as in the
    original horizon bench. An absent projection fails rather than hiding a player.
    """
    from fplmodel import POS
    rows = []
    for pid, e in ctx["elements"].items():
        if not in_regular_pool(ctx, pid, k):
            continue
        actual = ctx["pts_gw"].get(pid, {})
        if horizon == 1 and k not in actual:
            continue
        if pid not in pred:
            raise ValueError(f"regular pool: missing projection for player {pid} at GW{k}")
        rows.append((pid, POS[e["element_type"]], pred[pid], sum(actual.get(g, 0) for g in range(k, k + horizon))))
    return rows


def evaluate(ctx, gws, params=None, verbose=False):
    pred, act = [], []
    buckets = {}
    top_hits = []
    pool_rows, all_rows, regular = [], [], []
    for k in gws:
        res = project(ctx, k, horizon=1, params=dict(params or {}, use_flags=False))
        regular.extend((x, a, band(a, _mins(ctx, pid, k))) for pid, _, x, a in
                       regular_rows(ctx, k, {pid: r["xp"].get(k, 0.0) for pid, r in res["players"].items()}))
        rows = []
        for pid, r in res["players"].items():
            x = r["xp"].get(k, 0.0)
            a = ctx["pts_gw"].get(pid, {}).get(k)
            if a is None:
                continue
            bd = band(a, _mins(ctx, pid, k))
            all_rows.append((x, a, bd))
            if not _in_pool(ctx, pid, k):
                continue
            pool_rows.append((x, a, bd))
            pred.append(x)
            act.append(a)
            rows.append((x, a))
            b = min(8, int(x))
            s = buckets.setdefault(b, [0, 0.0, 0.0])
            s[0] += 1; s[1] += x; s[2] += a
        rows.sort(reverse=True)
        top = rows[:30]
        top_hits.append((k, sum(a for _, a in top) / len(top), sum(x for x, _ in top) / len(top)))
    n = len(pred)
    mae = sum(abs(p - a) for p, a in zip(pred, act)) / n
    rmse = math.sqrt(sum((p - a) ** 2 for p, a in zip(pred, act)) / n)
    mp, ma = sum(pred) / n, sum(act) / n
    cov = sum((p - mp) * (a - ma) for p, a in zip(pred, act))
    corr = cov / math.sqrt(sum((p - mp) ** 2 for p in pred) * sum((a - ma) ** 2 for a in act))
    out = {"n": n, "mae": mae, "rmse": rmse, "corr": corr, "bias": mp - ma,
           "buckets": {b: (c, px / c, pa / c) for b, (c, px, pa) in sorted(buckets.items())},
           "top30": top_hits, "pool": errors(pool_rows), "all": errors(all_rows), "regular": errors(regular)}
    if verbose:
        print(f"n={n} MAE={mae:.3f} RMSE={rmse:.3f} corr={corr:.3f} bias={mp-ma:+.3f}")
        for b, (c, px, pa) in out["buckets"].items():
            print(f"  xP {b}-{b+1}: n={c:4d} predicted {px:.2f} actual {pa:.2f}")
        for k, a, x in top_hits:
            print(f"  GW{k} top-30 projected: predicted {x:.2f} actual {a:.2f}")
        for key, label in (("pool", "Played in the last 3 GWs"), ("all", "Every player")):
            e = out[key]
            print(f"  {label}: n={e['n']} MAE={e['mae']:.3f} RMSE={e['rmse']:.3f}")
            for b, name in BANDS:
                x = e["bands"][b]
                if x["n"]:
                    print(f"    {name:24} n={x['n']:5d} RMSE={x['rmse']:.3f} MAE={x['mae']:.3f} bias={x['bias']:+.2f}")
        e = out["regular"]
        if e["n"]:
            print(f"  Second pool (regulars, report only): n={e['n']} MAE={e['mae']:.3f} RMSE={e['rmse']:.3f} bias={e['bias']:+.3f}")
        else:
            print("  Second pool (regulars, report only): no eligible observations")
    return out

def baseline(ctx, gws):
    """Average of each player's points over the previous 4 gameweeks."""
    pred, act = [], []
    pool_rows, all_rows = [], []
    for k in gws:
        for pid, pg in ctx["pts_gw"].items():
            if k not in pg:
                continue
            prev = [pg.get(g, 0) for g in range(max(1, k - 4), k)]
            x, a = sum(prev) / len(prev), pg[k]
            bd = band(a, _mins(ctx, pid, k))
            all_rows.append((x, a, bd))
            if not _in_pool(ctx, pid, k):
                continue
            pool_rows.append((x, a, bd))
            pred.append(x); act.append(a)
    n = len(pred); mp, ma = sum(pred) / n, sum(act) / n
    cov = sum((p - mp) * (a - ma) for p, a in zip(pred, act))
    corr = cov / math.sqrt(sum((p - mp) ** 2 for p in pred) * sum((a - ma) ** 2 for a in act))
    rmse = math.sqrt(sum((p - a) ** 2 for p, a in zip(pred, act)) / n)
    return {"n": n, "corr": corr, "rmse": rmse, "pool": errors(pool_rows), "all": errors(all_rows)}


def evaluate_horizons(ctx, gws, horizons=(1, 2, 3), params=None):
    """Accuracy 1, 2 and 3 gameweeks ahead. Each origin gameweek k is projected once (from data before k,
    horizon = max(horizons)); target k+h-1 is scored for each h. Every horizon is scored on the same target
    weeks (those in `gws`), over every player with a points entry that week. The Last-5 baseline is the mean of
    the player's points over the 5 gameweeks before the origin, i.e. what was known when the projection was made.
    Returns {h: {"model": errors + corr, "base": errors + corr}}."""
    hmax = max(horizons)
    gws = {t for t in gws if t - hmax + 1 >= 3}   # targets every horizon can reach from an origin of GW3+
    if not gws:
        return {}
    rows ={h: {"model": [], "base": []} for h in horizons}
    xs = {h: {"model": ([], []), "base": ([], [])} for h in horizons}
    for k in range(max(3, min(gws) - hmax + 1), max(gws) + 1):
        if not any(k + h - 1 in gws for h in horizons):
            continue
        res = project(ctx, k, horizon=hmax, params=dict(params or {}, use_flags=False))["players"]
        for pid, pg in ctx["pts_gw"].items():
            prev = [pg.get(g, 0) for g in range(max(1, k - 5), k)]
            b5 = sum(prev) / len(prev) if prev else 0.0
            xp = res[pid]["xp"] if pid in res else {}
            for h in horizons:
                t = k + h - 1
                if t not in gws or t not in pg:
                    continue
                a, bd = pg[t], band(pg[t], _mins(ctx, pid, t))
                for key, x in (("model", xp.get(t, 0.0)), ("base", b5)):
                    rows[h][key].append((x, a, bd))
                    xs[h][key][0].append(x); xs[h][key][1].append(a)
    out = {}
    for h in horizons:
        out[h] = {}
        for key in ("model", "base"):
            e = errors(rows[h][key])
            e["corr"] = corr(*xs[h][key])
            out[h][key] = e
    return out


# ---------------------------------------------------------------- minutes
def minutes_eval(ctx, gws, params=None):
    """Score the minutes part of the model directly, not through points.
    Rows: players whose club has exactly one fixture in GW k (doubles would need per-fixture starts, which the
    live data sums). Pools: 'pool' = played in the last 3 GWs (as evaluate()); 'all' = everyone with a fixture.
    Metrics: MAE and bias of expected minutes vs real minutes; Brier score of start chance vs started, and of
    60+ chance vs played 60+; and the same Brier for a no-skill reference (the pool's overall rate).
    Segments: position, back from injury/ban ('returning'), minutes-history length, flagged at deadline."""
    from fplmodel import POS
    nfx = defaultdict(int)
    for f in ctx["fixtures"]:
        if f["event"]:
            nfx[(f["team_h"], f["event"])] += 1; nfx[(f["team_a"], f["event"])] += 1
    seg = defaultdict(list)
    for k in gws:
        res = project(ctx, k, horizon=1, params=dict(params or {}, use_flags=False))["players"]
        for pid, r in res.items():
            e = ctx["elements"][pid]
            if nfx.get((e["team"], k)) != 1:
                continue
            s = ctx["pstats"].get(pid, {}).get(k)
            if s is None:
                continue
            row = (r["xmin"], s["minutes"], min(1.0, r["ps_next"]), 1.0 if s["starts"] > 0 else 0.0,
                   min(1.0, r["p60_next"]), 1.0 if s["minutes"] >= 60 else 0.0)
            pool = _in_pool(ctx, pid, k)
            for p_ in (("all",) + (("pool",) if pool else ()) + (("regular",) if in_regular_pool(ctx, pid, k) else ())):
                seg[(p_, "All", "all")].append(row)
                if p_ == "pool":
                    seg[(p_, "Position", POS[e["element_type"]])].append(row)
                    seg[(p_, "Back from absence", "returning" if r.get("returning") else "not returning")].append(row)
                    nh = r.get("n_hist", 0)
                    seg[(p_, "Usable history", "0 GWs" if nh == 0 else "1-2 GWs" if nh <= 2 else "3+ GWs")].append(row)
                    seg[(p_, "Gameweek", f"GW{k}")].append(row)
            if not pool and _mins(ctx, pid, k) > 0:   # played this week without playing in the last 3: the hard cases
                seg[("all", "Not in pool, played", "all")].append(row)
    out = {}
    for (p_, group, name), rows in seg.items():
        n = len(rows)
        rs = sum(r[3] for r in rows) / n; r6 = sum(r[5] for r in rows) / n
        out.setdefault(p_, {}).setdefault(group, {})[name] = {
            "n": n, "mae": sum(abs(r[0] - r[1]) for r in rows) / n,
            "rmse": math.sqrt(sum((r[0] - r[1]) ** 2 for r in rows) / n), "bias": sum(r[0] - r[1] for r in rows) / n,
            "brier_start": sum((r[2] - r[3]) ** 2 for r in rows) / n,
            "brier_60": sum((r[4] - r[5]) ** 2 for r in rows) / n,
            "ref_start": rs * (1 - rs), "ref_60": r6 * (1 - r6)}
    return out


# ---------------------------------------------------------------- scoring parts, one at a time
PARTS = [("mins", "Appearance"), ("goals", "Goals"), ("assists", "Assists"), ("cs", "Clean sheets"),
         ("gc", "Goals conceded"), ("saves", "Saves"), ("dc", "Def. contribution"), ("bonus", "Bonus"),
         ("cards", "Cards")]


def actual_parts(s, pos, scoring, dc_hit):
    """Real FPL points from each scoring part, from a player's live stats for one gameweek. Own goals and
    penalties saved/missed aren't projected, so they're left out (they're in total_points only)."""
    m = s["minutes"]
    return {
        "mins": (scoring["short_play"] if m > 0 else 0) + ((scoring["long_play"] - scoring["short_play"]) if m >= 60 else 0),
        "goals": s["goals_scored"] * scoring["goals_scored"][pos],
        "assists": s["assists"] * scoring["assists"],
        "cs": s["clean_sheets"] * scoring["clean_sheets"][pos],
        "gc": (s["goals_conceded"] // 2) * scoring["goals_conceded"][pos] if m > 0 else 0,
        "saves": (s["saves"] // 3) * scoring["saves"] if pos == "GKP" else 0,
        "dc": scoring["defensive_contribution"][pos] if dc_hit else 0,
        "bonus": s["bonus"],
        "cards": -s["yellow_cards"] + scoring["red_cards"] * s["red_cards"],
    }


def parts_eval(ctx, gws, params=None, team_at=None):
    """Each scoring part judged on its own: projected points from that part (raw, BEFORE the final calibration
    xP = cal_slope * raw + cal_int * P(appears)) against real points from it. A part can be badly off while the
    total looks fine, because the calibration evens out level errors (e.g. DC chance too low, appearance too high).
    Rows: pool players (played in the last 3 GWs), weeks where his club has exactly one fixture (doubles sum
    the stats). team_at: archive seasons' club at each GW (bench.py). Returns {segment: {part: stats}} with
    segments all / GKP / DEF / MID / FWD / top 30 projected each GW; stats: pred, act (means), ratio (act/pred),
    slope (real per projected: 1 = right spread), corr, mse."""
    from fplmodel import POS
    nfx = defaultdict(int)
    for f in ctx["fixtures"]:
        if f["event"]:
            nfx[(f["team_h"], f["event"])] += 1; nfx[(f["team_a"], f["event"])] += 1
    rows = []
    for k in gws:
        cx = ctx
        if team_at:
            cx = dict(ctx)
            cx["elements"] = {pid: dict(e, team=team_at(pid, k) or e["team"]) for pid, e in ctx["elements"].items()}
        res = project(cx, k, horizon=1, params=dict(params or {}, use_flags=False))["players"]
        week = []
        for pid, r in res.items():
            e = cx["elements"][pid]
            s = cx["pstats"].get(pid, {}).get(k)
            if s is None or nfx.get((e["team"], k)) != 1 or not _in_pool(cx, pid, k):
                continue
            pos = POS[e["element_type"]]
            d = r["detail"].get(k, {})
            week.append({"pos": pos, "xp": r["xp"].get(k, 0.0), "pred": {p: d.get(p, 0.0) for p, _ in PARTS},
                         "act": actual_parts(s, pos, cx["scoring"], cx["dc_hit"].get(pid, {}).get(k, False))})
        for i, row in enumerate(sorted(week, key=lambda r: -r["xp"])):
            row["top30"] = i < 30
        rows += week
    segs = {"all": rows, "top 30": [r for r in rows if r["top30"]]}
    for pos in ("GKP", "DEF", "MID", "FWD"):
        segs[pos] = [r for r in rows if r["pos"] == pos]
    out = {}
    for name, rs in segs.items():
        n = len(rs)
        if not n:
            continue
        out[name] = {"n": n}
        for part, _ in PARTS:
            xs = [r["pred"][part] for r in rs]; ys = [r["act"][part] for r in rs]
            mx, my = sum(xs) / n, sum(ys) / n
            sxx = sum((x - mx) ** 2 for x in xs); syy = sum((y - my) ** 2 for y in ys)
            sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
            out[name][part] = {
                "pred": mx, "act": my, "ratio": my / mx if abs(mx) > 1e-9 else None,
                "slope": sxy / sxx if sxx > 1e-12 else None,
                "corr": sxy / math.sqrt(sxx * syy) if sxx > 1e-12 and syy > 1e-12 else None,
                "mse": sum((x - y) ** 2 for x, y in zip(xs, ys)) / n}
    return out


def print_parts(pt, title):
    print(title)
    print("  real / projected per player-week (1.00 = right level); ratios off by 15%+ marked *; parts under 0.02 pts/week shown as –")
    segs = [s for s in ("all", "GKP", "DEF", "MID", "FWD", "top 30") if s in pt]
    print(f"  {'Part':18}" + "".join(f"{s:>9}" for s in segs))
    for part, label in PARTS:
        cells = []
        for sname in segs:
            x = pt[sname][part]
            if x["ratio"] is None or abs(x["pred"]) < 0.02:
                cells.append(f"{'–':>9}")
            else:
                cells.append(f"{x['ratio']:8.2f}" + ("*" if abs(x["ratio"] - 1) >= 0.15 else " "))
        print(f"  {label:18}" + "".join(cells))
    a = pt.get("all")
    if a:
        print("  all players, projected / real / corr: " + "; ".join(
            f"{label} {a[p]['pred']:.2f}/{a[p]['act']:.2f}/{_f(a[p]['corr'], '.2f')}" for p, label in PARTS))


# ---------------------------------------------------------------- proper scores per part (FL-161)
# Each scoring part judged with a proper score on its own raw projection (before the final calibration), so a change
# aimed at one part can be tested on that part with more power than total points give. Lower is better for every
# score. (key, label, score name). The five asked for in FL-161 first; dc, bonus and saves are there so every part the
# targeted-change rule names has a score (bonus and saves are counts the model gives as expected points, not
# probabilities, so they get squared error, which is proper for an expected value).
SCORES = [("cs", "Clean sheets", "log-loss"), ("start", "Start chance", "Brier"), ("p60", "60+ minutes", "Brier"),
          ("goals", "Goals", "Poisson dev."), ("assists", "Assists", "Poisson dev."),
          ("dc", "Def. contribution", "Brier"), ("bonus", "Bonus", "sq. error"), ("saves", "Saves", "sq. error")]
_EPS = 1e-6   # probabilities clipped to [eps, 1 - eps] and Poisson means floored at eps: a 0 forecast that comes off
              # scores -ln(1e-6) = 13.8, a large but finite penalty, so one row can't make the mean infinite
_NFX = {}


def _one_fixture(ctx):
    """{(team, gw): fixture count}, cached per fixture list."""
    key = id(ctx["fixtures"])
    if key not in _NFX:
        nfx = defaultdict(int)
        for f in ctx["fixtures"]:
            if f["event"]:
                nfx[(f["team_h"], f["event"])] += 1; nfx[(f["team_a"], f["event"])] += 1
        _NFX[key] = nfx
    return _NFX[key]


def _logloss(p, y):
    p = min(1 - _EPS, max(_EPS, p))
    return -math.log(p if y else 1 - p)


def _poisson_dev(mu, y):
    mu = max(_EPS, mu)
    return 2 * ((y * math.log(y / mu) if y > 0 else 0.0) - (y - mu))


def part_scores(cx, k, res, pool=_in_pool):
    """Proper score of each part for every pool player (played in the last 3 GWs) whose club has exactly one fixture
    in GW k, from one 1-GW projection (res: project()["players"]). Doubles are left out, as in parts_eval: the live
    stats sum both matches, so a per-match chance can't be scored. Returns {pid: {key: loss}}.
    The model's chances come out of its raw points (detail = chance x points for that event), so a position that
    scores nothing for a part (forwards' clean sheets, keepers' DC) has no chance to score and is left out of it.
    Missing data: a player with no live stats for GW k, or no projection, is skipped (not scored as 0); the two
    variants a bench compares are paired on the players both scored, so a skip can't favour either."""
    from fplmodel import POS
    nfx, sc, out = _one_fixture(cx), cx["scoring"], {}
    for pid, r in res.items():
        e = cx["elements"][pid]
        s = cx["pstats"].get(pid, {}).get(k)
        if s is None or nfx.get((e["team"], k)) != 1 or not pool(cx, pid, k):
            continue
        pos = POS[e["element_type"]]
        d = r["detail"].get(k, {})
        row = {"start": (min(1.0, r["ps_next"]) - (1.0 if s["starts"] > 0 else 0.0)) ** 2,
               "p60": (min(1.0, r["p60_next"]) - (1.0 if s["minutes"] >= 60 else 0.0)) ** 2,
               "goals": _poisson_dev(d.get("goals", 0.0) / sc["goals_scored"][pos], s["goals_scored"]),
               "assists": _poisson_dev(d.get("assists", 0.0) / sc["assists"], s["assists"]),
               "bonus": (d.get("bonus", 0.0) - s["bonus"]) ** 2}
        if sc["clean_sheets"][pos]:
            row["cs"] = _logloss(d.get("cs", 0.0) / sc["clean_sheets"][pos], s["clean_sheets"] > 0)
        if sc["defensive_contribution"][pos]:
            row["dc"] = (min(1.0, d.get("dc", 0.0) / sc["defensive_contribution"][pos])
                         - (1.0 if cx["dc_hit"].get(pid, {}).get(k, False) else 0.0)) ** 2
        if pos == "GKP":
            row["saves"] = (d.get("saves", 0.0) - (s["saves"] // 3) * sc["saves"]) ** 2
        out[pid] = row
    return out


def mean_scores(by_gw):
    """{gw: {pid: {key: loss}}} -> {key: (mean loss per player-week, n)}."""
    tot, cnt = defaultdict(float), defaultdict(int)
    for rows in by_gw.values():
        for row in rows.values():
            for key, v in row.items():
                tot[key] += v; cnt[key] += 1
    return {key: (tot[key] / cnt[key], cnt[key]) for key, _, _ in SCORES if cnt[key]}


def scores_ci(base, cand, n=2000, seed=1):
    """Paired bootstrap 95% interval of cand - base mean loss for each part. base / cand: {season: {gw: {pid: {key:
    loss}}}}; pass one season for a per-season interval, several to pool. Gameweeks are resampled with replacement
    within each season (each keeps its own number of weeks), then the resampled weeks of all seasons are pooled and
    the difference is total loss difference / total player-weeks, so every player-week counts once. Rows are paired
    on (gw, player) present in both. Returns {key: (mean diff, lo, hi, n player-weeks)}; negative = cand better."""
    out = {}
    for key, _, _ in SCORES:
        per = []   # per season: [(sum of diffs, count) per gw]
        for s in base:
            a, b = base[s], cand.get(s, {})
            weeks = []
            for g in sorted(set(a) & set(b)):
                ds = [b[g][p][key] - a[g][p][key] for p in a[g] if p in b[g] and key in a[g][p] and key in b[g][p]]
                if ds:
                    weeks.append((sum(ds), len(ds)))
            if weeks:
                per.append(weeks)
        if not per:
            continue
        tn = sum(c for w in per for _, c in w)
        rng = random.Random(seed)
        means = []
        for _ in range(n):
            sd = sc = 0.0
            for w in per:
                for _ in w:
                    x, c = w[rng.randrange(len(w))]
                    sd += x; sc += c
            means.append(sd / sc)
        means.sort()
        out[key] = (sum(x for w in per for x, _ in w) / tn, means[int(0.025 * n)], means[int(0.975 * n) - 1], tn)
    return out


def fmt_scores(name, m):
    return f"  part scores   {name:<16} " + " ".join(
        f"{label} {m[key][0]:.4f}" for key, label, _ in SCORES if key in m)


def fmt_scores_ci(ci, indent="  "):
    """One line per part: score name, cand - base [95% CI], and 'better' / 'worse' when the interval is clear of 0."""
    lines = []
    for key, label, kind in SCORES:
        if key not in ci:
            continue
        d, lo, hi, n = ci[key]
        verdict = "better" if hi < 0 else "worse" if lo > 0 else "~0"
        lines.append(f"{indent}{label:18} {kind:13} {d:+.5f} [{lo:+.5f}, {hi:+.5f}] {verdict:6} (n={n})")
    return lines


def print_minutes(mn, title):
    print(title)
    print(f"  {'Pool':5} {'Segment':20} {'':16} {'n':>5} {'xMin MAE':>9} {'RMSE':>6} {'bias':>6} {'Brier st':>9} {'Brier 60':>9}")
    for p_ in ("pool", "all", "regular"):
        for group, names in mn.get(p_, {}).items():
            for name in sorted(names):
                s = names[name]
                print(f"  {p_:5} {group:20} {name:16} {s['n']:5d} {s['mae']:9.2f} {s['rmse']:6.2f} {s['bias']:+6.1f} "
                      f"{s['brier_start']:9.4f} {s['brier_60']:9.4f}")


# ---------------------------------------------------------------- segment breakdown
PRICE_BANDS = [("<£5.0m", 0, 50), ("£5.0–6.9m", 50, 70), ("£7.0–9.9m", 70, 100), ("£10m+", 100, 10 ** 6)]
TOP_XP_BANDS = [("xP >= 3.5", 3.5), ("xP >= 5.0", 5.0)]
XP_BANDS = [("0–2", float("-inf"), 2), ("2–3", 2, 3), ("3–4", 3, 4), ("4–5", 4, 5), ("5+", 5, float("inf"))]   # --bucketed   # cumulative top-end calibration check; omitted if empty
COMPARE_MAE, COMPARE_BIAS, COMPARE_N = 0.05, 0.2, 30   # --compare flags a segment past these with n >= 30


def _flagged_at(status_log, k):
    """{pid: True} for players flagged at GW k's deadline (status != 'a' or chance < 100), from the status log.
    None when the log has no entry for k: the flag is unknown, not 'unflagged'."""
    rows = (status_log or {}).get("gws", {}).get(str(k))
    if rows is None:
        return None
    return {int(pid) for pid, (st, ch) in rows.items() if st != "a" or (ch is not None and ch < 100)}


def segments(ctx, gws, params=None, flag_log=None, rows_out=None):
    """Error by segment, on the same players and projections as evaluate() (pool: played in the last 3 GWs).
    flag_log: status log used only to label players flagged at each deadline (None: that split is skipped).
    rows_out: a list to append every pool row to as [gw, pid, xp, actual], so --compare can score the
    projection-picked segments on one run's members in both runs (paired_projected).
    Price is today's price from the bootstrap, not the price at each deadline (the API keeps no history of it).
    Returns {segment group: {segment name: {n, mae, corr, bias}}}."""
    from fplmodel import POS
    E = ctx["elements"]
    seg = {}

    def add(group, name, x, a):
        seg.setdefault(group, {}).setdefault(name, ([], []))
        seg[group][name][0].append(x); seg[group][name][1].append(a)

    for k in gws:
        res = project(ctx, k, horizon=1, params=dict(params or {}, use_flags=False))
        flagged = _flagged_at(flag_log, k) if flag_log else None
        rows = []
        for pid, r in res["players"].items():
            x = r["xp"].get(k, 0.0)
            a = ctx["pts_gw"].get(pid, {}).get(k)
            if a is None or not _in_pool(ctx, pid, k):
                continue
            rows.append((x, a, pid))
            if rows_out is not None:
                rows_out.append([k, pid, x, a])
            e = E[pid]
            add("All", "all", x, a)
            add("Position", POS[e["element_type"]], x, a)
            c = e["now_cost"]
            add("Price (today's)", next(n for n, lo, hi in PRICE_BANDS if lo <= c < hi), x, a)
            if flag_log is not None:
                add("Flag at deadline", "unknown (no log for GW)" if flagged is None
                    else "flagged" if pid in flagged else "unflagged", x, a)
            for label, lo in TOP_XP_BANDS:
                if x >= lo:
                    add("Projected xP", label, x, a)
            add("Last-season prior", "has prior" if r.get("has_prior") else "no prior", x, a)
            add("Gameweek", f"GW{k}", x, a)
        rows.sort(key=lambda t: (t[0], t[1]), reverse=True)   # same order as evaluate()'s top 30
        for x, a, _ in rows[:30]:
            add("Top 30 projected", "top 30 each GW", x, a)
    out = {}
    for group, names in seg.items():
        out[group] = {}
        for name, (xs, ys) in names.items():
            n = len(xs)
            out[group][name] = {"n": n, "mae": sum(abs(p - q) for p, q in zip(xs, ys)) / n,
                                "corr": corr(xs, ys), "bias": sum(p - q for p, q in zip(xs, ys)) / n}
    return out


GROUP_ORDER = ["All", "Position", "Price (today's)", "Price (at arrival)", "Flag at deadline", "Top 30 projected",
               "Projected xP", "Position x xP band", "Last-season prior", "Gameweek"]
NAME_ORDER = {"Position": ["GKP", "DEF", "MID", "FWD"], "Price (today's)": [b[0] for b in PRICE_BANDS],
              "Flag at deadline": ["flagged", "unflagged", "unknown (no log for GW)"],
              "Price (at arrival)": [b[0] for b in PRICE_BANDS] + ["unknown"],
              "Projected xP": [b[0] for b in TOP_XP_BANDS],
              "Position x xP band": [f"{p} {b}" for p in ("GKP", "DEF", "MID", "FWD") for b, _, _ in XP_BANDS]}


def _ordered(seg):
    for group in GROUP_ORDER + [g for g in seg if g not in GROUP_ORDER]:
        names = seg.get(group, {})
        order = NAME_ORDER.get(group, [])
        for name in [n for n in order if n in names] + sorted(n for n in names if n not in order):
            yield group, name, names[name]


def _f(v, fmt):
    return "–" if v is None else format(v, fmt)


def print_segments(seg, title):
    print(title)
    print(f"  {'Segment':20} {'':24} {'n':>5} {'MAE':>6} {'corr':>6} {'bias':>6}")
    last = None
    for group, name, s in _ordered(seg):
        print(f"  {group if group != last else '':20} {name:24} {s['n']:5d} {_f(s['mae'], '6.3f')} "
              f"{_f(s['corr'], '6.3f')} {_f(s['bias'], '+6.2f')}")
        last = group


PROJECTED_GROUPS = ("Top 30 projected", "Projected xP", "Position x xP band")   # segments whose members the projection itself picks


def _stats(pairs):
    n = len(pairs)
    xs, ys = [p for p, _ in pairs], [q for _, q in pairs]
    return {"n": n, "mae": sum(abs(p - q) for p, q in pairs) / n, "corr": corr(xs, ys),
            "bias": sum(p - q for p, q in pairs) / n}


def paired_projected(rows_a, rows_b):
    """The projection-picked segments, scored in both runs on the BASE run's members: base top 30 each GW and base
    xP bands. Picking members per run lets a rescale that pulls new players into a band read as that band getting
    worse when nothing changed for the players already in it. Rows are [gw, pid, xp, actual] (segments(rows_out=)),
    or [gw, pid, pos, price, xp, actual] from --bucketed.
    Returns ({group: {name: (base stats, new stats)}}, number of base rows missing from the new run)."""
    new = {(r[0], r[1]): r[-2] for r in rows_b}   # rows start [gw, pid] and end [xp, actual] (--bucketed adds pos, price)
    by_gw = defaultdict(list)
    pos = {(r[0], r[1]): r[2] for r in rows_a if len(r) == 6}   # --bucketed rows carry the position
    for r in rows_a:
        by_gw[r[0]].append((r[-2], r[-1], r[1]))
    members = defaultdict(list)
    for k, rows in by_gw.items():
        rows.sort(key=lambda t: (t[0], t[1]), reverse=True)   # the same order as segments()
        for i, (x, a, pid) in enumerate(rows):
            if i < 30:
                members[("Top 30 projected", "top 30 each GW")].append((k, pid, x, a))
            for label, lo in TOP_XP_BANDS:
                if x >= lo:
                    members[("Projected xP", label)].append((k, pid, x, a))
            if (k, pid) in pos:
                band = next(n for n, lo, hi in XP_BANDS if lo <= x < hi)
                members[("Position x xP band", f"{pos[(k, pid)]} {band}")].append((k, pid, x, a))
    out, missing = {}, 0
    for (group, name), ms in members.items():
        kept = [(x, new[(k, pid)], a) for k, pid, x, a in ms if (k, pid) in new]
        missing += len(ms) - len(kept)
        if kept:
            out.setdefault(group, {})[name] = (_stats([(x, a) for x, _, a in kept]), _stats([(y, a) for _, y, a in kept]))
    return out, missing


def _compare_segments(sa, segs_b, rows_a, rows_b):
    """Print per-segment deltas (new − base); return the flagged segment labels. With both runs' rows, the
    projection-picked segments are scored on the base run's members in both (paired_projected)."""
    print(f"  {'Segment':20} {'':24} {'n':>5} {'ΔMAE':>7} {'Δcorr':>7} {'Δbias':>7}")
    flagged, last = [], None
    if rows_a is not None and rows_b is not None:
        paired, missing = paired_projected(rows_a, rows_b)
        sa = {g: n for g, n in sa.items() if g not in PROJECTED_GROUPS}
        segs_b = {g: n for g, n in segs_b.items() if g not in PROJECTED_GROUPS}
        for group, names in paired.items():
            for name, (pa_, pb_) in names.items():
                sa.setdefault(group, {})[name] = pa_
                segs_b.setdefault(group, {})[name] = pb_
        print(f"  {', '.join(PROJECTED_GROUPS)}: paired on the base run's members (same players in both runs)"
              + (f"; {missing} base rows missing from the new run, left out" if missing else ""))
    else:
        print(f"  {', '.join(PROJECTED_GROUPS)}: each run's own members (a file has no rows, written before paired "
              "segments), so a rescale that moves players across a threshold can trip them on membership alone")
    for group, name, b in _ordered(segs_b):
        a = sa.get(group, {}).get(name)
        if a is None:
            print(f"  {group if group != last else '':20} {name:24} {b['n']:5d}   (not in base)")
            last = group
            continue
        dm, db = b["mae"] - a["mae"], b["bias"] - a["bias"]
        dc = None if a["corr"] is None or b["corr"] is None else b["corr"] - a["corr"]
        n = min(a["n"], b["n"])
        why = [w for w, hit in (("MAE worse", dm > COMPARE_MAE), ("bias moved", abs(db) > COMPARE_BIAS)) if hit]
        bad = n >= COMPARE_N and why
        if bad:
            flagged.append(f"{group} / {name} ({', '.join(why)})")
        print(f"  {group if group != last else '':20} {name:24} {b['n']:5d} {dm:+7.3f} {_f(dc, '+7.3f')} {db:+7.3f}"
              + (f"   <-- {', '.join(why)}" if bad else ""))
        last = group
    for group, names in sa.items():
        for name in names:
            if name not in segs_b.get(group, {}):
                print(f"  {group} / {name}: in base only")
    return flagged


def compare(base_path, new_path):
    """Print per-segment deltas (new − base) and flag segments with n >= 30 where MAE worsens by more than 0.05
    or bias moves by more than 0.2. Returns the number of flagged segments."""
    A, B = json.load(open(base_path)), json.load(open(new_path))
    if "seasons" in A or "seasons" in B:
        return _compare_bucketed(A, B)
    for key in ("status_log", "flag_log"):
        if A.get(key) != B.get(key):
            print(f"Warning: {key} differs ({A.get(key)} vs {B.get(key)}): the runs are not like for like")
    ha, hb = A["headline"], B["headline"]
    print(f"Headline: corr {ha['corr']:.4f} -> {hb['corr']:.4f} ({hb['corr'] - ha['corr']:+.4f}), "
          f"MAE {ha['mae']:.4f} -> {hb['mae']:.4f} ({hb['mae'] - ha['mae']:+.4f}), "
          f"bias {ha['bias']:+.3f} -> {hb['bias']:+.3f}")
    flagged = _compare_segments(A["segments"], B["segments"], A.get("rows"), B.get("rows"))
    ma, mb = A.get("minutes"), B.get("minutes")
    if ma and mb:
        print(f"Minutes (one-fixture weeks; Brier: lower is better)")
        print(f"  {'Pool':5} {'Segment':20} {'':16} {'n':>5} {'xMin MAE':>17} {'Brier start':>19} {'Brier 60+':>19}")
        for p_ in ("pool", "all"):
            for group, names in mb.get(p_, {}).items():
                for name in sorted(names):
                    b, a = names[name], ma.get(p_, {}).get(group, {}).get(name)
                    if not a:
                        continue
                    print(f"  {p_:5} {group:20} {name:16} {b['n']:5d} {a['mae']:7.2f}->{b['mae']:6.2f} {b['mae']-a['mae']:+5.2f}"
                          f" rmse {a.get('rmse', float('nan')):5.2f}->{b.get('rmse', float('nan')):5.2f}"
                          f" {a['brier_start']:.4f}->{b['brier_start']:.4f} {a['brier_60']:.4f}->{b['brier_60']:.4f}")
    pa, pb = A.get("parts"), B.get("parts")
    if pa and pb:
        print("Scoring parts (raw, before calibration): real/projected ratio and squared error, base -> new")
        for sname in ("all", "GKP", "DEF", "MID", "FWD", "top 30"):
            a_, b_ = pa.get(sname), pb.get(sname)
            if not a_ or not b_:
                continue
            cells = []
            for part, label in PARTS:
                x, y = a_[part], b_[part]
                if x["ratio"] is None or y["ratio"] is None or abs(x["pred"]) < 0.02:
                    continue
                if abs(y["ratio"] - x["ratio"]) >= 0.02 or abs(y["mse"] - x["mse"]) >= 0.001:
                    cells.append(f"{label} {x['ratio']:.2f}->{y['ratio']:.2f} (mse {y['mse'] - x['mse']:+.3f})")
            print(f"  {sname:7} " + ("; ".join(cells) if cells else "no part moved"))
    sa_, sb_ = A.get("part_scores"), B.get("part_scores")
    if sa_ and sb_:   # FL-161; files written before it have none, and the block is skipped (said below)
        print("Proper scores per part (raw, before calibration; this season only, paired over (GW, player), bootstrap "
              "over GWs; negative = new better). The deciding pooled interval over past seasons is in bench.py.")
        for line in fmt_scores_ci(scores_ci({"this": sa_}, {"this": sb_}), indent="  "):
            print(line)
    elif sa_ or sb_:
        print("Proper scores per part: only one file has them (written before FL-161), so no paired interval")
    if flagged:
        print(f"{len(flagged)} segment(s) past the limits (MAE +{COMPARE_MAE}, bias ±{COMPARE_BIAS}, n >= {COMPARE_N}): "
              + "; ".join(flagged))
    else:
        print(f"No segment past the limits (MAE +{COMPARE_MAE}, bias ±{COMPARE_BIAS}, n >= {COMPARE_N}).")
    return len(flagged)


def _compare_bucketed(A, B):
    """--compare on two --bucketed --json files: the segment checks for each past season both files hold."""
    if "seasons" not in A or "seasons" not in B:
        raise SystemExit("--compare: one file is from --bucketed and the other is not; compare like with like")
    flagged = []
    for season in [s for s in A["seasons"] if s in B["seasons"]]:
        sa, sb = A["seasons"][season].get("segments"), B["seasons"][season].get("segments")
        print(f"Season {season}: total xP MAE {A['seasons'][season]['xp']['mae']:.4f} -> "
              f"{B['seasons'][season]['xp']['mae']:.4f}, bias {A['seasons'][season]['xp']['bias']:+.3f} -> "
              f"{B['seasons'][season]['xp']['bias']:+.3f}")
        if sa is None or sb is None:
            print("  no segments in a file (written before --bucketed had them): segment checks skipped for this season")
            continue
        flagged += [f"{season} {f}" for f in _compare_segments(
            sa, sb, (A.get("rows") or {}).get(season), (B.get("rows") or {}).get(season))]
    for season in set(A["seasons"]) ^ set(B["seasons"]):
        print(f"Season {season}: in one file only, not compared")
    if flagged:
        print(f"{len(flagged)} segment(s) past the limits (MAE +{COMPARE_MAE}, bias ±{COMPARE_BIAS}, n >= {COMPARE_N}): "
              + "; ".join(flagged))
    else:
        print(f"No segment past the limits (MAE +{COMPARE_MAE}, bias ±{COMPARE_BIAS}, n >= {COMPARE_N}).")
    return len(flagged)


# ---------------------------------------------------------------- bucketed four-area backtest (FL-235)
BUCKETED_SEASONS = ("2024-25", "2025-26")


def _ranks(v):
    """Average ranks for ties (0-indexed), matching bench._ranks."""
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        avg = (i + j) / 2.0
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def spearman(xs, ys):
    """Spearman rank correlation with average ranks for ties, or None if undefined."""
    if len(xs) < 3 or len(xs) != len(ys):
        return None
    return corr(_ranks(xs), _ranks(ys))


def collect_bucketed_season(season, params=None, gws=range(4, 39)):
    """Collect raw per-observation records for one archive season (no pooling, no cross-season state).

    Missing/late/ambiguous inputs:
    - Archive CSVs and raw/bootstrap.json (for game_config scoring) are loaded via bench._season(); missing files
      raise loudly.
    - Betting odds come from odds/archive/<season>.json; if absent, bench._season() prints a warning and runs
      odds-free.
    - Archive seasons carry no historical injury flags, so projections run with use_flags=False (as bench.py does).
    - Single-fixture pool rows only are scored for Minutes, Player CS and Goals & Assists (doubles sum stats across
      two matches). Players missing live stats in GW k, or fixtures without final scores for Team CS, are skipped
      rather than silently scored as 0.
    """
    import bench  # lazy import: bench.py imports backtest at top level
    from fplmodel import DEFAULTS, POS

    P = {**DEFAULTS, **(params or {})}
    ctx, team_at = bench._season(season, P.get("archive_dc_backfill"))
    nfx = _one_fixture(ctx)
    sc = ctx["scoring"]
    cs_k = P["cs_k"]

    minutes, team_cs, player_cs, ga = [], [], [], []
    xp_by_gw, seg_rows = {}, []
    for k in gws:
        cx = dict(ctx)
        cx["elements"] = {pid: dict(e, team=team_at(pid, k) or e["team"]) for pid, e in ctx["elements"].items()}
        cx["team_gw_xg"] = bench._xg_at(ctx, team_at, k)
        proj = project(cx, k, horizon=1, params=dict(params or {}, use_flags=False))
        res = proj["players"]

        # Team clean sheets: match each projected fixture (tid, opp, home) to its finished score in GW k.
        fx_cs = defaultdict(list)
        for f in cx["fixtures"]:
            if f.get("event") != k or f.get("team_h_score") is None or f.get("team_a_score") is None:
                continue
            fx_cs[(f["team_h"], f["team_a"], True)].append(1.0 if f["team_a_score"] == 0 else 0.0)
            fx_cs[(f["team_a"], f["team_h"], False)].append(1.0 if f["team_h_score"] == 0 else 0.0)
        used = defaultdict(int)
        for tid, by_gw in proj["upcoming"].items():
            for opp, home, _mf, ma_, _fdr in by_gw.get(k, ()):
                key = (tid, opp, home)
                idx = used[key]
                if idx < len(fx_cs.get(key, ())):
                    used[key] = idx + 1
                    pcs = min(1.0, max(0.0, math.exp(-cs_k * ma_)))
                    team_cs.append((pcs, fx_cs[key][idx]))

        gw_xp = []
        for pid, r in res.items():
            if not _in_pool(cx, pid, k):
                continue
            a = cx["pts_gw"].get(pid, {}).get(k)
            if a is not None:
                gw_xp.append((pid, r["xp"].get(k, 0.0), float(a)))
                e_ = cx["elements"][pid]   # segment rows: price is the price at arrival (archive.py, FL-030)
                seg_rows.append([k, pid, POS[e_["element_type"]], e_.get("now_cost"), r["xp"].get(k, 0.0), float(a)])
            e = cx["elements"][pid]
            s = cx["pstats"].get(pid, {}).get(k)
            if s is None or nfx.get((e["team"], k)) != 1:
                continue
            pos = POS[e["element_type"]]
            d = r["detail"].get(k, {})

            # Area 1: minutes (>0 mins, >=60 mins, xMin)
            if r.get("p_play_next") is not None:
                p_play = min(1.0, max(0.0, r["p_play_next"]))
            elif r.get("start_next") is not None and r.get("sub_next") is not None:
                p_play = min(1.0, max(0.0, r["start_next"] + r["sub_next"]))
            else:
                raise ValueError(f"GW{k} player {pid}: projection missing p_play_next and start_next/sub_next")
            y_play = 1.0 if s["minutes"] > 0 else 0.0
            p60 = min(1.0, max(0.0, r["p60_next"]))
            y60 = 1.0 if s["minutes"] >= 60 else 0.0
            minutes.append((p_play, y_play, p60, y60, float(r["xmin"]), float(s["minutes"])))

            # Area 2: player clean sheets (positions that score CS points)
            if sc["clean_sheets"][pos]:
                p_pcs = min(1.0, max(0.0, d.get("cs", 0.0) / sc["clean_sheets"][pos]))
                player_cs.append((p_pcs, 1.0 if s["clean_sheets"] > 0 else 0.0))

            # Area 3: goals & assists (expected counts vs actual counts)
            eg = d.get("goals", 0.0) / sc["goals_scored"][pos]
            ea = d.get("assists", 0.0) / sc["assists"]
            ga.append((eg, float(s["goals_scored"]), ea, float(s["assists"])))

        if gw_xp:
            xp_by_gw[k] = gw_xp

    return {
        "season": season,
        "gws": list(gws),
        "minutes": minutes,
        "team_cs": team_cs,
        "player_cs": player_cs,
        "ga": ga,
        "xp_by_gw": xp_by_gw,
        "seg_rows": seg_rows,
    }


def _err_stats(pairs):
    n = len(pairs)
    if not n:
        return {"n": 0, "rmse": None, "mae": None, "bias": None}
    return {
        "n": n,
        "rmse": math.sqrt(sum((p - a) ** 2 for p, a in pairs) / n),
        "mae": sum(abs(p - a) for p, a in pairs) / n,
        "bias": sum(p - a for p, a in pairs) / n,
    }


def bucketed_segments(rows):
    """Past-season error by segment, the same {group: {name: {n, mae, corr, bias}}} shape as segments().
    rows: [gw, pid, pos, price at arrival (tenths, None if unknown), xp, actual]. Missing price goes to its own
    'unknown' bucket rather than a guessed band. Top 30 uses segments()'s order (xp, then actual, high first)."""
    groups = defaultdict(lambda: defaultdict(list))
    by_gw = defaultdict(list)
    for k, pid, pos, cost, x, a in rows:
        g = groups
        g["Position"][pos].append((x, a))
        price = "unknown" if cost is None else next(n for n, lo, hi in PRICE_BANDS if lo <= cost < hi)
        g["Price (at arrival)"][price].append((x, a))
        for label, lo in TOP_XP_BANDS:
            if x >= lo:
                g["Projected xP"][label].append((x, a))
        band = next(n for n, lo, hi in XP_BANDS if lo <= x < hi)
        g["Position x xP band"][f"{pos} {band}"].append((x, a))
        by_gw[k].append((x, a))
    for k, rs in by_gw.items():
        rs.sort(reverse=True)
        groups["Top 30 projected"]["top 30 each GW"].extend(rs[:30])
    return {g: {n: _stats(ps) for n, ps in names.items()} for g, names in groups.items()}


def summarize_bucketed(obs):
    """Compute all four bucketed areas directly from one observation bundle (one season or pooled raw rows)."""
    # 1. Minutes
    mn = obs["minutes"]
    n_mn = len(mn)
    if n_mn:
        min_out = {
            "n": n_mn,
            "play_brier": sum((p - y) ** 2 for p, y, _, _, _, _ in mn) / n_mn,
            "play_cal": sum(p - y for p, y, _, _, _, _ in mn) / n_mn,
            "p60_brier": sum((p6 - y6) ** 2 for _, _, p6, y6, _, _ in mn) / n_mn,
            "p60_cal": sum(p6 - y6 for _, _, p6, y6, _, _ in mn) / n_mn,
            "xmin_mae": sum(abs(xm - am) for _, _, _, _, xm, am in mn) / n_mn,
            "xmin_rmse": math.sqrt(sum((xm - am) ** 2 for _, _, _, _, xm, am in mn) / n_mn),
        }
    else:
        min_out = {"n": 0, "play_brier": None, "play_cal": None, "p60_brier": None, "p60_cal": None,
                   "xmin_mae": None, "xmin_rmse": None}

    # 2. Clean sheets
    tcs, pcs = obs["team_cs"], obs["player_cs"]
    cs_out = {
        "team_n": len(tcs),
        "team_brier": sum((p - y) ** 2 for p, y in tcs) / len(tcs) if tcs else None,
        "team_logloss": sum(_logloss(p, bool(y)) for p, y in tcs) / len(tcs) if tcs else None,
        "player_n": len(pcs),
        "player_brier": sum((p - y) ** 2 for p, y in pcs) / len(pcs) if pcs else None,
        "player_logloss": sum(_logloss(p, bool(y)) for p, y in pcs) / len(pcs) if pcs else None,
    }

    # 3. Goals & assists
    ga = obs["ga"]
    g_err = _err_stats([(eg, ag) for eg, ag, _, _ in ga])
    a_err = _err_stats([(ea, aa) for _, _, ea, aa in ga])
    ga_err = _err_stats([(eg + ea, ag + aa) for eg, ag, ea, aa in ga])
    ga_out = {
        "n": len(ga),
        "goals_rmse": g_err["rmse"], "goals_mae": g_err["mae"],
        "assists_rmse": a_err["rmse"], "assists_mae": a_err["mae"],
        "ga_rmse": ga_err["rmse"], "ga_mae": ga_err["mae"],
    }

    # 4. Total xP (deterministic tie-break by pid, never actual points)
    xp_pairs, top50_sp = [], []
    for _gw, rows in sorted(obs["xp_by_gw"].items()):
        for _pid, p, a in rows:
            xp_pairs.append((p, a))
        top50 = sorted(rows, key=lambda r: (-r[1], r[0]))[:50]
        sp = spearman([r[1] for r in top50], [r[2] for r in top50])
        if sp is not None:
            top50_sp.append(sp)
    xp_err = _err_stats(xp_pairs)
    xp_out = {
        "n": xp_err["n"],
        "gws": len(obs["xp_by_gw"]),
        "rmse": xp_err["rmse"],
        "mae": xp_err["mae"],
        "bias": xp_err["bias"],
        "top50_spearman": sum(top50_sp) / len(top50_sp) if top50_sp else None,
        "top50_gws": len(top50_sp),
    }

    # 5. Segments (position, price, xP bands, top 30); None when the observations carry no rows (older collectors)
    seg = bucketed_segments(obs["seg_rows"]) if obs.get("seg_rows") is not None else None
    return {"minutes": min_out, "clean_sheets": cs_out, "goals_assists": ga_out, "xp": xp_out, "segments": seg}


def bucketed_eval(seasons=BUCKETED_SEASONS, params=None, gws=range(4, 39), collector=None):
    """Run the four-area backtest independently for each season, then pool the raw observations."""
    collect = collector or collect_bucketed_season
    per_season = {}
    pooled_obs = {"minutes": [], "team_cs": [], "player_cs": [], "ga": [], "xp_by_gw": {}, "seg_rows": []}
    seg_by_season = {}
    for s in seasons:
        obs = collect(s, params=params, gws=gws)
        per_season[s] = summarize_bucketed(obs)
        if obs.get("seg_rows") is None:
            pooled_obs["seg_rows"] = None
        else:
            seg_by_season[s] = obs["seg_rows"]
            if pooled_obs["seg_rows"] is not None:   # pooled top 30 is per (season, GW), never across seasons
                pooled_obs["seg_rows"].extend([f"{s}:{r[0]}"] + r[1:] for r in obs["seg_rows"])
        pooled_obs["minutes"].extend(obs["minutes"])
        pooled_obs["team_cs"].extend(obs["team_cs"])
        pooled_obs["player_cs"].extend(obs["player_cs"])
        pooled_obs["ga"].extend(obs["ga"])
        for gw, rows in obs["xp_by_gw"].items():
            pooled_obs["xp_by_gw"][(s, gw)] = rows
    return {
        "seasons": per_season,
        "pooled": summarize_bucketed(pooled_obs),
        "params": dict(params or {}),
        "rows": seg_by_season,   # per season, for --compare's paired projection-picked segments
    }


def print_bucketed(report):
    """Print per-season and pooled four-area tables."""
    rows = [(s, report["seasons"][s]) for s in report["seasons"]] + [("Pooled", report["pooled"])]
    if report.get("params"):
        print("Params:", report["params"])
    print("\n1. Minutes (single-fixture weeks, a-priori pool; cal = pred - act)")
    print(f"  {'Season':8} {'n':>6} {'>0 Brier':>9} {'>0 cal':>8} {'>=60 Brier':>11} {'>=60 cal':>9} {'xMin MAE':>9} {'xMin RMSE':>10}")
    for label, d in rows:
        m = d["minutes"]
        print(f"  {label:8} {m['n']:6d} {_f(m['play_brier'], '9.4f')} {_f(m['play_cal'], '+8.4f')} "
              f"{_f(m['p60_brier'], '11.4f')} {_f(m['p60_cal'], '+9.4f')} "
              f"{_f(m['xmin_mae'], '9.2f')} {_f(m['xmin_rmse'], '10.2f')}")

    print("\n2. Clean sheets (team: all finished fixtures; player: single-fixture pool, GKP/DEF/MID)")
    print(f"  {'Season':8} {'team n':>6} {'Team Brier':>11} {'Team LL':>9} {'plyr n':>7} {'Plyr Brier':>11} {'Plyr LL':>9}")
    for label, d in rows:
        c = d["clean_sheets"]
        print(f"  {label:8} {c['team_n']:6d} {_f(c['team_brier'], '11.4f')} {_f(c['team_logloss'], '9.4f')} "
              f"{c['player_n']:7d} {_f(c['player_brier'], '11.4f')} {_f(c['player_logloss'], '9.4f')}")

    print("\n3. Goals & assists (single-fixture weeks, a-priori pool; expected vs actual counts)")
    print(f"  {'Season':8} {'n':>6} {'G RMSE':>8} {'G MAE':>8} {'A RMSE':>8} {'A MAE':>8} {'G+A RMSE':>9} {'G+A MAE':>8}")
    for label, d in rows:
        g = d["goals_assists"]
        print(f"  {label:8} {g['n']:6d} {_f(g['goals_rmse'], '8.4f')} {_f(g['goals_mae'], '8.4f')} "
              f"{_f(g['assists_rmse'], '8.4f')} {_f(g['assists_mae'], '8.4f')} "
              f"{_f(g['ga_rmse'], '9.4f')} {_f(g['ga_mae'], '8.4f')}")

    print("\n4. Total xP (all weeks, a-priori pool; bias = pred - act; Top-50 Spearman = mean per GW)")
    print(f"  {'Season':8} {'n':>6} {'GWs':>4} {'RMSE':>8} {'MAE':>8} {'bias':>8} {'Top-50 Sp':>10}")
    for label, d in rows:
        x = d["xp"]
        print(f"  {label:8} {x['n']:6d} {x['gws']:4d} {_f(x['rmse'], '8.4f')} {_f(x['mae'], '8.4f')} "
              f"{_f(x['bias'], '+8.4f')} {_f(x['top50_spearman'], '10.4f')}")

    print("\n5. Segments (all weeks, a-priori pool; bias = pred - act; price is the price at arrival)")
    for label, d in rows:
        if d.get("segments") is None:
            print(f"  {label}: no segment rows (observations from a collector written before segments)")
            continue
        print_segments(d["segments"], f"  {label}")


if __name__ == "__main__":
    import argparse, os
    ap = argparse.ArgumentParser(description="Backtest the projection model on this season's finished gameweeks.")
    ap.add_argument("raw", nargs="?", default="raw", help="folder with bootstrap.json, fixtures.json, live{g}.json")
    ap.add_argument("--status-log", nargs="?", const="history/status.json", default=None, metavar="PATH",
                    help="pass the deadline status log to the model, as the live build does (default path "
                         "history/status.json). Without it the model sees no injury flags (the original behaviour)")
    ap.add_argument("--json", metavar="OUT", help="write the headline and segment numbers to OUT for --compare")
    ap.add_argument("--params", default="{}", help="JSON of model params to override (e.g. '{\"xmins\": true}')")
    ap.add_argument("--quick", action="store_true", help="skip the no-priors run and the baseline")
    ap.add_argument("--compare", nargs=2, metavar=("BASE", "NEW"), help="compare two --json files and stop")
    ap.add_argument("--bucketed", action="store_true",
                    help="grade the model in four areas (minutes, clean sheets, goals & assists, total xP) "
                         "per season and pooled across past archive seasons")
    ap.add_argument("--seasons", default=",".join(BUCKETED_SEASONS),
                    help="comma-separated archive seasons for --bucketed (default: 2024-25,2025-26)")
    args = ap.parse_args()
    if args.compare:
        sys.exit(1 if compare(*args.compare) else 0)
    if args.bucketed:
        seasons = tuple(s.strip() for s in args.seasons.split(",") if s.strip())
        if not seasons:
            ap.error("--seasons must name at least one season")
        params = json.loads(args.params)
        report = bucketed_eval(seasons=seasons, params=params)
        print_bucketed(report)
        if args.json:
            with open(args.json, "w") as f:
                json.dump(report, f, indent=1)
            print(f"\nWrote {args.json}")
        sys.exit(0)
    raw = args.raw
    boot = json.load(open(f"{raw}/bootstrap.json"))
    fixtures = json.load(open(f"{raw}/fixtures.json"))
    cur = max(e["id"] for e in boot["events"] if e["finished"])
    live = {g: json.load(open(f"{raw}/live{g}.json")) for g in range(1, cur + 1)}
    priors = json.load(open("priors.json"))
    try:
        market = json.load(open("odds/odds.json"))
    except Exception:
        market = None
    status_log = json.load(open(args.status_log)) if args.status_log else None   # asked for: missing file fails
    # The flagged/unflagged split only labels players; it uses the log even when the model doesn't get it.
    flag_path = args.status_log or "history/status.json"
    flag_log = status_log if status_log is not None else (json.load(open(flag_path)) if os.path.exists(flag_path) else None)
    ctx = prepare(boot, fixtures, live, priors, market, status_log=status_log)
    # FL-115: the European weeks the live build cuts (europe.json), so the backtest scores the model as it runs
    from fplmodel import europe_dates, euro_weeks
    ctx["congestion"] = euro_weeks(fixtures, europe_dates(os.path.join(os.path.dirname(os.path.abspath(__file__)), "europe.json"), boot["teams"]))
    # FL-068: with the status log, FPL's notes as they stood at each deadline (history/news.json) too, so the minutes
    # history skips only weeks known to be absences then (fplmodel.known_out). Missing: said, and the status log alone
    # is used. Without --status-log the model knows of no injuries at all (no flags, no weeks out).
    if status_log is not None:
        try:
            ctx["news_log"] = json.load(open("history/news.json"))
        except FileNotFoundError:
            print("history/news.json missing: weeks out come from the status log only")
    if ctx["club_ambiguous"]:
        print(f"Club at the time unclear for {len(ctx['club_ambiguous'])} player-weeks with xG: credited to no club")
    if os.path.exists("history/sell_hist.json"):   # selling counts for xmins_sell (selling.py); absent: it raises
        import selling
        ctx["sell"] = selling.from_rounds(json.load(open("history/sell_hist.json"))["rounds"])
    gws = range(3, cur + 1)
    print("With last-season priors" + (f" (status log: {args.status_log})" if status_log else ""))
    params = json.loads(args.params)
    if params:
        print("Params:", params)
    head = evaluate(ctx, gws, params=params, verbose=True)
    if not args.quick:
        ctx0 = prepare(boot, fixtures, live, None, status_log=status_log)
        print("Without priors"); evaluate(ctx0, gws, params=params, verbose=True)
        print("Baseline (average of last 4 GWs points)", baseline(ctx, gws))
    seg_rows = []
    seg = segments(ctx, gws, params=params, flag_log=flag_log, rows_out=seg_rows)
    mins = minutes_eval(ctx, gws, params=params)
    print()
    print_minutes(mins, "Minutes accuracy (one-fixture weeks)")
    parts = parts_eval(ctx, gws, params=params)
    print()
    print_parts(parts, "Scoring parts on their own (raw, before the final calibration; one-fixture weeks)")
    # FL-161: a proper score for each part (raw, before calibration), stored per (gw, player) so --compare can pair them
    pscores = {k: part_scores(ctx, k, project(ctx, k, horizon=1, params=dict(params, use_flags=False))["players"])
               for k in gws}
    print("  proper scores per player-week (lower is better): " + "; ".join(
        f"{label} {kind} {v[0]:.4f} (n={v[1]})" for key, label, kind in SCORES
        for v in [mean_scores(pscores).get(key)] if v))
    print()
    print_segments(seg, f"Segment breakdown, with last-season priors, GW{min(gws)}-{max(gws)} "
                        f"(model status log: {args.status_log or 'none'}; bias = projected - actual)")
    if flag_log is None:
        print("  Flag at deadline: skipped, no status log found")
    print("  Penalty order is today's: FPL keeps no history of it and history/setpieces.json only logs changes from 12 Nov "
          "2026 (FL-068 measured the bound: the backtest with no penalty bonus at all is within 0.002 MAE).")
    print("  Price is today's price, not the price at each deadline. 'Assumed' values can't be split out: "
          "backtests run with use_flags off, so project() never marks a value assumed.")
    if args.json:
        with open(args.json, "w") as f:
            json.dump({"gws": list(gws), "status_log": args.status_log, "flag_log": flag_path if flag_log else None,
                       "headline": {k: head[k] for k in ("n", "mae", "rmse", "corr", "bias")},
                       "params": params, "segments": seg, "rows": seg_rows, "minutes": mins, "parts": parts,
                       "regular_pool": head["regular"],
                       "part_scores": {str(k): {str(p): v for p, v in rows.items()} for k, rows in pscores.items()}},
                      f, indent=1)
        print(f"Wrote {args.json}")
