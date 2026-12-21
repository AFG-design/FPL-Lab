#!/usr/bin/env python3
"""Premier League shot-level xG, coordinates, chances created and PPDA from PitchAPI, matched to FPL players.

Drop-in replacement for understat.py while Understat is down (FL-288). Writes the exact same files under
understat/ (`shots.json`, `fpl_players.json`, `ppda.json`, `id_map.json`) with `"source": "pitchapi"` in
metadata, plus a per-match cache (`understat/pitchapi_matches.json`) so hourly Refresh runs only fetch newly
finished matches.

PitchAPI free tier: €0, 15,000 requests/day, 600 req/min, current and previous season (2025/2026, 2026/2027),
permissive terms allowing public-site publishing/redistribution (https://pitchapi.dev/terms).

Missing / late / ambiguous data (never a silent default):
  - `PITCHAPI_KEY` (or `PITCHAPI_API_KEY`) missing: nothing is overwritten, `meta.error` is recorded on
    `fpl_players.json`, and the script exits 1.
  - Daily quota low (`X-Quota-Remaining < MIN_QUOTA_REMAINING`): stops fetching further matches, saves any
    valid matches already collected, records `meta.error`, and exits 1 (never spends past the free allowance).
  - A match whose `/shots` payload is missing or has incomplete shot rows (null id/minute/player/x/y/xG/etc.)
    is skipped and counted in `meta.error`; a re-fetch with fewer shots than cached keeps the cached rows.
  - PitchAPI `404 ANALYTICS_UNAVAILABLE` on `/advanced` or `/advanced/players` is documented as an ordinary
    response for unrated matches: the match's shots and `/players` stats are still kept, PPDA omits that match
    rather than inventing zeros, and the unrated count is reported in `meta`.
  - More than `understat.UNMAPPED_MAX_PCT` (5%) of active PitchAPI players without an FPL id: `id_map.json`
    and `fpl_players.json` are not replaced (previous kept), `meta.error` set, exit 1.

Usage: python3 pitchapi.py [SEASON] [--dry-run] [--max N]
"""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request

import understat as us

HERE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.join(HERE, "understat")
API_BASE = "https://api.pitchapi.dev"
UA = "fpl-lab/1.0"
MIN_QUOTA_REMAINING = 500   # stop before spending past the 15,000/day free allowance
MAX_WORKERS = 6

# PitchAPI full team names -> normalised FPL team names (matches slot_minutes.py aliases)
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

SITUATION_MAP = {
    "RegularPlay": "OpenPlay",
    "FastBreak": "OpenPlay",
    "IndividualPlay": "OpenPlay",
    "OpenPlay": "OpenPlay",
    "FromCorner": "FromCorner",
    "Corner": "FromCorner",
    "SetPiece": "SetPiece",
    "ThrowInSetPiece": "SetPiece",
    "FreeKick": "DirectFreekick",
    "DirectFreekick": "DirectFreekick",
    "Penalty": "Penalty",
}

SHOT_TYPE_MAP = {
    "RightFoot": "RightFoot",
    "LeftFoot": "LeftFoot",
    "Header": "Head",
    "Head": "Head",
    "OtherBodyParts": "OtherBodyPart",
    "OtherBodyPart": "OtherBodyPart",
}


def stable_int_id(raw_id):
    """Deterministic positive 48-bit int from a PitchAPI opaque string id (fits JS Number.MAX_SAFE_INTEGER)."""
    if not raw_id or not isinstance(raw_id, str):
        raise ValueError(f"invalid PitchAPI id: {raw_id!r}")
    digest = hashlib.blake2b(raw_id.encode("utf-8"), digest_size=6).digest()
    val = int.from_bytes(digest, "big")
    return val if val > 0 else 1


def norm_team(name):
    s = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\s+", " ", s).strip()
    return TEAM_ALIASES.get(s, s)


def fpl_team_lookup(boot):
    """Return {normalised_name: (fpl_id, short_name)} for every club in FPL bootstrap-static."""
    out = {}
    for t in boot.get("teams") or []:
        pair = (t["id"], t["short_name"])
        out[norm_team(t["name"])] = pair
        out[norm_team(t["short_name"])] = pair
    return out


def resolve_team(name, team_lookup):
    """Map a PitchAPI team name to (fpl_id, fpl_short_name) or (None, None)."""
    return team_lookup.get(norm_team(name), (None, None))


def map_result(event_type, is_blocked):
    if event_type == "Goal":
        return "Goal"
    if event_type == "Post":
        return "ShotOnPost"
    if event_type == "Miss":
        return "MissedShots"
    if event_type == "AttemptSaved":
        return "BlockedShot" if is_blocked else "SavedShot"
    if isinstance(event_type, str) and event_type:
        return event_type
    raise ValueError(f"missing shot event_type: {event_type!r}")


def shot_row(s, match_id, home_team_id):
    """Convert one PitchAPI shot dict to FPL Lab's v3 13-element shot row.

    Raises KeyError/TypeError/ValueError when any required field is missing or out of range, so the caller
    drops the match rather than storing partial/corrupt data.
    """
    pl = s.get("player") or {}
    raw_pid = pl.get("id")
    pname = pl.get("name")
    raw_sid = s.get("id")
    if not raw_pid or not pname or not raw_sid:
        raise KeyError("shot missing player.id, player.name or id")
    for k in ("x", "y", "expected_goals", "minute", "situation", "event_type", "team_id"):
        if s.get(k) is None:
            raise KeyError(f"shot missing {k}")
    x = round(float(s["x"]) / 105.0, 4)
    y = round(float(s["y"]) / 68.0, 4)
    xg = round(float(s["expected_goals"]), 4)
    minute = int(s["minute"])
    if not (0.0 <= x <= 1.0001 and 0.0 <= y <= 1.0001 and 0.0 <= xg <= 1.0001):
        raise ValueError(f"shot coordinates/xG out of range: x={x}, y={y}, xg={xg}")
    if not (0 <= minute <= 130):
        raise ValueError(f"shot minute out of range: {minute}")
    sit_raw = str(s["situation"])
    sit = SITUATION_MAP.get(sit_raw)
    if not sit:
        raise ValueError(f"unknown shot situation: {sit_raw!r}")
    res = map_result(s["event_type"], bool(s.get("is_blocked")))
    side = "h" if s["team_id"] == home_team_id else "a"
    stype = SHOT_TYPE_MAP.get(s.get("shot_type") or "", s.get("shot_type") or "")
    return [
        stable_int_id(raw_pid),
        str(pname),
        x,
        y,
        xg,
        res,
        sit,
        "",   # PitchAPI shot rows do not name the assister; cc/bcc come from /players by player id
        side,
        stype,
        stable_int_id(f"{match_id}:{raw_sid}"),
        minute,
        sit_raw,
    ]


def match_shots(shots_payload, match_id, home_team_id):
    """Deduplicated v3 shot rows from a PitchAPI /v1/matches/{id}/shots data payload."""
    raw = []
    if isinstance(shots_payload.get("shots"), list):
        raw = shots_payload["shots"]
    else:
        for period in shots_payload.get("periods") or []:
            raw.extend(period.get("shots") or [])
    rows, seen = [], set()
    for s in raw:
        r = shot_row(s, match_id, home_team_id)
        if r[10] not in seen:
            seen.add(r[10])
            rows.append(r)
    return rows


def _stat_val(stat_groups, key):
    for grp in stat_groups or []:
        for obj in (grp.get("stats") or {}).values():
            if obj.get("key") == key:
                v = (obj.get("stat") or {}).get("value")
                if v is not None:
                    return v
    return 0


def extract_match_players(players_payload, adv_players_payload, home_team_id, h_title, a_title):
    """Per-player match stats keyed by PitchAPI player string id.

    Combines `/matches/{id}/players` (minutes, chances created, big chances created, total shots, npxG) with
    `/matches/{id}/advanced/players` (key passes, xGChain, xGBuildup) when rated.
    """
    adv_by_pid = {}
    for p in (adv_players_payload or {}).get("players") or []:
        pid = (p.get("player") or {}).get("id")
        if pid:
            adv_by_pid[pid] = p

    out = {}
    for p in players_payload or []:
        pl = p.get("player") or {}
        pid = pl.get("id")
        name = pl.get("name")
        if not pid or not name:
            continue
        groups = p.get("stats") or []
        adv = adv_by_pid.get(pid) or {}
        mins = int(_stat_val(groups, "minutes_played") or adv.get("minutes_played") or 0)
        if mins <= 0 and not groups:
            continue
        team = h_title if p.get("team_id") == home_team_id else a_title
        cc = int(_stat_val(groups, "chances_created") or (adv.get("creation") or {}).get("chances_created") or 0)
        bcc = int(_stat_val(groups, "big_chance_created_team_title") or 0)
        kp = int((adv.get("passing") or {}).get("key_passes") or cc)
        shots = int(_stat_val(groups, "total_shots") or 0)
        npxg = float(_stat_val(groups, "expected_goals_non_penalty") or 0.0)
        xgchain = float((adv.get("creation") or {}).get("xg_chain") or 0.0)
        xgbuildup = float((adv.get("creation") or {}).get("xg_buildup") or 0.0)
        out[pid] = {
            "id_int": stable_int_id(pid),
            "name": str(name),
            "team": team,
            "mins": mins,
            "shots": shots,
            "cc": cc,
            "bcc": bcc,
            "kp": kp,
            "npxg": round(npxg, 4),
            "xgchain": round(xgchain, 4),
            "xgbuildup": round(xgbuildup, 4),
        }
    return out


def extract_match_ppda(adv_payload, home_team_id):
    """Extract {'h': (pa, da), 'a': (pa, da)} from `/matches/{id}/advanced`, or None when unrated."""
    teams = (adv_payload or {}).get("teams") or []
    if len(teams) != 2:
        return None
    by_side = {}
    for t in teams:
        tid = (t.get("team") or {}).get("id")
        dfn = t.get("defending") or {}
        pa = dfn.get("opponent_passes")
        da = dfn.get("defensive_actions")
        if tid is None or pa is None or da is None:
            return None
        side = "h" if tid == home_team_id else "a"
        by_side[side] = [int(pa), int(da)]
    return by_side if set(by_side) == {"h", "a"} else None


def build_ppda_teams(match_meta_cache, team_lookup):
    """Aggregate cached per-match PPDA into the exact `understat/ppda.json` teams structure."""
    by_team = defaultdict(list)

    def ratio(a, b):
        return round(a / b, 2) if b else None

    for mid, mm in sorted(match_meta_cache.items(), key=lambda kv: (kv[1].get("date") or "", kv[0])):
        pp = mm.get("ppda")
        if not pp or "h" not in pp or "a" not in pp:
            continue
        for side, other in (("h", "a"), ("a", "h")):
            title = mm[f"{side}_name"]
            opp = mm[f"{other}_name"]
            pa, da = pp[side]
            opa, oda = pp[other]
            by_team[title].append({
                "match_id": mid,
                "date": mm["date"],
                "opp": opp,
                "h_a": side,
                "ppda": ratio(pa, da),
                "oppda": ratio(opa, oda),
                "passes_allowed": pa,
                "def_actions": da,
                "passes": opa,
                "opp_def_actions": oda,
                "deep": 0,
                "deep_allowed": 0,
            })

    out = {}
    for title, rows in sorted(by_team.items()):
        fid, _ = resolve_team(title, team_lookup)
        pa = sum(r["passes_allowed"] for r in rows)
        da = sum(r["def_actions"] for r in rows)
        opa = sum(r["passes"] for r in rows)
        oda = sum(r["opp_def_actions"] for r in rows)
        out[title] = {
            "fpl_id": fid,
            "games": len(rows),
            "matches": rows,
            "season": {
                "ppda": ratio(pa, da),
                "oppda": ratio(opa, oda),
                "deep": 0,
                "deep_allowed": 0,
            },
        }
    return out


class PitchAPIClient:
    """Thin urllib client with retry/backoff and daily-quota tracking (no external dependencies)."""

    def __init__(self, api_key, min_quota=MIN_QUOTA_REMAINING):
        self.api_key = api_key.strip()
        self.min_quota = min_quota
        self.quota_remaining = None
        self.quota_limit = None
        self.last_error = None

    def quota_low(self):
        return self.quota_remaining is not None and self.quota_remaining < self.min_quota

    def get(self, path, allow_unrated=False):
        """Return parsed `data` payload, or None on failure (or on 404 ANALYTICS_UNAVAILABLE if allow_unrated)."""
        url = API_BASE + path
        for attempt in range(4):
            req = urllib.request.Request(url, headers={"X-API-KEY": self.api_key, "User-Agent": UA})
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    rem = r.headers.get("X-Quota-Remaining")
                    lim = r.headers.get("X-Quota-Limit")
                    if rem and rem.isdigit():
                        self.quota_remaining = int(rem)
                    if lim and lim.isdigit():
                        self.quota_limit = int(lim)
                    body = json.loads(r.read())
                    if "error" in body:
                        self.last_error = f"{path}: {body['error'].get('code')} {body['error'].get('message')}"[:240]
                        return None
                    return body.get("data")
            except urllib.error.HTTPError as exc:
                raw = exc.read().decode("utf-8", "replace")
                code = ""
                try:
                    code = (json.loads(raw).get("error") or {}).get("code", "")
                except ValueError:
                    pass
                if allow_unrated and exc.code == 404 and code == "ANALYTICS_UNAVAILABLE":
                    return None
                self.last_error = f"{path}: HTTP {exc.code} {code or raw[:120]}"[:240]
                if exc.code == 429:
                    if code == "DAILY_QUOTA_EXCEEDED":
                        self.quota_remaining = 0
                        return None
                    retry_after = exc.headers.get("Retry-After")
                    wait = min(15.0, float(retry_after)) if retry_after and retry_after.replace(".", "", 1).isdigit() else 2.0 + 2 * attempt
                    time.sleep(wait)
                    continue
                if exc.code >= 500:
                    time.sleep(1.5 + 2 * attempt)
                    continue
                return None
            except Exception as exc:
                self.last_error = f"{path}: {exc}"[:240]
                time.sleep(1.5 + 2 * attempt)
        return None


def find_pl_league_id(client):
    leagues = client.get("/v1/leagues")
    if isinstance(leagues, dict):
        leagues = leagues.get("leagues") or leagues.get("items")
    if not isinstance(leagues, list):
        return None
    for lg in leagues:
        if (lg.get("country_code") or "").upper() == "ENG" and (lg.get("name") or "").lower() == "premier league":
            return lg["id"]
    return None


def parse_args(argv):
    ap = argparse.ArgumentParser(description="PitchAPI Premier League shots, chances created and PPDA collector")
    ap.add_argument("season", nargs="?", help="season start year, e.g. 2026 (default: current FPL season)")
    ap.add_argument("--dry-run", action="store_true", help="fetch and check everything, write nothing")
    ap.add_argument("--max", type=int, default=400, help="maximum new matches to fetch in this run")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv if argv is not None else [])
    api_key = (os.environ.get("PITCHAPI_KEY") or os.environ.get("PITCHAPI_API_KEY") or "").strip()
    if not api_key:
        us.record_error("PitchAPI key missing (PITCHAPI_KEY not set); previous data kept", args.dry_run)
        return 1

    boot = us.fpl("/bootstrap-static/")
    fixtures = us.fpl("/fixtures/")
    season = args.season or min(e["deadline_time"] for e in boot["events"])[:4]
    pa_season = f"{season}/{int(season) + 1}"

    client = PitchAPIClient(api_key)
    league_id = find_pl_league_id(client)
    if not league_id:
        us.record_error(f"PitchAPI unavailable (leagues lookup failed: {client.last_error}); previous data kept", args.dry_run)
        return 1

    ms_data = client.get(f"/v1/leagues/{league_id}/matches?season={pa_season}")
    if ms_data is None:
        us.record_error(f"PitchAPI unavailable (matches lookup failed: {client.last_error}); previous data kept", args.dry_run)
        return 1
    mlist = ms_data.get("matches", ms_data) if isinstance(ms_data, dict) else ms_data
    done = [m for m in mlist if m.get("status") == "finished"]

    os.makedirs(OUTDIR, exist_ok=True)
    shots_path = os.path.join(OUTDIR, "shots.json")
    meta_path = os.path.join(OUTDIR, "pitchapi_matches.json")

    prev_shots = us.load_json(shots_path, {})
    switching_source = prev_shots.get("source") != "pitchapi" or prev_shots.get("season") != str(season)
    if switching_source or prev_shots.get("v") != us.CACHE_V:
        prev_shots = {"season": str(season), "v": us.CACHE_V, "source": "pitchapi", "matches": {}}
    shots_cache = json.loads(json.dumps(prev_shots))

    prev_meta = us.load_json(meta_path, {})
    if prev_meta.get("season") != str(season):
        prev_meta = {"season": str(season), "matches": {}}
    meta_cache = json.loads(json.dumps(prev_meta))

    team_lookup = fpl_team_lookup(boot)
    todo = [m for m in done if m["id"] not in shots_cache["matches"] or m["id"] not in meta_cache["matches"]][:max(0, args.max)]

    problems = []
    unrated = 0

    def fetch_one(m):
        mid = m["id"]
        h_name = (m.get("home_team") or {}).get("name") or ""
        a_name = (m.get("away_team") or {}).get("name") or ""
        hid = (m.get("home_team") or {}).get("id")
        _, h_short = resolve_team(h_name, team_lookup)
        _, a_short = resolve_team(a_name, team_lookup)
        if not h_short or not a_short:
            return mid, None, None, f"match {mid}: unknown team ({h_name!r} vs {a_name!r})"
        sd = client.get(f"/v1/matches/{mid}/shots")
        if sd is None:
            return mid, None, None, f"match {mid}: shots fetch failed ({client.last_error})"
        try:
            rows = match_shots(sd, mid, hid)
        except (KeyError, TypeError, ValueError) as exc:
            return mid, None, None, f"match {mid}: incomplete shot rows ({exc})"
        pl = client.get(f"/v1/matches/{mid}/players")
        if pl is None:
            return mid, None, None, f"match {mid}: players fetch failed ({client.last_error})"
        adv = client.get(f"/v1/matches/{mid}/advanced", allow_unrated=True)
        adv_p = client.get(f"/v1/matches/{mid}/advanced/players", allow_unrated=True) if adv is not None else None
        shot_entry = {"date": (m.get("date") or "")[:10], "h": h_short, "a": a_short, "shots": rows}
        meta_entry = {
            "date": (m.get("date") or "")[:10],
            "h": h_short,
            "a": a_short,
            "h_name": h_name,
            "a_name": a_name,
            "players": extract_match_players(pl, adv_p, hid, h_name, a_name),
            "ppda": extract_match_ppda(adv, hid),
        }
        return mid, shot_entry, meta_entry, None

    # Fetch in small waves so quota_low() stops cleanly before overspending
    new_added = 0
    for i in range(0, len(todo), MAX_WORKERS):
        if client.quota_low():
            problems.append(f"stopped early: PitchAPI daily quota low ({client.quota_remaining} remaining, floor {MIN_QUOTA_REMAINING})")
            break
        batch = todo[i:i + MAX_WORKERS]
        with ThreadPoolExecutor(min(MAX_WORKERS, len(batch))) as ex:
            results = list(ex.map(fetch_one, batch))
        for mid, shot_entry, meta_entry, err in results:
            if err:
                problems.append(err)
                continue
            shots_cache["matches"][mid] = shot_entry
            meta_cache["matches"][mid] = meta_entry
            if meta_entry["ppda"] is None:
                unrated += 1
            new_added += 1

    errs = us.cache_problems(shots_cache, prev_shots)
    if errs:
        problems.append("shot cache not written: " + "; ".join(errs))
        shots_cache = prev_shots
        meta_cache = prev_meta
    elif not args.dry_run:
        us.save_json(shots_path, shots_cache)
        us.save_json(meta_path, meta_cache)

    # Map cached matches to FPL gameweeks by (team_h, team_a)
    fpl_teams = {t["short_name"]: t["id"] for t in boot["teams"]}
    fx_by = {(f["team_h"], f["team_a"]): f["event"] for f in fixtures if f.get("event") and f.get("kickoff_time")}
    gw_of = {}
    for mid, m in shots_cache["matches"].items():
        gw_of[mid] = fx_by.get((fpl_teams.get(m["h"]), fpl_teams.get(m["a"])))
    cur_gw = max([e["id"] for e in boot["events"] if e["finished"]] or [0])

    def in_box(x, y):
        return x >= 0.843 and 0.204 <= y <= 0.796

    # Aggregate shot-level stats and team set-piece xG
    per = defaultdict(lambda: defaultdict(float))
    SET = {"FromCorner", "SetPiece", "DirectFreekick"}
    team_sp = defaultdict(lambda: defaultdict(float))
    for mid, m in shots_cache["matches"].items():
        g = gw_of.get(mid)
        recent = g is not None and g > cur_gw - 4
        tids = {side: fpl_teams.get(m[side]) for side in ("h", "a")}
        for side in ("h", "a"):
            team_sp[tids[side]]["games"] += 1
        for pid, pname, x, y, xg, res, sit, _assister, side, stype in (r[:us.V2_LEN] for r in m["shots"]):
            other = "a" if side == "h" else "h"
            kind = "sp" if sit in SET else ("pen" if sit == "Penalty" else "op")
            team_sp[tids[side]][kind + "_for"] += xg
            team_sp[tids[other]][kind + "_against"] += xg
            per[pid][kind + "_xg"] += xg
            per[pid][kind + "_shots"] += 1
            if stype == "Head":
                per[pid]["headers"] += 1
                per[pid]["head_xg"] += xg
                if sit in SET:
                    per[pid]["sp_headers"] += 1
            for key, add in (("shots", 1), ("sib", in_box(x, y)), ("bc", xg >= 0.3), ("bc_scored", xg >= 0.3 and res == "Goal"),
                             ("npxg", xg if sit != "Penalty" else 0)):
                per[pid][key] += add
                if recent:
                    per[pid][key + "_4"] += add

    # Aggregate per-match player stats (minutes, games, chances created, big chances created, key passes, xGChain/Buildup)
    pa_players = {}
    title_to_fpl = {}
    for mid, mm in meta_cache["matches"].items():
        g = gw_of.get(mid)
        recent = g is not None and g > cur_gw - 4
        for side in ("h", "a"):
            tname = mm.get(f"{side}_name")
            if tname and tname not in title_to_fpl:
                fid, _ = resolve_team(tname, team_lookup)
                if fid:
                    title_to_fpl[tname] = fid
        for raw_pid, p in (mm.get("players") or {}).items():
            pid_int = int(p["id_int"])
            rec = pa_players.setdefault(pid_int, {
                "id": pid_int,
                "pa_id": raw_pid,
                "player_name": p["name"],
                "teams": set(),
                "time": 0,
                "games": 0,
                "shots": 0,
                "kp": 0,
                "cc": 0,
                "bcc": 0,
                "cc_4": 0,
                "bcc_4": 0,
                "npxG": 0.0,
                "xGChain": 0.0,
                "xGBuildup": 0.0,
            })
            rec["teams"].add(p["team"])
            rec["time"] += int(p["mins"])
            if int(p["mins"]) > 0:
                rec["games"] += 1
            rec["shots"] += int(p["shots"])
            rec["kp"] += int(p["kp"])
            rec["cc"] += int(p["cc"])
            rec["bcc"] += int(p["bcc"])
            if recent:
                rec["cc_4"] += int(p["cc"])
                rec["bcc_4"] += int(p["bcc"])
            rec["npxG"] += float(p["npxg"])
            rec["xGChain"] += float(p["xgchain"])
            rec["xGBuildup"] += float(p["xgbuildup"])

    # Format for understat.match_players & id_map_doc
    us_like = {}
    for pid_int, rec in pa_players.items():
        us_like[pid_int] = {
            "id": str(pid_int),
            "player_name": rec["player_name"],
            "team_title": ",".join(sorted(rec["teams"])),
            "time": str(rec["time"]),
            "games": str(rec["games"]),
        }

    by_team = defaultdict(list)
    for e in boot["elements"]:
        by_team[e["team"]].append(e)
    try:
        overrides_raw = json.load(open(os.path.join(HERE, "pitchapi_overrides.json")))
        overrides = {
            (stable_int_id(k) if isinstance(k, str) and not k.isdigit() else int(k)): int(v)
            for k, v in overrides_raw.items() if not k.startswith("_")
        }
    except FileNotFoundError:
        overrides = {}

    mapping, rejected = us.match_players(us_like, by_team, title_to_fpl, overrides)
    for upid, why in rejected.items():
        print("PitchAPI not matched:", us_like[upid]["player_name"], why)

    out = {}
    for upid, (eid, sc) in mapping.items():
        rec = pa_players[upid]
        c = per.get(upid, {})
        out[str(eid)] = {
            "us_id": upid,
            "pa_id": rec["pa_id"],
            "match": sc,
            "mins": rec["time"],
            "games": rec["games"],
            "upos": "",
            "shots": int(c.get("shots", rec["shots"])),
            "kp": rec["kp"],
            "npxg": round(c.get("npxg", rec["npxG"]), 2),
            "xgchain": round(rec["xGChain"], 2),
            "xgbuildup": round(rec["xGBuildup"], 2),
            "sib": int(c.get("sib", 0)),
            "bc": int(c.get("bc", 0)),
            "bc_scored": int(c.get("bc_scored", 0)),
            "cc": rec["cc"],
            "bcc": rec["bcc"],
            "shots_4": int(c.get("shots_4", 0)),
            "sib_4": int(c.get("sib_4", 0)),
            "bc_4": int(c.get("bc_4", 0)),
            "cc_4": rec["cc_4"],
            "bcc_4": rec["bcc_4"],
            "op_xg": round(c.get("op_xg", 0), 2),
            "sp_xg": round(c.get("sp_xg", 0), 2),
            "pen_xg": round(c.get("pen_xg", 0), 2),
            "sp_shots": int(c.get("sp_shots", 0)),
            "pen_shots": int(c.get("pen_shots", 0)),
            "headers": int(c.get("headers", 0)),
            "head_xg": round(c.get("head_xg", 0), 2),
            "sp_headers": int(c.get("sp_headers", 0)),
        }

    built = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    meta = {
        "source": "pitchapi",
        "season": str(season),
        "built": built,
        "matches": len(shots_cache["matches"]),
        "new_matches": new_added,
        "players": len(out),
        "unmatched": len(us_like) - len(mapping),
        "last4_from_gw": cur_gw - 3,
        "overrides": len(overrides),
        "rejected": len(rejected),
        "cc_ambiguous": 0,
        "cc_no_code": 0,
        "kp_no_cc": sum(1 for r in out.values() if r["kp"] >= 3 and r["cc"] == 0),
        "unrated_matches": sum(1 for mm in meta_cache["matches"].values() if mm.get("ppda") is None),
        "quota_remaining": client.quota_remaining,
    }
    teams_out = {str(t): {k: round(v, 2) for k, v in d.items()} for t, d in team_sp.items() if t}

    ppda_teams = build_ppda_teams(meta_cache["matches"], team_lookup)
    if ppda_teams:
        us.save_ppda(season, ppda_teams, 0, args.dry_run)
        meta["ppda_teams"] = len(ppda_teams)
    else:
        problems.append("PPDA not updated: no rated matches with defending/PPDA data")

    idm = us.id_map_doc(season, us_like, title_to_fpl, mapping, rejected, overrides)
    idm["meta"]["source"] = "pitchapi"
    for u in idm["unmatched"]:
        print(f"PitchAPI unmatched: {u['name']} ({u['team']}, {u['mins']}'): {u['reason']}")
    meta["unmapped_pct"] = idm["meta"]["unmapped_pct"]

    write_players = True
    if idm["meta"]["unmapped_pct"] > us.UNMAPPED_MAX_PCT:
        problems.append(
            f"{idm['meta']['unmapped']} of {idm['meta']['active']} active PitchAPI players "
            f"({idm['meta']['unmapped_pct']}%) have no FPL id (limit {us.UNMAPPED_MAX_PCT}%): mapping and "
            f"fpl_players.json not replaced"
        )
        write_players = False
    meta["error"] = {"at": built, "message": "; ".join(problems)[:400]} if problems else None

    if args.dry_run:
        print("pitchapi: dry run, nothing written")
    elif write_players:
        us.save_json(os.path.join(OUTDIR, "id_map.json"), idm)
        us.save_json(os.path.join(OUTDIR, "fpl_players.json"), {"meta": meta, "players": out, "teams": teams_out})
    else:
        us.record_error(meta["error"]["message"], False)

    print(meta)
    for p in problems:
        print("pitchapi:", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
