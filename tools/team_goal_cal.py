#!/usr/bin/env python3
"""FL-238 diagnostic: are team expected goals (mu_f) too high for strong attacks?

Reuses bench.py / fplmodel.py's rolling-origin machinery across 2024/25, 2025/26, and completed
gameweeks of 2026/27 (raw/). Diagnostic only — never modifies live projections or defaults.

Timing & causal scope (see also #276 / tools/strong_att_forward.py):
  - Team ratings (team_ratings()) and attack bands are strictly pre-deadline (finished GWs < k).
  - Direct fixture odds from odds/archive/{2024-25,2025-26}.json and played rows in odds/odds.json
    come from football-data.co.uk E0.csv without capture timestamps. Blended mu_f is therefore
    labelled a retrospective estimate with unverified odds timing in both stdout and JSON outputs.

Pre-registered bands (defined before inspecting outcomes, using pre-deadline rating[tid]["att"]):
  Attack strength (normalised around 1.00 = league mean):
    - Weak:   att < 0.90
    - Mid:    0.90 <= att <= 1.10
    - Strong: att > 1.10
    - Top-4:  top 4 clubs by pre-deadline rating[tid]["att"] at GW k (tie-broken by team id)
  Gameweek window:
    - Early:  GW1–10
    - Later:  GW11–38 (2024/25 & 2025/26, plus 2026/27 from GW11 onward)

Sign convention:
  bias = expected goals (mu_f) - actual non-OG goals
  Positive (+) = overprediction (model expected more goals than scored);
  Negative (-) = underprediction.

Own-goal exclusion & player-goal reconciliation:
  - 2026/27 (raw/fixtures.json): fixture stats `own_goals` (away player OG subtracted from home score;
    home player OG subtracted from away score) and `goals_scored` for reconciliation.
  - 2024/25 & 2025/26 (archive merged_gw.csv): opponent players' `own_goals` in the same fixture ID
    subtracted from team score, deduplicated by (element, fixture). Any own goal whose fixture or
    club cannot be matched is surfaced (and raises ValueError in strict mode) rather than silently
    skipped. Every team-fixture's actual_non_og is reconciled against summed player goals_scored.

Usage:
  python3 tools/team_goal_cal.py
  python3 tools/team_goal_cal.py --json /tmp/fl238.json
"""
import argparse
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

import archive
import bench
import fplmodel
from fplmodel import DEFAULTS, europe_dates, euro_weeks, prepare, team_ratings

ATT_BANDS = (
    ("Weak (<0.90)", lambda r: r["att"] < 0.90),
    ("Mid (0.90-1.10)", lambda r: 0.90 <= r["att"] <= 1.10),
    ("Strong (>1.10)", lambda r: r["att"] > 1.10),
    ("Top-4 att", lambda r: r["is_top4"]),
    ("All teams", lambda r: True),
)

GW_BANDS = (
    ("Early (GW1-10)", lambda r: 1 <= r["gw"] <= 10),
    ("Later (GW11-38)", lambda r: r["gw"] >= 11),
    ("All GWs", lambda r: True),
)

ODDS_TIMING_LABELS = {
    "unverified_retrospective": "retrospective estimate (unverified odds timing)",
    "verified_pre_deadline": "verified pre-deadline snapshot",
    "rating_only_pre_deadline": "rating-only (pre-deadline, no odds)",
}


def own_goals_by_fixture_live(fixtures):
    """Return {(fixture_id, side): og_benefiting_side} from raw/fixtures.json stats.
    In FPL API stats, own_goals['a'] are away players who scored an OG (credited to home score),
    and own_goals['h'] are home players who scored an OG (credited to away score).
    """
    og = defaultdict(int)
    for f in fixtures:
        if not f.get("finished"):
            continue
        fid = f["id"]
        for st in f.get("stats") or []:
            if st.get("identifier") == "own_goals":
                og[(fid, "h")] += sum(int(x.get("value", 0)) for x in st.get("a", []))
                og[(fid, "a")] += sum(int(x.get("value", 0)) for x in st.get("h", []))
    return og


def player_goals_by_fixture_live(fixtures):
    """Return {(fixture_id, side): summed_player_goals} from raw/fixtures.json stats."""
    pg = defaultdict(int)
    for f in fixtures:
        if not f.get("finished"):
            continue
        fid = f["id"]
        for st in f.get("stats") or []:
            if st.get("identifier") == "goals_scored":
                pg[(fid, "h")] += sum(int(x.get("value", 0)) for x in st.get("h", []))
                pg[(fid, "a")] += sum(int(x.get("value", 0)) for x in st.get("a", []))
    return pg


def own_goals_by_fixture_archive(season, boot, fixtures, rows=None, strict=True):
    """Return (og, player_goals, unmatched_og) from archive merged_gw.csv.

    A player on team_a with own_goals > 0 in fixture fid adds to team_h's score (side 'h'),
    and a player on team_h with own_goals > 0 adds to team_a's score (side 'a').
    Rows are deduplicated by (element, fixture) when element is present so duplicated archive rows
    cannot double-count goals or own goals.

    Missing/ambiguous handling: any own_goals > 0 row whose fixture ID is missing from `fixtures`,
    whose team name is absent from `boot['teams']`, or whose team did not play in that fixture is
    recorded in `unmatched_og` and (when strict=True) raises ValueError rather than silently skipping.
    """
    name_to_tid = {t["name"]: t["id"] for t in boot["teams"]}
    fx_by_id = {f["id"]: f for f in fixtures}
    og = defaultdict(int)
    player_goals = defaultdict(int)
    unmatched_og = []
    seen = set()

    src_rows = archive._rows(season, "gws/merged_gw.csv") if rows is None else rows
    for r in src_rows:
        fid = archive._num(r.get("fixture"), int)
        el = r.get("element")
        if el not in (None, ""):
            key = (archive._num(el, int), fid)
            if key in seen:
                continue
            seen.add(key)

        n_og = archive._num(r.get("own_goals"), int)
        n_g = archive._num(r.get("goals_scored"), int)
        if n_og <= 0 and n_g <= 0:
            continue

        f = fx_by_id.get(fid)
        team_name = r.get("team", "")
        tid = name_to_tid.get(team_name)

        if n_og > 0:
            if not f:
                unmatched_og.append({
                    "fixture": fid, "team": team_name, "player": r.get("name", ""),
                    "own_goals": n_og, "reason": "unknown_fixture",
                })
            elif tid is None:
                unmatched_og.append({
                    "fixture": fid, "team": team_name, "player": r.get("name", ""),
                    "own_goals": n_og, "reason": "unknown_team",
                })
            elif tid == f["team_h"]:
                og[(fid, "a")] += n_og
            elif tid == f["team_a"]:
                og[(fid, "h")] += n_og
            else:
                unmatched_og.append({
                    "fixture": fid, "team": team_name, "player": r.get("name", ""),
                    "own_goals": n_og, "reason": "team_not_in_fixture",
                })

        if n_g > 0 and f:
            if tid == f["team_h"]:
                player_goals[(fid, "h")] += n_g
            elif tid == f["team_a"]:
                player_goals[(fid, "a")] += n_g

    if strict and unmatched_og:
        raise ValueError(
            f"Unmatched archive own goals in {season} ({len(unmatched_og)}): {unmatched_og[:5]}"
        )
    return og, player_goals, unmatched_og


def reconcile_player_goals(rows, player_goals, strict=True):
    """Verify actual_non_og == summed player goals_scored for every extracted team-fixture.

    Returns list of mismatch dicts; raises ValueError when strict=True and any mismatch exists.
    """
    mismatches = []
    for r in rows:
        side = "h" if r["home"] else "a"
        pg = player_goals.get((r["fixture_id"], side), 0)
        if r["actual"] != pg:
            mismatches.append({
                "gw": r["gw"],
                "fixture_id": r["fixture_id"],
                "team": r["team"],
                "side": side,
                "raw_goals": r["raw_goals"],
                "og": r["og"],
                "actual_non_og": r["actual"],
                "player_goals": pg,
            })
    if strict and mismatches:
        raise ValueError(
            f"Player-goal reconciliation failed on {len(mismatches)} team-fixture(s): {mismatches[:5]}"
        )
    return mismatches


def load_current_ctx():
    """Load 2026/27 context using exact same inputs as backtest.py / bench.py."""
    raw = os.path.join(REPO, "raw")
    boot = json.load(open(f"{raw}/bootstrap.json"))
    fixtures = json.load(open(f"{raw}/fixtures.json"))
    cur = max(e["id"] for e in boot["events"] if e["finished"])
    live = {g: json.load(open(f"{raw}/live{g}.json")) for g in range(1, cur + 1)}
    priors = json.load(open(os.path.join(REPO, "priors.json")))
    market_path = os.path.join(REPO, "odds", "odds.json")
    market = json.load(open(market_path)) if os.path.exists(market_path) else None
    status_path = os.path.join(REPO, "history", "status.json")
    status_log = json.load(open(status_path)) if os.path.exists(status_path) else None
    ctx = prepare(boot, fixtures, live, priors, market, status_log=status_log)
    ctx["congestion"] = euro_weeks(
        fixtures, europe_dates(os.path.join(REPO, "europe.json"), boot["teams"])
    )
    return ctx, boot, fixtures, cur


def extract_team_fixtures(ctx, gws, og_map, params=None, odds_timing="unverified_retrospective"):
    """Extract one row per (team, fixture) for finished fixtures in `gws`, using strictly pre-GW k
    team ratings and fixture-keyed market odds (when present).
    Counts each team once per fixture, including both fixtures in a double gameweek.

    `odds_timing` declares the provenance of `ctx['market_fx']` when odds are used:
      - 'unverified_retrospective' (default): archive / E0.csv odds without capture timestamps.
      - 'verified_pre_deadline': snapshots verified captured before each GW deadline.
    When no fixture odds are used (odds_used == 0), meta records 'rating_only_pre_deadline'.
    """
    if odds_timing not in ODDS_TIMING_LABELS:
        raise ValueError(f"Unknown odds_timing: {odds_timing!r}")
    P = dict(DEFAULTS, use_flags=False)
    if params:
        P.update(params)
    H = P["home"]
    dw = P.get("direct_w", 0.0)
    rows = []
    odds_used = 0
    odds_total = 0

    for k in gws:
        rating, league = team_ratings(ctx, k, P)
        # Pre-deadline top-4 attacks (strictly known at GW k deadline)
        ranked = sorted(rating.keys(), key=lambda t: (-rating[t]["att"], t))
        top4 = set(ranked[:4])

        for tid, lst in ctx["team_fix"].items():
            for (g, opp, home, f) in lst:
                if g != k or not f.get("finished"):
                    continue
                sh, sa = f.get("team_h_score"), f.get("team_a_score")
                if sh is None or sa is None:
                    continue
                side = "h" if home else "a"
                raw_goals = int(sh if home else sa)
                og_ben = og_map.get((f["id"], side), 0)
                actual_non_og = raw_goals - og_ben
                if actual_non_og < 0:
                    raise ValueError(f"Negative non-OG goals for fixture {f['id']} side {side}: {raw_goals} - {og_ben}")

                mf_rating = league * rating[tid]["att"] * rating[opp]["def"] * (H if home else 1 / H)
                mk = ctx.get("market_fx", {}).get(f["id"]) if dw > 0 else None
                if mk and not P["use_flags"] and g > k + P["hist_odds_ahead"]:
                    mk = None
                odds_total += 1
                if mk:
                    lf = mk[0] if home else mk[1]
                    mu_f = (1 - dw) * mf_rating + dw * lf
                    odds_used += 1
                else:
                    mu_f = mf_rating

                rows.append({
                    "gw": k,
                    "fixture_id": f["id"],
                    "team": tid,
                    "opp": opp,
                    "home": home,
                    "att": rating[tid]["att"],
                    "is_top4": tid in top4,
                    "mu_f": mu_f,
                    "mu_rating": mf_rating,
                    "has_odds": mk is not None,
                    "raw_goals": raw_goals,
                    "og": og_ben,
                    "actual": actual_non_og,
                })
    effective_timing = "rating_only_pre_deadline" if odds_used == 0 else odds_timing
    return rows, {
        "odds_used": odds_used,
        "odds_total": odds_total,
        "odds_timing": effective_timing,
        "odds_timing_label": ODDS_TIMING_LABELS[effective_timing],
    }


def summarise(rows):
    n = len(rows)
    if not n:
        return {"n": 0, "exp": 0.0, "act": 0.0, "bias": 0.0, "pct": 0.0, "exp_mean": 0.0, "act_mean": 0.0, "bias_mean": 0.0}
    exp = sum(r["mu_f"] for r in rows)
    act = sum(r["actual"] for r in rows)
    bias = exp - act
    return {
        "n": n,
        "exp": round(exp, 2),
        "act": act,
        "bias": round(bias, 2),
        "pct": round(100.0 * bias / act, 1) if act else 0.0,
        "exp_mean": round(exp / n, 3),
        "act_mean": round(act / n, 3),
        "bias_mean": round(bias / n, 3),
    }


def run_all():
    out = {}
    # 1. Past seasons via bench._season (exact same rolling-origin context & archive odds)
    for season in ("2024-25", "2025-26"):
        ctx, _ = bench._season(season)
        og_map, pg_map, unmatched_og = own_goals_by_fixture_archive(
            season, ctx["boot"], ctx["fixtures"], strict=True
        )
        finished_gws = sorted({f["event"] for f in ctx["fixtures"] if f.get("finished") and f.get("event")})
        rows, meta = extract_team_fixtures(
            ctx, finished_gws, og_map, odds_timing="unverified_retrospective"
        )
        mismatches = reconcile_player_goals(rows, pg_map, strict=True)
        out[season] = {
            "gws": f"GW{min(finished_gws)}-GW{max(finished_gws)}",
            "n_gws": len(finished_gws),
            "total_og_excluded": sum(r["og"] for r in rows),
            "unmatched_og": unmatched_og,
            "goal_sum_mismatches": mismatches,
            "meta": meta,
            "rows": rows,
        }

    # 2. Current season (2026-27) via raw/
    ctx_now, boot_now, fx_now, cur_gw = load_current_ctx()
    og_now = own_goals_by_fixture_live(fx_now)
    pg_now = player_goals_by_fixture_live(fx_now)
    gws_now = list(range(1, cur_gw + 1))
    rows_now, meta_now = extract_team_fixtures(
        ctx_now, gws_now, og_now, odds_timing="unverified_retrospective"
    )
    mismatches_now = reconcile_player_goals(rows_now, pg_now, strict=True)
    out["2026-27"] = {
        "gws": f"GW1-GW{cur_gw}",
        "n_gws": len(gws_now),
        "total_og_excluded": sum(r["og"] for r in rows_now),
        "unmatched_og": [],
        "goal_sum_mismatches": mismatches_now,
        "meta": meta_now,
        "rows": rows_now,
    }
    return out


def build_json_summary(data):
    """Build the JSON report payload with explicit odds-timing and reconciliation fields."""
    slim = {}
    for season, d in data.items():
        table = {}
        for g_label, g_fn in GW_BANDS:
            g_rows = [r for r in d["rows"] if g_fn(r)]
            if not g_rows:
                continue
            table[g_label] = {a_label: summarise([r for r in g_rows if a_fn(r)]) for a_label, a_fn in ATT_BANDS}
        unmatched = d.get("unmatched_og", [])
        mismatches = d.get("goal_sum_mismatches", [])
        slim[season] = {
            "gws": d["gws"],
            "n_team_fixtures": len(d["rows"]),
            "total_og_excluded": d["total_og_excluded"],
            "unmatched_og_count": len(unmatched),
            "unmatched_og": unmatched,
            "goal_sum_mismatch_count": len(mismatches),
            "goal_sum_mismatches": mismatches,
            "meta": d["meta"],
            "table": table,
        }
    return slim


def print_report(data):
    print("FL-238: Team expected goals (mu_f) vs actual non-OG goals")
    print("Note: team ratings & attack bands are pre-deadline; archive/E0.csv odds carry no capture")
    print("timestamp, so blended mu_f is a retrospective estimate with unverified odds timing.")
    print("Bias = expected (mu_f) - actual non-OG goals  (+ = overprediction, - = underprediction)")
    print()
    for season in ("2024-25", "2025-26", "2026-27"):
        if season not in data:
            continue
        d = data[season]
        m = d["meta"]
        timing_label = m.get("odds_timing_label", ODDS_TIMING_LABELS.get(m.get("odds_timing", ""), "unknown"))
        n_unmatched = len(d.get("unmatched_og", []))
        n_mismatch = len(d.get("goal_sum_mismatches", []))
        print(f"=== {season} ({d['gws']}, {len(d['rows'])} team-fixtures, "
              f"odds={m['odds_used']}/{m['odds_total']} [{timing_label}], "
              f"OG excluded={d['total_og_excluded']}, unmatched OG={n_unmatched}, "
              f"goal-sum mismatches={n_mismatch}) ===")
        print(f"{'GW band':16s} {'Attack band':16s} {'N':>5s} {'Exp/fx':>7s} {'Act/fx':>7s} {'Bias/fx':>8s} {'Exp tot':>8s} {'Act tot':>8s} {'Bias tot':>9s} {'Bias %':>7s}")
        for g_label, g_fn in GW_BANDS:
            g_rows = [r for r in d["rows"] if g_fn(r)]
            if not g_rows:
                continue
            for a_label, a_fn in ATT_BANDS:
                sub = [r for r in g_rows if a_fn(r)]
                s = summarise(sub)
                if not s["n"]:
                    continue
                print(f"{g_label:16s} {a_label:16s} {s['n']:5d} {s['exp_mean']:7.3f} {s['act_mean']:7.3f} "
                      f"{s['bias_mean']:+8.3f} {s['exp']:8.1f} {s['act']:8d} {s['bias']:+9.1f} {s['pct']:+6.1f}%")
            print()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--json", help="write summary JSON here")
    args = ap.parse_args()
    data = run_all()
    print_report(data)
    if args.json:
        slim = build_json_summary(data)
        with open(args.json, "w") as f:
            json.dump(slim, f, indent=2)


if __name__ == "__main__":
    main()
