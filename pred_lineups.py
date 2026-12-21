#!/usr/bin/env python3
"""Pre-deadline predicted lineups from PitchAPI, logged write-once per checkpoint for FL-321 evaluation.

Runs during the hourly Refresh workflow when `PITCHAPI_KEY` is set, and only calls PitchAPI at
`CHECKPOINTS` (24h, 3h, 1h before the next gameweek's FPL deadline), so it uses at most ~11 requests
per checkpoint (~33/GW out of the 15,000/day free allowance).

Writes `history/pred_lineups_gw{N}.json` with a `snapshots` dict keyed by checkpoint ("24", "3", "1",
or "early" if forced). Existing checkpoint keys are NEVER overwritten (strictly write-once so future
evaluation against `xmins v2` has zero hindsight leak). Shadow logging only: nothing in `fplmodel.py`
or live projections reads this file yet.

Missing / late / ambiguous data (never a silent default):
  - `PITCHAPI_KEY` (or `PITCHAPI_API_KEY`) missing: prints why and exits 0 (optional collector, same as
    `odds_players.py`), writing nothing.
  - Outside all checkpoint windows (or current checkpoint already saved, or deadline already passed):
    exits 0 without calling PitchAPI.
  - Daily quota low (`X-Quota-Remaining < MIN_QUOTA_REMAINING`): stops cleanly without writing a partial
    snapshot and exits 1.
  - A fixture whose predicted XI hasn't been published yet (`lineup_type` is None / 0 starters) is still
    recorded with `lineup_type: None, starters: []` so coverage can be measured honestly.
  - A predicted starter who can't be matched to an FPL player on that club is kept with `fpl_id: None`
    and listed in `unmatched_players` rather than guessed or silently dropped.

Usage: python3 pred_lineups.py [--dry-run] [--force]
"""
import argparse
from collections import defaultdict
import datetime as dt
import os
import sys

import pitchapi as pa
import understat as us

HERE = os.path.dirname(os.path.abspath(__file__))
HIST = os.path.join(HERE, "history")
CHECKPOINTS = [24, 3, 1]   # hours before FPL deadline; largest first


def pick_checkpoint(hours_left, existing_keys, force=False):
    """Return the checkpoint label ("24", "3", "1") due now, or None if no fetch is needed.

    Only fires strictly before the deadline (`0 < hours_left <= cp`). Picks the tightest (smallest)
    checkpoint whose window we are inside; skips if that checkpoint key is already saved.
    """
    if hours_left <= 0:
        return None
    due = [cp for cp in sorted(CHECKPOINTS) if hours_left <= cp]
    if not due:
        return "early" if (force and "early" not in existing_keys) else None
    label = str(due[0])
    return None if label in existing_keys else label


def load_pa_to_fpl(path=None):
    """Return {pa_id: fpl_id} from understat/fpl_players.json when built by PitchAPI."""
    path = path or os.path.join(HERE, "understat", "fpl_players.json")
    doc = us.load_json(path, {})
    if (doc.get("meta") or {}).get("source") != "pitchapi":
        return {}
    out = {}
    for fid_s, rec in (doc.get("players") or {}).items():
        if rec.get("pa_id"):
            out[str(rec["pa_id"])] = int(fid_s)
    return out


def match_starter(starter, club_fpl_id, pa_to_fpl, by_team):
    """Map one PitchAPI starter dict to an FPL element id, or None if ambiguous/unmatched."""
    raw_pid = starter.get("player_id") or (starter.get("player") or {}).get("id")
    name = starter.get("name") or (starter.get("player") or {}).get("name") or ""
    if raw_pid and str(raw_pid) in pa_to_fpl:
        return pa_to_fpl[str(raw_pid)], "pa_id"
    cands = by_team.get(club_fpl_id) or []
    if not cands or not name:
        return None, "no_candidates"
    probe = {"player_name": name, "time": "900"}
    scored = sorted(((us.score(probe, e), e["id"]) for e in cands), reverse=True)
    if scored[0][0] < 0.72:
        return None, f"below_cutoff ({scored[0][0]:.2f})"
    if len(scored) > 1 and scored[0][0] - scored[1][0] < 0.02:
        return None, f"ambiguous ({scored[0][0]:.2f} vs {scored[1][0]:.2f})"
    return scored[0][1], "name"


def build_snapshot(gw, deadline_iso, now_utc, gw_fixtures, pa_matches, fetch_lineup, pa_to_fpl, boot):
    """Fetch and assemble one pre-deadline snapshot dict for all fixtures in `gw`."""
    team_lookup = pa.fpl_team_lookup(boot)
    by_team = defaultdict(list)
    for e in boot.get("elements") or []:
        by_team[e["team"]].append(e)

    # Index PitchAPI upcoming matches by (home_fpl_id, away_fpl_id)
    pa_by_pair = {}
    for m in pa_matches or []:
        hf, _ = pa.resolve_team((m.get("home_team") or {}).get("name"), team_lookup)
        af, _ = pa.resolve_team((m.get("away_team") or {}).get("name"), team_lookup)
        if hf and af:
            pa_by_pair[(hf, af)] = m

    fixtures_out = {}
    unmatched = []
    missing_matches = []
    with_predicted = 0

    for fx in gw_fixtures:
        pair = (fx["team_h"], fx["team_a"])
        pm = pa_by_pair.get(pair)
        if not pm:
            missing_matches.append({"fpl_fixture": fx["id"], "team_h": fx["team_h"], "team_a": fx["team_a"]})
            continue
        lu = fetch_lineup(pm["id"])
        if lu is None:
            missing_matches.append({"fpl_fixture": fx["id"], "pa_match": pm["id"], "error": "lineups fetch failed"})
            continue
        sides = {}
        any_pred = False
        for side, club_fid in (("home", fx["team_h"]), ("away", fx["team_a"])):
            s = lu.get(side) or {}
            starters_out = []
            for st in s.get("starters") or []:
                raw_pid = st.get("player_id") or (st.get("player") or {}).get("id")
                nm = st.get("name") or (st.get("player") or {}).get("name") or ""
                fid, method = match_starter(st, club_fid, pa_to_fpl, by_team)
                if fid is None:
                    unmatched.append({"pa_id": raw_pid, "name": nm, "team": club_fid, "reason": method})
                starters_out.append({"fpl_id": fid, "pa_id": raw_pid, "name": nm})
            if starters_out:
                any_pred = True
            sides[side] = {
                "confirmed": bool(s.get("confirmed")),
                "lineup_type": s.get("lineup_type"),
                "formation": s.get("formation") or "",
                "starters": starters_out,
            }
        if any_pred:
            with_predicted += 1
        fixtures_out[str(fx["id"])] = {
            "pa_match_id": pm["id"],
            "kickoff_utc": pm.get("time_utc") or fx.get("kickoff_time"),
            "team_h": fx["team_h"],
            "team_a": fx["team_a"],
            "home": sides["home"],
            "away": sides["away"],
        }

    deadline_dt = dt.datetime.fromisoformat(deadline_iso.replace("Z", "+00:00"))
    return {
        "captured_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "hours_to_deadline": round((deadline_dt - now_utc).total_seconds() / 3600.0, 2),
        "fixtures_total": len(gw_fixtures),
        "fixtures_fetched": len(fixtures_out),
        "fixtures_with_lineups": with_predicted,
        "unmatched_count": len(unmatched),
        "unmatched_players": unmatched,
        "missing_matches": missing_matches,
        "fixtures": fixtures_out,
    }


def parse_args(argv):
    ap = argparse.ArgumentParser(description="Log PitchAPI pre-deadline predicted lineups (FL-321)")
    ap.add_argument("--dry-run", action="store_true", help="fetch and print summary, write nothing")
    ap.add_argument("--force", action="store_true", help="fetch even outside 24/3/1h checkpoints (saves as 'early')")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv if argv is not None else [])
    api_key = (os.environ.get("PITCHAPI_KEY") or os.environ.get("PITCHAPI_API_KEY") or "").strip()
    if not api_key:
        print("pred_lineups: PITCHAPI_KEY not set; skipping")
        return 0

    boot = us.fpl("/bootstrap-static/")
    fixtures = us.fpl("/fixtures/")
    now_utc = dt.datetime.now(dt.timezone.utc)

    nxt = next((e for e in boot["events"] if e.get("is_next")), None)
    if not nxt or not nxt.get("deadline_time"):
        print("pred_lineups: no upcoming gameweek; skipping")
        return 0
    gw = int(nxt["id"])
    deadline_iso = nxt["deadline_time"]
    deadline_dt = dt.datetime.fromisoformat(deadline_iso.replace("Z", "+00:00"))
    hours_left = (deadline_dt - now_utc).total_seconds() / 3600.0

    hist_path = os.path.join(HIST, f"pred_lineups_gw{gw}.json")
    doc = us.load_json(hist_path, {"gw": gw, "deadline": deadline_iso, "source": "pitchapi", "snapshots": {}})
    existing = set((doc.get("snapshots") or {}).keys())

    cp = pick_checkpoint(hours_left, existing, force=args.force)
    if not cp:
        print(f"pred_lineups: GW{gw} ({hours_left:.1f}h to deadline), existing={sorted(existing)}; nothing due")
        return 0

    season = min(e["deadline_time"] for e in boot["events"])[:4]
    pa_season = f"{season}/{int(season) + 1}"
    client = pa.PitchAPIClient(api_key)
    league_id = pa.find_pl_league_id(client)
    if not league_id:
        print(f"pred_lineups: PitchAPI leagues lookup failed ({client.last_error})")
        return 1
    ms_data = client.get(f"/v1/leagues/{league_id}/matches?season={pa_season}&status=upcoming")
    if ms_data is None:
        print(f"pred_lineups: PitchAPI upcoming matches lookup failed ({client.last_error})")
        return 1
    pa_matches = ms_data.get("matches", ms_data) if isinstance(ms_data, dict) else ms_data
    gw_fixtures = [f for f in fixtures if f.get("event") == gw and not f.get("finished")]

    def fetch_lineup(mid):
        if client.quota_low():
            return None
        return client.get(f"/v1/matches/{mid}/lineups")

    snap = build_snapshot(gw, deadline_iso, now_utc, gw_fixtures, pa_matches, fetch_lineup, load_pa_to_fpl(), boot)
    if client.quota_low():
        print(f"pred_lineups: PitchAPI daily quota low ({client.quota_remaining} remaining); snapshot not written")
        return 1

    snap["quota_remaining"] = client.quota_remaining
    doc.setdefault("snapshots", {})[cp] = snap
    doc["built"] = snap["captured_at"]
    doc["latest_checkpoint"] = cp
    if not args.dry_run:
        os.makedirs(HIST, exist_ok=True)
        us.save_json(hist_path, doc)
    print(f"pred_lineups: GW{gw} checkpoint={cp} ({snap['hours_to_deadline']}h to deadline): "
          f"{snap['fixtures_with_lineups']}/{snap['fixtures_total']} fixtures with lineups, "
          f"{snap['unmatched_count']} unmatched{' [dry-run]' if args.dry_run else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
