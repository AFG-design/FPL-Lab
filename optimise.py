"""Multi-gameweek transfer optimiser (mixed-integer programme, solved with HiGHS via PuLP).

Chooses transfers, lineups and captains for each of the next H gameweeks to
maximise projected points, respecting budget, squad shape, the 3-per-club rule
and FPL's free-transfer rules (1 per week, roll up to 5, extra moves cost 4).
"""
import copy
import math

import highspy
import pulp

from afg import best_xi

SHAPE = {"GKP": 2, "DEF": 5, "MID": 5, "FWD": 3}
# FPL's club limit (bootstrap-static game_settings.squad_team_limit = 3). A real move between Premier League clubs can
# leave you holding more than 3 from one club (FL-074). FPL lets you keep them, but you can't make another transfer
# until you're back to 3 from that club (FPL, quoted by FourFourTwo when Solanke's move to Spurs left managers with 4
# Spurs players). So the plans may keep the extra player(s) only in a gameweek with no transfers; any gameweek with a
# transfer must end with at most 3 from every club. Before FL-074 every week was capped at 3, so a squad holding 4
# had no legal plan at all: no plans in the build and Re-plan failed.
CLUB_MAX = 3


def club_over(squad, players):
    """{team: how many over CLUB_MAX you hold now} for the clubs where you hold more than CLUB_MAX (usually {})."""
    n = {}
    for i in squad:
        t = players[i]["team"]
        n[t] = n.get(t, 0) + 1
    return {t: c - CLUB_MAX for t, c in n.items() if c > CLUB_MAX}
XI_MIN = {"GKP": 1, "DEF": 3, "MID": 2, "FWD": 1}
XI_MAX = {"GKP": 1, "DEF": 5, "MID": 5, "FWD": 3}
POOL = {"GKP": 14, "DEF": 40, "MID": 45, "FWD": 25}


def _k(k, lam):
    """Chase (lam < 0) only rewards differentials; it never pushes you to drop what the field owns."""
    return max(0.0, k) if lam < 0 else k


# Variance of a player's points for one fixture, a * x + b * x^2 for xP x, fitted on GW3-7 backtest residuals.
# Fitted on an earlier model's errors: re-set after an accuracy change (ADR 0003; FL-300).
VARIANCE = {"GKP": (2.8, 0.0), "DEF": (3.3, 0.0), "MID": (1.9, 0.23), "FWD": (3.8, 0.0)}
VARIANCE_OTHER = (3.0, 0.0)   # a position not listed (none in FPL today)
DECAY = 0.9            # weight of each later gameweek in the objective (plan week w counts DECAY ** w)
BENCH_W = 0.1          # weight of outfield bench players' xP (they still count for something: auto-subs)
GK_BENCH_W = 0.02      # weight of the backup goalkeeper's xP on normal weeks (starting GKs play ~98% of matches;
                       # flat 0.10 made the solver spend FTs upgrading a £4.0m backup GK). 2-season causal replay
                       # (2024/25 + 2025/26, GW5-25, Bal+Chase): +50 pts net (+43/+45 in 25/26, -13/-25 in 24/25),
                       # 0 hits, 0 extra solver variables. Bench Boost and wc_week+1 still use full bench weight.
WC_BENCH_W = 1.0       # FL-253: bench weight on the week after a Wildcard (w == wc_week + 1) during Wildcard
                       # squad selection, so Wildcards build a playing bench instead of £4.0m fodder.
                       # 30-cell causal replay (2024/25 + 2025/26, 5 seeds x 3 strategies): +34.2 [+11.5, +55.9]
                       # pts/season (+34.5 in 24/25, +33.8 in 25/26, 23/30 positive, 0 violations).
HIT = 4
MAX_MOVES_WEEK = 4


def variance(pos, x):
    """Variance of a player's points for one fixture (VARIANCE)."""
    a, b = VARIANCE.get(pos, VARIANCE_OTHER)
    return a * x + b * x * x


def spread(players, mult, eo, gw):
    """Standard deviation of your score minus the field's for one gameweek (points)."""
    v = 0.0
    for i, p in players.items():
        x = p["xp"].get(gw, 0.0)
        if x <= 0:
            continue
        d = mult.get(i, 0) - eo.get(i, 0.0)
        if d:
            v += variance(p["pos"], x) * d * d
    return v ** 0.5


# Points a free transfer still banked at the end of the plan is worth. Part of every plan's VALUE (below), so it is in
# vs_none / vs_balanced too; data.json's plan_rules.ft_value carries it to the Planner (FL-125).
FT_VALUE = 1.5
# FL-165: falling per-FT value for 2nd..5th banked FT (adopted 20 Nov 2026; rescaled 24 Nov 2026 with cal_slope 0.90;
# kept as is when the calibration moved to 0.95/0.04 on 3 Dec 2026, FL-294).
# Tuned on the cal_slope 0.90 / cal_int 0.18 model: re-set after an accuracy change (ADR 0003; FL-301).
# Set to None to revert to flat FT_VALUE. Must be 4 non-increasing non-negative numbers so the LP fills them in order.
FT_SCALE = (2.25, 1.8, 1.45, 1.25)
_UNSET = object()


def ft_bonus(ft_left, ft_value=FT_VALUE, ft_scale=_UNSET):
    """Points credited for banking ft_left free transfers (1..5) at the end of a plan."""
    if ft_scale is _UNSET:
        ft_scale = FT_SCALE
    if ft_scale is not None:
        if len(ft_scale) != 4 or any(w < 0 for w in ft_scale) or any(ft_scale[i] < ft_scale[i + 1] for i in range(3)):
            raise ValueError(f"ft_scale must be 4 non-increasing non-negative weights (2nd..5th FT), got {ft_scale!r}")
        return sum(ft_scale[:max(0, int(ft_left) - 1)])
    return ft_value * ft_left


def _validate_solver_scenarios(scenarios):
    """Validate and normalise solver scenarios into [{name, prob, xp, p10}, ...].
    Raises ValueError on empty list, duplicate/blank names, invalid probabilities, or sum != 1.0.
    """
    if not isinstance(scenarios, (list, tuple)) or not scenarios:
        raise ValueError("scenarios must be a non-empty list of scenario dicts")
    out = []
    seen = set()
    total_p = 0.0
    for idx, sc in enumerate(scenarios):
        if not isinstance(sc, dict):
            raise ValueError(f"scenario[{idx}] must be a dict")
        name = sc.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"scenario[{idx}] must have a non-empty string 'name'")
        if name in seen:
            raise ValueError(f"duplicate scenario name: {name!r}")
        seen.add(name)
        p = sc.get("prob")
        if isinstance(p, bool) or not isinstance(p, (int, float)) or not math.isfinite(p) or not (0.0 < p <= 1.0):
            raise ValueError(f"scenario {name!r} prob must be a finite number in (0, 1], got {p!r}")
        total_p += float(p)
        if "xp" in sc and isinstance(sc["xp"], dict):
            xp_map = sc["xp"]
            p10_map = sc.get("p10")
        elif "players" in sc and isinstance(sc["players"], dict):
            xp_map = {pid: r.get("xp", {}) for pid, r in sc["players"].items()}
            p10_map = {pid: r.get("p10", {}) for pid, r in sc["players"].items() if r.get("p10")} or None
        else:
            raise ValueError(f"scenario {name!r} must provide an 'xp' or 'players' dict")
        out.append({"name": name, "prob": float(p), "xp": xp_map, "p10": p10_map})
    if abs(total_p - 1.0) > 1e-6:
        raise ValueError(f"scenario probabilities must sum to 1.0 (got {total_p:.6f})")
    return out


def solve(players, squad, sell, bank, ft0, gws, *, decay=DECAY, bench_w=BENCH_W, gk_bench_w=GK_BENCH_W, ft_value=FT_VALUE,
          ft_scale=_UNSET, hit=HIT, week1_moves=None, max_moves_week=MAX_MOVES_WEEK, banned=(), locked=(),
          time_limit=40, eo=None, lam=0.0, eo_weeks=2, freeze_after=None, haul_w=0.0, hit_margin=0.0, nail_w=0.0,
          floor=None, max_hits=None, wc_week=None, wc_bench_w=WC_BENCH_W, bb_week=None, tc_week=None,
          bookings=(), opposing_fixtures=None, opposing_penalty=0, scenarios=None):
    """players: {id: {pos, team, price(£m), xp:{gw: float}, ok:bool}}; squad: list of ids;
    sell: {id: selling price £m}; bank £m; ft0: free transfers for the first gameweek.

    eo/lam: rank-aware play. eo = {id: effective ownership as a fraction (captain = 2)} for the
    managers you are competing with. The variance of your score relative to theirs is
    sum_i var_i * (m_i - eo_i)^2, where m_i is your multiplier (0, 1 or 2). With m = xi + cp that
    is linear in xi and cp: var_i * (xi*(1 - 2eo) + cp*(3 - 2eo)) + const. lam > 0 penalises
    that variance (play safe, track the field); lam < 0 rewards it (chase rank with differentials).

    Strategy extras: haul_w rewards each starter's chance of 10+ points (players[i]["p10"][gw]), double for the
    captain, so upside can justify a move (chase); hit_margin makes the optimiser demand that many extra points
    before taking a hit, and nail_w marks down starters who may not play (players[i]["nailed"], 0-100) (safe).
    Reported totals are always plain projected points minus 4 per hit.

    max_hits: hits allowed per gameweek, one number for every week or a list with one per plan week (FL-300: the
    necessary hit is allowed in the first week only). None: no cap.

    floor: the plan's value (see VALUE below) must be at least this. The strategies use it so Play safe never gives
    up points against Balanced and Chase rank gives up at most a fixed amount (strategy_plans).

    wc_week / wc_bench_w (FL-253): when solving a Wildcard pinned to week index wc_week (0-based into gws),
    apply wc_bench_w (default WC_BENCH_W = 1.0) to bench xP on week wc_week + 1 while keeping bench_w on all
    other weeks. Applied only to Wildcard squad selection; non-Wildcard plans pass wc_week=None.

    gk_bench_w: bench weight for the backup goalkeeper on normal weeks (default GK_BENCH_W = 0.02); must be a
    finite number in [0, 1] (not bool), else ValueError. Bench Boost and wc_week + 1 override it with full weight.

    bb_week / tc_week: 0-based week index into gws for a planned Bench Boost (all 15 players score in full on
    w == bb_week, matching site/plan-solver.js) or Triple Captain (captain scores 3x instead of 2x on w == tc_week).
    Missing / invalid: non-int, bool, out-of-range, or two chips on the same week raise ValueError (no silent fallback).

    scenarios (FL-217, adapted from open-fpl-solver, Apache 2.0): optional list of weighted fixture scenarios
    [{name, prob, xp: {pid: {gw: float}}, p10?: {pid: {gw: float}}}]. Squad, transfers, budget and hits are
    shared across scenarios while each scenario picks its own starting XI and captain; objective and VALUE
    are probability-weighted across scenarios. When None, runs the standard single-scenario solve unchanged."""
    gws = list(gws)
    W = range(len(gws))
    if isinstance(max_hits, (list, tuple)) and len(max_hits) != len(gws):
        raise ValueError(f"max_hits per week needs one cap per plan week ({len(gws)}), got {len(max_hits)}")
    for wname, wval in (("wc_bench_w", wc_bench_w), ("gk_bench_w", gk_bench_w)):
        if (isinstance(wval, bool) or not isinstance(wval, (int, float))
                or not math.isfinite(wval) or not 0 <= wval <= 1):
            raise ValueError(f"{wname} must be a finite number in [0, 1], got {wval!r}")
    for cname, cw in (("wc_week", wc_week), ("bb_week", bb_week), ("tc_week", tc_week)):
        if cw is not None and (isinstance(cw, bool) or not isinstance(cw, int) or not 0 <= cw < len(gws)):
            raise ValueError(f"{cname} must be None or an int index in 0..{len(gws) - 1}, got {cw!r}")
    pinned = [(cname, cw) for cname, cw in (("wc_week", wc_week), ("bb_week", bb_week), ("tc_week", tc_week)) if cw is not None]
    if len({cw for _, cw in pinned}) < len(pinned):
        raise ValueError(f"Only one chip can be planned per gameweek, got {dict(pinned)}")
    sc_list = _validate_solver_scenarios(scenarios) if scenarios is not None else None
    # candidate pool: current squad + best options per position by projected points
    pool = set(squad) | {i for i in locked if i in players}  # a lock outside the shortlist must still be honoured
    seen = set()
    for move in bookings:
        gw, out, buy_id = move["gw"], move["out"], move["in"]
        if (gw not in gws or out not in players or buy_id not in players or out == buy_id
                or players[out]["pos"] != players[buy_id]["pos"]):
            raise ValueError("Booked transfers need a plan gameweek and two different players of the same position")
        for pid in (out, buy_id):
            if (gw, pid) in seen:
                raise ValueError(f"GW{gw}: player {pid} appears in two booked transfers")
            seen.add((gw, pid))
            pool.add(pid)
    for pos, n in POOL.items():
        c = [i for i, p in players.items() if p["pos"] == pos and p["ok"] and i not in banned]
        if sc_list is not None:
            c.sort(key=lambda i: -sum(sc["prob"] * sum(sc["xp"].get(i, {}).get(g, 0.0) for g in gws) for sc in sc_list))
        else:
            c.sort(key=lambda i: -sum(players[i]["xp"].get(g, 0) for g in gws))
        pool.update(c[:n])
    pool = sorted(pool)
    init = {i: int(i in squad) for i in pool}
    buy = {i: players[i]["price"] for i in pool}
    sp = {i: (sell[i] if i in sell else players[i]["price"]) for i in pool}

    extra = club_over(squad, players)      # FL-074: clubs you already hold more than 3 from
    m = pulp.LpProblem("fpl", pulp.LpMaximize)
    B = pulp.LpBinary
    sq = pulp.LpVariable.dicts("sq", (pool, W), cat=B)
    tin = pulp.LpVariable.dicts("tin", (pool, W), cat=B)
    tout = pulp.LpVariable.dicts("tout", (pool, W), cat=B)
    ft = pulp.LpVariable.dicts("ft", range(len(gws) + 1), lowBound=0, upBound=5, cat="Integer")
    hits = pulp.LpVariable.dicts("hits", W, lowBound=0, cat="Integer")

    if sc_list is None:
        S = (0,)
        probs = (1.0,)
        xp_s = [{(i, w): players[i]["xp"].get(gws[w], 0.0) for i in pool for w in W}]
        p10_s = [{(i, w): players[i].get("p10", {}).get(gws[w], 0.0) for i in pool for w in W}]
        xi_s = [pulp.LpVariable.dicts("xi", (pool, W), cat=B)]
        cp_s = [pulp.LpVariable.dicts("cp", (pool, W), cat=B)]
    else:
        S = range(len(sc_list))
        probs = tuple(sc["prob"] for sc in sc_list)
        xp_s = [{(i, w): sc["xp"].get(i, {}).get(gws[w], 0.0) for i in pool for w in W} for sc in sc_list]
        p10_s = [
            {(i, w): (sc["p10"].get(i, {}).get(gws[w], 0.0) if sc["p10"] is not None
                      else players[i].get("p10", {}).get(gws[w], 0.0))
             for i in pool for w in W}
            for sc in sc_list
        ]
        xi_s = [pulp.LpVariable.dicts(f"xi_s{s}", (pool, W), cat=B) for s in S]
        cp_s = [pulp.LpVariable.dicts(f"cp_s{s}", (pool, W), cat=B) for s in S]

    for move in bookings:
        w = gws.index(move["gw"])
        m += tout[move["out"]][w] == 1
        m += tin[move["in"]][w] == 1
    bk = pulp.LpVariable.dicts("bank", W, lowBound=0)

    m += ft[0] == ft0
    for w in W:
        for i in pool:
            prev = init[i] if w == 0 else sq[i][w - 1]
            m += sq[i][w] == prev + tin[i][w] - tout[i][w]
            m += tout[i][w] <= prev
            m += tin[i][w] + tout[i][w] <= 1
            for s in S:
                m += xi_s[s][i][w] <= sq[i][w]
                m += cp_s[s][i][w] <= xi_s[s][i][w]
            if i in banned:
                m += sq[i][w] == 0
            if i in locked:
                m += sq[i][w] == 1
            if not players[i]["ok"]:
                m += tin[i][w] == 0
        for pos, n in SHAPE.items():
            ids = [i for i in pool if players[i]["pos"] == pos]
            m += pulp.lpSum(sq[i][w] for i in ids) == n
            for s in S:
                m += pulp.lpSum(xi_s[s][i][w] for i in ids) >= XI_MIN[pos]
                m += pulp.lpSum(xi_s[s][i][w] for i in ids) <= XI_MAX[pos]
        for s in S:
            m += pulp.lpSum(xi_s[s][i][w] for i in pool) == 11
            m += pulp.lpSum(cp_s[s][i][w] for i in pool) == 1
        n_w = pulp.lpSum(tin[i][w] for i in pool)
        if extra:   # moved_w is 1 in any week with a transfer; then every club must be back to CLUB_MAX
            moved_w = pulp.LpVariable(f"moved_{w}", cat=B)
            m += n_w <= 15 * moved_w
        for t in {players[i]["team"] for i in pool}:
            cnt = pulp.lpSum(sq[i][w] for i in pool if players[i]["team"] == t)
            if t in extra:
                m += cnt <= CLUB_MAX + extra[t] * (1 - moved_w)
            else:
                m += cnt <= CLUB_MAX
        prev_bank = bank if w == 0 else bk[w - 1]
        m += bk[w] == prev_bank + pulp.lpSum(sp[i] * tout[i][w] - buy[i] * tin[i][w] for i in pool)
        m += n_w <= max_moves_week
        m += hits[w] >= n_w - ft[w]
        # hits are exactly the moves beyond your free transfers (FPL): never a -4 taken to bank an extra free transfer.
        # Without this a plan could book a hit in a week with no moves and spend the extra transfer later, getting past
        # the necessary hit's one-hit cap (NECESSARY_HITS): FPL would charge -8 in that later week. hit_w is 1 in a week with
        # a hit; then free transfers - moves + hits <= 0, so hits = moves - free transfers.
        hit_w = pulp.LpVariable(f"hit_{w}", cat=B)
        m += hits[w] <= 15 * hit_w
        m += ft[w] - n_w + hits[w] <= 5 * (1 - hit_w)
        m += ft[w + 1] <= ft[w] - n_w + hits[w] + 1
        m += ft[w + 1] >= 1
        if w == 0 and week1_moves is not None:
            m += n_w == week1_moves
        cap_w = max_hits[w] if isinstance(max_hits, (list, tuple)) else max_hits
        if cap_w is not None:
            m += hits[w] <= cap_w
        if freeze_after is not None and w >= freeze_after:
            m += n_w == 0          # e.g. a wildcard: rebuild once, then hold the squad

    obj = []
    for w in W:
        d = decay ** w
        is_bb = bb_week is not None and w == bb_week
        is_tc = tc_week is not None and w == tc_week
        is_wc_next = wc_week is not None and w == wc_week + 1
        bw = 1.0 if is_bb else (wc_bench_w if is_wc_next else bench_w)
        gk_bw = bw if (is_bb or is_wc_next) else gk_bench_w
        cap_mult = 2 if is_tc else 1
        for s in S:
            ps = probs[s]
            xps = xp_s[s]
            xis = xi_s[s]
            cps = cp_s[s]
            obj.append(ps * d * pulp.lpSum(
                xps[i, w] * (xis[i][w] + cap_mult * cps[i][w] + (gk_bw if players[i]["pos"] == "GKP" else bw) * (sq[i][w] - xis[i][w]))
                for i in pool))
            if opposing_penalty:
                # Replay only. One cost per starting attacker/defender pairing in each known fixture.
                for match, (home, away) in enumerate(opposing_fixtures[gws[w]]):
                    for attack, defence in ((home, away), (away, home)):
                        defenders = [i for i in pool if players[i]["team"] == defence and players[i]["pos"] in ("GKP", "DEF")]
                        if not defenders:
                            continue
                        count = pulp.lpSum(xis[i][w] for i in defenders)
                        upper = min(len(defenders), 6)  # XI has at most five DEF and one GKP
                        for i in pool:
                            if players[i]["team"] == attack and players[i]["pos"] in ("MID", "FWD"):
                                tag = f"opp_{w}_{match}_{i}" if sc_list is None else f"opp_s{s}_{w}_{match}_{i}"
                                pairs = pulp.LpVariable(tag, lowBound=0)
                                m += pairs >= count - upper * (1 - xis[i][w])
                                obj.append(-ps * d * opposing_penalty * pairs)
            if haul_w:
                p10s = p10_s[s]
                obj.append(ps * d * haul_w * pulp.lpSum(p10s[i, w] * (xis[i][w] + cps[i][w]) for i in pool))
            if nail_w:
                obj.append(-ps * d * nail_w * pulp.lpSum((1 - min(100, players[i].get("nailed", 100)) / 100) * xps[i, w] * xis[i][w] for i in pool))
            if eo is not None and lam and w < eo_weeks:  # ownership data goes stale after a week or two
                obj.append(-ps * lam * d * pulp.lpSum(
                    variance(players[i]["pos"], xps[i, w]) * (xis[i][w] * _k(1 - 2 * eo.get(i, 0.0), lam) + cps[i][w] * _k(3 - 2 * eo.get(i, 0.0), lam))
                    for i in pool if xps[i, w] > 0))
        obj.append(-d * (hit + hit_margin) * hits[w])
    if ft_scale is _UNSET:
        ft_scale = None if ft_value == 0 else FT_SCALE
    if ft_scale is not None:
        ft_bonus(1, ft_value, ft_scale)   # validate shape & monotonicity
        ft_b = [pulp.LpVariable(f"ftb_{i}", lowBound=0, upBound=1) for i in range(4)]
        m += ft[len(gws)] == 1 + pulp.lpSum(ft_b)
        ft_term = pulp.lpSum(ft_scale[i] * ft_b[i] for i in range(4))
    else:
        ft_term = ft_value * ft[len(gws)]
    obj.append(ft_term)
    m += pulp.lpSum(obj)
    # VALUE: plain projected points over the plan (XI + captain, plus bench on bb_week and 3rd captain helping on
    # tc_week, no decay), minus 4 per hit, plus banked-FT value (ft_value * ft_left, or ft_scale sum when set).
    # Probability-weighted across scenarios when scenarios is set. Matches site/plan-solver.js readSolution.
    value = (pulp.lpSum(
        probs[s] * xp_s[s][i, w] * ((sq[i][w] if (bb_week is not None and w == bb_week) else xi_s[s][i][w])
                                    + (2 if (tc_week is not None and w == tc_week) else 1) * cp_s[s][i][w])
        for s in S for i in pool for w in W)
        - hit * pulp.lpSum(hits[w] for w in W) + ft_term)
    if floor is not None:
        m += value >= floor
    LAST_FAIL[0] = None
    # Match the browser's first-pass gap and keep the server's per-call time budget.
    # A missing HiGHS installation must fail visibly rather than change planners.
    m.solve(pulp.HiGHS(msg=False, timeLimit=time_limit if SOLVE_TIME_CAP is None else SOLVE_TIME_CAP, gapRel=0.001,
                       threads=1))
    if m.solverModel.getModelStatus() == highspy.HighsModelStatus.kTimeLimit:
        TIME_STOPS[0] += 1
    # A time limit alone does not establish that an integer plan was found.
    if (m.sol_status not in (pulp.LpSolutionOptimal, pulp.LpSolutionIntegerFeasible)
            or m.solverModel.getInfo().primal_solution_status != highspy.kSolutionStatusFeasible
            or m.objective is None):
        model_status = m.solverModel.getModelStatus()
        reason = m.solverModel.modelStatusToString(model_status)
        # Only proven infeasibility supports the "needs a hit" message.
        LAST_FAIL[0] = ("infeasible" if model_status == highspy.HighsModelStatus.kInfeasible
                        else f"solver found no plan ({reason})")
        print(f"optimise.solve: {LAST_FAIL[0]}")
        return None
    v = lambda x: round(x.value() or 0)

    primary_s = max(S, key=lambda s: probs[s]) if sc_list is not None else 0
    weeks = []
    sc_weeks = {s: [] for s in S}
    for w in W:
        ins = [i for i in pool if v(tin[i][w])]
        outs = [i for i in pool if v(tout[i][w])]
        sqd = [i for i in pool if v(sq[i][w])]
        is_bb = bb_week is not None and w == bb_week
        is_tc = tc_week is not None and w == tc_week
        per_sc = []
        for s in S:
            lineup = [i for i in pool if v(xi_s[s][i][w])]
            cap = next((i for i in pool if v(cp_s[s][i][w])), None)
            if cap is None:
                print("optimise.solve: no usable plan (no captain in the solution)")
                LAST_FAIL[0] = "solver returned a plan with no captain"
                return None
            # With full bench weight (Bench Boost or week after Wildcard) the objective scores all 15. Break the XI tie
            # within the selected squad, keeping the captain and any strategy preferences.
            if (((wc_week is not None and w == wc_week + 1 and wc_bench_w == 1) or is_bb)
                    and len(lineup) == 11 and cap in lineup
                    and not (haul_w or nail_w or opposing_penalty or (eo and lam and w < eo_weeks))):
                lineup = best_xi(sorted(sqd), lambda i, _x=xp_s[s]: math.inf if i == cap else _x[i, w],
                                 {i: players[i]["pos"] for i in sqd})
            bench = sorted([i for i in sqd if i not in lineup], key=lambda i, _x=xp_s[s]: (players[i]["pos"] != "GKP", -_x[i, w]))
            vice = (sorted([i for i in lineup if i != cap], key=lambda i, _x=xp_s[s]: -_x[i, w]) or [cap])[0]
            pts = sum(xp_s[s][i, w] for i in (sqd if is_bb else lineup)) + (2 if is_tc else 1) * xp_s[s][cap, w]
            entry = {"xi": lineup, "bench": bench, "captain": cap, "vice": vice, "xp": round(pts, 2)}
            if sc_list is not None:
                entry["name"] = sc_list[s]["name"]
                entry["prob"] = sc_list[s]["prob"]
            per_sc.append(entry)
            sc_weeks[s].append({
                "gw": gws[w], "in": ins, "out": outs, "xi": lineup, "bench": bench, "captain": cap, "vice": vice,
                "ft": v(ft[w]), "hits": v(hits[w]), "bank": round(bk[w].value() or 0, 1), "xp": round(pts, 2),
            })
        p_ent = per_sc[primary_s]
        exp_pts = sum(
            probs[s] * (sum(xp_s[s][i, w] for i in (sqd if is_bb else per_sc[s]["xi"])) + (2 if is_tc else 1) * xp_s[s][per_sc[s]["captain"], w])
            for s in S
        )
        wk = {
            "gw": gws[w], "in": ins, "out": outs, "xi": p_ent["xi"], "bench": p_ent["bench"],
            "captain": p_ent["captain"], "vice": p_ent["vice"],
            "ft": v(ft[w]), "hits": v(hits[w]), "bank": round(bk[w].value() or 0, 1), "xp": round(exp_pts, 2),
        }
        if sc_list is not None:
            wk["scenarios"] = per_sc
        weeks.append(wk)
    for s in S:
        problem = _check(sc_weeks[s], players, squad, sp, buy, bank, init, locked, banned)
        if problem:
            break
    for move in bookings:
        week = weeks[gws.index(move["gw"])]
        if move["out"] not in week["out"] or move["in"] not in week["in"]:
            problem = f"GW{move['gw']}: missing booked transfer"
    if problem:
        print(f"optimise.solve: rejected plan ({problem})")
        LAST_FAIL[0] = f"solver's plan broke a rule ({problem})"
        return None
    optimal = m.sol_status == pulp.LpSolutionOptimal
    if not optimal:
        print("optimise.solve: time limit reached, using the best plan found so far")
    total_hits = sum(wk["hits"] for wk in weeks)
    total = sum(wk["xp"] for wk in weeks) - hit * total_hits
    ft_left = v(ft[len(gws)])
    ft_b_val = ft_bonus(ft_left, ft_value, ft_scale)
    res = {"weeks": weeks, "xp_total": round(total, 2), "objective": round(pulp.value(m.objective), 2),
           "ft_left": ft_left, "value": round(total + ft_b_val, 2), "optimal": optimal}
    if sc_list is not None:
        res["scenarios"] = [
            {
                "name": sc_list[s]["name"],
                "prob": sc_list[s]["prob"],
                "xp_total": round(sum(wk["xp"] for wk in sc_weeks[s]) - hit * total_hits, 2),
                "value": round(sum(wk["xp"] for wk in sc_weeks[s]) - hit * total_hits + ft_b_val, 2),
            }
            for s in S
        ]
    return res


# ---------------------------------------------------------------- strategies
# Each strategy is Balanced plus a risk preference, held to a points budget against Balanced:
#   Balanced    the most projected points.
#   Play safe   never gives up points against Balanced (budget 0); among plans worth the same it picks the one that
#               tracks what the managers around you own and avoids starters who may not play.
#   Chase rank  gives up at most CHASE_BUDGET points to back differentials and players with a high chance of a haul.
# "No moves for the sake of it" (MIN_PROFIT), measured against the right alternative (FL-110):
#   - a plan that makes moves THIS week must beat rolling this week (the Roll plan: no moves now, free to move later)
#     by MIN_PROFIT points; a move-count option that can't is dropped rather than shown. Before FL-110 it was measured
#     against keeping the squad for the whole plan, which a Roll plan with later moves beats easily, so the rule almost
#     never bound (live 12 Nov: 3 moves for +0.32 against rolling);
#   - a Roll plan (no moves this week, moves later) must beat keeping the squad for the whole plan by MIN_PROFIT, or
#     it is replaced by the keep-squad plan, with a note (FL-073). Roll is never dropped: it always exists.
# So every plan with moves beats keeping the squad by at least MIN_PROFIT too.
# Missing: options without "roll" (strategy_replay's default) -> the yardstick is Balanced's Roll plan, solved here.
# Hits (FL-300): the planner never takes a hit for points. The only hit is a NECESSARY HIT (GLOSSARY): at most
# NECESSARY_HITS (one) in the first week of the plan, and only when no hit-free plan (free transfers and bench used
# to replace them first) can avoid starting a player with no chance of playing this week (no_chance below). The hit
# plan is kept only if it starts fewer such players AND beats the hit-free plan by MIN_PROFIT in plain projected
# points (the -4 counted): a necessary hit still has to pay, like any move. Later plan weeks take no hits: who can't
# play then isn't known yet, and the plan is re-made each week. A move option that needs a hit otherwise is dropped.
# Profit is in VALUE points (plain projected points over the plan, minus hits, plus banked FTs).
# FL-307 (13 Dec 2026): Play safe and Chase rank retired from the live planner; their settings and budgets live only
# in strategy_replay.py so replays can still retest them after a big model change.
# FL-296: replays need the same answer twice. With a time limit, a busy machine stops solves at different points
# (a 4 Dec sample: 11 of 59 replay solves stopped at 5 s, all before branching started, so a node limit can't help).
# When SOLVE_TIME_CAP is set, every solve runs to its gap (0.1%, one thread: HiGHS is then deterministic) with this
# many seconds only as a safety cap, in place of each call's own time_limit. None (the live build): each call's own
# limit, unchanged. TIME_STOPS counts solves the clock stopped (with or without a plan) so a replay can say when its
# answer may depend on machine load.
SOLVE_TIME_CAP = None
TIME_STOPS = [0]
LAST_FAIL = [None]   # FL-140: why the last solve() returned None ("infeasible" or what went wrong), for the notes
SKIPPED = []   # week-1 move counts of the solver runs strategy_plans skipped as repeats (FL-118), for the build log
MIN_PROFIT = 1.1   # checked on V3 (cal_slope 0.95 / cal_int 0.04) 4 Dec 2026, FL-301: 1.2 was noise; re-check after an accuracy change
NECESSARY_HITS = 1   # FL-300: hits a necessary hit may take, first plan week only; no other hit is ever planned
OUT_PENALTY = -50.0   # FL-300: first-week xP given to ruled-out players in the necessary-hit probe (any large negative)
TIE = 0.1   # rounding room for "the same points" (the solver works to 0.1% gaps)
EO_WEEKS = None   # weeks the ownership term covers in replays (None = the whole plan, fading with the plan's decay)


def no_chance(status, chance):
    """FL-300: True when FPL says a player has no chance of playing this gameweek: unavailable ('u'), or flagged
    injured / suspended / not available ('i', 's', 'n') with chance_of_playing_next_round 0. The same test as the
    site's 0% flag (site/js/views/planner.js noChance). Ambiguous: a flag with no chance given (None) is NOT counted:
    the model treats it as 50%, assumed (fplmodel.availability_info), so it can't justify a hit."""
    return status == "u" or (status in ("i", "s", "n") and chance == 0)


def no_chance_starters(plan, players, week=0):
    """Starters in the plan's given week whose players entry says no chance of playing ("out", set by build.py from
    no_chance). Missing "out" (replays: no past flags): never counted, so no necessary hit is ever found there."""
    return [i for i in plan["weeks"][week].get("xi", ()) if players.get(i, {}).get("out")]


# The recommended plan (FL-108): one definition, worked out once in build.py and shipped as data.json "recommended"
# ({"balanced": plan key}) and saved in history/deadline_gwN.json, so Home, the Planner, the decision journal and
# You vs the model all name the same plan. Among the move options for this week (roll, one, two, three: "best" is
# left out, it is the same solve with week 1 left free), the fewest moves whose vs_roll is within RECOMMEND_MARGIN
# points of the best vs_roll. RECOMMEND_MARGIN is MIN_PROFIT (FL-110): each extra move this week has to earn the same
# profit the rule asks of any move. It replaced an undocumented 0.5 the browser applied on its own.
RECOMMEND_OPTIONS = ("roll", "one", "two", "three")
RECOMMEND_MARGIN = MIN_PROFIT


def recommended(plans, margin=RECOMMEND_MARGIN, modes=("balanced",)):
    """{mode: plan key or None} for the requested modes (default: ("balanced",); replays pass ("safe",)/("chase",)).

    Missing / ambiguous: a mode with none of the move options -> None for it, never another mode's plan. A plan
    without vs_roll (saved before that field existed) can't be compared, so it is left out; if no plan of the mode
    has one, that mode is None. Equal vs_roll: the option with fewer moves wins (the order of RECOMMEND_OPTIONS)."""
    out = {}
    for mode in modes:
        keys = [k if mode == "balanced" else f"{mode}_{k}" for k in RECOMMEND_OPTIONS]
        keys = [k for k in keys if k in (plans or {}) and plans[k].get("vs_roll") is not None]
        if not keys:
            out[mode] = None
            continue
        top = max(plans[k]["vs_roll"] for k in keys)
        out[mode] = next(k for k in keys if plans[k]["vs_roll"] >= top - margin - 1e-9)
    return out


def planner_settings(n_gws):
    """Everything the browser's planner (site/plan-solver.js, Re-plan and Transfer paths' Optimise) needs to solve with
    the same maths as solve() and strategy_plans (FL-075), shipped in data.json plan_rules: the shortlist sizes, the
    objective's decay and bench weight, hits, the weekly move cap, how many weeks the ownership term covers and the
    variance formula.
    n_gws: the plan's length, for eo_weeks when EO_WEEKS is None (the whole plan)."""
    out = {"pool": dict(POOL), "decay": DECAY, "bench_w": BENCH_W, "gk_bench_w": GK_BENCH_W, "wc_bench_w": WC_BENCH_W,
           "hit": HIT, "max_moves_week": MAX_MOVES_WEEK,
           "eo_weeks": EO_WEEKS or n_gws,
           "variance": {k: list(v) for k, v in VARIANCE.items()}, "variance_other": list(VARIANCE_OTHER)}
    if FT_SCALE is not None:
        out["ft_scale"] = list(FT_SCALE)
    return out


def strategy_plans(players, squad, sell, bank, ft0, gws, options, eo=None, modes=("balanced",),
                   safe_opponents=None, strategies=None, budgets=None, **kw):
    """Optimiser plans per move option (and optional replay modes). options: [(key, week1_moves)]. Returns ({key: plan}, notes).
    Live builds use the default modes=("balanced",) and produce "best", "roll", "one", "two", "three".
    Replays (strategy_replay.py) may pass extra modes ("safe", "chase") along with their `strategies` weights and
    `budgets` dicts; requesting a non-balanced mode without its settings raises ValueError (no silent defaults).
    Missing input for replay modes: without field ownership (eo None or empty) non-balanced modes are skipped with a note."""
    notes = []
    extra = [m for m in modes if m != "balanced"]
    for m in extra:
        if not strategies or m not in strategies or not budgets or m not in budgets:
            raise ValueError(f"mode {m!r} requires explicit strategies and budgets dicts (retired from optimise.py in FL-307)")
    base = dict(players=players, squad=squad, sell=sell, bank=bank, ft0=ft0, gws=gws, **kw)
    free = []   # (other args, plan) for each solve with week 1 left free (the "best" option)

    def run(**a):
        """solve(), but skip a run that would repeat a plan already found (FL-118). A run that fixes week 1 at
        n moves repeats an earlier run with week 1 left free when every other argument is the same and that plan,
        proven optimal, made exactly n moves in week 1: the fixed-n problem only removes plans the free run had
        already beaten, so its plan is optimal there too. Only proven-optimal plans are reused; one that stopped at
        the time limit (optimal False) or found nothing is never reused, and the run goes ahead as before. The reused
        plan is a deep copy, so later edits (hit_gain) can't leak between plans."""
        n = a.get("week1_moves")
        other = tuple(sorted((k, id(v) if isinstance(v, dict) else v) for k, v in a.items() if k != "week1_moves"))
        if n is not None:
            for o, r in free:
                if o == other and r["optimal"] and len(r["weeks"][0]["in"]) == n:
                    SKIPPED.append(n)
                    return copy.deepcopy(r)
        r = solve(**base, **a)
        if n is None and r:
            free.append((other, r))
        return r

    bookings = kw.get("bookings", ())
    none = (solve(**{**base, "bookings": (), "locked": (), "banned": ()}, week1_moves=0, freeze_after=0)
            if bookings else run(week1_moves=0, freeze_after=0))          # keep the squad for the whole plan
    if not none:
        return {}, ["no plan without transfers could be worked out"]
    v0 = none["value"]
    modes = [m for m in modes if m == "balanced" or eo]
    if extra and not eo:
        notes.append("no field ownership: non-balanced replay modes skipped")
    plans = {}

    # FL-300: is a necessary hit allowed this week? Only if NO hit-free plan can field eleven who can play: a probe
    # solve with every ruled-out player's first-week xP set to OUT_PENALTY (so free transfers and the bench go to
    # replacing them first) still starts one. Balanced's own best plan isn't the test: it may spend the free transfer
    # on a bigger upgrade and leave a 0-xP starter in, and a hit then would be a hit for points. No squad player
    # ruled out: no probe (no extra solve). Probe failed: no necessary hit (said in a note).
    # Fixture scenarios (scenarios.json) carry their own xP, which the penalty can't reach: no necessary hit then, said.
    out_now, pen = [], None
    if any(players.get(i, {}).get("out") for i in squad):
        if kw.get("scenarios"):
            notes.append("necessary-hit check skipped: fixture scenarios in use")
        else:
            pen = {i: (dict(p, xp={**p["xp"], gws[0]: OUT_PENALTY}) if p.get("out") else p) for i, p in players.items()}
            probe = solve(**{**base, "players": pen}, max_hits=0)
            out_now = no_chance_starters(probe, players) if probe else []
            if not probe:
                notes.append(f"necessary-hit check: {LAST_FAIL[0] or 'no plan'}; no necessary hit considered")
    hit_cap = [NECESSARY_HITS] + [0] * (len(gws) - 1) if out_now else 0
    if out_now:
        notes.append(f"necessary hit allowed this week: no hit-free plan can avoid starting {len(out_now)} player(s) "
                     f"with no chance of playing ({', '.join(str(i) for i in out_now)})")

    def necessary(free_r, hit_args, label, ref=None):
        """FL-300: the plan with a necessary hit if it starts fewer no-chance players than any hit-free plan can (the
        probe) and beats the hit-free plan by MIN_PROFIT; otherwise free_r. The hit-free plan is free_r, or when the
        option has none (its move count or a strategy's budget can't be met without the hit), ref: for Balanced its
        best hit-free plan (best_free, FL-312), for a replay strategy Balanced's hit-free plan for the option. No
        hit-free plan to compare with at all (ref None too): the hit isn't judged on profit, said in a note."""
        if not out_now:
            return free_r
        # solved with the same penalty, so the hit goes on fielding players who can play rather than on points; then
        # the penalty is taken back out of the figures (any ruled-out starter is scored at his real xP again)
        r = solve(**{**base, "players": pen}, **hit_args, max_hits=hit_cap)
        if not r or not sum(w["hits"] for w in r["weeks"]):
            return free_r
        fix = round(sum(players[i]["xp"].get(gws[0], 0.0) - OUT_PENALTY for i in no_chance_starters(r, players)), 2)
        for f in ("value", "xp_total"):
            r[f] = round(r[f] + fix, 2)
        r["weeks"][0]["xp"] = round(r["weeks"][0]["xp"] + fix, 2)
        ref_out = len(out_now)   # the fewest any hit-free plan can start
        base_r = free_r or ref
        gain = r["value"] - base_r["value"] if base_r else None
        if base_r is None:
            notes.append(f"{label}: no hit-free plan to compare the necessary hit with; profit rule not applied")
        if len(no_chance_starters(r, players)) >= ref_out or (base_r and gain < MIN_PROFIT):
            why = "starts no fewer players who can't play" if len(no_chance_starters(r, players)) >= ref_out else \
                f"{gain:+.1f} vs no hit, under the {MIN_PROFIT:g} profit rule"
            notes.append(f"{label}: necessary hit not taken ({why})")
            return free_r
        r["necessary_hit"] = True
        if gain is not None:
            r["hit_gain"] = round(gain, 2)
        notes.append(f"{label}: necessary hit taken")
        return r

    def keep_squad(r, label):
        """FL-073: r if it makes no moves or clears the profit rule; otherwise the keep-squad plan, with a note."""
        if bookings or not sum(len(w["in"]) for w in r["weeks"]) or r["value"] >= v0 + MIN_PROFIT:
            return r
        notes.append(f"{label}: {r['value'] - v0:+.1f} vs no transfers, below the {MIN_PROFIT:g} profit rule: keep-squad plan used")
        return copy.deepcopy(none)

    def fallback(mode, key):
        """FL-140: Play safe / Chase rank found no plan of their own: Balanced's plan stands in, said in a note (Health)
        and on the plan (fallback), never passed off as the strategy's own."""
        notes.append(f"{mode} {key}: {LAST_FAIL[0] or 'no plan'}; Balanced's plan shown instead")
        return dict(bal, fallback="balanced")

    free_best = []   # FL-312: Balanced's best hit-free plan, solved once when an option needs it as the yardstick

    def best_free():
        """FL-312: the plan "not taking the hit" means for an option with no hit-free plan of its own (two moves on one
        free transfer can't be made without a hit): the best hit-free plan with week 1 left free (the "best" option's
        own solve, reused through run()). Missing (that solve failed): the keep-squad plan, which is always hit-free,
        so a necessary hit is never kept without the profit rule."""
        if not free_best:
            free_best.append(run(week1_moves=None, max_hits=0) or none)
        return free_best[0]

    for key, n in options:
        bal_free = run(week1_moves=n, max_hits=0)
        why_none = LAST_FAIL[0]
        bal = necessary(bal_free, dict(week1_moves=n), f"balanced {key}", ref=best_free() if out_now and not bal_free else None)
        if not bal:
            if why_none == "infeasible":
                notes.append(f"balanced {key}: needs a hit that isn't a necessary hit: dropped")
            else:   # FL-140: a solver failure isn't a rule; said as one (a warning on Health, not a normal drop)
                notes.append(f"balanced {key}: {why_none or 'no plan'}; option left out")
            continue
        if bal and key == "roll":   # Play safe and Chase rank are then held to their budgets against the plan Balanced shows
            bal = keep_squad(bal, "balanced roll")
        for mode in modes:
            if mode == "balanced":
                r = bal
            else:
                b_lim = budgets[mode]
                floor = bal["value"] - b_lim - TIE if mode == "safe" else (bal or none)["value"] - b_lim
                if not bookings and bal["value"] >= v0 + MIN_PROFIT:
                    floor = max(floor, v0 + MIN_PROFIT)   # still a clear profit on doing nothing
                st = dict(week1_moves=n, eo=eo, eo_weeks=EO_WEEKS or len(gws), floor=floor, **strategies[mode])
                if mode == "safe" and safe_opponents is not None:
                    st.update(opposing_fixtures=safe_opponents, opposing_penalty=0.5)
                r = necessary(run(**st, max_hits=0), st, f"{mode} {key}",
                              ref=bal_free or (best_free() if out_now else None))
                r = r or fallback(mode, key)
            if key == "roll" and mode != "balanced":
                r = keep_squad(r, f"{mode} roll")
            moves = sum(len(w["in"]) for w in r["weeks"])
            if not bookings and moves and r["value"] < v0 + MIN_PROFIT:
                notes.append(f"{mode} {key}: {r['value'] - v0:+.1f} vs no transfers, below the {MIN_PROFIT:g} profit rule: dropped")
                continue
            r = dict(r)   # Play safe / Chase rank may fall back to the Balanced plan object: keep their figures apart
            r["vs_none"] = round(r["value"] - v0, 2)
            r["vs_balanced"] = round(r["value"] - bal["value"], 2) if bal else None
            plans[key if mode == "balanced" else f"{mode}_{key}"] = r
    # FL-110: a plan with moves this week must beat rolling this week by MIN_PROFIT (same strategy's Roll plan)
    rolls = {}
    for k in list(plans):
        if not plans[k]["weeks"][0]["in"]:
            continue
        mode = k.split("_")[0] if "_" in k else "balanced"
        ref = plans.get("roll" if mode == "balanced" else f"{mode}_roll")
        if ref is None:   # no Roll option asked for: Balanced's Roll plan, solved once, as the yardstick
            if "balanced" not in rolls:
                r0 = run(week1_moves=0, max_hits=0)
                rolls["balanced"] = keep_squad(r0, "balanced roll") if r0 else (None if bookings else none)
            ref = rolls["balanced"]
        if ref is None:  # a booking can make rolling impossible
            continue
        gain = plans[k]["value"] - ref["value"]
        if gain < MIN_PROFIT:
            notes.append(f"{k}: {gain:+.1f} vs rolling this week, below the {MIN_PROFIT:g} profit rule: dropped")
            del plans[k]
    # FL-140: a plan from a solve that stopped at its time limit with a feasible plan in hand is kept, but
    # said: it is the best found, not proven the best
    for k, pl in plans.items():
        if not pl.get("optimal", True):
            notes.append(f"{k}: the solver stopped at its time limit, so this is the best plan it found, not proven best")
    return plans, notes


def _check(weeks, players, squad, sp, buy, bank, init, locked, banned):
    """Re-check a plan against the FPL rules independently of the solver. Returns a reason, or None if it's legal."""
    have = {i for i, x in init.items() if x}
    money = bank
    for wk in weeks:
        if not set(wk["out"]) <= have or set(wk["in"]) & have:
            return f"GW{wk['gw']}: sells a player not owned or buys one already owned"
        money += sum(sp[i] for i in wk["out"]) - sum(buy[i] for i in wk["in"])
        have = (have - set(wk["out"])) | set(wk["in"])
        if money < -0.05:
            return f"GW{wk['gw']}: over budget by £{-money:.1f}m"
        if set(wk["xi"]) | set(wk["bench"]) != have:
            return f"GW{wk['gw']}: lineup doesn't match the squad"
        for pos, n in SHAPE.items():
            if sum(1 for i in have if players[i]["pos"] == pos) != n:
                return f"GW{wk['gw']}: wrong number of {pos}"
        clubs = {}
        for i in have:
            clubs[players[i]["team"]] = clubs.get(players[i]["team"], 0) + 1
        held = club_over(squad, players)
        for t, c in clubs.items():
            limit = CLUB_MAX if wk["in"] else CLUB_MAX + held.get(t, 0)
            if c > limit:
                return f"GW{wk['gw']}: {c} from one club" + (" in a week with transfers" if wk["in"] and t in held else "")
        if len(wk["xi"]) != 11 or wk["captain"] not in wk["xi"]:
            return f"GW{wk['gw']}: invalid starting XI or captain"
        if any(i not in have for i in locked if i in players) or have & set(banned):
            return f"GW{wk['gw']}: breaks a lock or ban"
    return None
