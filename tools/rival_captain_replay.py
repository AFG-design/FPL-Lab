#!/usr/bin/env python3
"""FL-308: does a rival-aware captain raise your chance of finishing above a mini-league rival?

Runs the test pre-registered in docs/fl-308-preregistration.md (read it first; this file follows it, it doesn't
redefine it). Real 2026/27 managers in the owner's mini-leagues of up to 70 members, real picks for GW8-16, the site's
saved pre-deadline xP (history/proj_gw{g}.json) and real points (raw/live{g}.json). Only the captain changes; squads,
transfers, hits, chips and bench are as each manager played them.

    python3 tools/rival_captain_replay.py --cache /path/to/cache          # fetches picks once, then reads the cache
    python3 tools/rival_captain_replay.py --cache DIR --gws 17-24          # the forward check, once those are played

Fetches (public FPL API, cached as JSON in --cache, never committed): league standings, each manager's history and
picks. Other managers' picks are public FPL data, but they stay out of the repo.

Missing / late / ambiguous (as pre-registered): a manager with any GW's picks or history missing is left out of every
pair and counted; a GW with no projection file stops the tool (no silent skip); a player missing from a projection file
counts as 0 xP; ties at the end of a stretch count as not ahead under both policies. If the policy's captain didn't
play, the armband passes to the highest-xP other XI player who did (the same rule for both policies).
"""
import argparse
import json
import os
import random
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://fantasy.premierleague.com/api"
MAX_MEMBERS = 70
STRETCH = 4
TS = (0.5, 1.0)


def get(path, cache, name):
    f = os.path.join(cache, name)
    if os.path.exists(f):
        return json.load(open(f))
    for i in range(4):
        try:
            req = urllib.request.Request(API + path, headers={"User-Agent": "Mozilla/5.0 fpl-lab"})
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.load(r)
            json.dump(d, open(f, "w"))
            time.sleep(0.15)
            return d
        except urllib.error.HTTPError as ex:
            if ex.code == 404:
                return None
            time.sleep(2 + 3 * i)
        except Exception:
            time.sleep(2 + 3 * i)
    return None


def league_members(lid, cache):
    out, page = [], 1
    while True:
        d = get(f"/leagues-classic/{lid}/standings/?page_standings={page}", cache, f"league_{lid}_{page}.json")
        if d is None:
            raise SystemExit(f"league {lid}: standings didn't load")
        out += [r["entry"] for r in d["standings"]["results"]]
        if not d["standings"]["has_next"]:
            return out
        page += 1


def load_xp(gws):
    xp = {}
    for g in gws:
        f = os.path.join(ROOT, "history", f"proj_gw{g}.json")
        if not os.path.exists(f):
            raise SystemExit(f"no projection file for GW{g} ({f}): not used, stopping (pre-registered)")
        xp[g] = {int(k): v[0] for k, v in json.load(open(f))["players"].items()}
    return xp


def load_live(gws):
    live = {}
    for g in gws:
        d = json.load(open(os.path.join(ROOT, "raw", f"live{g}.json")))
        live[g] = {e["id"]: (e["stats"]["total_points"], e["stats"]["minutes"]) for e in d["elements"]}
    return live


def manager_weeks(entry, gws, cache, live):
    """{g: (xi, bench, base_real_pts_without_captain_bonus, cap_mult)} and total before gws[0]; None if anything's missing."""
    h = get(f"/entry/{entry}/history/", cache, f"hist_{entry}.json")
    if not h:
        return None
    hist = {r["event"]: r for r in h.get("current", [])}
    if gws[0] - 1 not in hist and gws[0] != 1:
        return None
    before = hist[gws[0] - 1]["total_points"] if gws[0] > 1 else 0
    weeks = {}
    for g in gws:
        p = get(f"/entry/{entry}/event/{g}/picks/", cache, f"picks_{entry}_{g}.json")
        if not p or g not in hist:
            return None
        picks = sorted(p["picks"], key=lambda r: r["position"])
        xi = [r["element"] for r in picks[:11]]
        bench = [r["element"] for r in picks[11:]]
        cap = next(r for r in picks if r["is_captain"])
        vice = next((r for r in picks if r["is_vice_captain"]), None)
        mult = cap["multiplier"] if cap["multiplier"] > 1 else (3 if p.get("active_chip") == "3xc" else 2)
        real = hist[g]["points"] - hist[g]["event_transfers_cost"]
        # the real captain bonus, by FPL's armband rule (captain, else vice if he played)
        cp, cm = live[g].get(cap["element"], (0, 0))
        if cm > 0:
            bonus = cp * (mult - 1)
        elif vice and live[g].get(vice["element"], (0, 0))[1] > 0:
            bonus = live[g][vice["element"]][0] * (mult - 1)
        else:
            bonus = 0
        weeks[g] = {"xi": xi, "bench": bench, "no_cap": real - bonus, "mult": mult, "real": real}
    return before, weeks


def cap_bonus(w, cap, xp_g, live_g):
    """The policy captain's bonus: his real points x (mult-1); if he didn't play, the highest-xP other XI player who did."""
    if live_g.get(cap, (0, 0))[1] > 0:
        return live_g[cap][0] * (w["mult"] - 1)
    others = sorted((i for i in w["xi"] if i != cap and live_g.get(i, (0, 0))[1] > 0), key=lambda i: -xp_g.get(i, 0.0))
    return live_g[others[0]][0] * (w["mult"] - 1) if others else 0


def base_cap(xi, xp_g):
    return max(xi, key=lambda i: (xp_g.get(i, 0.0), -i))


def rival_cap(w_a, w_b, gap, t, xp_g):
    xi = w_a["xi"]
    best = base_cap(xi, xp_g)
    floor = xp_g.get(best, 0.0) - t
    ok = [i for i in sorted(xi, key=lambda i: (-xp_g.get(i, 0.0), i)) if xp_g.get(i, 0.0) >= floor]
    b_xi = set(w_b["xi"])
    if gap < 0:
        diff = [i for i in ok if i not in b_xi]
        return diff[0] if diff else best
    b_cap = base_cap(w_b["xi"], xp_g)
    if b_cap in ok:
        return b_cap
    cover = [i for i in ok if i in b_xi]
    return cover[0] if cover else best


def run(gws, cache):
    xp, live = load_xp(gws), load_live(gws)
    crowd = json.load(open(os.path.join(ROOT, "crowd", "latest.json")))
    leagues = [l for l in crowd["leagues"] if l["size"] <= MAX_MEMBERS]
    members = {l["id"]: league_members(l["id"], cache) for l in leagues}
    data, dropped = {}, set()
    for lid, ms in members.items():
        for e in ms:
            if e in data or e in dropped:
                continue
            r = manager_weeks(e, gws, cache, live)
            if r is None:
                dropped.add(e)
            else:
                data[e] = r
    print(f"leagues {len(leagues)} ({', '.join(str(len(m)) for m in members.values())} members); managers "
          f"{len(data)} kept, {len(dropped)} left out (picks or history missing)")
    pairs = sorted({(a, b) for ms in members.values() for a in ms for b in ms
                    if a != b and a in data and b in data})
    print(f"ordered pairs: {len(pairs)}")

    def score(a, b, start, n, policy, t=None):
        """A's and B's totals at the end of gws[start:start+n] from their real totals before it; B plays Base."""
        # pre-registered: each stretch starts from the managers' REAL season totals before it
        ta = data[a][0] + sum(data[a][1][g]["real"] for g in gws[:start])
        tb = data[b][0] + sum(data[b][1][g]["real"] for g in gws[:start])
        pts_a = 0
        for g in gws[start:start + n]:
            wa, wb = data[a][1][g], data[b][1][g]
            c = base_cap(wa["xi"], xp[g]) if policy == "base" else rival_cap(wa, wb, ta - tb, t, xp[g])
            ga = wa["no_cap"] + cap_bonus(wa, c, xp[g], live[g])
            gb = wb["no_cap"] + cap_bonus(wb, base_cap(wb["xi"], xp[g]), xp[g], live[g])
            ta, tb, pts_a = ta + ga, tb + gb, pts_a + ga
        return ta - tb, pts_a

    def table(stretches, label):
        rows = []   # (a, start_gap, base_ahead, {t: ahead}, base_pts, {t: pts}, n)
        for a, b in pairs:
            for s, n in stretches:
                g0, _ = score(a, b, s, 0, "base")
                gb, pb = score(a, b, s, n, "base")
                ah, pt = {}, {}
                for t in TS:
                    gr, pr = score(a, b, s, n, "rival", t)
                    ah[t], pt[t] = gr > 0, pr
                rows.append((a, g0, gb > 0, ah, pb, pt, n))
        print(f"\n== {label}: {len(rows)} pair-stretches ==")
        mgrs = sorted({r[0] for r in rows})
        by_m = {m: [r for r in rows if r[0] == m] for m in mgrs}
        rng = random.Random(1)
        for t in TS:
            for split, keep in (("all", lambda r: True), ("behind", lambda r: r[1] < 0), ("ahead/level", lambda r: r[1] >= 0)):
                sel = [r for r in rows if keep(r)]
                if not sel:
                    continue
                def stat(rs):
                    d = sum(r[3][t] - r[2] for r in rs) / len(rs)
                    c = sum((r[5][t] - r[4]) / r[6] for r in rs) / len(rs)
                    return d, c
                d, c = stat(sel)
                boots = []
                for _ in range(2000):
                    rs = [r for m in (rng.choice(mgrs) for _ in mgrs) for r in by_m[m] if keep(r)]
                    if rs:
                        boots.append(stat(rs)[0])
                boots.sort()
                lo, hi = boots[int(0.025 * len(boots))], boots[int(0.975 * len(boots)) - 1]
                base_p = sum(r[2] for r in sel) / len(sel)
                changed = sum(1 for r in sel if r[3][t] != r[2])
                print(f"T={t:<3} {split:<11} n={len(sel):5d}  P(ahead) base {base_p:.3f}  diff {d:+.4f} [{lo:+.4f}, {hi:+.4f}]"
                      f"  outcome flips {changed}  pts/GW {c:+.3f}")

    starts = [i for i in range(len(gws) - STRETCH + 1) if gws[i] <= 13] if gws[0] == 8 else list(range(len(gws) - STRETCH + 1))
    table([(s, STRETCH) for s in starts], f"primary: {STRETCH}-GW stretches starting GW{gws[starts[0]]}-{gws[starts[-1]]}")
    table([(0, len(gws))], f"secondary: GW{gws[0]}-{gws[-1]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--gws", default="8-16")
    args = ap.parse_args()
    lo, hi = (int(x) for x in args.gws.split("-"))
    os.makedirs(args.cache, exist_ok=True)
    run(list(range(lo, hi + 1)), args.cache)


if __name__ == "__main__":
    sys.exit(main())
