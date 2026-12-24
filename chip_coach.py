"""Chip Coach (FL-364): play or hold each chip this gameweek, and the team for it.

One set of rules, used by both the season replay (strategy_replay.choose_chip, --chips solver) and the live build
(build.py coach_chips), so the site can't drift from what was tested. Each chip's projected gain this gameweek is
compared with its hold value (GLOSSARY): the points worth waiting for, higher while more of its window is left and
higher again when a double or blank is already confirmed later in it.

  Triple Captain  gain = the captain's xP (one more helping)
  Bench Boost     gain = the bench's xP
  Free Hit        gain = the best one-week team's xP less the recommended plan's this week
  Wildcard        gain = the best new squad's value over the plan less the recommended plan's value. Not in the first
                  two gameweeks of its window

The Wildcard and Bench Boost are weighed as a pair (pair_rules, FL-367): the Bench Boost follows the Wildcard, whose new
team has a playing bench. At most one chip a week: the one furthest above its hold value. A chip that would otherwise be lost (as many chips
expire together as gameweeks are left) is played whatever its gain.

Missing / late / ambiguous input (nothing is guessed):
  - doubles and blanks count only once they are in the fixture list; the cup forecast (cup_blanks.py) is never used
  - no plan for this gameweek: advise() says so and gives no advice
  - no team found for a Wildcard or Free Hit: that chip has gain None, is never recommended and says why
  - a chip whose window hasn't opened is "locked": no gain is shown for it
"""
import math

import optimise

KIND = {"wildcard": "WC", "freehit": "FH", "bboost": "BB", "3xc": "TC"}   # FPL's chip names
# Hold values: "big" = 4+ clubs already known to double (Free Hit: blank) later in the window, "some" = 2 or 3 clubs,
# else base + per_week for each gameweek left in the window. Replayed over GW20-38 of 2024/25 and 2025/26
# (docs/model-log.md, FL-157 "off", FL-364). Fitted hold values did not carry from one season to the next (FL-157).
HOLD = {"TC": {"big": 13.0, "some": 10.5, "base": 7.0, "per_week": 0.15},
        "BB": {"big": 20.0, "some": 16.0, "base": 11.0, "per_week": 0.25},
        "FH": {"big": 22.0, "some": 16.0, "base": 10.0, "per_week": 0.30},
        "WC": {"big": None, "some": None, "base": 15.0, "per_week": 0.30}}
WC_WAIT = 2   # gameweeks into its window before a Wildcard is considered
LIVE = frozenset(("pair",))   # FL-367: the Wildcard and Bench Boost weighed as a pair (pair_rules); replay: --chip-plan pair


def hold_value(kind, weeks_left, big=False, some=False):
    """Points to wait for before playing this chip, with weeks_left gameweeks left after this one."""
    h = HOLD[kind]
    if big and h["big"] is not None:
        return h["big"]
    if some and h["some"] is not None:
        return h["some"]
    return h["base"] + h["per_week"] * weeks_left


def later(kind, k, hi, dgw, bgw):
    """(big, some): 4+ / 2+ clubs known to double (Free Hit: blank) after GW k and by GW hi. dgw, bgw: {gw: clubs}."""
    n = max(((bgw if kind == "FH" else dgw).get(g, 0) for g in range(k + 1, hi + 1)), default=0)
    return n >= 4, n >= 2


def forced(cid, chips, k):
    """True when this chip must be played now: as many open chips expire with it as gameweeks are left."""
    hi = chips[cid][1]
    return sum(1 for lo, h in chips.values() if h == hi and lo <= k <= h) >= hi - k + 1


def new_team(pl, squad, sell, bank, gws, **kw):
    """The best 15 affordable from scratch, as a plan whose first week has the moves from your squad; None if no plan.
    Players you own cost what you'd get for selling them, as on FPL: keeping one is free however far he has risen."""
    priced = {i: dict(p, price=sell[i]) if i in sell else p for i, p in pl.items()}
    plan = optimise.solve(priced, [], {}, round(bank + sum(sell[i] for i in squad), 1), 1, gws, hit=0, ft_value=0,
                          ft_scale=None, max_moves_week=15, **kw)
    if plan:
        w = plan["weeks"][0]
        new = set(w["xi"]) | set(w["bench"])
        w["in"], w["out"] = sorted(new - set(squad)), sorted(set(squad) - new)
    return plan


def wildcard_team(pl, squad, sell, bank, gws, bench_w=optimise.WC_BENCH_W, **kw):
    return new_team(pl, squad, sell, bank, gws, freeze_after=1, wc_week=0, wc_bench_w=bench_w, **kw)


def free_hit_team(pl, squad, sell, bank, gw, **kw):
    return new_team(pl, squad, sell, bank, [gw], **kw)


def bench_xp(pl, week):
    return sum(pl[i]["xp"].get(week["gw"], 0.0) for i in week["bench"])


def pair_rules(rows, chips, k, pl, base_plan, ft, dgw, bgw, wildcard_bb, last_wildcard, kind_of):
    """FL-367: the Wildcard and Bench Boost weighed as one move. Changes rows in place.
    - Both open: the Bench Boost waits for the Wildcard (waits), unless it would be lost. The Wildcard's team is built with
      a Bench Boost in the best later week of the plan (bb_gw), and is also played when that pair beats both hold values
      added up (pair). A double inside the plan is already in the pair's gain, so only later ones raise the hold value.
    - Wildcard played within the plan's length: the Bench Boost goes in the week with the best projected bench of the
      gameweeks left in that stretch (best_gw), unless a big double is confirmed after them.
    wildcard_bb(j): the Wildcard team with a Bench Boost in plan week j, or None. None for every j (no team found, or the
    season's last gameweek): the Wildcard is weighed on its own."""
    n, gws = len(base_plan["weeks"]), [w["gw"] for w in base_plan["weeks"]]
    wc = next((r for r in rows if r["kind"] == "WC"), None)
    bb = next((r for r in rows if r["kind"] == "BB"), None)
    if bb is None or bb["forced"]:
        return
    hi_bb = chips[bb["id"]][1]
    if any(kind_of(c) == "WC" and lo <= hi_bb and hi >= k for c, (lo, hi) in chips.items()):
        bb.update(hold=math.inf, waits=True)
        if wc is None or wc["early"]:
            return
        plans = {j: p for j, p in ((j, wildcard_bb(j)) for j in range(1, n)) if p}
        if not plans:
            return
        j = max(plans, key=lambda x: plans[x]["xp_total"])
        gain = plans[j]["xp_total"] + optimise.ft_bonus(min(5, ft)) - base_plan["value"]
        bar = 0.0 if wc["forced"] else wc["hold"] + hold_value("BB", hi_bb - k, *later("BB", gws[-1], hi_bb, dgw, bgw))
        wc.update(plan=plans[j], bb_gw=gws[j])
        if wc["gain"] is None or gain - bar > wc["gain"] - wc["hold"]:
            wc.update(gain=gain, hold=bar, pair=True)
        return
    if last_wildcard is not None and k <= last_wildcard + n - 1:
        left = [w for w in base_plan["weeks"] if w["gw"] <= min(last_wildcard + n - 1, hi_bb)]
        if not later("BB", left[-1]["gw"], hi_bb, dgw, bgw)[0]:
            best = max(left, key=lambda w: bench_xp(pl, w))   # a tie goes to the earlier week
            bb.update(best_gw=best["gw"], hold=0.0 if best["gw"] == k else math.inf)


def weigh(chips, k, pl, base_plan, ft, dgw, bgw, wildcard, free_hit, kind_of=KIND.get, hold=None, skip=None,
          rules=frozenset(), wildcard_bb=None, last_wildcard=None):
    """One row per chip open in GW k: {id, kind, forced, early, gain, hold, plan}.
    chips: {id: (first gw, last gw)} still unplayed. wildcard / free_hit: functions giving that team's plan or None.
    hold(kind, weeks_left, big, some) and skip(id, kind, forced): the replay's variants. rules: LIVE for the
    site; none for the rules before FL-367. "pair" needs wildcard_bb and the gameweek the last Wildcard was played (None: not yet)."""
    w0, rows = base_plan["weeks"][0], []
    for cid, (lo, hi) in chips.items():
        if not lo <= k <= hi:
            continue
        kind, must = kind_of(cid), forced(cid, chips, k)
        if skip and skip(cid, kind, must):
            continue
        row = {"id": cid, "kind": kind, "forced": must, "early": False, "gain": None, "hold": None, "plan": None}
        rows.append(row)
        if kind == "WC" and k < lo + WC_WAIT and not must:
            row["early"] = True
            continue
        if kind == "TC":
            row["plan"], row["gain"] = base_plan, pl[w0["captain"]]["xp"].get(k, 0.0)
        elif kind == "BB":
            row["plan"], row["gain"] = base_plan, bench_xp(pl, dict(w0, gw=k))
        elif kind == "FH":
            row["plan"] = free_hit()
            if row["plan"]:
                row["gain"] = row["plan"]["weeks"][0]["xp"] - (w0["xp"] - optimise.HIT * w0["hits"])
        elif kind == "WC":
            row["plan"] = wildcard()
            if row["plan"]:
                row["gain"] = row["plan"]["xp_total"] + optimise.ft_bonus(min(5, ft)) - base_plan["value"]
        row["hold"] = 0.0 if must else (hold or hold_value)(kind, hi - k, *later(kind, k, hi, dgw, bgw))
    if "pair" in rules:
        pair_rules(rows, chips, k, pl, base_plan, ft, dgw, bgw, wildcard_bb, last_wildcard, kind_of)
    return rows


def pick(rows, key=lambda r: r["gain"] - r["hold"]):
    """The chip to play this gameweek, or None to hold them all."""
    rows = [r for r in rows if r["gain"] is not None]
    must = [r for r in rows if r["forced"]]
    clear = must or [r for r in rows if r["gain"] > r["hold"]]
    return max(clear, key=key) if clear else None


def calendar(season_gws):
    """({gw: clubs doubling}, {gw: clubs blanking}) from build.py's season_gws (the fixture list as it stands)."""
    return {r["gw"]: len(r["doubles"]) for r in season_gws}, {r["gw"]: len(r["blanks"]) for r in season_gws}


def advise(k, chips, pl, squad, sell, bank, ft, base_plan, season_gws, last_free_hit=None):
    """The live build's advice for GW k. chips: build.py's chip rows. Returns {gw, play, rows, missing}: play is the
    key of the chip to play or None; missing says why there's no advice at all."""
    out = {"gw": k, "play": None, "rows": [], "missing": None}
    open_ = {(c["key"], c["from"]): (c["from"], c["to"]) for c in chips if c["available"]}
    if not base_plan:
        out["missing"] = "no plan for this gameweek"
        return out
    dgw, bgw = calendar(season_gws)
    gws = [w["gw"] for w in base_plan["weeks"]]
    # FPL doesn't allow Free Hits in consecutive gameweeks (GW19 then GW20)
    blocked = {c for c in open_ if c[0] == "freehit" and last_free_hit is not None and last_free_hit == k - 1}
    rows = weigh({c: w for c, w in open_.items() if c not in blocked}, k, pl, base_plan, ft, dgw, bgw, lambda: wildcard_team(pl, squad, sell, bank, gws),
                 lambda: free_hit_team(pl, squad, sell, bank, k), kind_of=lambda c: KIND[c[0]], rules=LIVE,
                 wildcard_bb=lambda j: wildcard_team(pl, squad, sell, bank, gws, bb_week=j),
                 last_wildcard=max((c["used"] for c in chips if c["key"] == "wildcard" and c["used"]), default=None))
    best = pick(rows)
    out["play"] = best["id"][0] if best else None
    done = {r["id"]: r for r in rows}
    for cid, (lo, hi) in sorted(open_.items(), key=lambda x: (x[0][1], list(KIND).index(x[0][0]))):
        r = done.get(cid)
        big, some = later(KIND[cid[0]], k, hi, dgw, bgw)
        row = {"key": cid[0], "from": lo, "to": hi, "gain": None, "hold": None, "forced": bool(r and r["forced"]),
               "later": None, **{x: r[x] for x in ("waits", "bb_gw", "pair", "best_gw") if r and r.get(x)}}
        if HOLD[KIND[cid[0]]]["big"] is not None:   # a Wildcard's hold value doesn't depend on doubles
            row["later"] = "big" if big else "some" if some else None
        if cid in blocked:
            row["state"] = "blocked"
        elif not r:
            row["state"] = "locked"
        elif r["early"]:
            row.update(state="early", opens=lo + WC_WAIT)
        elif r["gain"] is None:
            row["state"] = "no_team"
        else:
            row.update(state="play" if r is best else "hold", gain=round(r["gain"], 1),
                       hold=None if math.isinf(r["hold"]) else round(r["hold"], 1))   # None: waiting on waits / best_gw
            if r["kind"] in ("WC", "FH"):
                w = r["plan"]["weeks"][0]
                row["team"] = {**{x: w[x] for x in ("xi", "bench", "captain", "vice", "in", "out", "bank")},
                               "xp": round(w["xp"], 1)}
        out["rows"].append(row)
    return out
