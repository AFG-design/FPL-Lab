#!/usr/bin/env python3
"""Causal Analysis & Role-Shift Detector — Stage 1 (T-11): rolling behavioural proxies vs. season baselines.

Shadow / informational only: nothing here touches fplmodel.py xP or the planner.

Inputs (all free, all already collected):
  pstats                       FPL finished-match per-GW stats (minutes, threat, creativity, xG, xA, DefCon)
  slot_minutes/matches.json    ESPN finished match lineups (formation, starter slot/row, subs, date)
  understat/shots.json         Understat non-penalty shot rows (X, Y, xG, situation, shotType, date)
  understat/fpl_players.json   Understat id -> FPL id mapping
  FPL bootstrap                player positions and clubs

Hard guardrails:
  - A match counts toward a player's FPL rolling sample only when minutes >= MIN_MATCH_MINS (30'),
    filtering out brief sub cameos.
  - Minimum 3 qualifying matches (MIN_RECENT_MATCHES = 3) before a player is marked eligible:
    - FPL proxies also require >= MIN_RECENT_MINS (180') across the 3-match rolling window.
    - ESPN slot proxies require >= 3 starts.
    - Understat shot proxies require >= 3 matches with shots and >= MIN_RECENT_SHOTS (4) non-penalty shots
      in the 3-match window.
  - Players failing the guardrail get eligible=False with an explicit reason and never fire alerts.

Missing / late data:
  - Missing ESPN or Understat inputs omit that sub-section (None) and record a clear note in meta.notes,
    never silently defaulting to 0.
  - meta.shots_to and meta.espn_to report the latest match date covered by each source (e.g. Understat
    stopped at 2026-11-01 while offline).
"""
from collections import Counter, defaultdict
import math

import slot_minutes
import styles

POS = {1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"}
FPL_METRICS = ("threat90", "creativity90", "xgi90", "dc90")
SHOT_METRICS = ("shot_dist_m", "box_share", "xg_per_shot")

# Guardrails
MIN_MATCH_MINS = 30
MIN_RECENT_MATCHES = 3
MIN_RECENT_MINS = 180
MIN_RECENT_STARTS = 3
MIN_RECENT_SHOTS = 4

# Shrinkage weights toward position priors
K_MINS = 270.0   # 3 full matches for FPL per-90 rates
K_SHOTS = 8.0    # 8 shots for Understat shot distance / box share / xG per shot

# Minimum empirical match-to-match SD floors so near-zero variance cannot explode z-scores
SD_FLOORS = {
    "threat90": 8.0,
    "creativity90": 8.0,
    "xgi90": 0.15,
    "dc90": 2.0,
    "shot_dist_m": 3.0,
    "box_share": 0.18,
    "xg_per_shot": 0.05,
}

# Pitch dimensions (metres) for Understat normalized (X, Y) -> distance to goal centre (1.0, 0.5)
PITCH_LEN_M = 105.0
PITCH_WID_M = 68.0


def _shot_dist_m(x, y):
    return math.hypot((1.0 - float(x)) * PITCH_LEN_M, (0.5 - float(y)) * PITCH_WID_M)


def _in_box(x, y):
    return float(x) >= 0.843 and 0.204 <= float(y) <= 0.796


def _extract_fpl_row(gw, st):
    mins = int(st.get("minutes") or 0)
    xg = float(st.get("expected_goals") or 0.0)
    xa = float(st.get("expected_assists") or 0.0)
    xgi = st.get("expected_goal_involvements")
    xgi = float(xgi) if xgi is not None else (xg + xa)
    return {
        "gw": int(gw),
        "mins": mins,
        "threat": float(st.get("threat") or 0.0),
        "creativity": float(st.get("creativity") or 0.0),
        "xgi": xgi,
        "dc": float(st.get("defensive_contribution") or 0.0),
    }


def _fpl_rates(rows):
    mins = sum(r["mins"] for r in rows)
    if mins <= 0:
        return None
    scale = 90.0 / mins
    return {
        "threat90": sum(r["threat"] for r in rows) * scale,
        "creativity90": sum(r["creativity"] for r in rows) * scale,
        "xgi90": sum(r["xgi"] for r in rows) * scale,
        "dc90": sum(r["dc"] for r in rows) * scale,
    }


def compute_fpl_proxies(pstats, elements):
    """Compute season baseline (shrunk to position prior) and 3-/5-match rolling windows for FPL proxies.

    Returns (per_player_dict, priors_by_pos, sds_by_pos, gws_covered).
    """
    pos_of = {int(e["id"]): POS[e["element_type"]] for e in elements if e.get("element_type") in POS}

    # Gather qualifying matches (mins >= MIN_MATCH_MINS) per player, ordered by GW
    qual = {}
    all_gws = set()
    for pid_raw, gw_map in (pstats or {}).items():
        pid = int(pid_raw)
        if pid not in pos_of:
            continue
        rows = []
        for g_raw, st in (gw_map or {}).items():
            row = _extract_fpl_row(g_raw, st)
            if row["mins"] > 0:
                all_gws.add(row["gw"])
            if row["mins"] >= MIN_MATCH_MINS:
                rows.append(row)
        rows.sort(key=lambda r: r["gw"])
        if rows:
            qual[pid] = rows

    # Position priors (minutes-weighted per-90 across all qualifying appearances)
    pos_totals = defaultdict(lambda: {"mins": 0, "threat": 0.0, "creativity": 0.0, "xgi": 0.0, "dc": 0.0})
    league_tot = {"mins": 0, "threat": 0.0, "creativity": 0.0, "xgi": 0.0, "dc": 0.0}
    pos_match_rates = defaultdict(lambda: defaultdict(list))

    for pid, rows in qual.items():
        pos = pos_of[pid]
        for r in rows:
            for tgt in (pos_totals[pos], league_tot):
                tgt["mins"] += r["mins"]
                tgt["threat"] += r["threat"]
                tgt["creativity"] += r["creativity"]
                tgt["xgi"] += r["xgi"]
                tgt["dc"] += r["dc"]
            sc = 90.0 / r["mins"]
            pos_match_rates[pos]["threat90"].append(r["threat"] * sc)
            pos_match_rates[pos]["creativity90"].append(r["creativity"] * sc)
            pos_match_rates[pos]["xgi90"].append(r["xgi"] * sc)
            pos_match_rates[pos]["dc90"].append(r["dc"] * sc)

    def _prior_from(tot):
        m = tot["mins"]
        if m <= 0:
            return {k: 0.0 for k in FPL_METRICS}
        sc = 90.0 / m
        return {
            "threat90": tot["threat"] * sc,
            "creativity90": tot["creativity"] * sc,
            "xgi90": tot["xgi"] * sc,
            "dc90": tot["dc"] * sc,
        }

    league_prior = _prior_from(league_tot)
    priors = {}
    sds = {}
    for pos in POS.values():
        priors[pos] = _prior_from(pos_totals[pos]) if pos_totals[pos]["mins"] >= 270 else dict(league_prior)
        sds[pos] = {}
        for k in FPL_METRICS:
            vals = pos_match_rates[pos][k]
            if len(vals) >= 10:
                mu = sum(vals) / len(vals)
                sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / len(vals))
            else:
                sd = SD_FLOORS[k]
            sds[pos][k] = max(SD_FLOORS[k], sd)

    out = {}
    for pid, pos in pos_of.items():
        rows = qual.get(pid) or []
        n = len(rows)
        if n == 0:
            continue
        prior = priors[pos]
        sd_pos = sds[pos]
        tot_mins = sum(r["mins"] for r in rows)
        raw_season = _fpl_rates(rows)
        # Shrink season rate toward position prior with K_MINS
        k_games = K_MINS / 90.0
        n_games = tot_mins / 90.0
        baseline = {
            k: (raw_season[k] * n_games + prior[k] * k_games) / (n_games + k_games)
            for k in FPL_METRICS
        }

        w3_rows = rows[-3:] if n >= MIN_RECENT_MATCHES else []
        w5_rows = rows[-5:] if n >= 5 else []
        w3_mins = sum(r["mins"] for r in w3_rows)
        w5_mins = sum(r["mins"] for r in w5_rows)

        if n < MIN_RECENT_MATCHES:
            eligible, reason = False, f"<{MIN_RECENT_MATCHES} qualifying matches ({n})"
        elif w3_mins < MIN_RECENT_MINS:
            eligible, reason = False, f"<{MIN_RECENT_MINS} mins in last 3 ({w3_mins})"
        else:
            eligible, reason = True, None

        w3_rates = _fpl_rates(w3_rows) if w3_rows else None
        w5_rates = _fpl_rates(w5_rows) if w5_rows else None

        metrics_out = {}
        for k in FPL_METRICS:
            b = baseline[k]
            entry = {
                "baseline": round(b, 2),
                "raw_season": round(raw_season[k], 2),
                "w3": round(w3_rates[k], 2) if w3_rates else None,
                "d3": round(w3_rates[k] - b, 2) if w3_rates else None,
                "z3": round((w3_rates[k] - b) / (sd_pos[k] / math.sqrt(3.0)), 2) if (w3_rates and eligible) else None,
                "w5": round(w5_rates[k], 2) if w5_rates else None,
                "d5": round(w5_rates[k] - b, 2) if w5_rates else None,
                "z5": round((w5_rates[k] - b) / (sd_pos[k] / math.sqrt(5.0)), 2) if (w5_rates and eligible) else None,
            }
            metrics_out[k] = entry

        out[pid] = {
            "matches": n,
            "mins": tot_mins,
            "w3_mins": w3_mins,
            "w5_mins": w5_mins,
            "eligible": eligible,
            "reason": reason,
            "metrics": metrics_out,
        }

    priors_round = {p: {k: round(v, 2) for k, v in d.items()} for p, d in priors.items()}
    sds_round = {p: {k: round(v, 2) for k, v in d.items()} for p, d in sds.items()}
    return out, priors_round, sds_round, sorted(all_gws)


def compute_slot_shifts(espn_matches_doc, fpl_teams, fpl_players):
    """Compute tactical pitch-slot and pitch-depth (row 1..5) rolling shifts from ESPN matches.

    Returns (per_player_dict, meta_info).
    """
    matches_map = (espn_matches_doc or {}).get("matches") or {}
    if not matches_map:
        return {}, {"matches": 0, "to": None}

    team_name_to_id = {}
    for t in fpl_teams:
        tid = int(t["id"])
        team_name_to_id[slot_minutes.team_key(t["name"])] = tid
        if t.get("short_name"):
            team_name_to_id[slot_minutes.norm(t["short_name"])] = tid

    squad_by_team = defaultdict(list)
    for p in fpl_players:
        squad_by_team[int(p["team"])].append(p)

    # Sort matches chronologically by (date, id)
    ordered = sorted(
        matches_map.values(),
        key=lambda m: (str(m.get("date") or ""), str(m.get("id") or "")),
    )
    dates = [str(m.get("date") or "")[:10] for m in ordered if m.get("date")]
    id_cache = {}

    def resolve(fpl_tid, espn_pid, pname):
        key = (fpl_tid, str(espn_pid))
        if key not in id_cache:
            id_cache[key] = slot_minutes.match_player_id(pname, squad_by_team.get(fpl_tid, []))
        return id_cache[key]

    starts_by_player = defaultdict(list)
    used_matches = 0
    for m in ordered:
        rosters = m.get("rosters") or []
        if not rosters:
            continue
        used_matches += 1
        mdate = str(m.get("date") or "")[:10]
        for r in rosters:
            fpl_tid = team_name_to_id.get(slot_minutes.team_key(r.get("team_name") or ""))
            formation = (r.get("formation") or "").strip()
            if fpl_tid is None or not formation:
                continue
            for p in r.get("starters") or []:
                pid = p.get("id")
                pname = p.get("name") or ""
                if pid is None:
                    continue
                fid = resolve(fpl_tid, pid, pname)
                if fid is None:
                    continue
                row, _col, _grp, lbl = slot_minutes.pos_info(p.get("pos"), formation)
                starts_by_player[fid].append({
                    "date": mdate,
                    "row": row,
                    "label": lbl,
                    "formation": formation,
                })

    out = {}
    for fid, st_list in starts_by_player.items():
        n = len(st_list)
        season_row = sum(x["row"] for x in st_list) / n
        season_slot = Counter(x["label"] for x in st_list).most_common(1)[0][0]
        eligible = n >= MIN_RECENT_STARTS
        reason = None if eligible else f"<{MIN_RECENT_STARTS} starts ({n})"

        w3 = st_list[-3:] if n >= MIN_RECENT_STARTS else []
        w5 = st_list[-5:] if n >= 5 else []
        w3_row = sum(x["row"] for x in w3) / len(w3) if w3 else None
        w5_row = sum(x["row"] for x in w5) / len(w5) if w5 else None

        w3_slot, w3_cnt = Counter(x["label"] for x in w3).most_common(1)[0] if w3 else (None, 0)
        prior_list = st_list[:-3] if n > MIN_RECENT_STARTS else []
        prior_slot = Counter(x["label"] for x in prior_list).most_common(1)[0][0] if prior_list else season_slot
        prior_row = (sum(x["row"] for x in prior_list) / len(prior_list)) if prior_list else season_row

        slot_changed = bool(eligible and prior_list and w3_slot != prior_slot and w3_cnt >= 2)

        out[fid] = {
            "starts": n,
            "eligible": eligible,
            "reason": reason,
            "season_row": round(season_row, 2),
            "prior_row": round(prior_row, 2),
            "season_slot": season_slot,
            "prior_slot": prior_slot,
            "w3_row": round(w3_row, 2) if w3_row is not None else None,
            "row_d3": round(w3_row - prior_row, 2) if (w3_row is not None and eligible) else None,
            "w5_row": round(w5_row, 2) if w5_row is not None else None,
            "row_d5": round(w5_row - season_row, 2) if (w5_row is not None and eligible) else None,
            "w3_slot": w3_slot,
            "w3_slot_count": w3_cnt,
            "slot_changed": slot_changed,
            "slot_shift": f"{prior_slot} → {w3_slot}" if slot_changed else None,
        }

    return out, {"matches": used_matches, "to": max(dates) if dates else None}


def compute_shot_shifts(shots_cache, us_players, elements):
    """Compute Understat shot-location (avg distance, box share, xG/shot) and 5-channel rolling shifts.

    Returns (per_player_dict, priors_by_pos, sds_by_pos, meta_info).
    """
    matches_map = (shots_cache or {}).get("matches") or {}
    if not matches_map or not us_players:
        return {}, {}, {}, {"matches": 0, "to": None}

    us_to_fpl = {int(v["us_id"]): int(k) for k, v in us_players.items() if v.get("us_id") is not None}
    pos_of = {int(e["id"]): POS[e["element_type"]] for e in elements if e.get("element_type") in POS}

    ordered = sorted(
        matches_map.items(),
        key=lambda kv: (str(kv[1].get("date") or ""), str(kv[0])),
    )
    dates = [str(m.get("date") or "")[:10] for _, m in ordered if m.get("date")]

    # Per player: chronological list of matches where they took >=1 non-penalty shot
    per_match = defaultdict(list)
    pos_shot_acc = defaultdict(lambda: {"n": 0, "dist": 0.0, "box": 0, "xg": 0.0, "ch": defaultdict(float)})
    league_acc = {"n": 0, "dist": 0.0, "box": 0, "xg": 0.0, "ch": defaultdict(float)}
    pos_match_vals = defaultdict(lambda: defaultdict(list))

    for mid, m in ordered:
        by_p = defaultdict(list)
        for r in m.get("shots") or []:
            fid = us_to_fpl.get(r[0])
            if fid is None or fid not in pos_of or r[5] == "OwnGoal":
                continue
            ch = styles.channel(r[2], r[3], r[6], r[9])
            if ch is None:
                continue  # exclude penalties
            by_p[fid].append((_shot_dist_m(r[2], r[3]), 1 if _in_box(r[2], r[3]) else 0, float(r[4]), ch))

        mdate = str(m.get("date") or "")[:10]
        for fid, srows in by_p.items():
            pos = pos_of[fid]
            cnt = len(srows)
            dist_sum = sum(x[0] for x in srows)
            box_sum = sum(x[1] for x in srows)
            xg_sum = sum(x[2] for x in srows)
            ch_xg = defaultdict(float)
            for _, _, xv, ch in srows:
                ch_xg[ch] += xv
            per_match[fid].append({
                "date": mdate, "n": cnt, "dist": dist_sum, "box": box_sum, "xg": xg_sum, "ch": dict(ch_xg),
            })
            for tgt in (pos_shot_acc[pos], league_acc):
                tgt["n"] += cnt
                tgt["dist"] += dist_sum
                tgt["box"] += box_sum
                tgt["xg"] += xg_sum
                for ch, xv in ch_xg.items():
                    tgt["ch"][ch] += xv
            pos_match_vals[pos]["shot_dist_m"].append(dist_sum / cnt)
            pos_match_vals[pos]["box_share"].append(box_sum / cnt)
            pos_match_vals[pos]["xg_per_shot"].append(xg_sum / cnt)

    def _shot_prior(acc):
        n = acc["n"]
        if n <= 0:
            return {"shot_dist_m": 16.0, "box_share": 0.6, "xg_per_shot": 0.11}
        return {
            "shot_dist_m": acc["dist"] / n,
            "box_share": acc["box"] / n,
            "xg_per_shot": acc["xg"] / n,
        }

    league_prior = _shot_prior(league_acc)
    league_ch = styles._norm(league_acc["ch"])
    priors = {}
    ch_priors = {}
    sds = {}
    for pos in POS.values():
        priors[pos] = _shot_prior(pos_shot_acc[pos]) if pos_shot_acc[pos]["n"] >= 20 else dict(league_prior)
        ch_priors[pos] = styles._norm(pos_shot_acc[pos]["ch"]) if sum(pos_shot_acc[pos]["ch"].values()) >= 5 else league_ch
        sds[pos] = {}
        for k in SHOT_METRICS:
            vals = pos_match_vals[pos][k]
            if len(vals) >= 10:
                mu = sum(vals) / len(vals)
                sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / len(vals))
            else:
                sd = SD_FLOORS[k]
            sds[pos][k] = max(SD_FLOORS[k], sd)

    def _agg(ms):
        n = sum(x["n"] for x in ms)
        if n <= 0:
            return None
        ch = defaultdict(float)
        for x in ms:
            for c, v in x["ch"].items():
                ch[c] += v
        return {
            "n": n,
            "xg": sum(x["xg"] for x in ms),
            "shot_dist_m": sum(x["dist"] for x in ms) / n,
            "box_share": sum(x["box"] for x in ms) / n,
            "xg_per_shot": sum(x["xg"] for x in ms) / n,
            "ch": dict(ch),
        }

    out = {}
    for fid, ms in per_match.items():
        pos = pos_of[fid]
        prior = priors[pos]
        sd_pos = sds[pos]
        n_m = len(ms)
        tot = _agg(ms)
        if not tot:
            continue
        baseline = {
            k: (tot[k] * tot["n"] + prior[k] * K_SHOTS) / (tot["n"] + K_SHOTS)
            for k in SHOT_METRICS
        }

        w3_ms = ms[-3:] if n_m >= MIN_RECENT_MATCHES else []
        w5_ms = ms[-5:] if n_m >= 5 else []
        w3 = _agg(w3_ms) if w3_ms else None
        w5 = _agg(w5_ms) if w5_ms else None
        w3_shots = w3["n"] if w3 else 0
        w5_shots = w5["n"] if w5 else 0

        if n_m < MIN_RECENT_MATCHES:
            eligible, reason = False, f"<{MIN_RECENT_MATCHES} shot matches ({n_m})"
        elif w3_shots < MIN_RECENT_SHOTS:
            eligible, reason = False, f"<{MIN_RECENT_SHOTS} shots in last 3 ({w3_shots})"
        else:
            eligible, reason = True, None

        metrics_out = {}
        for k in SHOT_METRICS:
            b = baseline[k]
            dp = 1 if k == "shot_dist_m" else 3
            metrics_out[k] = {
                "baseline": round(b, dp),
                "raw_season": round(tot[k], dp),
                "w3": round(w3[k], dp) if w3 else None,
                "d3": round(w3[k] - b, dp) if w3 else None,
                "z3": round((w3[k] - b) / (sd_pos[k] / math.sqrt(3.0)), 2) if (w3 and eligible) else None,
                "w5": round(w5[k], dp) if w5 else None,
                "d5": round(w5[k] - b, dp) if w5 else None,
                "z5": round((w5[k] - b) / (sd_pos[k] / math.sqrt(5.0)), 2) if (w5 and eligible) else None,
            }

        out[fid] = {
            "matches": n_m,
            "shots": tot["n"],
            "w3_shots": w3_shots,
            "w5_shots": w5_shots,
            "eligible": eligible,
            "reason": reason,
            "metrics": metrics_out,
            # Rolling 5-channel shot-style vectors ready for Stage 2 dynamic archetype refresh
            "w3_share": styles._shares(w3["ch"], w3["xg"], ch_priors[pos], styles.K_XG) if (w3 and eligible) else None,
            "w5_share": styles._shares(w5["ch"], w5["xg"], ch_priors[pos], styles.K_XG) if (w5 and eligible) else None,
        }

    priors_round = {p: {k: round(v, 2) for k, v in d.items()} for p, d in priors.items()}
    sds_round = {p: {k: round(v, 2) for k, v in d.items()} for p, d in sds.items()}
    return out, priors_round, sds_round, {"matches": len(matches_map), "to": max(dates) if dates else None}


# Calibrated Stage 2 (T-12) alert thresholds from causal GW4..GW11 replay (tools/calibrate_role_shifts.py):
# Medium tier fires ~18 alerts/GW (~6.6% of eligible players) while enforcing the hard 3-match minimum.
ALERT_THRESHOLDS = {
    "row_delta_min": 0.75,      # ESPN pitch-depth shift (rows 1..5) alongside slot change in >=2 of last 3 starts
    "fpl_z_min": 1.75,          # FPL Threat/90, Creativity/90, or xGI/90 z3 cutoff
    "fpl_ratio_min": 1.35,      # Threat/90 & Creativity/90 must be >=1.35x baseline
    "xgi_delta_min": 0.18,      # xGI/90 must rise by >=0.18 per 90
    "shot_z_min": 1.50,         # Understat shot-distance or box-share z3 cutoff
    "shot_dist_drop_min": 3.0,  # Avg shot distance drop >=3.0m
    "box_share_delta_min": 0.20,
}


def classify_alert(p, shots_to=None):
    """Evaluate calibrated alert rules for one player. Returns None if ineligible or no threshold crossed."""
    if not p.get("eligible"):
        return None
    T = ALERT_THRESHOLDS
    reasons = []
    dirs = set()

    sl = p.get("slot")
    if sl and sl.get("eligible") and sl.get("slot_changed"):
        rd = sl.get("row_d3") or 0.0
        if abs(rd) >= T["row_delta_min"]:
            cnt = sl.get("w3_slot_count") or 0
            reasons.append({
                "kind": "slot",
                "text": f"Started at {sl['w3_slot']} in {cnt} of last 3 starts (was {sl['prior_slot']}, pitch depth {rd:+.1f} rows)",
            })
            dirs.add("up" if rd > 0 else "down")

    fp = p.get("fpl")
    if fp and fp.get("eligible"):
        th = fp["metrics"]["threat90"]
        cr = fp["metrics"]["creativity90"]
        xg = fp["metrics"]["xgi90"]
        if th["z3"] is not None and th["z3"] >= T["fpl_z_min"] and th["baseline"] > 0 and th["w3"] / th["baseline"] >= T["fpl_ratio_min"]:
            mult = th["w3"] / th["baseline"]
            reasons.append({
                "kind": "fpl",
                "text": f"Threat/90 up {mult:.1f}× ({th['baseline']:.1f} → {th['w3']:.1f}) over last 3 matches",
            })
            dirs.add("up")
        if cr["z3"] is not None and cr["z3"] >= T["fpl_z_min"] and cr["baseline"] > 0 and cr["w3"] / cr["baseline"] >= T["fpl_ratio_min"]:
            mult = cr["w3"] / cr["baseline"]
            reasons.append({
                "kind": "fpl",
                "text": f"Creativity/90 up {mult:.1f}× ({cr['baseline']:.1f} → {cr['w3']:.1f}) over last 3 matches",
            })
            dirs.add("side")
        if xg["z3"] is not None and xg["z3"] >= T["fpl_z_min"] and (xg["w3"] - xg["baseline"]) >= T["xgi_delta_min"]:
            reasons.append({
                "kind": "fpl",
                "text": f"xGI/90 up from {xg['baseline']:.2f} to {xg['w3']:.2f} over last 3 matches",
            })
            dirs.add("up")

    sh = p.get("shots")
    if sh and sh.get("eligible"):
        sd = sh["metrics"]["shot_dist_m"]
        bs = sh["metrics"]["box_share"]
        date_tag = f" (shots to {shots_to})" if shots_to else ""
        if sd["z3"] is not None and sd["z3"] <= -T["shot_z_min"] and (sd["d3"] or 0) <= -T["shot_dist_drop_min"]:
            reasons.append({
                "kind": "shots",
                "text": f"Avg shot distance dropped from {sd['baseline']:.1f}m to {sd['w3']:.1f}m over last 3 shot matches{date_tag}",
            })
            dirs.add("up")
        elif bs["z3"] is not None and bs["z3"] >= T["shot_z_min"] and (bs["d3"] or 0) >= T["box_share_delta_min"]:
            reasons.append({
                "kind": "shots",
                "text": f"Box-shot share up from {round(bs['baseline'] * 100)}% to {round(bs['w3'] * 100)}% over last 3 shot matches{date_tag}",
            })
            dirs.add("up")

    if not reasons:
        return None
    if "up" in dirs:
        direction, label = "up", "Attacking shift"
    elif "down" in dirs:
        direction, label = "down", "Deeper role"
    else:
        direction, label = "side", "Creative shift"
    return {"dir": direction, "label": label, "reasons": reasons}


def build_role_shifts(pstats, espn_matches_doc, shots_cache, us_players, boot, keep=None, built=None):
    """Build the complete site/role-shifts.json payload.

    Pure function (no network or disk I/O) so it can be unit-tested and run in calibration scripts.
    """
    elements = (boot or {}).get("elements") or []
    teams = (boot or {}).get("teams") or []
    pos_of = {int(e["id"]): POS[e["element_type"]] for e in elements if e.get("element_type") in POS}

    fpl_p, fpl_priors, fpl_sds, fpl_gws = compute_fpl_proxies(pstats, elements)
    slot_p, slot_meta = compute_slot_shifts(espn_matches_doc, teams, elements)
    shot_p, shot_priors, shot_sds, shot_meta = compute_shot_shifts(shots_cache, us_players, elements)

    keep_set = {int(k) for k in keep} if keep is not None else set(pos_of)
    all_pids = sorted((set(fpl_p) | set(slot_p) | set(shot_p)) & keep_set)

    players_out = {}
    for pid in all_pids:
        fp = fpl_p.get(pid)
        sl = slot_p.get(pid)
        sh = shot_p.get(pid)
        eligible = bool((fp and fp["eligible"]) or (sl and sl["eligible"]) or (sh and sh["eligible"]))
        entry = {
            "pos": pos_of.get(pid),
            "eligible": eligible,
            "fpl": fp,
            "slot": sl,
            "shots": sh,
        }
        entry["alert"] = classify_alert(entry, shots_to=shot_meta["to"])
        players_out[str(pid)] = entry

    notes = []
    if not slot_meta["matches"]:
        notes.append("No ESPN match lineups cached: tactical slot shifts unavailable")
    if not shot_meta["matches"]:
        notes.append("No Understat shots cached: shot-location shifts unavailable")
    elif shot_meta["to"] and slot_meta["to"] and shot_meta["to"] < slot_meta["to"]:
        notes.append(f"Understat shots stop at {shot_meta['to']} (ESPN lineups through {slot_meta['to']})")

    return {
        "meta": {
            "built": built,
            "fpl_gws": fpl_gws,
            "espn_matches": slot_meta["matches"],
            "espn_to": slot_meta["to"],
            "shots_matches": shot_meta["matches"],
            "shots_to": shot_meta["to"],
            "players": len(players_out),
            "eligible_players": sum(1 for p in players_out.values() if p["eligible"]),
            "alerts": sum(1 for p in players_out.values() if p.get("alert")),
            "guardrails": {
                "min_matches": MIN_RECENT_MATCHES,
                "min_match_mins": MIN_MATCH_MINS,
                "min_recent_mins": MIN_RECENT_MINS,
                "min_recent_starts": MIN_RECENT_STARTS,
                "min_recent_shots": MIN_RECENT_SHOTS,
            },
            "thresholds": dict(ALERT_THRESHOLDS),
            "notes": notes,
        },
        "priors": {
            "fpl": fpl_priors,
            "fpl_sd": fpl_sds,
            "shots": shot_priors,
            "shots_sd": shot_sds,
        },
        "players": players_out,
    }
