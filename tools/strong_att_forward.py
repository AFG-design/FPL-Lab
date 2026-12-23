#!/usr/bin/env python3
"""Prospective forward-test logger and scorer for the FL-238 strong-attack odds-weight experiment.

Pre-registered forward-test protocol (defined BEFORE GW12 results arrive):
  - Evaluation window: 2026/27 GW12-GW38 (27 GWs; target N >= 100 strong-attack team-fixtures).
  - Strict pre-deadline odds & timestamps: reads history/fixture_odds_gw{gw}.json and requires
    BOTH odds_snapshot_built < deadline_time AND recorded_at < deadline_time. Refuses to fall
    back to post-deadline odds or to record/modify a GW once its deadline has passed or any
    fixture has finished.
  - Automated capture: wired into scripts/refresh.py (`--record-auto`) after odds.py and
    build.py/validate.py. Before a GW deadline, refreshes history/strong_att_exp_gw{gw}.json
    when a newer pre-deadline Odds API checkpoint (72h -> 24h -> 3h) arrives; once the deadline
    passes, the file is strictly frozen (write-once). Never modifies site/data.json,
    fplmodel.py defaults (direct_w = 0.85), or existing history/ files.

Pre-registered success criteria (evaluated at GW38 across GW12-GW38 strong-attack fixtures; --score says
PENDING until the FPL API marks GW38 finished, however many fixtures are scored by then):
  1. Goal-scoring (non-OG goals): candidate lowers both MAE (delta_mae < 0) and Poisson
     deviance (delta_dev < 0), with the GW-clustered paired 95% CI on delta_dev (or delta_mae)
     wholly below zero.
  2. Opposing keeper clean sheets (1[raw_goals == 0], including OGs): candidate does not
     materially worsen CS Log-loss (delta_ll <= +0.002 and 95% CI not wholly above zero).
  3. Live adoption still requires passing the full CLAUDE.md backtest.py --compare and
     bench.py decision-table checks before changing fplmodel.py defaults.

Usage:
  # Automated pre-deadline capture (called by scripts/refresh.py; uses FPL API if raw/ absent):
  python3 tools/strong_att_forward.py --record-auto

  # Manual pre-deadline capture for a specific GW:
  python3 tools/strong_att_forward.py --record --gw 12

  # Dry-run without writing a file (e.g. to verify on an unplayed GW snapshot):
  python3 tools/strong_att_forward.py --record --gw 11 --dry-run

  # Score all recorded forward-test snapshots and list any missed GWs:
  python3 tools/strong_att_forward.py --score
"""
import argparse
import datetime as dt
import glob
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
if REPO not in sys.path:
    sys.path.insert(0, REPO)

import fplmodel
import odds as odds_mod
from tools.strong_att_odds_exp import (
    BASE_DIRECT_W,
    CAND_STRONG_DIRECT_W,
    CS_K,
    STRONG_ATT_THRESHOLD,
    _fmt_ci,
    _parse_iso,
    _raw_og_by_fixture,
    summarise_subset,
)

EVAL_MIN_GW = 12
EVAL_MAX_GW = 38
EVAL_MIN_STRONG_N = 100
MAX_CS_LL_REGRESSION = 0.002


def _load_json(path):
    with open(path) as fh:
        return json.load(fh)


def _fetch_fpl_bootstrap_and_fixtures(raw_dir=None, use_api=None):
    """Load (boot, fixtures, source) from local raw_dir or the public FPL API."""
    raw_dir = raw_dir or os.path.join(REPO, "raw")
    boot_path = os.path.join(raw_dir, "bootstrap.json")
    fx_path = os.path.join(raw_dir, "fixtures.json")
    if use_api is None:
        use_api = not (os.path.exists(boot_path) and os.path.exists(fx_path))
    if use_api:
        return odds_mod.fpl("/bootstrap-static/"), odds_mod.fpl("/fixtures/"), "fpl_api"
    return _load_json(boot_path), _load_json(fx_path), "raw"


def _load_lives_before(gw, raw_dir=None, use_api=False):
    """Load live GW payloads strictly before `gw` (g < gw)."""
    lives = {}
    if use_api:
        for g in range(1, int(gw)):
            lives[g] = odds_mod.fpl(f"/event/{g}/live/")
        return lives
    raw_dir = raw_dir or os.path.join(REPO, "raw")
    for fn in sorted(os.listdir(raw_dir)):
        if fn.startswith("live") and fn.endswith(".json"):
            g = int(fn[4:-5])
            if g < gw:
                lives[g] = _load_json(os.path.join(raw_dir, fn))
    return lives


def _select_pre_deadline_snapshot(hist_odds, deadline_dt):
    """Pick the latest Odds API snapshot strictly before deadline_dt.

    Returns (label, built_iso, rows) or raises ValueError if none is valid.
    """
    snaps = (hist_odds or {}).get("snapshots") or {}
    valid = []
    for label, snap in snaps.items():
        built_str = snap.get("built")
        built_dt = _parse_iso(built_str)
        rows = snap.get("rows") or []
        if built_dt is None or not rows:
            continue
        if built_dt < deadline_dt:
            valid.append((built_dt, str(label), built_str, rows))
    if not valid:
        raise ValueError(
            f"No pre-deadline snapshot (built < {deadline_dt.isoformat()}) found in fixture_odds history."
        )
    valid.sort(key=lambda x: x[0])
    _, label, built_str, rows = valid[-1]
    return label, built_str, rows


def build_gw_record(gw, raw_dir=None, hist_dir=None, priors_path=None, odds_path=None,
                    now=None, use_api=None, boot=None, fx=None, lives=None, require_pre_deadline_now=False):
    """Build a pre-deadline paired forecast record for `gw` without mutating any files."""
    raw_dir = raw_dir or os.path.join(REPO, "raw")
    hist_dir = hist_dir or os.path.join(REPO, "history")
    priors_path = priors_path or os.path.join(REPO, "priors.json")
    odds_path = odds_path or os.path.join(REPO, "odds", "odds.json")
    now_dt = now or dt.datetime.now(dt.timezone.utc)

    source = "injected"
    if boot is None or fx is None:
        boot, fx, source = _fetch_fpl_bootstrap_and_fixtures(raw_dir=raw_dir, use_api=use_api)

    ev = next((e for e in boot.get("events", []) if int(e["id"]) == int(gw)), None)
    if not ev or not ev.get("deadline_time"):
        raise ValueError(f"GW{gw} not found or missing deadline_time in bootstrap")
    deadline_str = ev["deadline_time"]
    deadline_dt = _parse_iso(deadline_str)

    if require_pre_deadline_now and now_dt >= deadline_dt:
        raise ValueError(
            f"GW{gw} deadline ({deadline_str}) has already passed (now={now_dt.isoformat()}); refusing to record."
        )

    gw_fixtures = [f for f in fx if f.get("event") == gw]
    if not gw_fixtures:
        raise ValueError(f"No fixtures found for GW{gw} in fixtures")
    if any(f.get("finished") for f in gw_fixtures):
        raise ValueError(f"GW{gw} already has finished fixtures; refusing to record.")

    fo_path = os.path.join(hist_dir, f"fixture_odds_gw{gw}.json")
    if not os.path.exists(fo_path):
        raise FileNotFoundError(
            f"Missing pre-deadline odds snapshot {fo_path}; refusing to fall back to post-deadline odds."
        )
    hist_odds = _load_json(fo_path)
    snap_label, snap_built, snap_rows = _select_pre_deadline_snapshot(hist_odds, deadline_dt)

    if lives is None:
        # Live GWs come from the same place as boot/fx: the FPL API when this function fetched from it, or when the
        # caller says so (record_auto passes use_api=True with the boot/fx it already fetched, as in CI where raw/
        # doesn't exist). Otherwise raw_dir; a missing raw_dir then raises FileNotFoundError (refresh.py warns).
        lives = _load_lives_before(gw, raw_dir=raw_dir, use_api=(source == "fpl_api" or bool(use_api)))

    priors = _load_json(priors_path) if os.path.exists(priors_path) else None
    # Historical market ratings use ONLY played matches from g < gw
    played_odds = {"matches": []}
    if os.path.exists(odds_path):
        raw_odds = _load_json(odds_path)
        played_odds["matches"] = [
            m for m in raw_odds.get("matches", [])
            if m.get("played") and (m.get("gw") or 0) < gw
        ]

    ctx = fplmodel.prepare(boot, fx, lives, priors, market=played_odds)
    P = dict(fplmodel.DEFAULTS)
    P["use_flags"] = False
    rating, league = fplmodel.team_ratings(ctx, gw, P)
    H = P["home"]

    teams_short = {t["id"]: t["short_name"] for t in boot.get("teams", [])}
    snap_by_fid = {int(r["fixture"]): (float(r["lam_h"]), float(r["lam_a"])) for r in snap_rows if r.get("fixture") is not None}

    rows = []
    missing_odds = 0
    for f in gw_fixtures:
        fid = int(f["id"])
        mk = snap_by_fid.get(fid)
        for home, tid, opp in (
            (True, int(f["team_h"]), int(f["team_a"])),
            (False, int(f["team_a"]), int(f["team_h"])),
        ):
            att = float(rating[tid]["att"])
            opp_def = float(rating[opp]["def"])
            mu_rat = league * att * opp_def * (H if home else 1.0 / H)
            if mk is not None:
                lam_mkt = mk[0] if home else mk[1]
            else:
                lam_mkt = None
                missing_odds += 1

            is_strong = att > STRONG_ATT_THRESHOLD
            dw_cand = CAND_STRONG_DIRECT_W if is_strong else BASE_DIRECT_W
            if lam_mkt is not None:
                base_mu = (1.0 - BASE_DIRECT_W) * mu_rat + BASE_DIRECT_W * lam_mkt
                cand_mu = (1.0 - dw_cand) * mu_rat + dw_cand * lam_mkt
            else:
                base_mu = mu_rat
                cand_mu = mu_rat

            rows.append({
                "gw": int(gw),
                "fixture_id": fid,
                "team": tid,
                "team_short": teams_short.get(tid, str(tid)),
                "opp": opp,
                "opp_short": teams_short.get(opp, str(opp)),
                "home": home,
                "att": round(att, 5),
                "is_strong": is_strong,
                "has_odds": lam_mkt is not None,
                "mu_rating": round(mu_rat, 5),
                "lam_mkt": round(lam_mkt, 5) if lam_mkt is not None else None,
                "base_mu": round(base_mu, 5),
                "cand_mu": round(cand_mu, 5),
                "base_p_cs": round(math.exp(-CS_K * base_mu), 5),
                "cand_p_cs": round(math.exp(-CS_K * cand_mu), 5),
            })

    now_iso = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "protocol": {
            "name": "FL-238 strong-attack odds-weight forward test",
            "eval_window": f"2026-27 GW{EVAL_MIN_GW}-GW{EVAL_MAX_GW}",
            "strong_att_threshold": STRONG_ATT_THRESHOLD,
            "base_direct_w": BASE_DIRECT_W,
            "cand_strong_direct_w": CAND_STRONG_DIRECT_W,
            "cs_k": CS_K,
        },
        "gw": int(gw),
        "deadline": deadline_str,
        "first_recorded_at": now_iso,
        "recorded_at": now_iso,
        "odds_snapshot_label": snap_label,
        "odds_snapshot_built": snap_built,
        "odds_source": f"history/fixture_odds_gw{gw}.json",
        "missing_odds": missing_odds,
        "rows": rows,
    }


def record_auto(now=None, raw_dir=None, hist_dir=None, priors_path=None, odds_path=None,
                use_api=None, boot=None, fx=None, lives=None):
    """Automated pre-deadline capture for scripts/refresh.py.

    Before a GW deadline (GW12-GW38), saves history/strong_att_exp_gw{gw}.json as soon as
    a pre-deadline fixture_odds_gw{gw}.json snapshot exists, and refreshes it if a newer
    pre-deadline Odds API checkpoint (72h -> 24h -> 3h) arrives before the deadline.
    Once the deadline passes, the file is strictly frozen (never modified).
    """
    hist_dir = hist_dir or os.path.join(REPO, "history")
    now_dt = now or dt.datetime.now(dt.timezone.utc)
    source = "injected"
    if boot is None or fx is None:
        boot, fx, source = _fetch_fpl_bootstrap_and_fixtures(raw_dir=raw_dir, use_api=use_api)

    nxt = next((e for e in boot.get("events", []) if e.get("is_next")), None)
    if not nxt:
        return {"action": "skip", "reason": "no is_next event in bootstrap"}
    gw = int(nxt["id"])
    if gw < EVAL_MIN_GW or gw > EVAL_MAX_GW:
        return {"action": "skip", "gw": gw, "reason": f"GW{gw} outside window GW{EVAL_MIN_GW}-GW{EVAL_MAX_GW}"}

    deadline_str = nxt.get("deadline_time")
    deadline_dt = _parse_iso(deadline_str)
    if not deadline_dt:
        return {"action": "skip", "gw": gw, "reason": f"GW{gw} missing deadline_time"}
    if now_dt >= deadline_dt:
        return {"action": "skip", "gw": gw, "reason": f"GW{gw} deadline ({deadline_str}) has passed; frozen"}

    fo_path = os.path.join(hist_dir, f"fixture_odds_gw{gw}.json")
    if not os.path.exists(fo_path):
        return {"action": "skip", "gw": gw, "reason": f"waiting for {fo_path}"}
    hist_odds = _load_json(fo_path)
    try:
        snap_label, snap_built, _ = _select_pre_deadline_snapshot(hist_odds, deadline_dt)
    except ValueError as exc:
        return {"action": "skip", "gw": gw, "reason": str(exc)}

    out_path = os.path.join(hist_dir, f"strong_att_exp_gw{gw}.json")
    first_recorded_at = None
    if os.path.exists(out_path):
        existing = _load_json(out_path)
        ex_built = _parse_iso(existing.get("odds_snapshot_built"))
        new_built = _parse_iso(snap_built)
        if ex_built is not None and new_built is not None and new_built <= ex_built:
            return {
                "action": "skip",
                "gw": gw,
                "reason": f"GW{gw} already recorded for snapshot '{existing.get('odds_snapshot_label')}' ({existing.get('odds_snapshot_built')})",
            }
        first_recorded_at = existing.get("first_recorded_at") or existing.get("recorded_at")

    rec = build_gw_record(
        gw,
        raw_dir=raw_dir,
        hist_dir=hist_dir,
        priors_path=priors_path,
        odds_path=odds_path,
        now=now_dt,
        use_api=(source == "fpl_api"),
        boot=boot,
        fx=fx,
        lives=lives,
        require_pre_deadline_now=True,
    )
    if first_recorded_at:
        rec["first_recorded_at"] = first_recorded_at
    os.makedirs(hist_dir, exist_ok=True)
    with open(out_path, "w") as fh:
        json.dump(rec, fh, indent=2)
    strong_n = sum(1 for r in rec["rows"] if r["is_strong"])
    return {
        "action": "updated" if first_recorded_at else "recorded",
        "gw": gw,
        "path": out_path,
        "snapshot_label": snap_label,
        "snapshot_built": snap_built,
        "recorded_at": rec["recorded_at"],
        "deadline": rec["deadline"],
        "strong_n": strong_n,
    }


def score_forward_logs(hist_dir=None, raw_dir=None, min_gw=EVAL_MIN_GW, max_gw=EVAL_MAX_GW,
                       now=None, use_api=None, boot=None, fx=None):
    """Score recorded pre-deadline forward-test snapshots and track any missed GWs."""
    hist_dir = hist_dir or os.path.join(REPO, "history")
    now_dt = now or dt.datetime.now(dt.timezone.utc)
    if boot is None or fx is None:
        boot, fx, _ = _fetch_fpl_bootstrap_and_fixtures(raw_dir=raw_dir, use_api=use_api)
    fx_by_id = {int(f["id"]): f for f in fx}
    og_map = _raw_og_by_fixture(fx)

    pattern = os.path.join(hist_dir, "strong_att_exp_gw*.json")
    files = sorted(glob.glob(pattern))
    recorded_gws = []
    scored_strong = []
    invalid_files = []

    for path in files:
        rec = _load_json(path)
        gw = int(rec.get("gw", 0))
        if gw < min_gw or gw > max_gw:
            continue
        dl_dt = _parse_iso(rec.get("deadline"))
        built_dt = _parse_iso(rec.get("odds_snapshot_built"))
        rec_dt = _parse_iso(rec.get("recorded_at"))
        # Strict pre-deadline verification: BOTH odds snapshot AND saved forecast must precede deadline
        if not dl_dt or not built_dt or not rec_dt or built_dt >= dl_dt or rec_dt >= dl_dt:
            invalid_files.append(path)
            continue
        recorded_gws.append(gw)
        for r in rec.get("rows", []):
            if not r.get("is_strong"):
                continue
            f = fx_by_id.get(int(r["fixture_id"]))
            if not f or not f.get("finished"):
                continue
            if f.get("team_h_score") is None or f.get("team_a_score") is None:
                continue
            raw_g = int(f["team_h_score"]) if r["home"] else int(f["team_a_score"])
            og = int(og_map.get((int(r["fixture_id"]), int(r["team"])), 0))
            scored_strong.append({
                "season": "2026-27",
                "gw": gw,
                "fixture_id": int(r["fixture_id"]),
                "team": int(r["team"]),
                "base_mu": float(r["base_mu"]),
                "cand_mu": float(r["cand_mu"]),
                "base_p_cs": float(r["base_p_cs"]),
                "cand_p_cs": float(r["cand_p_cs"]),
                "raw_goals": raw_g,
                "og": og,
                "act_no_og": max(0, raw_g - og),
                "opp_cs": 1 if raw_g == 0 else 0,
            })

    recorded_set = set(recorded_gws)
    missed_gws = []
    next_eligible = None
    for ev in sorted(boot.get("events", []), key=lambda e: int(e["id"])):
        gid = int(ev["id"])
        if gid < min_gw or gid > max_gw:
            continue
        dl_dt = _parse_iso(ev.get("deadline_time"))
        if dl_dt is None:
            continue
        if dl_dt <= now_dt or ev.get("finished"):
            if gid not in recorded_set:
                missed_gws.append(gid)
        elif next_eligible is None:
            next_eligible = {"gw": gid, "deadline": ev["deadline_time"]}

    summary = summarise_subset(scored_strong)
    # No PASS/FAIL before the pre-registered end, even once N reaches its target (about GW33): stopping early on a
    # good or bad run isn't the agreed test. Always EVAL_MAX_GW, so --max-gw can't bring the verdict forward. If GW38
    # is missing from the bootstrap or not marked finished, that counts as not finished.
    window_done = any(int(e["id"]) == EVAL_MAX_GW and e.get("finished") for e in boot.get("events", []))
    verdict = "PENDING (insufficient prospective sample)"
    if not window_done:
        verdict = f"PENDING (judged once GW{EVAL_MAX_GW} has finished)"
    elif summary.get("n", 0) >= EVAL_MIN_STRONG_N:
        g = summary["goals"]
        c = summary["cs"]
        mae_ci_ok = g["delta_mae_ci"][1] is not None and g["delta_mae_ci"][1] < 0
        dev_ci_ok = g["delta_dev_ci"][1] is not None and g["delta_dev_ci"][1] < 0
        goals_pass = (g["delta_mae"] < 0) and (g["delta_dev"] < 0) and (mae_ci_ok or dev_ci_ok)
        cs_ci_harm = c["delta_ll_ci"][0] is not None and c["delta_ll_ci"][0] > 0
        cs_pass = (c["delta_ll"] <= MAX_CS_LL_REGRESSION) and (not cs_ci_harm)
        if goals_pass and cs_pass:
            verdict = "PASS (prospective criteria met — eligible for full CLAUDE.md bench/backtest review)"
        else:
            verdict = "FAIL (do not adopt — keep live direct_w=0.85)"

    return {
        "window": f"GW{min_gw}-GW{max_gw}",
        "recorded_gws": sorted(recorded_set),
        "missed_gws": missed_gws,
        "next_eligible": next_eligible,
        "invalid_files": invalid_files,
        "target_min_n": EVAL_MIN_STRONG_N,
        "summary": summary,
        "verdict": verdict,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--record-auto", action="store_true", help="Automated pre-deadline capture (for scripts/refresh.py)")
    mode.add_argument("--record", action="store_true", help="Manual pre-deadline paired forecast capture for a GW")
    mode.add_argument("--score", action="store_true", help="Score recorded forward-test snapshots")
    ap.add_argument("--gw", type=int, help="Target GW for --record (defaults to is_next)")
    ap.add_argument("--out", help="Override output file path for --record")
    ap.add_argument("--dry-run", action="store_true", help="Print summary without writing file (--record)")
    ap.add_argument("--force", action="store_true", help="Overwrite existing snapshot (avoid in normal use)")
    ap.add_argument("--api", action="store_true", help="Force fetching from public FPL API instead of raw/")
    ap.add_argument("--min-gw", type=int, default=EVAL_MIN_GW, help="Minimum GW for --score")
    ap.add_argument("--max-gw", type=int, default=EVAL_MAX_GW, help="Maximum GW for --score")
    args = ap.parse_args()
    use_api = True if args.api else None

    if args.record_auto:
        res = record_auto(use_api=use_api)
        if res["action"] == "skip":
            print(f"strong_att_forward: skip ({res['reason']})")
        else:
            print(
                f"strong_att_forward: {res['action']} GW{res['gw']} -> {res['path']} "
                f"(strong={res['strong_n']}, snap '{res['snapshot_label']}' @ {res['snapshot_built']}, "
                f"recorded @ {res['recorded_at']}, deadline {res['deadline']})"
            )
        return

    if args.record:
        gw = args.gw
        boot, fx, source = _fetch_fpl_bootstrap_and_fixtures(use_api=use_api)
        if gw is None:
            nxt = next((e for e in boot.get("events", []) if e.get("is_next")), None)
            if not nxt:
                sys.exit("Error: no is_next event in bootstrap; pass --gw explicitly.")
            gw = int(nxt["id"])
        try:
            rec = build_gw_record(gw, use_api=(source == "fpl_api"), boot=boot, fx=fx)
        except (ValueError, FileNotFoundError) as exc:
            sys.exit(f"Error: {exc}")

        strong_rows = [r for r in rec["rows"] if r["is_strong"]]
        out_path = args.out or os.path.join(REPO, "history", f"strong_att_exp_gw{gw}.json")
        if args.dry_run:
            print(f"[DRY RUN] GW{gw} (deadline {rec['deadline']}, odds snap '{rec['odds_snapshot_label']}' @ {rec['odds_snapshot_built']})")
            print(f"  total team-fx={len(rec['rows'])}, strong (att>1.10)={len(strong_rows)}, missing_odds={rec['missing_odds']}")
            for r in strong_rows:
                print(f"    {r['team_short']:3s} ({'H' if r['home'] else 'A'} vs {r['opp_short']:3s}) att={r['att']:.3f}  base={r['base_mu']:.3f}  cand={r['cand_mu']:.3f}  Δ={r['cand_mu']-r['base_mu']:+.3f}")
            return

        if os.path.exists(out_path) and not args.force:
            sys.exit(f"Error: {out_path} already exists (write-once). Pass --force only if intentionally replacing.")
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "w") as f:
            json.dump(rec, f, indent=2)
        print(f"Wrote {out_path}: GW{gw}, {len(rec['rows'])} team-fx ({len(strong_rows)} strong), snap '{rec['odds_snapshot_label']}' @ {rec['odds_snapshot_built']}")
    else:
        res = score_forward_logs(min_gw=args.min_gw, max_gw=args.max_gw, use_api=use_api)
        s = res["summary"]
        print(f"FL-238 Prospective Forward Test ({res['window']})")
        print(f"  Recorded GWs: {res['recorded_gws']}  |  Missed GWs: {res['missed_gws']}  |  Invalid files: {len(res['invalid_files'])}")
        if res["next_eligible"]:
            print(f"  Next eligible capture: GW{res['next_eligible']['gw']} (deadline {res['next_eligible']['deadline']})")
        print(f"  Scored strong-attack team-fx: {s.get('n', 0)} / target {res['target_min_n']}")
        print(f"  Verdict: {res['verdict']}")
        if s.get("n", 0) > 0:
            g, c = s["goals"], s["cs"]
            print(f"  Goals (non-OG): BaseBias={g['base_bias']:+.4f} CandBias={g['cand_bias']:+.4f} | ΔMAE={g['delta_mae']:+.4f} {_fmt_ci(g['delta_mae_ci'])} | ΔDev={g['delta_dev']:+.4f} {_fmt_ci(g['delta_dev_ci'])}")
            print(f"  Opp CS (raw==0): ActCS={c['act_rate']:.4f} BaseCS={c['base_p_cs']:.4f} CandCS={c['cand_p_cs']:.4f} | ΔBrier={c['delta_brier']:+.4f} {_fmt_ci(c['delta_brier_ci'])} | ΔLL={c['delta_ll']:+.4f} {_fmt_ci(c['delta_ll_ci'])}")


if __name__ == "__main__":
    main()
