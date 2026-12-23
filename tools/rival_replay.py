#!/usr/bin/env python3
"""FL-308: does planning against one named rival raise your chance of catching them? (replay test, no live code)

A rival's points don't depend on your picks, so your expected gain on them is your own xP minus theirs: no plan can
raise it above Balanced's. All a rival-aware plan can change is the swing of the gap, by backing players the rival
doesn't have. That can only help when you're behind, so this measures the chance of catching up, not points.

    python3 tools/rival_replay.py run --season 2024-25 --seed 0 --out runs/rival_2024-25_s0.json --cache-dir CACHE
    python3 tools/rival_replay.py report --files 'runs/rival_*_s[0-4].json'

Episodes: STARTS x HORIZON weeks per season. At each start you hold Balanced's real replay squad and play on either as
Balanced or as a variant; each sampled rival is the same team in both. Variants (written before any run):
  captain  Balanced's plan; if its captain is the rival's too, the best other starter within CAPTAIN_COST xP instead
  team     whole-team plan rewarding swing against the rival's team (lam), at most 2 plan points under Balanced's
  bold     the same with twice the reward, at most 4 plan points under
Hit-free, chips off. You know only the rival's team of the week BEFORE (FPL shows picks after the deadline).

Rivals are sampled, not real: past seasons' mini-league picks aren't archived. A rival plans with projections bent by
a personal opinion of every player (OPINION_SD, fixed for the season) plus a pull towards popular players
(CROWD_PULL x ownership), so he shares some of your players and differs on others.

Measures (report):
  real   chance of catching up at three deficits (Balanced's own 60th, 75th and 90th percentile gap over an episode,
         so Balanced catches up about 40%, 25% and 10% of the time), averaged; variant minus Balanced, paired by
         episode. Likely range: 95% bootstrap over season x start blocks, because all seeds and rivals in a block
         share the same real football and are not separate evidence.
  model  the same chance if the model's own xP and variance (optimise.spread) were exactly right.

Missing data fails loudly: a week with no projections, or a plan the solver can't find, stops the run; a report over
runs with different settings or a repeated season and seed stops. Nothing is filled in.
"""
import argparse, copy, glob, json, os, random, statistics, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import optimise
import strategy_replay as sr

K_FROM, K_TO = 5, 38
HORIZON = 8
STARTS = (6, 14, 22, 30)
OPINION_SD, CROWD_PULL = 0.25, 1.5
CAPTAIN_COST = 1.0
VARIANTS = {"captain": None, "team": {"lam": -0.15, "budget": 2.0}, "bold": {"lam": -0.30, "budget": 4.0}}
BEHIND = (60, 75, 90)
Z = tuple(statistics.NormalDist().inv_cdf(q / 100) for q in BEHIND)


def multipliers(w0):
    """{player: 1, captain: 2} for a week's XI; bench players count nothing."""
    m = {i: 1.0 for i in w0["xi"]}
    m[w0["captain"]] = 2.0
    return m


def swap_captain(w0, rival, xp, cost=CAPTAIN_COST):
    """Captain the best starter who isn't the rival's captain, if he costs at most `cost` xP. Otherwise unchanged."""
    cap = w0["captain"]
    if rival.get(cap) != 2.0:
        return w0
    other = [i for i in w0["xi"] if i != cap]
    alt = max(other, key=lambda i: (xp(i), -i))
    return dict(w0, captain=alt, vice=cap) if xp(alt) >= xp(cap) - cost else w0


def percentile(xs, q):
    xs = sorted(xs)
    pos = (len(xs) - 1) * q / 100
    lo = int(pos)
    return xs[lo] + (xs[min(lo + 1, len(xs) - 1)] - xs[lo]) * (pos - lo)


def catch_up(gaps, deficits):
    """Share of the deficits each gap overtakes; a tie counts half."""
    return [statistics.mean(1.0 if g > d else 0.5 if g == d else 0.0 for d in deficits) for g in gaps]


def model_catch_up(mu_b, sd_b, mu, sd):
    """Chance of overtaking, averaged over deficits set z of Balanced's sds above Balanced's expected gap."""
    n = statistics.NormalDist()
    return statistics.mean(n.cdf((mu - (mu_b + z * sd_b)) / sd) for z in Z)


def block_range(values, blocks, n=5000, seed=1):
    """95% bootstrap range of the mean, resampling whole blocks."""
    by = {}
    for v, b in zip(values, blocks):
        by.setdefault(b, []).append(v)
    if len(by) < 2:
        raise ValueError("need at least 2 season x start blocks for a likely range")
    keys, rng, means = sorted(by), random.Random(seed), []
    for _ in range(n):
        xs = [v for b in rng.choices(keys, k=len(keys)) for v in by[b]]
        means.append(statistics.mean(xs))
    means.sort()
    return means[int(0.025 * n)], means[int(0.975 * n) - 1]


class Season:
    def __init__(self, season, sim, cache_dir):
        self.season = season
        self.ctx, team_at = sr.bench._season(season)
        self.price, self.own = sr.season_tables(season)
        self.cache = sr.load_or_build_cache(season, K_FROM, K_TO, sim, cache_dir, self.ctx, team_at, self.price,
                                            max(self.price), conf_dates=sr.load_fixture_dates())

    def start_team(self, pl, gws, ban=()):
        r = optimise.solve(pl, [], {}, 100.0, 1, gws, hit=0, ft_value=0, ft_scale=None, max_moves_week=15,
                           freeze_after=1, banned=ban)
        if not r:
            raise SystemExit("rival_replay: no starting squad")
        sq = r["weeks"][0]["xi"] + r["weeks"][0]["bench"]
        price = self.cache[K_FROM][0]
        return {"squad": sq, "buy": {i: price[i]["price"] for i in sq}, "ft": 1, "hits": 0, "moves": 0, "rolls": 0,
                "bank": round(100.0 - sum(price[i]["price"] for i in sq), 1), "avail_chips": {}, "used_chips": set(),
                "violations": []}

    def week(self, t, k, choose):
        """One gameweek for team t. choose(pl, team, sell, gws) -> the week to play. Returns its record."""
        base, gws = self.cache[k]
        if not base:
            raise SystemExit(f"rival_replay: {self.season} GW{k} has no projections")
        pl = sr.held_stand_ins(base, t, k, self.ctx, self.price, gws)
        t["ft"] = sr.apply_ft_topup(t["ft"], self.season, k)
        sell = {i: sr.fpl_sell(t["buy"][i], pl[i]["price"]) for i in t["squad"]}
        over = optimise.club_over(t["squad"], pl)
        w0 = choose(pl, t, sell, gws)
        pts = {i: self.ctx["pts_gw"].get(i, {}).get(k, 0) for i in pl}
        mins = {i: self.ctx["pstats"].get(i, {}).get(k, {}).get("minutes", 0) for i in pl}
        real, _ = sr.score_week(w0, None, pts, mins, pl)
        sr.apply_week(t, w0, None, sell, pl, k, {}, False, over, season=self.season)
        if t["violations"]:
            raise SystemExit(f"rival_replay: {self.season} GW{k} breaks a rule: {t['violations']}")
        return {"real": real, "mult": multipliers(w0), "xp": w0["xp"], "in": len(w0["in"])}


_PLANS = {}   # the same team in the same week has the same Balanced plan: solved once per process


def balanced(pl, t, sell, gws):
    key = (tuple(gws), tuple(sorted(sell.items())), t["bank"], t["ft"])
    if key not in _PLANS:
        _PLANS[key] = solve_balanced(pl, t, sell, gws)
    return copy.deepcopy(_PLANS[key])


def solve_balanced(pl, t, sell, gws):
    r = sr.solve_mode_plan("balanced", pl, t["squad"], sell, t["bank"], t["ft"], gws, {}, "app")
    if not r:
        raise SystemExit("rival_replay: no Balanced plan")
    return r


def rival_view(pl, opinion, own):
    """The projections as the rival sees them (missing ownership in the archive's table = nobody owns him)."""
    out = {}
    for i, p in pl.items():
        f = opinion(i)
        pull = CROWD_PULL * own.get(i, 0.0)
        out[i] = dict(p, xp={g: x * f + (pull if x > 0 else 0.0) for g, x in p["xp"].items()})
    return out


def play_rival(S, seed, n):
    """Rival n of this seed, GW5-38. {gw: record}"""
    memo = {}

    def opinion(i):
        if i not in memo:
            memo[i] = max(0.2, random.Random(f"{S.season}-{seed}-{n}-{i}").gauss(1.0, OPINION_SD))
        return memo[i]

    pl0, gws0 = S.cache[K_FROM]
    t = S.start_team(rival_view(pl0, opinion, S.own.get(K_FROM, {})), gws0)
    out = {}
    for k in range(K_FROM, K_TO + 1):
        def choose(pl, t, sell, gws, k=k):
            r = optimise.solve(rival_view(pl, opinion, S.own.get(k, {})), t["squad"], sell, t["bank"], min(t["ft"], 5),
                               gws, max_hits=0)
            if not r:
                raise SystemExit(f"rival_replay: rival has no plan in GW{k}")
            w0 = r["weeks"][0]
            cap = w0["captain"]
            return dict(w0, xp=sum(pl[i]["xp"][k] for i in w0["xi"]) + pl[cap]["xp"][k])   # the model's xP, not his view
        out[k] = S.week(t, k, choose)
    return out


def choose_variant(spec, known, k):
    def choose(pl, t, sell, gws):
        bal = balanced(pl, t, sell, gws)
        if spec is None:
            w0 = swap_captain(bal["weeks"][0], known, lambda i: pl[i]["xp"][k])
            return dict(w0, xp=sum(pl[i]["xp"][k] for i in w0["xi"]) + pl[w0["captain"]]["xp"][k])
        r = optimise.solve(pl, t["squad"], sell, t["bank"], min(t["ft"], 5), gws, max_hits=0, eo=known,
                           eo_weeks=len(gws), lam=spec["lam"], floor=bal["value"] - spec["budget"])
        if not r:   # Balanced's own plan meets the floor, so there is always one
            raise SystemExit(f"rival_replay: no rival-aware plan in GW{k}")
        return r["weeks"][0]
    return choose


def run(season, seed, rivals, sim, cache_dir):
    optimise.SOLVE_TIME_CAP = sr.REPLAY_TIME_CAP
    _PLANS.clear()   # the key has no season or params
    S = Season(season, sim, cache_dir)
    pl0, gws0 = S.cache[K_FROM]
    t = S.start_team(pl0, gws0)
    if seed:   # as strategy_replay.py
        t = S.start_team(pl0, gws0, random.Random(seed * 1000 + int(season[:4])).sample(t["squad"], 4))
    before, me = {}, {}
    for k in range(K_FROM, K_TO + 1):
        before[k] = copy.deepcopy(t)
        me[k] = S.week(t, k, lambda *a: balanced(*a)["weeks"][0])
    episodes = []
    for n in range(rivals):
        riv = play_rival(S, seed, n)
        for s in STARTS:
            weeks = range(s, s + HORIZON)
            sides = {"balanced": {k: me[k] for k in weeks}}
            for name, spec in VARIANTS.items():
                tv = copy.deepcopy(before[s])
                sides[name] = {k: S.week(tv, k, choose_variant(spec, riv[k - 1]["mult"], k)) for k in weeks}
            row = {"season": season, "seed": seed, "rival": n, "start": s, "rival_real": sum(riv[k]["real"] for k in weeks),
                   "shared": statistics.mean(len(set(me[k]["mult"]) & set(riv[k]["mult"])) for k in weeks), "sides": {}}
            for name, w in sides.items():
                var = sum(optimise.spread(S.cache[k][0], w[k]["mult"], riv[k]["mult"], k) ** 2 for k in weeks)
                row["sides"][name] = {
                    "gap": sum(w[k]["real"] - riv[k]["real"] for k in weeks),
                    "mu": sum(w[k]["xp"] - riv[k]["xp"] for k in weeks), "sd": var ** 0.5,
                    "moves": sum(w[k]["in"] for k in weeks),
                    "caps_changed": sum(1 for k in weeks if max(w[k]["mult"], key=w[k]["mult"].get)
                                        != max(me[k]["mult"], key=me[k]["mult"].get))}
            episodes.append(row)
            print(json.dumps(row), flush=True)
    return {"settings": settings(sim), "season": season, "seed": seed, "time_stops": optimise.TIME_STOPS[0],
            "episodes": episodes}


def settings(sim):
    return {"horizon": HORIZON, "starts": list(STARTS), "opinion_sd": OPINION_SD, "crowd_pull": CROWD_PULL,
            "captain_cost": CAPTAIN_COST, "variants": VARIANTS, "sim": sim,
            "model": {k: sr.DEFAULTS[k] for k in ("cal_slope", "cal_int")}}


def report(runs):
    if not runs:
        raise SystemExit("rival_replay: no result files")
    if any(r["settings"] != runs[0]["settings"] for r in runs):
        raise SystemExit("rival_replay: runs have different settings: not comparable")
    ids = [(r["season"], r["seed"]) for r in runs]
    if len(set(ids)) != len(ids):
        raise SystemExit("rival_replay: the same season and seed appears twice")
    eps = [e for r in runs for e in r["episodes"]]
    blocks = [(e["season"], e["start"]) for e in eps]
    base = [e["sides"]["balanced"] for e in eps]
    deficits = [percentile([b["gap"] for b in base], q) for q in BEHIND]
    base_hit = catch_up([b["gap"] for b in base], deficits)
    out = [f"{len(eps)} episodes of {HORIZON} weeks, {len(set(blocks))} season x start blocks. Balanced's gain on the "
           f"rival: {statistics.mean(b['gap'] for b in base):+.1f} (sd {statistics.pstdev([b['gap'] for b in base]):.1f}; "
           f"model sd {statistics.mean(b['sd'] for b in base):.1f}); starters shared with the rival "
           f"{statistics.mean(e['shared'] for e in eps):.1f} of 11. Deficits: "
           + ", ".join(f"{d:.0f}" for d in deficits) + f" points; Balanced catches up {100 * statistics.mean(base_hit):.1f}%.",
           "", "| Variant | Catches up (real), vs Balanced | Points, vs Balanced | Catches up (model), vs Balanced "
           "| Model xP cost | Model swing | Captains changed | Verdict |", "|---|---|---|---|---|---|---|---|"]
    res = {}
    for name in VARIANTS:
        v = [e["sides"][name] for e in eps]
        hit = [100 * (a - b) for a, b in zip(catch_up([x["gap"] for x in v], deficits), base_hit)]
        pts = [x["gap"] - b["gap"] for x, b in zip(v, base)]
        mod = [100 * (model_catch_up(b["mu"], b["sd"], x["mu"], x["sd"]) - model_catch_up(b["mu"], b["sd"], b["mu"], b["sd"]))
               for x, b in zip(v, base)]
        lo, hi = block_range(hit, blocks)
        plo, phi = block_range(pts, blocks)
        res[name] = {"hit": statistics.mean(hit), "lo": lo, "hi": hi, "pts": statistics.mean(pts), "model": statistics.mean(mod),
                     "pass": lo > 0}
        out.append(f"| {name} | {statistics.mean(hit):+.1f} pp [{lo:+.1f}, {hi:+.1f}] | {statistics.mean(pts):+.1f} "
                   f"[{plo:+.1f}, {phi:+.1f}] | {statistics.mean(mod):+.1f} pp "
                   f"| {statistics.mean(x['mu'] - b['mu'] for x, b in zip(v, base)):+.1f} "
                   f"| {100 * (statistics.mean(x['sd'] / b['sd'] for x, b in zip(v, base)) - 1):+.0f}% "
                   f"| {statistics.mean(x['caps_changed'] for x in v):.1f} of {HORIZON} | {'PASS' if lo > 0 else 'fail'} |")
    stops = sum(r["time_stops"] for r in runs)
    out += ["", f"Solves stopped by the clock: {stops}" + (" (WARNING: those runs may not repeat)" if stops else "")]
    return "\n".join(out), res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--season", required=True, choices=("2024-25", "2025-26"))
    r.add_argument("--seed", type=int, required=True)
    r.add_argument("--rivals", type=int, default=2)
    r.add_argument("--sim", type=int, default=150)
    r.add_argument("--cache-dir", default=os.path.join(HERE, "replay_cache"))
    r.add_argument("--out", required=True)
    p = sub.add_parser("report")
    p.add_argument("--files", required=True, help="glob of run results")
    a = ap.parse_args(argv)
    if a.cmd == "report":
        print(report([json.load(open(f)) for f in sorted(glob.glob(a.files))])[0])
        return
    res = run(a.season, a.seed, a.rivals, a.sim, a.cache_dir)
    with open(a.out, "w") as f:
        json.dump(res, f)


if __name__ == "__main__":
    main()
