#!/usr/bin/env python3
"""FL-335: a 22-player match BPS contest for Bonus, blended into the model's own Bonus. Test tool only: the live build
never imports it and fplmodel.py is unchanged.

  python3 tools/bonus_sim_eval.py bench '{"bonus_sim_w": 0.2}'              # bench.py with the blend
  python3 tools/bonus_sim_eval.py backtest raw --params '{"bonus_sim_w": 0.2}' --json new.json   # backtest.py, any args

Parameters (beside any fplmodel one):
  bonus_sim_w      weight of the simulated Bonus, 0 to 1. 0 or absent = the model exactly as it is.
  bonus_sim_prior  True (default): last season's baseline BPS anchors each player. False: this season plus position only.

How it works: project() runs as normal with fx_out on, which returns every player's inputs per fixture. For each fixture
DRAWS matches are drawn: one shared scoreline, who starts or comes on, who scores and assists (at most one of each per
goal), clean sheets, goals conceded, saves and cards. Each player's BPS is those events at their BPS value (EVENT) plus
his baseline BPS for the minutes played, with match-to-match noise. The three highest win 3 / 2 / 1, ties by FPL's rule
(3 minus the number of players strictly above).

Baseline BPS per 90 = BPS left after appearance and EVENT points: this season (recency weighted, before the deadline
only) + last seasons + position average, with the model's own w_last and w_pos. The last-season part is his difference
from his position's average in THAT season, added to this season's average, because BPS levels move between seasons.

Missing / late / ambiguous:
  - no PL minutes in the two seasons before, or a different FPL position then: no anchor for that season (counted in the
    printed coverage line);
  - goalkeepers get no anchor: their baseline doesn't carry over between seasons (r about 0 in 2022/23-2025/26);
  - a position with under 5 regulars so far this season: last season's position average stands in;
  - a double gameweek's stats are summed by FPL: appearance points are worked out from total minutes;
  - a player the model gives under 1% chance of playing has no inputs and keeps his own Bonus (about 0);
  - points distributions (sim > 0) aren't re-drawn with the new Bonus, so that combination raises.
"""
import os, sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import archive, fplmodel  # noqa: E402

DRAWS = 2000
MIN_PRIOR_MINS = 900   # minutes for a player to count towards a past season's position average
POS_N = {p: i for i, p in enumerate(("GKP", "DEF", "MID", "FWD"))}
# BPS per event, from regressing each season's player-match BPS (2022/23-2026/27). Goals and assists sit above FPL's
# listed values (12/18/24 and 9) because the shot on target or key pass behind them scores too.
GOAL = {"GKP": 12.0, "DEF": 14.0, "MID": 20.0, "FWD": 26.0}
ASSIST, CS, SAVE, YELLOW, RED, OWN_GOAL, PEN_MISS, PEN_SAVE = 11.5, 12.0, 2.3, -3.5, -10.5, -6.0, -8.0, 9.0
CONCEDED = -4.0        # GKP and DEF, from 2024/25 only (about 0 in the two seasons before)
CONCEDED_FROM = 2024
NOISE = {"GKP": 2.4, "DEF": 4.4, "MID": 5.5, "FWD": 4.7}   # match-to-match sd left over, 60+ minutes


def appearance(minutes):
    """3 BPS for appearing, 6 for 60+. Over 90 = a double gameweek summed: a full match plus the rest."""
    if minutes <= 0:
        return 0.0
    if minutes <= 90:
        return 6.0 if minutes >= 60 else 3.0
    return 6.0 + appearance(min(90, minutes - 90))


def baseline(s, pos, year):
    """BPS left in one gameweek row once appearance and event points are taken out."""
    v = float(s["bps"]) - appearance(s["minutes"]) - GOAL[pos] * s["goals_scored"] - ASSIST * s["assists"] \
        - YELLOW * s["yellow_cards"] - RED * s["red_cards"] - OWN_GOAL * s["own_goals"] - PEN_MISS * s["penalties_missed"]
    if pos in ("GKP", "DEF"):
        v -= CS * s["clean_sheets"] + (CONCEDED * s["goals_conceded"] if year >= CONCEDED_FROM else 0.0)
    if pos == "GKP":
        v -= SAVE * s["saves"] + PEN_SAVE * s["penalties_saved"]
    return v


_PAST = {}


def past_season(year):
    """({code: (pos, minutes, baseline per 90)}, {pos: average per 90}) for the season starting in `year`."""
    if year not in _PAST:
        name = f"{year}-{str(year + 1)[2:]}"
        who = {int(r["id"]): (str(r["code"]), archive.POS[int(r["element_type"])])
               for r in archive._rows(name, "players_raw.csv") if int(r["element_type"]) in archive.POS}
        tot = defaultdict(lambda: [0.0, 0.0])
        for r in archive._rows(name, "gws/merged_gw.csv"):
            pid = int(r["element"])
            s = {k: archive._num(r.get(k), int) for k in archive.INT}
            if pid in who and s["minutes"] > 0:
                tot[pid][0] += s["minutes"]
                tot[pid][1] += baseline(s, who[pid][1], year)
        players = {who[p][0]: (who[p][1], m, b / m * 90) for p, (m, b) in tot.items()}
        avg = {}
        for pos in POS_N:
            rs = [(m, b) for q, m, b in players.values() if q == pos and m >= MIN_PRIOR_MINS]
            avg[pos] = sum(m * b for m, b in rs) / sum(m for m, _ in rs)
        _PAST[year] = (players, avg)
    return _PAST[year]


def anchor(code, pos, year):
    """(minutes on make_priors.py's scale, baseline per 90 above his position's average) from the two seasons before
    `year`, weighted 1:2 for the more recent. None when there is nothing to use."""
    if pos == "GKP":
        return None
    m = d = w = 0.0
    for wt, y in ((1.0, year - 2), (2.0, year - 1)):
        players, avg = past_season(y)
        r = players.get(str(code))
        if r and r[0] == pos:
            w += wt
            m += wt * r[1]
            d += wt * r[1] * (r[2] - avg[pos])
    return (m / w, d / m) if m else None


def season_year(ctx):
    return min(int(f["kickoff_time"][:4]) for lst in ctx["team_fix"].values() for (_, _, _, f) in lst if f.get("kickoff_time"))


_SEEN = set()


def baselines(ctx, as_of, P, use_prior):
    """{pid: baseline BPS per 90} from data before `as_of`."""
    year = season_year(ctx)
    rows, tot, n = {}, defaultdict(lambda: [0.0, 0.0]), defaultdict(int)
    for pid, e in ctx["elements"].items():
        pos = fplmodel.POS.get(e["element_type"])
        if pos is None:
            continue
        num = den = mins = raw = 0.0
        for g, s in ctx["pstats"].get(pid, {}).items():
            if g < as_of and s["minutes"] > 0:
                b, w = baseline(s, pos, year), P["recency"] ** (as_of - 1 - g)
                num += w * b; den += w * s["minutes"]; mins += s["minutes"]; raw += b
        rows[pid] = (pos, e.get("code"), num, den)
        if mins >= 180:
            tot[pos][0] += mins; tot[pos][1] += raw; n[pos] += 1
    avg = {p: tot[p][1] / tot[p][0] * 90 if n[p] >= fplmodel.POS_MIN_REG else past_season(year - 1)[1][p] for p in POS_N}
    out, anchored, wp = {}, 0, P["w_pos"]
    for pid, (pos, code, num, den) in rows.items():
        a = anchor(code, pos, year) if use_prior else None
        wl = P["w_last"] * min(1.0, a[0] / 1500) if a else 0.0
        anchored += bool(a and den)
        out[pid] = (num + ((avg[pos] + a[1]) * wl if a else 0.0) / 90 + avg[pos] * wp / 90) / (den + wl + wp) * 90
    if use_prior and year not in _SEEN:
        _SEEN.add(year)
        print(f"[bonus sim] {year}/{str(year + 1)[2:]}: {anchored} of {sum(1 for r in rows.values() if r[3])} players used "
              f"by GW{as_of} have a last-season baseline")
    return out


def top3(bps):
    """Bonus from a (players, draws) BPS array: 3 minus the number strictly above, never under 0 (FPL's tie rule)."""
    best = -np.sort(-bps, axis=0)[:3]
    above = (best[None, :, :] > bps[:, None, :]).sum(axis=1)
    return np.where(bps > -500, np.maximum(0, 3 - above), 0)


def _share(rng, goals, p):
    """For each goal slot and draw, which player gets it (-1 = nobody listed). p: (players, draws) chances per goal."""
    cum = np.cumsum(p / np.maximum(1.0, p.sum(axis=0)), axis=0)
    for i in range(int(goals.max()) if goals.size else 0):
        pick = (rng.random(goals.size) > cum).sum(axis=0)
        yield np.where((i < goals) & (pick < len(p)), pick, -1)


def match_bonus(rng, sides, base, P, n=DRAWS, conceded=CONCEDED):
    """Expected Bonus {pid: points} for one fixture. sides: two lists of (pid, fx args), home then away."""
    # each club's own args hold (its goals, goals against); either club's row gives the fixture's scoreline
    ref = next((s[0][1][8:10] if i == 0 else s[0][1][8:10][::-1]) for i, s in enumerate(sides) if s)
    score = []
    for mu in ref:   # Poisson goals, with some 1s turned to 0 so the chance of none is the model's exp(-cs_k * mu)
        x = rng.poisson(mu, n)
        q = (np.exp((1 - P["cs_k"]) * mu) - 1) / max(mu, 1e-6)
        score.append(np.where((x == 1) & (rng.random(n) < q), 0, x))
    ids, parts = [], []
    for i, side in enumerate(sides):
        if not side:
            continue
        gf, ga = score[i], score[1 - i]
        a = [x[1] for x in side]
        k = len(a)
        col = lambda j: np.array([x[j] for x in a], float)[:, None]   # noqa: E731
        pos = [x[0] for x in a]
        u, ps, pb = rng.random((k, n)), col(1), col(2)
        start, sub = u < ps, (u >= ps) & (u < ps + pb)
        full = start & (rng.random((k, n)) < col(3))
        f = np.where(full, np.clip(col(4), 60, 90) / 90, np.where(start, 0.5, np.where(sub, col(5) / 90, 0.0)))
        want = (ps * col(4) + pb * col(5)) / 90
        f = np.clip(f * want / np.maximum(f.mean(axis=1, keepdims=True), 1e-9), 0, 1)
        mu = max(gf.mean(), 1e-6)
        pts = np.where(full, 6.0, np.where(start | sub, 3.0, 0.0))
        gval, d = np.array([GOAL[p] for p in pos]), np.arange(n)
        pa = f * col(7) / mu
        for who in _share(rng, gf, f * col(6) / mu):
            hit = who >= 0
            pts[who[hit], d[hit]] += gval[who[hit]]
            left = pa.copy()
            left[who[hit], d[hit]] = 0.0   # nobody assists his own goal
            for helper in _share(rng, (gf > 0) & hit, left):
                h = helper >= 0
                pts[helper[h], d[h]] += ASSIST
        back = np.array([p in ("GKP", "DEF") for p in pos])[:, None]
        pts += back * (full & (ga == 0)) * CS
        pts += back * conceded * rng.binomial(ga, f)
        gk = np.array([p == "GKP" for p in pos])[:, None]
        pts += gk * SAVE * rng.poisson(col(10) * f)
        pts += YELLOW * (rng.random((k, n)) < np.clip(col(13) * f, 0, 0.5))
        b90 = np.array([base[x[0]] for x in side])[:, None]
        sd = np.array([NOISE[p] for p in pos])[:, None]
        pts += b90 * f + sd * np.sqrt(f) * rng.standard_normal((k, n))
        parts.append(np.where(start | sub, np.round(pts), -999.0))
        ids += [x[0] for x in side]
    return dict(zip(ids, top3(np.concatenate(parts)).mean(axis=1)))


def project(ctx, as_of, horizon=6, params=None):
    """fplmodel.project with the simulated Bonus blended in at bonus_sim_w. Same result shape."""
    params = dict(params or {})
    w, use_prior = params.pop("bonus_sim_w", 0.0), params.pop("bonus_sim_prior", True)
    if isinstance(w, bool) or not isinstance(w, (int, float)) or not 0 <= w <= 1:
        raise ValueError(f"bonus_sim_w must be a number in [0, 1], got {w!r}")
    if not isinstance(use_prior, bool):
        raise ValueError(f"bonus_sim_prior must be a bool, got {use_prior!r}")
    if not w:
        return fplmodel.project(ctx, as_of, horizon, params)
    P = dict(fplmodel.DEFAULTS, **params)
    if P["sim"]:
        raise ValueError("bonus_sim_w doesn't re-draw points distributions: run with sim = 0")
    res = fplmodel.project(ctx, as_of, horizon, dict(params, fx_out=True))
    base = baselines(ctx, as_of, P, use_prior)
    games = defaultdict(lambda: ([], []))
    for pid, r in sorted(res["players"].items()):
        for g, lst in r["fx"].items():
            for x in lst:
                games[(g, x["h"], x["a"])][0 if x["home"] else 1].append((pid, x["args"]))
    sim = defaultdict(float)
    for (g, h, a), sides in sorted(games.items()):
        for pid, b in match_bonus(np.random.default_rng([335, as_of, g, h, a]), sides, base, P).items():
            sim[(pid, g)] += b
    for (pid, g), b in sim.items():
        r = res["players"][pid]
        delta = w * (float(b) - r["detail"][g]["bonus"])
        r["detail"][g]["bonus"] += delta
        r["xp"][g] += P["cal_slope"] * delta
    return res


def main(argv):
    if not argv or argv[0] not in ("bench", "backtest"):
        raise SystemExit(__doc__)
    import runpy
    fake = type(fplmodel)("fplmodel")   # the script imports `project` from fplmodel: hand it this one
    fake.__dict__.update(fplmodel.__dict__, project=project)
    sys.modules["fplmodel"] = fake
    sys.argv = [argv[0] + ".py"] + argv[1:]
    runpy.run_path(os.path.join(HERE, argv[0] + ".py"), run_name="__main__")


if __name__ == "__main__":
    main(sys.argv[1:])
