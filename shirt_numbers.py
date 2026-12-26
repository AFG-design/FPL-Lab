#!/usr/bin/env python3
"""Collect every player's shirt number from ESPN's free club squads, for the captain's shirt on Home (FL-353).

FPL's own squad_number is empty for every player. No API key or paid plan. One request per club, at most once a day
(REFRESH_HOURS), because numbers only change with transfers. Writes slot_minutes/shirt_numbers.json:
{"meta": {...}, "clubs": {FPL team id: {"fetched": ISO time, "numbers": {FPL player id: number}}}}.

Missing / late / ambiguous data. A player with no number has none in data.json, and Home shows the front of the shirt:
  - ESPN unreachable, or a club's squad empty: that club keeps its last numbers and the error is kept in meta.error.
  - An ESPN player who fits no FPL player at that club, or more than one: left out, counted in meta.unmatched.
  - No number on ESPN, or not 1-99: left out.
  - Two of a club's FPL players with one number, or two ESPN players for one FPL player: all of them left out
    (meta.clashes), never a guess.
  - Last season's file: dropped, because FPL reuses player ids.

Usage: python3 shirt_numbers.py
"""
from collections import Counter
import datetime as dt
import json
import os
import sys
import time

from slot_minutes import ESPN_BASE, OUTDIR, fpl_bootstrap, get_json, match_player_id, save_json, team_key

PATH = os.path.join(OUTDIR, "shirt_numbers.json")
REFRESH_HOURS = 20


def club_numbers(athletes, squad):
    """One club's ESPN squad -> ({FPL id: number}, unmatched, clashes). Pure."""
    hits, unmatched = [], 0
    for a in athletes or []:
        jersey = str(a.get("jersey") or "").strip()
        if not jersey.isdigit() or not 1 <= int(jersey) <= 99:
            continue
        pid = match_player_id(a.get("displayName") or a.get("fullName") or "", squad)
        if pid is None:
            unmatched += 1
        else:
            hits.append((pid, int(jersey)))
    ids, nums = Counter(p for p, _ in hits), Counter(n for _, n in hits)
    clean = {p: n for p, n in hits if ids[p] == 1 and nums[n] == 1}
    return clean, unmatched, len(hits) - len(clean)


def is_fresh(club, now):
    try:
        return now - dt.datetime.fromisoformat(club["fetched"]) < dt.timedelta(hours=REFRESH_HOURS)
    except (KeyError, TypeError, ValueError):
        return False


def main():
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    boot = fpl_bootstrap()
    first = (boot.get("events") or [{}])[0].get("deadline_time") or ""
    season = int(first[:4]) if first[:4].isdigit() else now.year
    try:
        prev = json.load(open(PATH))
        clubs = prev["clubs"] if prev["meta"]["season"] == season else {}
        meta = prev["meta"] if clubs else {}
    except (OSError, ValueError, KeyError, TypeError):
        clubs, meta = {}, {}
    due = [t for t in boot["teams"] if not is_fresh(clubs.get(str(t["id"])), now)]
    if not due:
        return 0
    unmatched, clashes, errors = 0, 0, []
    try:
        listed = get_json(f"{ESPN_BASE}/teams")["sports"][0]["leagues"][0]["teams"]
        espn = {team_key(x["team"]["displayName"]): x["team"]["id"] for x in listed}
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        espn, errors = {}, [f"club list: {exc}"]
    for t in due if espn else []:
        try:
            eid = espn[team_key(t["name"])]
            athletes = get_json(f"{ESPN_BASE}/teams/{eid}/roster").get("athletes") or []
            nums, un, cl = club_numbers(athletes, [e for e in boot["elements"] if e["team"] == t["id"]])
            if not nums:
                raise ValueError("no usable numbers")
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            errors.append(f"{t['short_name']}: {exc!r}")
            continue
        clubs[str(t["id"])] = {"fetched": now.isoformat(), "numbers": {str(p): n for p, n in sorted(nums.items())}}
        unmatched, clashes = unmatched + un, clashes + cl
        time.sleep(0.08)
    meta = {**meta, "season": season, "source": "ESPN", "built": now.isoformat(), "unmatched": unmatched, "clashes": clashes,
            "clubs": len(clubs), "players": sum(len(c["numbers"]) for c in clubs.values()),
            "error": {"at": now.isoformat(), "message": "; ".join(errors)[:240]} if errors else None}
    save_json(PATH, {"meta": meta, "clubs": clubs})
    print(f"shirt_numbers: {meta['players']} players at {len(clubs)} clubs ({unmatched} unmatched, {clashes} clashes"
          f"{', ' + meta['error']['message'] if errors else ''})")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
