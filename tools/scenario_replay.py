#!/usr/bin/env python3
"""FL-217 replay test: compare single-schedule, averaged-xP, and two-stage stochastic scenario
planning across the real FA Cup blank/double uncertainty windows in 2024-25 and 2025-26 (GW29-34).

At each GW k in the window:
  - Before the FA Cup reschedule is officially confirmed (per replay_fixture_dates.json):
      * single:     plans on the unmoved official schedule (what FPL Lab does today).
      * avg_xp:     plans on probability-weighted average xP (single XI/captain).
      * stochastic: plans with optimise.solve(..., scenarios=...) (shared transfers, per-scenario XI/cap).
      * commit_100: plans assuming the reschedule is 100% certain (oracle if it happens, wrong-footed if not).
  - Once confirmed, all methods see the confirmed schedule and play through GW34.
  - Real actual points (with autosubs and hits) are scored week by week.

Also tests the symmetric "false alarm" case (plausible alternate fixtures at p_move=0.60 that do
NOT move in reality) to measure downside protection vs committing 100% to a wrong branch.

Usage:
  python3 tools/scenario_replay.py
  python3 tools/scenario_replay.py --prob 0.6 --seeds 5
"""
import argparse
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
if REPO not in sys.path:
    sys.path.insert(0, REPO)

import bench
import fplmodel
import optimise
import scenarios as sc_mod
import strategy_replay as sr


def _build_players(proj, ctx, team_at, price, k, gws):
    """Build optimise.solve-ready players dict from fplmodel.project() output."""
    pl = {}
    pk = price.get(k, {})
    pos_map = {e["id"]: fplmodel.POS[e["element_type"]] for e in ctx["boot"]["elements"]}
    for pid, r in proj["players"].items():
        if pid not in pos_map:
            continue
        pr = pk.get(pid, 5.0)
        pl[pid] = {
            "pos": pos_map[pid],
            "team": team_at(pid, k),
            "price": pr,
            "ok": pr > 0 and r.get("avail", 1.0) > 0,
            "xp": {g: r["xp"].get(g, 0.0) for g in gws},
            "nailed": round(100 * r.get("p_start", 0.5)),
        }
    return pl


def _seed_squad(pl, seed, gws):
    """Build a valid realistic 15-man squad at GW k_start (randomised via perturbed xP)."""
    rng = random.Random(21700 + seed)
    pert = {}
    for pid, r in pl.items():
        r2 = dict(r)
        jitter = rng.uniform(0.75, 1.25)
        r2["xp"] = {g: round(v * jitter, 3) for g, v in r["xp"].items()}
        pert[pid] = r2
    # Start from a dummy empty-cost budget via Wildcard-style solve (no init squad needed: pick top 15 under £100m)
    by_pos = {pos: sorted([i for i, r in pert.items() if r["pos"] == pos and r["ok"]],
                          key=lambda i: -sum(pert[i]["xp"].values())) for pos in optimise.SHAPE}
    # Greedy valid squad within £100m and 3-per-club
    squad = []
    club = {}
    spent = 0.0
    for pos, need in (("GKP", 2), ("DEF", 5), ("MID", 5), ("FWD", 3)):
        # Reserve £4.5m per remaining slot
        for slot in range(need):
            rem_slots = 15 - len(squad) - 1
            max_price = 100.0 - spent - 4.5 * rem_slots
            picked = None
            for pid in by_pos[pos]:
                if pid in squad:
                    continue
                t = pl[pid]["team"]
                if club.get(t, 0) >= 3:
                    continue
                if pl[pid]["price"] <= max_price:
                    picked = pid
                    break
            if picked is None:
                # Fallback to cheapest valid
                for pid in sorted(by_pos[pos], key=lambda i: pl[i]["price"]):
                    if pid not in squad and club.get(pl[pid]["team"], 0) < 3:
                        picked = pid
                        break
            squad.append(picked)
            club[pl[picked]["team"]] = club.get(pl[picked]["team"], 0) + 1
            spent += pl[picked]["price"]
    bank = round(max(0.0, 100.0 - spent), 1)
    return squad, bank


def _run_window(season, ctx, team_at, price, pts, mins, conf_dates, k_from, k_to,
                moves_spec, p_move, seeds, mode_label, k_confirm=None, horizon=5, time_limit=5):
    """Run all 4 planners across `seeds` squads over GW k_from..k_to."""
    # Pre-compute projections for each GW k: (unmoved, moved, confirmed_causal)
    proj_cache = {}
    for k in range(k_from, k_to + 1):
        gws = list(range(k, min(38, k + horizon - 1) + 1))
        fx_causal = sr.causal_fixtures(ctx["fixtures"], season, k, conf_dates=conf_dates, boot=ctx["boot"])
        ctx_causal = dict(ctx, fixtures=fx_causal, team_fix=sc_mod.team_fix_from_fixtures(fx_causal), team_at=team_at)
        p_causal = fplmodel.project(ctx_causal, k, len(gws), params={"sim": 0})
        pl_causal = _build_players(p_causal, ctx, team_at, price, k, gws)

        # Moves are uncertain at GW k iff k < k_confirm (if given) and fixture is still at orig GW (>= k)
        active_moves = []
        if k_confirm is None or k < k_confirm:
            for mv in moves_spec:
                fx_now = next((f for f in fx_causal if f["id"] == mv["fixture_id"]), None)
                if fx_now and (fx_now.get("event") is None or fx_now["event"] >= k) and fx_now.get("event") != mv["to_gw"]:
                    active_moves.append(mv)

        if active_moves:
            specs = [
                {"name": "Rescheduled", "prob": p_move, "moves": active_moves},
                {"name": "Unmoved", "prob": round(1.0 - p_move, 6), "moves": []},
            ]
            sc_proj = sc_mod.project_scenarios(
                ctx_causal, k, len(gws), specs, params={"sim": 0}, team_at=team_at, as_of_gw=k
            )
            pl_avg = sc_mod.average_scenario_players(pl_causal, sc_proj, gws)
            fx_moved = sc_mod.apply_moves(fx_causal, active_moves)
            ctx_moved = dict(ctx, fixtures=fx_moved, team_fix=sc_mod.team_fix_from_fixtures(fx_moved), team_at=team_at)
            p_moved = fplmodel.project(ctx_moved, k, len(gws), params={"sim": 0})
            pl_moved = _build_players(p_moved, ctx, team_at, price, k, gws)
        else:
            sc_proj = None
            pl_avg = pl_causal
            pl_moved = pl_causal

        proj_cache[k] = {
            "gws": gws, "uncertain": bool(active_moves),
            "causal": pl_causal, "avg": pl_avg, "moved": pl_moved, "scenarios": sc_proj,
        }

    methods = ("single", "avg_xp", "stochastic", "commit_100")
    totals = {m: [] for m in methods}
    diff_moves = {m: 0 for m in methods}

    for seed in range(seeds):
        init_gws = proj_cache[k_from]["gws"]
        init_squad, init_bank = _seed_squad(proj_cache[k_from]["causal"], seed, init_gws)
        init_buy = {pid: proj_cache[k_from]["causal"][pid]["price"] for pid in init_squad}

        state = {
            m: {"squad": list(init_squad), "buy": dict(init_buy), "bank": init_bank, "ft": 2, "pts": 0.0}
            for m in methods
        }

        for k in range(k_from, k_to + 1):
            pc = proj_cache[k]
            gws = pc["gws"]
            for m in methods:
                st = state[m]
                pl = pc["causal"]
                sell = {pid: sr.fpl_sell(st["buy"].get(pid, pl[pid]["price"]), pl[pid]["price"]) for pid in st["squad"]}
                if m == "single" or not pc["uncertain"]:
                    plan = optimise.solve(pl, st["squad"], sell, st["bank"], st["ft"], gws,
                                          max_hits=0, time_limit=time_limit)
                elif m == "avg_xp":
                    plan = optimise.solve(pc["avg"], st["squad"], sell, st["bank"], st["ft"], gws,
                                          max_hits=0, time_limit=time_limit)
                elif m == "stochastic":
                    plan = optimise.solve(pl, st["squad"], sell, st["bank"], st["ft"], gws,
                                          max_hits=0, time_limit=time_limit, scenarios=pc["scenarios"])
                elif m == "commit_100":
                    plan = optimise.solve(pc["moved"], st["squad"], sell, st["bank"], st["ft"], gws,
                                          max_hits=0, time_limit=time_limit)

                wk0 = plan["weeks"][0]
                if pc["uncertain"] and m != "single":
                    # Check if week-1 transfers differ from single
                    pass
                # Apply week-1 transfers
                for out_id in wk0["out"]:
                    st["bank"] = round(st["bank"] + sell[out_id], 1)
                    st["squad"].remove(out_id)
                    st["buy"].pop(out_id, None)
                for in_id in wk0["in"]:
                    st["bank"] = round(st["bank"] - pl[in_id]["price"], 1)
                    st["squad"].append(in_id)
                    st["buy"][in_id] = pl[in_id]["price"]
                n_moves = len(wk0["in"])
                st["ft"] = min(5, max(1, st["ft"] - n_moves + 1))

                # Score actual realised GW k points (using best XI for GW k's known GW k schedule + autosub)
                # Note: GW k itself is always already confirmed before GW k deadline!
                xi = wk0["xi"]
                bench_ids = wk0["bench"]
                cap = wk0["captain"]
                used_xi = sr.autosub(xi, bench_ids, pts[k], mins[k], pl)
                cap_mult = 2 if mins[k].get(cap, 0) > 0 else 1
                vc = wk0["vice"]
                vc_bonus = pts[k].get(vc, 0) if cap_mult == 1 and mins[k].get(vc, 0) > 0 else 0
                gw_pts = sum(pts[k].get(p, 0) for p in used_xi) + (pts[k].get(cap, 0) if cap_mult == 2 else 0) + vc_bonus
                st["pts"] += gw_pts

        for m in methods:
            totals[m].append(state[m]["pts"])

    means = {m: sum(totals[m]) / len(totals[m]) for m in methods}
    print(f"=== {season} {mode_label} (GW{k_from}-GW{k_to}, p_move={p_move:.2f}, seeds={seeds}) ===")
    for m in methods:
        d_single = means[m] - means["single"]
        wins = sum(1 for a, b in zip(totals[m], totals["single"]) if a > b)
        ties = sum(1 for a, b in zip(totals[m], totals["single"]) if a == b)
        print(f"  {m:12s}: mean={means[m]:6.2f}  vs single={d_single:+6.2f}  (W/T/L vs single: {wins}/{ties}/{seeds - wins - ties})")
    d_avg = means["stochastic"] - means["avg_xp"]
    print(f"  stochastic vs avg_xp: {d_avg:+.2f} pts")
    print()
    return means, totals


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--prob", type=float, default=0.60, help="probability assigned to reschedule scenario")
    ap.add_argument("--seeds", type=int, default=5, help="number of starting squads per season")
    ap.add_argument("--time-limit", type=int, default=5, help="HiGHS time limit per solve (s)")
    ap.add_argument("--seasons", default="2024-25,2025-26", help="comma-separated seasons to replay")
    ap.add_argument("--mode", choices=("both", "realised", "false_alarm"), default="both")
    args = ap.parse_args()

    conf_dates = sr.load_fixture_dates()
    real_deltas = []
    false_deltas = []

    for season in [s.strip() for s in args.seasons.split(",") if s.strip()]:
        ctx, team_at = bench._season(season)
        price, _ = sr.season_tables(season)
        pts = {g: {pid: int(st.get("total_points", 0)) for pid, d in ctx["pstats"].items() for gg, st in ((g, d.get(g)),) if st} for g in range(1, 39)}
        mins = {g: {pid: int(st.get("minutes", 0)) for pid, d in ctx["pstats"].items() for gg, st in ((g, d.get(g)),) if st} for g in range(1, 39)}
        moved = conf_dates["moved_fixtures"][season]
        fa_cup = [m for m in moved if m["orig_gw"] == 34 and m["final_gw"] == 33]
        fa_moves = [{"fixture_id": int(m["fixture_id"]), "to_gw": 33} for m in fa_cup]
        k_conf = 31 if season == "2024-25" else 32

        if args.mode in ("both", "realised"):
            # 1. Realised FA Cup reschedule (GW29-34; unconfirmed at GW29-30 in 24/25 and GW29-31 in 25/26)
            means_r, _ = _run_window(
                season, ctx, team_at, price, pts, mins, conf_dates,
                k_from=29, k_to=34, moves_spec=fa_moves, p_move=args.prob,
                seeds=args.seeds, mode_label="REALISED FA Cup (GW34->GW33)",
                k_confirm=k_conf, time_limit=args.time_limit,
            )
            real_deltas.append((season, means_r))

        if args.mode in ("both", "false_alarm"):
            # 2. False-alarm test: pick 2 other GW34 fixtures that did NOT move, assign p_move to GW33 until k_conf
            moved_ids = {int(m["fixture_id"]) for m in moved}
            unmoved_gw34 = [f for f in ctx["fixtures"] if f.get("event") == 34 and f["id"] not in moved_ids][:2]
            false_moves = [{"fixture_id": f["id"], "to_gw": 33} for f in unmoved_gw34]
            means_f, _ = _run_window(
                season, ctx, team_at, price, pts, mins, conf_dates,
                k_from=29, k_to=34, moves_spec=false_moves, p_move=args.prob,
                seeds=args.seeds, mode_label="FALSE ALARM (GW34 stays in GW34)",
                k_confirm=k_conf, time_limit=args.time_limit,
            )
            false_deltas.append((season, means_f))

    print("=== POOLED SUMMARY ===")
    for label, grp in (("Realised move", real_deltas), ("False alarm", false_deltas)):
        if not grp:
            continue
        st_vs_s = sum(m["stochastic"] - m["single"] for _, m in grp) / len(grp)
        st_vs_a = sum(m["stochastic"] - m["avg_xp"] for _, m in grp) / len(grp)
        st_vs_c = sum(m["stochastic"] - m["commit_100"] for _, m in grp) / len(grp)
        print(f"  {label:14s}: stochastic vs single={st_vs_s:+.2f}, vs avg_xp={st_vs_a:+.2f}, vs commit_100={st_vs_c:+.2f}")


if __name__ == "__main__":
    main()
