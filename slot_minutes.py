#!/usr/bin/env python3
"""Collect Premier League formations and minute share by pitch slot from API-Football v3.

Needs the API_FOOTBALL_KEY environment variable (free tier: 100 requests/day). Without it the
script does nothing and exits 0 so the site build can continue with the last committed sample
(or surface "Not collected" in Data health and on the Team tab).

Caching: finished matches are saved in slot_minutes/matches.json keyed by API-Football fixture ID.
Each refresh fetches the finished fixture list (1 request) and only downloads new fixtures in
batches of 20 (about 1-2 requests per gameweek once backfilled).

Writes slot_minutes/summary.json with per-club formation splits, paired-slot minute shares (using
API-Football's grid coordinates), red-card handling, and out-of-position tactical subs kept
separate from pitch slots.

Missing / late / ambiguous data:
  - API_FOOTBALL_KEY unset: exits 0 without touching existing files; build.py marks the source
    as "Not collected".
  - API error or quota exhausted: preserves existing cached matches and summary teams, recording
    the error timestamp and message in summary.json["meta"]["error"].
  - Unmatched player name (e.g. youth debutant not yet in FPL): kept in the slot breakdown with
    id=None and counted in meta.unmatched_players rather than silently dropped.
  - Missing lineup or grid coordinate on a fixture: fixture or player is skipped and counted in
    meta.skipped_matches rather than guessing a slot.

Usage: python3 slot_minutes.py [SEASON_START_YEAR]
"""
from collections import Counter, defaultdict
import datetime as dt
import json
import os
import sys
import tempfile
import unicodedata
import urllib.error
import urllib.request
from urllib.parse import urlencode

HERE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.join(HERE, "slot_minutes")
MATCHES_PATH = os.path.join(OUTDIR, "matches.json")
SUMMARY_PATH = os.path.join(OUTDIR, "summary.json")

API_BASE = "https://v3.football.api-sports.io"
LEAGUE_ID = 39          # Premier League
MIN_REMAINING = 5       # never burn the last few daily requests

# API-Football team names that differ from FPL's full names after normalising
TEAM_ALIASES = {
    "afc bournemouth": "bournemouth",
    "brighton and hove albion": "brighton",
    "brighton hove albion": "brighton",
    "coventry city": "coventry",
    "hull city": "hull",
    "ipswich town": "ipswich",
    "leeds united": "leeds",
    "leicester city": "leicester",
    "luton town": "luton",
    "manchester city": "man city",
    "manchester united": "man utd",
    "newcastle united": "newcastle",
    "nottingham forest": "nott'm forest",
    "sheffield united": "sheffield utd",
    "tottenham hotspur": "spurs",
    "tottenham": "spurs",
    "west ham united": "west ham",
    "wolverhampton wanderers": "wolves",
    "wolverhampton": "wolves",
}

TRANSLIT = str.maketrans({
    "ø": "o", "Ø": "O", "ß": "ss", "ı": "i", "æ": "ae", "Æ": "AE",
    "đ": "d", "Đ": "D", "ł": "l", "Ł": "L", "þ": "th", "ð": "d", "œ": "oe",
})


def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").translate(TRANSLIT)).encode("ascii", "ignore").decode().lower()
    return " ".join(s.replace("-", " ").replace(".", " ").replace("'", "").split())


def team_key(name):
    n = norm(name)
    return norm(TEAM_ALIASES.get(n, n))


def save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(obj, f, separators=(",", ":"))
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def fpl_bootstrap():
    req = urllib.request.Request(
        "https://fantasy.premierleague.com/api/bootstrap-static/",
        headers={"User-Agent": "Mozilla/5.0 fpl-lab"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def api_get(endpoint, params, api_key):
    url = f"{API_BASE}/{endpoint}?{urlencode(params)}"
    req = urllib.request.Request(url, headers={"x-apisports-key": api_key, "User-Agent": "fpl-lab"})
    with urllib.request.urlopen(req, timeout=30) as r:
        left_hdr = r.headers.get("x-ratelimit-requests-remaining")
        left = int(float(left_hdr)) if left_hdr is not None else None
        payload = json.load(r)
    errs = payload.get("errors")
    if errs:
        msg = "; ".join(f"{k}: {v}" for k, v in errs.items()) if isinstance(errs, dict) else str(errs)
        raise RuntimeError(f"API-Football error: {msg}")
    return payload.get("response") or [], left


def match_player_id(name, squad):
    """Map an API-Football player name to an FPL element id within the club's squad, or None."""
    d = norm(name)
    toks = d.split()
    if not toks:
        return None
    for key in ("full", "web"):
        hit = [
            e["id"] for e in squad
            if (norm(f"{e.get('first_name', '')} {e.get('second_name', '')}") if key == "full" else norm(e.get("web_name", ""))) == d
        ]
        if len(hit) == 1:
            return hit[0]
    # Handle initials like "B. Saka" or "M. Odegaard" and surname matches within the same club
    surname = toks[-1]
    first_init = toks[0][0] if len(toks) > 1 and toks[0] else ""
    scored = []
    for e in squad:
        fn = norm(e.get("first_name", ""))
        sn = norm(e.get("second_name", ""))
        wn = norm(e.get("web_name", ""))
        sn_toks = sn.split()
        wn_toks = wn.split()
        if surname in sn_toks or surname in wn_toks or surname == wn:
            score = 2 if (sn == surname or wn == surname) else 1
            if first_init and fn.startswith(first_init):
                score += 2
            elif len(toks) > 1 and toks[0] in fn.split():
                score += 3
            scored.append((score, e["id"]))
    if not scored:
        return None
    scored.sort(reverse=True)
    if len(scored) == 1 or scored[0][0] > scored[1][0]:
        return scored[0][1]
    return None


def slot_label(row, col, row_size, pos, max_row):
    """Derive a readable tactical label (GK, RB, RCB, LCB, LB, CM, RW, ST...) from grid position.

    API-Football orders columns 1..N across each line (1 = right flank / bottom of pitch diagram,
    N = left flank, matching standard tactical right-to-left numbering).
    """
    if pos == "G" or row == 1:
        return "GK"
    if row == 2 and pos == "D":
        if row_size == 3:
            return {1: "RCB", 2: "CB", 3: "LCB"}.get(col, f"CB{col}")
        if row_size == 4:
            return {1: "RB", 2: "RCB", 3: "LCB", 4: "LB"}.get(col, f"D{col}")
        if row_size == 5:
            return {1: "RWB", 2: "RCB", 3: "CB", 4: "LCB", 5: "LWB"}.get(col, f"D{col}")
        return f"D{col}"
    if row == max_row or pos == "F":
        if row_size == 1:
            return "ST"
        if row_size == 2:
            return {1: "RST", 2: "LST"}.get(col, f"ST{col}")
        if row_size == 3:
            return {1: "RW", 2: "ST", 3: "LW"}.get(col, f"F{col}")
        return f"F{col}"
    # Midfield / attacking midfield lines
    is_am = max_row >= 4 and row == max_row - 1
    is_dm = max_row >= 4 and row == 3
    if row_size == 1:
        return "CAM" if is_am else ("CDM" if is_dm else "CM")
    if row_size == 2:
        if is_am:
            return {1: "RAM", 2: "LAM"}.get(col, f"AM{col}")
        if is_dm:
            return {1: "RDM", 2: "LDM"}.get(col, f"DM{col}")
        return {1: "RCM", 2: "LCM"}.get(col, f"CM{col}")
    if row_size == 3:
        if is_am:
            return {1: "RW", 2: "CAM", 3: "LW"}.get(col, f"AM{col}")
        return {1: "RCM", 2: "CM", 3: "LCM"}.get(col, f"CM{col}")
    if row_size == 4:
        return {1: "RM", 2: "RCM", 3: "LCM", 4: "LM"}.get(col, f"M{col}")
    if row_size == 5:
        return {1: "RWB", 2: "RCM", 3: "CM", 4: "LCM", 5: "LWB"}.get(col, f"M{col}")
    return f"M{col}"


def parse_grid(grid_str):
    if not grid_str or ":" not in str(grid_str):
        return None
    parts = str(grid_str).split(":", 1)
    try:
        return int(parts[0]), int(parts[1])
    except ValueError:
        return None


def build_slot_minutes(matches, fpl_teams, fpl_players):
    """Aggregate minute share by pitch slot for every Premier League club.

    Pure function (no network or disk I/O) so it can be unit-tested directly.
    Returns (teams_summary_dict, stats_dict).
    """
    team_name_to_id = {}
    for t in fpl_teams:
        tid = int(t["id"])
        team_name_to_id[team_key(t["name"])] = tid
        if t.get("short_name"):
            team_name_to_id[norm(t["short_name"])] = tid

    squad_by_team = defaultdict(list)
    for p in fpl_players:
        squad_by_team[int(p["team"])].append(p)

    # Pass 1: learn each player's natural position group (G, D, M, F) per club
    # Keyed by (fpl_tid, api_player_id)
    player_pos_counts = defaultdict(Counter)
    player_names = {}
    skipped_matches = 0

    for m in matches:
        lineups = m.get("lineups") or []
        if not lineups:
            skipped_matches += 1
            continue
        for lineup in lineups:
            tname = (lineup.get("team") or {}).get("name") or ""
            fpl_tid = team_name_to_id.get(team_key(tname))
            if fpl_tid is None:
                continue
            for entry in (lineup.get("startXI") or []) + (lineup.get("substitutes") or []):
                p = entry.get("player") or {}
                pid = p.get("id")
                if pid is None:
                    continue
                if p.get("name"):
                    player_names[(fpl_tid, pid)] = p["name"]
                if p.get("pos"):
                    player_pos_counts[(fpl_tid, pid)][p["pos"]] += 1

    natural_pos = {
        key: counts.most_common(1)[0][0]
        for key, counts in player_pos_counts.items()
    }

    # Pass 2: accumulate slot minutes, formation totals, and tactical subs per club
    # club_forms[fpl_tid][formation] -> {"matches": int, "mins": int, "slots": {grid: Counter(api_pid->mins)},
    #                                    "slot_meta": {grid: (row, col, pos, row_size, max_row)},
    #                                    "tactical": Counter((api_pid, pos) -> mins)}
    club_forms = defaultdict(lambda: defaultdict(lambda: {
        "matches": 0,
        "mins": 0,
        "slots": defaultdict(Counter),
        "slot_meta": {},
        "tactical": Counter(),
    }))
    club_matches = Counter()

    for m in matches:
        lineups = m.get("lineups") or []
        if not lineups:
            continue
        match_len = ((m.get("fixture") or {}).get("status") or {}).get("elapsed") or 90
        match_len = max(1, int(match_len))
        events = m.get("events") or []

        for lineup in lineups:
            api_team = lineup.get("team") or {}
            api_tid = api_team.get("id")
            fpl_tid = team_name_to_id.get(team_key(api_team.get("name") or ""))
            formation = (lineup.get("formation") or "").strip()
            if fpl_tid is None or not formation:
                continue

            starters = lineup.get("startXI") or []
            parsed_starters = []
            for entry in starters:
                p = entry.get("player") or {}
                rc = parse_grid(p.get("grid"))
                if p.get("id") is None or rc is None:
                    continue
                parsed_starters.append((p["id"], p.get("name") or "", p.get("pos") or "", rc[0], rc[1]))
            if not parsed_starters:
                continue

            row_counts = Counter(r for _, _, _, r, _ in parsed_starters)
            max_row = max(row_counts)

            frec = club_forms[fpl_tid][formation]
            frec["matches"] += 1
            frec["mins"] += match_len
            club_matches[fpl_tid] += 1

            on_pitch = {}
            for pid, pname, ppos, r, c in parsed_starters:
                grid = f"{r}:{c}"
                if pname:
                    player_names[(fpl_tid, pid)] = pname
                frec["slot_meta"][grid] = (r, c, ppos, row_counts[r], max_row)
                on_pitch[pid] = {
                    "grid": grid,
                    "pos": ppos or natural_pos.get((fpl_tid, pid), "M"),
                    "on_min": 0,
                    "tactical": False,
                }

            # Filter team events for substitutions and red cards (straight red or second yellow)
            key_events = []
            for e in events:
                if (e.get("team") or {}).get("id") != api_tid:
                    continue
                ev_type = (e.get("type") or "").lower()
                ev_detail = (e.get("detail") or "").lower()
                is_sub = ev_type == "subst"
                is_red = ev_type == "card" and ("red" in ev_detail or "second yellow" in ev_detail)
                if is_sub or is_red:
                    key_events.append((is_sub, e))

            key_events.sort(key=lambda item: (
                (item[1].get("time") or {}).get("elapsed") or 90,
                (item[1].get("time") or {}).get("extra") or 0,
            ))

            for is_sub, ev in key_events:
                minute = min(max(0, int((ev.get("time") or {}).get("elapsed") or 90)), match_len)
                out_p = ev.get("player") or {}
                out_id = out_p.get("id")
                if out_id not in on_pitch:
                    continue
                outgoing = on_pitch.pop(out_id)
                played = max(0, minute - outgoing["on_min"])
                if played > 0:
                    if outgoing["tactical"]:
                        frec["tactical"][(out_id, outgoing["pos"])] += played
                    else:
                        frec["slots"][outgoing["grid"]][out_id] += played

                if is_sub:
                    in_p = ev.get("assist") or {}
                    in_id = in_p.get("id")
                    if in_id is None:
                        continue
                    if in_p.get("name"):
                        player_names[(fpl_tid, in_id)] = in_p["name"]
                    in_nat_pos = natural_pos.get((fpl_tid, in_id), outgoing["pos"])
                    is_tactical = bool(in_nat_pos and outgoing["pos"] and in_nat_pos != outgoing["pos"])
                    on_pitch[in_id] = {
                        "grid": outgoing["grid"],
                        "pos": in_nat_pos,
                        "on_min": minute,
                        "tactical": is_tactical or outgoing["tactical"],
                    }

            # Credit remaining minutes to players still on pitch at full time
            for pid, info in on_pitch.items():
                played = max(0, match_len - info["on_min"])
                if played > 0:
                    if info["tactical"]:
                        frec["tactical"][(pid, info["pos"])] += played
                    else:
                        frec["slots"][info["grid"]][pid] += played

    # Pass 3: format output and match API-Football players to FPL element IDs
    teams_out = {}
    unmatched = set()
    id_cache = {}

    def resolve_fpl_id(fpl_tid, api_pid):
        key = (fpl_tid, api_pid)
        if key not in id_cache:
            pname = player_names.get(key, "")
            fid = match_player_id(pname, squad_by_team.get(fpl_tid, []))
            id_cache[key] = fid
            if fid is None and pname:
                unmatched.add((fpl_tid, pname))
        return id_cache[key]

    fpl_name_by_id = {int(p["id"]): p.get("web_name") or "" for p in fpl_players}

    for fpl_tid, forms in sorted(club_forms.items()):
        total_mins = sum(f["mins"] for f in forms.values())
        if total_mins <= 0:
            continue
        forms_list = []
        for fname, frec in sorted(forms.items(), key=lambda kv: (-kv[1]["mins"], kv[0])):
            slots_list = []
            for grid, pcounts in sorted(
                frec["slots"].items(),
                key=lambda kv: (frec["slot_meta"][kv[0]][0], frec["slot_meta"][kv[0]][1]),
            ):
                r, c, pos, row_size, max_row = frec["slot_meta"][grid]
                slot_total = sum(pcounts.values())
                if slot_total <= 0:
                    continue
                plist = []
                for api_pid, mins in sorted(pcounts.items(), key=lambda kv: (-kv[1], player_names.get((fpl_tid, kv[0]), ""))):
                    fid = resolve_fpl_id(fpl_tid, api_pid)
                    disp = fpl_name_by_id.get(fid) or player_names.get((fpl_tid, api_pid), "Unknown")
                    plist.append({
                        "id": fid,
                        "name": disp,
                        "mins": int(mins),
                        "share_pct": round(mins / slot_total * 100.0, 1),
                    })
                slots_list.append({
                    "grid": grid,
                    "row": r,
                    "col": c,
                    "pos": pos,
                    "label": slot_label(r, c, row_size, pos, max_row),
                    "total_mins": int(slot_total),
                    "players": plist,
                })

            tac_list = []
            for (api_pid, pos), mins in sorted(frec["tactical"].items(), key=lambda kv: (-kv[1], player_names.get((fpl_tid, kv[0][0]), ""))):
                fid = resolve_fpl_id(fpl_tid, api_pid)
                disp = fpl_name_by_id.get(fid) or player_names.get((fpl_tid, api_pid), "Unknown")
                tac_list.append({
                    "id": fid,
                    "name": disp,
                    "pos": pos,
                    "mins": int(mins),
                })

            forms_list.append({
                "name": fname,
                "matches": int(frec["matches"]),
                "mins": int(frec["mins"]),
                "share_pct": round(frec["mins"] / total_mins * 100.0, 1),
                "slots": slots_list,
                "tactical_subs": tac_list,
            })

        teams_out[str(fpl_tid)] = {
            "matches": int(club_matches[fpl_tid]),
            "total_mins": int(total_mins),
            "formations": forms_list,
        }

    stats = {
        "matches": len(matches) - skipped_matches,
        "skipped_matches": skipped_matches,
        "teams": len(teams_out),
        "unmatched_players": len(unmatched),
    }
    return teams_out, stats


def main():
    api_key = (os.environ.get("API_FOOTBALL_KEY") or "").strip()
    if not api_key:
        print("slot_minutes: API_FOOTBALL_KEY not set — skipping")
        return 0

    boot = fpl_bootstrap()
    if len(sys.argv) > 1:
        season = int(sys.argv[1])
    else:
        first_dl = (boot.get("events") or [{}])[0].get("deadline_time") or ""
        season = int(first_dl[:4]) if first_dl[:4].isdigit() else dt.datetime.now(dt.timezone.utc).year

    cached = {}
    if os.path.exists(MATCHES_PATH):
        try:
            raw = json.load(open(MATCHES_PATH))
            if raw.get("season") == season and isinstance(raw.get("matches"), dict):
                cached = raw["matches"]
        except (OSError, ValueError):
            cached = {}

    now_iso = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    prev_summary = {}
    if os.path.exists(SUMMARY_PATH):
        try:
            prev_summary = json.load(open(SUMMARY_PATH))
        except (OSError, ValueError):
            prev_summary = {}

    requests_left = None
    try:
        fixtures, requests_left = api_get(
            "fixtures",
            {"league": LEAGUE_ID, "season": season, "status": "FT"},
            api_key,
        )
        missing_ids = [
            str(f["fixture"]["id"])
            for f in fixtures
            if str(f["fixture"]["id"]) not in cached
        ]
        fetched = 0
        for i in range(0, len(missing_ids), 20):
            if requests_left is not None and requests_left <= MIN_REMAINING:
                print(f"slot_minutes: stopping early with {requests_left} API requests left")
                break
            batch = "-".join(missing_ids[i:i + 20])
            details, requests_left = api_get("fixtures", {"ids": batch}, api_key)
            for match in details:
                fid = str((match.get("fixture") or {}).get("id") or "")
                if fid:
                    cached[fid] = match
                    fetched += 1
        if fetched:
            save_json(MATCHES_PATH, {"season": season, "matches": cached})
            print(f"slot_minutes: fetched {fetched} new fixtures ({len(cached)} cached, {requests_left} reqs left)")
    except (OSError, urllib.error.URLError, RuntimeError, ValueError) as exc:
        print(f"slot_minutes: fetch failed: {exc}")
        meta = dict(prev_summary.get("meta") or {})
        meta["error"] = {"at": now_iso, "message": str(exc)[:240]}
        save_json(SUMMARY_PATH, {"meta": meta, "teams": prev_summary.get("teams") or {}})
        return 1

    teams_out, stats = build_slot_minutes(list(cached.values()), boot.get("teams") or [], boot.get("elements") or [])
    summary = {
        "meta": {
            "built": now_iso,
            "season": season,
            "matches": stats["matches"],
            "skipped_matches": stats["skipped_matches"],
            "teams": stats["teams"],
            "unmatched_players": stats["unmatched_players"],
            "requests_left": requests_left,
        },
        "teams": teams_out,
    }
    save_json(SUMMARY_PATH, summary)
    print(f"slot_minutes: wrote {stats['teams']} teams from {stats['matches']} matches ({stats['unmatched_players']} unmatched)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
