"""Season review (GLOSSARY.md): how your past decisions turned out, gameweek by gameweek (FL-380).

    sections = season_review.build(Season(...), warn)

build() takes your season so far (a Season) and returns the five data.json sections that judge it:
  review       each finished gameweek (captain, bench, moves, decision grade, team), every transfer, season totals
  chip_ledger  what each chip you've played earned
  template     your team against the top-10k template
  vs_model     You vs the model: your points against the model's suggested team, on what actually happened
  journal      Decision journal: your moves and captain next to the model's, with what was known at the time

It never goes online and never writes a file. build.py downloads the picks and keeps the top-10k log; the forecasts and
plans saved before each deadline are read from Season.history_dir.

When something is missing:
  - a gameweek whose picks couldn't be fetched (None in Season.past_picks) is left out of every section, and each section
    with a "skipped" list names it (FL-070); validate.py turns that into a Data health warning;
  - a gameweek with no forecast saved before its deadline (GW1-7) has no projection and no grade, never a re-run with
    today's model, which would know things the app didn't know then (agreed 4 Nov, F1f).
When a saved file is damaged: You vs the model and the journal each come back as None and call warn(section, error), so
the rest still publishes. Any other error is raised and stops the build, which keeps the last good site up.
"""
from collections.abc import Callable
from dataclasses import dataclass
import json
import os

from afg import best_xi
import decision_journal
import fpl_score
from fplmodel import POS


@dataclass(frozen=True)
class Season:
    """Your season so far. Players are FPL element ids and gameweeks are ints throughout."""
    entry_history: dict      # FPL entry/{id}/history: "current" (a row per gameweek) and "chips"
    transfers: list          # FPL entry/{id}/transfers
    past_picks: dict         # {finished gameweek you played: FPL picks, or None if they couldn't be fetched}
    picks: dict | None       # FPL picks of picks_gw, the latest gameweek whose deadline has passed
    picks_gw: int | None
    elements: dict           # {player: FPL element}, for position and club
    events: list             # FPL events
    fixtures: list           # FPL fixtures
    live: dict               # {gameweek: FPL event live}
    finished_gws: list
    cur_gw: int              # 0 before the first deadline
    next_event: dict | None  # None after the last deadline
    points: dict             # {player: {gameweek: points}}
    stats: dict              # {player: {gameweek: {"minutes": ...}}}
    chip_names: dict         # {FPL chip key: name shown}
    template_weeks: dict     # {gameweek as text: top-10k sample}, from crowd/history.json
    project: Callable        # project(gw) -> {player: {"xp": {gw: xP}}} for gw and the two after, on data up to its deadline
    history_dir: str         # where proj_gwN.json and deadline_gwN.json are saved

    def pts(self, player, gw):
        return self.points.get(player, {}).get(gw, 0)

    def mins(self, player, gw):
        return self.stats.get(player, {}).get(gw, {}).get("minutes", 0)

    def saved(self, kind, gw):
        return os.path.join(self.history_dir, f"{kind}_gw{gw}.json")

    def chip_gws(self, chip):
        return {c["event"] for c in self.entry_history["chips"] if c["name"] == chip}


def saved_xp(history_dir, gw):
    """{player: xP} for gameweek gw as saved before its deadline (history/proj_gw{gw}.json), or None when there is no
    snapshot (before GW8) or it is for another gameweek. So "projected before the deadline" is what the app showed."""
    try:
        with open(os.path.join(history_dir, f"proj_gw{gw}.json")) as f:
            snap = json.load(f)
    except FileNotFoundError:
        return None
    if snap.get("gw") != gw:
        return None
    return {int(k): v[0] for k, v in snap.get("players", {}).items()}


def build(season, warn):
    """The five sections, as they go into data.json. warn(section, error) is called for a section that couldn't be built."""
    pos = {i: POS[e["element_type"]] for i, e in season.elements.items()}
    weeks = _weeks(season, pos)
    _grade(season, pos, weeks)
    _add_teams(season, weeks)
    transfers = _transfers(season)
    return {
        "review": {"weeks": weeks, "transfers": transfers, "totals": _totals(weeks, transfers),
                   "skipped": [g for g, pk in season.past_picks.items() if pk is None],
                   "no_forecast": [w["gw"] for w in weeks if w["proj_src"] == "none"]},
        "chip_ledger": _chip_ledger(season, pos),
        "template": _template(season, weeks),
        "vs_model": _or_warn("You vs the model", warn, _vs_model, season, pos),
        "journal": _or_warn("Decision journal", warn, _journal, season, pos),
    }


def _or_warn(section, warn, make, *args):
    try:
        return make(*args)
    except (OSError, ValueError) as ex:
        warn(section, ex)
        print(f"{section} not built:", ex)
        return None


# ---------------------------------------------------------------- weekly review
def _weeks(s, pos):
    """One row per finished gameweek: what you scored, what was left on the table and what was projected beforehand."""
    hist_by = {h["event"]: h for h in s.entry_history["current"]}
    free_hits, wildcards = s.chip_gws("freehit"), s.chip_gws("wildcard")
    weeks = []
    for g, pk in sorted(s.past_picks.items()):
        if not pk:
            continue
        pts = lambda i: s.pts(i, g)
        ids = [p["element"] for p in pk["picks"]]
        chip = pk.get("active_chip")
        cap = next(p for p in pk["picks"] if p["is_captain"])
        vice = next((p for p in pk["picks"] if p["is_vice_captain"]), cap)
        cmult = 3 if chip == "3xc" else 2
        eff_cap = cap["element"] if s.mins(cap["element"], g) > 0 else vice["element"]
        xi_ids = [p["element"] for p in pk["picks"] if p["position"] <= 11] if chip != "bboost" else ids
        # the best XI and captain your 15 could have been, on real points
        hindsight = best_xi(ids, pts, pos)
        best_cap = max(hindsight, key=pts)
        best_cap_in_xi = max(xi_ids, key=pts)
        h = hist_by[g]
        best_total = sum(pts(i) for i in (ids if chip == "bboost" else hindsight)) + pts(best_cap) * (cmult - 1)
        tx = [t for t in s.transfers if t["event"] == g]
        moves = []
        if g not in free_hits and g not in wildcards:
            moves = [{"in": t["element_in"], "out": t["element_out"], "in_pts": pts(t["element_in"]),
                      "out_pts": pts(t["element_out"])} for t in tx]
        xp = saved_xp(s.history_dir, g)   # None: no projection, no model captain and proj_src "none"
        ev = next(e for e in s.events if e["id"] == g)
        weeks.append({
            "gw": g, "pts": h["points"], "hits": h["event_transfers_cost"], "chip": chip, "rank": h["overall_rank"],
            "avg": ev.get("average_entry_score"), "highest": ev.get("highest_score"),
            "captain": eff_cap, "cap_pts": pts(eff_cap) * cmult, "best_cap": best_cap_in_xi,
            "best_cap_pts": pts(best_cap_in_xi) * cmult, "cap_lost": (pts(best_cap_in_xi) - pts(eff_cap)) * (cmult - 1),
            "model_cap": max(xi_ids, key=lambda i: xp.get(i, 0.0)) if xp is not None else None,
            "bench_pts": h["points_on_bench"], "best_possible": best_total, "left": max(0, best_total - h["points"]),
            "moves": moves, "wildcard": g in wildcards, "freehit": g in free_hits, "n_tx": len(tx),
            "xi_proj": round(sum(xp.get(i, 0.0) for i in xi_ids), 1) if xp is not None else None,
            "proj_src": "snapshot" if xp is not None else "none",   # saved before the deadline, or no saved forecast
            "xi_actual": sum(pts(i) for i in xi_ids),
        })
    return weeks


def _grade(s, pos, weeks):
    """Adds each week's "decision": your choices judged on the projections available before it, not on what happened.
    A week with no saved forecast (GW1-7) isn't graded, and Review says why (F1f)."""
    for w in weeks:
        g = w["gw"]
        pk, xp = s.past_picks[g], saved_xp(s.history_dir, g)
        if xp is None:
            continue
        # this gameweek as it was projected before the deadline; the two weeks after it (transfers are judged over 3)
        # from a projection made on data up to that deadline
        later = s.project(g)
        xp1 = lambda i: xp.get(i, 0.0)
        xp3 = lambda i: xp.get(i, 0.0) + sum(v for k, v in later.get(i, {}).get("xp", {}).items() if k != g)
        ids = [p["element"] for p in pk["picks"]]
        chip = pk.get("active_chip")
        xi = ids if chip == "bboost" else [p["element"] for p in pk["picks"] if p["position"] <= 11]
        cap = next(p["element"] for p in pk["picks"] if p["is_captain"])
        cm = 2 if chip == "3xc" else 1
        best_cap = max(xi, key=xp1)
        cap_loss = (xp1(best_cap) - xp1(cap)) * cm
        lineup_loss = 0.0 if chip == "bboost" else sum(xp1(i) for i in best_xi(ids, xp1, pos)) - sum(xp1(i) for i in xi)
        tx_gain = sum(xp3(m["in"]) - xp3(m["out"]) for m in w["moves"]) - w["hits"]
        proj_total = sum(xp1(i) for i in xi) + xp1(cap) * cm
        loss = cap_loss + lineup_loss - min(0.0, tx_gain)
        grade = "A" if loss <= 0.5 and tx_gain >= -0.5 else "B" if loss <= 1.5 else "C" if loss <= 3 else "D"
        w["decision"] = {"cap_loss": round(cap_loss, 2), "model_cap": best_cap, "lineup_loss": round(max(0.0, lineup_loss), 2),
                         "tx_gain": round(tx_gain, 2) if w["moves"] else None, "proj": round(proj_total, 1),
                         "luck": round(w["pts"] - proj_total, 1), "grade": grade, "src": "snapshot"}


def _add_teams(s, weeks):
    """Adds each week's "team" as picked (player, slot, multiplier, points, minutes, xP saved before the deadline) and
    "autosubs". No saved forecast: the xP is None, never a re-run."""
    for w in weeks:
        g = w["gw"]
        pk, xp = s.past_picks[g], saved_xp(s.history_dir, g)
        w["team"] = [[p["element"], p["position"], p["multiplier"], s.pts(p["element"], g), s.mins(p["element"], g),
                      round(xp.get(p["element"], 0.0), 2) if xp is not None else None] for p in pk["picks"]]
        w["autosubs"] = [[a["element_in"], a["element_out"]] for a in pk.get("automatic_subs", [])]


def _transfers(s):
    """Every transfer (Free Hit moves aside), judged on points while the new player stayed in the team."""
    free_hits, wildcards = s.chip_gws("freehit"), s.chip_gws("wildcard")
    ledger = []
    real_tx = sorted([t for t in s.transfers if t["event"] not in free_hits], key=lambda t: t["time"])
    for k, t in enumerate(real_tx):
        sold = next((u["event"] for u in real_tx[k + 1:] if u["element_out"] == t["element_in"]), s.cur_gw + 1)
        window = [g for g in range(t["event"], min(sold, s.cur_gw + 1)) if g in s.finished_gws or g == s.cur_gw]
        gain = sum(s.pts(t["element_in"], g) - s.pts(t["element_out"], g) for g in window)
        ledger.append({"gw": t["event"], "in": t["element_in"], "out": t["element_out"], "gws": len(window), "gain": gain,
                       "wildcard": t["event"] in wildcards})
    return ledger


def _totals(weeks, transfers):
    return {
        "cap_lost": sum(w["cap_lost"] for w in weeks),
        "bench": sum(w["bench_pts"] for w in weeks if w["chip"] != "bboost"),
        "hits": sum(w["hits"] for w in weeks),
        "tx_gain": sum(x["gain"] for x in transfers if not x["wildcard"]),
        "wc_gain": sum(x["gain"] for x in transfers if x["wildcard"]),
        "left": sum(w["left"] for w in weeks),
    }


# ---------------------------------------------------------------- chip ledger (FL-143)
def _chip_ledger(s, pos):
    """What each chip you've played earned, on finished gameweeks, from your picks and FPL's points:
      Bench Boost: your bench's points that week; Triple Captain: the third helping of your (effective) captain's points;
      Free Hit: the Free Hit team's points (before hits) minus what your squad before it (the previous gameweek's picks,
      with FPL's auto-sub and vice rules, fpl_score.score_team) would have scored that week;
      Wildcard: no fair yardstick (it reshapes every later week), so its gameweek points are shown and "earned" is None.
    Missing / late: the chip's gameweek not finished yet -> "pending"; its picks (or, for Free Hit, the previous week's)
    not fetched -> "earned" None with the reason; never estimated."""
    hist_by = {h["event"]: h for h in s.entry_history["current"]}
    ledger = []
    for c in sorted(s.entry_history["chips"], key=lambda c: c["event"]):
        g, name = c["event"], c["name"]
        row = {"key": name, "name": s.chip_names.get(name, name), "gw": g, "earned": None, "pts": None, "why": None,
               "half": 1 if g <= 19 else 2}
        pk = s.past_picks.get(g)
        if g not in s.finished_gws:
            row["why"] = "pending"
        elif not pk:
            row["why"] = "picks for that gameweek weren't fetched"
        else:
            row["pts"] = hist_by[g]["points"]
            slots = sorted(pk["picks"], key=lambda p: p["position"])
            if name == "bboost":
                row["earned"] = sum(s.pts(p["element"], g) for p in slots[11:])
            elif name == "3xc":
                cap = next(p["element"] for p in slots if p["is_captain"])
                vice = next((p["element"] for p in slots if p["is_vice_captain"]), cap)
                row["earned"] = s.pts(cap if s.mins(cap, g) > 0 else vice, g)
            elif name == "freehit":
                prev = s.past_picks.get(g - 1)
                if not prev:
                    row["why"] = "the squad before the Free Hit (previous gameweek's picks) isn't available"
                else:
                    played = fpl_score.played_from_live(s.live[g])
                    before = fpl_score.score_team(fpl_score.from_fpl_picks(prev, pos), played)["total"]
                    row["earned"] = row["pts"] - before
                    row["without"] = before
            else:
                row["why"] = "a Wildcard changes every later week too, so there's no fair single number"
        ledger.append(row)
    return ledger


# ---------------------------------------------------------------- template tracker
def _template(s, weeks):
    """Your team against the top-10k template, week by week. A week without a top-10k sample is left out."""
    out = []
    for w in weeks:
        g = w["gw"]
        pk, sample = s.past_picks[g], s.template_weeks.get(str(g))
        if not sample:
            continue
        own, eo = {int(k): v for k, v in sample["own"].items()}, {int(k): v / 100 for k, v in sample["eo"].items()}
        mult = {x["element"]: x["multiplier"] for x in pk["picks"]}
        gain = loss = 0.0
        for i in set(mult) | set(eo):
            d = (min(mult.get(i, 0), 3) - eo.get(i, 0.0)) * s.pts(i, g)
            if d > 0:
                gain += d
            else:
                loss += d
        xi = [i for i, m in mult.items() if m > 0]
        missing = sorted([i for i, v in own.items() if v >= 40 and i not in mult], key=lambda i: -own[i])
        diffs = sorted([i for i in xi if own.get(i, 0) < 15], key=lambda i: -s.pts(i, g))
        out.append({"gw": g, "source": sample["source"], "n": sample["n"],
                    "overlap": round(sum(own.get(i, 0) for i in xi) / max(1, len(xi)), 1),
                    "shared": sum(1 for i in mult if own.get(i, 0) >= 40), "tpl_size": sum(1 for v in own.values() if v >= 40),
                    "gain": round(gain, 1), "loss": round(loss, 1), "net": round(gain + loss, 1),
                    "missing": [[i, round(own[i]), s.pts(i, g)] for i in missing[:6]],
                    "diffs": [[i, round(own.get(i, 0), 1), s.pts(i, g) * mult[i]] for i in diffs]})
    return out


# ---------------------------------------------------------------- You vs the model (F1)
def _vs_model(s, pos):
    """Each finished gameweek, YOUR ACTUAL points (after hits) against what the model's suggested team ACTUALLY scored
    (after its hits): actual v actual (FL-109, decided 12 Nov; it replaced the 4 Nov rule that used the suggestion's
    projected score). The suggested team is the plan the model recommended before the deadline (FL-108: the Balanced
    recommendation Home showed, from history/deadline_gwN.json via fpl_score.recommended_suggestion), scored by FPL's rules
    with its bench, so auto-subs and the vice apply (fpl_score.suggested_team, score_team). It is scored without your chip:
    the saved plans don't use one (FL-035). Beat it: win; equal: draw; below: defeat. Then the record and winning run
    (fpl_score.streak).
    Missing / late / ambiguous:
      - no saved suggestion for the week (history/deadline_gwN.json starts at GW10): the target is assumed instead: the
        model's best pick from your own 15 with the forecast saved before that deadline (proj_gwN.json, no transfers),
        scored the same way on what happened, with your chip; marked target.basis = "your 15", target.assumed = True;
      - a snapshot saved before FL-109 has no bench: it is rebuilt in the optimiser's order and marked
        target.bench_src = "derived"; if the squad can't be rebuilt, the XI is scored without auto-subs and marked
        "missing" (the tab says so);
      - weeks before fpl_score.RECORD_FROM_GW (GW10, the first saved suggestion) aren't scored at all: GW8 and GW9 were
        draws by construction (the model's pick from your 15 was your own XI), so the record starts at GW10;
      - no saved forecast at all -> no head-to-head for that week, never a re-run with today's model;
      - a gameweek not finished yet -> not scored (players still to play would look like non-starters);
      - picks or live data that couldn't be fetched -> that week is skipped and counted in "skipped";
      - no week to score -> None.
    The suggestion's projected score (target.exp) is kept for information, labelled as projected. Your side is checked
    against FPL's own points ("fpl_pts") in validate.py."""
    weeks, skipped = [], []
    for g, pk in sorted(s.past_picks.items()):
        if not fpl_score.counts_for_record(g) or not os.path.exists(s.saved("proj", g)):
            continue
        if not pk or g not in s.live:
            skipped.append(g)
            continue
        weeks.append(_head_to_head(s, pos, g, pk))
    next_target = _next_target(s, pos)
    if not weeks:
        return None
    return {"from_gw": weeks[0]["gw"], "weeks": weeks, "skipped": skipped,
            **fpl_score.streak([w["res"] for w in weeks], season_from_gw1=weeks[0]["gw"] == 1), "next": next_target}


def _head_to_head(s, pos, g, pk):
    """One finished gameweek of You vs the model."""
    xp = {int(k): v[0] for k, v in _load(s.saved("proj", g))["players"].items()}
    played = fpl_score.played_from_live(s.live[g])
    chip = pk.get("active_chip")
    yours = fpl_score.as_submitted(pk, pos)
    squad = yours["xi"] + yours["bench"]
    models = fpl_score.supercomputer_pick(squad, pos, xp)
    you_r, model_r = fpl_score.score_team(yours, played, chip), fpl_score.score_team(models, played, chip)
    side = lambda t, r: {"pts": r["total"], "xi": t["xi"], "bench": t["bench"], "cap": t["captain"], "vice": t["vice"],
                         "armband": r["captain"], "captain_multiplier": r["captain_multiplier"], "subs": r["subs"],
                         "formation": "-".join(str(sum(pos[i] == k for i in r["xi"])) for k in ("DEF", "MID", "FWD"))}
    deadline = _load(s.saved("deadline", g)) if os.path.exists(s.saved("deadline", g)) else {}
    suggestion = _suggestion(deadline, g, pos)
    if suggestion:
        target = fpl_score.suggested_target(deadline, suggestion, g, played, pos)
    else:
        target = {"basis": "your 15", "assumed": True, "captain_multiplier": fpl_score.captain_multiplier(chip),
                  "exp": round(fpl_score.expected(models, xp, chip), 1), "pts": model_r["total"], "actual": model_r["total"]}
    target["par"] = target["actual"]   # FL-109: the score to beat is what the model's team actually scored, after hits
    hits = pk["entry_history"].get("event_transfers_cost", 0) or 0
    you_net = you_r["total"] - hits
    return {"gw": g, "chip": chip, "res": fpl_score.result(you_net, target["par"]), "target": target,
            "you_net": you_net, "hits": hits, "you": side(yours, you_r), "model": side(models, model_r),
            "fpl_pts": pk["entry_history"]["points"],
            "xp": {str(i): round(xp.get(i, 0.0), 2) for i in squad},
            "pts": {str(i): played.get(i, (0, 0))[1] for i in squad}}


def _next_target(s, pos):
    """The week to come (F1d): the model's best suggestion so far. The deadline snapshot is rewritten every build until the
    deadline, so this target can still move until then; missing snapshot or plans -> "target": None (the tab says so)."""
    gw = s.next_event["id"] if s.next_event else None
    out = {"gw": gw, "deadline": s.next_event["deadline_time"] if s.next_event else None, "target": None}
    if not gw or not os.path.exists(s.saved("deadline", gw)):
        return out
    deadline = _load(s.saved("deadline", gw))
    sug = _suggestion(deadline, gw, pos)
    if sug:
        team = fpl_score.suggested_team(deadline, sug, gw, pos)
        # not played yet: no actual score to beat, so no par; exp is its projected score, shown as projected
        out["target"] = {"exp": round(sug["exp"], 1), "par": None, "plan": sug["plan"],
                         "captain_multiplier": sug["captain_multiplier"], "hits": sug["hits"], "out": sug["out"], "in": sug["in"],
                         "captain": sug["captain"], "xi": sug["xi"], "built": deadline.get("built"),
                         "bench": team["bench"], "vice": team["vice"], "bench_src": team["bench_src"]}
    return out


# ---------------------------------------------------------------- decision journal (D5a)
def _journal(s, pos):
    """Each gameweek whose deadline has passed and that has a deadline snapshot (history/deadline_gwN.json, GW10 on): your
    transfers and captain next to the model's recommended plan for that week (FL-108: the same plan as Home, the Planner
    and the You vs the model target), with what the app knew about every player involved before the deadline
    (decision_journal.py has the rules), then how each call turned out so far (D5c).
    Missing / late / ambiguous: no snapshot -> no entry, the week is listed in "no_snapshot" (GW8 and GW9: saving began at
    GW10); picks for the week not fetched -> skipped and listed in "skipped"; the gameweek in progress counts once its
    deadline has passed (its picks are then final)."""
    weeks, no_snapshot, skipped = [], [], []
    picks = dict(s.past_picks)
    if s.picks and s.picks_gw and s.picks_gw not in picks:
        picks[s.picks_gw] = s.picks
    club = {i: e["team"] for i, e in s.elements.items()}
    for g in sorted(set(picks) | ({s.picks_gw} if s.picks_gw else set())):
        if g < 8:
            continue
        if not os.path.exists(s.saved("deadline", g)):
            no_snapshot.append(g)
            continue
        if not picks.get(g):
            skipped.append(g)
            continue
        deadline = _load(s.saved("deadline", g))
        proj = _load(s.saved("proj", g)) if os.path.exists(s.saved("proj", g)) else None
        mine = [[t["element_out"], t["element_in"]] for t in sorted(s.transfers, key=lambda t: t["time"]) if t["event"] == g]
        weeks.append(decision_journal.entry(g, deadline, proj, mine, picks[g], s.fixtures, _suggestion(deadline, g, pos), club))
    played = {g: {el["id"]: (el["stats"]["minutes"], el["stats"]["total_points"], el["stats"].get("starts", 0))
                  for el in s.live[g]["elements"]} for g in s.finished_gws if g in s.live}
    for e in weeks:
        e["outcome"] = decision_journal.outcome(e, played, s.finished_gws)
    return {"weeks": weeks, "no_snapshot": no_snapshot, "skipped": skipped}


# ---------------------------------------------------------------- saved files
def _load(path):
    with open(path) as f:
        return json.load(f)


def _suggestion(deadline, gw, pos):
    """The model's recommended plan in a deadline snapshot, its moves paired like for like (the optimiser doesn't pair
    them), or None. The one place You vs the model, its target for next week and the journal get it from (FL-108)."""
    sug = fpl_score.recommended_suggestion(deadline, gw)
    if sug:
        sug["out"], sug["in"] = fpl_score.pair_moves(sug["out"], sug["in"], pos)
    return sug
