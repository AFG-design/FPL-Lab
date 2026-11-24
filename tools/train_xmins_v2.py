#!/usr/bin/env python3
"""Train the v2 expected-minutes model (xmins/) strictly on 2022-23 + 2023-24.

  python3 tools/train_xmins_v2.py            # train and save plain XGBoost JSON boosters to xmins/
  python3 tools/train_xmins_v2.py --out DIR  # write to a custom directory instead of xmins/

Uses xmins.features() directly so training and serving share the exact same 35 strictly causal features
(zero train/serve skew). Training is restricted to 2022-23 + 2023-24 so 2024-25, 2025-26, and 2026-27
remain pure out-of-sample evaluation seasons in bench.py. Trained on rows with history_gws >= 1 (matching
FL-175 xmins_no_hist_guard, which routes zero-history players to the prior/arrival fallback).
"""
import argparse
import csv
import datetime as dt
import json
import os
import sys
from collections import defaultdict

import numpy as np
import xgboost as xgb

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import archive
import fplmodel
import xmins

TRAIN_SEASONS = ("2022-23", "2023-24")

BASE_21 = [
    "round", "was_home", "history_gws", "gap_prev_gw", "days_since_last_pl_fixture",
    "position_GK", "position_DEF", "position_MID", "position_FWD",
    "last_minutes", "last_starts", "last_played",
    "minutes_avg_3", "starts_avg_3", "played_avg_3",
    "minutes_avg_5", "starts_avg_5", "played_avg_5",
    "minutes_avg_10", "starts_avg_10", "played_avg_10",
]
V2_EXTRA = [
    "start_streak", "bench_streak", "mins_when_start_5", "mins_when_start_10",
    "last_subbed_off", "subbed_off_rate_5",
    "team_pos_start_share_5", "team_pos_starters_3", "season_start_rate",
    "team_pos_mins_share_5", "season_mins_avg", "zero_mins_last_3",
    "price_m", "prior_mins",
]
FEATURES = BASE_21 + V2_EXTRA

HP = {
    "eta": 0.03,
    "max_depth": 4,
    "min_child_weight": 30,
    "subsample": 0.8,
    "colsample_bytree": 0.8,
    "lambda": 5.0,
    "seed": 0,
    "nthread": 4,
    "tree_method": "hist",
}
ROUNDS = 300


def load_rows(seasons):
    boot_now = json.load(open(os.path.join(HERE, "raw", "bootstrap.json")))
    Xs, Ys = [], []
    for season in seasons:
        boot, fixtures, live, priors, team_at = archive.load_season(season, boot_now)
        ctx = fplmodel.prepare(boot, fixtures, live, priors, None)
        tgt = defaultdict(list)
        csv_path = os.path.join(HERE, "archive", season, "merged_gw.csv")
        with open(csv_path, encoding="utf-8", errors="ignore") as f:
            for r in csv.DictReader(f):
                pid, gw = int(r["element"]), int(r["GW"])
                if pid in ctx["elements"]:
                    m, s = float(r["minutes"]), float(r["starts"])
                    tgt[(pid, gw)].append((float(s > 0), m, float(m > 0 and s == 0)))
        kick, team_gws = {}, defaultdict(set)
        for tid, lst in ctx["team_fix"].items():
            for g, _, _, fx in lst:
                team_gws[tid].add(g)
                if fx.get("kickoff_time"):
                    d = dt.date.fromisoformat(fx["kickoff_time"][:10])
                    kick[(tid, g)] = min(d, kick.get((tid, g), d))
        for k in range(1, 39):
            cx = dict(ctx)
            cx["elements"] = {pid: dict(e, team=team_at(pid, k) or e["team"]) for pid, e in ctx["elements"].items()}
            moved = {pid: {g: team_at(pid, g + 1) for g in gs if g < k and team_at(pid, g + 1)
                           and team_at(pid, g + 1) != cx["elements"][pid]["team"]}
                     for pid, gs in ctx["pstats"].items() if pid in cx["elements"]}
            upcoming = defaultdict(lambda: defaultdict(list))
            for tid, lst in ctx["team_fix"].items():
                for g, opp, home, _ in lst:
                    if g == k:
                        upcoming[tid][g].append((opp, home))
            fv = xmins.features(cx, k, team_gws, kick, upcoming, feats=FEATURES, moved=moved, require_history=True)
            for pid, vec in fv.items():
                for lab in tgt.get((pid, k), []):
                    Xs.append(vec)
                    Ys.append(lab)
    if not Xs:
        raise ValueError(f"No training rows built for {seasons}")
    return np.asarray(Xs, dtype=float), np.asarray(Ys, dtype=float)


def train(X, Y):
    st, mins, cam = Y[:, 0], Y[:, 1], Y[:, 2]
    if not (np.any(st == 1) and np.any(st == 0) and np.any(cam == 1)):
        raise ValueError("Missing conditional training targets")
    spec = {
        "start_model": (np.ones(len(Y), bool), st, "binary:logistic"),
        "minutes_given_start_model": (st == 1, mins, "reg:squarederror"),
        "cameo_model": (st == 0, cam, "binary:logistic"),
        "minutes_given_cameo_model": (cam == 1, mins, "reg:squarederror"),
    }
    out = {}
    for name, (mask, y, obj) in spec.items():
        d = xgb.DMatrix(X[mask], label=y[mask], feature_names=FEATURES, missing=np.nan)
        out[name] = xgb.train(dict(HP, objective=obj), d, ROUNDS)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "xmins"))
    args = ap.parse_args()
    print(f"Building causal v2 features for {TRAIN_SEASONS}...")
    X, Y = load_rows(TRAIN_SEASONS)
    print(f"Training {len(xmins.NAMES)} boosters on {len(Y)} rows ({len(FEATURES)} features)...")
    models = train(X, Y)
    os.makedirs(args.out, exist_ok=True)
    for name, model in models.items():
        model.save_model(os.path.join(args.out, f"{name}.json"))
    meta = {
        "features": FEATURES,
        "train_seasons": list(TRAIN_SEASONS),
        "rounds": ROUNDS,
        "params": HP,
        "require_history": True,
        "xgboost": xgb.__version__,
        "source": "tools/train_xmins_v2.py (35 causal features, trained on 2022-23 + 2023-24)",
    }
    with open(os.path.join(args.out, "meta.json"), "w") as f:
        json.dump(meta, f, indent=1)
        f.write("\n")
    print(f"Saved v2 boosters and meta.json to {args.out}")


if __name__ == "__main__":
    main()
