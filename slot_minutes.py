#!/usr/bin/env python3
"""Collect Premier League formations and minute share by pitch slot from ESPN's free public soccer API.

No API key or paid plan required. Uses ESPN's public Premier League endpoints
(site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard and /summary?event=...).

Caching: compact finished-match lineup and event records are cached in slot_minutes/matches.json
keyed by ESPN event ID, along with fully completed matchday dates. After the initial backfill,
each refresh only checks recent or incomplete matchdays (typically 1-2 requests).

Writes slot_minutes/summary.json with per-club formation splits, paired-slot minute shares
(CD-R vs CD-L, CM-R vs CM-L, AM-R vs AM-L, etc.), red-card handling, and out-of-position
tactical subs kept separate from pitch slots.

Missing / late / ambiguous data:
  - ESPN unreachable or request fails: preserves existing cached matches and summary teams,
    recording the error timestamp and message in summary.json["meta"]["error"].
  - Unmatched player name (e.g. youth debutant not yet in FPL): kept in the slot breakdown with
    id=None and counted in meta.unmatched_players rather than silently dropped.
  - Missing lineup or formation on a finished match: match is skipped and counted in
    meta.skipped_matches rather than guessing a formation.
  - Match dates (for the Last 5 window): taken from ESPN's scoreboard (kickoff date, home/away), then joined
    to FPL's fixture list for the gameweek. A match ESPN has not dated gets FPL's kickoff only when exactly one
    finished FPL fixture fits that pairing (date_src "fpl"); otherwise it stays undated, is counted in
    meta.undated_matches, and every club with an undated match gets last5 = None plus last5_missing (the
    Team tab says so) instead of a Last 5 built from the wrong matches.
  - ESPN unreachable: the summary is still rebuilt from the cached matches (same data, current code) and the
    error is kept in meta.error.
  - Team match stats (Tactical Engine T-06b, slot_minutes/team_stats.json: possession, passes, crosses, long balls,
    tackles... as ESPN's boxscore names them): taken from the same summary request as the lineups. Matches cached
    before stats were kept are re-fetched STATS_REFETCH_PER_RUN per run. A summary with no boxscore stores
    stats = None for that side (counted in meta.no_team_stats, never zeros); a match still waiting for its re-fetch
    is left out of team_stats.json and counted in meta.stats_pending.

Usage: python3 slot_minutes.py [SEASON_START_YEAR]
"""
from collections import Counter, defaultdict
import datetime as dt
import json
import os
import re
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.join(HERE, "slot_minutes")
MATCHES_PATH = os.path.join(OUTDIR, "matches.json")
SUMMARY_PATH = os.path.join(OUTDIR, "summary.json")

ESPN_BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/128.0 Safari/537.36 fpl-lab"

# ESPN team names that differ from FPL's full names after normalising
TEAM_ALIASES = {
    "afc bournemouth": "bournemouth",
    "brighton & hove albion": "brighton",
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

# ESPN position.abbreviation -> (row, col, pos_group, clean_label)
# Rows go 1 (GK, top of pitch) -> 5 (ST, bottom of pitch).
# Columns are sorted descending in team.js so higher col = left flank, lower col = right flank.
# Central paired roles keep distinct columns so each slot is tracked separately, but use clean
# non-directional labels (CB, DM, CM, AM, ST) instead of LCB/RCB or LCM/RCM.
ESPN_POS_MAP = {
    "G": (1, 3, "G", "GK"),
    "GK": (1, 3, "G", "GK"),
    # Defence (row 2)
    "RB": (2, 1, "D", "RB"),
    "RWB": (2, 1, "D", "RWB"),
    "CD-R": (2, 2, "D", "CB"),
    "RCB": (2, 2, "D", "CB"),
    "CD": (2, 3, "D", "CB"),
    "CB": (2, 3, "D", "CB"),
    "D": (2, 3, "D", "CB"),
    "CD-L": (2, 4, "D", "CB"),
    "LCB": (2, 4, "D", "CB"),
    "LB": (2, 5, "D", "LB"),
    "LWB": (2, 5, "D", "LWB"),
    # Midfield (row 3)
    "RM": (3, 1, "M", "RM"),
    "DM-R": (3, 2, "M", "DM"),
    "CM-R": (3, 2, "M", "CM"),
    "RCM": (3, 2, "M", "CM"),
    "DM": (3, 3, "M", "DM"),
    "CDM": (3, 3, "M", "DM"),
    "CM": (3, 3, "M", "CM"),
    "M": (3, 3, "M", "CM"),
    "DM-L": (3, 4, "M", "DM"),
    "CM-L": (3, 4, "M", "CM"),
    "LCM": (3, 4, "M", "CM"),
    "LM": (3, 5, "M", "LM"),
    # Attacking midfield / wingers (row 4)
    "AM-R": (4, 1, "M", "RW"),
    "RW": (4, 1, "M", "RW"),
    "CF-R": (4, 2, "M", "AM"),
    "AM": (4, 3, "M", "AM"),
    "CAM": (4, 3, "M", "AM"),
    "CF-L": (4, 4, "M", "AM"),
    "AM-L": (4, 5, "M", "LW"),
    "LW": (4, 5, "M", "LW"),
    # Forwards (row 5)
    "RF": (5, 1, "F", "RW"),
    "F-R": (5, 2, "F", "ST"),
    "ST-R": (5, 2, "F", "ST"),
    "F": (5, 3, "F", "ST"),
    "CF": (5, 3, "F", "ST"),
    "ST": (5, 3, "F", "ST"),
    "F-L": (5, 4, "F", "ST"),
    "ST-L": (5, 4, "F", "ST"),
    "LF": (5, 5, "F", "LW"),
}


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


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fpl_bootstrap():
    return get_json("https://fantasy.premierleague.com/api/bootstrap-static/")


def parse_clock(clock_str):
    """Parse ESPN clock string like \"66'\" or \"45'+2'\" -> (minute, extra)."""
    s = str(clock_str or "")
    m = re.match(r"(\d+)(?:'?\+(\d+))?", s.strip())
    if not m:
        return 90, 0
    return min(90, max(0, int(m.group(1)))), int(m.group(2) or 0)


def pos_info(abbr, formation=""):
    a = (abbr or "").strip().upper()
    f = (formation or "").strip()
    # Formation-aware fixes for ESPN's quirks:
    # - 4-2-3-1: ESPN tags the double pivot as LM/RM; they are central DMs.
    if f == "4-2-3-1" and a in ("LM", "RM"):
        return (3, 4 if a == "LM" else 2, "M", "DM")
    # - 4-3-3: ESPN tags the two wider CMs as LM/RM; all three are CMs.
    if f == "4-3-3" and a in ("LM", "RM"):
        return (3, 4 if a == "LM" else 2, "M", "CM")
    # - 4-1-4-1 / 3-1-4-2: put the single pivot on row 3 (DM) and the 4-man midfield on row 4.
    if f in ("4-1-4-1", "3-1-4-2"):
        if a in ("DM", "SW"):
            return (3, 3, "M", "DM")
        if a == "RM":
            return (4, 1, "M", "RM")
        if a == "CM-R":
            return (4, 2, "M", "CM")
        if a == "CM-L":
            return (4, 4, "M", "CM")
        if a == "LM":
            return (4, 5, "M", "LM")
    # - 2-striker shapes: ESPN tags the strike pair as CF-L/CF-R; they are STs on row 5.
    if f in ("4-4-2", "3-5-2", "5-3-2", "3-1-4-2") and a in ("CF-L", "CF-R"):
        return (5, 4 if a == "CF-L" else 2, "F", "ST")
    # - 3-4-2-1: wide players in the 4-man midfield are wing-backs (LWB/RWB).
    if f == "3-4-2-1" and a in ("LM", "RM"):
        return (3, 5 if a == "LM" else 1, "M", "LWB" if a == "LM" else "RWB")
    if a in ESPN_POS_MAP:
        return ESPN_POS_MAP[a]
    if a.startswith("G"):
        return (1, 3, "G", "GK")
    if a.startswith(("D", "CD", "CB", "LB", "RB", "WB")):
        return (2, 3, "D", "CB")
    if a.startswith(("F", "ST", "CF")):
        return (5, 3, "F", "ST")
    return (3, 3, "M", "CM")


def extract_espn_match(event_id, summary):
    """Distil an ESPN match summary JSON into a compact, cacheable match record."""
    rosters_out = []
    team_name_by_id = {}
    for r in summary.get("rosters") or []:
        t = r.get("team") or {}
        tid = str(t.get("id") or "")
        tname = t.get("displayName") or t.get("name") or ""
        if tid and tname:
            team_name_by_id[tid] = tname
        formation = (r.get("formation") or "").strip()
        starters = []
        subs = []
        for p in r.get("roster") or []:
            ath = p.get("athlete") or {}
            pid = str(ath.get("id") or "")
            pname = ath.get("displayName") or ath.get("fullName") or ""
            pabbr = (p.get("position") or {}).get("abbreviation") or ""
            place = p.get("formationPlace")
            if not pid:
                continue
            rec = {"id": pid, "name": pname, "pos": pabbr}
            if place is not None:
                try:
                    rec["place"] = int(place)
                except (TypeError, ValueError):
                    pass
            if p.get("starter"):
                starters.append(rec)
            else:
                subs.append(rec)
        rosters_out.append({
            "team_id": tid,
            "team_name": tname,
            "home_away": r.get("homeAway") or "",
            "formation": formation,
            "starters": starters,
            "subs": subs,
        })

    events_out = []
    for k in summary.get("keyEvents") or []:
        ttext = ((k.get("type") or {}).get("text") or "").lower()
        is_sub = "substitution" in ttext
        is_red = "red" in ttext and "card" in ttext
        if not (is_sub or is_red):
            continue
        tm = k.get("team") or {}
        tid = str(tm.get("id") or "")
        tname = tm.get("displayName") or team_name_by_id.get(tid, "")
        minute, extra = parse_clock((k.get("clock") or {}).get("displayValue"))
        parts = [
            {"id": str((p.get("athlete") or {}).get("id") or ""),
             "name": (p.get("athlete") or {}).get("displayName") or ""}
            for p in (k.get("participants") or [])
            if (p.get("athlete") or {}).get("id") is not None
        ]
        events_out.append({
            "type": "subst" if is_sub else "red",
            "team_id": tid,
            "team_name": tname,
            "min": minute,
            "extra": extra,
            "participants": parts,
        })

    stats = team_stats(summary)
    for r in rosters_out:
        r["stats"] = stats.get(r["team_id"])
    comp = ((summary.get("header") or {}).get("competitions") or [{}])[0]
    return {
        "id": str(event_id),
        "date": comp.get("date") or "",
        "rosters": rosters_out,
        "events": events_out,
    }


STATS_REFETCH_PER_RUN = 20


def stat_value(v):
    """ESPN boxscore displayValue -> float ("55.2", "12", "45%" -> 55.2, 12.0, 45.0); None when not a number."""
    try:
        return float(str(v).strip().rstrip("%").replace(",", ""))
    except (TypeError, ValueError):
        return None


def team_stats(summary):
    """{ESPN team id: {stat name: number}} from a match summary's boxscore; a team with no boxscore is absent."""
    out = {}
    for bt in (summary.get("boxscore") or {}).get("teams") or []:
        tid = str((bt.get("team") or {}).get("id") or "")
        vals = {x["name"]: stat_value(x.get("displayValue")) for x in bt.get("statistics") or [] if x.get("name")}
        vals = {k: v for k, v in vals.items() if v is not None}
        if tid and vals:
            out[tid] = vals
    return out


def build_team_stats(matches, fpl_teams, dates):
    """Per FPL club: each match's ESPN team stats with date, gameweek, opponent and home/away, plus the season mean of
    every stat the club has in all its matches with stats. Pure. Returns (teams, stats)."""
    name_to_id = {team_key(t["name"]): int(t["id"]) for t in fpl_teams}
    name_to_id.update({norm(t["short_name"]): int(t["id"]) for t in fpl_teams if t.get("short_name")})
    per = defaultdict(list)
    pending = missing = 0
    for m in matches:
        ros = m.get("rosters") or []
        if len(ros) != 2:
            continue
        ids = [name_to_id.get(team_key(r.get("team_name") or "")) for r in ros]
        if None in ids:
            continue
        for i, r in enumerate(ros):
            if "stats" not in r:
                pending += 1
                continue
            if r["stats"] is None:
                missing += 1
                continue
            d = dates.get(m["id"]) or {}
            per[ids[i]].append({"match_id": m["id"], "date": (d.get("date") or "")[:10] or None, "gw": d.get("gw"),
                                "opp": ids[1 - i], "home": r.get("home_away") == "home" if r.get("home_away") else None,
                                "stats": r["stats"]})
    teams = {}
    for tid, rows in sorted(per.items()):
        rows.sort(key=lambda x: (x["date"] or "", x["match_id"]))
        common = set.intersection(*(set(x["stats"]) for x in rows))
        teams[str(tid)] = {"matches": rows,
                           "season": {k: round(sum(x["stats"][k] for x in rows) / len(rows), 2) for k in sorted(common)}}
    return teams, {"stats_pending": pending, "no_team_stats": missing}


def kickoff_key(s):
    """Normalise ESPN ("2026-08-15T11:30Z") and FPL ("2026-08-15T11:30:00Z") kickoffs to "YYYY-MM-DDTHH:MM"."""
    s = str(s or "")
    return s[:16] if re.match(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", s) else ""


def apply_scoreboard(cached, scoreboard_events):
    """Copy kickoff date and home/away from ESPN scoreboard events onto cached match records (in place).
    Returns how many records gained a date."""
    added = 0
    for ev in scoreboard_events or []:
        rec = cached.get(str(ev.get("id") or ""))
        if not rec:
            continue
        if ev.get("date") and not rec.get("date"):
            rec["date"] = ev["date"]
            added += 1
        comp = (ev.get("competitions") or [{}])[0]
        side = {str((c.get("team") or {}).get("id") or ""): c.get("homeAway") or "" for c in comp.get("competitors") or []}
        for r in rec.get("rosters") or []:
            if not r.get("home_away") and side.get(str(r.get("team_id") or "")):
                r["home_away"] = side[str(r["team_id"])]
    return added


def date_matches(matches, fpl_teams, fpl_fixtures):
    """Give each match a kickoff ("date", "YYYY-MM-DDTHH:MM") and FPL gameweek ("gw") for the Last 5 window.

    Pure (no I/O). Returns {match_id: {"date", "gw", "src"}} for dated matches, plus stats. ESPN's own date wins;
    FPL's fixture list supplies the gameweek, and the date only when ESPN has none and exactly one finished FPL
    fixture fits (home/away known -> that fixture; unknown -> the pair must have met once). Ambiguous -> undated."""
    name_to_id = {}
    for t in fpl_teams:
        name_to_id[team_key(t["name"])] = int(t["id"])
        if t.get("short_name"):
            name_to_id[norm(t["short_name"])] = int(t["id"])
    fx_by_pair = defaultdict(list)
    for f in fpl_fixtures or []:
        if f.get("team_h") is None or f.get("team_a") is None:
            continue
        fx_by_pair[frozenset((int(f["team_h"]), int(f["team_a"])))].append(f)
    out, from_fpl = {}, 0
    for m in matches:
        ros = m.get("rosters") or []
        ids = [name_to_id.get(team_key(r.get("team_name") or "")) for r in ros]
        espn_date = kickoff_key(m.get("date"))
        fx = None
        if len(ids) == 2 and None not in ids:
            cands = fx_by_pair.get(frozenset(ids), [])
            # the home side, from either roster's tag (one "away" tag is enough to know the other team was at home)
            home = [i for i, r in zip(ids, ros) if r.get("home_away") == "home"] + \
                   [j for i, j, r in ((ids[0], ids[1], ros[0]), (ids[1], ids[0], ros[1])) if r.get("home_away") == "away"]
            if home:
                cands = [f for f in cands if int(f["team_h"]) == home[0]]
            if espn_date:
                # the fixture whose kickoff is within 2 days of ESPN's (a rescheduled match keeps its FPL gameweek)
                d0 = dt.datetime.fromisoformat(espn_date)
                near = [f for f in cands if kickoff_key(f.get("kickoff_time"))
                        and abs((dt.datetime.fromisoformat(kickoff_key(f["kickoff_time"])) - d0).total_seconds()) <= 2 * 86400]
                fx = near[0] if len(near) == 1 else None
            else:
                done = [f for f in cands if f.get("finished") and kickoff_key(f.get("kickoff_time"))]
                fx = done[0] if len(done) == 1 else None
        if espn_date:
            out[m["id"]] = {"date": espn_date, "gw": fx.get("event") if fx else None, "src": "espn"}
        elif fx:
            out[m["id"]] = {"date": kickoff_key(fx["kickoff_time"]), "gw": fx.get("event"), "src": "fpl"}
            from_fpl += 1
    return out, {"undated_matches": len(matches) - len(out), "dated_from_fpl": from_fpl}


def match_player_id(name, squad):
    """Map an ESPN player name to an FPL element id within the club's squad, or None."""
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
    surname = toks[-1]
    first_tok = toks[0] if len(toks) > 1 else ""
    first_init = first_tok[0] if first_tok else ""
    scored = []
    for e in squad:
        fn = norm(e.get("first_name", ""))
        sn = norm(e.get("second_name", ""))
        wn = norm(e.get("web_name", ""))
        sn_toks = sn.split()
        wn_toks = wn.split()
        if surname in sn_toks or surname in wn_toks or surname == wn:
            score = 2 if (sn == surname or wn == surname) else 1
            if first_tok and first_tok in fn.split():
                score += 3
            elif first_init and fn.startswith(first_init):
                score += 2
            scored.append((score, e["id"]))
    if not scored:
        return None
    scored.sort(reverse=True)
    if len(scored) == 1 or scored[0][0] > scored[1][0]:
        return scored[0][1]
    return None


# Utility / multi-slot callout (T-04): a player counts as multi-slot when a second role holds at least this share
# of his slot minutes AND at least this many minutes in the window (both, so a 15' cameo is never a "utility" player).
UTILITY_MIN_PCT = 15.0
UTILITY_MIN_MINS = 90
LAST_N = 5
CENTRAL = {"CB", "DM", "CM", "AM", "ST"}
# Utility is judged on broad roles, not exact slots: swapping sides of a central pair (CB right <-> CB left) or
# DM <-> CM (which mostly tracks the formation ESPN reports, e.g. 4-2-3-1 pivot vs 4-3-3) is not a different job.
# Full-back <-> wing-back and winger <-> wide midfielder on the same flank are merged for the same reason.
UTILITY_ROLE = {"CB": "CB", "RB": "RB", "RWB": "RB", "LB": "LB", "LWB": "LB", "DM": "CM", "CM": "CM",
                "AM": "AM", "RW": "RW", "RM": "RW", "LW": "LW", "LM": "LW", "ST": "ST"}


def slot_role(label, col):
    """Stable key for a slot that means the same in every formation, so the Team tab can keep the selected slot
    when the window or formation changes: wide labels already carry their side (RB, LWB, RW); central ones take
    it from the column (col < 3 right, 3 centre, > 3 left), e.g. CB-R, DM-L, CB."""
    if label not in CENTRAL or col == 3:
        return label
    return f"{label}-{'R' if col < 3 else 'L'}"


def last_n_windows(matches, fpl_teams, dates, n=LAST_N):
    """Each club's last n finished matches by kickoff (its own matches, so a blank or postponed gameweek is simply
    not counted and both games of a double count). A club with any undated match gets None: picking "the last 5"
    from a partly dated list could silently pick the wrong games. Returns {fpl_tid: set(match ids) or None}."""
    name_to_id = {team_key(t["name"]): int(t["id"]) for t in fpl_teams}
    name_to_id.update({norm(t["short_name"]): int(t["id"]) for t in fpl_teams if t.get("short_name")})
    per_club = defaultdict(list)
    for m in matches:
        for r in m.get("rosters") or []:
            tid = name_to_id.get(team_key(r.get("team_name") or ""))
            if tid is not None and r.get("formation") and r.get("starters"):
                per_club[tid].append(m["id"])
    out = {}
    for tid, ids in per_club.items():
        if any(i not in dates for i in ids):
            out[tid] = None
            continue
        out[tid] = set(sorted(ids, key=lambda i: (dates[i]["date"], i))[-n:])
    return out


def build_slot_minutes(matches, fpl_teams, fpl_players, window=None):
    """Aggregate minute share by pitch slot for every Premier League club from compact ESPN match records.

    Pure function (no network or disk I/O) so it can be unit-tested directly.
    window: optional {fpl_tid: set(match ids)}; only those matches count for that club (clubs not in it, or
    mapped to None, are left out). Natural positions are always learnt from every match, so a sub's position
    is judged the same way in both windows.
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

    # Pass 1: learn each player's natural position group (G, D, M, F) per club from starts only
    # (ESPN sets position.abbreviation to "SUB" or "" for unused/bench players).
    # For players who have only appeared off the bench, fall back to their FPL element_type.
    fpl_elem_group = {1: "G", 2: "D", 3: "M", 4: "F"}
    fpl_group_by_id = {
        int(p["id"]): fpl_elem_group.get(p.get("element_type"))
        for p in fpl_players if p.get("id") is not None
    }
    player_pos_counts = defaultdict(Counter)
    player_names = {}
    skipped_matches = 0

    for m in matches:
        rosters = m.get("rosters") or []
        if not rosters:
            skipped_matches += 1
            continue
        for r in rosters:
            fpl_tid = team_name_to_id.get(team_key(r.get("team_name") or ""))
            if fpl_tid is None:
                continue
            for p in r.get("starters") or []:
                pid = str(p.get("id") or "")
                if not pid:
                    continue
                if p.get("name"):
                    player_names[(fpl_tid, pid)] = p["name"]
                abbr = (p.get("pos") or "").strip().upper()
                if abbr and abbr != "SUB":
                    _, _, grp, _ = pos_info(abbr, r.get("formation") or "")
                    player_pos_counts[(fpl_tid, pid)][grp] += 1
            for p in r.get("subs") or []:
                pid = str(p.get("id") or "")
                if pid and p.get("name"):
                    player_names[(fpl_tid, pid)] = p["name"]

    natural_group = {
        key: counts.most_common(1)[0][0]
        for key, counts in player_pos_counts.items()
    }
    id_cache = {}
    unmatched = set()

    def resolve_fpl_id(fpl_tid, espn_pid):
        key = (fpl_tid, espn_pid)
        if key not in id_cache:
            pname = player_names.get(key, "")
            fid = match_player_id(pname, squad_by_team.get(fpl_tid, []))
            id_cache[key] = fid
            if fid is None and pname:
                unmatched.add((fpl_tid, pname))
        return id_cache[key]

    def get_natural_group(fpl_tid, espn_pid, fallback):
        grp = natural_group.get((fpl_tid, espn_pid))
        if grp:
            return grp
        fid = resolve_fpl_id(fpl_tid, espn_pid)
        if fid is not None and fpl_group_by_id.get(fid):
            return fpl_group_by_id[fid]
        return fallback

    # Pass 2: accumulate slot minutes, starts, formation totals, and tactical subs per club
    club_forms = defaultdict(lambda: defaultdict(lambda: {
        "matches": 0,
        "mins": 0,
        "slots": defaultdict(Counter),
        "starts": defaultdict(Counter),       # grid -> espn pid -> starts in that slot
        "start_mins": defaultdict(Counter),   # grid -> espn pid -> minutes from those starts
        "slot_meta": {},
        "tactical": Counter(),
    }))
    club_matches = Counter()

    for m in matches:
        rosters = m.get("rosters") or []
        if not rosters:
            continue
        events = m.get("events") or []
        match_len = 90

        for r in rosters:
            fpl_tid = team_name_to_id.get(team_key(r.get("team_name") or ""))
            formation = (r.get("formation") or "").strip()
            starters = r.get("starters") or []
            if fpl_tid is None or not formation or not starters:
                continue
            if window is not None and m.get("id") not in (window.get(fpl_tid) or ()):
                continue

            frec = club_forms[fpl_tid][formation]
            frec["matches"] += 1
            frec["mins"] += match_len
            club_matches[fpl_tid] += 1

            on_pitch = {}
            used_grids = Counter()
            for p in starters:
                pid = str(p.get("id") or "")
                if not pid:
                    continue
                if p.get("name"):
                    player_names[(fpl_tid, pid)] = p["name"]
                row, col, grp, lbl = pos_info(p.get("pos"), formation)
                grid = f"{row}:{col}"
                if used_grids[grid] > 0:
                    # Disambiguate rare duplicate generic abbreviations in the same XI
                    used_grids[grid] += 1
                    col_adj = col + used_grids[grid] - 1
                    grid = f"{row}:{col_adj}"
                    col = col_adj
                else:
                    used_grids[grid] = 1
                frec["slot_meta"][grid] = (row, col, grp, lbl)
                frec["starts"][grid][pid] += 1
                on_pitch[pid] = {
                    "grid": grid,
                    "group": grp,
                    "on_min": 0,
                    "tactical": False,
                    "started": True,
                }

            def credit(pid, info, played):
                if played <= 0:
                    return
                if info["tactical"]:
                    frec["tactical"][(pid, info["group"])] += played
                else:
                    frec["slots"][info["grid"]][pid] += played
                if info.get("started"):
                    frec["start_mins"][info["grid"]][pid] += played

            espn_tid = str(r.get("team_id") or "")
            espn_tname = team_key(r.get("team_name") or "")
            team_events = [
                e for e in events
                if (espn_tid and str(e.get("team_id") or "") == espn_tid)
                or (not espn_tid and team_key(e.get("team_name") or "") == espn_tname)
            ]
            team_events.sort(key=lambda e: (e.get("min", 90), e.get("extra", 0)))

            for ev in team_events:
                minute = min(max(0, int(ev.get("min", 90))), match_len)
                parts = ev.get("participants") or []
                if not parts:
                    continue

                if ev.get("type") == "red":
                    out_id = str(parts[0].get("id") or "")
                    if out_id not in on_pitch:
                        continue
                    outgoing = on_pitch.pop(out_id)
                    credit(out_id, outgoing, max(0, minute - outgoing["on_min"]))
                    continue

                if ev.get("type") == "subst" and len(parts) >= 2:
                    # ESPN lists [player_in, player_out]; verify against on_pitch in case of reversal
                    p0, p1 = parts[0], parts[1]
                    id0, id1 = str(p0.get("id") or ""), str(p1.get("id") or "")
                    if id1 in on_pitch and id0 not in on_pitch:
                        in_p, out_p = p0, p1
                    elif id0 in on_pitch and id1 not in on_pitch:
                        in_p, out_p = p1, p0
                    else:
                        continue
                    in_id, out_id = str(in_p["id"]), str(out_p["id"])
                    if in_p.get("name"):
                        player_names[(fpl_tid, in_id)] = in_p["name"]

                    outgoing = on_pitch.pop(out_id)
                    credit(out_id, outgoing, max(0, minute - outgoing["on_min"]))

                    in_grp = get_natural_group(fpl_tid, in_id, outgoing["group"])
                    is_tactical = bool(in_grp and outgoing["group"] and in_grp != outgoing["group"])
                    on_pitch[in_id] = {
                        "grid": outgoing["grid"],
                        "group": in_grp,
                        "on_min": minute,
                        "tactical": is_tactical or outgoing["tactical"],
                        "started": False,
                    }

            # Credit remaining minutes to players still on pitch at full time
            for pid, info in on_pitch.items():
                credit(pid, info, max(0, match_len - info["on_min"]))

    # Pass 3: format output and match ESPN players to FPL element IDs
    teams_out = {}
    fpl_name_by_id = {int(p["id"]): p.get("web_name") or "" for p in fpl_players}

    for fpl_tid, forms in sorted(club_forms.items()):
        total_mins = sum(f["mins"] for f in forms.values())
        if total_mins <= 0:
            continue
        forms_list = []
        role_mins = defaultdict(Counter)   # espn pid -> broad role -> slot minutes (all formations), for T-04
        for fname, frec in sorted(forms.items(), key=lambda kv: (-kv[1]["mins"], kv[0])):
            slots_list = []
            for grid, pcounts in sorted(
                frec["slots"].items(),
                key=lambda kv: (frec["slot_meta"][kv[0]][0], frec["slot_meta"][kv[0]][1]),
            ):
                row, col, grp, lbl = frec["slot_meta"][grid]
                slot_total = sum(pcounts.values())
                if slot_total <= 0:
                    continue
                role = slot_role(lbl, col)
                plist = []
                for espn_pid, mins in sorted(pcounts.items(), key=lambda kv: (-kv[1], player_names.get((fpl_tid, kv[0]), ""))):
                    fid = resolve_fpl_id(fpl_tid, espn_pid)
                    disp = fpl_name_by_id.get(fid) or player_names.get((fpl_tid, espn_pid), "Unknown")
                    if grp != "G" and lbl in UTILITY_ROLE:
                        role_mins[espn_pid][UTILITY_ROLE[lbl]] += mins
                    plist.append({
                        "id": fid,
                        "name": disp,
                        "mins": int(mins),
                        "share_pct": round(mins / slot_total * 100.0, 1),
                        # T-03: starts in this slot and the minutes they gave (sub appearances excluded);
                        # avg mins per start = start_mins / starts (the site shows "–" when starts is 0)
                        "starts": int(frec["starts"][grid].get(espn_pid, 0)),
                        "start_mins": int(frec["start_mins"][grid].get(espn_pid, 0)),
                    })
                slots_list.append({
                    "grid": grid,
                    "row": row,
                    "col": col,
                    "pos": grp,
                    "label": lbl,
                    "role": role,
                    "total_mins": int(slot_total),
                    "players": plist,
                })

            tac_list = []
            for (espn_pid, grp), mins in sorted(frec["tactical"].items(), key=lambda kv: (-kv[1], player_names.get((fpl_tid, kv[0][0]), ""))):
                fid = resolve_fpl_id(fpl_tid, espn_pid)
                disp = fpl_name_by_id.get(fid) or player_names.get((fpl_tid, espn_pid), "Unknown")
                tac_list.append({
                    "id": fid,
                    "name": disp,
                    "pos": grp,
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

        # T-04: players with meaningful minutes in 2+ roles (tactical-sub minutes are not slot minutes, so an
        # emergency cameo out of position never counts). Split lists every role, largest first, summing to ~100%.
        utility = []
        for espn_pid, rm in role_mins.items():
            tot = sum(rm.values())
            ranked = rm.most_common()
            if tot <= 0 or len(ranked) < 2:
                continue
            second = ranked[1][1]
            if second < UTILITY_MIN_MINS or second / tot * 100.0 < UTILITY_MIN_PCT:
                continue
            fid = resolve_fpl_id(fpl_tid, espn_pid)
            utility.append({
                "id": fid,
                "name": fpl_name_by_id.get(fid) or player_names.get((fpl_tid, espn_pid), "Unknown"),
                "mins": int(tot),
                "split": [{"role": k, "mins": int(v), "pct": round(v / tot * 100.0, 1)}
                          for k, v in ranked],
            })
        utility.sort(key=lambda u: (-u["mins"], u["name"]))

        teams_out[str(fpl_tid)] = {
            "matches": int(club_matches[fpl_tid]),
            "total_mins": int(total_mins),
            "formations": forms_list,
            "utility": utility,
        }

    stats = {
        "matches": len(matches) - skipped_matches,
        "skipped_matches": skipped_matches,
        "teams": len(teams_out),
        "unmatched_players": len(unmatched),
    }
    return teams_out, stats


def build_summary(matches, fpl_teams, fpl_players, fpl_fixtures):
    """Season and Last 5 windows for every club (pure; T-02). Returns (teams, stats).

    teams[tid] is the season summary plus "last5": the same shape over the club's last 5 matches, with
    "from"/"to" (kickoff "YYYY-MM-DD") and "gw_from"/"gw_to" (None when FPL's fixture list can't place a match).
    A club with an undated match gets last5 = None and last5_missing = number of undated matches."""
    dates, dstats = date_matches(matches, fpl_teams, fpl_fixtures)
    windows = last_n_windows(matches, fpl_teams, dates)
    season, stats = build_slot_minutes(matches, fpl_teams, fpl_players)
    recent, _ = build_slot_minutes(matches, fpl_teams, fpl_players,
                                   window={k: v for k, v in windows.items() if v is not None})
    name_to_id = {team_key(t["name"]): int(t["id"]) for t in fpl_teams}
    for tid, t in season.items():
        ids = windows.get(int(tid))
        l5 = recent.get(tid)
        if ids is None or l5 is None:
            club_ids = {m["id"] for m in matches for r in m.get("rosters") or []
                        if name_to_id.get(team_key(r.get("team_name") or "")) == int(tid)}
            t["last5"] = None
            t["last5_missing"] = sum(1 for i in club_ids if i not in dates)
            continue
        ds = sorted(dates[i]["date"] for i in ids)
        gws = [dates[i]["gw"] for i in ids]
        l5["from"], l5["to"] = ds[0][:10], ds[-1][:10]
        l5["gw_from"] = min(gws) if None not in gws else None
        l5["gw_to"] = max(gws) if None not in gws else None
        t["last5"] = l5
    stats.update(dstats)
    return season, stats


def formation_records(matches, fpl_teams, fpl_fixtures, team_trends, window=None, dates=None):
    """W-D-L, goals, clean sheets and xG for/against per starting formation (FL-268).

    Pure function. Joins ESPN match starting formations to FPL team_trends rows via date_matches()
    and (gw, opp, home). Matches that cannot be uniquely placed onto a finished FPL fixture in
    team_trends are skipped rather than guessed. Returns {str(fpl_tid): {formation: rec_dict}}."""
    if not matches or not team_trends:
        return {}
    if dates is None:
        dates, _ = date_matches(matches, fpl_teams, fpl_fixtures)
    name_to_id = {}
    for t in fpl_teams:
        tid = int(t["id"])
        name_to_id[team_key(t["name"])] = tid
        if t.get("short_name"):
            name_to_id[norm(t["short_name"])] = tid

    # Index team_trends by (tid, gw, opp) -> list of trend rows (at most 2 in a season, 1 per home/away)
    trend_idx = defaultdict(list)
    for tid, rows in team_trends.items():
        for row in rows or []:
            trend_idx[(int(tid), row.get("gw"), row.get("opp"))].append(row)

    acc = defaultdict(lambda: defaultdict(lambda: {
        "n": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0, "cs": 0, "xgf": 0.0, "xga": 0.0,
    }))

    for m in matches:
        mid = m.get("id")
        dinfo = dates.get(mid)
        gw = dinfo.get("gw") if dinfo else None
        if gw is None:
            continue
        ros = m.get("rosters") or []
        if len(ros) != 2:
            continue
        ids = [name_to_id.get(team_key(r.get("team_name") or "")) for r in ros]
        if None in ids:
            continue
        # Infer home team id if either roster carries home_away
        home_tid = None
        for i, r in zip(ids, ros):
            if r.get("home_away") == "home":
                home_tid = i
        if home_tid is None:
            for (i, j, r) in ((ids[0], ids[1], ros[0]), (ids[1], ids[0], ros[1])):
                if r.get("home_away") == "away":
                    home_tid = j

        for idx_r, r in enumerate(ros):
            tid = ids[idx_r]
            opp = ids[1 - idx_r]
            formation = (r.get("formation") or "").strip()
            if not formation or not (r.get("starters") or []):
                continue
            if window is not None and mid not in (window.get(tid) or ()):
                continue
            cands = trend_idx.get((tid, gw, opp), [])
            if home_tid is not None:
                is_home = (tid == home_tid)
                cands = [row for row in cands if bool(row.get("home")) == is_home]
            if len(cands) != 1:
                continue
            row = cands[0]
            gf, ga = int(row["gf"]), int(row["ga"])
            rec = acc[tid][formation]
            rec["n"] += 1
            if gf > ga:
                rec["w"] += 1
            elif gf < ga:
                rec["l"] += 1
            else:
                rec["d"] += 1
            rec["gf"] += gf
            rec["ga"] += ga
            if ga == 0:
                rec["cs"] += 1
            rec["xgf"] += float(row.get("xgf") or 0.0)
            rec["xga"] += float(row.get("xga") or 0.0)

    out = {}
    for tid, forms in acc.items():
        out[str(tid)] = {
            fname: {
                "n": r["n"], "w": r["w"], "d": r["d"], "l": r["l"],
                "gf": r["gf"], "ga": r["ga"], "cs": r["cs"],
                "xgf": round(r["xgf"], 2), "xga": round(r["xga"], 2),
            }
            for fname, r in forms.items() if r["n"] > 0
        }
    return out


def attach_formation_records(teams_summary, matches, fpl_teams, fpl_fixtures, team_trends):
    """Return a copy of teams_summary with per-formation W-D-L/goals/CS/xG ('rec') attached to Season and Last 5."""
    if not teams_summary or not matches or not team_trends:
        return teams_summary
    dates, _ = date_matches(matches, fpl_teams, fpl_fixtures)
    windows = last_n_windows(matches, fpl_teams, dates)
    season_rec = formation_records(matches, fpl_teams, fpl_fixtures, team_trends, window=None, dates=dates)
    recent_rec = formation_records(
        matches, fpl_teams, fpl_fixtures, team_trends,
        window={k: v for k, v in windows.items() if v is not None},
        dates=dates,
    )

    def _with_rec(win_dict, rec_map):
        if not isinstance(win_dict, dict):
            return win_dict
        forms = win_dict.get("formations")
        if not isinstance(forms, list):
            return win_dict
        new_forms = []
        for fm in forms:
            fm2 = dict(fm)
            r = (rec_map or {}).get(fm.get("name"))
            if r:
                fm2["rec"] = r
            new_forms.append(fm2)
        out_w = dict(win_dict)
        out_w["formations"] = new_forms
        return out_w

    out = {}
    for tid, tslots in teams_summary.items():
        if not isinstance(tslots, dict):
            out[tid] = tslots
            continue
        t2 = _with_rec(tslots, season_rec.get(tid))
        if isinstance(t2.get("last5"), dict):
            t2["last5"] = _with_rec(t2["last5"], recent_rec.get(tid))
        out[tid] = t2
    return out


def main():
    boot = fpl_bootstrap()
    if len(sys.argv) > 1:
        season = int(sys.argv[1])
    else:
        first_dl = (boot.get("events") or [{}])[0].get("deadline_time") or ""
        season = int(first_dl[:4]) if first_dl[:4].isdigit() else dt.datetime.now(dt.timezone.utc).year

    cached = {}
    checked_dates = set()
    if os.path.exists(MATCHES_PATH):
        try:
            raw = json.load(open(MATCHES_PATH))
            if raw.get("season") == season and isinstance(raw.get("matches"), dict):
                cached = raw["matches"]
                checked_dates = set(raw.get("checked_dates") or [])
        except (OSError, ValueError):
            cached = {}
            checked_dates = set()

    now = dt.datetime.now(dt.timezone.utc)
    now_iso = now.replace(microsecond=0).isoformat().replace("+00:00", "Z")
    today_ymd = now.strftime("%Y%m%d")

    prev_summary = {}
    if os.path.exists(SUMMARY_PATH):
        try:
            prev_summary = json.load(open(SUMMARY_PATH))
        except (OSError, ValueError):
            prev_summary = {}

    error = None
    try:
        sb = get_json(f"{ESPN_BASE}/scoreboard")
        cal = (sb.get("leagues") or [{}])[0].get("calendar") or []
        # Check every season matchday up to today UTC that hasn't already been marked fully completed.
        # One-off backfill: while any cached match has no kickoff date (records cached before dates were kept),
        # re-read the scoreboard for every past matchday too (~1 request per matchday, summaries not re-fetched).
        backfill = any(not rec.get("date") for rec in cached.values())
        dates_to_check = sorted({
            d[:10].replace("-", "")
            for d in cal
            if d[:10].replace("-", "") <= today_ymd and (backfill or d[:10].replace("-", "") not in checked_dates)
        })

        fetched = dated = 0
        for ymd in dates_to_check:
            day_sb = get_json(f"{ESPN_BASE}/scoreboard?dates={ymd}")
            evs = day_sb.get("events") or []
            all_done = bool(evs)
            for ev in evs:
                eid = str(ev.get("id") or "")
                completed = bool(((ev.get("status") or {}).get("type") or {}).get("completed"))
                if not completed:
                    all_done = False
                    continue
                if eid and eid not in cached:
                    summ = get_json(f"{ESPN_BASE}/summary?event={eid}")
                    cached[eid] = extract_espn_match(eid, summ)
                    fetched += 1
                    time.sleep(0.08)
            dated += apply_scoreboard(cached, evs)
            if all_done and ymd < today_ymd:
                checked_dates.add(ymd)

        # T-06b: matches cached before team stats were kept get their summary again, a few per run
        restat = 0
        for eid, rec in list(cached.items()):
            if restat >= STATS_REFETCH_PER_RUN:
                break
            if all("stats" in r for r in rec.get("rosters") or []):
                continue
            st = team_stats(get_json(f"{ESPN_BASE}/summary?event={eid}"))
            for r in rec.get("rosters") or []:
                r["stats"] = st.get(str(r.get("team_id") or ""))
            restat += 1
            time.sleep(0.08)
        dated += restat

        if fetched or dated or len(checked_dates) > 0:
            save_json(MATCHES_PATH, {
                "season": season,
                "checked_dates": sorted(checked_dates),
                "matches": cached,
            })
        if fetched or dated:
            print(f"slot_minutes: fetched {fetched} new ESPN matches, dated {dated} ({len(cached)} cached)")
    except (OSError, urllib.error.URLError, RuntimeError, ValueError) as exc:
        # Keep going from the cache: the cached matches are still valid, so the summary is rebuilt with the
        # current code and the failure is shown on Data health (meta.error) rather than hidden.
        print(f"slot_minutes: fetch failed, rebuilding from {len(cached)} cached matches: {exc}")
        error = {"at": now_iso, "message": str(exc)[:240]}
        if not cached:
            meta = dict(prev_summary.get("meta") or {})
            meta["error"] = error
            save_json(SUMMARY_PATH, {"meta": meta, "teams": prev_summary.get("teams") or {}})
            return 1

    try:
        fpl_fixtures = get_json("https://fantasy.premierleague.com/api/fixtures/")
    except (OSError, urllib.error.URLError, ValueError) as exc:
        # Without FPL fixtures, ESPN-dated matches still get Last 5 (gameweek labels are None, the site shows
        # dates); matches ESPN hasn't dated stay undated and their clubs show "Last 5 unavailable".
        print(f"slot_minutes: FPL fixtures unavailable ({exc}); gameweek labels omitted")
        fpl_fixtures = []

    teams_out, stats = build_summary(list(cached.values()), boot.get("teams") or [], boot.get("elements") or [], fpl_fixtures)
    dates, _ = date_matches(list(cached.values()), boot.get("teams") or [], fpl_fixtures)
    ts_teams, ts_stats = build_team_stats(list(cached.values()), boot.get("teams") or [], dates)
    save_json(os.path.join(OUTDIR, "team_stats.json"), {
        "meta": {"built": now_iso, "source": "ESPN", "season": season, "teams": len(ts_teams), **ts_stats},
        "teams": ts_teams})
    meta = {
        "built": now_iso,
        "source": "ESPN",
        "season": season,
        "matches": stats["matches"],
        "skipped_matches": stats["skipped_matches"],
        "teams": stats["teams"],
        "unmatched_players": stats["unmatched_players"],
        "undated_matches": stats["undated_matches"],
        "stats_pending": ts_stats["stats_pending"],
        "no_team_stats": ts_stats["no_team_stats"],
        "dated_from_fpl": stats["dated_from_fpl"],
        "last_n": LAST_N,
        "utility_rule": {"min_pct": UTILITY_MIN_PCT, "min_mins": UTILITY_MIN_MINS},
    }
    if error:
        meta["error"] = error
    save_json(SUMMARY_PATH, {"meta": meta, "teams": teams_out})
    print(f"slot_minutes: wrote {stats['teams']} teams from {stats['matches']} matches "
          f"({stats['unmatched_players']} unmatched, {stats['undated_matches']} undated)")
    return 1 if error else 0


if __name__ == "__main__":
    sys.exit(main())
