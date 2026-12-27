#!/usr/bin/env python3
"""FL-388: rebuild the model's own team (follow_model.py) for the gameweeks before the live build planned it, into
follow_seed.json.

    python3 tools/follow_rebuild.py 8122679 18      # GW10 up to GW18

It starts from your 15 before GW10 and, for each gameweek, uses only what was known at that deadline: every player's xP,
expected minutes, status and chance as saved in history/deadline_gwN.json and proj_gwN.json, and FPL's price that week
(element-summary). Two things are of today, not of then, and the page calls these weeks "rebuilt": the planner's rules,
and each player's club. A player with no saved xP can't be bought.
Two approximations: "can be bought" uses his saved expected minutes (over 10) for the model's own base minutes, which weren't
saved, and a price for a gameweek FPL has no row for is his last one before it.
Missing: a gameweek with no saved snapshot, or an owned player with no price, stops the script.
"""
import concurrent.futures
import json
import os
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import follow_model  # noqa: E402
import optimise  # noqa: E402
from fplmodel import POS  # noqa: E402

API = "https://fantasy.premierleague.com/api"


def get(path):
    for wait in (2, 5, 10, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(API + path, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
                return json.load(r)
        except OSError:
            if wait is None:
                raise
            time.sleep(wait)


def snapshot(kind, gw):
    with open(os.path.join(ROOT, "history", f"{kind}_gw{gw}.json")) as f:
        return json.load(f)


def main(team, last_gw):
    first = follow_model.START_GW
    boot = get("/bootstrap-static/")
    elements = {e["id"]: e for e in boot["elements"]}
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        rows = pool.map(lambda i: (i, get(f"/element-summary/{i}/")["history"]), elements)
        prices = {i: {r["round"]: r["value"] / 10 for r in h} for i, h in rows}
    coming = next((e["id"] for e in boot["events"] if e["is_next"]), None)

    def price(i, gw):
        if gw == coming:
            return elements[i]["now_cost"] / 10
        past = [g for g in prices[i] if g <= gw]
        return prices[i][max(past)] if past else None

    # your squad before START_GW: what you paid is the latest transfer in (Free Hit moves don't last), or the GW1 price
    start = snapshot("deadline", first)
    free_hits = {c["event"] for c in get(f"/entry/{team}/history/")["chips"] if c["name"] == "freehit"}
    moves = [t for t in get(f"/entry/{team}/transfers/") if t["event"] < first and t["event"] not in free_hits]
    buy = {}
    for i in start["squad"]:
        ins = [t for t in moves if t["element_in"] == i]
        buy[str(i)] = max(ins, key=lambda t: t["time"])["element_in_cost"] / 10 if ins else price(i, 1)
    prev = {"squad": start["squad"], "buy": buy, "bank": start["bank"], "ft_next": start["ft"]}

    weeks = []
    for gw in range(first, last_gw + 1):
        snap, flags = snapshot("deadline", gw), snapshot("proj", gw)["players"]
        gws = snap["plan_gws"]
        players = {}
        for i in {int(k) for k in snap["xp"]} | set(prev["squad"]):
            cost = price(i, gw) if i in elements else None
            if cost is None:
                continue   # not in the game yet; plan_week raises if the team owns him
            key = str(i)
            _, _, status, chance = flags.get(key) or (0, 0, "a" if key in snap["xp"] else "u", None)
            mins = (snap["mins"].get(key) or [None, None, None])[2] or 0
            players[i] = {"pos": POS[elements[i]["element_type"]], "team": elements[i]["team"], "price": cost,
                          "xp": dict(zip(gws, snap["xp"].get(key) or [0.0] * len(gws))),
                          "ok": key in snap["xp"] and status in ("a", "d") and mins > 10,
                          "p10": {}, "nailed": 100, "out": optimise.no_chance(status, chance)}
        prev = follow_model.plan_week(gw, gws, players, prev, "rebuilt", snap["built"], time_limit=60)
        weeks.append(prev)
        print(f"GW{gw}: {prev['plan']}, out {prev['out']}, in {prev['in']}, captain {prev['captain']}, £{prev['bank']}m, {prev['ft_next']} FT next")
    with open(os.path.join(ROOT, "follow_seed.json"), "w") as f:
        json.dump({"_about": "The model's own team before the live build planned it: tools/follow_rebuild.py (FL-388).", "weeks": weeks}, f, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]))
