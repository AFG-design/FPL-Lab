#!/usr/bin/env python3
"""FL-358: how likely each Premier League match is to be moved for the League Cup final and the FA Cup semi-finals.

A league match is moved when either club is in that weekend's cup match, so both clubs blank that gameweek and get a
double in another. FPL only confirms it once the clubs are known. This works out the chances before that, for the Chips
page. It never changes xP or the planner's fixture list.

How: every club in the four English divisions gets a strength rating (Elo) from league and cup results; the cup ties
still to play are then played out SIMS times from the draw as it stands. Later draws are random, as in real life.
Checked on 212 past cup ties and both past seasons by tools/cup_blanks_eval.py (docs/roadmap-status.md, 24 Dec 2026).

Sources (free, no key): football-data.co.uk league results; ESPN's public API (FA Cup and League Cup ties), which is
undocumented and can change without notice.

Missing, late or ambiguous:
  - a source fails: the last forecast is kept and the error is saved in meta.error (Health page warning);
  - the final's or semi-finals' date isn't in DATES for this season (ESPN lists it only once drawn): that weekend is
    left out and named in meta.missing, never guessed;
  - ESPN has no full draw (FA Cup third round, League Cup semi-finals): that weekend is left out and named in
    meta.missing;
  - FPL has moved a match: it's no longer in that gameweek's fixtures, so the forecast stops listing it;
  - a round ESPN has only part of: the last full round is used and the next draw stays random;
  - a club outside the four divisions starts at the non-league rating.
"""
import csv
import datetime as dt
import io
import json
import math
import os
import random
import sys
from collections import Counter

import odds
from slot_minutes import get_json, save_json

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "cup_blanks", "forecast.json")
ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer"
FA, LC = "eng.fa", "eng.league_cup"
MAX_AGE_H = 20      # cup news changes by the day, not the hour
SIMS = 20000

# Published dates, by the season's first year. FA Cup: thefa.com round dates. League Cup final: ESPN, 24 Dec 2026 (the
# EFL's own page still said to be confirmed). Add next season's when they come out.
DATES = {2026: {"league_cup_final": "2027-03-21", "fa_cup_semis": "2027-04-24"}}
NAMES = {"league_cup_final": "League Cup final", "fa_cup_semis": "FA Cup semi-finals"}

# Elo: starting rating by division, points at stake per match, home advantage. Ordinary values, not fitted to the check.
START = {"E0": 1700, "E1": 1500, "E2": 1370, "E3": 1270}
NON_LEAGUE = 1100
K, HOME = 24, 55
LEG_GOAL = 110      # rating points one goal of first-leg lead is worth in the second leg of a semi-final
TWO_LEGS = 1.35     # the better club wins over two legs more often than in one match

ROUNDS = {"third-round": 32, "fourth-round": 16, "fifth-round": 8, "quarterfinals": 4, "semifinals": 2}
ALIAS = {"AFC Bournemouth": "Bournemouth", "Bristol Rovers": "Bristol Rvs", "Manchester City": "Man City",
         "Manchester United": "Man United", "Nottingham Forest": "Nott'm Forest", "Peterborough United": "Peterboro",
         "Queens Park Rangers": "QPR", "Sheffield Wednesday": "Sheffield Weds", "West Bromwich Albion": "West Brom",
         "Wolverhampton Wanderers": "Wolves"}


def club(name, league):
    """ESPN's club name as football-data writes it; a club outside the four divisions keeps ESPN's name."""
    if name in ALIAS or name in league or name == "Oxford City":
        return ALIAS.get(name, name)
    return max((c for c in league if name.startswith(c + " ")), key=len, default=name)


def league_results(text, div):
    """[(date, division, home, away, home goals, away goals)] from one football-data.co.uk season file."""
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        if r.get("FTHG") in (None, "") or r.get("FTAG") in (None, ""):
            continue
        d = dt.datetime.strptime(r["Date"], "%d/%m/%Y" if len(r["Date"]) == 10 else "%d/%m/%y")
        out.append((d.strftime("%Y-%m-%d"), div, r["HomeTeam"], r["AwayTeam"], int(r["FTHG"]), int(r["FTAG"])))
    return out


def cup_ties(events, comp, league):
    """Cup matches from ESPN scoreboard events."""
    out = []
    for e in events:
        m = e["competitions"][0]
        side = {c["homeAway"]: c for c in m["competitors"]}
        h, a = side["home"], side["away"]
        out.append({"id": e["id"], "date": e["date"][:10], "comp": comp, "season": e["season"]["year"],
                    "round": e["season"].get("slug"), "h": club(h["team"]["displayName"], league),
                    "a": club(a["team"]["displayName"], league), "done": bool(e["status"]["type"].get("completed")),
                    "hg": int(h.get("score") or 0), "ag": int(a.get("score") or 0),
                    "won": "h" if h.get("winner") else "a" if a.get("winner") else None,
                    "neutral": bool(m.get("neutralSite"))})
    return out


def ratings(league, ties, before):
    """Elo ratings from every result before the date `before` (YYYY-MM-DD)."""
    games = [(d, 0, div, h, a, x, y, HOME) for d, div, h, a, x, y in league if d < before]
    games += [(t["date"], 1, None, t["h"], t["a"], t["hg"], t["ag"], 0 if t["neutral"] else HOME)
              for t in ties if t["done"] and t["date"] < before]
    R = {}
    for _, _, div, h, a, x, y, home in sorted(games, key=lambda g: g[:2]):
        for c in (h, a):
            R.setdefault(c, START.get(div, NON_LEAGUE))
        got = 1 if x > y else 0.5 if x == y else 0
        step = K * math.sqrt(math.log2(abs(x - y) + 1)) if x != y else K
        move = step * (got - win_chance(R, h, a, home))
        R[h] += move
        R[a] -= move
    return R


def win_chance(R, h, a, home=HOME):
    return 1 / (1 + 10 ** (-(R.get(h, NON_LEAGUE) + home - R.get(a, NON_LEAGUE)) / 400))


def cup_state(ties, season, before):
    """What was known before the date `before`: the FA Cup's latest full draw and its winners so far, and the League Cup
    semi-finals with their first-leg leads, or its finalists."""
    fa = {r: [t for t in ties if t["comp"] == FA and t["season"] == season and t["round"] == r] for r in ROUNDS}
    now, prev_done = None, True
    for r, n in ROUNDS.items():
        if len(fa[r]) != n or not prev_done:
            break
        now = r
        prev_done = all(t["done"] and t["won"] and t["date"] < before for t in fa[r])
    draw = [(t["h"], t["a"], t[t["won"]] if t["done"] and t["won"] and t["date"] < before else None) for t in fa[now]] if now else None
    legs = sorted((t for t in ties if t["comp"] == LC and t["season"] == season and t["round"] == "semifinals"),
                  key=lambda t: t["date"])
    semis, finalists = None, None
    if len(legs) == 4:
        semis = [(t["h"], t["a"], t["hg"] - t["ag"] if t["done"] and t["date"] < before else 0) for t in legs[:2]]
        final = [t for t in ties if t["comp"] == LC and t["season"] == season and t["round"] == "final"]
        if final and all(t["done"] and t["date"] < before for t in legs):
            finalists = [final[0]["h"], final[0]["a"]]
    return {"fa_round": now, "fa": draw, "semis": semis, "finalists": finalists}


def play(R, state, sims=SIMS, seed=0):
    """{weekend: [set of clubs in it, one per simulation]}; a weekend that can't be worked out yet is absent."""
    rng = random.Random(seed)
    out = {}
    if state["finalists"]:
        out["league_cup_final"] = [frozenset(state["finalists"])] * sims
    elif state["semis"]:
        p = [1 / (1 + 10 ** (-((R.get(h, NON_LEAGUE) - R.get(a, NON_LEAGUE)) * TWO_LEGS + LEG_GOAL * lead) / 400))
             for h, a, lead in state["semis"]]
        out["league_cup_final"] = [frozenset(h if rng.random() < q else a for (h, a, _), q in zip(state["semis"], p))
                                   for _ in range(sims)]
    if state["fa_round"] == "semifinals":
        out["fa_cup_semis"] = [frozenset(c for h, a, _ in state["fa"] for c in (h, a))] * sims
    elif state["fa"]:
        won = []
        for _ in range(sims):
            left = [w or (h if rng.random() < win_chance(R, h, a) else a) for h, a, w in state["fa"]]
            while len(left) > 4:
                rng.shuffle(left)
                left = [left[i] if rng.random() < win_chance(R, left[i], left[i + 1]) else left[i + 1]
                        for i in range(0, len(left), 2)]
            won.append(frozenset(left))
        out["fa_cup_semis"] = won
    return out


def weekend_gw(fixtures, date):
    """The gameweek whose original weekend holds this date (most kick-offs within a day of it), or None."""
    d = dt.date.fromisoformat(date)
    near = Counter(f["event"] for f in fixtures if f.get("event") and f.get("kickoff_time")
                   and abs((dt.date.fromisoformat(f["kickoff_time"][:10]) - d).days) <= 1)
    return near.most_common(1)[0][0] if near else None


def forecast(league, ties, fixtures, short, season, dates, today, sims=SIMS):
    """The file's weekends and what is missing. short: football-data club name by FPL team id."""
    clubs = play(ratings(league, ties, today), cup_state(ties, season, today), sims)
    weekends, missing = [], []
    for key, name in NAMES.items():
        date = dates.get(key)
        gw = weekend_gw(fixtures, date) if date else None
        if date and date < today:
            continue
        if not date or not gw or key not in clubs:
            missing.append(f"{name}: " + ("date not known" if not date else "no gameweek on that date" if not gw else "ESPN has no full draw yet"))
            continue
        runs = clubs[key]
        count = Counter(c for s in runs for c in s)
        matches = [{"id": f["id"], "h": f["team_h"], "a": f["team_a"],
                    "p": round(sum(short[f["team_h"]] in s or short[f["team_a"]] in s for s in runs) / len(runs), 3)}
                   for f in fixtures if f["event"] == gw]
        weekends.append({"key": key, "name": name, "date": date, "gw": gw, "matches": sorted(matches, key=lambda m: -m["p"]),
                         "clubs": {str(t): round(count[n] / len(runs), 3) for t, n in short.items() if count[n]},
                         "other": round(sum(n for c, n in count.items() if c not in short.values()) / len(runs), 3)})
    return weekends, missing


def collect(season):
    """League results and cup ties for this season and the two before it."""
    league = []
    for y in range(season - 2, season + 1):
        for div in START:
            text = odds.fetch(f"{odds.BASE}/mmz4281/{y % 100:02d}{(y + 1) % 100:02d}/{div}.csv")
            if not text or "HomeTeam" not in text[:400]:
                raise ValueError(f"football-data.co.uk: no {div} results for {y}/{(y + 1) % 100:02d}")
            league += league_results(text, div)
    names = {c for r in league for c in r[2:4]}
    ties = {}
    for comp in (FA, LC):
        for y in range(season - 1, season + 2):
            for t in cup_ties(get_json(f"{ESPN}/{comp}/scoreboard?dates={y}&limit=900").get("events") or [], comp, names):
                ties[t["id"]] = t
    if not any(t["season"] == season for t in ties.values()):
        raise ValueError(f"ESPN: no cup ties for {season}/{(season + 1) % 100:02d}")
    return league, list(ties.values())


def main():
    old = {}
    if os.path.exists(OUT):
        try:
            old = json.load(open(OUT))
        except (OSError, ValueError):
            print("cup_blanks: old forecast unreadable, starting again")
    now = dt.datetime.now(dt.timezone.utc)
    meta = old.get("meta") or {}
    if meta.get("built") and not meta.get("error") and "--force" not in sys.argv:
        if (now - dt.datetime.fromisoformat(meta["built"])).total_seconds() < MAX_AGE_H * 3600:
            print("cup_blanks: forecast is under a day old, kept")
            return
    stamp = now.replace(microsecond=0).isoformat()
    try:
        boot, fixtures = odds.fpl("/bootstrap-static/"), odds.fpl("/fixtures/")
        season = int(boot["events"][0]["deadline_time"][:4])
        fd = {s: n for n, s in odds.NAMES.items()}
        unknown = [t["short_name"] for t in boot["teams"] if t["short_name"] not in fd]
        if unknown:
            raise ValueError(f"no football-data name for {', '.join(unknown)} (odds.NAMES)")
        league, ties = collect(season)
        weekends, missing = forecast(league, ties, fixtures, {t["id"]: fd[t["short_name"]] for t in boot["teams"]}, season,
                                     DATES.get(season, {}), now.strftime("%Y-%m-%d"))
        doc = {"meta": {"built": stamp, "season": season, "missing": missing, "error": None}, "weekends": weekends}
    except Exception as ex:   # any source problem: keep the last forecast, say so
        if not old:
            old = {"meta": {"built": None, "missing": []}, "weekends": []}
        doc = {**old, "meta": {**old["meta"], "error": {"at": stamp, "message": str(ex)[:200]}}}
        print("::warning::cup_blanks:", ex)
    save_json(OUT, doc)
    for w in doc["weekends"]:
        print(f"{w['name']} GW{w['gw']}: {sum(m['p'] for m in w['matches']):.1f} matches expected to move")


if __name__ == "__main__":
    main()
