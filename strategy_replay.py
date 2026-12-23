#!/usr/bin/env python3
"""Strategy replay: do Balanced, Play safe and Chase rank behave as their names say on real past seasons?

  python3 strategy_replay.py 2024-25 2025-26 --from 1 --to 38 --modes safe,safe_opposing --json pairs.json
      FL-220 compares ordinary Play safe with a 0.5 point penalty per starting MID/FWD against an opposing
      starting GKP/DEF per fixture. Only fixtures known at that deadline enter the objective. Captains count once.
      Both teams share the same initial squad, projections, zero-hit constraint and Balanced points floor.
  python3 strategy_replay.py                  # 2025-26 and 2024-25, from GW5 (no chips, original mode)
  python3 strategy_replay.py 2025-26 --from 1 --to 38 --chips solver --seed 0 --json out.json

For each season, teams start from the same squad (the best £100m squad for the first 5 weeks, built with the
projections of the time). Every gameweek each team re-plans the next 5 weeks with its own strategy
(optimise.strategy_plans, the same code the site's plans use), makes only that week's moves, and scores the real
points of the XI and captain it picked, with simple auto-subs. Projections for gameweek k come from data before k only
(bench.py's rolling origin): for GW1 that is 100% pre-season priors + betting-market fixture odds (hist_gws empty);
for GW2-4 it adds only the completed gameweeks 1..k-1.

FL-230 extensions (analysis & replay tooling only; never changes fplmodel.py or optimise.py defaults):
  - --from 1: full-season GW1-38 replay.
  - --chips none|simple|solver: season-accurate chip rules (2024-25: WC1 GW2-19, WC2 GW20-38, FH GW2-38, BB/TC GW1-38,
    Assistant Manager omitted; 2025-26: two full sets WC/FH/BB/TC, 1st half expires after GW19, 2nd half GW20-38,
    with WC1/FH1 starting at GW2). Neither simple nor solver ever reads real points.
  - GW1 rules: initial 15-man squad is fixed at GW1 (no transfers, no hits, no WC/FH); every manager enters GW2
    with exactly 1 FT.
  - Causal 5-GW fixture schedule: at each origin k, moved fixtures whose postponement/rescheduling wasn't confirmed
    before GW k's deadline (per replay_fixture_dates.json) are placed in their original GW for both projections and
    chip triggers.
  - --switch: pre-registered strategy-switching rule (FL-230 Lever 3b, written before running, never tuned):
      GW1-10: balanced.
      GW11-38: gap = cum_real - cum_field (strictly from completed GWs < k), left = 38 - k:
        gap >= 120 -> safe;
        gap < 40 or (left <= 10 and gap < 100) -> chase;
        otherwise -> balanced.
  - --balanced-hit-margin M: FL-230 Lever 3c, allow Balanced at most 1 hit/GW only when projected gain over the
    5-GW plan window exceeds 4 + M (i.e. value_with_hit >= value_no_hit + M * hits).
  - --greedy-hindsight: FL-230 Part 4 (GREEDY WEEKLY HINDSIGHT DIAGNOSTIC ONLY — never shipped, not a ceiling):
    each GW from the same current squad, solves all 3 strategies and keeps the one with highest THIS-WEEK real
    points (after hits). Because choosing on this week's real points favours using transfers now over banking them,
    it can score below a fixed strategy on individual seeds.
  - --field proxy|real-avg: field benchmark used for vs_field and --switch. `proxy` (default) uses ownership-weighted
    points (leaves out chips, transfers, hits and real captaincy, so it runs ~235-253 pts below real season medians);
    `real-avg` uses official `events[].average_entry_score` strictly for completed GWs < k (fails loudly if the
    season archive lacks per-GW averages — no silent fallback).
  - --cache-dir DIR: cache/load precomputed rolling-origin projections (pickle) so multi-seed runs stay fast and
    share byte-identical projections.
  - --params JSON: model params for every projection (fplmodel.DEFAULTS keys, e.g. '{"cal_slope": 0.95}'), to replay a
    model variant without editing code. Unknown keys fail. The projection cache is keyed by the params. Planner settings
    (FT_SCALE, MIN_PROFIT, NECESSARY_HITS) stay in optimise.py.
  - --chip-plan search (FL-298, with --chips solver): Bench Boost and Triple Captain weeks from re-solving the plan with
    the chip pinned to each plan week; hold for a confirmed double later in the window (BB: 4+ teams; TC: a top-10
    player's team); play when the window is closing. Wildcard and Free Hit keep the solver rules. Not with horizon/hold.
  - --plan-gws N (FL-297): plan length in gameweeks, 1-8 (default 5, the live PLAN_GWS). The projection cache is keyed
    by it when it isn't 5, so existing caches stay valid.

  - Risk against the field (FL-299): each strategy's summary carries vs_field_by_gw and risk {slump, surge}, the worst
    and best 5-GW run of its weekly lead over the field measured around its own usual lead (None if the season is
    shorter than 5 GWs). With spread, red and green these are what tells Play safe and Chase rank from Balanced.

Missing or approximate data, said out loud:
  - Past seasons have no "managers around your rank" ownership; overall ownership (merged_gw.csv `selected`) stands in
    for it, without captaincy. Safe/Chase therefore track the whole game, not a rank band.
  - No historical injury flags (as bench.py); nailed comes from the projected start chance and minutes.
  - A player missing from a week's price list can't be bought that week; a gameweek with no projection is skipped.
  - Auto-subs ignore formation limits beyond keeping one goalkeeper: an approximation that treats all teams alike.
  - 2024-25 Assistant Manager chip is omitted.
Needs raw/bootstrap.json (scoring rules) like bench.py, and downloads the archive on first run (archive.py).
"""
import argparse, copy, itertools, json, math, os, pickle, random, statistics, sys, time
from collections import defaultdict
from datetime import datetime, timedelta

import archive
import bench
import optimise
from fplmodel import project, POS, DEFAULTS

H = 5
# FL-296: the replay's solve safety cap in seconds (optimise.SOLVE_TIME_CAP). On 4 Dec, GW5-12 2024-25 seed 0 with no
# limit: all 59 solves reached the 0.1% gap, the longest in 22.5 s, 157 s in all (115 s with the old 5 s limits).
REPLAY_TIME_CAP = 300.0
MODES = ("balanced", "safe", "chase")
# FL-307 (13 Dec 2026): Play safe and Chase rank retired from the live planner (optimise.py). Kept here so replays
# can still retest them after a big model change.
REPLAY_STRATEGY = {
    "balanced": {},
    "safe": {"lam": 0.1, "nail_w": 0.5},
    "chase": {"lam": -0.15, "haul_w": 5.0},
}
REPLAY_BUDGETS = {"safe": 0.0, "chase": 2.0}
# FL-308 (test only, pre-registered in docs/model-log.md): play against one mini-league rival instead of the field.
# eo is the rival's picks from the gameweek before (XI 1, captain 2; what you can see on FPL at the deadline), so
# shared players cancel and only the differences carry risk. rivalchase (when behind) rewards that risk with
# differentials; rivalprotect (when ahead) penalises it by copying the rival's starters and captain. Each may give up
# at most 2 projected points per plan against Balanced, like the replay's Chase. Never takes a hit. No underscore in
# the names: optimise.py reads a plan key's strategy as the text before its first "_". Judge with --pick app (a strategy
# with no profitable move still plays its own no-moves plan: its XI and captain).
REPLAY_STRATEGY.update({"rivalchase": {"lam": -0.15}, "rivalprotect": {"lam": 0.15}})
REPLAY_BUDGETS.update({"rivalchase": 2.0, "rivalprotect": 2.0})

FIXTURE_DATES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "replay_fixture_dates.json")

# Official 2025-26 AFCON rule: all managers topped up to 5 free transfers entering GW16.
# Source: https://www.premierleague.com/en/news/4362102/whats-new-in-202526-fantasy-extra-transfers-for-afcon
FT_TOPUP = {("2025-26", 16): 5}

# Official FPL season score-to-rank anchors (descending score): (total_pts, overall_rank)
# Sources: fantasy.premierleague.com entry-history tables & published champion totals (documented in docs/model-log.md).
RANK_ANCHORS = {
    "2024-25": [
        (2810, 1), (2599, 10140), (2562, 30834), (2502, 120612),
        (2357, 909238), (2332, 1152797), (1984, 5700000),
    ],
    "2025-26": [
        (2582, 1), (2419, 4119), (2335, 80241), (2330, 91493),
        (2299, 188753), (2195, 953585), (2164, 1321533), (1871, 6440000),
    ],
}
TOP10K_CUTOFF = {"2024-25": 2600, "2025-26": 2400}

# FL-157 Stage 2 held-out hold values, fit mechanically from each season's chips=none Balanced trajectory
# projections ONLY (zero chip-replay outcomes used):
#   single-GW bar = Q75 + ((Q95 - Q75) / 18) * weeks_left
#   confirmed future DGW/BGW bar: dgw_any = max(Q95, DGW/BGW median), dgw_big = max(dgw_any, DGW/BGW Q90)
# When --hold-fit=heldout (default), replaying 2024-25 uses the 2025-26 fit and replaying 2025-26 uses 2024-25.
HOLD_VALUES = {
    "2024-25": {
        "TC": {"base": 5.89, "slope": 0.036, "dgw_any": 8.80, "dgw_big": 10.39},
        "BB": {"base": 10.69, "slope": 0.072, "dgw_any": 11.98, "dgw_big": 11.98},
        "FH": {"base": 6.89, "slope": 0.315, "dgw_any": 12.56, "dgw_big": 12.56},
        "WC": {"base": 13.75, "slope": 0.342},
    },
    "2025-26": {
        "TC": {"base": 5.53, "slope": 0.034, "dgw_any": 9.52, "dgw_big": 10.15},
        "BB": {"base": 11.19, "slope": 0.104, "dgw_any": 13.30, "dgw_big": 14.03},
        "FH": {"base": 5.40, "slope": 0.378, "dgw_any": 12.21, "dgw_big": 12.21},
        "WC": {"base": 9.76, "slope": 0.315},
    },
}

CHIP_PLAN_PARTS = frozenset(("horizon", "hold", "conflict"))   # FL-157; 'all' / 'on' mean these
CHIP_PLAN_SEARCH = "search"   # FL-298: its own Bench Boost / Triple Captain rule, so never part of 'all'


def parse_chip_plan(spec):
    """Parse --chip-plan string ('off', 'all'/'on', or '+'/'','-separated subset of horizon,hold,conflict)."""
    if not spec or spec == "off":
        return frozenset()
    if spec in ("all", "on"):
        return CHIP_PLAN_PARTS
    parts = frozenset(p.strip() for p in spec.replace(",", "+").split("+") if p.strip())
    unknown = parts - CHIP_PLAN_PARTS - {CHIP_PLAN_SEARCH}
    if unknown:
        raise ValueError(f"unknown --chip-plan part(s) {sorted(unknown)}; expected off, all, search, or subset of "
                         f"{sorted(CHIP_PLAN_PARTS)}")
    return parts


def check_chip_plan(parts):
    """FL-298: 'search' decides Bench Boost and Triple Captain on its own, so it can't be combined with the FL-157
    parts that also decide them (horizon, hold). Raises ValueError."""
    if "search" in parts and parts & {"horizon", "hold"}:
        raise ValueError("--chip-plan search can't be combined with horizon or hold (both decide Bench Boost and "
                         "Triple Captain)")
    return parts


def hold_values_for(season, hold_fit="heldout"):
    """Return the hold-value table for `season` under `hold_fit` ('heldout', '2024-25', or '2025-26')."""
    if hold_fit == "heldout":
        other = "2025-26" if season == "2024-25" else "2024-25"
        return HOLD_VALUES[other]
    if hold_fit not in HOLD_VALUES:
        raise ValueError(f"unknown --hold-fit {hold_fit!r}; expected 'heldout', '2024-25', or '2025-26'")
    return HOLD_VALUES[hold_fit]


def approx_rank(season, score):
    """Approximate overall rank via log-linear interpolation between official FPL season anchors."""
    anchors = RANK_ANCHORS.get(season)
    if not anchors:
        return None
    if score >= anchors[0][0]:
        return anchors[0][1]
    for (s1, r1), (s2, r2) in zip(anchors, anchors[1:]):
        if s2 <= score <= s1:
            t = (s1 - score) / (s1 - s2)
            return int(round(math.exp(math.log(r1) + t * (math.log(r2) - math.log(r1)))))
    # Below median anchor: extrapolate from the lowest pair (clamped to ~15M)
    (s1, r1), (s2, r2) = anchors[-2], anchors[-1]
    t = (s1 - score) / (s1 - s2)
    return min(15_000_000, int(round(math.exp(math.log(r1) + t * (math.log(r2) - math.log(r1))))))


def format_rank(rank):
    if rank is None:
        return "n/a"
    if rank >= 1_000_000:
        return f"~{rank / 1_000_000:.2f}M"
    if rank >= 1_000:
        return f"~{rank / 1_000:.0f}k"
    return f"~{rank}"


def apply_ft_topup(ft, season, gw):
    """Apply any official season-specific free-transfer top-up entering GW `gw`."""
    top = FT_TOPUP.get((season, gw))
    return max(ft, top) if top is not None else ft


def _parse_iso(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def load_fixture_dates(path=FIXTURE_DATES_PATH):
    """Load official blank/double GW confirmation timestamps from replay_fixture_dates.json."""
    with open(path) as f:
        data = json.load(f)
    return {k: v for k, v in data.items() if not k.startswith("_")}


def gw_deadlines(fixtures, boot=None, last_gw=38):
    """Return {gw: datetime} deadline for each GW (first fixture kickoff minus 90 min, fallback to boot events)."""
    by_gw = defaultdict(list)
    for f in fixtures:
        ev = f.get("event")
        ko = f.get("kickoff_time")
        if ev and ko:
            by_gw[int(ev)].append(_parse_iso(ko))
    out = {}
    for g in range(1, last_gw + 1):
        if g in by_gw:
            out[g] = min(by_gw[g]) - timedelta(minutes=90)
    if boot:
        for ev in boot.get("events", []):
            gid = ev.get("id")
            dl = ev.get("deadline_time")
            if gid and dl and int(gid) not in out:
                out[int(gid)] = _parse_iso(dl)
    return out


def fpl_sell(buy, price):
    b, p = round(buy * 10), round(price * 10)
    return (p if p <= b else b + (p - b) // 2) / 10


def season_tables(season):
    """{gw: {pid: price £m}}, {gw: {pid: ownership fraction}} from merged_gw.csv."""
    price, sel = defaultdict(dict), defaultdict(dict)
    for r in archive._rows(season, "gws/merged_gw.csv"):
        g, pid = int(r["GW"]), int(r["element"])
        v, s = archive._num(r.get("value")), archive._num(r.get("selected"))
        if v:
            price[g][pid] = v / 10
        if s is not None:
            sel[g][pid] = max(sel[g].get(pid, 0), s)
    own = {}
    for g, d in sel.items():
        managers = sum(d.values()) / 15 or 1      # every manager owns 15 players
        own[g] = {pid: n / managers for pid, n in d.items()}
    return price, own


def check_week_scored(season, k, mins):
    """Raise when no player has any minutes in gameweek k: the season file is missing or incomplete, and every team
    would score 0 without a word (FL-333: a half-downloaded merged_gw.csv did this to whole seasons)."""
    if not any(mins.values()):
        raise ValueError(f"{season} GW{k}: no player has any minutes, so archive/{season}/ is incomplete. Delete that "
                         "folder and run again.")


def season_chips(season):
    """Real chip pool and legal GW windows {chip_id: (lo_gw, hi_gw)} for a season.
    2024-25: one set (WC1 GW2-19, WC2 GW20-38, FH GW2-38, BB/TC GW1-38); Assistant Manager omitted.
    2025-26: two sets (one per half: WC/FH/BB/TC each); 1st-half chips expire after GW19, WC1/FH1 start at GW2.
    """
    if season == "2024-25":
        return {"WC1": (2, 19), "WC2": (20, 38), "FH": (2, 38), "BB": (1, 38), "TC": (1, 38)}
    return {
        "WC1": (2, 19), "FH1": (2, 19), "BB1": (1, 19), "TC1": (1, 19),
        "WC2": (20, 38), "FH2": (20, 38), "BB2": (20, 38), "TC2": (20, 38),
    }


def chip_kind(chip_id):
    return chip_id.rstrip("12")


def causal_fixtures(fixtures, season, k, conf_dates=None, boot=None, last_gw=38):
    """Return a copy of `fixtures` as scheduled before GW k's deadline.
    For every moved fixture in replay_fixture_dates.json["moved_fixtures"][season]:
      - before blank_confirmed_at: fixture stays in its original GW (orig_gw);
      - between blank_confirmed_at and dgw_confirmed_at: fixture is postponed (event=None);
      - at/after dgw_confirmed_at: fixture appears in its rescheduled GW (final_gw).
    Past GWs (g < k) are never altered (every move's blank/DGW confirmation precedes its realised GW).
    """
    if conf_dates is None:
        conf_dates = load_fixture_dates()
    moved = (conf_dates.get("moved_fixtures") or {}).get(season)
    if not moved:
        return fixtures
    deadlines = gw_deadlines(fixtures, boot=boot, last_gw=last_gw)
    dl_k = deadlines.get(k)
    by_id = {int(m["fixture_id"]): m for m in moved}
    out = []
    for f in fixtures:
        m = by_id.get(f.get("id"))
        if m is None or dl_k is None:
            out.append(f)
            continue
        blank_ts = _parse_iso(m["blank_confirmed_at"])
        dgw_ts = _parse_iso(m["dgw_confirmed_at"])
        if dl_k >= dgw_ts:
            ev = int(m["final_gw"])
        elif dl_k >= blank_ts:
            ev = None
        else:
            ev = int(m["orig_gw"])
        if ev == f.get("event"):
            out.append(f)
        else:
            f2 = dict(f)
            f2["event"] = ev
            out.append(f2)
    return out


def team_fix_from_fixtures(fixtures):
    """Build fplmodel-style team_fix {tid: [(event, opp, is_home, fixture), ...]} from a fixture list."""
    tf = defaultdict(list)
    for f in fixtures:
        ev = f.get("event")
        if ev:
            tf[f["team_h"]].append((ev, f["team_a"], True, f))
            tf[f["team_a"]].append((ev, f["team_h"], False, f))
    return tf


def fixture_calendar(fixtures, last_gw=38):
    """Return (dgw_teams, bgw_teams) maps {gw: count_of_teams} using ONLY the fixture schedule (zero results/points)."""
    by_gw = defaultdict(lambda: defaultdict(int))
    teams = set()
    for f in fixtures:
        ev = f.get("event")
        if not ev:
            continue
        h, a = f.get("team_h"), f.get("team_a")
        if h:
            by_gw[ev][h] += 1; teams.add(h)
        if a:
            by_gw[ev][a] += 1; teams.add(a)
    dgw, bgw = {}, {}
    for g in range(1, last_gw + 1):
        cnt = by_gw[g]
        dgw[g] = sum(1 for t in teams if cnt.get(t, 0) >= 2)
        bgw[g] = sum(1 for t in teams if cnt.get(t, 0) == 0)
    return dgw, bgw


def causal_dgw_teams(fixtures, season, k, conf_dates=None, boot=None, last_gw=38):
    """FL-298: {gw: set of teams playing twice} for the doubles known before GW k's deadline, by the same confirmation
    rule as causal_fixture_calendar (an unconfirmed double is left out). Gameweeks without a known double are absent."""
    dgw, _ = causal_fixture_calendar(fixtures, season, k, conf_dates=conf_dates, boot=boot, last_gw=last_gw)
    by_gw = defaultdict(lambda: defaultdict(int))
    for f in fixtures:
        ev = f.get("event")
        if not ev:
            continue
        for side in ("team_h", "team_a"):
            if f.get(side):
                by_gw[int(ev)][f[side]] += 1
    return {g: {t for t, c in by_gw[g].items() if c >= 2} for g in range(1, last_gw + 1) if dgw.get(g, 0) > 0}


def causal_fixture_calendar(fixtures, season, k, conf_dates=None, boot=None, last_gw=38):
    """Return (dgw, bgw) as known before GW k's deadline.
    Any future double or blank (g >= k) not officially confirmed before GW k's deadline is masked to 0
    (treated as a normal single-fixture week). Past GWs (g < k) are retained.
    """
    dgw_all, bgw_all = fixture_calendar(fixtures, last_gw)
    deadlines = gw_deadlines(fixtures, boot=boot, last_gw=last_gw)
    dl_k = deadlines.get(k)
    if conf_dates is None:
        conf_dates = load_fixture_dates()
    entries = conf_dates.get(season)
    confirmed = {}
    if entries is not None:
        for e in entries:
            confirmed[(int(e["gw"]), e["kind"])] = _parse_iso(e["confirmed_at"])
    dgw, bgw = {}, {}
    for g in range(1, last_gw + 1):
        if g < k:
            dgw[g] = dgw_all[g]
            bgw[g] = bgw_all[g]
        elif g == k and entries is None:
            # Current GW's own fixtures are known at GW k deadline even in synthetic tests without a season entry
            dgw[g] = dgw_all[g]
            bgw[g] = bgw_all[g]
        else:
            d_ts = confirmed.get((g, "DGW"))
            b_ts = confirmed.get((g, "BGW"))
            dgw[g] = dgw_all[g] if (dgw_all[g] > 0 and dl_k is not None and d_ts is not None and d_ts <= dl_k) else 0
            bgw[g] = bgw_all[g] if (bgw_all[g] > 0 and dl_k is not None and b_ts is not None and b_ts <= dl_k) else 0
    return dgw, bgw


def simple_chip_schedule(season, dgw, bgw, avail_chips=None, k=1, prev_fh_gw=None):
    """Causally assign remaining BB, TC, FH weeks from GW k onward using ONLY the causal (dgw, bgw) calendar
    known at GW k (never future unconfirmed doubles/blanks, never real points).
    WC is handled causally week-by-week (no future-projection lookahead).
    """
    pool = avail_chips if avail_chips is not None else season_chips(season)
    sched = {}   # chip_id -> gw
    used = set()
    # Assign BB first (biggest confirmed DGW), then TC (next biggest confirmed DGW), then FH (biggest confirmed BGW)
    for kind in ("BB", "TC", "FH"):
        for cid, (lo, hi) in pool.items():
            if chip_kind(cid) != kind or hi < k:
                continue
            start = max(lo, k)
            cand = [g for g in range(start, hi + 1) if g not in used]
            if kind == "FH" and prev_fh_gw is not None:
                cand = [g for g in cand if g != prev_fh_gw + 1]
            if not cand:
                continue
            if kind in ("BB", "TC"):
                best_n = max(dgw.get(g, 0) for g in cand)
                if best_n > 0:
                    # tie-break: later GW in window
                    g_pick = max(g for g in cand if dgw.get(g, 0) == best_n)
                else:
                    # No confirmed DGW in window: place near end of half
                    g_pick = hi - 1 if kind == "BB" and (hi - 1) in cand else max(cand)
            else:  # FH
                best_n = max(bgw.get(g, 0) for g in cand)
                if best_n > 0:
                    g_pick = max(g for g in cand if bgw.get(g, 0) == best_n)
                else:
                    g_pick = hi - 2 if (hi - 2) in cand else max(cand)
            sched[cid] = g_pick
            used.add(g_pick)
    return sched


def switch_mode(k, cum_real, cum_field):
    """Pre-registered FL-230 Lever 3b strategy-switching rule (uses ONLY completed GWs < k)."""
    if k <= 10:
        return "balanced"
    gap = cum_real - cum_field
    left = 38 - k
    if gap >= 120:
        return "safe"
    if gap < 40 or (left <= 10 and gap < 100):
        return "chase"
    return "balanced"


def autosub(xi, bench, pts, mins, players):
    """Real points of an XI with simple auto-subs: a starter who didn't play is replaced by the first bench player
    of a compatible kind who did (goalkeeper for goalkeeper, outfield for outfield)."""
    xi, used = list(xi), set()
    for k, i in enumerate(xi):
        if mins.get(i, 0) > 0:
            continue
        gk = players[i]["pos"] == "GKP"
        for b in bench:
            if b in used or mins.get(b, 0) <= 0 or (players[b]["pos"] == "GKP") != gk:
                continue
            xi[k] = b; used.add(b); break
    return xi


def app_pick(plans, mode):
    """--pick app: the plan the app recommends for a strategy, worked out as build.py does."""
    pre = "" if mode == "balanced" else f"{mode}_"
    roll = plans.get(pre + "roll")
    if not roll:
        return None
    sub = {}
    for k in ("roll", "one", "two", "three"):
        p = plans.get(pre + k)
        if p:
            ft_diff = optimise.ft_bonus(p["ft_left"]) - optimise.ft_bonus(roll["ft_left"])
            sub[pre + k] = dict(p, vs_roll=p["xp_total"] + ft_diff - roll["xp_total"])
    if hasattr(optimise, "recommended"):
        return optimise.recommended(sub, modes=(mode,))[mode]
    keys = list(sub)
    top = max(sub[k]["vs_roll"] for k in keys)
    return next(k for k in keys if sub[k]["vs_roll"] >= top - optimise.MIN_PROFIT)


# --params: model params for every projection in the replay (e.g. {"cal_slope": 0.95}). Planner settings
# (FT_SCALE, MIN_PROFIT, NECESSARY_HITS...) live in optimise.py and are not covered.
MODEL_PARAMS = {}


def parse_model_params(text):
    """--params JSON -> dict. Fails loudly on anything but an object of known fplmodel.DEFAULTS keys, so a typo can't
    silently replay the default model; use_flags and sim are set by the replay itself."""
    try:
        params = json.loads(text)
    except ValueError as e:
        raise SystemExit(f"--params: not JSON ({e})")
    if not isinstance(params, dict):
        raise SystemExit("--params: must be a JSON object, e.g. '{\"cal_slope\": 0.95}'")
    bad = sorted(k for k in params if k not in DEFAULTS or k in ("use_flags", "sim"))
    if bad:
        raise SystemExit(f"--params: unknown or replay-controlled keys {bad} (see fplmodel.DEFAULTS)")
    return params


def _plan_tag():
    """FL-297: cache-file suffix for the plan length, so a projection cache built for one H is never reused for another
    ('' for the default 5, so existing caches stay valid)."""
    return "" if H == 5 else f"_h{H}"


def _params_tag():
    """Cache-file suffix for MODEL_PARAMS, so a cached default run is never reused for a variant ('' when empty)."""
    if not MODEL_PARAMS:
        return ""
    import hashlib
    return "_p" + hashlib.sha1(json.dumps(MODEL_PARAMS, sort_keys=True).encode()).hexdigest()[:10]


def make_projections(ctx, team_at, price, k, last, sim, season=None, conf_dates=None):
    """Compute rolling-origin projections for GW k using strictly data from GWs < k and causal fixtures."""
    cx = dict(ctx)
    cx["elements"] = {pid: dict(e, team=team_at(pid, k) or e["team"]) for pid, e in ctx["elements"].items()}
    if season is not None or conf_dates is not None:
        fx_k = causal_fixtures(ctx["fixtures"], season, k, conf_dates=conf_dates, boot=ctx.get("boot"), last_gw=last)
        cx["fixtures"] = fx_k
        cx["team_fix"] = team_fix_from_fixtures(fx_k)
    gws = list(range(k, min(k + H, last + 1)))
    res = project(cx, k, len(gws), {**MODEL_PARAMS, "use_flags": False, "sim": sim})["players"]
    pl = {}
    for pid, r in res.items():
        if pid not in price.get(k, {}):
            continue
        el = cx["elements"][pid]
        pl[pid] = {"pos": POS[el["element_type"]], "team": el["team"], "price": price[k][pid],
                   "xp": {g: r["xp"].get(g, 0.0) for g in gws}, "ok": True,
                   "p10": {g: ((r.get("dist") or {}).get(g) or {}).get("p10", 0.0) for g in gws},
                   "nailed": int(round(100 * r.get("p_start", 1) * min(1.0, r.get("m_start", 90) / 85))),
                   "name": el.get("web_name", str(pid))}
    return pl, gws


def load_or_build_cache(season, k_from, k_to, sim, cache_dir, ctx, team_at, price, last, conf_dates=None):
    """Load or compute {k: (pl, gws)} for all GWs in [k_from, k_to] with causal 5-GW fixtures."""
    if cache_dir:
        os.makedirs(cache_dir, exist_ok=True)
        path = os.path.join(cache_dir, f"{season}_gw{k_from}_{k_to}_sim{sim}_causal2{_params_tag()}{_plan_tag()}.pkl")
        if os.path.exists(path):
            with open(path, "rb") as f:
                return pickle.load(f)
    t0 = time.time()
    cache = {}
    for k in range(k_from, k_to + 1):
        cache[k] = make_projections(ctx, team_at, price, k, last, sim, season=season, conf_dates=conf_dates)
    if cache_dir:
        tmp = path + f".tmp.{os.getpid()}"
        with open(tmp, "wb") as f:
            pickle.dump(cache, f)
        os.replace(tmp, path)
        print(f"  cached {season} GW{k_from}-{k_to} sim={sim} in {time.time() - t0:.1f}s -> {path}", flush=True)
    return cache


def audit_week(gw, squad, bank, ft, xi, bench, cap, pl, moved, chip_id, chip_pool, used_chips,
               hits, allow_hit, prev_held_over, ft_before=None, prev_fh_gw=None, season=None):
    """Strict independent FPL rule checker. Returns list of violation strings (empty = legal)."""
    errs = []
    if bank < -0.05:
        errs.append(f"GW{gw}: negative bank {bank}")
    if len(squad) != 15 or len(set(squad)) != 15:
        errs.append(f"GW{gw}: squad size {len(squad)} unique {len(set(squad))}")
    pos_cnt = defaultdict(int)
    club_cnt = defaultdict(int)
    for i in squad:
        pos_cnt[pl[i]["pos"]] += 1
        club_cnt[pl[i]["team"]] += 1
    for pos, req in optimise.SHAPE.items():
        if pos_cnt[pos] != req:
            errs.append(f"GW{gw}: {pos} count {pos_cnt[pos]} != {req}")
    for c, n in club_cnt.items():
        lim = optimise.CLUB_MAX if moved else optimise.CLUB_MAX + prev_held_over.get(c, 0)
        if n > lim:
            errs.append(f"GW{gw}: {n} players from club {c} (limit {lim})")
    if len(xi) != 11 or set(xi) | set(bench) != set(squad) or set(xi) & set(bench):
        errs.append(f"GW{gw}: invalid XI/bench partition")
    xi_pos = defaultdict(int)
    for i in xi:
        xi_pos[pl[i]["pos"]] += 1
    for pos in optimise.SHAPE:
        if xi_pos[pos] < optimise.XI_MIN[pos] or xi_pos[pos] > optimise.XI_MAX[pos]:
            errs.append(f"GW{gw}: XI {pos} count {xi_pos[pos]} out of bounds")
    if cap not in xi:
        errs.append(f"GW{gw}: captain {cap} not in XI")
    if not (1 <= ft <= 5):
        errs.append(f"GW{gw}: ft {ft} out of 1..5")
    if chip_id is not None:
        if chip_id not in chip_pool:
            errs.append(f"GW{gw}: unknown chip {chip_id}")
        elif chip_id in used_chips:
            errs.append(f"GW{gw}: chip {chip_id} used twice")
        else:
            lo, hi = chip_pool[chip_id]
            if not (lo <= gw <= hi):
                errs.append(f"GW{gw}: chip {chip_id} outside window {lo}..{hi}")
        if chip_kind(chip_id) == "FH" and prev_fh_gw is not None and gw == prev_fh_gw + 1:
            errs.append(f"GW{gw}: consecutive Free Hit (previous FH in GW{prev_fh_gw})")
    if gw == 1:
        if moved != 0:
            errs.append(f"GW1: transfers not allowed in GW1 (moved={moved})")
        if hits != 0:
            errs.append(f"GW1: hits not allowed in GW1 (hits={hits})")
        if ft != 1:
            errs.append(f"GW1: ft_after {ft} != expected 1 (every manager enters GW2 with 1 FT)")
        if chip_id is not None and chip_kind(chip_id) in ("WC", "FH"):
            errs.append(f"GW1: {chip_id} not allowed in GW1")
    elif ft_before is not None:
        if not (1 <= ft_before <= 5):
            errs.append(f"GW{gw}: ft_before {ft_before} out of 1..5")
        if season is not None and (season, gw) in FT_TOPUP and ft_before < FT_TOPUP[(season, gw)]:
            errs.append(f"GW{gw}: missing {season} GW{gw} FT top-up (ft_before {ft_before} < {FT_TOPUP[(season, gw)]})")
        if moved < 0 or hits < 0:
            errs.append(f"GW{gw}: negative transfer count (moved={moved}, hits={hits})")
        kind = chip_kind(chip_id) if chip_id else None
        if kind in ("WC", "FH"):
            if hits != 0:
                errs.append(f"GW{gw}: {kind} charged {hits} hits (expected 0)")
            exp_ft = max(1, min(5, ft_before))
            if ft != exp_ft:
                errs.append(f"GW{gw}: {kind} ft_after {ft} != expected {exp_ft} (ft_before={ft_before})")
        else:
            exp_hits = max(0, moved - ft_before)
            if hits != exp_hits:
                errs.append(f"GW{gw}: hits {hits} != expected {exp_hits} (moved={moved}, ft_before={ft_before})")
            exp_ft = 1 if moved > ft_before else min(5, ft_before - moved + 1)
            if ft != exp_ft:
                errs.append(f"GW{gw}: ft_after {ft} != expected {exp_ft} (moved={moved}, ft_before={ft_before})")
    if hits > 0 and not allow_hit:
        errs.append(f"GW{gw}: unexpected hit ({hits})")
    return errs


def gw_solve_ft(gw, ft):
    """FT count passed to optimise.solve/strategy_plans at GW `gw`: 0 in GW1 so rolling GW1 accrues
    exactly 1 FT entering GW2 (matching FPL's rule; GW1 itself has week1_moves=0)."""
    return 0 if gw == 1 else min(ft, 5)


def solve_mode_plan(m, pl, squad, sell, bank, ft, gws, eo, pick, balanced_hit_margin=None, time_limit=5, safe_opponents=None,
                    pins=None):
    """Solve one strategy's regular plan for GW gws[0]. pins (FL-298): {"bb_week"/"tc_week": index into gws} to plan
    around a Bench Boost / Triple Captain week; None or {} for the plan without chips."""
    pins = pins or {}
    m_base, _, hw = m.partition("@")
    keep_hw = REPLAY_STRATEGY["chase"].get("haul_w")
    if hw:
        REPLAY_STRATEGY["chase"]["haul_w"] = float(hw)
    try:
        is_gw1 = bool(gws) and gws[0] == 1
        ft_solve = gw_solve_ft(gws[0], ft) if gws else min(ft, 5)
        if is_gw1:
            # FPL rule: initial GW1 squad is fixed (no transfers/hits in GW1) and manager enters GW2 with 1 FT
            opts = [("roll", 0)]
        elif pick == "app":
            opts = [("best", None), ("roll", 0), ("one", 1), ("two", 2)] + ([("three", 3)] if ft >= 3 else [])
        else:
            opts = [("best", None)]
        plans, _ = optimise.strategy_plans(pl, squad, sell, bank, ft_solve, gws, opts,
                                           eo=eo, modes=("balanced", m_base),
                                           strategies=REPLAY_STRATEGY, budgets=REPLAY_BUDGETS,
                                           time_limit=time_limit, **pins,
                                           **({"safe_opponents": safe_opponents} if safe_opponents is not None else {}))
        if is_gw1:
            key = "roll" if m_base == "balanced" else f"{m_base}_roll"
            r = plans.get(key) or plans.get("roll")
        elif pick == "app":
            key = app_pick(plans, m_base) or app_pick(plans, "balanced")
            r = plans.get(key) if key else None
        else:
            key = "best" if m_base == "balanced" else f"{m_base}_best"
            r = plans.get(key) or plans.get("best")
        if not r:
            r = optimise.solve(pl, squad, sell, bank, ft_solve, gws, week1_moves=0, freeze_after=0, **pins)
        # FL-230 Lever 3c: selective 1 hit/GW for Balanced when 5-GW gain > 4 + margin (never in GW1)
        if not is_gw1 and m_base == "balanced" and balanced_hit_margin is not None:
            r_hit = optimise.solve(pl, squad, sell, bank, min(ft, 5), gws, max_hits=1, time_limit=time_limit, **pins)
            if r_hit:
                h_tot = sum(w["hits"] for w in r_hit["weeks"])
                if h_tot > 0 and r_hit["value"] >= r["value"] + balanced_hit_margin * h_tot:
                    r = r_hit
        return r
    finally:
        REPLAY_STRATEGY["chase"]["haul_w"] = keep_hw


def choose_chip(chip_mode, k, pl, gws, squad, sell, bank, ft, base_plan,
                avail_chips, dgw, bgw, simple_sched=None, time_limit=4, wc_cache=None,
                prev_fh_gw=None, season=None, chip_plan="off", hold_fit="heldout",
                fh_cache=None, prev_wc_gw=None, meta_out=None, wc_bench_w=optimise.WC_BENCH_W,
                dgw_teams=None, chip_search=None):
    """Decide whether to play an available chip on GW k using ONLY projections & causal fixture counts
    (zero real points, zero unconfirmed future doubles/blanks, never consecutive Free Hits).
    Returns (chip_id or None, chip_plan or None). With chip_plan 'search' (FL-298) a later Bench Boost / Triple
    Captain week can return (None, plan): no chip this week, but this week's moves come from the plan built for it.

    FL-298 'search' needs chip_search = (quick_solve, strategy_solve), each pins -> plan or None, where pins holds
    bb_week / tc_week indexes into gws; and dgw_teams from causal_dgw_teams (missing: no Triple Captain double is
    known, so none is held for).
    """
    parts = check_chip_plan(parse_chip_plan(chip_plan))
    if "search" in parts and (chip_mode != "solver" or chip_search is None):
        raise ValueError("--chip-plan search needs --chips solver and the strategy's solvers (chip_search)")
    if chip_mode == "none" or not avail_chips:
        return None, None
    in_window = {
        cid: win for cid, win in avail_chips.items()
        if win[0] <= k <= win[1] and not (chip_kind(cid) == "FH" and prev_fh_gw is not None and k == prev_fh_gw + 1)
    }
    if not in_window:
        return None, None

    w0 = base_plan["weeks"][0]
    tot_budget = round(bank + sum(sell[i] for i in squad), 1)

    def _rebase_plan(plan, cur_squad):
        """Convert a fresh-squad plan (built from []) into in/out diffs against cur_squad."""
        if not plan:
            return None
        p = copy.deepcopy(plan)
        w = p["weeks"][0]
        new_sq = set(w["xi"]) | set(w["bench"])
        cur_set = set(cur_squad)
        w["in"] = sorted(new_sq - cur_set)
        w["out"] = sorted(cur_set - new_sq)
        return p

    def solve_wc():
        key = (k, tot_budget, wc_bench_w)
        if wc_cache is not None and key in wc_cache:
            return _rebase_plan(wc_cache[key], squad)
        raw = optimise.solve(pl, [], {}, tot_budget, 1, gws, hit=0, ft_value=0, ft_scale=None,
                             max_moves_week=15, freeze_after=1, wc_week=0, wc_bench_w=wc_bench_w,
                             time_limit=time_limit)
        if wc_cache is not None:
            wc_cache[key] = raw
        return _rebase_plan(raw, squad)

    def solve_fh(target_gw=k):
        key = (k, target_gw, tot_budget)
        if fh_cache is not None and key in fh_cache:
            raw = fh_cache[key]
        else:
            raw = optimise.solve(pl, [], {}, tot_budget, 1, [target_gw], hit=0, ft_value=0, ft_scale=None,
                                 max_moves_week=15, time_limit=time_limit)
            if fh_cache is not None:
                fh_cache[key] = raw
        return _rebase_plan(raw, squad) if target_gw == k else raw

    # Group by window end `hi` to detect forced expiry (n_expiring >= remaining weeks in half)
    by_hi = defaultdict(list)
    for cid, (lo, hi) in in_window.items():
        by_hi[hi].append(cid)

    def _is_forced(cid):
        _, hi = in_window[cid]
        return len(by_hi[hi]) >= (hi - k + 1)

    def _ret(cid, plan):
        if meta_out is not None and cid is not None:
            meta_out["forced"] = _is_forced(cid)
        return cid, plan

    if chip_mode == "simple":
        sched = simple_sched if simple_sched is not None else simple_chip_schedule(
            season or "2024-25", dgw, bgw, avail_chips=avail_chips, k=k, prev_fh_gw=prev_fh_gw
        )
        # Check scheduled BB / TC / FH first
        for cid, target_gw in sched.items():
            if cid in in_window and target_gw == k:
                kind = chip_kind(cid)
                if kind == "FH":
                    fh = solve_fh(k)
                    if fh:
                        return _ret(cid, fh)
                else:
                    return _ret(cid, base_plan)
        # Check causal WC trigger on non-scheduled weeks
        sched_gws = {sched[c] for c in in_window if c in sched}
        for cid, (lo, hi) in in_window.items():
            if chip_kind(cid) != "WC":
                continue
            rem_free = [g for g in range(k, hi + 1) if g not in sched_gws]
            must_play = len(rem_free) <= 1
            if k >= lo + 3 or must_play:
                wc = solve_wc()
                if wc:
                    wc_val = wc["xp_total"] + optimise.ft_bonus(min(5, ft))
                    if must_play or (wc_val - base_plan["value"] >= 18.0):
                        return _ret(cid, wc)
        return None, None

    # FL-157 Part A (horizon): when a chip's window end `hi` lies inside the planning horizon `gws`,
    # assign all expiring chips across remaining weeks `k..hi` by exact projected gain (zero tuned knobs).
    horizon_handled = set()
    if "horizon" in parts and gws:
        for hi in sorted(by_hi):
            if hi > gws[-1]:
                continue
            rem_weeks = list(range(k, hi + 1))
            if len(base_plan["weeks"]) < len(rem_weeks):
                continue
            # Include all available chips expiring at `hi` (even an FH blocked on k alone so it's placed in k+1..hi)
            expiring = [cid for cid, (lo, h) in avail_chips.items() if h == hi and lo <= hi]
            if not expiring or len(expiring) > len(rem_weeks):
                continue
            horizon_handled.update(expiring)
            plans_k = {}
            gain_mat = {}
            for cid in expiring:
                kind = chip_kind(cid)
                lo_c, _ = avail_chips[cid]
                wc_gain_k = None
                if kind == "WC":
                    wc_k = solve_wc()
                    if wc_k:
                        plans_k[cid] = wc_k
                        wc_gain_k = (wc_k["xp_total"] + optimise.ft_bonus(min(5, ft))) - base_plan["value"]
                for idx, g in enumerate(rem_weeks):
                    if g < lo_c:
                        gain_mat[(cid, g)] = None
                        continue
                    if kind == "FH" and prev_fh_gw is not None and g == prev_fh_gw + 1:
                        gain_mat[(cid, g)] = None
                        continue
                    wg = base_plan["weeks"][idx]
                    if kind == "TC":
                        gain_mat[(cid, g)] = pl[wg["captain"]]["xp"].get(g, 0.0)
                        if g == k:
                            plans_k[cid] = base_plan
                    elif kind == "BB":
                        gain_mat[(cid, g)] = sum(pl[i]["xp"].get(g, 0.0) for i in wg["bench"])
                        if g == k:
                            plans_k[cid] = base_plan
                    elif kind == "FH":
                        fh_g = solve_fh(g)
                        if fh_g:
                            gain_mat[(cid, g)] = fh_g["weeks"][0]["xp"] - (wg["xp"] - 4 * wg["hits"])
                            if g == k:
                                plans_k[cid] = fh_g
                        else:
                            gain_mat[(cid, g)] = None
                    elif kind == "WC":
                        if wc_gain_k is None:
                            gain_mat[(cid, g)] = None
                        elif g == k:
                            gain_mat[(cid, g)] = wc_gain_k
                        else:
                            # Later WC in the same horizon covers fewer remaining weeks
                            gain_mat[(cid, g)] = max(0.0, wc_gain_k) * (len(gws) - idx) / len(gws)

            best_clean = None   # (total_gain, assign_dict) without WC->FH adjacency
            best_any = None
            for perm in itertools.permutations(rem_weeks, len(expiring)):
                tot = 0.0
                ok = True
                assign = {}
                for cid, g in zip(expiring, perm):
                    val = gain_mat.get((cid, g))
                    if val is None:
                        ok = False
                        break
                    tot += val
                    assign[cid] = g
                if not ok:
                    continue
                if best_any is None or tot > best_any[0]:
                    best_any = (tot, assign)
                if "conflict" in parts:
                    wc_gws = {g for cid, g in assign.items() if chip_kind(cid) == "WC"}
                    if prev_wc_gw is not None:
                        wc_gws.add(prev_wc_gw)
                    fh_adj = any(chip_kind(cid) == "FH" and (g - 1) in wc_gws for cid, g in assign.items())
                    if not fh_adj and (best_clean is None or tot > best_clean[0]):
                        best_clean = (tot, assign)

            chosen = (best_clean or best_any) if "conflict" in parts else best_any
            if chosen is not None:
                _, assign = chosen
                for cid, g in assign.items():
                    if g == k and cid in in_window and cid in plans_k:
                        return _ret(cid, plans_k[cid])

    # chip_mode == "solver": evaluate remaining available chips using GW k projections and causal calendar only
    hv = hold_values_for(season or "2024-25", hold_fit) if "hold" in parts else None
    candidates = []   # (forced_flag, margin_over_thr, cid, plan, raw_gain)

    for cid, (lo, hi) in in_window.items():
        if cid in horizon_handled:
            continue
        kind = chip_kind(cid)
        if "search" in parts and kind in ("BB", "TC"):
            continue
        weeks_left = hi - k
        forced = len(by_hi[hi]) >= (weeks_left + 1)
        # FL-157 Part C (conflict): avoid playing FH immediately after a WC unless forced by expiry
        if "conflict" in parts and kind == "FH" and not forced and prev_wc_gw is not None and k == prev_wc_gw + 1:
            continue
        f_dgw_big = any(dgw.get(g, 0) >= 4 for g in range(k + 1, hi + 1))
        f_dgw_any = any(dgw.get(g, 0) >= 2 for g in range(k + 1, hi + 1))
        f_bgw_big = any(bgw.get(g, 0) >= 4 for g in range(k + 1, hi + 1))
        f_bgw_any = any(bgw.get(g, 0) >= 2 for g in range(k + 1, hi + 1))

        if kind == "TC":
            gain = pl[w0["captain"]]["xp"].get(k, 0.0)
            if forced:
                thr = 0.0
            elif hv is not None:
                c = hv["TC"]
                thr = c["dgw_big"] if f_dgw_big else (c["dgw_any"] if f_dgw_any else c["base"] + c["slope"] * weeks_left)
            else:
                thr = 13.0 if f_dgw_big else (10.5 if f_dgw_any else 7.0 + 0.15 * weeks_left)
            candidates.append((forced, gain - thr, cid, base_plan, gain))
        elif kind == "BB":
            gain = sum(pl[i]["xp"].get(k, 0.0) for i in w0["bench"])
            if forced:
                thr = 0.0
            elif hv is not None:
                c = hv["BB"]
                thr = c["dgw_big"] if f_dgw_big else (c["dgw_any"] if f_dgw_any else c["base"] + c["slope"] * weeks_left)
            else:
                thr = 20.0 if f_dgw_big else (16.0 if f_dgw_any else 11.0 + 0.25 * weeks_left)
            candidates.append((forced, gain - thr, cid, base_plan, gain))
        elif kind == "FH":
            fh = solve_fh(k)
            if fh:
                gain = fh["weeks"][0]["xp"] - (w0["xp"] - 4 * w0["hits"])
                if forced:
                    thr = 0.0
                elif hv is not None:
                    c = hv["FH"]
                    thr = c["dgw_big"] if f_bgw_big else (c["dgw_any"] if f_bgw_any else c["base"] + c["slope"] * weeks_left)
                else:
                    thr = 22.0 if f_bgw_big else (16.0 if f_bgw_any else 10.0 + 0.30 * weeks_left)
                candidates.append((forced, gain - thr, cid, fh, gain))
        elif kind == "WC":
            if k < lo + 2 and not forced:
                continue
            wc = solve_wc()
            if wc:
                wc_val = wc["xp_total"] + optimise.ft_bonus(min(5, ft))
                gain = wc_val - base_plan["value"]
                if forced:
                    thr = 0.0
                elif hv is not None:
                    c = hv["WC"]
                    thr = c["base"] + c["slope"] * weeks_left
                else:
                    thr = 15.0 + 0.30 * weeks_left
                candidates.append((forced, gain - thr, cid, wc, gain))

    key_fn = (lambda c: c[4]) if "conflict" in parts else (lambda c: c[1])
    forced_cands = [c for c in candidates if c[0]]
    if forced_cands:
        best = max(forced_cands, key=key_fn)
        return _ret(best[2], best[3])
    clearing = [c for c in candidates if c[1] > 0]
    if clearing:
        best = max(clearing, key=key_fn)
        return _ret(best[2], best[3])
    if "search" in parts:
        return search_chip_weeks(k, pl, gws, avail_chips, dgw, dgw_teams or {}, chip_search, _is_forced, _ret)
    return None, None


def search_chip_weeks(k, pl, gws, avail_chips, dgw, dgw_teams, chip_search, is_forced, ret):
    """FL-298: pick a week in the plan for each available Bench Boost and Triple Captain, then solve the strategy's plan
    with those weeks pinned. Per chip, in order:
      forced (its window closes before the other chips that expire with it can be played): this week;
      held: a confirmed double later in its window but after the plan (Bench Boost: 4+ teams doubling; Triple Captain:
        a team with one of the top 10 players by projected points over the plan): no week, the normal plan stands;
      otherwise: the plan week whose pinned plan has the highest value (quick_solve), never a week outside the window.
    The two chips never share a week: the bigger gain over no chip keeps its week, the other takes its next best.
    Missing: a pinned solve that finds no plan leaves that week out; if the final strategy solve finds none, the
    normal plan stands (None, None)."""
    quick, strategy = chip_search
    pin_name = {"BB": "bb_week", "TC": "tc_week"}
    live = {cid: win for cid, win in avail_chips.items() if chip_kind(cid) in pin_name and win[0] <= k <= win[1]}
    if not live or not gws:
        return None, None
    after_plan = lambda hi: range(gws[-1] + 1, hi + 1)   # noqa: E731
    top = sorted((i for i, p in pl.items() if p.get("ok", True)),
                 key=lambda i: -sum(pl[i]["xp"].get(g, 0.0) for g in gws))[:10]
    top_teams = {pl[i]["team"] for i in top}
    base = quick({})
    base_v = base["value"] if base else 0.0
    wanted = []   # (forced, gain, cid, [week indexes, best first])
    for cid, (lo, hi) in live.items():
        kind = chip_kind(cid)
        forced = is_forced(cid)
        if not forced:
            if kind == "BB" and any(dgw.get(g, 0) >= 4 for g in after_plan(hi)):
                continue
            if kind == "TC" and any(dgw_teams.get(g, set()) & top_teams for g in after_plan(hi)):
                continue
        idxs = [0] if forced else [i for i, g in enumerate(gws) if lo <= g <= hi]
        scored = []
        for i in idxs:
            r = quick({pin_name[kind]: i})
            if r:
                scored.append((r["value"], i))
        if scored:
            scored.sort(key=lambda x: (-x[0], x[1]))
            wanted.append((forced, scored[0][0] - base_v, cid, [i for _, i in scored]))
    taken = {}
    for forced, _, cid, idxs in sorted(wanted, key=lambda w: (not w[0], -w[1])):
        free = [i for i in idxs if i not in taken.values()]
        if free:
            taken[cid] = free[0]
    if not taken:
        return None, None
    plan = strategy({pin_name[chip_kind(c)]: i for c, i in taken.items()})
    if not plan:
        return None, None
    plan = dict(plan, chip_weeks={chip_kind(c): gws[i] for c, i in taken.items()})
    now = [c for c, i in taken.items() if i == 0]
    return ret(now[0], plan) if now else (None, plan)


def held_stand_ins(pl, t, k, ctx, price, gws):
    """The week's projections as one team sees them: a player it holds who is missing from them (left the league, or
    no projection this week) gets a stand-in entry: 0 xP, not buyable, priced at this week's price or, with none,
    the team's own purchase price. Each team gets its own copy: before this fix the stand-in went into the list every
    team shares, priced from whichever team added it first, so one strategy's purchase price set another's selling
    price and the teams of one run were not independent (2024-25 seed 0: Chase 2,027 beside Balanced and Play safe,
    2,058 alone; the first difference was a stand-in's sale price at GW29). Returns pl itself when nothing is missing."""
    missing = [i for i in t["squad"] if i not in pl]
    if not missing:
        return pl
    out = dict(pl)
    for i in missing:
        out[i] = {"pos": POS[ctx["elements"][i]["element_type"]], "team": ctx["elements"][i]["team"],
                  "price": price.get(k, {}).get(i, t["buy"][i]), "xp": {g: 0.0 for g in gws}, "ok": False,
                  "p10": {}, "nailed": 0, "name": str(i)}
    return out


def score_week(w0, chip_id, pts, mins, pl, pre_fh_xi_real=None):
    """Real points after hits for week 0, plus chip net-points attribution."""
    kind = chip_kind(chip_id) if chip_id else None
    hits = 0 if kind in ("WC", "FH") else w0["hits"]
    if kind == "BB":
        xi_all = list(w0["xi"]) + list(w0["bench"])
        cap = w0["captain"] if mins.get(w0["captain"], 0) > 0 else w0["vice"]
        real = sum(pts.get(i, 0) for i in xi_all) + (pts.get(cap, 0) if cap in xi_all else 0) - 4 * hits
        # Compare against normal XI with autosubs for BB attribution
        xi_norm = autosub(w0["xi"], w0["bench"], pts, mins, pl)
        norm_real = sum(pts.get(i, 0) for i in xi_norm) + (pts.get(cap, 0) if cap in xi_norm else 0) - 4 * hits
        chip_pts = real - norm_real
        return real, chip_pts
    xi = autosub(w0["xi"], w0["bench"], pts, mins, pl)
    cap = w0["captain"] if mins.get(w0["captain"], 0) > 0 else w0["vice"]
    cap_pts = pts.get(cap, 0) if cap in xi else 0
    if kind == "TC":
        real = sum(pts.get(i, 0) for i in xi) + 2 * cap_pts - 4 * hits
        return real, cap_pts
    real = sum(pts.get(i, 0) for i in xi) + cap_pts - 4 * hits
    if kind == "FH":
        chip_pts = real - pre_fh_xi_real if pre_fh_xi_real is not None else real
        return real, chip_pts
    if kind == "WC":
        return real, real
    return real, 0.0


def apply_week(t, w0, chip_id, sell, pl, gw, chip_pool, allow_hit, prev_held_over, season=None):
    """Apply week-0 transfers, FT update, chip consumption, and FPL rule audit to team state `t`."""
    kind = chip_kind(chip_id) if chip_id else None
    moved = len(w0["in"])
    hits = 0 if kind in ("WC", "FH") else w0["hits"]
    ft_before = t["ft"]
    prev_fh_gw = t.get("last_fh_gw")

    if kind == "FH":
        # Audit the FH week squad itself (15 players, budget, club limit, XI, captain)
        fh_squad = [i for i in t["squad"] if i not in w0["out"]] + list(w0["in"])
        fh_bank = round(t["bank"] + sum(sell[o_] for o_ in w0["out"]) - sum(pl[i_]["price"] for i_ in w0["in"]), 1)
        # FPL 2024/25+: FH keeps banked FTs unchanged (1..5), squad reverts after GW
        next_ft = max(1, min(5, ft_before))
        errs = audit_week(gw, fh_squad, fh_bank, next_ft, w0["xi"], w0["bench"], w0["captain"], pl,
                          moved, chip_id, chip_pool, t["used_chips"], 0, allow_hit, prev_held_over,
                          ft_before=ft_before, prev_fh_gw=prev_fh_gw, season=season)
        t["ft"] = next_ft
    else:
        for o_ in w0["out"]:
            t["bank"] += sell[o_]; t["squad"].remove(o_); t["buy"].pop(o_, None)
        for i_ in w0["in"]:
            t["bank"] -= pl[i_]["price"]; t["squad"].append(i_); t["buy"][i_] = pl[i_]["price"]
        t["bank"] = round(t["bank"], 1)
        if kind == "WC":
            # FPL 2024/25+: WC keeps banked FTs unchanged (1..5)
            t["ft"] = max(1, min(5, ft_before))
        elif gw == 1:
            # FPL rule: initial GW1 squad is fixed (no transfers, no rolled transfer); enter GW2 with 1 FT
            t["ft"] = 1
        else:
            t["hits"] += hits
            t["moves"] += moved
            if moved == 0:
                t["rolls"] += 1
            t["ft"] = 1 if moved > ft_before else min(5, ft_before - moved + 1)
        errs = audit_week(gw, t["squad"], t["bank"], t["ft"], w0["xi"], w0["bench"], w0["captain"], pl,
                          moved, chip_id, chip_pool, t["used_chips"], hits, allow_hit, prev_held_over,
                          ft_before=ft_before, prev_fh_gw=prev_fh_gw, season=season)

    if chip_id is not None:
        t["used_chips"].add(chip_id)
        t["avail_chips"].pop(chip_id, None)
        if kind == "FH":
            t["last_fh_gw"] = gw
        elif kind == "WC":
            t["last_wc_gw"] = gw
    t["violations"].extend(errs)
    return hits


def real_avg_table(boot):
    """Extract {gw: float(average_entry_score)} from boot['events'] for finished GWs with a real average score."""
    out = {}
    for ev in (boot or {}).get("events", []):
        gid = ev.get("id")
        avg = ev.get("average_entry_score")
        if gid and ev.get("finished") and avg is not None and float(avg) > 0:
            out[int(gid)] = float(avg)
    return out


def causal_field_sum(field_by_gw, k):
    """Cumulative field score strictly from completed gameweeks < k (never reads GW k or later)."""
    return sum(v for g, v in field_by_gw.items() if g < k)


def replay(season, k_from, k_to, sim, modes=MODES, seed=0, pick="best",
           chips="none", switch=False, balanced_hit_margin=None, greedy_hindsight=False,
           field_mode="proxy", cache_dir=None, quiet=False,
           chip_plan="off", hold_fit="heldout", wc_bench_w=optimise.WC_BENCH_W, rival_picks=None):
    """rival_picks (FL-308): {gw: {"xi": [...], "captain": id}} of the rival the rival modes (rivalchase,
    rivalprotect) play against, from that rival's own replay (summary picks_by_gw). Missing: a rival mode raises before any solve; a gameweek whose previous
    week has no rival picks (the window's first week) is played as Balanced, said in the team's mode_log."""
    if any(str(m).startswith("rival") for m in modes) and not rival_picks:
        raise ValueError("rival modes need the rival's picks (--rival); none given")
    plan_parts = check_chip_plan(parse_chip_plan(chip_plan))
    chip_plan_active = bool(plan_parts)
    search = "search" in plan_parts
    if search and (chips != "solver" or greedy_hindsight or switch):
        raise ValueError("--chip-plan search runs with --chips solver and fixed strategies only")
    if "hold" in plan_parts:
        hold_values_for(season, hold_fit)
    ctx, team_at = bench._season(season)
    price, own = season_tables(season)
    last = max(price)
    k_to = min(k_to, last)
    real_avgs = None
    if field_mode == "real-avg":
        real_avgs = real_avg_table(ctx.get("boot"))
        missing = [g for g in range(k_from, k_to + 1) if g not in real_avgs]
        if missing:
            raise ValueError(
                f"--field real-avg unavailable for {season}: missing events[].average_entry_score for "
                f"{len(missing)} GWs (e.g. GW{missing[0]}). No silent fallback."
            )
    elif field_mode != "proxy":
        raise ValueError(f"unknown field_mode {field_mode!r}; expected 'proxy' or 'real-avg'")
    conf_dates = load_fixture_dates()
    chip_pool = season_chips(season) if chips != "none" else {}
    proj_cache = load_or_build_cache(season, k_from, k_to, sim, cache_dir, ctx, team_at, price, last,
                                     conf_dates=conf_dates)
    t0 = time.time()

    # Starting squad: best £100m squad for the first H weeks. With seed > 0, ban 4 random players of it first.
    pl0, gws0 = proj_cache[k_from]
    pl0 = copy.deepcopy(pl0)
    wc = optimise.solve(pl0, [], {}, 100.0, 1, gws0, hit=0, ft_value=0, ft_scale=None,
                        max_moves_week=15, freeze_after=1, time_limit=60)
    if seed:
        best = wc["weeks"][0]["xi"] + wc["weeks"][0]["bench"]
        ban = random.Random(seed * 1000 + int(season[:4])).sample(best, 4)
        wc = optimise.solve(pl0, [], {}, 100.0, 1, gws0, hit=0, ft_value=0, ft_scale=None,
                            max_moves_week=15, freeze_after=1, time_limit=60, banned=ban)
    start = wc["weeks"][0]["xi"] + wc["weeks"][0]["bench"]
    bank0 = round(100.0 - sum(pl0[i]["price"] for i in start), 1)

    if greedy_hindsight:
        run_names = ("greedy_hindsight",)
    elif switch:
        run_names = ("switch",)
    else:
        run_names = tuple(modes)

    def init_team():
        return {
            "squad": list(start), "buy": {i: pl0[i]["price"] for i in start}, "bank": bank0, "ft": 1,
            "real": [], "proj": [], "field": [], "field_by_gw": {}, "gws": [],
            "hits": 0, "moves": 0, "rolls": 0,
            "avail_chips": dict(chip_pool), "used_chips": set(), "last_fh_gw": None, "last_wc_gw": None,
            "chip_log": [], "mode_log": [], "violations": [], "chip_plan_active": chip_plan_active,
            "picks": {},
        }

    teams = {name: init_team() for name in run_names}
    wc_cache = {}
    fh_cache = {}

    opposing_test = "safe_opposing" in run_names
    if opposing_test and (chips != "none" or switch or greedy_hindsight):
        raise ValueError("Run the opposing-pair experiment with fixed strategies and chips off")
    for k in range(k_from, k_to + 1):
        pl_raw, gws = proj_cache[k]
        if not pl_raw:
            if not quiet:
                print(f"  GW{k}: no projections, skipped")
            continue
        pl = copy.deepcopy(pl_raw)
        pts = {pid: ctx["pts_gw"].get(pid, {}).get(k, 0) for pid in pl}
        mins = {pid: ctx["pstats"].get(pid, {}).get(k, {}).get("minutes", 0) for pid in pl}
        check_week_scored(season, k, mins)
        o = own.get(k, {})
        top = max(pl, key=lambda pid: o.get(pid, 0))
        if field_mode == "real-avg":
            field = real_avgs[k]
        else:
            field = sum(o.get(pid, 0) * pts.get(pid, 0) for pid in pl) * 11 / 15 + pts.get(top, 0)
        eo = {pid: o.get(pid, 0.0) for pid in pl}
        dgw_k, bgw_k = causal_fixture_calendar(
            ctx["fixtures"], season, k, conf_dates=conf_dates, boot=ctx.get("boot"), last_gw=last
        ) if chips != "none" else ({}, {})
        dgw_teams_k = causal_dgw_teams(ctx["fixtures"], season, k, conf_dates=conf_dates, boot=ctx.get("boot"),
                                       last_gw=last) if search else None

        # A held player missing from this week's projections still needs real points and minutes (the same for every
        # team); his stand-in projection entry is made per team below (held_stand_ins).
        for t in teams.values():
            for i in t["squad"]:
                if i not in pl:
                    pts.setdefault(i, ctx["pts_gw"].get(i, {}).get(k, 0))
                    mins.setdefault(i, 0)
        pl_gw = pl

        if opposing_test:
            known = causal_fixtures(ctx["fixtures"], season, k, conf_dates, ctx["boot"], last)
            opponents = {g: [(f["team_h"], f["team_a"]) for f in known if f["event"] == g] for g in gws}
        for name in run_names:
            t = teams[name]
            pl = held_stand_ins(pl_gw, t, k, ctx, price, gws)
            t["ft"] = apply_ft_topup(t["ft"], season, k)
            sell = {i: fpl_sell(t["buy"][i], pl[i]["price"]) for i in t["squad"]}
            prev_held_over = optimise.club_over(t["squad"], pl)

            if greedy_hindsight:
                # Part 4 GREEDY WEEKLY HINDSIGHT DIAGNOSTIC (not a ceiling): solve all 3 strategies from the same
                # current squad, pick the one with highest THIS-WEEK real points (after hits)
                ft_solve = gw_solve_ft(k, t["ft"])
                if k == 1:
                    opts = [("roll", 0)]
                else:
                    opts = ([("best", None), ("roll", 0), ("one", 1), ("two", 2)] + ([("three", 3)] if t["ft"] >= 3 else [])
                            if pick == "app" else [("best", None)])
                all_plans, _ = optimise.strategy_plans(pl, t["squad"], sell, t["bank"], ft_solve, gws, opts,
                                                       eo=eo, modes=MODES,
                                                       strategies=REPLAY_STRATEGY, budgets=REPLAY_BUDGETS, time_limit=5)
                fallback_r = None
                best_choice = None
                for m_cand in MODES:
                    if k == 1:
                        key = "roll" if m_cand == "balanced" else f"{m_cand}_roll"
                        base_r = all_plans.get(key) or all_plans.get("roll")
                    elif pick == "app":
                        key = app_pick(all_plans, m_cand) or app_pick(all_plans, "balanced")
                        base_r = all_plans.get(key) if key else None
                    else:
                        key = "best" if m_cand == "balanced" else f"{m_cand}_best"
                        base_r = all_plans.get(key) or all_plans.get("best")
                    if not base_r:
                        if fallback_r is None:
                            fallback_r = optimise.solve(pl, t["squad"], sell, t["bank"], ft_solve, gws,
                                                        week1_moves=0, freeze_after=0)
                        base_r = fallback_r
                    c_meta = {}
                    c_id, c_plan = choose_chip(chips, k, pl, gws, t["squad"], sell, t["bank"], t["ft"], base_r,
                                               t["avail_chips"], dgw_k, bgw_k, wc_cache=wc_cache,
                                               prev_fh_gw=t["last_fh_gw"], season=season,
                                               chip_plan=chip_plan, hold_fit=hold_fit, fh_cache=fh_cache,
                                               prev_wc_gw=t["last_wc_gw"], meta_out=c_meta, wc_bench_w=wc_bench_w)
                    used_r = c_plan if c_plan is not None else base_r
                    w0 = used_r["weeks"][0]
                    pre_fh_real = None
                    if c_id and chip_kind(c_id) == "FH":
                        pre_fh_real, _ = score_week(base_r["weeks"][0], None, pts, mins, pl)
                    real_cand, chip_pts = score_week(w0, c_id, pts, mins, pl, pre_fh_real)
                    if best_choice is None or real_cand > best_choice[0]:
                        best_choice = (real_cand, chip_pts, m_cand, c_id, used_r, c_meta)
                real, chip_pts, picked_m, c_id, used_r, chip_meta = best_choice
                allow_hit = (picked_m == "chase")
                t["mode_log"].append(picked_m)
            else:
                if switch:
                    # Strictly causal: uses only completed GWs < k
                    cum_field = causal_field_sum(t["field_by_gw"], k)
                    m_cur = switch_mode(k, sum(t["real"]), cum_field)
                    t["mode_log"].append(m_cur)
                else:
                    m_cur = "safe" if name == "safe_opposing" else name
                eo_t = eo
                if name.startswith("rival"):
                    rp = rival_picks.get(k - 1)
                    if rp:
                        eo_t = {pid: 0.0 for pid in pl}
                        eo_t.update({pid: 1.0 for pid in rp["xi"]})
                        eo_t[rp["captain"]] = 2.0
                    else:
                        m_cur = "balanced"
                    t["mode_log"].append(m_cur)
                base_r = solve_mode_plan(m_cur, pl, t["squad"], sell, t["bank"], t["ft"], gws, eo_t, pick,
                                         balanced_hit_margin=balanced_hit_margin,
                                         **({"safe_opponents": opponents} if name == "safe_opposing" else {}))
                chip_meta = {}
                chip_search = None
                if search:
                    # FL-298: the quick solve compares chip weeks with this strategy's own weights; the chosen weeks
                    # are then planned with the strategy's full rules (budgets, profit rule) via solve_mode_plan.
                    m_b = m_cur.partition("@")[0]
                    w = {kk: v for kk, v in REPLAY_STRATEGY[m_b].items() if kk != "hit_margin"}
                    t_sq, t_bank, t_ft = t["squad"], t["bank"], t["ft"]

                    def quick(pins, sq=t_sq, sl=sell, bk=t_bank, ftv=t_ft, w=w):
                        return optimise.solve(pl, sq, sl, bk, gw_solve_ft(k, ftv), gws, max_hits=0, time_limit=5,
                                              week1_moves=0 if k == 1 else None,
                                              **({"eo": eo, "eo_weeks": len(gws)} if w else {}), **w, **pins)

                    def strat(pins, sq=t_sq, sl=sell, bk=t_bank, ftv=t_ft, m=m_cur):
                        return solve_mode_plan(m, pl, sq, sl, bk, ftv, gws, eo, pick,
                                               balanced_hit_margin=balanced_hit_margin, pins=pins)
                    chip_search = (quick, strat)
                c_id, c_plan = choose_chip(chips, k, pl, gws, t["squad"], sell, t["bank"], t["ft"], base_r,
                                           t["avail_chips"], dgw_k, bgw_k, wc_cache=wc_cache,
                                           prev_fh_gw=t["last_fh_gw"], season=season,
                                           chip_plan=chip_plan, hold_fit=hold_fit, fh_cache=fh_cache,
                                           prev_wc_gw=t["last_wc_gw"], meta_out=chip_meta, wc_bench_w=wc_bench_w,
                                           dgw_teams=dgw_teams_k, chip_search=chip_search)
                used_r = c_plan if c_plan is not None else base_r
                w0 = used_r["weeks"][0]
                pre_fh_real = None
                if c_id and chip_kind(c_id) == "FH":
                    pre_fh_real, _ = score_week(base_r["weeks"][0], None, pts, mins, pl)
                real, chip_pts = score_week(w0, c_id, pts, mins, pl, pre_fh_real)
                m_base = m_cur.partition("@")[0]
                allow_hit = (m_base == "chase") or (m_base == "balanced" and balanced_hit_margin is not None)

            w0 = used_r["weeks"][0]
            if opposing_test:
                attackers = [pl[i]["team"] for i in w0["xi"] if pl[i]["pos"] in ("MID", "FWD")]
                defenders = [pl[i]["team"] for i in w0["xi"] if pl[i]["pos"] in ("GKP", "DEF")]
                pairs = sum(attackers.count(h)*defenders.count(a) + attackers.count(a)*defenders.count(h)
                            for h, a in opponents[k])
                t.setdefault("opposing_pairs", []).append(pairs)
            t["picks"][k] = {"xi": list(w0["xi"]), "captain": w0["captain"]}   # FL-308: what a rival would see
            hits = apply_week(t, w0, c_id, sell, pl, k, chip_pool, allow_hit, prev_held_over, season=season)
            if c_id is not None:
                entry = {"chip": c_id, "gw": k, "gw_real": round(real, 1)}
                if chip_plan_active:
                    entry["forced"] = bool(chip_meta.get("forced", False))
                if chip_kind(c_id) == "WC":
                    entry["wc_gw_score"] = round(real, 1)
                else:
                    entry["pts"] = round(chip_pts, 1)
                t["chip_log"].append(entry)
            t["real"].append(real)
            t["proj"].append(w0["xp"] - 4 * hits)
            t["field"].append(field)
            t["field_by_gw"][k] = field
            t["gws"].append(k)

        if not quiet:
            line = "  ".join(f"{m[:16]} {teams[m]['real'][-1]:4.0f}" for m in run_names)
            print(f"  {season} GW{k}: {line}   field {field:5.1f}   ({time.time() - t0:.0f}s)", flush=True)
    return teams


RUN_GWS = 5   # FL-299: length of the worst / best run against the field (one plan's length)


def risk_runs(d, n=RUN_GWS):
    """FL-299: (slump, surge) = the worst and best n-GW stretch of the weekly lead over the field, measured against the
    strategy's own usual lead (its season mean), in points. The replay teams beat the field by ~16 a week, so runs
    below the field itself would read ~0; the swing around the usual lead is the risk. A season shorter than n weeks
    has no run: (None, None), never a made-up number."""
    if len(d) < n:
        return None, None
    mu = statistics.mean(d)
    runs = [sum(d[i:i + n]) - n * mu for i in range(len(d) - n + 1)]
    return round(min(runs), 1), round(max(runs), 1)


def summary(teams, season=None, save_picks=False):
    out = {}
    for m, t in teams.items():
        d = [a - b for a, b in zip(t["real"], t["field"])]
        slump, surge = risk_runs(d)
        gw1_4 = sum(r for g, r in zip(t.get("gws", []), t["real"]) if g <= 4)
        mode_counts = {}
        for x in t.get("mode_log", []):
            mode_counts[x] = mode_counts.get(x, 0) + 1
        real_tot = sum(t["real"])
        full_season = len(d) == 38 and season in RANK_ANCHORS
        ar = approx_rank(season, real_tot) if full_season else None
        g10k = round(real_tot - TOP10K_CUTOFF[season], 1) if full_season and season in TOP10K_CUTOFF else None
        chips_log = t.get("chip_log", [])
        row = {
            "weeks": len(d), "real": real_tot, "proj": round(sum(t["proj"]), 1),
            "field": round(sum(t["field"]), 1),
            "gw1_4": gw1_4,
            "approx_rank": ar, "gap_10k": g10k,
            "hits": t["hits"], "moves": t["moves"], "rolls": t.get("rolls", 0),
            "vs_field": round(sum(d), 1), "spread": round(statistics.pstdev(d), 2) if d else None,
            "green": sum(1 for x in d if x - statistics.mean(d) >= 15),
            "red": sum(1 for x in d if x - statistics.mean(d) <= -15),
            "worst": round(min(d), 1) if d else None, "best": round(max(d), 1) if d else None,
            "risk": {"slump": slump, "surge": surge},   # FL-299; spread, red and green above are the weekly measures
            "vs_field_by_gw": [round(x, 1) for x in d],
            "chips": chips_log,
            "mode_counts": mode_counts,
            "violations": len(t.get("violations", [])),
            "violation_list": t.get("violations", [])[:10],
        }
        if "opposing_pairs" in t:
            row["opposing_pairs"] = sum(t["opposing_pairs"])
        if save_picks:   # FL-308 (--save-picks): weekly points and picks, which a rival run reads; off by default so
            row["real_by_gw"] = dict(zip(t.get("gws", []), t["real"]))   # the usual output stays exactly as before
            row["picks_by_gw"] = t.get("picks", {})
        if t.get("chip_plan_active"):
            row["forced_chips"] = sum(1 for c in chips_log if c.get("forced"))
        out[m] = row
    return out


def main():
    global H
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("seasons", nargs="*", default=["2025-26", "2024-25"])
    ap.add_argument("--from", dest="k_from", type=int, default=5)
    ap.add_argument("--to", dest="k_to", type=int, default=38)
    ap.add_argument("--sim", type=int, default=600, help="simulations per player for the 10+ point chance (default 600)")
    ap.add_argument("--json", help="write the results here")
    ap.add_argument("--modes", default=",".join(MODES), help="strategies to replay, e.g. chase (each team is independent)")
    ap.add_argument("--seed", type=int, default=0, help="0: best starting squad; N: ban 4 random players of it first")
    ap.add_argument("--old", action="store_true", help="the settings before points budgets (for a before/after table)")
    ap.add_argument("--pick", choices=("best", "app"), default="best",
                    help="best: plan with week 1 left free; app: plan the app recommends (Roll, 1, 2 or 3 moves)")
    ap.add_argument("--chips", choices=("none", "simple", "solver"), default="none",
                    help="chip mode: none (original), simple (DGW/BGW rule), solver (projection-driven)")
    ap.add_argument("--chip-plan", default="off",
                    help="FL-157 chip planning (default off): off, horizon, hold, conflict, horizon+conflict, or all")
    ap.add_argument("--hold-fit", choices=("heldout", "2024-25", "2025-26"), default="heldout",
                    help="which season's hold values to use when --chip-plan includes hold (default: heldout)")
    ap.add_argument("--wc-bench-w", type=float, default=optimise.WC_BENCH_W,
                    help="FL-253: bench weight on week+1 during Wildcard squad selection (default: optimise.WC_BENCH_W)")
    ap.add_argument("--switch", action="store_true", help="FL-230 Lever 3b: pre-registered strategy-switching rule")
    ap.add_argument("--balanced-hit-margin", type=float, default=None,
                    help="FL-230 Lever 3c: allow Balanced <=1 hit/GW when 5-GW gain > 4 + M")
    ap.add_argument("--greedy-hindsight", action="store_true",
                    help="FL-230 Part 4 (GREEDY WEEKLY HINDSIGHT DIAGNOSTIC ONLY — not a ceiling): pick best strategy each week using real points")
    ap.add_argument("--field", choices=("proxy", "real-avg"), default="proxy",
                    help="field benchmark: proxy (ownership-weighted) or real-avg (official events[].average_entry_score for GWs < k)")
    ap.add_argument("--cache-dir", default=None, help="directory to cache/load rolling-origin projections")
    ap.add_argument("--params", default="{}", help="JSON of model params for every projection, e.g. "
                    "'{\"cal_slope\": 0.95}' (fplmodel.DEFAULTS keys; planner settings stay in optimise.py)")
    ap.add_argument("--quiet", action="store_true", help="suppress per-GW progress output")
    ap.add_argument("--rival", default=None,
                    help="FL-308: FILE:STRATEGY, a replay JSON whose STRATEGY team is the rival the rivalchase / "
                         "rivalprotect modes play against (its picks_by_gw, per season; run it with --save-picks)")
    ap.add_argument("--save-picks", action="store_true",
                    help="FL-308: add each team's weekly points (real_by_gw) and picks (picks_by_gw) to the JSON")
    ap.add_argument("--plan-gws", type=int, default=H,
                    help="FL-297: plan length in gameweeks (default 5, the live planner's PLAN_GWS)")
    ap.add_argument("--time-cap", type=float, default=REPLAY_TIME_CAP,
                    help=f"FL-296: every solve runs to its 0.1%% gap with this many seconds as a safety cap, so the same "
                         f"seed gives the same answer on a busy machine (default {REPLAY_TIME_CAP:.0f}); 0 keeps each "
                         f"call's own short limit (the old, load-dependent replay)")
    a = ap.parse_args()
    if a.time_cap < 0:
        sys.exit(f"strategy_replay: --time-cap must be 0 or more, got {a.time_cap}")
    optimise.SOLVE_TIME_CAP = a.time_cap or None
    if not 1 <= a.plan_gws <= 8:
        sys.exit(f"strategy_replay: --plan-gws must be 1 to 8, got {a.plan_gws}")
    H = a.plan_gws
    MODEL_PARAMS.update(parse_model_params(a.params))
    if MODEL_PARAMS:
        print("Model params:", MODEL_PARAMS)
    if not os.path.exists(os.path.join(bench.HERE, "raw", "bootstrap.json")):
        sys.exit("strategy_replay: needs raw/bootstrap.json (the scoring rules); save bootstrap-static there first")
    if a.old:
        REPLAY_STRATEGY.clear()
        REPLAY_STRATEGY.update({"balanced": {}, "safe": {"lam": 0.02, "hit_margin": 2.0, "nail_w": 0.5}, "chase": {"lam": -0.03, "haul_w": 10.0}})
        REPLAY_BUDGETS.update({"safe": 1e9, "chase": 1e9})
        optimise.MIN_PROFIT, optimise.EO_WEEKS = -1e9, 2
    rival_all = None
    if a.rival:
        r_path, _, r_mode = a.rival.rpartition(":")
        rival_all = json.load(open(r_path))
    res = {}
    for s in a.seasons:
        rival_picks = None
        if rival_all is not None:
            if s not in rival_all or r_mode not in rival_all[s]:
                sys.exit(f"strategy_replay: --rival {a.rival}: no {r_mode!r} team for {s}")
            rival_picks = {int(g): v for g, v in rival_all[s][r_mode].get("picks_by_gw", {}).items()}
            if not rival_picks:
                sys.exit(f"strategy_replay: --rival {a.rival}: {s} {r_mode} has no picks_by_gw (re-run it with --save-picks)")
        res[s] = summary(replay(
            s, a.k_from, a.k_to, a.sim, tuple(a.modes.split(",")), a.seed, a.pick,
            chips=a.chips, switch=a.switch, balanced_hit_margin=a.balanced_hit_margin,
            greedy_hindsight=a.greedy_hindsight, field_mode=a.field,
            cache_dir=a.cache_dir, quiet=a.quiet,
            chip_plan=a.chip_plan, hold_fit=a.hold_fit, wc_bench_w=a.wc_bench_w, rival_picks=rival_picks,
        ), season=s, save_picks=a.save_picks)
        chip_plan_hdr = f", chip_plan={a.chip_plan}" if parse_chip_plan(a.chip_plan) else ""
        print(f"\n{s}  (GW{a.k_from}-{a.k_to}, chips={a.chips}{chip_plan_hdr}, field={a.field}, seed={a.seed})")
        show_rank = a.k_from == 1 and a.k_to == 38 and s in RANK_ANCHORS
        hdr = f"{'':18s} {'real':>6s} {'gw1-4':>6s} {'proj':>7s} {'field':>7s} {'vs_fld':>8s} {'hits':>5s} {'moves':>6s} {'rolls':>6s} {'viol':>5s}"
        if show_rank:
            hdr += f" {'rank':>8s} {'to10k':>7s}"
        print(hdr)
        for m, r in res[s].items():
            row = (f"{m:18s} {r['real']:6.0f} {r['gw1_4']:6.0f} {r['proj']:7.1f} {r['field']:7.1f} {r['vs_field']:+8.1f} "
                   f"{r['hits']:5d} {r['moves']:6d} {r['rolls']:6d} {r['violations']:5d}")
            if show_rank:
                rk = format_rank(r.get("approx_rank"))
                g10 = f"{r['gap_10k']:+7.0f}" if r.get("gap_10k") is not None else "    n/a"
                row += f" {rk:>8s} {g10}"
            print(row)
            if r["chips"]:
                cstr = ", ".join(
                    f"{c['chip']}@GW{c['gw']}(WC GW score {c['wc_gw_score']:.0f})" if "wc_gw_score" in c
                    else f"{c['chip']}@GW{c['gw']}({c['pts']:+.0f})"
                    for c in r["chips"]
                )
                print(f"  chips: {cstr}")
            if r["mode_counts"]:
                print(f"  modes: {r['mode_counts']}")
    stops = optimise.TIME_STOPS[0]
    print(f"\nSolves stopped by the clock: {stops} (time cap: "
          + (f"{a.time_cap:.0f} s)" if a.time_cap else "each call's own limit)")
          + ("" if stops == 0 else ". These answers can change with machine load: not guaranteed repeatable."))
    if a.json:
        out = dict(res, model_params=MODEL_PARAMS) if MODEL_PARAMS else dict(res)
        out.update(time_stops=stops, time_cap=a.time_cap or None)
        json.dump(out, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
