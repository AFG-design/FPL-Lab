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
        out[t] = {"matches": len(ms), "low_sample": len(ms) < ESPN_MIN_MATCHES,
                  "possession": round(tot("possessionPct") / len(ms), 1),
                  "pass_pct": round(100 * tot("accuratePasses") / passes, 1) if passes else None,
                  "long_per100": round(100 * tot("totalLongBalls") / passes, 1) if passes else None,
                  "cross_per100": round(100 * tot("totalCrosses") / passes, 2) if passes else None,
                  "press": round(opp_passes / actions, 2) if actions else None,
                  "press_matches": len(press_rows),
                  "ppda_understat": us_ppda.get(t)}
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
    mu = matchups(players, priors, leaks, elements, fixtures, set(gws))
    if keep is not None:
        players = {k: v for k, v in players.items() if k in keep}
        mu = {k: v for k, v in mu.items() if k in keep}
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
                 "rules": {"k_xg": K_XG, "k_games": K_GAMES, "low_xg": LOW_XG, "low_shots": LOW_SHOTS,
                           "lean_share": LEAN_SHARE, "lean_ratio": LEAN_RATIO, "edge_ranks": EDGE_RANKS,
                           "espn_min_matches": ESPN_MIN_MATCHES},
                 "shadow": True, "notes": notes},
        "priors": priors,
        "players": {str(k): v for k, v in sorted(players.items())},
        "teams": {str(t): {"leak": leaks.get(t), "style": style.get(str(t))} for t in sorted(code_to_tid.values())},
        "fixtures": {str(k): v for k, v in sorted(mu.items())},
    }
