"""The model's own team (FL-388): one squad that has made every move the model suggested, carried forward week to week,
so the season total shows whether obeying the model pays off. You vs the model's weekly comparison is different: it
starts again from YOUR squad every gameweek.

The team started as your 15 before GW10 (START_GW, the first deadline with the model's forecast saved), with your bank,
purchase prices and free transfers. Every gameweek it is planned like yours (optimise.strategy_plans and
optimise.recommended, the Balanced plan), makes that plan's moves for the week and keeps the result. It plays no chips.

Where the weeks come from:
  - history/follow_gwN.json: planned by the live build before the GW N deadline and rewritten each build until it, like
    deadline_gwN.json ("source": "live");
  - follow_seed.json: the weeks before this feature existed, worked out afterwards by tools/follow_rebuild.py from the
    forecasts saved before each deadline, with today's planner rules ("source": "rebuilt"; the page says so). A live
    file for the same gameweek wins.

A week: {gw, source, built, plan, ft (before its moves), out, in, hits, xi, bench, captain, vice, exp (projected points
after hits), and the state after its moves: squad, buy {player: £m paid}, bank, ft_next}.

Missing / late / ambiguous:
  - no saved week between two others (every build before that deadline failed): the team is carried over with no moves and
    the same line-up, as FPL would, marked "source": "carried", and the page and Data health say so;
  - the planner finds no plan, or a player the team owns is missing from the forecast: plan_week raises; build.py turns that
    into a Data health warning and the last file saved before that deadline stands;
  - a finished week without your points (picks not fetched) or without FPL's average: left out of every total, so the
    totals always cover the same weeks, and listed in "skipped";
  - no seed file, or a damaged one: the section is None with a warning, never a team made up from today's squad.
"""
import json
import os
import re

import fpl_score
import optimise

START_GW = fpl_score.RECORD_FROM_GW
HIT = fpl_score.HIT


def sell_price(buy, now):
    """FPL's selling price in £m: half of any rise, rounded down to £0.1m; all of any fall."""
    b, p = round(buy * 10), round(now * 10)
    return (p if p <= b else b + (p - b) // 2) / 10


def load(seed_path, hist_dir):
    """{gw: week} from the seed and the live files. The seed missing or unreadable raises (OSError, ValueError)."""
    with open(seed_path) as f:
        weeks = {w["gw"]: w for w in json.load(f)["weeks"]}
    for name in os.listdir(hist_dir):
        m = re.fullmatch(r"follow_gw(\d+)\.json", name)
        if m:
            with open(os.path.join(hist_dir, name)) as f:
                weeks[int(m[1])] = json.load(f)
    return dict(sorted(weeks.items()))


def carry(prev, gw):
    """A gameweek nothing was saved for: no moves, the same line-up and armband, one more free transfer."""
    return {**prev, "gw": gw, "source": "carried", "built": None, "plan": "roll", "ft": prev["ft_next"], "out": [], "in": [],
            "hits": 0, "exp": None, "ft_next": min(5, prev["ft_next"] + 1)}


def fill(weeks, last_gw):
    """The weeks up to last_gw with every gap carried over. {} stays {}."""
    out = {}
    for g in range(min(weeks), last_gw + 1) if weeks else ():
        out[g] = weeks[g] if g in weeks else carry(out[g - 1], g)
    return out


def plan_week(gw, plan_gws, players, prev, source, built, scenarios=None, time_limit=None):
    """The team's gameweek gw. players: the planner's rows (pos, team, price, xp, ok, out ...) as build.make_plans gives
    them; prev: the week before (its squad, buy, bank and ft_next are the starting point)."""
    squad, bank, ft = list(prev["squad"]), prev["bank"], prev["ft_next"]
    buy = {int(i): v for i, v in prev["buy"].items()}
    gone = [i for i in squad if i not in players]
    if gone:
        raise ValueError(f"model's own team, GW{gw}: no forecast row for its players {gone}")
    sell = {i: sell_price(buy[i], players[i]["price"]) for i in squad}
    options = [("best", None), ("roll", 0), ("one", 1), ("two", 2)] + ([("three", 3)] if ft >= 3 else [])
    extra = {} if time_limit is None else {"time_limit": time_limit}
    plans, _ = optimise.strategy_plans(players, squad, sell, bank, ft, plan_gws, options, scenarios=scenarios, **extra)
    if "roll" in plans:
        for p in plans.values():
            p["vs_roll"] = round(p["value"] - plans["roll"]["value"], 2)
    key = optimise.recommended(plans)["balanced"]
    if key is None:
        raise ValueError(f"model's own team, GW{gw}: the planner found no plan")
    w = plans[key]["weeks"][0]
    out, new = fpl_score.pair_moves(w["out"], w["in"], {i: p["pos"] for i, p in players.items()})
    bank = round(bank + sum(sell[i] for i in out) - sum(players[i]["price"] for i in new), 1)
    squad = [i for i in squad if i not in out] + new
    buy = {i: buy[i] if i in buy and i not in new else players[i]["price"] for i in squad}
    return {"gw": gw, "source": source, "built": built, "plan": key, "ft": ft, "out": out, "in": new, "hits": w["hits"],
            "xi": w["xi"], "bench": w["bench"], "captain": w["captain"], "vice": w["vice"],
            "exp": round(w["xp"] - HIT * w["hits"], 1), "squad": squad, "buy": {str(i): v for i, v in buy.items()},
            "bank": bank, "ft_next": min(5, max(0, ft - len(new)) + 1)}


def save(hist_dir, week):
    path = os.path.join(hist_dir, f"follow_gw{week['gw']}.json")
    with open(path, "w") as f:
        json.dump(week, f, separators=(",", ":"))
    return path


def section(weeks, live, finished_gws, events, you_weeks, chip_ledger, pos, next_gw):
    """data.json's "follow": the scoreboard since START_GW and the team for the week to come.
    you_weeks: vs_model's weeks (your points after hits); chip_ledger: what each of your chips earned."""
    you = {w["gw"]: w for w in you_weeks}
    average = {e["id"]: e.get("average_entry_score") for e in events}
    chips = {c["gw"]: c for c in chip_ledger}
    done = [g for g in finished_gws if g >= START_GW]
    filled = fill(weeks, max([*done, *weeks]))
    rows, skipped = [], []
    for g in done:
        if g not in you or not average.get(g) or g not in live or g not in filled:
            skipped.append(g)
            continue
        w = filled[g]
        r = fpl_score.score_team({**{k: w[k] for k in ("xi", "bench", "captain", "vice")}, "pos": pos},
                                 fpl_score.played_from_live(live[g]))
        chip = chips.get(g)
        rows.append({"gw": g, "source": w["source"], "model": r["total"] - HIT * w["hits"], "hits": w["hits"],
                     "you": you[g]["you_net"], "avg": average[g], "chip": chip and chip["key"],
                     "chip_pts": chip and chip["earned"], "exp": w["exp"], "out": w["out"], "in": w["in"],
                     "captain": w["captain"], "armband": r["captain"]})
    total = {k: sum(w[k] for w in rows) for k in ("model", "you", "avg")}
    total["chip_pts"] = sum(w["chip_pts"] or 0 for w in rows)
    upcoming = filled.get(next_gw)
    return {"from_gw": START_GW, "weeks": rows, "skipped": skipped, "total": total,
            "beat_avg": sum(w["model"] > w["avg"] for w in rows),
            "next": upcoming and {k: upcoming[k] for k in ("gw", "source", "plan", "ft", "out", "in", "hits", "xi", "bench",
                                                           "captain", "vice", "exp", "bank")}}
