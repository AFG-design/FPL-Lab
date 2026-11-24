"""Expected-minutes model (XGBoost, trained strictly on 2022-23 and 2023-24). On by default since
30 Oct 2026 (fplmodel.DEFAULTS["xmins"]); v2 (35 causal features, trained by tools/train_xmins_v2.py)
adopted 24 Nov 2026. Plain XGBoost JSON boosters live in xmins/:

  start_model                chance he starts
  minutes_given_start_model  minutes if he starts
  cameo_model                chance of a bench appearance (combine: see `combine` param in fplmodel)
  minutes_given_cameo_model  minutes from the bench

All inputs are rebuilt causally from FPL data before `as_of` only:
  - one history row per gameweek his club played and he had a live row (doubles: minutes and starts divided by
    the club's fixtures that week; played = any minutes);
  - history_gws = rows so far this season; gap_prev_gw = target round - last row's round;
  - days_since_last_pl_fixture = his club's first kick-off in the target round - its first kick-off in the last
    round it played;
  - rolling means over the last 3/5/10 rows (fewer rows: mean of what there is);
  - v2 features (computed only when present in `feats`, so xmins_sell keeps its own 24 inputs):
    start_streak, bench_streak, last_subbed_off (started & <85 mins), mins_when_start_{5,10}, subbed_off_rate_5,
    season_start_rate, season_mins_avg, zero_mins_last_3, team_pos_start_share_5, team_pos_mins_share_5,
    team_pos_starters_3 (other starters at same club & position in last 3 club GWs), price_m (causal GW1 starting
    price = (now_cost - cost_change_start) / 10, matching archive arrival price), prior_mins (last-season minutes).
Missing data: no history rows -> every history/competition input is NaN (XGBoost's missing value, as in training);
0 starts in window -> mins_when_start_* / subbed_off_rate_5 NaN; 0 club+pos total -> share NaN; no kick-off date ->
days NaN; missing now_cost or prior -> price_m / prior_mins NaN. Nothing is silently filled with a number.

Requires `xgboost` (requirements.txt installs it as `xgboost-cpu`), imported only when this module is used, i.e. when
params["xmins"] is on. Model files missing or xgboost not installed: project() raises (no silent fallback).

predict_sell() (params["xmins_sell"], off by default = shadow in build.py): boosters in xmins_sell/, trained by
tools/train_xmins_sell.py on the same rows and base 21 inputs plus three late-selling inputs from selling.py
(sell_share, sell_spike, log_own). fplmodel uses it for the next gameweek only; later weeks keep the boosters above.
"""
import json, os
from collections import defaultdict
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
NAMES = ("start_model", "minutes_given_start_model", "cameo_model", "minutes_given_cameo_model")
_COMP_FEATS = frozenset(("team_pos_start_share_5", "team_pos_mins_share_5", "team_pos_starters_3"))
_boosters = None


def _load():
    global _boosters
    if _boosters is None:
        import xgboost as xgb
        meta = json.load(open(os.path.join(HERE, "xmins", "meta.json")))
        bs = {}
        for n in NAMES:
            b = xgb.Booster()
            b.load_model(os.path.join(HERE, "xmins", f"{n}.json"))
            bs[n] = b
        _boosters = (meta["features"], bs)
    return _boosters


def features(ctx, as_of, team_gws, kick, upcoming, skip=None, feats=None, targets=None, moved=None,
             require_history=False, skipped_no_hist=None):
    """{pid: feature vector} for every player whose club has a fixture in the horizon.
    skip: {pid: set of gameweeks} to leave out of his history (weeks he was injured / banned), or None.
    feats: feature names (default: the shipped model's meta.json features); targets: dict filled with {pid: target round}.
    moved (FL-030): {pid: {gw: club}} for weeks he played for another club (fplmodel passes ctx["moved"] when
    new_signings is on). Those weeks count in his history with that club's fixture count, so a player who moved within
    the Premier League keeps his minutes from his old club even in a week his new club didn't play.
    require_history (FL-175): when True, omit players with zero prior GW rows (history_gws == 0) and record their
    ids in skipped_no_hist (if given)."""
    feats = feats or _load()[0]
    feat_set = set(feats)
    nfx = {}
    for tid, lst in ctx["team_fix"].items():
        for (g, *_r) in lst:
            nfx[(tid, g)] = nfx.get((tid, g), 0) + 1

    # Pre-compute causal club+position starts/minutes (g < as_of) only when squad competition features are requested
    tp_starts = tp_mins = tp_who = None
    if feat_set & _COMP_FEATS:
        tp_starts = defaultdict(lambda: defaultdict(float))
        tp_mins = defaultdict(lambda: defaultdict(float))
        tp_who = defaultdict(lambda: defaultdict(set))
        for pid, e in ctx["elements"].items():
            gs = ctx["pstats"].get(pid, {})
            et = e["element_type"]
            own = (moved or {}).get(pid, {})
            for g, s in gs.items():
                if g >= as_of or s["minutes"] <= 0:
                    continue
                cl = own.get(g, e["team"])
                n = max(1, nfx.get((cl, g), 1))
                tp_mins[(cl, et)][g] += s["minutes"] / n
                if s["starts"] > 0:
                    tp_starts[(cl, et)][g] += min(1.0, s["starts"] / n)
                    tp_who[(cl, et)][g].add(pid)

    priors = ctx.get("priors") or {}
    out = {}
    pos_cols = {1: "position_GK", 2: "position_DEF", 3: "position_MID", 4: "position_FWD"}
    for pid, e in ctx["elements"].items():
        tid = e["team"]
        et = e["element_type"]
        target = next((g for g in sorted(upcoming[tid]) if g >= as_of and upcoming[tid][g]), None)
        if target is None:
            continue
        gs = ctx["pstats"].get(pid, {})
        sk = (skip or {}).get(pid, set())
        rows = []
        own = (moved or {}).get(pid, {})
        weeks = set(team_gws.get(tid, ())) | {g for g, c in own.items() if g in team_gws.get(c, ())}
        for g in sorted(weeks):
            if g >= as_of or g not in gs or g in sk:
                continue
            s, n = gs[g], max(1, nfx.get((own.get(g, tid), g), 1))
            rows.append((g, s["minutes"] / n, min(1.0, s["starts"] / n), 1.0 if s["minutes"] > 0 else 0.0))
        if require_history and not rows:
            if skipped_no_hist is not None:
                skipped_no_hist.add(pid)
            continue
        f = dict.fromkeys(feats, np.nan)
        f["round"] = target
        f["was_home"] = 1.0 if upcoming[tid][target][0][1] else 0.0
        for et_k, col in pos_cols.items():
            f[col] = 1.0 if et == et_k else 0.0
        f["history_gws"] = len(rows)
        if rows:
            f["gap_prev_gw"] = target - rows[-1][0]
            f["last_minutes"], f["last_starts"], f["last_played"] = rows[-1][1:]
            for w in (3, 5, 10):
                r = rows[-w:]
                f[f"minutes_avg_{w}"] = sum(x[1] for x in r) / len(r)
                f[f"starts_avg_{w}"] = sum(x[2] for x in r) / len(r)
                f[f"played_avg_{w}"] = sum(x[3] for x in r) / len(r)
            if "start_streak" in feat_set:
                st_streak = 0
                for x in reversed(rows):
                    if x[2] > 0:
                        st_streak += 1
                    else:
                        break
                f["start_streak"] = float(st_streak)
            if "bench_streak" in feat_set:
                bn_streak = 0
                for x in reversed(rows):
                    if x[2] == 0:
                        bn_streak += 1
                    else:
                        break
                f["bench_streak"] = float(bn_streak)
            if "last_subbed_off" in feat_set:
                f["last_subbed_off"] = 1.0 if (rows[-1][2] > 0 and rows[-1][1] < 85.0) else 0.0
            for w in (5, 10):
                key = f"mins_when_start_{w}"
                if key in feat_set:
                    st_rows = [x[1] for x in rows[-w:] if x[2] > 0]
                    if st_rows:
                        f[key] = sum(st_rows) / len(st_rows)
            if "subbed_off_rate_5" in feat_set:
                st5 = [x[1] for x in rows[-5:] if x[2] > 0]
                if st5:
                    f["subbed_off_rate_5"] = sum(1.0 for m_ in st5 if m_ < 85.0) / len(st5)
            if "season_start_rate" in feat_set:
                f["season_start_rate"] = sum(x[2] for x in rows) / len(rows)
            if "season_mins_avg" in feat_set:
                f["season_mins_avg"] = sum(x[1] for x in rows) / len(rows)
            if "zero_mins_last_3" in feat_set:
                f["zero_mins_last_3"] = float(sum(1 for x in rows[-3:] if x[1] == 0))
            if tp_starts is not None:
                club_prev = sorted(g for g in team_gws.get(tid, ()) if g < as_of)
                last5_gws = set(club_prev[-5:])
                last3_gws = club_prev[-3:]
                if "team_pos_start_share_5" in feat_set:
                    tot_tp5 = sum(tp_starts[(tid, et)].get(g, 0.0) for g in last5_gws)
                    if tot_tp5 > 0:
                        f["team_pos_start_share_5"] = sum(x[2] for x in rows if x[0] in last5_gws) / tot_tp5
                if "team_pos_mins_share_5" in feat_set:
                    tot_tm5 = sum(tp_mins[(tid, et)].get(g, 0.0) for g in last5_gws)
                    if tot_tm5 > 0:
                        f["team_pos_mins_share_5"] = sum(x[1] for x in rows if x[0] in last5_gws) / tot_tm5
                if "team_pos_starters_3" in feat_set:
                    others3 = set()
                    for g in last3_gws:
                        others3 |= tp_who[(tid, et)].get(g, set())
                    others3.discard(pid)
                    f["team_pos_starters_3"] = float(len(others3))
        prev = [g for g in team_gws.get(tid, ()) if g < as_of]
        if prev and kick.get((tid, target)) and kick.get((tid, max(prev))):
            f["days_since_last_pl_fixture"] = (kick[(tid, target)] - kick[(tid, max(prev))]).days
        if "price_m" in feat_set and e.get("now_cost") is not None:
            # Causal GW1 / arrival price: subtract cumulative in-season price changes (cost_change_start)
            f["price_m"] = float(e["now_cost"] - (e.get("cost_change_start") or 0)) / 10.0
        if "prior_mins" in feat_set:
            pr = priors.get(str(pid))
            if pr and pr.get("mins") is not None:
                f["prior_mins"] = float(pr["mins"])
        if "sell_share" in feat_set:   # selling-informed model: late selling before the target round's deadline
            import selling
            f["sell_share"], f["sell_spike"], f["log_own"] = selling.features(ctx["sell"], pid, target)
        if targets is not None:
            targets[pid] = target
        out[pid] = [f[k] for k in feats]
    return out


def predict(ctx, as_of, team_gws, kick, upcoming, skip=None, moved=None, require_history=False, skipped_no_hist=None):
    """{pid: (p_start, p_cameo, minutes if start, minutes if cameo)}, one batch for every player."""
    import xgboost as xgb
    feats, bs = _load()
    fv = features(ctx, as_of, team_gws, kick, upcoming, skip, moved=moved,
                  require_history=require_history, skipped_no_hist=skipped_no_hist)
    if not fv:
        return {}
    pids = list(fv)
    X = xgb.DMatrix(np.array([fv[p] for p in pids], dtype=float), feature_names=feats, missing=np.nan)
    ps, ms, pc, mc = (bs[n].predict(X) for n in NAMES)
    return {p: (float(ps[i]), float(pc[i]), float(min(90.0, ms[i])), float(max(1.0, min(90.0, mc[i]))))
            for i, p in enumerate(pids)}


# ---------------------------------------------------------------- selling-informed model (shadow; param xmins_sell)
_sell_boosters = None


def _load_sell():
    """Boosters in xmins_sell/ (plain XGBoost JSON, trained by tools/train_xmins_sell.py on 2022-23 + 2023-24 with
    the 21 inputs above plus sell_share, sell_spike and log_own from selling.py). Missing files raise."""
    global _sell_boosters
    if _sell_boosters is None:
        import xgboost as xgb
        meta = json.load(open(os.path.join(HERE, "xmins_sell", "meta.json")))
        bs = {}
        for n in NAMES:
            b = xgb.Booster()
            b.load_model(os.path.join(HERE, "xmins_sell", f"{n}.json"))
            bs[n] = b
        _sell_boosters = (meta["features"], bs)
    return _sell_boosters


def predict_sell(ctx, as_of, team_gws, kick, upcoming, skip=None, moved=None, require_history=False):
    """As predict(), from the selling-informed model, for players whose club plays in GW as_of (the window the
    selling counts belong to); others are left out and keep the plain model. Needs ctx["sell"] (selling.py sell
    table); a ctx without one raises, so the switch can't silently run on no data. Players with no selling data
    for as_of still get a prediction, with NaN selling inputs (XGBoost's missing value, as in training).
    Returns ({pid: (p_start, p_cameo, minutes if start, minutes if cameo)}, number with NaN sell_share)."""
    import xgboost as xgb
    if ctx.get("sell") is None:
        raise ValueError("xmins_sell is on but ctx has no 'sell' table (selling.py); refusing to guess")
    feats, bs = _load_sell()
    tg = {}
    fv = features(ctx, as_of, team_gws, kick, upcoming, skip, feats=feats, targets=tg, moved=moved,
                  require_history=require_history)
    pids = [p for p in fv if tg[p] == as_of]
    if not pids:
        return {}, 0
    M = np.array([fv[p] for p in pids], dtype=float)
    X = xgb.DMatrix(M, feature_names=feats, missing=np.nan)
    ps, ms, pc, mc = (bs[n].predict(X) for n in NAMES)
    n_nan = int(np.isnan(M[:, feats.index("sell_share")]).sum())
    return ({p: (float(ps[i]), float(pc[i]), float(min(90.0, ms[i])), float(max(1.0, min(90.0, mc[i]))))
             for i, p in enumerate(pids)}, n_nan)
