#!/usr/bin/env python3
"""Read-only historical calibration for the Role-Shift Detector (Rank 4 Stage 2 / T-12).

Replays GW4..cur_gw strictly causally (using only FPL live stats, ESPN matches, and Understat shots
on or before each gameweek's final match date) and evaluates candidate alert thresholds:
  - Alert firing rate per gameweek (count and % of eligible players)
  - Sample flagged players at the latest GW with exact shift reasons
  - Static vs. Dynamic Archetype Refresh comparison in styles.py (read-only)

Usage: python3 tools/calibrate_role_shifts.py
"""
from collections import defaultdict
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import role_shifts  # noqa: E402
import styles       # noqa: E402


def fpl_get(path):
    req = urllib.request.Request(
        "https://fantasy.premierleague.com/api" + path,
        headers={"User-Agent": "Mozilla/5.0 fpl-lab"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def load_json(*parts):
    p = os.path.join(HERE, *parts)
    if not os.path.exists(p):
        return None
    with open(p) as f:
        return json.load(f)


def filter_espn_upto(espn_doc, max_date):
    if not espn_doc:
        return None
    ms = {
        mid: m for mid, m in (espn_doc.get("matches") or {}).items()
        if str(m.get("date") or "")[:10] <= max_date
    }
    return {"matches": ms}


def filter_shots_upto(shots_doc, max_date):
    if not shots_doc:
        return None
    ms = {
        mid: m for mid, m in (shots_doc.get("matches") or {}).items()
        if str(m.get("date") or "")[:10] <= max_date
    }
    return {"matches": ms}


def eval_candidate(doc, row_min, fpl_z_min, shot_z_min, min_fpl_ratio=1.35):
    """Evaluate a candidate alert rule against a role-shifts doc.
    Returns list of (pid, direction, reasons)."""
    flagged = []
    for pid, p in (doc.get("players") or {}).items():
        if not p.get("eligible"):
            continue
        reasons = []
        dirs = set()

        sl = p.get("slot")
        if sl and sl.get("eligible") and sl.get("slot_changed"):
            rd = sl.get("row_d3") or 0.0
            if abs(rd) >= row_min:
                reasons.append(f"slot {sl['slot_shift']} (row {rd:+.2f})")
                dirs.add("up" if rd > 0 else "down")

        fp = p.get("fpl")
        if fp and fp.get("eligible"):
            th = fp["metrics"]["threat90"]
            cr = fp["metrics"]["creativity90"]
            xg = fp["metrics"]["xgi90"]
            if th["z3"] is not None and th["z3"] >= fpl_z_min and th["baseline"] > 0 and th["w3"] / th["baseline"] >= min_fpl_ratio:
                reasons.append(f"Threat/90 {th['baseline']:.1f}->{th['w3']:.1f} (z={th['z3']:+.2f})")
                dirs.add("up")
            if cr["z3"] is not None and cr["z3"] >= fpl_z_min and cr["baseline"] > 0 and cr["w3"] / cr["baseline"] >= min_fpl_ratio:
                reasons.append(f"Creativity/90 {cr['baseline']:.1f}->{cr['w3']:.1f} (z={cr['z3']:+.2f})")
                dirs.add("side")
            if xg["z3"] is not None and xg["z3"] >= fpl_z_min and xg["w3"] - xg["baseline"] >= 0.18:
                reasons.append(f"xGI/90 {xg['baseline']:.2f}->{xg['w3']:.2f} (z={xg['z3']:+.2f})")
                dirs.add("up")

        sh = p.get("shots")
        if sh and sh.get("eligible"):
            sd = sh["metrics"]["shot_dist_m"]
            bs = sh["metrics"]["box_share"]
            if sd["z3"] is not None and sd["z3"] <= -shot_z_min and (sd["d3"] or 0) <= -3.0:
                reasons.append(f"shot dist {sd['baseline']:.1f}m->{sd['w3']:.1f}m (z={sd['z3']:+.2f})")
                dirs.add("up")
            elif bs["z3"] is not None and bs["z3"] >= shot_z_min and (bs["d3"] or 0) >= 0.20:
                reasons.append(f"box share {bs['baseline']*100:.0f}%->{bs['w3']*100:.0f}% (z={bs['z3']:+.2f})")
                dirs.add("up")

        if reasons:
            direction = "up" if "up" in dirs else ("down" if "down" in dirs else "side")
            flagged.append((pid, direction, reasons))
    return flagged


def main():
    boot = fpl_get("/bootstrap-static/")
    fixtures = fpl_get("/fixtures/")
    events = boot.get("events") or []
    done_gws = sorted(e["id"] for e in events if e.get("finished"))
    if not done_gws:
        print("No finished gameweeks to calibrate on.")
        return

    # Final match kickoff date per GW (causal cutoff)
    gw_max_date = {}
    for f in fixtures:
        g = f.get("event")
        kt = f.get("kickoff_time")
        if g in done_gws and kt:
            d = kt[:10]
            if g not in gw_max_date or d > gw_max_date[g]:
                gw_max_date[g] = d

    # Fetch finished per-GW live stats
    pstats_all = defaultdict(dict)
    for g in done_gws:
        live = fpl_get(f"/event/{g}/live/")
        for el in live.get("elements") or []:
            pstats_all[el["id"]][g] = el["stats"]

    espn_doc = load_json("slot_minutes", "matches.json")
    shots_doc = load_json("understat", "shots.json")
    us_doc = load_json("understat", "fpl_players.json") or {}
    us_players = us_doc.get("players") or {}

    name_of = {str(e["id"]): e["web_name"] for e in boot["elements"]}
    pos_of = {str(e["id"]): role_shifts.POS[e["element_type"]] for e in boot["elements"]}
    team_of = {e["id"]: e["short_name"] for e in boot["teams"]}
    p_team = {str(e["id"]): team_of.get(e["team"], "?") for e in boot["elements"]}

    # Build causal docs for GW4..latest
    eval_gws = [g for g in done_gws if g >= 4]
    docs_by_gw = {}
    for g in eval_gws:
        pstats_g = {pid: {gg: st for gg, st in gm.items() if gg <= g} for pid, gm in pstats_all.items()}
        cutoff = gw_max_date.get(g, "9999-12-31")
        docs_by_gw[g] = role_shifts.build_role_shifts(
            pstats_g,
            filter_espn_upto(espn_doc, cutoff),
            filter_shots_upto(shots_doc, cutoff),
            us_players,
            boot,
        )

    candidates = [
        ("Loose  (row>=0.67, fpl_z>=1.5, shot_z>=1.25)", 0.67, 1.50, 1.25),
        ("Medium (row>=0.75, fpl_z>=1.75, shot_z>=1.50)", 0.75, 1.75, 1.50),
        ("Strict (row>=1.00, fpl_z>=2.00, shot_z>=1.75)", 1.00, 2.00, 1.75),
    ]

    print(f"=== Causal Calibration over GW{eval_gws[0]}..GW{eval_gws[-1]} ===")
    for label, row_min, fpl_z, shot_z in candidates:
        rates = []
        counts = []
        for g in eval_gws:
            doc = docs_by_gw[g]
            elig = doc["meta"]["eligible_players"] or 1
            fl = eval_candidate(doc, row_min, fpl_z, shot_z)
            counts.append(len(fl))
            rates.append(100.0 * len(fl) / elig)
        avg_n = sum(counts) / len(counts)
        avg_pct = sum(rates) / len(rates)
        print(f"  {label}: avg {avg_n:4.1f} alerts/GW ({avg_pct:4.1f}% of eligible) | per GW: {counts}")

    # Show sample flagged players at latest GW under Medium
    latest_gw = eval_gws[-1]
    latest_doc = docs_by_gw[latest_gw]
    med_flags = eval_candidate(latest_doc, 0.75, 1.75, 1.50)
    print(f"\n=== Sample Flagged Players at GW{latest_gw} (Medium: {len(med_flags)} alerts / {latest_doc['meta']['eligible_players']} eligible) ===")
    for pid, direction, reasons in med_flags:
        arrow = {"up": "↑", "down": "↓", "side": "↔"}[direction]
        print(f"  {arrow} {name_of.get(pid, pid):16s} ({p_team.get(pid)} {pos_of.get(pid)}): " + "; ".join(reasons))


if __name__ == "__main__":
    main()
