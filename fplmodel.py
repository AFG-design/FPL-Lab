"""FPL Lab projection model.

project(ctx, as_of, params) projects expected points for every player for the
gameweeks starting at `as_of`, using only information from gameweeks before it.
That makes the same code usable for live projections and for backtests.
"""
import math, re, datetime as dt
import warnings
import numpy as np
from collections import defaultdict
from odds import one_row_per_fixture

P_UNKNOWN_WEEKS = 6  # 'Unknown return date': availability climbs over 6 gameweeks rather than 3

POS = {1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"}
DC_THR = {"DEF": 10, "MID": 12, "FWD": 12}   # FPL 2025/26+ rules: defensive contributions needed for 2 points

DEFAULTS = {
    # tuned by backtest.py on GW3-7 of 2026/27 (grid search, tune.py, since removed); recency and minutes re-tested with bench.py
    # (GW3-7 of 2026/27 plus GW4-38 of 2025/26)
    "recency": 0.8,        # weight per gameweek back, player rates (0.7 before bench.py; 0.8 = same accuracy, better top picks)
    "team_recency": 0.93,  # weight per gameweek back, team ratings
    "xg_weight": 0.7,      # team ratings: share from xG (rest from real goals)
    "prior_games": 4.0,    # team ratings: games of league-average prior
    "home": 1.05,          # home goal multiplier (away = 1/home). FL-114 (13 Nov): 1.12 and 1.20 (nearer the ~1.20
                           # measured) not adopted: 5-GW picks CI includes 0 in both past seasons; 1.20 also cut this
                           # season's 1-GW picks (CI below 0). Better this season at 4 origins: re-check about GW20.
    "w_pos": 450.0,        # pseudo-minutes of positional average
    "w_pos_map": {"saves": 2000.0},  # FL-323: per-rate positional prior pseudo-minutes (None = use w_pos for every rate).
                           # Targeted change (Saves part), Adopt as Marginal (21 Dec 2026, model log): pooled Saves
                           # sq. error -0.00697 [-0.01078, -0.00298] better, pooled squared miss -0.0014 [-0.0021, -0.0007]
                           # better, GKP corr up in all 3 seasons. Re-check at season end against {"w_pos_map": null}.
                           # Bad key/value raises (no silent default).
    "pos_last": True,      # FL-283: before this season has POS_MIN_REG regulars (180+ minutes) in a position, its
                           # positional average comes from last season's rates (priors.json), not 0. False = the old
                           # behaviour (every positional rate 0 in GW1-2), kept only so bench.py can pair the fix.
    "w_last": 600.0,       # pseudo-minutes of last-season rate
    "dc_prior_mins": True, # FL-176: DefCon's last-season weight from the minutes that recorded DefCon (prior "dc_mins"),
                           # not all minutes. False = the old behaviour (seasons without DefCon counted as 0 DefCon at
                           # full weight), kept only so bench.py can pair the fix against it.
    "archive_dc_backfill": True,  # FL-212: archive.py uses committed FPL 2024/25 DefCon backfill (archive_dc/2024-25.json)
                                  # when a past season's vaastav CSV lacks defensive_contribution. False = main before FL-212.
                                  # Bench-only for projections (live model unchanged); tools/train_xmins_sell.py and
                                  # tools/retrain_minutes.py call archive.load_season too, so a retrain on 2025-26 now gets
                                  # the backfill by default.
    "cred_recency": 0.9,   # how much this season counts against the priors: his minutes weighted by this per GW back.
                           # None = old behaviour (the recency-weighted minutes, which never pass ~450 at recency 0.8,
                           # so this season is capped at ~30% of a rate). recency still sets WHICH games count.
                           # 0.9 for xG and DC: Adopt as Marginal (14 Nov 2026, model log); re-check at GW20 and
                           # season end, revert (None) if the pooled 5-GW gain has gone.
    "cred_parts": ["xg", "dc"],   # rates cred_recency applies to; None = every rate (tested: worse for bonus, saves)
    "pen_xg": 0.05,        # extra xG per 90 for the first-choice penalty taker
    "min_window": 5,       # gameweeks of minutes history
    "dc_blend": 15.0,      # FL-224: pseudo-games for DC hit-rate shrinkage toward p_dc_model. Must be finite >= 0
                           # (not bool; any other value raises; n=0 with dc_blend=0 falls back to p_dc_model).
                           # 15.0: Adopt as Marginal (20 Nov 2026, model log; targeted change, DC part); re-check at
                           # season end against {"dc_blend": 4.0}, revert if the DC part gain has gone.
    "dc_r": 10,            # FL-177: tail for the DefCon chance (p_dc_model, p_dc_sub; dc_tail). r > 0 = negative
                           # binomial with the same mean and size r (variance mu + mu^2/r, a fatter tail); None = Poisson
                           # (the old behaviour). Any other value raises. Other p_at_least callers stay Poisson.
                           # 10: Adopt as Marginal (20 Nov 2026, model log; targeted change, DC part); re-check at season
                           # end against {"dc_r": null}, revert if the DC part gain has gone.
    "bonus_scale": 0.95,   # Adopt as Marginal (24 Nov 2026, targeted: Bonus part); pooled Bonus sq. err -0.00081 better,
                           # Top-30 Bonus r/p 1.36 -> 1.14. Re-check at season end against {"bonus_scale": 0.8}.
    "def_bonus_mult": 1.0, # FL-160: bonus multiplier for DEF and GKP only (1.0 = current behaviour; MID/FWD unchanged).
                           # Must be a finite number > 0 (not bool); any other value raises (no silent default).
    "assist_mult": 1.2,    # FPL awards more assists than xA (rebounds, won pens, deflections). FL-114 (13 Nov): 1.0
                           # not adopted (5-GW picks CI includes 0 in both past seasons)
    "fwd_assist_mult": 1.8,  # FL-248: assist multiplier for FWD only (GKP/DEF/MID keep assist_mult = 1.2). Must be
                             # finite >= 0 (not bool; any other value raises; no silent default). 1.2 = old behaviour.
                             # 1.8: Adopt as Marginal (22 Nov 2026, model log; targeted change, Assists part); re-check
                             # at season end against {"fwd_assist_mult": 1.2}, revert if the Assists part gain has gone.
    "goal_mult": 0.88,     # scales goal expectation. FL-114 (13 Nov): 1.0 not adopted (5-GW picks CI includes 0 in
                           # both past seasons); +0.34 this season at 4 origins, so re-check about GW20
    "goal_cap": None,      # FL-246: optional cap on each team's summed player expected goals per fixture, as a multiple
                           # of mu_f (e.g. 1.0 = cap at mu_f; scale down teams that overshoot, never scale up).
                           # None = off (bit-for-bit unchanged). Must be None or a finite number > 0 (not bool);
                           # any other value raises (no silent default).
    "cs_k": 0.9,           # P(clean sheet) = exp(-cs_k * mu); real CS rates beat a plain Poisson
    "cal_slope": 1.0,      # final calibration: xP = slope * raw + intercept * P(appears). FL-333 (21 Dec 2026, ADR 0004):
    "cal_int": 0.0,        # owner product decision — show un-squashed raw xP (replaces FL-294 0.95/0.04).
    "mid_cut": 0.15,       # FL-371: points per match taken off a projection of 2-3.5, fading to 0 at 1.5 and 4 (mid_cut()).
                           # Players there scored about 0.17 less than projected in 2024/25 and 2025/26. 0.0 = off.
    "sim_sigma": 0.5,      # uncertainty in each player's true scoring rate (log scale) in the simulation
    "sim_match": True,     # shift simulated scores so their average equals the projection
    "fx_out": False,       # FL-223: also return each fixture's simulation inputs (players[pid]["fx"]) for league_sim.py.
                           # Output only: xP, detail and dist are the same with it on or off (league_sim.py checks).
    "sim": 0,              # simulated outcomes per fixture for points distributions (0 = off; build.py uses 4000).
                           # 2025/26 + 2026/27 check: chance of 10+ / 6+ / 2-or-fewer error 0.111 vs 0.119 for a normal
                           # curve on the variance formula (no model 0.122). The formula still fits the spread better,
                           # so optimise.variance stays for Play safe / Chase rank.
    "use_flags": True,     # use FPL injury / availability flags
    "mkt_w": 0.7,          # weight of betting-market team ratings vs xG ratings (geometric blend); backtest GW3-7
    "direct_w": 0.85,      # weight of a fixture's own market expected goals, when its odds exist
    "mkt_recency": 0.9,    # weight per gameweek back for market ratings
    "opp_adj": 0.5,        # opponent-adjusted form: past xG/xA divided by (opponent defence rating) ** opp_adj.
                           # GW3-7: corr unchanged, top-30 over-projection +0.22 -> +0.13
    "sp_match": 0.0,       # set-piece matchups: set-piece xG scaled by (opponent set-piece xG conceded / average) ** sp_match.
                           # Off: GW3-7 corr 0.417 -> 0.416. Re-test with bench.py '{"sp_match": 0.5}' as data grows
    "sp_prior": 4.0,       # games of league-average prior for team set-piece conceding
    "min_valid": True,     # minutes history: skip blank gameweeks and weeks before the player joined
    "min_recency": 0.4,    # weight per gameweek back for minutes: who starts changes faster than how good he is
    "hist_flags": True,    # backtests only (use_flags off): rule a player out if he was flagged at that deadline
    "hist_honest": True,   # backtests only (use_flags off), FL-068: judge each forecast on what was known at its deadline:
                           # weeks out from the status and news logs as they stood then (known_out), not today's notes;
                           # no zero for being unavailable today. False = the old, hindsight backtest, for comparisons.
    "xg_club_then": True,  # FL-065: a player's past xG counts for the club he played for that week, and his past
                           # opponents are that club's (clubs_then), in the live model as in backtests. False = old
                           # behaviour: today's club (in a backtest: his club at the forecast deadline).
    "hist_odds_ahead": 0,  # backtests only (use_flags off): a fixture's own odds count only this many GWs past the
                           # forecast week. The live odds file holds the next round only, so a forecast made at GW k
                           # never had GW k+1's odds; the archive does (pre-match or closing prices), which leaked.
    "use_out": True,       # skip weeks a player was injured, suspended or away when judging his minutes
    "late_abs": True,      # injury news around a gameweek explains a regular's non-start that week (late_news_absences);
                           # False = old behaviour
    "doubt_abs": True,     # a 'd' <=75% flag at a gameweek's deadline explains a regular's non-start that week
                           # (doubtful_absences); False = old behaviour. Split from late_abs for FL-031's one-at-a-time test
    "news_abs": True,      # count a cleared-news 0-minute week as an absence (news_absences); False = old behaviour
    "eu_cut": 0.93,        # FL-115: a starter's start chance in a league game within the European window (euro_window:
                           # 2 days before to 3 after a European match, not the same day); 70% of the rested starts come
                           # off the bench. 1.0 = no cut. The weeks come from ctx["congestion"] (build.py: europe.json;
                           # bench/backtest: europe_hist.json and europe.json). No European data = no cut, said in meta.
    "start_prior": 0.0,    # pseudo-games of last season's start rate (priors.json), for players with little history
    "xmins": True,         # start chance / minutes from the external XGBoost model in xmins.py instead of the weighted
                           # counts below; availability, Europe and the return ramp still apply on top. bench.py vs counts:
                           # corr +0.005 / +0.016 / +0.014 (2026/27, 2025/26, 2024/25); start-chance Brier -20%.
                           # Model files missing or xgboost not installed: project() raises (no silent fallback).
    "xmins_skip_out": False,  # leave weeks he was out (ctx["out"]) out of the xMins history, as the counts do. FL-114
                              # (13 Nov): no effect on past seasons (the archive has no injury flags), this season
                              # 5-GW picks -0.05 [-0.15, 0.00]; not adopted. FL-094's returners: 0.54 -> 0.58 start chance
    "xmins_sell": False,   # next GW only: start chance / minutes from the selling-informed xMins model (xmins.predict_sell,
                           # + net selling before the deadline, selling.py); later GWs keep the plain model. Off: shadow only
                           # (build.py saves it beside the live numbers). Needs ctx["sell"], else project() raises.
    "save_split": True,    # FL-079: goalkeeper save points worked out for a start and a sub appearance separately,
                           # then weighted by their chances; False = old behaviour (one Poisson on expected minutes)
    "new_signings": True,  # FL-030: a mover keeps his minutes from his old club; a player new to the PL gets a price-band
                           # start chance fading over 5 games (ARRIVAL_START). False = old behaviour
    "dc_fixture": True,    # FL-080: DefCon chance per start (his own starts, fixture by fixture) and per sub appearance,
                           # with no 60-minute gate (FPL has none); False = old behaviour (per GW, 60+ minutes only)
    "return_ramp": (0.6, 0.7),  # start chance vs normal in the 1st and 2nd game back; 2025/26 regulars
                                # returning after 2+ games out started 49% then 59% of the time (normal ~86%)
    "xmins_no_hist_guard": True,  # FL-175: do not feed history_gws==0 (all-NaN history) players into xMins XGBoost
                                  # (which sent NaN down the starter branch -> ~0.94 p_start for unused bench players).
                                  # Uses last-season start_rate where available, else 0 (then FL-030 ARRIVAL_START).
                                  # Must be bool; False = old behaviour for bench.py pairing.
    "xmins_fit_div": 0.96,        # Fit-player conditioning for plain xMins on next GW (k==0) only: xmins was trained
                                  # without injury flags (~4-5% unconditional absence baked in), while live/status-log
                                  # runs also multiply by availability flags (av). Whenever pre-deadline flags are
                                  # observed for as_of (use_flags or as_of in status_rows), scale p_start to
                                  # P(start | fit) = min(0.98, p_start / xmins_fit_div) and cap p_sub <= 1 - p_start,
                                  # so ps = av * P(start | fit) obeys Bayes' rule for fit (av=1) and doubtful players
                                  # while out players (av=0) stay 0. Missing snapshot (past-season archives): untouched
                                  # (no silent default). Must be finite in (0.5, 1.0] (1.0 = off); any other value raises.
    "goal_share_w": 0.25,         # Weight of causal team xG share (player xG / team xG while on pitch, shrunk toward
                                  # prior and positional share, times 0.96 * mu_f) blended with the plain goal_mult *
                                  # xg90 * atk rate. 0.0 = old behaviour; must be finite in [0, 1] (not bool), else
                                  # raises. Missing season history falls back to prior/positional share; weeks with
                                  # team xG <= 0.05 skipped. Adopt as Marginal (24 Nov 2026, targeted: Goals part);
                                  # re-check at season end against {"goal_share_w": 0.0}.
    "xi_w": 1.0,           # FL-352: one XI per club. How far each club's start chances move toward a real line-up in every
                           # projected gameweek (1 keeper + 10 outfield): 0 = off (the model before FL-352), 1 = all the way.
                           # Must be finite in [0, 1] (not bool), else raises. See one_xi().
    "xi_by_pos": False,    # FL-352: split the 10 outfield starters into DEF / MID / FWD as the club has lined up over its
                           # last XI_FORM_GWS games (FPL positions), instead of one outfield total. Must be bool.
    "ban_risk": True,      # FL-355: later gameweeks allow for a ban from yellow cards (BANS, ban_step). Next gameweek is
                           # never touched: FPL's own flag covers a ban already earned. Must be bool; False = the old model.
}

# FL-355: Premier League yellow-card bans: (cards reached, only up to the club's Nth league match, matches missed).
# Three seasons of data agree: 0 of 76 players who reached 5 by match 19 played the next match; 144 of 152 who reached 5
# after it did.
BANS = ((5, 19, 1), (10, 32, 2), (15, 38, 3))
# One card from a live ban, players are booked less than their record says: 14.4% of appearances against 20.7% expected
# (n=631; 0.66, 0.62 and 0.76 of expected in 2026/27, 2025/26 and 2024/25). Two cards away: 18.6% against 18.2%.
CAREFUL = 0.7

XI_FORM_GWS = 5    # club games used for its usual DEF / MID / FWD split (one_xi)
XI_MIN_PS = 0.01   # players with less start chance than this never gain from a team-mate's absence



def euro_window(kickoff_date, euro_dates):
    """FL-115: a league fixture counts as a European week when it is from 2 days before to 3 days after a European match,
    but not on the same day. One rule for build.py (europe.json), backtest.py and bench.py (europe_hist.json)."""
    return [d for d in euro_dates if -2 <= (kickoff_date - d).days <= 3 and (kickoff_date - d).days != 0]


def europe_dates(path, teams, season=None):
    """FL-115: {team id: [dates]} for the European window, for backtests and the bench.
    season None: this season from europe.json as build.py reads it (a competition marked "confirmed": false skipped).
    season "2024-25" etc.: europe_hist.json (tools/europe_hist.py, openfootball, every stage as played).
    teams: [{"id", "short_name"}]. Missing file -> {} (no cut, and the caller says so); a club short name the season's
    teams don't have is skipped (promoted/relegated sides). Unreadable file raises."""
    import datetime as _dt, json as _json, os as _os
    if not _os.path.exists(path):
        return {}
    short = {t["short_name"]: t["id"] for t in teams}
    d = _json.load(open(path))
    out = {}
    if season is None:
        for comp, c in d["competitions"].items():
            if c.get("confirmed") is False:
                continue
            for s in c["teams"]:
                if s in short:
                    out.setdefault(short[s], []).extend(_dt.date.fromisoformat(x) for x in c["dates"])
    else:
        for s, comps in d["seasons"].get(season, {}).items():
            if s in short:
                out[short[s]] = [_dt.date.fromisoformat(x) for v in comps.values() for x in v]
    return out


def euro_weeks(fixtures, team_dates):
    """{(team id, gameweek)} for every fixture in a European window. team_dates: {team id: [datetime.date]}.
    A fixture with no gameweek or kick-off time is skipped (it can't be placed)."""
    import datetime as _dt
    out = set()
    for f in fixtures:
        if not f.get("event") or not f.get("kickoff_time"):
            continue
        kd = _dt.date.fromisoformat(f["kickoff_time"][:10])
        for t in (f["team_h"], f["team_a"]):
            if team_dates.get(t) and euro_window(kd, team_dates[t]):
                out.add((t, f["event"]))
    return out

POS_MIN_REG = 5          # FL-283: regulars (180+ minutes this season) a position needs before its own average is used
POS_LAST_MIN_MINS = 900  # FL-283: prior minutes a player needs to count towards last season's positional rate


def pos_prior_last(ctx):
    """FL-283: last season's positional rates per 90, from priors.json, for GW1-2 (before anyone has 180 minutes).

    Minutes-weighted average of each player's prior per-90 rates, by his position now, over players with at least
    POS_LAST_MIN_MINS prior minutes (same seasons and 2:1 weights as make_priors.py). DefCon is weighted by "dc_mins",
    the minutes of seasons that recorded DefCon (FL-176); a prior without dc_mins uses mins. A position with no
    qualifying player is left out: project() then keeps this season's rate or marks it "none". dchit isn't in the priors: 0, as before
    (nothing reads it). Cached in ctx.
    """
    if "_pos_last" in ctx:
        return ctx["_pos_last"]
    key = {"xg": "xg90", "xa": "xa90", "bonus": "bonus90", "saves": "saves90", "yc": "yc90", "dc": "dc90"}
    num, den, dnum, dden = defaultdict(float), defaultdict(float), defaultdict(float), defaultdict(float)
    for pid, pr in (ctx.get("priors") or {}).items():
        e = ctx["elements"].get(int(pid)) if str(pid).isdigit() else None
        m = pr.get("mins") or 0
        if e is None or m < POS_LAST_MIN_MINS:
            continue
        pos = POS[e["element_type"]] if e["element_type"] in POS else None
        if pos is None:
            continue
        den[pos] += m
        for k, f in key.items():
            if k != "dc":
                num[(pos, k)] += pr.get(f, 0.0) * m
        dm = pr.get("dc_mins", m)
        if dm:
            dnum[pos] += pr.get("dc90", 0.0) * dm
            dden[pos] += dm
    out = {}
    for pos in den:
        out[pos] = {k: num[(pos, k)] / den[pos] for k in key if k != "dc"}
        out[pos]["dc"] = dnum[pos] / dden[pos] if dden[pos] else 0.0
        out[pos]["dchit"] = 0
    ctx["_pos_last"] = out
    return out


def poisson(k, mu):
    return math.exp(-mu) * mu ** k / math.factorial(k)


def exp_floor_div(mu, d, kmax=15):
    return sum((k // d) * poisson(k, mu) for k in range(kmax))


def p_at_least(mu, k):
    if mu <= 0:
        return 0.0
    return max(0.0, 1 - sum(poisson(i, mu) for i in range(k)))


def p_at_least_nb(mu, k, r):
    """FL-177: P(X >= k) for a negative binomial with mean mu and size r (variance mu + mu^2/r). Stable recurrence,
    no new dependency: pmf(0) = p^r with p = r / (r + mu), pmf(i) = pmf(i-1) * (i - 1 + r) / i * (1 - p). As r grows it
    tends to p_at_least (Poisson). mu <= 0 -> 0.0, as p_at_least. r must be > 0 (raises otherwise: no silent default)."""
    if r is None or not r > 0:
        raise ValueError(f"p_at_least_nb: size r must be > 0, got {r!r}")
    if mu <= 0:
        return 0.0
    if k <= 0:
        return 1.0
    p = r / (r + mu)
    term = math.exp(r * math.log(p))
    below = term
    for i in range(1, k):
        term *= (i - 1 + r) / i * (1 - p)
        below += term
    return max(0.0, 1 - below)


def dc_tail(mu, k, r):
    """FL-177: chance of k+ defensive contributions at expected count mu. r None: Poisson (p_at_least, exactly main's
    numbers); r > 0: negative binomial of size r; anything else raises in p_at_least_nb."""
    return p_at_least(mu, k) if r is None else p_at_least_nb(mu, k, r)


US_TO_FPL = {"BRI": "BHA", "FLH": "FUL", "LED": "LEE", "NOT": "NFO"}


def understat_sp(boot, fixtures, shots_cache, us_players):
    """Per-gameweek set-piece xG for each FPL player, and set-piece xG conceded by each FPL team."""
    SET = {"FromCorner", "SetPiece", "DirectFreekick"}
    short = {t["short_name"]: t["id"] for t in boot["teams"]}
    fx = {(f["team_h"], f["team_a"]): f["event"] for f in fixtures if f["event"]}
    us_to_fpl = {v["us_id"]: int(k) for k, v in (us_players or {}).items()}
    sp_player = defaultdict(lambda: defaultdict(float))
    sp_against = defaultdict(lambda: defaultdict(float))
    for m in (shots_cache or {}).get("matches", {}).values():
        h = short.get(US_TO_FPL.get(m["h"], m["h"])); a = short.get(US_TO_FPL.get(m["a"], m["a"]))
        g = fx.get((h, a))
        if not g:
            continue
        sp_against[h][g] += 0.0; sp_against[a][g] += 0.0  # mark the game as played
        for sh in m["shots"]:
            upid, xg, sit, side = sh[0], sh[4], sh[6], sh[8]
            if sit not in SET:
                continue
            conceding = a if side == "h" else h
            sp_against[conceding][g] += xg
            pid = us_to_fpl.get(upid)
            if pid:
                sp_player[pid][g] += xg
    return {"player": sp_player, "against": sp_against}


OUT_STATUS = ("i", "s", "n", "u")

# FL-030: start chance of a player new to the Premier League, by price at arrival (now_cost, tenths of £m), for his
# first ARRIVAL_GAMES registered club games. Share of those games started by 2022/23-2023/24 arrivals (no PL minutes in
# the two seasons before; vaastav archive), so 2024/25 and 2025/26 stay out of sample for bench.py.
ARRIVAL_GAMES = 5
ARRIVAL_START = ((45, 0.07), (54, 0.23), (69, 0.21), (10 ** 6, 0.30))


def out_weeks(boot, status_log=None, hindsight=True):
    """Gameweeks each player missed through injury, suspension or absence: {pid: {gw}}.

    Two sources: the status saved before each deadline in history/status.json (build.py), and,
    for players flagged right now, every deadline since FPL added the current note (news_added).
    hindsight=False keeps only the first (genuine, at-the-time) source."""
    out = defaultdict(set)
    for g, rows in (status_log or {}).get("gws", {}).items():
        for pid, (st, ch) in rows.items():
            if st in OUT_STATUS or (ch is not None and ch <= 25):
                out[int(pid)].add(int(g))
    if not hindsight:
        return out
    deadlines = [(e["id"], e.get("deadline_time")) for e in boot.get("events", []) if e.get("deadline_time")]
    for e in boot["elements"]:
        ch, since = e.get("chance_of_playing_next_round"), e.get("news_added")
        if not since or not (e["status"] in OUT_STATUS or (ch is not None and ch <= 25)):
            continue
        for g, d in deadlines:
            if d > since:
                out[e["id"]].add(g)
    return out


def _elements_at(elements, news_log, when):
    """Each player's status, chance and news as FPL showed them at time `when`, from history/news.json (one row per
    change: [time, status, chance, text], oldest first). A player with no row by then shows no flag ('a', no news):
    the log starts before GW1, so that is what FPL showed. Other fields (team, position) are today's."""
    out = {}
    for pid, e in elements.items():
        st, ch, since, txt = "a", None, None, ""
        for t, s_, c_, n_ in news_log.get(str(pid), ()):
            if dt.datetime.fromisoformat(t.replace("Z", "+00:00")) > when:
                break
            st, ch, since, txt = s_, c_, (t if n_ else None), n_
        out[pid] = dict(e, status=st, chance_of_playing_next_round=ch, news_added=since, news=txt)
    return out


def known_out(ctx, as_of):
    """Backtests (FL-068): the weeks each player was out, as they could be known at GW as_of's deadline.

    prepare() builds ctx["out"] from today's FPL notes, so a past forecast skipped weeks only a later note explained
    (the use_out hindsight leak, model log 23 Oct). Here every source is rebuilt from what was saved by that deadline:
    the status log (deadlines before as_of), and FPL's notes then (history/news.json, ctx["news_log"]), applied to
    finished gameweeks before as_of only.
    Missing input: no news log -> only the status-log sources (out flags, doubtful_absences); no status log either ->
    no weeks out (the model knew of no injuries). Cached per as_of in ctx["_known_out"]."""
    cache = ctx.setdefault("_known_out", {})
    if as_of in cache:
        return cache[as_of]
    boot, rows_all = ctx["boot"], ctx.get("status_rows", {})
    slog = {"gws": {str(g): {str(p): list(v) for p, v in r.items()} for g, r in rows_all.items() if g < as_of}}
    ev = {e["id"]: e for e in boot.get("events", [])}
    dl = ev.get(as_of, {}).get("deadline_time")
    past = {pid: {g: s for g, s in gs.items() if g < as_of} for pid, gs in ctx["pstats"].items()}
    tfix = {t: [x for x in lst if x[0] and x[0] < as_of] for t, lst in ctx["team_fix"].items()}
    fx = [f for f in ctx["fixtures"] if f.get("event") and f["event"] < as_of]
    events = [dict(e, finished=e["id"] < as_of) for e in boot.get("events", []) if e["id"] <= as_of]
    out = out_weeks({"events": [], "elements": []}, slog, hindsight=False)
    out_doubt = doubtful_absences(slog, ctx["elements"], past, tfix)
    out_late, news_out = {}, {}
    if ctx.get("news_log") is not None and dl:
        when = dt.datetime.fromisoformat(dl.replace("Z", "+00:00"))
        els = _elements_at(ctx["elements"], ctx["news_log"], when)
        boot_then = {"events": [e for e in events if e.get("deadline_time") and e["deadline_time"] <= dl],
                     "elements": list(els.values())}
        for pid, g in out_weeks(boot_then, slog).items():
            out[pid] |= {x for x in g if x < as_of}
        out_late = late_news_absences(boot_then, els, past, tfix, fx)
    for extra in (out_late, out_doubt):
        for pid, g in extra.items():
            out[pid] |= g
    if ctx.get("news_log") is not None and dl:
        news_out = news_absences(boot_then, els, past, tfix, out)
        for pid, g in news_out.items():
            out[pid] |= g
    cache[as_of] = res = {"out": out, "out_news": news_out, "out_late": out_late, "out_doubt": out_doubt}
    return res


def _gw_ends(fixtures, pad_days=2):
    """End of each gameweek: its last kick-off plus pad_days (late news about a game is usually posted by then)."""
    last = {}
    for f in fixtures or []:
        g, ko = f.get("event"), f.get("kickoff_time")
        if g and ko:
            t = dt.datetime.fromisoformat(ko.replace("Z", "+00:00"))
            last[g] = max(last.get(g, t), t)
    return {g: t + dt.timedelta(days=pad_days) for g, t in last.items()}


def _regular_non_start(pid, team, k, pstats, team_fix):
    """True when his club played in gameweek k, he didn't start it, and he started 2+ of its 3 games before."""
    allp = sorted({g for (g, *_r) in team_fix.get(team, []) if g})
    played = [g for g in allp if g <= k]
    if not played or played[-1] != k:
        return False
    gs = pstats.get(pid, {})
    if gs.get(k, {}).get("starts", 0) > 0:
        return False
    before = played[-4:-1]
    return len(before) >= 2 and sum(1 for g in before if gs.get(g, {}).get("starts", 0) > 0) >= 2


def late_news_absences(boot, elements, pstats, team_fix, fixtures):
    """Regular starters flagged now (any flag, including 'd') whose news was posted around gameweek k (from a day
    before its deadline to 2 days after its last kick-off) and who didn't start in k: the injury, picked up after
    the deadline or in the game itself, explains the 0 or sub minutes, so it isn't read as being dropped.
    The window opens a day early because the last saved status can be hours older than the deadline (Strand
    Larsen's GW8 news came 30 minutes before it). The flag still cuts his next projection; this only stops the
    absence also cutting his start chance. Returns {pid: {gw}}."""
    ends = _gw_ends(fixtures)
    dls = {e["id"]: dt.datetime.fromisoformat(e["deadline_time"].replace("Z", "+00:00"))
           for e in boot.get("events", []) if e.get("deadline_time") and e.get("finished")}
    res = defaultdict(set)
    for pid, e in elements.items():
        ch, since = e.get("chance_of_playing_next_round"), e.get("news_added")
        if not since or (e["status"] == "a" and (ch is None or ch >= 100)):
            continue
        t = dt.datetime.fromisoformat(since.replace("Z", "+00:00"))
        for k, d in dls.items():
            if k in ends and d - dt.timedelta(days=1) <= t <= ends[k] and _regular_non_start(pid, e["team"], k, pstats, team_fix):
                res[pid].add(k)
    return dict(res)


def doubtful_absences(status_log, elements, pstats, team_fix, max_chance=75):
    """Regular starters flagged 'd' at max_chance% or less at the deadline (status log) who then didn't start:
    the knock, not the manager, explains it. Of GW3-7's regular starters in this spot none started the next game
    (n=4), and the flag that was showing already ruled the week down, so it isn't a rotation signal. {pid: {gw}}."""
    res = defaultdict(set)
    for g, rows in (status_log or {}).get("gws", {}).items():
        g = int(g)
        for pid, (st, ch) in rows.items():
            pid = int(pid)
            e = elements.get(pid)
            if e and st == "d" and ch is not None and 25 < ch <= max_chance and g in pstats.get(pid, {}) \
                    and _regular_non_start(pid, e["team"], g, pstats, team_fix):
                res[pid].add(g)
    return dict(res)


def news_absences(boot, elements, pstats, team_fix, out):
    """Regular starters who missed a club game with no flag showing now, where FPL posted news about them in the
    week before that deadline (or, for the latest gameweek, any time since): almost always a knock that has
    cleared, not being dropped. Returns {pid: {gw, ...}}.

    Every finished gameweek is checked, not only the latest, so a knock that cleared a few weeks ago (with the
    status log not yet running, or the flag never saved at a deadline) still counts as an absence. For an
    earlier gameweek the news must have been posted between a week before its deadline and the next deadline,
    so a later, unrelated note can't explain an old absence."""
    ev = sorted((e for e in boot.get("events", []) if e.get("deadline_time")), key=lambda e: e["id"])
    dls = {e["id"]: dt.datetime.fromisoformat(e["deadline_time"].replace("Z", "+00:00")) for e in ev}
    fin = [e["id"] for e in ev if e.get("finished")]
    if not fin:
        return {}
    last = max(fin)
    res = defaultdict(set)
    for pid, e in elements.items():
        since = e.get("news_added")
        if e["status"] != "a" or not since:
            continue
        t = dt.datetime.fromisoformat(since.replace("Z", "+00:00"))
        allp = sorted({g for (g, *_r) in team_fix.get(e["team"], []) if g})
        gs = pstats.get(pid, {})
        for k in fin:
            if k in out.get(pid, ()) or t < dls[k] - dt.timedelta(days=7):
                continue
            nxt = dls.get(k + 1)
            if k != last and nxt is not None and t >= nxt:
                continue
            played = [g for g in allp if g <= k]
            if not played or played[-1] != k:
                continue
            if gs.get(k, {}).get("minutes", 0) > 0:
                continue
            before = played[-4:-1]
            if len(before) >= 2 and sum(1 for g in before if gs.get(g, {}).get("starts", 0) > 0) >= 2:
                res[pid].add(k)
    return dict(res)


def unfinished_team_weeks(fixtures):
    """FPL live stats are cumulative per GW: wait for every match in a team's double.

    Scores appear at kick-off, so they do not establish completion. A missing/false finished flag (including
    provisional-only completion) is treated as unfinished: omit that team's whole week, never invent zero xG.
    """
    return {(t, f["event"]) for f in fixtures if f.get("event") and not f.get("finished")
            for t in (f["team_h"], f["team_a"])}


def clubs_then(elements, fixtures, live, pending=(), clubs=None):
    """Team xG per gameweek with each player's xG credited to the club he played for that week (FL-068), not today's.

    The live data lists, per player, the fixtures he was registered for (explain[].fixture). His club in a fixture is
    the side that is today's club; for a player who has since moved, the side that is in every one of his other
    fixtures at clubs he has left. Ambiguous (a single such fixture, so either side could be his): his xG that week
    (if any) is credited to neither club and the (pid, gw) is returned in the second value, so callers can count it.
    clubs: optional dict, filled with {(pid, gw): his club that week, or None when ambiguous} (FL-065: his opponents).
    Returns ({team: {gw: xG}}, [(pid, gw), ...])."""
    fxd = {f["id"]: f for f in fixtures}
    xg = defaultdict(lambda: defaultdict(float))
    away, ambiguous = defaultdict(list), []
    rows = []
    for g, data in live.items():
        for x in data["elements"]:
            e = elements.get(x["id"])
            if not e or (e["team"], g) in pending:
                continue
            sides = [(fxd[ex["fixture"]]["team_h"], fxd[ex["fixture"]]["team_a"]) for ex in x.get("explain", ())
                     if ex.get("fixture") in fxd]
            rows.append((x["id"], g, float(x["stats"]["expected_goals"]), sides))
            if sides and not any(e["team"] in s for s in sides):
                away[x["id"]].append(set(sides[0]))
    for pid, g, v, sides in rows:
        t = elements[pid]["team"]
        if not sides or any(t in s for s in sides):
            xg[t][g] += v
            if clubs is not None:
                clubs[(pid, g)] = t
            continue
        common = set.intersection(*away[pid]) if len(away[pid]) > 1 else set()
        club = common.pop() if len(common) == 1 else None
        if clubs is not None:
            clubs[(pid, g)] = club
        if club is not None:
            xg[club][g] += v
        elif v > 0:   # no xG to place otherwise
            ambiguous.append((pid, g))
    return xg, ambiguous


def _moved(club_then, elements):
    out = defaultdict(dict)
    for (pid, g), c in club_then.items():
        if c is not None and c != elements.get(pid, {}).get("team"):
            out[pid][g] = c
    return out


def prepare(boot, fixtures, live, priors=None, market=None, sp=None, status_log=None, foreign_priors=None):
    """Index the raw API responses once; reused across projections."""
    mk_rows, *mk_dropped = one_row_per_fixture((market or {}).get("matches", []), fixtures)
    elements = {e["id"]: e for e in boot["elements"]}
    teams = {t["id"]: t for t in boot["teams"]}
    pending = unfinished_team_weeks(fixtures)
    pstats = defaultdict(dict)
    dc_hit = defaultdict(dict)
    dc_fx = defaultdict(dict)
    pts_gw = defaultdict(dict)
    for g, data in live.items():
        for x in data["elements"]:
            if (elements.get(x["id"], {}).get("team"), g) in pending:
                continue
            pstats[x["id"]][g] = x["stats"]
            pts_gw[x["id"]][g] = x["stats"]["total_points"]
            dc_hit[x["id"]][g] = any(s["identifier"] == "defensive_contribution" and s["points"] > 0
                                     for ex in x["explain"] for s in ex["stats"])
            # FL-080: each fixture on its own: [minutes, DC points earned, started]. FPL's explain gives minutes and DC
            # points per fixture but starts only per gameweek, so in a double the `starts` fixtures with the most
            # minutes count as the starts. A fixture with no minutes row (not listed) counts as 0 minutes.
            fx_ = [[next((s["value"] for s in ex["stats"] if s["identifier"] == "minutes"), 0),
                    any(s["identifier"] == "defensive_contribution" and s["points"] > 0 for s in ex["stats"]), False]
                   for ex in x["explain"]]
            for r_ in sorted(fx_, key=lambda r: -r[0])[:x["stats"].get("starts", 0)]:
                r_[2] = True
            dc_fx[x["id"]][g] = fx_
    team_fix = defaultdict(list)
    for f in fixtures:
        if f["event"]:
            team_fix[f["team_h"]].append((f["event"], f["team_a"], True, f))
            team_fix[f["team_a"]].append((f["event"], f["team_h"], False, f))
    opp_of = defaultdict(list)
    for tid, lst in team_fix.items():
        for g, opp, home, f in lst:
            if f.get("finished") and (tid, g) not in pending:
                opp_of[(tid, g)].append(opp)
    team_gw_xg = defaultdict(lambda: defaultdict(float))
    for pid, gws in pstats.items():
        t = elements.get(pid, {}).get("team")
        if t:
            for g, s in gws.items():
                team_gw_xg[t][g] += float(s["expected_goals"])
    club_then = {}
    team_gw_xg_then, club_ambiguous = clubs_then(elements, fixtures, live, pending, club_then)
    # DC thresholds from FPL's rules. The data is only a check: the smallest count that earned points should
    # equal the rule (a single forward hit at 16 once set FWD to 16 when this was read from the data).
    thr = dict(DC_THR)
    seen = {}
    for pid, gws in dc_hit.items():
        e = elements.get(pid)
        if not e:
            continue
        pos = POS[e["element_type"]]
        for g, hit in gws.items():
            if hit:
                seen[pos] = min(seen.get(pos, 99), pstats[pid][g]["defensive_contribution"])
    odd = {p: v for p, v in seen.items() if p in thr and v < thr[p]}
    if odd:
        print("DC check: points awarded below the rule threshold", odd, "rules", thr)
    out = out_weeks(boot, status_log)
    out_log = out_weeks(boot, status_log, hindsight=False)   # flags genuinely saved at each deadline (no hindsight)
    out_late = late_news_absences(boot, elements, pstats, team_fix, fixtures)
    out_doubt = doubtful_absences(status_log, elements, pstats, team_fix)
    for extra in (out_late, out_doubt):
        for pid, g in extra.items():
            out[pid] |= g
    news_out = news_absences(boot, elements, pstats, team_fix, out)
    for pid, g in news_out.items():
        out[pid] |= g
    return {
        "boot": boot, "fixtures": fixtures, "elements": elements, "teams": teams,
        "pstats": pstats, "dc_hit": dc_hit, "dc_fx": dc_fx, "pts_gw": pts_gw, "team_fix": team_fix,
        "team_gw_xg": team_gw_xg, "pending_team_gws": pending,
        # backtests (FL-068): each week's xG credited to the club he played for that week (clubs_then)
        "team_gw_xg_then": team_gw_xg_then, "club_ambiguous": club_ambiguous,
        # FL-065: {(pid, gw): the club he played for that week} (None: ambiguous), for his past opponents
        "club_then": club_then,
        # FL-030: {pid: {gw: club}} for the weeks he played for a club other than today's (a known club only)
        "moved": {p: d for p, d in _moved(club_then, elements).items()}, "opp_of": opp_of, "scoring": boot["game_config"]["scoring"],
        "priors": (priors or {}).get("players", {}), "foreign_priors": (foreign_priors or {}).get("players", {}),
        "dc_thr": thr, "out": out, "out_log": out_log, "out_news": news_out,
        "out_late": out_late, "out_doubt": out_doubt,
        # status and chance saved before each deadline: {gw: {pid: (status, chance)}} (empty with no status log)
        "status_rows": {int(g): {int(pid): tuple(v) for pid, v in rows.items()} for g, rows in (status_log or {}).get("gws", {}).items()},
        "sp": sp,
        # one row per fixture (FL-112): an odds file can still hold a played and an upcoming row for the same match
        # (written before odds.one_row_per_fixture, or not rewritten while football-data.co.uk was down)
        "market": mk_rows,
        "market_fx": {m["fixture"]: (m["lam_h"], m["lam_a"]) for m in mk_rows},
        "market_dropped": mk_dropped,
    }


def team_ratings(ctx, as_of, P):
    fixtures, team_fix, team_gw_xg, teams = ctx["fixtures"], ctx["team_fix"], ctx["team_gw_xg"], ctx["teams"]
    if P["xg_club_then"] and "team_gw_xg_then" in ctx:
        team_gw_xg = ctx["team_gw_xg_then"]   # FL-065: each week's xG to the club he played for then (live and backtests)
    H, A = P["home"], 1 / P["home"]
    games = defaultdict(list)
    for f in fixtures:
        g = f["event"]
        if not g or g >= as_of or not f.get("finished") or f["team_h_score"] is None or f["team_a_score"] is None:
            continue
        w = P["team_recency"] ** max(0, as_of - 1 - g)
        h, a = f["team_h"], f["team_a"]
        # Either side's incomplete double makes its cumulative xG unusable for this match, including xG against.
        if (h, g) in ctx["pending_team_gws"] or (a, g) in ctx["pending_team_gws"]:
            continue
        nh = sum(1 for x in team_fix[h] if x[0] == g)
        na = sum(1 for x in team_fix[a] if x[0] == g)
        xh = team_gw_xg[h][g] / nh if nh else 0
        xa = team_gw_xg[a][g] / na if na else 0
        xw = P["xg_weight"]
        fh = xw * xh + (1 - xw) * f["team_h_score"]
        fa = xw * xa + (1 - xw) * f["team_a_score"]
        games[h].append((w, fh, fa, True, a))
        games[a].append((w, fa, fh, False, h))
    allg = [x for v in games.values() for x in v]
    league = (sum(x[1] for x in allg) / len(allg)) if allg else 1.35
    rating = {t: {"att": 1.0, "def": 1.0} for t in teams}
    for _ in range(4):
        new = {}
        for tid in teams:
            gs = games.get(tid, [])
            W = sum(x[0] for x in gs)
            gf = sum(x[0] * x[1] / ((H if x[3] else A) * rating[x[4]]["def"]) for x in gs)
            ga = sum(x[0] * x[2] / ((A if x[3] else H) * rating[x[4]]["att"]) for x in gs)
            pg = P["prior_games"]
            new[tid] = {"att": (gf + pg * league) / (W + pg) / league,
                        "def": (ga + pg * league) / (W + pg) / league}
        ma = sum(v["att"] for v in new.values()) / len(new)
        md = sum(v["def"] for v in new.values()) / len(new)
        rating = {k: {"att": v["att"] / ma, "def": v["def"] / md} for k, v in new.items()}
    w = P.get("mkt_w", 0.0)
    if w > 0:
        mrat, mleague = market_ratings(ctx, as_of, P)
        if mrat:
            rating = {k: {"att": rating[k]["att"] ** (1 - w) * mrat[k]["att"] ** w,
                          "def": rating[k]["def"] ** (1 - w) * mrat[k]["def"] ** w} for k in rating}
            league = league * (1 - w) + mleague * w
    return rating, league


def market_ratings(ctx, as_of, P):
    """Attack/defence ratings implied by betting odds on matches before `as_of` (venue and opponent adjusted)."""
    teams = ctx["teams"]
    H, A = P["home"], 1 / P["home"]
    games = defaultdict(list)
    for m in ctx["market"]:
        g = m.get("gw")
        if not g or g >= as_of:
            continue
        w = P["mkt_recency"] ** max(0, as_of - 1 - g)
        games[m["h"]].append((w, m["lam_h"], m["lam_a"], True, m["a"]))
        games[m["a"]].append((w, m["lam_a"], m["lam_h"], False, m["h"]))
    allg = [x for v in games.values() for x in v]
    if len(allg) < 20:
        return None, None
    league = sum(x[1] for x in allg) / len(allg)
    rating = {t: {"att": 1.0, "def": 1.0} for t in teams}
    for _ in range(6):
        new = {}
        for tid in teams:
            gs = games.get(tid, [])
            W = sum(x[0] for x in gs)
            gf = sum(x[0] * x[1] / ((H if x[3] else A) * rating[x[4]]["def"]) for x in gs)
            ga = sum(x[0] * x[2] / ((A if x[3] else H) * rating[x[4]]["att"]) for x in gs)
            new[tid] = {"att": (gf + 1.0 * league) / (W + 1.0) / league, "def": (ga + 1.0 * league) / (W + 1.0) / league}
        ma = sum(v["att"] for v in new.values()) / len(new)
        md = sum(v["def"] for v in new.values()) / len(new)
        rating = {k: {"att": v["att"] / ma, "def": v["def"] / md} for k, v in new.items()}
    return rating, league


def _sim_fixture(rng, N, pos, scoring, P, ps, pb, p60s, m_start, m_sub, g90, a90, mu_f, mu_a, sv_rate, p_dc, b_exp, yc90,
                 gf=None, ga=None):
    """One fixture, N simulated outcomes: (raw points, appeared) arrays. Parts follow project().
    gf / ga: the club's goals for / against in each run, when the caller draws one shared scoreline per fixture
    (league_sim.py, FL-223). None (project()): drawn here per player, as before."""
    u = rng.random(N)
    start = u < ps
    sub = (u >= ps) & (u < ps + pb)
    full = start & (rng.random(N) < p60s)
    f = np.where(full, min(1.0, max(60.0, m_start) / 90), np.where(start, 0.5, np.where(sub, m_sub / 90, 0.0)))
    m_exp = (ps * m_start + pb * m_sub) / 90
    if f.mean() > 0:
        f = f * (m_exp / f.mean())  # same expected minutes as the projection
    if P["sim_sigma"]:  # we only estimate his true scoring rate: draw it per run
        q = np.exp(P["sim_sigma"] * rng.standard_normal(N) - P["sim_sigma"] ** 2 / 2)
        g90, a90 = g90 * q, a90 * q
    if gf is None:
        gf = rng.poisson(mu_f, N)
        ga = rng.poisson(P["cs_k"] * mu_a, N)
    goals = rng.binomial(gf, np.clip(f * g90 / max(mu_f, 1e-6), 0, 0.95))
    assists = rng.binomial(gf - goals, np.clip(f * a90 / max(mu_f - np.mean(g90) * f.mean(), 0.05), 0, 0.95))
    appeared = start | sub
    pts = np.where(appeared, scoring["short_play"], 0) + np.where(full, scoring["long_play"] - scoring["short_play"], 0)
    pts = pts + goals * scoring["goals_scored"][pos] + assists * scoring["assists"]
    cs = full & (ga == 0)
    pts = pts + cs * scoring["clean_sheets"][pos]
    if scoring["goals_conceded"][pos]:
        pts = pts + scoring["goals_conceded"][pos] * (rng.binomial(ga, np.clip(f, 0, 1)) // 2)
    saves3 = np.zeros(N)
    if pos == "GKP":
        saves3 = rng.poisson(sv_rate * f) // 3
        pts = pts + saves3 * scoring["saves"]
    if pos != "GKP":
        if isinstance(p_dc, tuple):   # FL-080: (per start, per sub appearance), no 60-minute gate
            r_ = rng.random(N)
            hit = (start & (r_ < p_dc[0])) | (sub & (r_ < p_dc[1]))
        else:
            hit = full & (rng.random(N) < p_dc)
        pts = pts + hit * scoring["defensive_contribution"][pos]
    # bonus: goes to the players with returns; scaled so its average matches the projection
    proxy = np.where(appeared, 0.3 + 3 * goals + 2 * assists + (2 * cs if pos in ("GKP", "DEF") else 0) + 0.5 * saves3, 0.0)
    if proxy.mean() > 0 and b_exp > 0:
        b = np.minimum(3.0, proxy * (b_exp / proxy.mean()))
        b = np.minimum(3.0, b * (b_exp / max(b.mean(), 1e-9)))
        b = np.floor(b) + (rng.random(N) < (b - np.floor(b)))
        pts = pts + b
    pts = pts - (rng.random(N) < np.clip(yc90 * f, 0, 0.5))
    return pts.astype(float), appeared


def match_mean(samples, appeared, xp, rng):
    """The runs where he plays gain or lose whole points at random so the average matches the projection (xp).
    No run where he plays: unchanged (nothing to shift; his xP is then ~0 anyway)."""
    if not appeared.any():
        return samples
    d = (xp - samples.mean()) / appeared.mean()
    step = np.floor(d) + (rng.random(len(samples)) < d - np.floor(d))
    return samples + np.where(appeared, step, 0.0)


def _dist(samples, appeared=None, xp=None, rng=None):
    """Summary of a simulated points distribution (whole-number FPL scores). With xp, the runs where
    he plays gain or lose whole points at random so the average matches the projection."""
    if xp is not None and appeared is not None and appeared.any():
        samples = match_mean(samples, appeared, xp, rng)
    q = np.percentile(samples, [10, 90])
    return {"sd": round(float(samples.std()), 2), "p10": round(float((samples >= 10).mean()), 3),
            "p6": round(float((samples >= 6).mean()), 3), "blank": round(float((samples <= 2).mean()), 3),
            "q10": round(float(q[0]), 1), "q90": round(float(q[1]), 1)}


def xi_split(ctx, tid, as_of):
    """How a club's 10 outfield starters usually split over DEF / MID / FWD (FPL positions): its starters over its last
    XI_FORM_GWS gameweeks before as_of, scaled to 10. None when it has no starters on record (GW1, or a past season with
    no starts field): the caller then uses one outfield total."""
    n = {2: 0.0, 3: 0.0, 4: 0.0}
    weeks = sorted({g for (g, *_r) in ctx["team_fix"].get(tid, ()) if g < as_of})[-XI_FORM_GWS:]
    club = ctx.get("club_then", {})
    for pid, e in ctx["elements"].items():
        if e["element_type"] not in n:
            continue
        for g in weeks:
            s = ctx["pstats"].get(pid, {}).get(g)
            if s and s["starts"] > 0 and club.get((pid, g), e["team"]) == tid:
                n[e["element_type"]] += s["starts"]
    tot = sum(n.values())
    return {et: 10.0 * v / tot for et, v in n.items()} if tot else None


def one_xi(rows, targets, w):
    """FL-352: new start chances for one club's match, moved toward a line-up that can exist.

    rows: [(pid, element_type, start chance, movable)]; targets: [(set of element types, starters)]; w in [0, 1].
    Within each group every movable player's chance moves by the same amount on the log-odds scale, so a near-certain
    starter hardly moves and a 50/50 player moves most. Players carrying a doubt keep FPL's chance, and players who are
    out stay at 0: only fit players fill the gap. Returns {pid: chance} for those who move.
    Can't be met (too few fit players, or the fixed ones already fill the group): that group is left as it was."""
    out = {}
    for types, want in targets:
        grp = [r for r in rows if r[1] in types]
        have = sum(r[2] for r in grp)
        goal = have + w * (want - have)
        move = [(r[0], math.log(r[2] / (1 - r[2]))) for r in grp if r[3] and XI_MIN_PS < r[2] < 1]
        ids = {p for p, _ in move}
        need = goal - sum(r[2] for r in grp if r[0] not in ids)
        if need <= 0 or need >= len(move):
            continue
        lo, hi = -12.0, 12.0
        for _ in range(50):
            c = (lo + hi) / 2
            if sum(1 / (1 + math.exp(-(l + c))) for _p, l in move) > need:
                hi = c
            else:
                lo = c
        for p, l in move:
            out[p] = min(0.98, 1 / (1 + math.exp(-(l + lo))))   # 0.98: the most the minutes model ever gives
    return out


def match_numbers(team_fix):
    """FL-355: {(club, fixture id): which league match of the club's season it is}, by kick-off time. If the club
    has a fixture with no kick-off time yet, by gameweek instead, that fixture last in its own. A postponed fixture with
    no gameweek isn't in team_fix, as it isn't played before the ones that are."""
    out = {}
    for tid, lst in team_fix.items():
        dated = all(x[3].get("kickoff_time") for x in lst)
        order = sorted(lst, key=lambda x: (0 if dated else x[0], x[3].get("kickoff_time") or "9999"))
        for n, x in enumerate(order, 1):
            out[(tid, x[3]["id"])] = n
    return out


def ban_step(state, q, no):
    """FL-355: one league match for a player's card count. state: {(yellow cards, matches still banned): chance}; q: his
    chance of a yellow card in this match if he isn't banned; no: the club's match number. Returns (chance he is banned
    for this match, state after it). A ban starts with the club's next match; a banned player can't be booked."""
    banned, after = 0.0, defaultdict(float)
    for (y, left), p in state.items():
        if left:
            banned += p
            after[(y, left - 1)] += p
            continue
        ban = next((n for cards, limit, n in BANS if y + 1 == cards and no <= limit), 0)
        qy = q * CAREFUL if ban else q
        after[(y, 0)] += p * (1 - qy)
        after[(y + 1, ban)] += p * qy
    return banned, dict(after)


def mid_cut(raw, nfx, cut):
    """FL-371: points to take off a gameweek's raw xP (0 or more) for the mid-range over-projection.

    raw: his points for the gameweek, all matches together; nfx: his club's matches in it (1 or more), so a double is
    judged per match. Per match: all of cut from 2 to 3.5, none at or below 1.5 or at or above 4, a straight line
    between. cut stays under 0.5, so players with as many matches keep their order. No new input: nothing to be missing."""
    x = raw / nfx
    return cut * nfx * max(0.0, min(1.0, (x - 1.5) / 0.5, (4.0 - x) / 0.5))


def final_xp(raw, nfx, pplay, P):
    """The xP we show for a gameweek with nfx (1 or more) matches: calibration, then the mid-range cut."""
    return P["cal_slope"] * raw + P["cal_int"] * pplay * nfx - mid_cut(raw, nfx, P["mid_cut"])


def project(ctx, as_of, horizon=6, params=None):
    """Projections for every player (see _project). With xi_w on (FL-352) it runs twice: once to read every player's
    start chance after flags, rotation and return ramps, then again with each club's chances made to fit one XI."""
    P = dict(DEFAULTS, **(params or {}))
    w = P["xi_w"]
    if isinstance(w, bool) or not isinstance(w, (int, float)) or not math.isfinite(w) or not (0.0 <= w <= 1.0):
        raise ValueError(f"xi_w must be a finite number in [0, 1], got {w!r}")
    if not isinstance(P["xi_by_pos"], bool):
        raise ValueError(f"xi_by_pos must be a bool, got {P['xi_by_pos']!r}")
    if not isinstance(P["ban_risk"], bool):
        raise ValueError(f"ban_risk must be a bool, got {P['ban_risk']!r}")
    if not w:
        return _project(ctx, as_of, horizon, params)
    seen = {}
    _project(ctx, as_of, horizon, dict(params or {}, sim=0, fx_out=False), xi_seen=seen)
    fixed = {}
    split = {}
    for (tid, g), rows in seen.items():
        if P["xi_by_pos"] and tid not in split:
            split[tid] = xi_split(ctx, tid, as_of)
        sp = split.get(tid)
        targets = [({1}, 1.0)] + ([({et}, n) for et, n in sp.items()] if sp else [({2, 3, 4}, 10.0)])
        for pid, ps in one_xi(rows, targets, w).items():
            fixed[(pid, g)] = ps
    return _project(ctx, as_of, horizon, params, xi_ps=fixed)


def _project(ctx, as_of, horizon=6, params=None, xi_seen=None, xi_ps=None):
    """xi_seen: optional dict, filled with {(club, gw): [(pid, element_type, start chance per match, movable)]}.
    xi_ps: optional {(pid, gw): start chance per match} that replaces the player's own (project, FL-352)."""
    P = dict(DEFAULTS, **(params or {}))
    dbm = P["def_bonus_mult"]
    if isinstance(dbm, bool) or not isinstance(dbm, (int, float)) or not math.isfinite(dbm) or dbm <= 0:
        raise ValueError(f"def_bonus_mult must be a finite number > 0, got {dbm!r}")
    dcb = P["dc_blend"]
    if isinstance(dcb, bool) or not isinstance(dcb, (int, float)) or not math.isfinite(dcb) or dcb < 0:
        raise ValueError(f"dc_blend must be a finite number >= 0, got {dcb!r}")
    use_nhg = P["xmins_no_hist_guard"]
    if not isinstance(use_nhg, bool):
        raise ValueError(f"xmins_no_hist_guard must be a bool, got {use_nhg!r}")
    fam = P["fwd_assist_mult"]
    if isinstance(fam, bool) or not isinstance(fam, (int, float)) or not math.isfinite(fam) or fam < 0:
        raise ValueError(f"fwd_assist_mult must be a finite number >= 0, got {fam!r}")
    gcap = P["goal_cap"]
    if gcap is not None and (isinstance(gcap, bool) or not isinstance(gcap, (int, float)) or not math.isfinite(gcap) or gcap <= 0):
        raise ValueError(f"goal_cap must be None or a finite number > 0, got {gcap!r}")
    fit_div = P["xmins_fit_div"]
    if isinstance(fit_div, bool) or not isinstance(fit_div, (int, float)) or not math.isfinite(fit_div) or not (0.5 < fit_div <= 1.0):
        raise ValueError(f"xmins_fit_div must be a finite number in (0.5, 1.0], got {fit_div!r}")
    gsw = P["goal_share_w"]
    if isinstance(gsw, bool) or not isinstance(gsw, (int, float)) or not math.isfinite(gsw) or not (0.0 <= gsw <= 1.0):
        raise ValueError(f"goal_share_w must be a finite number in [0, 1], got {gsw!r}")
    mc = P["mid_cut"]
    if isinstance(mc, bool) or not isinstance(mc, (int, float)) or not math.isfinite(mc) or not (0.0 <= mc < 0.5):
        raise ValueError(f"mid_cut must be a finite number in [0, 0.5), got {mc!r}")
    elements, teams, pstats, scoring = ctx["elements"], ctx["teams"], ctx["pstats"], ctx["scoring"]
    rating, league = team_ratings(ctx, as_of, P)
    H = P["home"]

    def mu(tid, opp, home):
        return league * rating[tid]["att"] * rating[opp]["def"] * (H if home else 1 / H)

    gws = [g for g in range(as_of, as_of + horizon) if g <= 38]
    today = P.get("today") or dt.datetime.now(dt.timezone.utc).date()   # to spot return dates that have passed
    upcoming = defaultdict(lambda: defaultdict(list))
    dw = P.get("direct_w", 0.0)
    for tid, lst in ctx["team_fix"].items():
        for (g, opp, home, f) in lst:
            if g in gws:
                fdr = f["team_h_difficulty"] if home else f["team_a_difficulty"]
                mf, ma_ = mu(tid, opp, home), mu(opp, tid, not home)
                mk = ctx.get("market_fx", {}).get(f["id"]) if dw > 0 else None
                if mk and not P["use_flags"] and g > as_of + P["hist_odds_ahead"]:
                    mk = None   # backtest: these odds weren't out yet at the forecast deadline; the ratings stand in
                if mk:  # this fixture's own odds: blend the market's expected goals in
                    lf, la = (mk[0], mk[1]) if home else (mk[1], mk[0])
                    mf, ma_ = (1 - dw) * mf + dw * lf, (1 - dw) * ma_ + dw * la
                upcoming[tid][g].append((opp, home, mf, ma_, fdr))

    hist_gws = [g for g in range(1, as_of)]
    # positional priors per 90 from this season's regulars (data before as_of)
    # FL-283: before GW3 nobody has 180 minutes, so these rates were all 0 and every player's rates were pulled ~43%
    # toward 0. Now a position with fewer than POS_MIN_REG regulars uses last season's positional rates
    # (pos_prior_last, from priors.json) when there are any. Missing: 1 to POS_MIN_REG-1 regulars and no last-season
    # rate -> this season's few, as before; no regulars and no last-season rate (priors.json didn't load) -> 0, as
    # before, but marked "none" so validate.py warns on the Health page rather than stopping the publish. The source per
    # position is returned as "pos_prior_src" ("this season" / "last season" / "none") for build.py and validate.py.
    pos_last = pos_prior_last(ctx) if P["pos_last"] else None
    pos_prior, pos_src = {}, {}
    for et, pos in POS.items():
        num = defaultdict(float)
        mins = 0
        n_reg = 0
        hits = n60 = 0
        for pid, e in elements.items():
            if e["element_type"] != et:
                continue
            gs = pstats.get(pid, {})
            m = sum(gs[g]["minutes"] for g in hist_gws if g in gs)
            if m < 180:
                continue
            mins += m
            n_reg += 1
            for g in hist_gws:
                if g in gs:
                    s = gs[g]
                    num["xg"] += float(s["expected_goals"])
                    num["xa"] += float(s["expected_assists"])
                    num["bonus"] += s["bonus"]
                    num["saves"] += s["saves"]
                    num["yc"] += s["yellow_cards"]
                    num["dc"] += s["defensive_contribution"]
                    if s["minutes"] >= 60:
                        n60 += 1
                        hits += ctx["dc_hit"][pid].get(g, False)
        keys = ("xg", "xa", "bonus", "saves", "yc", "dc")
        if pos_last is not None and n_reg < POS_MIN_REG and pos in pos_last:
            pos_prior[pos] = dict(pos_last[pos])
            pos_src[pos] = "last season"
        else:
            pos_src[pos] = "this season" if n_reg else "none"   # "none": no regulars, no last-season rate -> 0, as before
            mins = mins or 1
            pos_prior[pos] = {k: num[k] / mins * 90 for k in keys}
        pos_prior[pos]["dchit"] = hits / n60 if n60 else 0

    opp_of = ctx["opp_of"]
    sp = ctx.get("sp")
    sp_fac = {}
    if sp and P["sp_match"]:
        tot = {}
        for tid in teams:
            gsp = {g: v for g, v in sp["against"].get(tid, {}).items() if g < as_of}
            tot[tid] = (sum(gsp.values()), len(gsp))
        n_all = sum(n for _, n in tot.values()) or 1
        avg = sum(v for v, _ in tot.values()) / n_all or 0.3
        for tid, (v, n) in tot.items():
            sp_fac[tid] = ((v + P["sp_prior"] * avg) / (n + P["sp_prior"])) / avg

    match_no = match_numbers(ctx["team_fix"]) if P["ban_risk"] else {}
    fx_id = defaultdict(list)   # (club, gw) -> fixture ids, in the order of upcoming[club][gw]
    for tid, lst in ctx["team_fix"].items():
        for (g, opp, home, f) in lst:
            fx_id[(tid, g)].append(f["id"])
    kick = {}  # (team, gw) -> first kick-off date that gameweek
    for tid, lst in ctx["team_fix"].items():
        for (g, opp, home, f) in lst:
            if f.get("kickoff_time"):
                d = dt.date.fromisoformat(f["kickoff_time"][:10])
                kick[(tid, g)] = min(d, kick.get((tid, g), d))
    team_gws = defaultdict(set)
    for tid, lst in ctx["team_fix"].items():
        for (g, opp, home, f) in lst:
            team_gws[tid].add(g)

    xm_pred = {}
    xm_no_hist = set()
    if P["xmins"]:
        import xmins
        skip = ctx.get("out", {}) if P["xmins_skip_out"] else None
        moved = ctx.get("moved") if P["new_signings"] else None
        xm_pred = xmins.predict(ctx, as_of, team_gws, kick, upcoming, skip, moved,
                                require_history=use_nhg, skipped_no_hist=xm_no_hist)
    xm_sell = {}
    if P["xmins"] and P["xmins_sell"]:
        xm_sell, _ = xmins.predict_sell(ctx, as_of, team_gws, kick, upcoming, skip,
                                        ctx.get("moved") if P["new_signings"] else None, require_history=use_nhg)
    out = {}
    cap_fx = defaultdict(list) if gcap is not None else None
    cap_sim = defaultdict(list) if (gcap is not None and P["sim"]) else None
    cap_pplay = {} if gcap is not None else None
    for pid, e in elements.items():
        pos = POS[e["element_type"]]
        gs = pstats.get(pid, {})
        # ---- per-90 rates: this season (recency weighted) + last season + position
        num = defaultdict(float)
        den = cred = 0.0
        for g in hist_gws:
            if g not in gs:
                continue
            s = gs[g]
            w = P["recency"] ** (as_of - 1 - g)
            den += w * s["minutes"]
            if P["cred_recency"] is not None:
                cred += P["cred_recency"] ** (as_of - 1 - g) * s["minutes"]
            if P["opp_adj"]:
                # FL-065: the opponents of the club he played for that week (a player who has moved faced his old
                # club's opponents). Ambiguous club (clubs_then): no opponent adjustment that week (of = 1)
                club = ctx.get("club_then", {}).get((pid, g), e["team"]) if P["xg_club_then"] else e["team"]
                opps = opp_of.get((club, g)) or [] if club is not None else []
                of = (sum(rating[o]["def"] for o in opps) / len(opps)) ** P["opp_adj"] if opps else 1.0
            else:
                of = 1.0
            num["xg"] += w * float(s["expected_goals"]) / of
            num["xa"] += w * float(s["expected_assists"]) / of
            if sp and P["sp_match"]:
                num["sp"] += w * sp["player"].get(pid, {}).get(g, 0.0) / of
            num["bonus"] += w * s["bonus"]
            num["saves"] += w * s["saves"]
            num["yc"] += w * s["yellow_cards"]
            num["dc"] += w * s["defensive_contribution"]
        pr = ctx["priors"].get(str(pid))
        fpr = (ctx.get("foreign_priors") or {}).get(str(pid)) if not pr else None
        pp = pos_prior[pos]
        w_last = P["w_last"] * min(1.0, pr["mins"] / 1500) if pr else 0.0
        w_foreign = P["w_last"] * min(1.0, (fpr.get("mins") or 0) / 1500) if fpr else 0.0
        key_last = {"xg": "xg90", "xa": "xa90", "bonus": "bonus90", "saves": "saves90", "yc": "yc90", "dc": "dc90"}
        # FL-176: DefCon's prior counts only the minutes of seasons that recorded DefCon (pr["dc_mins"]): dc_mins 0 gives
        # it no weight, so DefCon falls back to this season plus the positional prior. A prior without dc_mins (a
        # priors.json from before FL-176) uses mins, as before; validate.py counts both cases for the Health page.
        # Applies whatever the other DefCon settings are (no condition on any of them). Off (dc_prior_mins False): the
        # old all-minutes rate, rebuilt from the prior (dc90 * dc_mins / mins), at the all-minutes weight.
        dc_mins = pr.get("dc_mins") if pr else None
        if not pr or dc_mins is None:
            w_dc, last_dc = w_last, (pr["dc90"] if pr else 0.0)
        elif P["dc_prior_mins"]:
            w_dc, last_dc = P["w_last"] * min(1.0, dc_mins / 1500), pr["dc90"]
        else:
            w_dc, last_dc = w_last, (pr["dc90"] * dc_mins / pr["mins"] if pr["mins"] else 0.0)

        wpm = P.get("w_pos_map")
        if wpm is not None:
            if not isinstance(wpm, dict):
                raise ValueError(f"w_pos_map must be None or dict, got {type(wpm).__name__}")
            for rk, rv in wpm.items():
                if rk not in key_last or isinstance(rv, bool) or not isinstance(rv, (int, float)) or not math.isfinite(rv) or rv < 0:
                    raise ValueError(f"invalid w_pos_map entry: {rk!r}: {rv!r}")

        def rate(k):
            last = pr[key_last[k]] if pr else 0.0
            w_last_k = w_last
            if k == "dc":
                last, w_last_k = last_dc, w_dc
            # FL-334: for PL newcomers with no priors.json entry, blend league-discounted foreign-league
            # xG/xA/DC priors while leaving bonus/saves/yc on this season + positional average.
            if not pr and fpr and k in ("xg", "xa", "dc") and key_last[k] in fpr:
                last, w_last_k = fpr[key_last[k]], w_foreign
            w_pos_k = float(wpm[k]) if (wpm is not None and k in wpm) else P["w_pos"]
            if P["cred_recency"] is None or den <= 0 or (P["cred_parts"] is not None and k not in P["cred_parts"]):
                # off, no minutes this season (priors only, as before), or a rate left out of cred_parts: old formula
                this, wt = num[k], den
            else:   # this season's recency-weighted rate (num / den), counted as `cred` minutes against the priors
                this, wt = num[k] * cred / den, cred
            return (this + last * w_last_k / 90 + pp[k] * w_pos_k / 90) / (wt + w_last_k + w_pos_k) * 90

        xg90, xa90, bo90, sv90, yc90, dc90 = (rate(k) for k in ("xg", "xa", "bonus", "saves", "yc", "dc"))
        g_share = 0.0
        if gsw:
            # Causal share of club xG while on the pitch (g < as_of), shrunk toward prior & positional share.
            # Missing season history falls back cleanly to prior/positional share; weeks with team xG <= 0.05 skipped.
            tgx_ = (ctx.get("team_gw_xg_then") or ctx["team_gw_xg"]) if P["xg_club_then"] else ctx["team_gw_xg"]
            num_s = den_s = 0.0
            for g_ in hist_gws:
                s_ = gs.get(g_)
                if not s_ or s_["minutes"] <= 0:
                    continue
                cl_ = ctx.get("club_then", {}).get((pid, g_), e["team"]) if P["xg_club_then"] else e["team"]
                tx_ = tgx_.get(cl_, {}).get(g_, 0.0)
                if tx_ <= 0.05:
                    continue
                w_ = 0.9 ** (as_of - 1 - g_)
                num_s += w_ * float(s_["expected_goals"])
                den_s += w_ * tx_ * (min(90.0, s_["minutes"]) / 90.0)
            pr_sh = (pr["xg90"] / 1.45) if pr else 0.0
            w_pr_s = (600.0 / 90.0 * 1.45) * min(1.0, pr["mins"] / 1500.0) if pr else 0.0
            pos_sh = {"GKP": 0.0, "DEF": 0.04, "MID": 0.10, "FWD": 0.24}[pos]
            w_pos_s = 3.0 * 1.45
            g_share = (num_s + pr_sh * w_pr_s + pos_sh * w_pos_s) / (den_s + w_pr_s + w_pos_s)
            if e.get("penalties_order") == 1:
                g_share += 0.035
        sp90 = min(xg90, num["sp"] / (den + P["w_pos"]) * 90) if (sp and P["sp_match"]) else 0.0
        if e.get("penalties_order") == 1:
            xg90 += P["pen_xg"]

        # ---- minutes: start probability and minutes when starting / from the bench
        if P["min_valid"]:
            # only gameweeks where his club played and he was registered; a blank week or one
            # before he joined says nothing about whether he starts
            played = team_gws.get(e["team"], set())
            if P["new_signings"] and pid in ctx.get("moved", {}):   # FL-030: his weeks at his old club count too
                played = played | {g for g, c in ctx["moved"][pid].items() if g in team_gws.get(c, ())}
            # backtests (FL-068): only what was known at this forecast's deadline; live: everything known now
            ko_ = known_out(ctx, as_of) if (not P["use_flags"] and P["hist_honest"]) else ctx
            outw = ko_.get("out", {}).get(pid, set()) if P["use_out"] else set()
            if not P["news_abs"] and pid in ko_.get("out_news", {}):
                outw = outw - ko_["out_news"][pid]   # for checking the cleared-news rule against the old behaviour
            if not P["late_abs"]:
                outw = outw - ko_.get("out_late", {}).get(pid, set())
            if not P["doubt_abs"]:
                outw = outw - ko_.get("out_doubt", {}).get(pid, set())
            recent = [g for g in hist_gws if g in gs and g in played and g not in outw][-P["min_window"]:]
            # back (or coming back) from injury or a ban: he missed his club's most recent game
            club_recent = [g for g in hist_gws if g in played]
            returning = bool(outw and club_recent and club_recent[-1] in outw and recent)
        else:
            recent = [g for g in hist_gws[-P["min_window"]:]]
            returning = False
        mrec = P["min_recency"] or P["recency"]
        wsum = st = sub = mstart = msub = p60s = 0.0
        for g in recent:
            w = mrec ** (as_of - 1 - g)
            wsum += w
            s = gs.get(g)
            if not s:
                continue
            if s["starts"] > 0:
                st += w
                mstart += w * min(90, s["minutes"])
                p60s += w * (s["minutes"] >= 60)
            elif s["minutes"] > 0:
                sub += w
                msub += w * s["minutes"]
        if wsum:
            sp_ = P["start_prior"]
            # last seasons' share of the 38 games he started (make_priors.py start_rate). A prior without it (built
            # before FL-082, or a season with no starts field) falls back to a guess from minutes (38 x 85 = 3230);
            # validate.py warns how many priors lack it. start_prior is 0 (off) by default, so this is inert live.
            prs = (pr.get("start_rate", min(1.0, pr.get("mins", 0) / 3230)) if pr else None) if sp_ else None
            p_start = (st + sp_ * prs) / (wsum + sp_) if prs is not None else st / wsum
            p_sub = sub / wsum
            m_start = mstart / st if st else 75
            m_sub = msub / sub if sub else 20
            p60_given_start = p60s / st if st else 0.75
        else:
            p_start = p_sub = 0.0
            m_start, m_sub, p60_given_start = 75, 20, 0.75
        if pid in xm_pred:
            # p60_given_start stays from his own starts (the external model has no 60+ output)
            xs_, xc_, xms_, xmc_ = xm_pred[pid]
            p_start, m_start, m_sub = xs_, xms_, xmc_
            p_sub = min(xc_, 1 - xs_)   # bench chance unconditional, capped at 1 - start chance
        elif pid in xm_no_hist:
            # FL-175: xMins skipped this player because history_gws == 0 (all-NaN history sent XGBoost down the
            # starter branch -> ~0.94). Use last season's start_rate when a PL prior exists, else 0.0 (which
            # FL-030 ARRIVAL_START then replaces with the price-band guess when new_signings is on).
            p_start = (min(1.0, max(0.0, pr.get("start_rate", min(1.0, pr.get("mins", 0) / 3230))))
                       if pr else 0.0)
            p_sub = 0.0
            m_start, m_sub, p60_given_start = 75, 20, 0.75
        start_guess = 0.0
        if P["new_signings"] and not pr and e.get("now_cost"):
            # FL-030: new to the Premier League (no prior: no PL minutes in the last two seasons). With no history the
            # minutes model gave arrivals about a 30% start chance whatever their type, while cheap arrivals (academy,
            # back-up) start 7% of their first 5 games and £4.6m+ ones 21-30% (2022/23-2023/24 archive, ARRIVAL_START).
            # The price-band guess replaces it at first and fades out over his first 5 registered club games.
            # Price is today's (FPL keeps no price history here); marked assumed for the site while it applies.
            n_reg = sum(1 for g in hist_gws if g in gs)
            # only until he first plays: once he has minutes, his own games say more than his price (applied to
            # players with minutes too, it dragged down promoted clubs' regulars: pool corr 0.444 -> 0.434)
            if n_reg < ARRIVAL_GAMES and not any(gs[g]["minutes"] for g in hist_gws if g in gs):
                start_guess = 1 - n_reg / ARRIVAL_GAMES
                c_ = e["now_cost"]
                guess = next(v for lim, v in ARRIVAL_START if c_ <= lim)
                p_start = start_guess * guess + (1 - start_guess) * p_start
                p_sub = min(p_sub, 1 - p_start)
        # ---- DC hit probability
        thr = ctx["dc_thr"].get(pos, 99)
        hits = n60 = 0
        for g in hist_gws:
            s = gs.get(g)
            if s and s["minutes"] >= 60:
                n60 += 1
                hits += ctx["dc_hit"][pid].get(g, False)
        p_dc_model = dc_tail(dc90 * min(90, m_start) / 90, thr, P["dc_r"]) if pos != "GKP" else 0.0
        p_dc = ((hits + p_dc_model * dcb) / (n60 + dcb) if (n60 + dcb) > 0 else p_dc_model) if pos != "GKP" else 0.0
        p_dc_sub = 0.0
        if P["dc_fixture"] and pos != "GKP":
            # FL-080: FPL has no minutes gate on defensive contributions, and a double is two chances, not one. The
            # chance per START comes from his own starts, one fixture at a time (any length, so an early withdrawal
            # counts), blended with the rate model at his minutes when starting; per SUB appearance, the rate model at
            # his minutes off the bench. Missing per-fixture data (no explain rows): no history, so the model alone.
            st_fx = [r for g in hist_gws for r in ctx.get("dc_fx", {}).get(pid, {}).get(g, ()) if r[2]]
            p_dc = (sum(r[1] for r in st_fx) + p_dc_model * dcb) / (len(st_fx) + dcb) if (len(st_fx) + dcb) > 0 else p_dc_model
            p_dc_sub = dc_tail(dc90 * min(90, m_sub) / 90, thr, P["dc_r"])

        tid = e["team"]
        ch_now = e.get("chance_of_playing_next_round")
        ret = return_date(e) if P["use_flags"] and e["status"] != "a" else None
        still_out = P["use_flags"] and (e["status"] in OUT_STATUS or (ch_now is not None and ch_now <= 25))
        per_gw, detail, dist, assumed, fx_ = {}, {}, {}, set(), {}
        xm_next = ps_next = p60_next = 0.0
        start_next = sub_next = None   # chance of starting / coming on in one match next gameweek; None: no match (blank)
        base_min = (p_start, p_sub, m_start, m_sub)
        if pid in xm_sell:   # selling-informed values for the next GW (gws[0]) only, same combine rule
            xs_, xc_, xms_, xmc_ = xm_sell[pid]
            sell_min = (xs_, min(xc_, 1 - xs_), xms_, xmc_)   # bench chance capped at 1 - start chance, as above
        # FL-355: yellow cards so far. Live: FPL's own season total, so a card from a match just played counts (missing:
        # KeyError, never taken as none). Backtests: only the gameweeks before the forecast.
        cards = None
        if P["ban_risk"]:
            n_yc = e["yellow_cards"] if P["use_flags"] else sum(gs[g]["yellow_cards"] for g in hist_gws if g in gs)
            cards = {(n_yc, 0): 1.0}
        st_as_of = ctx.get("status_rows", {}).get(as_of) if (not P["use_flags"] and P["hist_flags"]) else None
        for k, g in enumerate(gws):
            p_start, p_sub, m_start, m_sub = sell_min if (k == 0 and pid in xm_sell) else base_min
            if k == 0 and fit_div < 1.0 and pid in xm_pred and pid not in xm_sell and p_start > 0.0:
                if P["use_flags"] or st_as_of is not None:
                    p_start = min(0.98, p_start / fit_div)
                    p_sub = min(p_sub, 1.0 - p_start)
            ko = kick.get((tid, g))
            if P["use_flags"]:
                av, asm = availability_info(e, k, ko, ret, today)
            else:
                # backtests: today's 'unavailable' (usually left the club since) zeroed him in every past week, so
                # the old backtest knew who would leave. Honest (FL-068): available unless flagged at that deadline
                # (hist_flags below, from the status log; no log = no flags known, so available).
                av, asm = (1.0 if P["hist_honest"] else (0.0 if e["status"] == "u" else 1.0)), False
            if not P["use_flags"] and P["hist_flags"] and as_of in ctx.get("out_log", {}).get(pid, ()):
                # backtests: only the flag saved at the FORECAST deadline (as_of) is known (status log, never hindsight).
                # A flag first saved at a later deadline is the future, so it isn't used for k > 0 either.
                # The log keeps status and chance but no return date, so later weeks follow the live model's
                # no-date rule (availability_info with an unknown return): 0 now, then a gradual return.
                st, ch = ctx["status_rows"][as_of][pid]
                av = 0.0 if k == 0 else availability_info({"status": st, "chance_of_playing_next_round": ch}, k, ko, "unknown", today)[0]
            comp = defaultdict(float)
            sim_pts = sim_app = None
            cong = P["eu_cut"] if (tid, g) in ctx.get("congestion", ()) else 1.0
            if returning:  # managers ease players back in: fewer starts, more bench appearances
                ramp = P["return_ramp"]
                j = k - (1 if still_out else 0)
                cong *= ramp[j] if 0 <= j < len(ramp) else (ramp[0] if j < 0 else 1.0)
            for j, (opp, home, mu_f, mu_a, fdr) in enumerate(upcoming[tid].get(g, [])):
                ps, pb = p_start * av * cong, p_sub * av
                pb += p_start * av * (1 - cong) * 0.7  # rested starters usually still come off the bench
                if xi_seen is not None and j == 0:   # movable: no doubt over him (FPL's own chance is never overruled)
                    xi_seen.setdefault((tid, g), []).append((pid, e["element_type"], ps, av >= 1.0))
                if xi_ps is not None and (pid, g) in xi_ps:   # FL-352: the bench chance shares what's left the same way
                    ps, pb = xi_ps[(pid, g)], pb * (1 - xi_ps[(pid, g)]) / (1 - ps)
                if cards is not None:
                    # FL-355: a ban he may still earn. His team-mates' chances are left alone (each would gain about 0.01).
                    q = 1 - math.exp(-yc90 * (ps * m_start + pb * m_sub) / 90)
                    banned, cards = ban_step(cards, q, match_no[(tid, fx_id[(tid, g)][j])])
                    if k:
                        ps, pb = ps * (1 - banned), pb * (1 - banned)
                m = ps * m_start + pb * m_sub
                if k == 0:
                    ps_next += ps; p60_next += p60_given_start * ps
                    start_next, sub_next = ps, pb   # the same for each match of a double, so never above 100%
                    xm_next += m          # expected minutes next gameweek, after flags, rotation and return ramp
                p60 = ps * p60_given_start
                atk = mu_f / max(0.3, league * rating[tid]["att"])
                g90_base = P["goal_mult"] * xg90 * atk
                g90_eff = ((1.0 - gsw) * g90_base + gsw * (g_share * 0.96 * mu_f)) if gsw else g90_base
                if sp90:  # set-piece threat scales with how much this opponent concedes from set pieces
                    eg_base = P["goal_mult"] * ((xg90 - sp90) * atk + sp90 * sp_fac.get(opp, 1.0) ** P["sp_match"]) * m / 90
                    eg = ((1.0 - gsw) * eg_base + gsw * (g_share * 0.96 * mu_f * m / 90)) if gsw else eg_base
                else:
                    eg = g90_eff * m / 90
                amult = fam if pos == "FWD" else P["assist_mult"]
                ea = amult * xa90 * atk * m / 90
                comp["mins"] += (ps + pb) * scoring["short_play"] + p60 * (scoring["long_play"] - scoring["short_play"])
                comp["goals"] += eg * scoring["goals_scored"][pos]
                comp["assists"] += ea * scoring["assists"]
                pcs = math.exp(-P["cs_k"] * mu_a)
                comp["cs"] += pcs * p60 * scoring["clean_sheets"][pos]
                if scoring["goals_conceded"][pos]:
                    comp["gc"] += scoring["goals_conceded"][pos] * exp_floor_div(P["cs_k"] * mu_a, 2) * m / 90
                if pos == "GKP":
                    sv_rate = sv90 * (mu_a / league) ** 0.6 / 90   # saves per minute against this opponent
                    if P["save_split"]:
                        # FL-079: a save point needs 3 saves in the minutes he actually plays, so work out a start and
                        # a sub appearance separately and weight by their chances. Spreading his expected minutes
                        # over every case understated it (50% to start: 0.20 v 0.33 points).
                        comp["saves"] += (ps * saves_pts(sv_rate * m_start) + pb * saves_pts(sv_rate * m_sub)) \
                            * scoring["saves"]
                    else:
                        comp["saves"] += saves_pts(sv_rate * m) * scoring["saves"]
                if P["dc_fixture"]:   # FL-080: every start and sub appearance in this fixture, no 60-minute gate
                    comp["dc"] += (ps * p_dc + pb * p_dc_sub) * scoring["defensive_contribution"][pos]
                else:
                    comp["dc"] += p_dc * p60 * scoring["defensive_contribution"][pos]
                bscale = P["bonus_scale"] if (pos in ("MID", "FWD") or dbm == 1.0) else P["bonus_scale"] * dbm
                comp["bonus"] += bscale * bo90 * m / 90 * (atk ** 0.5 if pos in ("MID", "FWD") else (pcs / 0.3) ** 0.3)
                comp["cards"] -= yc90 * m / 90
                fx_idx = None
                if P["fx_out"] and (ps + pb) > 0.01:
                    # FL-223: the same inputs the sim below passes to _sim_fixture, plus the fixture (home, away),
                    # so league_sim.py can draw one scoreline per fixture and share it out to both clubs' players
                    fx_.setdefault(g, []).append({
                        "h": tid if home else opp, "a": opp if home else tid, "home": home,
                        "args": (pos, min(1.0, ps), min(1.0 - min(1.0, ps), pb), p60_given_start, m_start, m_sub,
                                 g90_eff, amult * xa90 * atk, mu_f, mu_a,
                                 sv90 * (mu_a / league) ** 0.6 if pos == "GKP" else 0.0,
                                 (p_dc, p_dc_sub) if P["dc_fixture"] else p_dc,
                                 bscale * bo90 * (atk ** 0.5 if pos in ("MID", "FWD") else (pcs / 0.3) ** 0.3) * m / 90,
                                 yc90)})
                    fx_idx = len(fx_[g]) - 1
                if cap_fx is not None:
                    cap_fx[(tid, g, j)].append((pid, pos, eg, fx_idx))
                if P["sim"] and (ps + pb) > 0.01:
                    # one random stream per FIXTURE: in a double gameweek the second match used to reuse the first
                    # one's seed, so both had identical start, rate and team-goal draws (overstated haul and blank
                    # chances). The first fixture keeps its old seed, so single-fixture weeks are unchanged.
                    seed = pid * 1000 + g * 10 + len(detail)
                    seed_arg = seed if j == 0 else [pid, g, len(detail), j]
                    rng = np.random.default_rng(seed_arg)
                    bexp = bscale * bo90 * (atk ** 0.5 if pos in ("MID", "FWD") else (pcs / 0.3) ** 0.3) * m / 90
                    sim_args = (pos, min(1.0, ps), min(1.0 - min(1.0, ps), pb),
                                p60_given_start, m_start, m_sub, g90_eff,
                                amult * xa90 * atk, mu_f, mu_a,
                                sv90 * (mu_a / league) ** 0.6 if pos == "GKP" else 0.0,
                                (p_dc, p_dc_sub) if P["dc_fixture"] else p_dc, bexp, yc90)
                    if cap_sim is not None:
                        cap_sim[(pid, g)].append((j, seed_arg, sim_args))
                    sp_, sa_ = _sim_fixture(rng, P["sim"], sim_args[0], scoring, P, *sim_args[1:])
                    sim_pts = sp_ if sim_pts is None else sim_pts + sp_
                    sim_app = sa_.astype(float) if sim_app is None else sim_app + sa_
            raw = sum(comp.values())
            nfx = len(upcoming[tid].get(g, []))
            pplay = min(1.0, (p_start + p_sub) * av)
            if cap_pplay is not None and nfx:
                cap_pplay[(pid, g)] = (pplay, nfx)
            per_gw[g] = final_xp(raw, nfx, pplay, P) if nfx else 0.0
            if asm and nfx and per_gw[g] > 0:
                assumed.add(g)
            detail[g] = dict(comp)
            if sim_pts is not None:  # same calibration as the projection, applied to every simulated outcome
                dist[g] = _dist(sim_pts, sim_app > 0, per_gw[g] if P["sim_match"] else None,
                                np.random.default_rng(pid * 7 + g))
        p_start, p_sub, m_start, m_sub = base_min   # reported p_start / m_start: the plain model's (all weeks)
        out[pid] = {
            "xp": per_gw, "assumed": sorted(assumed), "detail": detail, "dist": dist, "xg90": xg90, "xa90": xa90, "dc90": dc90, "p_dc": p_dc,
            "p_start": p_start, "p_sub": p_sub, "m_start": m_start,
            "xmin": xm_next,
            "xmin_base": (p_start * m_start + p_sub * m_sub) * (availability(e, 0) if P["use_flags"] else 1.0),
            "has_prior": bool(pr),
            "min_src": "xmins" if pid in xm_pred else ("no_history" if pid in xm_no_hist else "counts"),   # no_history: FL-175 guard; counts: no fixture in horizon or xmins off
            "min_src_next": "xmins_sell" if pid in xm_sell else None,
            "start_guess": start_guess,   # FL-030: weight of the arrival price-band guess in his start chance (0 = none)
            "returning": returning, "n_hist": len(recent), "ps_next": ps_next, "p60_next": p60_next,
            "start_next": start_next, "sub_next": sub_next,
            **({"fx": fx_} if P["fx_out"] else {}),
        }
    if cap_fx is not None:
        # FL-246: downward-only cap on each team's summed player expected goals per fixture at gcap * mu_f.
        # Teams at or below gcap * mu_f are never scaled up; fixtures with mu_f <= 0 or sum_eg <= 0 are untouched.
        touched = defaultdict(dict)
        for (tid, g, j), rows in cap_fx.items():
            mu_f = upcoming[tid][g][j][2]
            sum_eg = sum(r[2] for r in rows)
            if mu_f <= 0 or sum_eg <= gcap * mu_f:
                continue
            scale = (gcap * mu_f) / sum_eg
            for pid, pos, eg, fx_idx in rows:
                delta = eg * (scale - 1.0) * scoring["goals_scored"][pos]
                out[pid]["detail"][g]["goals"] += delta
                touched[(pid, g)][j] = scale
                if fx_idx is not None:
                    a = out[pid]["fx"][g][fx_idx]["args"]
                    out[pid]["fx"][g][fx_idx]["args"] = a[:6] + (a[6] * scale,) + a[7:]
        for (pid, g), scales in touched.items():
            raw_new = sum(out[pid]["detail"][g].values())
            pplay, nfx = cap_pplay[(pid, g)]
            out[pid]["xp"][g] = final_xp(raw_new, nfx, pplay, P)
            if cap_sim is not None and (pid, g) in cap_sim:
                sim_pts = sim_app = None
                for j, seed_arg, a in cap_sim[(pid, g)]:
                    sc = scales.get(j, 1.0)
                    rng = np.random.default_rng(seed_arg)
                    sp_, sa_ = _sim_fixture(rng, P["sim"], a[0], scoring, P, a[1], a[2], a[3], a[4], a[5],
                                            a[6] * sc, a[7], a[8], a[9], a[10], a[11], a[12], a[13])
                    sim_pts = sp_ if sim_pts is None else sim_pts + sp_
                    sim_app = sa_.astype(float) if sim_app is None else sim_app + sa_
                if sim_pts is not None:
                    out[pid]["dist"][g] = _dist(sim_pts, sim_app > 0, out[pid]["xp"][g] if P["sim_match"] else None,
                                                np.random.default_rng(pid * 7 + g))
    return {"players": out, "rating": rating, "league": league, "gws": gws, "upcoming": upcoming,
            "pos_prior_src": pos_src}


MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}


def return_date(e):
    """From FPL's note: the date he is due back ('Expected back 8 Nov', 'Suspended until 1 Nov'),
    'unknown' for 'Unknown return date', or None if the note gives nothing to go on.

    'Suspended until D' means available from D, not banned through D. Checked on 29 Oct 2026: Janelt and
    Danso ('Suspended until 31 Oct', red cards in GW7) missed GW8 and FPL cleared both to 100% on 25 Oct for
    their 31 Oct games; Bentancur's three-match ban (red card GW6) covers GW7-9 and 'until 7 Nov' is the day of
    Spurs' GW10 game. So a kick-off on D counts as available (kickoff < D is out)."""
    news = (e.get("news") or "").lower()
    if "unknown return date" in news:
        return "unknown"
    m = re.search(r"(?:expected back|suspended until)\s+(\d{1,2})\s+([a-z]{3})", news)
    if not m or m.group(2) not in MONTHS or not e.get("news_added"):
        return None
    try:
        added = dt.date.fromisoformat(e["news_added"][:10])
        month, day = MONTHS[m.group(2)], int(m.group(1))
        cutoff = added - dt.timedelta(days=60)
        # Infer the year before constructing the date: December can refer to next February 29.
        year = added.year + ((added.year, month, day) < (cutoff.year, cutoff.month, cutoff.day))
        return dt.date(year, month, day)
    except (ValueError, TypeError):
        # Invalid source dates are not guessed or clamped. Warn and use the existing unknown-return
        # treatment; availability_info marks its recovery estimate as assumed in the UI.
        warnings.warn(f"Invalid return date for player {e.get('id', '?')}: {e.get('news')!r} "
                      f"(news_added={e.get('news_added')!r}); treating return as unknown", RuntimeWarning)
        return "unknown"


def returning(e, hist, today, window_end):
    """Why a player who has played no part this season is close to a return (FL-093), or None.

    "back"   - FPL has him available ('a') again after flagging him earlier this season (hist: his news-history rows
               [time, status, chance, news], oldest first), and he has no minutes this season
    "chance" - flagged, but FPL gives a chance of playing above 0
    "date"   - FPL's return date ('Expected back' / 'Suspended until') is after today and on or before window_end
               (the last kick-off of the 5-GW window)
    Missing / late / ambiguous: 'Unknown return date' at 0% is not close (no date, no chance); a return date that has
    passed while FPL still has him at 0% is not close (the date told us nothing); status 'u' (usually left the club) or
    removed never is; no news history -> "back" can't be told; no window_end -> "date" can't be told.
    """
    if e["status"] == "u" or e.get("removed"):
        return None
    if e["status"] == "a":
        flagged = any(h[1] != "a" for h in hist[:-1])
        return "back" if hist and hist[-1][1] == "a" and flagged and not e.get("minutes") else None
    if e.get("chance_of_playing_next_round"):
        return "chance"
    ret = return_date(e)
    if isinstance(ret, dt.date) and window_end and today < ret <= window_end:
        return "date"
    return None


RETURN_WEEK_AV = 0.5   # injured player in his first week after an 'Expected back' date: possible, not certain


def saves_pts(lam):
    """Expected save points' multiplier: E[floor(saves / 3)] for Poisson(lam) saves (one point per 3 saves)."""
    return sum((j // 3) * poisson(j, lam) for j in range(20))


def availability_info(e, k, kickoff=None, ret=None, today=None):
    """(chance he is available k gameweeks ahead, assumed). ret = return_date(e); kickoff = his club's kick-off
    date that week; today = the date projections are made (to spot a return date that has already passed).

    FPL's chance_of_playing_next_round is the authority for next gameweek (k = 0): a return date never lifts it.
    assumed = True when the number comes from one of our defaults rather than an FPL flag or date: the recovery
    ramp for 'Unknown return date' (or a return date that passed while he is still 0%), the 50% used when FPL
    gives no chance, and the 'possible' first week after an injury return date."""
    c = e["chance_of_playing_next_round"]
    if e["status"] == "u" or e.get("removed"):
        return 0.0, False
    flagged_out = e["status"] in ("i", "s", "n") and not c
    if flagged_out and k == 0:
        if c is None and ret != "unknown":
            # FL-067: flagged with no chance given. FPL's own return date comes first: a kick-off before it is out
            # ('Suspended until 21 Nov' for a 20 Nov game was projected at 50%). A date that has passed while he is
            # still flagged, no date, or no kick-off (blank week) leaves our 50% default, marked assumed.
            if isinstance(ret, dt.date) and kickoff is not None and kickoff < ret and (today is None or ret > today):
                return 0.0, False
            return 0.5, True          # our default, not FPL's
        return 0.0, False
    if flagged_out:
        if isinstance(ret, dt.date) and today is not None and ret <= today:
            ret = "unknown"   # the date has passed and FPL still has him at 0%: the date tells us nothing
        if ret == "unknown":
            return min(1.0, k / P_UNKNOWN_WEEKS), True   # open-ended injuries: assume a slow, uncertain return
        if isinstance(ret, dt.date) and kickoff is not None:
            if kickoff < ret:
                return 0.0, False
            if e["status"] == "s":
                return 1.0, False    # a ban ends on a known date
            if kickoff < ret + dt.timedelta(days=7):
                return RETURN_WEEK_AV, True
            return 1.0, False
    assumed = False
    if c is None:
        assumed = e["status"] != "a"
        c = 100 if e["status"] == "a" else 50
    c /= 100
    if k == 0:
        return c, assumed
    if e["status"] == "s":
        return (1.0 if k >= 2 else c), assumed
    av = min(1.0, c + (1 - c) * min(1, k / 3))
    if c < 1 and isinstance(ret, dt.date) and kickoff is not None and kickoff >= ret and (today is None or ret > today):
        # flagged but playing a little (chance > 0) with a return date: from that date he is at least 'possible'
        av = max(av, RETURN_WEEK_AV if kickoff < ret + dt.timedelta(days=7) else 1.0)
    return av, assumed or flagged_out


def availability(e, k, kickoff=None, ret=None, today=None):
    """Chance he is available k gameweeks ahead (see availability_info)."""
    return availability_info(e, k, kickoff, ret, today)[0]
