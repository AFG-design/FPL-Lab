#!/usr/bin/env python3
"""FL-238 follow-up experiment: reducing betting-odds weight (direct_w) for strong attacks.

Pre-registered design (recorded before running the comparison):
  - Strong-attack definition (unchanged from FL-238): pre-deadline rating[tid]["att"] > 1.10.
  - Baseline:  direct_w = 0.85 for all teams (current fplmodel.DEFAULTS["direct_w"]).
  - Candidate: direct_w = 0.65 when rating[tid]["att"] > 1.10; 0.85 otherwise.
    Rationale: FL-238 showed strong-attack market-implied goals (lam_mkt) sit ~0.11-0.14/fx
    above the causal rating model (mu_rating), and mu_rating has roughly half the bias of
    mu_f (+0.12 vs +0.21). A modest -0.20 shift (0.85 -> 0.65) tests whether trimming market
    weight reduces strong-attack overprediction while retaining ~2/3 of match-specific odds
    signal. Single pre-registered value only; all other settings remain fixed.
  - Exploratory evidence only: 2024/25 (GW1-38), 2025/26 (GW1-38), 2026/27 (GW1-10).
    Does NOT modify live projections, fplmodel.py defaults, optimise.py, or FL-246.

Targets evaluated on identical fixtures:
  1. Team goal-scoring: actual = non-own goals (consistent with FPL player goal-scoring).
     Metrics: signed bias (expected - actual), MAE, RMSE, Poisson deviance.
  2. Opposing keeper clean sheets: actual = 1[raw_goals == 0] (INCLUDING own goals, since an
     own goal still breaks the opposing keeper's clean sheet).
     Predicted P(CS) = exp(-cs_k * mu_f), with cs_k = fplmodel.DEFAULTS["cs_k"] (0.9).
     Metrics: CS calibration bias (mean(p_cs) - actual_cs_rate), Brier score, Log-loss.

Missing / late / ambiguous data:
  - Fixtures without direct market odds (lam_mkt is None) have identical base and candidate
    mu_f (mu_rating) and are counted in `missing_odds`.
  - Archive fixtures.csv lacks exact FPL deadline_time; for timing sensitivity (<=24h vs >24h),
    archive deadlines are proxied as (earliest GW kickoff - 90 min), while 2026/27 uses exact
    raw/bootstrap.json deadline_time.

Usage:
  python3 tools/strong_att_odds_exp.py
  python3 tools/strong_att_odds_exp.py --json /tmp/strong_att_exp.json
"""
import argparse
import datetime as dt
import json
import math
import os
import random
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
if REPO not in sys.path:
    sys.path.insert(0, REPO)

import archive
import fplmodel

# Pre-registered constants (do not tune post-hoc)
STRONG_ATT_THRESHOLD = 1.10
BASE_DIRECT_W = float(fplmodel.DEFAULTS["direct_w"])  # 0.85
CAND_STRONG_DIRECT_W = 0.65
CS_K = float(fplmodel.DEFAULTS["cs_k"])               # 0.90
BOOT_REPS = 2000
BOOT_SEED = 20261123


def _parse_iso(s):
    if not s:
        return None
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def _archive_og_by_fixture(season):
    """Map (fixture_id, scoring_team_id) -> own goals scored by the OPPONENT in that fixture."""
    rows = archive._rows(season, "merged_gw.csv")
    fx_rows = archive._rows(season, "fixtures.csv")
    fx_teams = {int(f["id"]): (int(f["team_h"]), int(f["team_a"])) for f in fx_rows}
    # Build team name -> id map from teams.csv
    teams_rows = archive._rows(season, "teams.csv")
    name_to_id = {t["name"]: int(t["id"]) for t in teams_rows}
    og_for = defaultdict(int)
    for r in rows:
        og = int(float(r.get("own_goals") or 0))
        if og <= 0:
            continue
        fid = int(r["fixture"])
        tname = r.get("team", "")
        tid = name_to_id.get(tname)
        if tid is None or fid not in fx_teams:
            continue
        th, ta = fx_teams[fid]
        beneficiary = ta if tid == th else (th if tid == ta else None)
        if beneficiary is not None:
            og_for[(fid, beneficiary)] += og
    return og_for


def _raw_og_by_fixture(fixtures):
    """Extract (fixture_id, scoring_team_id) -> opponent own goals from raw/fixtures.json stats."""
    og_for = defaultdict(int)
    for f in fixtures:
        fid = f["id"]
        for st in f.get("stats", []):
            if st.get("identifier") != "own_goals":
                continue
            # away player OG counts for home team; home player OG counts for away team
            for entry in st.get("a", []):
                og_for[(fid, f["team_h"])] += int(entry.get("value", 0))
            for entry in st.get("h", []):
                og_for[(fid, f["team_a"])] += int(entry.get("value", 0))
    return og_for


def _gw_deadlines_archive(season):
    """Proxy GW deadlines as earliest kickoff in GW minus 90 minutes (archive lacks deadline_time)."""
    fx_rows = archive._rows(season, "fixtures.csv")
    first_ko = {}
    ko_by_fid = {}
    for f in fx_rows:
        fid = int(f["id"])
        ev = int(f["event"]) if f.get("event") else None
        ko = _parse_iso(f.get("kickoff_time"))
        ko_by_fid[fid] = ko
        if ev and ko and (ev not in first_ko or ko < first_ko[ev]):
            first_ko[ev] = ko
    dl = {g: t - dt.timedelta(minutes=90) for g, t in first_ko.items()}
    return dl, ko_by_fid


def _gw_deadlines_current(boot, fixtures):
    dl = {ev["id"]: _parse_iso(ev["deadline_time"]) for ev in boot.get("events", []) if ev.get("deadline_time")}
    ko_by_fid = {f["id"]: _parse_iso(f.get("kickoff_time")) for f in fixtures}
    return dl, ko_by_fid


def _load_season(season):
    """Return (ctx, fixtures, og_map, dl_map, ko_by_fid, exact_dl)."""
    if season in ("2024-25", "2025-26"):
        boot_now = json.load(open(os.path.join(REPO, "raw", "bootstrap.json")))
        boot, fx, lives, priors, _ = archive.load_season(season, boot_now)
        odds_data = archive.load_odds(season)
        ctx = fplmodel.prepare(boot, fx, lives, priors, market=odds_data)
        og_map = _archive_og_by_fixture(season)
        dl_map, ko_by_fid = _gw_deadlines_archive(season)
        return ctx, fx, og_map, dl_map, ko_by_fid, False
    elif season == "2026-27":
        raw_dir = os.path.join(REPO, "raw")
        boot = json.load(open(os.path.join(raw_dir, "bootstrap.json")))
        fx = json.load(open(os.path.join(raw_dir, "fixtures.json")))
        lives = {}
        for fn in sorted(os.listdir(raw_dir)):
            if fn.startswith("live") and fn.endswith(".json"):
                g = int(fn[4:-5])
                lives[g] = json.load(open(os.path.join(raw_dir, fn)))
        priors_path = os.path.join(REPO, "priors.json")
        priors = json.load(open(priors_path)) if os.path.exists(priors_path) else None
        odds_path = os.path.join(REPO, "odds", "odds.json")
        odds_data = json.load(open(odds_path)) if os.path.exists(odds_path) else None
        ctx = fplmodel.prepare(boot, fx, lives, priors, market=odds_data)
        og_map = _raw_og_by_fixture(fx)
        dl_map, ko_by_fid = _gw_deadlines_current(boot, fx)
        return ctx, fx, og_map, dl_map, ko_by_fid, True
    else:
        raise ValueError(f"Unknown season: {season}")


def extract_paired_rows(ctx, fixtures, og_map, dl_map, ko_by_fid,
                        base_dw=BASE_DIRECT_W, cand_strong_dw=CAND_STRONG_DIRECT_W,
                        att_threshold=STRONG_ATT_THRESHOLD, cs_k=CS_K):
    """Compute baseline and candidate pre-deadline team expected goals on identical finished fixtures."""
    P = dict(fplmodel.DEFAULTS)
    P["use_flags"] = False
    H = P["home"]

    finished_by_gw = defaultdict(list)
    for f in fixtures:
        if f.get("finished") and f.get("event") and f.get("team_h_score") is not None and f.get("team_a_score") is not None:
            finished_by_gw[int(f["event"])].append(f)

    rows = []
    missing_odds = 0
    for gw in sorted(finished_by_gw):
        rating, league = fplmodel.team_ratings(ctx, gw, P)
        for f in finished_by_gw[gw]:
            fid = f["id"]
            mk = ctx.get("market_fx", {}).get(fid)
            ko = ko_by_fid.get(fid)
            dl = dl_map.get(gw)
            hrs = (ko - dl).total_seconds() / 3600.0 if (ko and dl) else None
            for home, tid, opp, raw_g in (
                (True, f["team_h"], f["team_a"], int(f["team_h_score"])),
                (False, f["team_a"], f["team_h"], int(f["team_a_score"])),
            ):
                att = float(rating[tid]["att"])
                opp_def = float(rating[opp]["def"])
                mu_rat = league * att * opp_def * (H if home else 1.0 / H)
                if mk is not None:
                    lam_mkt = float(mk[0] if home else mk[1])
                else:
                    lam_mkt = None
                    missing_odds += 1

                is_strong = att > att_threshold
                dw_base = base_dw
                dw_cand = cand_strong_dw if is_strong else base_dw

                if lam_mkt is not None:
                    base_mu = (1.0 - dw_base) * mu_rat + dw_base * lam_mkt
                    cand_mu = (1.0 - dw_cand) * mu_rat + dw_cand * lam_mkt
                else:
                    base_mu = mu_rat
                    cand_mu = mu_rat

                og = int(og_map.get((fid, tid), 0))
                act_no_og = max(0, raw_g - og)
                opp_cs = 1 if raw_g == 0 else 0  # OG still breaks opposing keeper clean sheet

                rows.append({
                    "gw": gw,
                    "fixture_id": fid,
                    "team": tid,
                    "opp": opp,
                    "home": home,
                    "att": att,
                    "is_strong": is_strong,
                    "has_odds": lam_mkt is not None,
                    "hrs_after_dl": hrs,
                    "mu_rating": mu_rat,
                    "lam_mkt": lam_mkt,
                    "base_mu": base_mu,
                    "cand_mu": cand_mu,
                    "base_p_cs": math.exp(-cs_k * base_mu),
                    "cand_p_cs": math.exp(-cs_k * cand_mu),
                    "raw_goals": raw_g,
                    "og": og,
                    "act_no_og": act_no_og,
                    "opp_cs": opp_cs,
                })
    return rows, missing_odds


def _poisson_dev(y, mu):
    mu = max(mu, 1e-9)
    if y <= 0:
        return 2.0 * mu
    return 2.0 * (y * math.log(y / mu) - (y - mu))


def _logloss(y, p):
    p = min(max(p, 1e-9), 1.0 - 1e-9)
    return -(y * math.log(p) + (1 - y) * math.log(1.0 - p))


def _paired_gw_bootstrap(rows, diff_fn, reps=BOOT_REPS, seed=BOOT_SEED):
    """Cluster-bootstrap paired metric differences by (season, gw) cluster."""
    by_cluster = defaultdict(list)
    for r in rows:
        key = (r.get("season", ""), r["gw"])
        by_cluster[key].append(diff_fn(r))
    clusters = list(by_cluster.values())
    if len(clusters) < 2:
        return (None, None)
    rng = random.Random(seed)
    k = len(clusters)
    vals = []
    for _ in range(reps):
        s_diff = 0.0
        n_tot = 0
        for _ in range(k):
            c = clusters[rng.randrange(k)]
            s_diff += sum(c)
            n_tot += len(c)
        vals.append(s_diff / n_tot)
    vals.sort()
    lo = vals[int(0.025 * reps)]
    hi = vals[int(0.975 * reps)]
    return (lo, hi)


def summarise_subset(rows):
    """Compute paired goal-scoring (non-OG) and opposing-keeper CS (raw==0) metrics."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    gws = sorted({(r.get("season", ""), r["gw"]) for r in rows})
    deltas = [r["cand_mu"] - r["base_mu"] for r in rows]
    abs_deltas = [abs(d) for d in deltas]

    # Non-OG goals
    base_mu_m = sum(r["base_mu"] for r in rows) / n
    cand_mu_m = sum(r["cand_mu"] for r in rows) / n
    act_m = sum(r["act_no_og"] for r in rows) / n
    raw_m = sum(r["raw_goals"] for r in rows) / n

    base_mae = sum(abs(r["base_mu"] - r["act_no_og"]) for r in rows) / n
    cand_mae = sum(abs(r["cand_mu"] - r["act_no_og"]) for r in rows) / n
    base_rmse = math.sqrt(sum((r["base_mu"] - r["act_no_og"]) ** 2 for r in rows) / n)
    cand_rmse = math.sqrt(sum((r["cand_mu"] - r["act_no_og"]) ** 2 for r in rows) / n)
    base_dev = sum(_poisson_dev(r["act_no_og"], r["base_mu"]) for r in rows) / n
    cand_dev = sum(_poisson_dev(r["act_no_og"], r["cand_mu"]) for r in rows) / n

    mae_ci = _paired_gw_bootstrap(
        rows, lambda r: abs(r["cand_mu"] - r["act_no_og"]) - abs(r["base_mu"] - r["act_no_og"])
    )
    dev_ci = _paired_gw_bootstrap(
        rows, lambda r: _poisson_dev(r["act_no_og"], r["cand_mu"]) - _poisson_dev(r["act_no_og"], r["base_mu"])
    )

    # Opposing keeper clean sheet (actual = raw_goals == 0)
    act_cs = sum(r["opp_cs"] for r in rows) / n
    base_pcs = sum(r["base_p_cs"] for r in rows) / n
    cand_pcs = sum(r["cand_p_cs"] for r in rows) / n
    base_brier = sum((r["base_p_cs"] - r["opp_cs"]) ** 2 for r in rows) / n
    cand_brier = sum((r["cand_p_cs"] - r["opp_cs"]) ** 2 for r in rows) / n
    base_ll = sum(_logloss(r["opp_cs"], r["base_p_cs"]) for r in rows) / n
    cand_ll = sum(_logloss(r["opp_cs"], r["cand_p_cs"]) for r in rows) / n

    brier_ci = _paired_gw_bootstrap(
        rows, lambda r: (r["cand_p_cs"] - r["opp_cs"]) ** 2 - (r["base_p_cs"] - r["opp_cs"]) ** 2
    )
    ll_ci = _paired_gw_bootstrap(
        rows, lambda r: _logloss(r["opp_cs"], r["cand_p_cs"]) - _logloss(r["opp_cs"], r["base_p_cs"])
    )

    return {
        "n": n,
        "n_gws": len(gws),
        "mean_delta_mu": sum(deltas) / n,
        "mean_abs_delta_mu": sum(abs_deltas) / n,
        "max_abs_delta_mu": max(abs_deltas),
        "goals": {
            "base_exp": base_mu_m,
            "cand_exp": cand_mu_m,
            "act_no_og": act_m,
            "act_raw": raw_m,
            "base_bias": base_mu_m - act_m,
            "cand_bias": cand_mu_m - act_m,
            "base_bias_raw": base_mu_m - raw_m,
            "cand_bias_raw": cand_mu_m - raw_m,
            "base_mae": base_mae,
            "cand_mae": cand_mae,
            "delta_mae": cand_mae - base_mae,
            "delta_mae_ci": mae_ci,
            "base_rmse": base_rmse,
            "cand_rmse": cand_rmse,
            "delta_rmse": cand_rmse - base_rmse,
            "base_dev": base_dev,
            "cand_dev": cand_dev,
            "delta_dev": cand_dev - base_dev,
            "delta_dev_ci": dev_ci,
        },
        "cs": {
            "act_rate": act_cs,
            "base_p_cs": base_pcs,
            "cand_p_cs": cand_pcs,
            "base_bias": base_pcs - act_cs,
            "cand_bias": cand_pcs - act_cs,
            "base_brier": base_brier,
            "cand_brier": cand_brier,
            "delta_brier": cand_brier - base_brier,
            "delta_brier_ci": brier_ci,
            "base_ll": base_ll,
            "cand_ll": cand_ll,
            "delta_ll": cand_ll - base_ll,
            "delta_ll_ci": ll_ci,
        },
    }


def run_experiment():
    out = {
        "config": {
            "strong_att_threshold": STRONG_ATT_THRESHOLD,
            "base_direct_w": BASE_DIRECT_W,
            "cand_strong_direct_w": CAND_STRONG_DIRECT_W,
            "cs_k": CS_K,
            "boot_reps": BOOT_REPS,
            "boot_seed": BOOT_SEED,
        },
        "seasons": {},
    }
    pooled_2426_strong = []
    pooled_2426_strong_d0 = []

    for sname in ("2024-25", "2025-26", "2026-27"):
        ctx, fx, og_map, dl_map, ko_by_fid, exact_dl = _load_season(sname)
        rows, missing_odds = extract_paired_rows(ctx, fx, og_map, dl_map, ko_by_fid)
        for r in rows:
            r["season"] = sname
        # Verify exact invariance outside strong attacks
        non_strong = [r for r in rows if not r["is_strong"]]
        max_non_strong_diff = max((abs(r["cand_mu"] - r["base_mu"]) for r in non_strong), default=0.0)
        assert max_non_strong_diff == 0.0, f"Non-strong fixture changed: {max_non_strong_diff}"

        strong = [r for r in rows if r["is_strong"]]
        strong_d0 = [r for r in strong if r["hrs_after_dl"] is not None and r["hrs_after_dl"] <= 24.0]
        strong_gt24 = [r for r in strong if r["hrs_after_dl"] is not None and r["hrs_after_dl"] > 24.0]

        if sname in ("2024-25", "2025-26"):
            pooled_2426_strong.extend(strong)
            pooled_2426_strong_d0.extend(strong_d0)

        out["seasons"][sname] = {
            "exact_dl": exact_dl,
            "total_rows": len(rows),
            "missing_odds": missing_odds,
            "gws": sorted({r["gw"] for r in rows}),
            "strong_all": summarise_subset(strong),
            "strong_le24h": summarise_subset(strong_d0),
            "strong_gt24h": summarise_subset(strong_gt24),
        }

    out["pooled_2425_2526"] = {
        "strong_all": summarise_subset(pooled_2426_strong),
        "strong_le24h": summarise_subset(pooled_2426_strong_d0),
    }
    return out


def _fmt_ci(ci):
    if not ci or ci[0] is None:
        return "n/a"
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"


def print_report(res):
    cfg = res["config"]
    print(f"FL-238 Calibration Experiment (EXPLORATORY): strong-attack direct_w {cfg['base_direct_w']:.2f} -> {cfg['cand_strong_direct_w']:.2f} (att > {cfg['strong_att_threshold']:.2f})")
    print(f"CS probability: exp(-{cfg['cs_k']:.2f} * mu_f) vs actual opposing-keeper CS (1[raw_goals == 0])")
    print("Goal-scoring: non-OG goals. Negative delta MAE / RMSE / Dev / Brier / LogLoss = candidate better.\n")

    blocks = [
        ("2024-25 (GW1-38, all)", res["seasons"]["2024-25"]["strong_all"]),
        ("2025-26 (GW1-38, all)", res["seasons"]["2025-26"]["strong_all"]),
        ("Pooled 24/25+25/26 (all)", res["pooled_2425_2526"]["strong_all"]),
        ("2026-27 (GW1-10, all)", res["seasons"]["2026-27"]["strong_all"]),
        ("Pooled 24/25+25/26 (<=24h)", res["pooled_2425_2526"]["strong_le24h"]),
        ("2026-27 (GW1-10, <=24h)", res["seasons"]["2026-27"]["strong_le24h"]),
    ]

    print("=== 1. FORECAST DIFFERENCE & GOAL SCORING (non-OG goals, strong attacks att > 1.10) ===")
    hdr = f"{'Subset':27s} {'N':>4s} {'meanΔμ':>8s} {'mean|Δμ|':>8s} {'max|Δμ|':>8s} | {'BaseBias':>8s} {'CandBias':>8s} | {'BaseMAE':>7s} {'CandMAE':>7s} {'ΔMAE':>8s} {'95% CI':>20s} | {'ΔRMSE':>8s} {'ΔDev':>8s} {'95% CI':>20s}"
    print(hdr)
    print("-" * len(hdr))
    for label, s in blocks:
        g = s["goals"]
        print(
            f"{label:27s} {s['n']:4d} {s['mean_delta_mu']:+8.4f} {s['mean_abs_delta_mu']:8.4f} {s['max_abs_delta_mu']:8.4f} | "
            f"{g['base_bias']:+8.4f} {g['cand_bias']:+8.4f} | "
            f"{g['base_mae']:7.4f} {g['cand_mae']:7.4f} {g['delta_mae']:+8.4f} {_fmt_ci(g['delta_mae_ci']):>20s} | "
            f"{g['delta_rmse']:+8.4f} {g['delta_dev']:+8.4f} {_fmt_ci(g['delta_dev_ci']):>20s}"
        )

    print("\n=== 2. OPPOSING KEEPER CLEAN SHEETS (actual = raw_goals == 0, strong attacks att > 1.10) ===")
    hdr2 = f"{'Subset':27s} {'N':>4s} {'ActCS':>7s} {'BaseCS':>7s} {'CandCS':>7s} | {'BaseBias':>8s} {'CandBias':>8s} | {'BaseBri':>7s} {'CandBri':>7s} {'ΔBrier':>8s} {'95% CI':>20s} | {'BaseLL':>7s} {'CandLL':>7s} {'ΔLL':>8s} {'95% CI':>20s}"
    print(hdr2)
    print("-" * len(hdr2))
    for label, s in blocks:
        c = s["cs"]
        print(
            f"{label:27s} {s['n']:4d} {c['act_rate']:7.4f} {c['base_p_cs']:7.4f} {c['cand_p_cs']:7.4f} | "
            f"{c['base_bias']:+8.4f} {c['cand_bias']:+8.4f} | "
            f"{c['base_brier']:7.4f} {c['cand_brier']:7.4f} {c['delta_brier']:+8.4f} {_fmt_ci(c['delta_brier_ci']):>20s} | "
            f"{c['base_ll']:7.4f} {c['cand_ll']:7.4f} {c['delta_ll']:+8.4f} {_fmt_ci(c['delta_ll_ci']):>20s}"
        )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", help="Optional path to write full JSON output")
    args = ap.parse_args()
    res = run_experiment()
    print_report(res)
    if args.json:
        with open(args.json, "w") as f:
            json.dump(res, f, indent=2)
        print(f"\nWrote JSON to {args.json}")


if __name__ == "__main__":
    main()
