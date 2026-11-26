#!/usr/bin/env python3
"""Style profiles (Tactical Engine Item 3, Stage 1 / T-08): how players get their chances, how teams concede theirs,
how teams play, and the factual style match-ups for each player's upcoming fixtures.

Informational only (shadow): nothing here feeds xP or the planner. A read-only probe of this idea (docs/model-log.md,
20 Nov 2026) found no gain in projected points, so the output is described as facts side by side, not as a verdict.

Inputs (all free, all already collected):
  understat/shots.json            shot rows (player, X, Y, xG, situation, shotType...), current season
  understat/fpl_players.json      Understat id -> FPL id (only players the matcher paired)
  slot_minutes/team_stats.json    ESPN team match stats (possession, passes, long balls, crosses, tackles...)
  understat/ppda.json             Understat PPDA when collected (optional; shown beside the ESPN pressing measure)
  FPL bootstrap + fixtures        positions, clubs, upcoming opponents

Shot channels (penalties and own goals excluded; first rule that fits wins):
  set_piece    situation FromCorner / SetPiece / DirectFreekick
  header       open-play header, anywhere
  outside_box  open-play shot from outside the penalty area (X < 0.843 or Y outside 0.204-0.796)
  box_central  in the box, central (0.37 <= Y <= 0.63)
  box_wide     in the box, wide of that

Player threat shares: share of his non-penalty xG by channel, shrunk toward his FPL position's league-wide shares:
  share_c = (xG_c + K_XG * prior_c) / (npxG + K_XG), K_XG = 1.0 xG (about 9 average shots).
  low_sample when npxG < 1.0 or shots < 8: shares are still given (mostly prior) but no match-ups are listed.
  A mapped player with no shots gets the prior and low_sample; an Understat player not paired to FPL is left out.
Team leak profile: xG conceded per match by channel (from opponents' shots), shrunk toward the league mean with
  K_GAMES = 5 matches, then z-scored across the 20 clubs (0 = league average) and ranked (1 = concedes the most).
Team style (ESPN, whole pitch): possession, pass accuracy, long balls and crosses per 100 passes, and a pressing
  measure: opponent passes / (our tackles + interceptions + fouls), lower = more pressing. Understat's PPDA counts only
  actions in the opponent's 60% of the pitch, so the two differ in level; both are labelled. A club with fewer than
  3 matches of ESPN stats is low_sample; a match whose opponent has no stats is left out of the pressing measure.
Match-ups (per upcoming fixture): fit = sum_c share_c * opp_z_c (0 = neutral, for sorting only), and facts: each
  channel he leans on (share >= 0.25 and >= 1.25 x his position's prior) where the opponent ranks top 5 (concedes a
  lot: "weak") or bottom 5 ("strong") for that channel.
Missing / late data: a missing input file gives an empty section and a meta note, never zeros; shots stop at
  meta.shots_to (Understat has been down since 1 Nov 2026), which the UI must show.
"""
import math
from collections import defaultdict

CHANNELS = ("box_central", "box_wide", "outside_box", "header", "set_piece")
SET = {"FromCorner", "SetPiece", "DirectFreekick"}
K_XG = 1.0
K_GAMES = 5
LOW_XG, LOW_SHOTS = 1.0, 8
LEAN_SHARE, LEAN_RATIO = 0.25, 1.25
EDGE_RANKS = 5
ESPN_MIN_MATCHES = 3
POS = {1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"}
US_TO_FPL = {"BRI": "BHA", "FLH": "FUL", "LED": "LEE", "NOT": "NFO"}   # as understat.py


def channel(x, y, situation, shot_type):
    """The channel of one shot, or None for penalties."""
    if situation == "Penalty":
        return None
    if situation in SET:
        return "set_piece"
    if shot_type == "Head":
        return "header"
    if not (x >= 0.843 and 0.204 <= y <= 0.796):
        return "outside_box"
    return "box_central" if 0.37 <= y <= 0.63 else "box_wide"


def _shares(vals, total, prior, k):
    return {c: round((vals.get(c, 0.0) + k * prior[c]) / (total + k), 4) for c in CHANNELS}


def _norm(d):
    t = sum(d.values())
    return {c: (d.get(c, 0.0) / t if t else 1.0 / len(CHANNELS)) for c in CHANNELS}


def player_profiles(shots_cache, us_to_fpl, elements):
    """Per FPL player: shots, npxG, penalties, raw xG and shots by channel, shrunk shares, low_sample.
    Returns (players, priors by position)."""
    pos_of = {e["id"]: e["element_type"] for e in elements}
    xg = defaultdict(lambda: defaultdict(float))
    n = defaultdict(lambda: defaultdict(int))
    pens = defaultdict(int)
    for m in (shots_cache or {}).get("matches", {}).values():
        for r in m.get("shots") or []:
            fid = us_to_fpl.get(r[0])
            if fid is None or r[5] == "OwnGoal":
                continue
            c = channel(r[2], r[3], r[6], r[9])
            if c is None:
                pens[fid] += 1
                continue
            xg[fid][c] += r[4]
            n[fid][c] += 1
    pool = defaultdict(lambda: defaultdict(float))
    for fid, d in xg.items():
        for c, v in d.items():
            pool[pos_of.get(fid)][c] += v
    league = _norm({c: sum(pool[p][c] for p in pool) for c in CHANNELS})
    priors = {POS[p]: (_norm(pool[p]) if sum(pool[p].values()) >= 5 else league) for p in POS}
    out = {}
    for fid in set(us_to_fpl.values()):
        if fid not in pos_of:
            continue
        prior = priors[POS[pos_of[fid]]]
        tot, shots = sum(xg[fid].values()), sum(n[fid].values())
        out[fid] = {"shots": shots, "npxg": round(tot, 2), "pens": pens[fid],
                    "xg": {c: round(xg[fid].get(c, 0.0), 2) for c in CHANNELS},
                    "n": {c: n[fid].get(c, 0) for c in CHANNELS},
                    "share": _shares(xg[fid], tot, prior, K_XG),
                    "low_sample": tot < LOW_XG or shots < LOW_SHOTS}
        out[fid]["tags"] = [] if out[fid]["low_sample"] else leans(out[fid]["share"], prior)
    return out, {p: {c: round(v, 4) for c, v in d.items()} for p, d in priors.items()}


def leans(share, prior):
    """Channels a player leans on: share >= LEAN_SHARE and >= LEAN_RATIO x his position's prior."""
    return [c for c in CHANNELS if share[c] >= LEAN_SHARE and share[c] >= LEAN_RATIO * prior[c]]


def team_leaks(shots_cache, code_to_tid):
    """Per FPL club: matches, npxGA per match, xGA per match by channel (shrunk to the league mean), z and rank."""
    xga = defaultdict(lambda: defaultdict(float))
    games = defaultdict(int)
    for m in (shots_cache or {}).get("matches", {}).values():
        tid = {s: code_to_tid.get(US_TO_FPL.get(m[s], m[s])) for s in ("h", "a")}
        if None in tid.values():
            continue
        for s in ("h", "a"):
            games[tid[s]] += 1
        for r in m.get("shots") or []:
            c = channel(r[2], r[3], r[6], r[9])
            if c is None or r[5] == "OwnGoal":
                continue
            xga[tid["a" if r[8] == "h" else "h"]][c] += r[4]
    if not games:
        return {}
    mean = {c: sum(xga[t][c] for t in games) / sum(games.values()) for c in CHANNELS}
    per = {t: {c: (xga[t][c] + K_GAMES * mean[c]) / (g + K_GAMES) for c in CHANNELS} for t, g in games.items()}
    out = {t: {"games": games[t], "npxga_pm": round(sum(xga[t].values()) / games[t], 2),
               "xga_pm": {c: round(per[t][c], 3) for c in CHANNELS}, "z": {}, "rank": {}} for t in per}
    for c in CHANNELS:
        vals = [per[t][c] for t in per]
        mu = sum(vals) / len(vals)
        sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / len(vals)) or 1.0
        for i, t in enumerate(sorted(per, key=lambda t: (-per[t][c], t)), 1):
            out[t]["z"][c] = round((per[t][c] - mu) / sd, 2)
            out[t]["rank"][c] = i
    return out


def team_style(team_stats_doc, ppda_doc=None, season=None):
    """Per FPL club, from ESPN team match stats: possession, pass accuracy, long balls and crosses per 100 passes,
    pressing (opponent passes per tackle + interception + foul), matches, low_sample; plus Understat PPDA if any."""
    teams = (team_stats_doc or {}).get("teams") or {}
    by_match = {(t, x["match_id"]): x["stats"] for t, d in teams.items() for x in d.get("matches") or []}
    us_ppda = {}
    for title, t in (((ppda_doc or {}).get("seasons") or {}).get(str(season)) or {}).get("teams", {}).items():
        if t.get("fpl_id"):
            us_ppda[str(t["fpl_id"])] = (t.get("season") or {}).get("ppda")
    out = {}
    for t, d in teams.items():
        ms = d.get("matches") or []
        if not ms:
            continue
        def tot(k, rows=ms):
            return sum((x["stats"].get(k) or 0) for x in rows)
        passes = tot("totalPasses")
        press_rows = [(x, by_match.get((str(x["opp"]), x["match_id"]))) for x in ms]
        press_rows = [(x, o) for x, o in press_rows if o]
        actions = sum((x["stats"].get("totalTackles") or 0) + (x["stats"].get("interceptions") or 0)
                      + (x["stats"].get("foulsCommitted") or 0) for x, _ in press_rows)
        opp_passes = sum(o.get("totalPasses") or 0 for _, o in press_rows)
        opp_acc = sum(o.get("accuratePasses") or 0 for _, o in press_rows)
        opp_offs = sum(o.get("offsides") or 0 for _, o in press_rows)
        out[t] = {"matches": len(ms), "low_sample": len(ms) < ESPN_MIN_MATCHES,
                  "possession": round(tot("possessionPct") / len(ms), 1),
                  "pass_pct": round(100 * tot("accuratePasses") / passes, 1) if passes else None,
                  "long_per100": round(100 * tot("totalLongBalls") / passes, 1) if passes else None,
                  "cross_per100": round(100 * tot("totalCrosses") / passes, 2) if passes else None,
                  "press": round(opp_passes / actions, 2) if actions else None,
                  "press_matches": len(press_rows),
                  "fouls_pm": round(tot("foulsCommitted") / len(ms), 1),
                  "clear_pm": round(tot("totalClearance") / len(ms), 1),
                  "blocks_pm": round(tot("blockedShots") / len(ms), 1),
                  "opp_offsides_pm": round(opp_offs / len(press_rows), 1) if press_rows else None,
                  "opp_pass_pct": round(100 * opp_acc / opp_passes, 1) if opp_passes else None,
                  "ppda_understat": us_ppda.get(t)}
    return out


def classify_team_archetypes(style):
    """Per-club in-possession (attack) and out-of-possession (defence) archetypes from free ESPN match stats.
    Guardrail: requires >= ESPN_MIN_MATCHES matches; never fakes labels for low-sample clubs."""
    out = {}
    for tid, s in (style or {}).items():
        if not s or s.get("low_sample"):
            m = s.get("matches", 0) if s else 0
            out[tid] = {"eligible": False, "matches": m, "attack": None, "defence": None}
            continue
        poss = float(s.get("possession") or 0)
        pp = float(s.get("pass_pct") or 0)
        lng = float(s.get("long_per100") or 0)
        crs = float(s.get("cross_per100") or 0)
        prs = s.get("press")
        fls = float(s.get("fouls_pm") or 0)
        clr = float(s.get("clear_pm") or 0)
        blk = float(s.get("blocks_pm") or 0)
        ooff = s.get("opp_offsides_pm")
        opp_p = s.get("opp_pass_pct")

        # In-possession archetype
        if poss >= 55.0 and pp >= 85.0 and lng <= 11.5:
            att = {"id": "possession_control", "label": "Possession Control",
                   "proof": f"{poss:.1f}% possession, {pp:.1f}% pass accuracy, {lng:.1f} long balls/100"}
        elif lng >= 14.5 and poss < 48.0:
            att = {"id": "direct_long_ball", "label": "Direct & Long-Ball",
                   "proof": f"{lng:.1f} long balls/100 passes, {poss:.1f}% possession"}
        elif crs >= 4.5:
            att = {"id": "wide_crossing", "label": "Wide & Crossing-Heavy",
                   "proof": f"{crs:.2f} crosses/100 passes, {poss:.1f}% possession"}
        elif poss < 48.5:
            att = {"id": "counter_attacking", "label": "Counter-Attacking",
                   "proof": f"{poss:.1f}% possession, {lng:.1f} long balls/100, {crs:.2f} crosses/100"}
        else:
            att = {"id": "balanced_att", "label": "Balanced",
                   "proof": f"{poss:.1f}% possession, {pp:.1f}% pass accuracy"}

        # Out-of-possession archetype
        if prs is not None and (prs <= 11.0 or (prs <= 11.5 and opp_p is not None and opp_p <= 80.5)):
            off_txt = f", {ooff:.1f} opp. offsides/game" if ooff is not None else ""
            dfn = {"id": "high_press", "label": "High-Press",
                   "proof": f"{prs:.2f} opp. passes per def. action{off_txt}"}
        elif prs is not None and prs >= 13.5 and clr >= 25.0:
            dfn = {"id": "low_block", "label": "Low-Block",
                   "proof": f"{prs:.2f} opp. passes per def. action, {clr:.1f} clearances + {blk:.1f} blocks/game"}
        elif fls >= 13.0:
            opp_txt = f", {opp_p:.1f}% opp. pass accuracy" if opp_p is not None else ""
            dfn = {"id": "aggressive_physical", "label": "Aggressive & Physical",
                   "proof": f"{fls:.1f} fouls/game{opp_txt}"}
        else:
            prs_txt = f"{prs:.2f} opp. passes per def. action, " if prs is not None else ""
            dfn = {"id": "mid_block", "label": "Mid-Block",
                   "proof": f"{prs_txt}{clr:.1f} clearances/game, {fls:.1f} fouls/game"}

        out[tid] = {"eligible": True, "matches": s.get("matches", 0), "attack": att, "defence": dfn}
    return out


def matchups(players, priors, leaks, elements, fixtures, gws):
    """Per player (not low_sample), each upcoming fixture in gws: opponent, home, fit (sorting only) and facts."""
    team_of = {e["id"]: e["team"] for e in elements}
    pos_of = {e["id"]: POS[e["element_type"]] for e in elements}
    opps = defaultdict(list)
    for f in fixtures:
        if f.get("event") in gws and not f.get("finished"):
            opps[f["team_h"]].append((f["event"], f["team_a"], True))
            opps[f["team_a"]].append((f["event"], f["team_h"], False))
    out = {}
    for fid, p in players.items():
        if p["low_sample"] or fid not in team_of:
            continue
        prior = priors[pos_of[fid]]
        rows = []
        for gw, opp, home in sorted(opps.get(team_of[fid], [])):
            lk = leaks.get(opp)
            if not lk:
                continue
            facts = []
            for c in leans(p["share"], prior):
                r = lk["rank"][c]
                if r <= EDGE_RANKS or r > len(leaks) - EDGE_RANKS:
                    facts.append({"ch": c, "share": p["share"][c], "prior": prior[c], "opp_rank": r,
                                  "opp_xga_pm": lk["xga_pm"][c], "dir": "weak" if r <= EDGE_RANKS else "strong"})
            rows.append({"gw": gw, "opp": opp, "home": home,
                         "fit": round(sum(p["share"][c] * lk["z"][c] for c in CHANNELS), 3), "facts": facts})
        if rows:
            out[fid] = rows
    return out


# Config gate for Rank 4 Stage 2 (T-12): when True, players with a confirmed role shift and an eligible
# rolling shot window blend their recent 5-channel vector into their season archetype before scoring match-ups.
# Off by default so static vs. dynamic match-up scores can be compared before enabling live.
DYNAMIC_ARCHETYPE_BLEND = False
DYNAMIC_RECENT_WEIGHT = 0.50


def apply_dynamic_archetypes(players, priors, elements, role_shifts_doc, weight=DYNAMIC_RECENT_WEIGHT):
    """Blend recent rolling shot-channel shares into season shares for confirmed role-shift players.
    Returns count of players refreshed."""
    if not role_shifts_doc:
        return 0
    pos_of = {e["id"]: POS[e["element_type"]] for e in elements}
    rs_players = role_shifts_doc.get("players") or {}
    blended = 0
    for fid, p in players.items():
        if p.get("low_sample"):
            continue
        rs = rs_players.get(str(fid))
        if not rs or not rs.get("alert"):
            continue
        w3_sh = (rs.get("shots") or {}).get("w3_share")
        if not w3_sh:
            continue
        raw = {c: (1.0 - weight) * p["share"][c] + weight * float(w3_sh.get(c, 0.0)) for c in CHANNELS}
        tot = sum(raw.values()) or 1.0
        p["share"] = {c: round(raw[c] / tot, 4) for c in CHANNELS}
        p["tags"] = leans(p["share"], priors[pos_of[fid]])
        p["dynamic_blended"] = True
        blended += 1
    return blended


# Player archetypes (FL-271; display & scouting only, never alters xP or the planner).
# Derived strictly from free sources already collected (ESPN slot, Understat shots/creation/build-up,
# FPL defensive contributions & saves). Guardrail: >= 270 mins (3 full games); no forced labels.
ARCH_MIN_MINS = 270
ARCHETYPE_CATALOG = [
    {"id": "shot_stopper", "label": "Shot-Stopper", "group": "GK"},
    {"id": "low_vol_gk", "label": "Clean-Sheet Keeper", "group": "GK"},
    {"id": "set_piece_cb", "label": "Set-Piece / Aerial CB", "group": "CB"},
    {"id": "defcon_cb", "label": "Defcon Magnet CB", "group": "CB"},
    {"id": "ball_playing_cb", "label": "Ball-Playing CB", "group": "CB"},
    {"id": "attacking_wb", "label": "Attacking Wing-Back", "group": "FB"},
    {"id": "playmaking_fb", "label": "Playmaking Full-Back", "group": "FB"},
    {"id": "defcon_fb", "label": "Defensive / Defcon FB", "group": "FB"},
    {"id": "destroyer_dm", "label": "Destroyer / Defcon Anchor", "group": "DM/CM"},
    {"id": "deep_playmaker", "label": "Deep-Lying Playmaker", "group": "DM/CM"},
    {"id": "box_to_box", "label": "Box-to-Box #8", "group": "DM/CM"},
    {"id": "creator_10", "label": "Creator / #10", "group": "AM/W"},
    {"id": "shadow_striker", "label": "Shadow Striker", "group": "AM/W"},
    {"id": "inside_forward", "label": "Inside Forward", "group": "AM/W"},
    {"id": "long_range", "label": "Long-Range Shooter", "group": "AM/W"},
    {"id": "target_man", "label": "Target / Aerial Forward", "group": "ST"},
    {"id": "false_9", "label": "Link-Up / False 9", "group": "ST"},
    {"id": "poacher", "label": "Poacher / Box Finisher", "group": "ST"},
]
_ARCH_BY_ID = {a["id"]: a for a in ARCHETYPE_CATALOG}
_SLOT_TO_GROUP = {
    "GK": "GK",
    "CB": "CB", "LCB": "CB", "RCB": "CB",
    "LB": "FB", "RB": "FB", "LWB": "FB", "RWB": "FB",
    "DM": "DM/CM", "CDM": "DM/CM", "CM": "DM/CM", "LCM": "DM/CM", "RCM": "DM/CM",
    "AM": "AM/W", "CAM": "AM/W", "LW": "AM/W", "RW": "AM/W", "LM": "AM/W", "RM": "AM/W",
    "ST": "ST", "CF": "ST", "FW": "ST",
}


def _pitch_group(pos, slot, xa90, xgchain90):
    if slot and slot in _SLOT_TO_GROUP:
        return _SLOT_TO_GROUP[slot]
    if pos == "GKP":
        return "GK"
    if pos == "FWD":
        return "ST"
    if pos == "DEF":
        return "FB" if (xa90 >= 0.12 or xgchain90 >= 0.30) else "CB"
    return "AM/W"


def classify_archetypes(elements, us_players, shot_profiles, role_shifts_doc=None):
    """Rule-based player archetypes backed strictly by collected free metrics.
    Returns {fpl_id: {"eligible": bool, "group": str, "slot": str|None, "mins": int,
                      "id": str|None, "label": str|None, "proof": str|None}}."""
    rs_players = (role_shifts_doc or {}).get("players") or {}
    out = {}
    for e in elements:
        fid = e["id"]
        pos = POS.get(e.get("element_type"), "")
        mins = int(e.get("minutes") or 0)
        rs = rs_players.get(str(fid)) or {}
        slot = (rs.get("slot") or {}).get("season_slot")
        us = (us_players or {}).get(str(fid)) or {}
        sp = (shot_profiles or {}).get(fid) or {}
        us_mins = float(us.get("mins") or 0)
        p90_fpl = (90.0 / mins) if mins > 0 else 0.0
        p90_us = (90.0 / us_mins) if us_mins >= 90 else p90_fpl

        xa90 = float(e.get("expected_assists") or 0) * p90_fpl
        xgchain90 = float(us.get("xgchain") or 0) * p90_us
        grp = _pitch_group(pos, slot, xa90, xgchain90)

        if mins < ARCH_MIN_MINS:
            out[fid] = {
                "eligible": False, "group": grp, "slot": slot, "mins": mins,
                "id": None, "label": None, "proof": f"Under {ARCH_MIN_MINS} minutes played ({mins}').",
            }
            continue

        dc90 = float(e.get("defensive_contribution") or 0) * p90_fpl
        saves90 = float(e.get("saves") or 0) * p90_fpl
        xgc = float(e.get("expected_goals_conceded") or 0)
        gc = float(e.get("goals_conceded") or 0)
        xgc90 = xgc * p90_fpl
        g_prev = xgc - gc

        npxg = float(us.get("npxg") or e.get("expected_goals") or 0)
        npxg90 = npxg * p90_us
        kp90 = float(us.get("kp") or 0) * p90_us
        sib = float(us.get("sib") or 0)
        sib90 = sib * p90_us
        shots = float(us.get("shots") or sp.get("shots") or 0)
        sib_ratio = (sib / shots) if shots > 0 else 0.0
        buildup90 = float(us.get("xgbuildup") or 0) * p90_us
        head90 = float(us.get("head_xg") or 0) * p90_us
        sp_xg90 = float(us.get("sp_xg") or 0) * p90_us
        share = sp.get("share") or {}
        head_sh = float(share.get("header") or 0)
        sp_sh = float(share.get("set_piece") or 0)
        out_sh = float(share.get("outside_box") or 0)

        aid, proof = None, None
        if grp == "GK":
            if saves90 >= 3.0 or g_prev >= 2.0:
                aid = "shot_stopper"
                proof = f"{saves90:.1f} saves/90, {g_prev:+.1f} goals prevented (xGC − GC)"
            elif saves90 < 2.5 and xgc90 <= 1.15:
                aid = "low_vol_gk"
                proof = f"{xgc90:.2f} xG conceded/90, {saves90:.1f} saves/90"
        elif grp == "CB":
            if (head90 + sp_xg90) >= 0.12 or ((head_sh + sp_sh) >= 0.60 and shots >= 4):
                aid = "set_piece_cb"
                proof = f"{head90 + sp_xg90:.2f} headed + set-piece xG/90"
            elif dc90 >= 9.0:
                aid = "defcon_cb"
                proof = f"{dc90:.1f} defensive contributions/90"
            elif buildup90 >= 0.28:
                aid = "ball_playing_cb"
                proof = f"{buildup90:.2f} xGBuildup/90"
        elif grp == "FB":
            if (xa90 >= 0.14 or npxg90 >= 0.08) and xgchain90 >= 0.30:
                aid = "attacking_wb"
                proof = f"{xa90:.2f} xA/90, {xgchain90:.2f} xGChain/90"
            elif kp90 >= 1.1 or xa90 >= 0.14:
                aid = "playmaking_fb"
                proof = f"{kp90:.1f} key passes/90, {xa90:.2f} xA/90"
            elif dc90 >= 8.5 and xa90 < 0.10:
                aid = "defcon_fb"
                proof = f"{dc90:.1f} defensive contributions/90, {xa90:.2f} xA/90"
        elif grp == "DM/CM":
            if dc90 >= 10.0:
                aid = "destroyer_dm"
                proof = f"{dc90:.1f} defensive contributions/90"
            elif buildup90 >= 0.30 or kp90 >= 1.1:
                aid = "deep_playmaker"
                proof = f"{buildup90:.2f} xGBuildup/90, {kp90:.1f} key passes/90"
            elif dc90 >= 7.0 and (npxg90 >= 0.12 or xgchain90 >= 0.35):
                aid = "box_to_box"
                proof = f"{dc90:.1f} defensive contributions/90, {xgchain90:.2f} xGChain/90"
        elif grp == "AM/W":
            if slot in ("AM", "CAM", "CM") and npxg90 >= 0.28 and sib90 >= 1.3:
                aid = "shadow_striker"
                proof = f"{npxg90:.2f} npxG/90, {sib90:.1f} shots in box/90 from {slot}"
            elif xa90 >= 0.22 or (kp90 >= 1.8 and xa90 >= npxg90 * 0.75):
                aid = "creator_10"
                proof = f"{xa90:.2f} xA/90, {kp90:.1f} key passes/90"
            elif npxg90 >= 0.28 and sib90 >= 1.2:
                aid = "inside_forward"
                proof = f"{npxg90:.2f} npxG/90, {sib90:.1f} shots in box/90"
            elif out_sh >= 0.30 and shots >= 8:
                aid = "long_range"
                proof = f"{int(round(out_sh * 100))}% of his xG from outside the box"
        elif grp == "ST":
            if head_sh >= 0.28 and shots >= 8:
                aid = "target_man"
                proof = f"{head90:.2f} headed xG/90 ({int(round(head_sh * 100))}% of his xG)"
            elif xa90 >= 0.18 or (kp90 >= 1.3 and buildup90 >= 0.22):
                aid = "false_9"
                proof = f"{xa90:.2f} xA/90, {kp90:.1f} key passes/90, {buildup90:.2f} xGBuildup/90"
            elif npxg90 >= 0.35 and sib_ratio >= 0.75:
                aid = "poacher"
                proof = f"{npxg90:.2f} npxG/90, {int(round(sib_ratio * 100))}% of shots in the box"

        out[fid] = {
            "eligible": True, "group": grp, "slot": slot, "mins": mins,
            "id": aid, "label": _ARCH_BY_ID[aid]["label"] if aid else None,
            "proof": proof,
        }
    return out


def build_styles(shots_cache, us_players, team_stats_doc, ppda_doc, boot, fixtures, gws,
                 keep=None, built=None, role_shifts_doc=None, dynamic_blend=None):
    """The styles.json document. us_players: understat/fpl_players.json "players" ({fpl_id: {"us_id"...}}).
    keep: FPL ids published in data.json (others are dropped so every id resolves on the site)."""
    elements = boot["elements"]
    code_to_tid = {t["short_name"]: t["id"] for t in boot["teams"]}
    us_to_fpl = {v["us_id"]: int(k) for k, v in (us_players or {}).items()}
    players, priors = player_profiles(shots_cache, us_to_fpl, elements)
    use_dyn = DYNAMIC_ARCHETYPE_BLEND if dynamic_blend is None else bool(dynamic_blend)
    dyn_n = apply_dynamic_archetypes(players, priors, elements, role_shifts_doc) if use_dyn else 0
    leaks = team_leaks(shots_cache, code_to_tid)
    season = (shots_cache or {}).get("season")
    style = team_style(team_stats_doc, ppda_doc, season)
    team_archs = classify_team_archetypes(style)
    mu = matchups(players, priors, leaks, elements, fixtures, set(gws))
    archs = classify_archetypes(elements, us_players, players, role_shifts_doc)
    if keep is not None:
        players = {k: v for k, v in players.items() if k in keep}
        mu = {k: v for k, v in mu.items() if k in keep}
        archs = {k: v for k, v in archs.items() if k in keep}
    dates = [m["date"] for m in (shots_cache or {}).get("matches", {}).values() if m.get("date")]
    notes = []
    if not shots_cache:
        notes.append("no Understat shots: player and leak profiles empty")
    if not team_stats_doc:
        notes.append("no ESPN team stats: team styles empty")
    return {
        "meta": {"built": built, "shots_to": max(dates) if dates else None, "shot_matches": len(dates),
                 "espn_matches": sum(s["matches"] for s in style.values()) // 2,
                 "espn_pending": ((team_stats_doc or {}).get("meta") or {}).get("stats_pending"),
                 "gws": sorted(gws), "channels": list(CHANNELS),
                 "dynamic_archetype_blend": use_dyn, "dynamic_blended_players": dyn_n,
                 "arch_min_mins": ARCH_MIN_MINS,
                 "rules": {"k_xg": K_XG, "k_games": K_GAMES, "low_xg": LOW_XG, "low_shots": LOW_SHOTS,
                           "lean_share": LEAN_SHARE, "lean_ratio": LEAN_RATIO, "edge_ranks": EDGE_RANKS,
                           "espn_min_matches": ESPN_MIN_MATCHES, "arch_min_mins": ARCH_MIN_MINS},
                 "shadow": True, "notes": notes},
        "priors": priors,
        "archetype_catalog": ARCHETYPE_CATALOG,
        "archetypes": {str(k): v for k, v in sorted(archs.items())},
        "players": {str(k): v for k, v in sorted(players.items())},
        "teams": {str(t): {"leak": leaks.get(t), "style": style.get(str(t)), "archetype": team_archs.get(str(t))} for t in sorted(code_to_tid.values())},
        "fixtures": {str(k): v for k, v in sorted(mu.items())},
    }
