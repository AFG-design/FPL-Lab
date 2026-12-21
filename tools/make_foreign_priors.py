#!/usr/bin/env python3
"""FL-334: Build league-discounted foreign-league priors for Premier League newcomers via PitchAPI.

Fetches previous-season match player stats from PitchAPI for Championship promoted clubs and the
top-4 European feeder leagues (LaLiga, Bundesliga, Serie A, Ligue 1), matches players who lack a
Premier League prior (<90 mins in priors.json) by PitchAPI player ID (`pa_id`), applies league
translation multipliers, and writes `understat/foreign_priors.json`.

Usage:
    PITCHAPI_KEY=... python3 tools/make_foreign_priors.py --season 2025/2026
"""
import argparse
import concurrent.futures
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import pitchapi

LEAGUES = [
    ("Championship", "l_4DWyTT"),
    ("Bundesliga", "l_1Isor4"),
    ("LaLiga", "l_0ErfuF"),
    ("SerieA", "l_0ALvwF"),
    ("Ligue1", "l_3FJFUl"),
]

MULT = {
    "LaLiga": 0.90,
    "SerieA": 0.88,
    "Bundesliga": 0.85,
    "Ligue1": 0.80,
    "Championship": 0.77,
}
DC_MULT = 0.95
MIN_FOREIGN_MINS = 180.0
CAP_MINS = 1800.0


def _extract_stat(stats_blocks, stat_key):
    for blk in stats_blocks or []:
        for _, v in (blk.get("stats") or {}).items():
            if v.get("key") == stat_key:
                val = (v.get("stat") or {}).get("value")
                return float(val) if val is not None else 0.0
    return 0.0


def build_foreign_priors(season, api_key, workers=10, out_path=None):
    out_path = out_path or os.path.join(HERE, "understat", "foreign_priors.json")
    priors = json.load(open(os.path.join(HERE, "priors.json")))["players"]
    fpl_pa = json.load(open(os.path.join(HERE, "understat", "fpl_players.json")))["players"]
    boot = json.load(open(os.path.join(HERE, "raw", "bootstrap.json")))
    by_id = {e["id"]: e for e in boot["elements"]}
    pl_team_names = {t["name"] for t in boot["teams"]}

    target_pa = {}
    for pid, fpd in fpl_pa.items():
        if priors.get(pid, {}).get("mins", 0) >= 90:
            continue
        pa_id = fpd.get("pa_id")
        if pa_id:
            target_pa[pa_id] = pid

    client = pitchapi.PitchAPIClient(api_key)
    agg = {}
    for lname, lid in LEAGUES:
        res = client.get(f"/v1/leagues/{lid}/matches?season={season}")
        matches = (res or {}).get("matches", [])
        fin = [m for m in matches if m.get("status") == "finished"]
        if lname == "Championship":
            fin = [
                m for m in fin
                if ((m.get("home_team") or {}).get("name") in pl_team_names)
                or ((m.get("away_team") or {}).get("name") in pl_team_names)
            ]

        def _fetch(m):
            cl = pitchapi.PitchAPIClient(api_key)
            return cl.get(f"/v1/matches/{m['id']}/players")

        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            for pl in ex.map(_fetch, fin):
                if not isinstance(pl, list):
                    continue
                for row in pl:
                    pa_id = (row.get("player") or {}).get("id")
                    if pa_id not in target_pa:
                        continue
                    st = row.get("stats") or []
                    mins = _extract_stat(st, "minutes_played")
                    if mins <= 0:
                        continue
                    rec = agg.setdefault(
                        pa_id,
                        {"league": lname, "mins": 0.0, "xg": 0.0, "xa": 0.0, "cbit": 0.0, "cbitr": 0.0},
                    )
                    rec["mins"] += mins
                    rec["xg"] += _extract_stat(st, "expected_goals")
                    rec["xa"] += _extract_stat(st, "expected_assists")
                    cbit = (
                        _extract_stat(st, "clearances")
                        + _extract_stat(st, "shot_blocks")
                        + _extract_stat(st, "interceptions")
                        + _extract_stat(st, "matchstats.headers.tackles")
                    )
                    rec["cbit"] += cbit
                    rec["cbitr"] += cbit + _extract_stat(st, "recoveries")

    players = {}
    for pa_id, rec in agg.items():
        if rec["mins"] < MIN_FOREIGN_MINS:
            continue
        pid = target_pa[pa_id]
        e = by_id.get(int(pid))
        if not e:
            continue
        pos = e["element_type"]
        m_att = MULT.get(rec["league"], 0.80)
        dc_raw = (rec["cbit"] if pos == 2 else rec["cbitr"]) * 90.0 / rec["mins"]
        players[pid] = {
            "league": rec["league"],
            "mins": round(min(CAP_MINS, rec["mins"]), 1),
            "xg90": round((rec["xg"] * 90.0 / rec["mins"]) * m_att, 4),
            "xa90": round((rec["xa"] * 90.0 / rec["mins"]) * m_att, 4),
            "dc90": round(dc_raw * DC_MULT, 4),
        }

    doc = {
        "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "season": season,
        "source": "pitchapi",
        "multipliers": MULT,
        "dc_multiplier": DC_MULT,
        "players": players,
    }
    with open(out_path, "w") as f:
        json.dump(doc, f, indent=2, sort_keys=True)
    return doc


def main():
    ap = argparse.ArgumentParser(description="Build foreign-league priors for PL newcomers via PitchAPI.")
    ap.add_argument("--season", default="2025/2026", help="Previous PitchAPI season (e.g. 2025/2026)")
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--out", default=os.path.join(HERE, "understat", "foreign_priors.json"))
    args = ap.parse_args()
    key = os.environ.get("PITCHAPI_KEY") or os.environ.get("PITCHAPI_API_KEY")
    if not key:
        raise SystemExit("PITCHAPI_KEY is required")
    doc = build_foreign_priors(args.season, key, workers=args.workers, out_path=args.out)
    print(f"Wrote {args.out} with {len(doc['players'])} newcomers ({args.season})")


if __name__ == "__main__":
    main()
