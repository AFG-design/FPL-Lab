"""FL-230 unit tests: causal projections & chip calendars, consecutive FH ban, GW16 FT top-up, and full FPL rule audit."""
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from unittest import mock

import fplmodel
import optimise
import strategy_replay as sr


def _synthetic_raw(n_gws=10):
    """Build raw (boot, fixtures, live, priors, price) for an 18-player, 6-team league over n_gws weeks.
    18 players: 2 GKP, 6 DEF, 6 MID, 4 FWD — enough for a legal 15-man squad + 3 spares.
    """
    elements = []
    spec = [(1, 2, 45), (2, 6, 50), (3, 6, 70), (4, 4, 80)]  # (element_type, count, now_cost)
    pid = 1
    for etype, cnt, cost in spec:
        for _ in range(cnt):
            elements.append({
                "id": pid, "element_type": etype, "team": ((pid - 1) % 6) + 1,
                "web_name": f"P{pid}", "now_cost": cost, "status": "a", "news": "",
            })
            pid += 1
    teams = [
        {"id": tid, "short_name": f"T{tid:02d}",
         "strength_attack_home": 1150 + 10 * tid, "strength_attack_away": 1100 + 10 * tid,
         "strength_defence_home": 1150, "strength_defence_away": 1100}
        for tid in range(1, 7)
    ]
    boot = {
        "elements": elements,
        "teams": teams,
        "events": [
            {"id": g, "deadline_time": f"2025-08-{g:02d}T10:00:00Z", "finished": g <= 6}
            for g in range(1, n_gws + 1)
        ],
        "game_config": {
            "scoring": {
                "goals_scored": {"GKP": 10, "DEF": 6, "MID": 5, "FWD": 4}, "assists": 3,
                "clean_sheets": {"GKP": 4, "DEF": 4, "MID": 1, "FWD": 0}, "saves": 1,
                "goals_conceded": {"GKP": -1, "DEF": -1, "MID": 0, "FWD": 0},
                "yellow_cards": -1, "red_cards": -3, "penalties_missed": -2, "own_goals": -2,
                "short_play": 1, "long_play": 2, "clearances_blocks_interceptions": 0,
                "defensive_contribution": {"GKP": 0, "DEF": 2, "MID": 2, "FWD": 2},
            }
        },
    }
    fixtures = []
    live = {}
    fid = 1
    for g in range(1, n_gws + 1):
        pairs = [(1, 2), (3, 4), (5, 6)] if g % 2 else [(2, 1), (4, 3), (6, 5)]
        ko = f"2025-08-{g:02d}T14:00:00Z"
        for h, a in pairs:
            fixtures.append({
                "id": fid, "event": g, "team_h": h, "team_a": a, "kickoff_time": ko,
                "team_h_difficulty": 3, "team_a_difficulty": 3,
                "finished": g <= 6, "team_h_score": 2 if g <= 6 else None, "team_a_score": 1 if g <= 6 else None,
            })
            fid += 1
        if g <= 6:
            live[g] = {
                "elements": [
                    {
                        "id": e["id"],
                        "stats": {
                            "minutes": 90,
                            "goals_scored": 1 if e["element_type"] >= 3 and g % 2 else 0,
                            "assists": 1 if e["element_type"] == 3 else 0,
                            "clean_sheets": 1 if e["element_type"] <= 2 and g % 2 else 0,
                            "goals_conceded": 1, "saves": 3 if e["element_type"] == 1 else 0, "bonus": 1,
                            "expected_goals": "0.35" if e["element_type"] >= 3 else "0.05",
                            "expected_assists": "0.20" if e["element_type"] == 3 else "0.05",
                            "expected_goals_conceded": "1.0",
                            "starts": 1, "defensive_contribution": 12 if e["element_type"] == 2 else 4,
                            "total_points": 6 if e["element_type"] >= 3 else 5,
                            "yellow_cards": 0, "red_cards": 0, "penalties_missed": 0, "own_goals": 0,
                        },
                        "explain": [{"fixture": (g - 1) * 3 + 1, "stats": [{"identifier": "minutes", "points": 2, "value": 90}]}],
                    }
                    for e in elements
                ]
            }
    priors = {
        "players": {
            str(e["id"]): {
                "xg90": 0.35 if e["element_type"] >= 3 else 0.05, "xa90": 0.2, "mins": 2500, "starts": 30,
                "bonus90": 0.4, "saves90": 3.0 if e["element_type"] == 1 else 0.0, "yc90": 0.1,
                "dc90": 10.0 if e["element_type"] == 2 else 4.0,
            }
            for e in elements
        }
    }
    price = {g: {e["id"]: e["now_cost"] / 10 for e in elements} for g in range(1, n_gws + 1)}
    return boot, fixtures, live, priors, price


def _dummy_players(gws):
    """Minimal 18-player pool (valid 15-man squad + 3 spares) for chip & audit tests."""
    pl = {}
    spec = [("GKP", 2, 4.5), ("DEF", 6, 5.0), ("MID", 6, 7.0), ("FWD", 4, 7.5)]
    pid = 1
    for pos, cnt, price in spec:
        for _ in range(cnt):
            pl[pid] = {
                "pos": pos, "team": (pid % 10) + 1, "price": price,
                "xp": {g: (8.0 if pid == 15 else 4.5) for g in gws},
                "ok": True, "p10": {g: 0.1 for g in gws}, "nailed": 95, "name": f"P{pid}",
            }
            pid += 1
    # 15-man squad: 2 GKP (1,2), 5 DEF (3..7), 5 MID (9..13), 3 FWD (15..17)
    squad = [1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 15, 16, 17]
    return pl, squad


def _season_2425_fixtures(gw33_dgw_teams=4, gw34_bgw_teams=4):
    """Build a 20-team, 38-GW fixture list with real 2024-25 GW24/GW31/GW33/GW34 dates.
    GW24 has a 2-team DGW (confirmed 2025-01-13); GW33 has `gw33_dgw_teams` DGW (confirmed 2025-04-03);
    GW34 has `gw34_bgw_teams` BGW (confirmed 2025-04-03).
    """
    from datetime import datetime, timedelta, timezone

    # Realistic weekly anchor dates so GW24 is 2025-02-01, GW31 is 2025-04-05, GW33 is 2025-04-19
    anchors = {
        24: "2025-02-01T12:30:00Z",
        31: "2025-04-05T11:30:00Z",
        33: "2025-04-19T14:00:00Z",
        34: "2025-04-26T11:30:00Z",
    }
    base_dt = datetime(2024, 8, 17, 14, 0, tzinfo=timezone.utc)
    fixtures = []
    fid = 1
    for g in range(1, 39):
        ko = anchors.get(g, (base_dt + timedelta(days=7 * (g - 1))).strftime("%Y-%m-%dT%H:%M:%SZ"))
        pairs = [(2 * i + 1, 2 * i + 2) for i in range(10)]
        if g == 34 and gw34_bgw_teams > 0:
            pairs = pairs[gw34_bgw_teams // 2:]
        for h, a in pairs:
            fixtures.append({"id": fid, "event": g, "team_h": h, "team_a": a, "kickoff_time": ko})
            fid += 1
        if g == 24:
            # 2-team DGW (teams 1 and 2 play twice)
            fixtures.append({"id": fid, "event": g, "team_h": 2, "team_a": 1, "kickoff_time": ko})
            fid += 1
        if g == 33 and gw33_dgw_teams > 0:
            for i in range(gw33_dgw_teams // 2):
                fixtures.append({"id": fid, "event": g, "team_h": 2 * i + 2, "team_a": 2 * i + 1, "kickoff_time": ko})
                fid += 1
    return fixtures


class TestNoLookahead(unittest.TestCase):
    def test_replay_path_ignores_gw_k_and_later_before_prepare(self):
        """Mutating raw live stats (xG, minutes, points), match results, and unconfirmed future fixtures for
        g >= k BEFORE fplmodel.prepare() must leave every GW k projection and chip decision identical.
        """
        boot_b, fix_b, live_b, priors, price = _synthetic_raw(n_gws=10)
        team_at = lambda pid, g: next(e["team"] for e in boot_b["elements"] if e["id"] == pid)
        squad = [1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 15, 16, 17]
        avail = {"WC1": (1, 10), "FH": (1, 10), "BB": (1, 10), "TC": (1, 10)}

        for k in (1, 3, 5):
            ctx_base = fplmodel.prepare(boot_b, fix_b, live_b, priors=priors)
            pl1, gws1 = sr.make_projections(ctx_base, team_at, price, k, last=10, sim=0)
            sell1 = {i: pl1[i]["price"] for i in squad}
            base_plan1 = optimise.solve(pl1, squad, sell1, 2.0, 2, gws1, max_hits=0, time_limit=15)
            dgw1, bgw1 = sr.causal_fixture_calendar(fix_b, "synthetic", k, conf_dates={}, boot=boot_b, last_gw=10)
            chip_s1, _ = sr.choose_chip("simple", k, pl1, gws1, squad, sell1, 2.0, 2, base_plan1,
                                        avail, dgw1, bgw1, season="2024-25")
            chip_v1, _ = sr.choose_chip("solver", k, pl1, gws1, squad, sell1, 2.0, 2, base_plan1,
                                        avail, dgw1, bgw1, season="2024-25")

            # Mutate RAW inputs for g >= k BEFORE fplmodel.prepare()
            boot_m = copy.deepcopy(boot_b)
            fix_m = copy.deepcopy(fix_b)
            live_m = copy.deepcopy(live_b)
            for g in range(k, 11):
                live_m[g] = {
                    "elements": [
                        {
                            "id": e["id"],
                            "stats": {
                                "minutes": 90, "goals_scored": 9, "assists": 9, "clean_sheets": 1,
                                "goals_conceded": 0, "saves": 20, "bonus": 3,
                                "expected_goals": "9.90", "expected_assists": "9.90",
                                "expected_goals_conceded": "0.00",
                                "starts": 1, "defensive_contribution": 50, "total_points": 99,
                                "yellow_cards": 0, "red_cards": 0, "penalties_missed": 0, "own_goals": 0,
                            },
                            "explain": [{"fixture": (g - 1) * 3 + 1,
                                         "stats": [{"identifier": "minutes", "points": 2, "value": 90}]}],
                        }
                        for e in boot_m["elements"]
                    ]
                }
            for f in fix_m:
                if f["event"] >= k:
                    f["finished"] = True
                    f["team_h_score"] = 9
                    f["team_a_score"] = 0
            # Add an unconfirmed future double & blank in GW10 (outside the 5-GW window k..k+4)
            fix_m = [f for f in fix_m if not (f["event"] == 10 and f["team_h"] in (5, 6))]
            fix_m.append({
                "id": 999, "event": 10, "team_h": 1, "team_a": 2, "kickoff_time": "2025-08-10T14:00:00Z",
                "team_h_difficulty": 3, "team_a_difficulty": 3, "finished": True,
                "team_h_score": 9, "team_a_score": 0,
            })

            ctx_mut = fplmodel.prepare(boot_m, fix_m, live_m, priors=priors)
            # Confirm the pre-prepare mutation actually changed prepared stats for g >= k (not a no-op)
            self.assertNotEqual(ctx_base["team_gw_xg"][1].get(k, 0.0), ctx_mut["team_gw_xg"][1].get(k, 0.0))

            pl2, gws2 = sr.make_projections(ctx_mut, team_at, price, k, last=10, sim=0)
            self.assertEqual(gws1, gws2)
            for pid in pl1:
                self.assertEqual(pl1[pid]["xp"], pl2[pid]["xp"],
                                 f"GW{k} projection for player {pid} leaked data from GW >= {k}")
                self.assertEqual(pl1[pid]["nailed"], pl2[pid]["nailed"],
                                 f"GW{k} nailed for player {pid} leaked data from GW >= {k}")

            sell2 = {i: pl2[i]["price"] for i in squad}
            base_plan2 = optimise.solve(pl2, squad, sell2, 2.0, 2, gws2, max_hits=0, time_limit=15)
            dgw2, bgw2 = sr.causal_fixture_calendar(fix_m, "synthetic", k, conf_dates={}, boot=boot_m, last_gw=10)
            chip_s2, _ = sr.choose_chip("simple", k, pl2, gws2, squad, sell2, 2.0, 2, base_plan2,
                                        avail, dgw2, bgw2, season="2024-25")
            chip_v2, _ = sr.choose_chip("solver", k, pl2, gws2, squad, sell2, 2.0, 2, base_plan2,
                                        avail, dgw2, bgw2, season="2024-25")
            self.assertEqual(chip_s1, chip_s2, f"GW{k} simple chip decision leaked future data")
            self.assertEqual(chip_v1, chip_v2, f"GW{k} solver chip decision leaked future data")

    def test_causal_chip_calendar_ignores_unconfirmed_future_dgw_and_bgw(self):
        """Changing an unconfirmed future double/blank (GW33/GW34 in 2024-25, confirmed 3 Apr before GW31)
        must NOT change GW24 chip decisions for either simple or solver.
        """
        gws = [24, 25, 26, 27, 28]
        pl, squad = _dummy_players(gws)
        # Borderline captain xP = 11.5: above 10.5 (no big future DGW) and below 13.0 (if GW33 DGW4 leaked!)
        pl[15]["xp"][24] = 11.5
        sell = {i: pl[i]["price"] for i in squad}
        base_plan = optimise.solve(pl, squad, sell, 1.0, 2, gws, max_hits=0, time_limit=15)
        self.assertIsNotNone(base_plan)

        avail = sr.season_chips("2024-25")
        conf = sr.load_fixture_dates()

        decisions = []
        for gw33_n, gw34_n in ((4, 4), (0, 0), (12, 8)):
            fx = _season_2425_fixtures(gw33_dgw_teams=gw33_n, gw34_bgw_teams=gw34_n)
            dgw24, bgw24 = sr.causal_fixture_calendar(fx, "2024-25", 24, conf_dates=conf, last_gw=38)
            # At GW24 (1 Feb), GW24 DGW is confirmed (13 Jan), GW33/34 are NOT confirmed (3 Apr)
            self.assertEqual(dgw24[24], 2)
            self.assertEqual(dgw24[33], 0)
            self.assertEqual(bgw24[34], 0)

            c_simple, _ = sr.choose_chip("simple", 24, pl, gws, squad, sell, 1.0, 2, base_plan,
                                         avail, dgw24, bgw24, season="2024-25")
            c_solver, _ = sr.choose_chip("solver", 24, pl, gws, squad, sell, 1.0, 2, base_plan,
                                         avail, dgw24, bgw24, season="2024-25")
            decisions.append((c_simple, c_solver))

        self.assertEqual(decisions[0], decisions[1], "GW24 chip decision moved when GW33/34 changed (4->0)")
        self.assertEqual(decisions[0], decisions[2], "GW24 chip decision moved when GW33/34 changed (4->12)")

        # After 3 Apr (at GW31, 5 Apr), GW33 DGW4 and GW34 BGW4 ARE confirmed and visible
        fx_real = _season_2425_fixtures(gw33_dgw_teams=4, gw34_bgw_teams=4)
        dgw31, bgw31 = sr.causal_fixture_calendar(fx_real, "2024-25", 31, conf_dates=conf, last_gw=38)
        self.assertEqual(dgw31[33], 4)
        self.assertEqual(bgw31[34], 4)

    def test_causal_projections_mask_unconfirmed_dgw_and_bgw_inside_5gw_horizon(self):
        """An unconfirmed future DGW and BGW INSIDE the 5-GW projection window k..k+4 must stay in its
        original GW in make_projections() so projections & solver cannot see it before confirmation.
        """
        boot_b, fix_b, live_b, priors, price = _synthetic_raw(n_gws=10)
        team_at = lambda pid, g: next(e["team"] for e in boot_b["elements"] if e["id"] == pid)

        # Baseline: original unmoved schedule (teams 1 & 2 play once in GW5 and once in GW6)
        ctx_orig = fplmodel.prepare(boot_b, fix_b, live_b, priors=priors)
        pl_orig, gws_orig = sr.make_projections(ctx_orig, team_at, price, k=3, last=10, sim=0)

        # Mutated: move the GW6 fixture between teams 1 & 2 into GW5 (creating DGW5 & BGW6 INSIDE GW3..7!)
        fix_moved = copy.deepcopy(fix_b)
        moved_f = next(f for f in fix_moved if f["event"] == 6 and {f["team_h"], f["team_a"]} == {1, 2})
        moved_id = moved_f["id"]
        moved_f["event"] = 5
        ctx_moved = fplmodel.prepare(boot_b, fix_moved, live_b, priors=priors)

        # Without causal masking, GW3 projections WOULD leak DGW5 & BGW6 (confirming the test is non-trivial)
        pl_leaky, _ = sr.make_projections(ctx_moved, team_at, price, k=3, last=10, sim=0)
        t1_pid = next(pid for pid, p in pl_orig.items() if p["team"] == 1)
        self.assertGreater(pl_leaky[t1_pid]["xp"][5], pl_orig[t1_pid]["xp"][5] * 1.5)
        self.assertEqual(pl_leaky[t1_pid]["xp"][6], 0.0)

        # With causal masking (confirmed at GW5 deadline, AFTER GW3 deadline 2025-08-03T12:30Z):
        # GW3 projections must match the original unmoved schedule byte-for-byte!
        conf = {
            "moved_fixtures": {
                "synthetic": [{
                    "fixture_id": moved_id,
                    "home": "T02", "away": "T01",
                    "orig_gw": 6, "final_gw": 5,
                    "blank_confirmed_at": "2025-08-05T10:00:00Z",
                    "dgw_confirmed_at": "2025-08-05T10:00:00Z",
                }]
            }
        }
        pl_causal, gws_causal = sr.make_projections(
            ctx_moved, team_at, price, k=3, last=10, sim=0, season="synthetic", conf_dates=conf
        )
        self.assertEqual(gws_orig, gws_causal)
        for pid in pl_orig:
            self.assertEqual(
                pl_orig[pid]["xp"], pl_causal[pid]["xp"],
                f"GW3 projection for player {pid} leaked unconfirmed DGW5/BGW6 inside 5-GW horizon",
            )

        # Once k=5 (deadline 2025-08-05T12:30Z >= confirmed_at 2025-08-05T10:00Z), DGW5 & BGW6 ARE visible
        pl_k5, _ = sr.make_projections(
            ctx_moved, team_at, price, k=5, last=10, sim=0, season="synthetic", conf_dates=conf
        )
        self.assertEqual(pl_k5[t1_pid]["xp"][6], 0.0)
        self.assertGreater(pl_k5[t1_pid]["xp"][5], pl_orig[t1_pid]["xp"][5] * 1.5)


class TestChipRulesAndAudit(unittest.TestCase):
    def test_season_chip_pools(self):
        c24 = sr.season_chips("2024-25")
        self.assertEqual(set(c24), {"WC1", "WC2", "FH", "BB", "TC"})
        self.assertEqual(c24["WC1"], (2, 19))
        self.assertEqual(c24["WC2"], (20, 38))
        self.assertEqual(c24["FH"], (2, 38))
        self.assertEqual(c24["BB"], (1, 38))
        self.assertEqual(c24["TC"], (1, 38))

        c25 = sr.season_chips("2025-26")
        self.assertEqual(len(c25), 8)
        self.assertEqual(c25["WC1"], (2, 19))
        self.assertEqual(c25["FH1"], (2, 19))
        self.assertEqual(c25["BB1"], (1, 19))
        self.assertEqual(c25["TC1"], (1, 19))
        for k in ("WC2", "FH2", "BB2", "TC2"):
            self.assertEqual(c25[k], (20, 38))

    def test_gw1_rules_no_transfers_and_ft_one_entering_gw2(self):
        """FPL GW1 rules: initial squad is fixed (0 moves, 0 hits, no WC/FH) and manager enters GW2 with 1 FT."""
        pl, squad = _dummy_players([1, 2])
        xi = [1, 3, 4, 5, 6, 9, 10, 11, 12, 15, 16]
        bench = [2, 7, 13, 17]
        pool = sr.season_chips("2025-26")

        # Legal GW1: 0 moves, 0 hits, ft_after=1 -> 0 violations
        errs_ok = sr.audit_week(1, squad, 0.5, 1, xi, bench, 15, pl, 0, None, pool, set(), 0, False, {},
                                ft_before=1, season="2025-26")
        self.assertEqual(errs_ok, [])

        # Illegal GW1: banking to ft=2 entering GW2 -> violation
        errs_ft2 = sr.audit_week(1, squad, 0.5, 2, xi, bench, 15, pl, 0, None, pool, set(), 0, False, {},
                                 ft_before=1, season="2025-26")
        self.assertTrue(any("ft_after 2 != expected 1" in e for e in errs_ft2))

        # Illegal GW1: making a transfer -> violation
        errs_mv = sr.audit_week(1, squad, 0.5, 1, xi, bench, 15, pl, 1, None, pool, set(), 0, False, {},
                                ft_before=1, season="2025-26")
        self.assertTrue(any("transfers not allowed in GW1" in e for e in errs_mv))

        # Illegal GW1: playing WC1 or FH1 -> violation
        for cid in ("WC1", "FH1"):
            errs_c = sr.audit_week(1, squad, 0.5, 1, xi, bench, 15, pl, 0, cid, pool, set(), 0, False, {},
                                   ft_before=1, season="2025-26")
            self.assertTrue(any("outside window" in e or "not allowed in GW1" in e for e in errs_c))

        # apply_week on GW1 keeps ft=1 (never banks to 2) and does not increment rolls
        t = {
            "squad": list(squad), "buy": {i: pl[i]["price"] for i in squad}, "bank": 0.5, "ft": 1,
            "hits": 0, "moves": 0, "rolls": 0, "avail_chips": dict(pool), "used_chips": set(),
            "last_fh_gw": None, "violations": [],
        }
        w0 = {"in": [], "out": [], "hits": 0, "xi": xi, "bench": bench, "captain": 15, "vice": 16}
        sell = {i: pl[i]["price"] for i in squad}
        sr.apply_week(t, w0, None, sell, pl, 1, pool, False, {}, season="2025-26")
        self.assertEqual(t["ft"], 1)
        self.assertEqual(t["rolls"], 0)
        self.assertEqual(t["violations"], [])

    def test_gw1_plan_forecast_enforces_single_free_transfer_in_gw2(self):
        """GW1 plan forecast must enter GW2 with exactly 1 FT (never 2 free GW2 moves) in both regular and greedy paths."""
        import optimise
        gws = [1, 2, 3]
        pl, squad = _dummy_players(gws)
        # Add two attractive same-price MID replacements (ids 30, 31) and drop two held MIDs (9, 10) to 0 xP in GW2-3
        for pid in (9, 10):
            pl[pid]["xp"] = {1: 4.0, 2: 0.0, 3: 0.0}
        for i, pid in enumerate((30, 31)):
            pl[pid] = {
                "pos": "MID", "team": 19 + i, "price": pl[9]["price"],
                "xp": {1: 4.0, 2: 8.0, 3: 8.0}, "ok": True,
                "p10": {1: 0.1, 2: 0.35, 3: 0.35}, "nailed": 1, "name": f"STAR{pid}",
            }
        sell = {i: pl[i]["price"] for i in squad}
        eo = {i: 0.15 for i in pl}
        self.assertEqual(sr.gw_solve_ft(1, 1), 0)
        self.assertEqual(sr.gw_solve_ft(2, 1), 1)

        # 1. Regular strategy path (solve_mode_plan) for Balanced, Play safe, and Chase rank
        for mode in ("balanced", "safe", "chase"):
            plan = sr.solve_mode_plan(mode, pl, squad, sell, 0.5, 1, gws, eo, pick="app", time_limit=5)
            self.assertIsNotNone(plan, f"{mode}: expected GW1 plan")
            w1, w2 = plan["weeks"][0], plan["weeks"][1]
            self.assertEqual(len(w1["in"]), 0, f"{mode}: GW1 must make 0 moves")
            self.assertEqual(w1["hits"], 0, f"{mode}: GW1 must take 0 hits")
            free_gw2 = len(w2["in"]) - w2["hits"]
            self.assertLessEqual(free_gw2, 1, f"{mode}: GW2 forecast used {free_gw2} free moves (in={len(w2['in'])}, hits={w2['hits']})")
            if mode in ("balanced", "safe"):
                self.assertEqual(w2["hits"], 0, f"{mode}: must not take a hit in GW2 forecast")
                self.assertLessEqual(len(w2["in"]), 1, f"{mode}: GW2 forecast made {len(w2['in'])} free moves")

        # 2. Greedy-hindsight path (strategy_plans with gw_solve_ft(1, 1) and opts=[("roll", 0)])
        all_plans, _ = optimise.strategy_plans(pl, squad, sell, 0.5, sr.gw_solve_ft(1, 1), gws,
                                               [("roll", 0)], eo=eo, modes=sr.MODES, time_limit=5)
        for mode in sr.MODES:
            key = "roll" if mode == "balanced" else f"{mode}_roll"
            plan = all_plans.get(key) or all_plans.get("roll")
            self.assertIsNotNone(plan, f"greedy {mode}: expected GW1 plan")
            w1, w2 = plan["weeks"][0], plan["weeks"][1]
            self.assertEqual(len(w1["in"]), 0)
            self.assertEqual(w1["hits"], 0)
            self.assertLessEqual(len(w2["in"]) - w2["hits"], 1,
                                 f"greedy {mode}: GW2 forecast used >1 free move (in={len(w2['in'])}, hits={w2['hits']})")

    def test_approx_rank_anchors(self):
        """Log-linear rank interpolation matches official FPL anchors."""
        self.assertEqual(sr.approx_rank("2024-25", 2810), 1)
        self.assertAlmostEqual(sr.approx_rank("2024-25", 2350.6), 966_195, delta=500)
        self.assertAlmostEqual(sr.approx_rank("2025-26", 2169.4), 1_248_509, delta=500)
        self.assertEqual(sr.format_rank(966_195), "~966k")
        self.assertEqual(sr.format_rank(1_248_509), "~1.25M")

    def test_2025_26_gw16_afcon_ft_topup(self):
        """Official 2025-26 AFCON rule: team enters GW16 with 5 FTs regardless of GW15 transfers."""
        for ft_after_gw15 in (1, 2, 3, 4, 5):
            self.assertEqual(sr.apply_ft_topup(ft_after_gw15, "2025-26", 16), 5)
        # No top-up in GW15 or in 2024-25 GW16
        self.assertEqual(sr.apply_ft_topup(1, "2025-26", 15), 1)
        self.assertEqual(sr.apply_ft_topup(1, "2024-25", 16), 1)

        # Audit catches missing GW16 top-up in 2025-26
        pl, squad = _dummy_players([16])
        xi = [1, 3, 4, 5, 6, 9, 10, 11, 12, 15, 16]
        bench = [2, 7, 13, 17]
        pool = sr.season_chips("2025-26")
        errs_ok = sr.audit_week(16, squad, 0.5, 4, xi, bench, 15, pl, 2, None, pool, set(), 0, False, {},
                                ft_before=5, season="2025-26")
        self.assertEqual(errs_ok, [])
        errs_miss = sr.audit_week(16, squad, 0.5, 1, xi, bench, 15, pl, 1, None, pool, set(), 0, False, {},
                                  ft_before=1, season="2025-26")
        self.assertTrue(any("FT top-up" in e for e in errs_miss))

    def test_no_consecutive_free_hits(self):
        """Free Hit cannot be played in consecutive gameweeks (e.g. FH1 in GW19 followed by FH2 in GW20)."""
        gws = [20, 21, 22, 23, 24]
        pl, squad = _dummy_players(gws)
        xi = [1, 3, 4, 5, 6, 9, 10, 11, 12, 15, 16]
        bench = [2, 7, 13, 17]
        pool = sr.season_chips("2025-26")

        # Audit rejects FH2@GW20 when prev_fh_gw == 19
        errs = sr.audit_week(20, squad, 0.5, 3, xi, bench, 15, pl, 5, "FH2", pool, {"FH1"}, 0, False, {},
                             ft_before=3, prev_fh_gw=19, season="2025-26")
        self.assertTrue(any("consecutive Free Hit" in e for e in errs))

        # Legal if previous FH was GW18
        errs_ok = sr.audit_week(20, squad, 0.5, 3, xi, bench, 15, pl, 5, "FH2", pool, {"FH1"}, 0, False, {},
                                ft_before=3, prev_fh_gw=18, season="2025-26")
        self.assertEqual(errs_ok, [])

        # Both simple and solver choose_chip refuse FH2@GW20 when prev_fh_gw == 19, even with a big BGW20
        sell = {i: pl[i]["price"] for i in squad}
        base_plan = optimise.solve(pl, squad, sell, 1.0, 2, gws, max_hits=0, time_limit=15)
        avail = {"FH2": (20, 38)}
        dgw = {g: 0 for g in range(1, 39)}
        bgw = {g: (10 if g == 20 else 0) for g in range(1, 39)}
        c_simple, _ = sr.choose_chip("simple", 20, pl, gws, squad, sell, 1.0, 2, base_plan,
                                     avail, dgw, bgw, prev_fh_gw=19, season="2025-26")
        c_solver, _ = sr.choose_chip("solver", 20, pl, gws, squad, sell, 1.0, 2, base_plan,
                                     avail, dgw, bgw, prev_fh_gw=19, season="2025-26")
        self.assertIsNone(c_simple)
        self.assertIsNone(c_solver)

    def test_audit_week_enforces_fpl_chip_and_transfer_accounting(self):
        """audit_week must catch illegal transfer accounting sequences, WC/FH FT preservation, cap of 5, and hits."""
        gws = [20]
        pl, squad = _dummy_players(gws)
        xi = [1, 3, 4, 5, 6, 9, 10, 11, 12, 15, 16]
        bench = [2, 7, 13, 17]
        pool = sr.season_chips("2025-26")

        # Legal WC2 preserving 3 banked FTs -> 0 violations
        errs = sr.audit_week(20, squad, 0.5, 3, xi, bench, 15, pl, 5, "WC2", pool, set(), 0, False, {}, ft_before=3)
        self.assertEqual(errs, [])

        # WC2 failing to preserve banked FTs (dropping 3 -> 1) -> violation
        errs = sr.audit_week(20, squad, 0.5, 1, xi, bench, 15, pl, 5, "WC2", pool, set(), 0, False, {}, ft_before=3)
        self.assertTrue(any("WC ft_after" in e for e in errs))

        # FH2 charging a hit or incrementing banked FTs (3 -> 4) -> violations
        errs = sr.audit_week(20, squad, 0.5, 4, xi, bench, 15, pl, 5, "FH2", pool, set(), 1, True, {}, ft_before=3)
        self.assertTrue(any("FH charged" in e for e in errs))
        self.assertTrue(any("FH ft_after" in e for e in errs))

        # Normal week: rolled with 5 FTs stays capped at 5 -> legal
        errs = sr.audit_week(20, squad, 0.5, 5, xi, bench, 15, pl, 0, None, pool, set(), 0, False, {}, ft_before=5)
        self.assertEqual(errs, [])

        # Normal week: FT > 5 -> violation
        errs = sr.audit_week(20, squad, 0.5, 6, xi, bench, 15, pl, 0, None, pool, set(), 0, False, {}, ft_before=5)
        self.assertTrue(any("ft 6" in e for e in errs))

        # Normal week: 2 moves with 1 FT and 0 hits claimed -> violation
        errs = sr.audit_week(20, squad, 0.5, 1, xi, bench, 15, pl, 2, None, pool, set(), 0, True, {}, ft_before=1)
        self.assertTrue(any("hits 0 != expected 1" in e for e in errs))

        # Normal week: 1 hit taken with 2 FTs (3 moves) must reset ft_after to 1 (claiming 2 -> violation)
        errs = sr.audit_week(20, squad, 0.5, 2, xi, bench, 15, pl, 3, None, pool, set(), 1, True, {}, ft_before=2)
        self.assertTrue(any("ft_after 2 != expected 1" in e for e in errs))

        # Normal week: 0 moves with 2 FTs must bank to 3 (claiming 2 -> violation)
        errs = sr.audit_week(20, squad, 0.5, 2, xi, bench, 15, pl, 0, None, pool, set(), 0, False, {}, ft_before=2)
        self.assertTrue(any("ft_after 2 != expected 3" in e for e in errs))

        # First-half chip used in GW20 -> violation
        errs = sr.audit_week(20, squad, 0.5, 3, xi, bench, 15, pl, 1, "WC1", pool, set(), 0, False, {}, ft_before=3)
        self.assertTrue(any("outside window" in e for e in errs))

        # Unexpected hit on Balanced -> violation
        errs = sr.audit_week(20, squad, 0.5, 1, xi, bench, 15, pl, 2, None, pool, set(), 1, False, {}, ft_before=1)
        self.assertTrue(any("unexpected hit" in e for e in errs))

        # Negative bank -> violation
        errs = sr.audit_week(20, squad, -0.2, 2, xi, bench, 15, pl, 1, None, pool, set(), 0, False, {}, ft_before=2)
        self.assertTrue(any("negative bank" in e for e in errs))

    def test_switch_mode_preregistered(self):
        self.assertEqual(sr.switch_mode(1, -50, 0), "balanced")
        self.assertEqual(sr.switch_mode(10, 200, 0), "balanced")
        self.assertEqual(sr.switch_mode(15, 520, 400), "safe")
        self.assertEqual(sr.switch_mode(15, 430, 400), "chase")
        self.assertEqual(sr.switch_mode(15, 480, 400), "balanced")
        self.assertEqual(sr.switch_mode(30, 1080, 1000), "chase")

    def test_real_avg_field_ignores_gw_k_and_later(self):
        """Real-average field for GW k must read only completed GWs < k (zero lookahead into GW k or later)."""
        boot_base = {
            "events": [
                {"id": g, "finished": g <= 14, "average_entry_score": 50 + g if g <= 14 else 0}
                for g in range(1, 21)
            ]
        }
        boot_mut = copy.deepcopy(boot_base)
        for ev in boot_mut["events"]:
            if ev["id"] >= 12:
                ev["finished"] = True
                ev["average_entry_score"] = 9999
        avgs_base = sr.real_avg_table(boot_base)
        avgs_mut = sr.real_avg_table(boot_mut)
        self.assertNotIn(15, avgs_base)
        for k in (1, 5, 11, 12):
            self.assertEqual(
                sr.causal_field_sum(avgs_base, k),
                sr.causal_field_sum(avgs_mut, k),
                f"real-avg field at GW{k} leaked data from GW >= {k}",
            )
            self.assertEqual(
                sr.switch_mode(k, 650, sr.causal_field_sum(avgs_base, k)),
                sr.switch_mode(k, 650, sr.causal_field_sum(avgs_mut, k)),
            )

    def test_chip_plan_horizon_picks_best_week_before_expiry(self):
        """FL-157 Part A (horizon): when window end hi <= gws[-1], pick best remaining week proactively."""
        gws = [15, 16, 17, 18, 19]
        pl, squad = _dummy_players(gws)
        xi = [1, 3, 4, 5, 6, 9, 10, 11, 12, 15, 16]
        bench = [2, 7, 13, 17]
        # Bench xP = 10.0 in GW15, 6.0 in GW16..19 (below old bar 11 + 0.25*4 = 12.0, so 'off' waits!)
        for pid in bench:
            pl[pid]["xp"][15] = 2.5
            for g in (16, 17, 18, 19):
                pl[pid]["xp"][g] = 1.5
        base_plan = {
            "value": 250.0,
            "weeks": [{"xi": xi, "bench": bench, "captain": 15, "vice": 16, "xp": 50.0, "hits": 0, "in": [], "out": []}
                      for _ in gws],
        }
        sell = {i: pl[i]["price"] for i in squad}
        avail = {"BB1": (1, 19)}
        dgw = {g: 0 for g in range(1, 39)}
        bgw = {g: 0 for g in range(1, 39)}

        c_off, _ = sr.choose_chip("solver", 15, pl, gws, squad, sell, 1.0, 2, base_plan,
                                  avail, dgw, bgw, season="2025-26", chip_plan="off")
        self.assertIsNone(c_off)

        meta = {}
        c_hor, _ = sr.choose_chip("solver", 15, pl, gws, squad, sell, 1.0, 2, base_plan,
                                  avail, dgw, bgw, season="2025-26", chip_plan="horizon", meta_out=meta)
        self.assertEqual(c_hor, "BB1")
        self.assertFalse(meta.get("forced"))

        # If GW17 is strictly better than GW15 (12.0 vs 10.0), horizon waits at GW15
        for pid in bench:
            pl[pid]["xp"][17] = 3.0
        c_wait, _ = sr.choose_chip("solver", 15, pl, gws, squad, sell, 1.0, 2, base_plan,
                                   avail, dgw, bgw, season="2025-26", chip_plan="horizon")
        self.assertIsNone(c_wait)

    def test_chip_plan_conflict_raw_gain_and_wc_fh_separation(self):
        """FL-157 Part C (conflict): raw-gain tie-break among clearing chips, and no FH right after WC."""
        gws = [10, 11, 12, 13, 14]
        pl, squad = _dummy_players(gws)
        xi = [1, 3, 4, 5, 6, 9, 10, 11, 12, 15, 16]
        bench = [2, 7, 13, 17]
        # Give TC gain = 10.0 (old bar at wl=9 is 7.0 + 1.35 = 8.35 -> margin +1.65)
        # Give BB gain = 14.0 (old bar at wl=9 is 11.0 + 2.25 = 13.25 -> margin +0.75)
        pl[15]["xp"][10] = 10.0
        for pid in bench:
            pl[pid]["xp"][10] = 3.5  # total 14.0
        base_plan = {
            "value": 250.0,
            "weeks": [{"xi": xi, "bench": bench, "captain": 15, "vice": 16, "xp": 50.0, "hits": 0, "in": [], "out": []}
                      for _ in gws],
        }
        sell = {i: pl[i]["price"] for i in squad}
        avail = {"TC1": (1, 19), "BB1": (1, 19)}
        dgw = {g: 0 for g in range(1, 39)}
        bgw = {g: 0 for g in range(1, 39)}

        # 'off' picks TC1 because margin (+1.65) > BB1 margin (+0.75)
        c_off, _ = sr.choose_chip("solver", 10, pl, gws, squad, sell, 1.0, 2, base_plan,
                                  avail, dgw, bgw, season="2025-26", chip_plan="off")
        self.assertEqual(c_off, "TC1")

        # 'conflict' picks BB1 because raw gain (14.0) > TC1 raw gain (10.0)
        c_conf, _ = sr.choose_chip("solver", 10, pl, gws, squad, sell, 1.0, 2, base_plan,
                                   avail, dgw, bgw, season="2025-26", chip_plan="conflict")
        self.assertEqual(c_conf, "BB1")

        # WC/FH separation: FH1 is skipped on k = prev_wc_gw + 1 when not forced
        avail_fh = {"FH1": (2, 19)}
        c_sep, _ = sr.choose_chip("solver", 10, pl, gws, squad, sell, 1.0, 2, base_plan,
                                  avail_fh, dgw, bgw, season="2025-26", chip_plan="conflict", prev_wc_gw=9)
        self.assertIsNone(c_sep)

    def test_chip_plan_hold_uses_heldout_season_and_validates_parts(self):
        """FL-157 Part B (hold): heldout uses the OTHER season's fit, and unknown chip-plan parts fail loudly."""
        self.assertEqual(sr.hold_values_for("2024-25", "heldout"), sr.HOLD_VALUES["2025-26"])
        self.assertEqual(sr.hold_values_for("2025-26", "heldout"), sr.HOLD_VALUES["2024-25"])
        self.assertEqual(sr.parse_chip_plan("off"), frozenset())
        self.assertEqual(sr.parse_chip_plan("horizon+conflict"), frozenset(("horizon", "conflict")))
        self.assertEqual(sr.parse_chip_plan("all"), sr.CHIP_PLAN_PARTS)
        with self.assertRaises(ValueError):
            sr.parse_chip_plan("bogus")

    def test_default_and_explicit_off_match_main_output_exactly(self):
        """FL-157: default (no --chip-plan) and explicit --chip-plan off must match main's exact CLI & JSON output."""
        gws = [38]
        pl, _ = _dummy_players(gws)
        for pid, p in pl.items():
            p["xp"][38] = 5.0 if pid <= 15 else 2.0
            p["own"] = 10.0
        ctx = {
            "pts_gw": {pid: {38: 4} for pid in pl},
            "pstats": {pid: {38: {"minutes": 90}} for pid in pl},
            "fixtures": [],
            "team_fix": {t: {} for t in range(1, 7)},
            "boot": {"events": [{"id": 38, "finished": True, "average_entry_score": 50}]},
        }
        price = {38: {pid: p["price"] for pid, p in pl.items()}}
        own = {38: {pid: 10.0 for pid in pl}}
        proj_cache = {38: (pl, [38])}

        def run_cli(extra_args):
            with tempfile.NamedTemporaryFile(suffix=".json") as tmp:
                argv = [
                    "strategy_replay.py", "2025-26",
                    "--from", "38", "--to", "38",
                    "--modes", "balanced", "--chips", "solver", "--quiet",
                    "--json", tmp.name,
                ] + list(extra_args)
                buf = io.StringIO()
                with mock.patch.object(sys, "argv", argv), \
                     mock.patch.object(sr.os.path, "exists", return_value=True), \
                     mock.patch.object(sr.bench, "_season", return_value=(ctx, lambda i, g: pl[i]["team"])), \
                     mock.patch.object(sr, "season_tables", return_value=(price, own)), \
                     mock.patch.object(sr, "load_or_build_cache", return_value=proj_cache), \
                     contextlib.redirect_stdout(buf):
                    sr.main()
                with open(tmp.name) as fh:
                    raw_json = fh.read()
                return buf.getvalue(), raw_json, json.loads(raw_json)

        out_def, raw_def, data_def = run_cli([])
        out_off, raw_off, data_off = run_cli(["--chip-plan", "off"])
        out_hor, _, data_hor = run_cli(["--chip-plan", "horizon"])

        # Complete default and explicit-off CLI stdout and JSON must be byte-for-byte identical
        self.assertEqual(out_def, out_off)
        self.assertEqual(raw_def, raw_off)

        # CLI header must match main (no chip_plan=off)
        header_line = out_def.strip().splitlines()[0]
        self.assertEqual(header_line, "2025-26  (GW38-38, chips=solver, field=proxy, seed=0)")
        self.assertNotIn("chip_plan=", out_def)

        # JSON summary and chip entry keys must match main exactly (no forced_chips, no forced)
        main_summary_keys = [
            "weeks", "real", "proj", "field", "gw1_4", "approx_rank", "gap_10k",
            "hits", "moves", "rolls", "vs_field", "spread", "green", "red",
            "worst", "best", "chips", "mode_counts", "violations", "violation_list",
        ]
        bal_def = data_def["2025-26"]["balanced"]
        self.assertEqual(list(bal_def.keys()), main_summary_keys)
        self.assertEqual(len(bal_def["chips"]), 1)
        self.assertNotIn("forced", bal_def["chips"][0])
        self.assertEqual(list(bal_def["chips"][0].keys()), ["chip", "gw", "gw_real", "pts"])

        # Opt-in --chip-plan horizon must include the diagnostics and CLI header label
        self.assertIn("chip_plan=horizon", out_hor.strip().splitlines()[0])
        bal_hor = data_hor["2025-26"]["balanced"]
        self.assertEqual(bal_hor["forced_chips"], 1)
        self.assertIs(bal_hor["chips"][0]["forced"], True)

    def test_optimise_bb_week_upgrades_bench_and_validates(self):
        """FL-157 Stage 3: optimise.solve(bb_week=w) values all 15 players at 1.0 on week w and validates bb_week."""
        gws = [25, 26]
        pl, squad = _dummy_players(gws)
        # Starters have 5.0 xP; dead bench FWD (#17) has 0.0; spare bench FWD (#18) has 4.0 in GW26 (stays on bench!)
        for pid in pl:
            pl[pid]["xp"] = {25: 5.0, 26: 5.0}
        pl[17]["xp"] = {25: 0.0, 26: 0.0}
        pl[18]["xp"] = {25: 0.0, 26: 4.0}
        pl[18]["price"] = 5.5
        sell = {i: pl[i]["price"] for i in squad}

        # Without bb_week, bench weight 0.1 gives only +0.4 for swapping #17 -> #18 (< banked FT value), so solver rolls
        r_norm = optimise.solve(pl, squad, sell, 1.0, 1, gws, time_limit=15)
        self.assertNotIn(18, r_norm["weeks"][1]["xi"] + r_norm["weeks"][1]["bench"])

        # With bb_week=1, bench counts at 1.0 in GW26 (+4.0 xP), so solver brings in #18 for GW26
        r_bb = optimise.solve(pl, squad, sell, 1.0, 1, gws, bb_week=1, time_limit=15)
        self.assertIn(18, r_bb["weeks"][1]["xi"] + r_bb["weeks"][1]["bench"])
        self.assertGreater(r_bb["xp_total"], r_norm["xp_total"])

        # Validation rejects bool and out-of-range bb_week
        with self.assertRaises(ValueError):
            optimise.solve(pl, squad, sell, 1.0, 1, gws, bb_week=True)
        with self.assertRaises(ValueError):
            optimise.solve(pl, squad, sell, 1.0, 1, gws, bb_week=2)

    def test_wc_bb_pairs_same_half_wc_with_next_gw_bb_and_bb_prep_index(self):
        """FL-157 Stage 3: wc_bb upgrades WC for GW k+1 BB (same half only) and fires BB at k+1; bb_prep finds target."""
        gws = [15, 16, 17, 18, 19]
        pl, squad = _dummy_players(gws)
        # Budget trade-off: normal WC buys expensive star #19 (MID, £10m, 6.0 xP) + cheap dead bench #17 (FWD, £4m, 0 xP);
        # BB-ready WC trades #19 down to £7m (5.6 xP) to upgrade #17 to #18 (FWD, £7m, 4.5 xP in GW16 -> +4.5 BB vs -2.0 XI)
        for pid in pl:
            pl[pid]["xp"] = {g: 1.0 for g in gws}
            pl[pid]["price"] = 5.0
        for pid in (1, 3, 4, 5, 6, 9, 10, 11, 12, 15, 16):
            pl[pid]["xp"] = {g: 3.0 for g in gws}
        pl[8]["xp"] = {g: 5.0 for g in gws}
        pl[17]["price"] = 4.0
        pl[17]["xp"] = {g: 0.0 for g in gws}
        pl[18]["price"] = 7.0
        pl[18]["xp"] = {g: (4.5 if g == 16 else 0.5) for g in gws}
        pl[14]["price"] = 7.0
        pl[14]["xp"] = {g: 5.6 for g in gws}
        pl[19] = {"pos": "MID", "team": 2, "price": 10.0, "ok": True, "nailed": 95,
                  "xp": {g: 6.0 for g in gws}, "p10": {g: 0.1 for g in gws}, "name": "Star19"}
        sell = {i: pl[i]["price"] for i in squad}
        # Exact budget £79.0m: 13×£5 + £10(#19) + £4(#17) = £79m (normal WC) OR 13×£5 + £7(#14) + £7(#18) = £79m (wc_bb)
        bank = round(79.0 - sum(sell.values()), 1)
        base_plan = optimise.solve(pl, squad, sell, bank, 1, gws, week1_moves=0, freeze_after=0, time_limit=15)
        dgw = {g: 0 for g in range(1, 39)}
        bgw = {g: 0 for g in range(1, 39)}

        # Same-half WC1 (2..19) + BB1 (1..19): wc_bb upgrades WC and schedules planned_bb_gw = 16
        meta = {}
        c_wc, wc_plan = sr.choose_chip(
            "solver", 15, pl, gws, squad, sell, bank, 1, base_plan,
            {"WC1": (2, 19), "BB1": (1, 19)}, dgw, bgw, season="2025-26",
            chip_plan="wc_bb", meta_out=meta,
        )
        self.assertEqual(c_wc, "WC1")
        self.assertIsNotNone(wc_plan)
        self.assertEqual(meta.get("planned_bb_gw"), 16)

        # At GW16, planned_bb_gw == 16 triggers BB1 immediately under wc_bb
        base_16 = optimise.solve(pl, squad, sell, bank, 1, gws[1:], week1_moves=0, freeze_after=0, time_limit=15)
        c_bb, _ = sr.choose_chip(
            "solver", 16, pl, gws[1:], squad, sell, bank, 1, base_16,
            {"BB1": (1, 19)}, dgw, bgw, season="2025-26",
            chip_plan="wc_bb", planned_bb_gw=16,
        )
        self.assertEqual(c_bb, "BB1")

        # Cross-half 2024-25 WC1 (2..19) + full-season BB (1..38): different expiry hi -> do NOT pair
        meta_24 = {}
        c_wc24, _ = sr.choose_chip(
            "solver", 15, pl, gws, squad, sell, bank, 1, base_plan,
            {"WC1": (2, 19), "BB": (1, 38)}, dgw, bgw, season="2024-25",
            chip_plan="wc_bb", meta_out=meta_24,
        )
        self.assertEqual(c_wc24, "WC1")
        self.assertIsNone(meta_24.get("planned_bb_gw"))

        # planned_bb_week_index: returns None unless bb_prep is enabled; finds planned_bb_gw or horizon peak
        self.assertIsNone(sr.planned_bb_week_index(15, gws, {"BB1": (1, 19)}, pl, squad, 16, frozenset(("horizon",))))
        self.assertEqual(sr.planned_bb_week_index(15, gws, {"BB1": (1, 19)}, pl, squad, 16, frozenset(("bb_prep",))), 1)
        for pid in squad:
            pl[pid]["xp"][17] = 5.0
        self.assertEqual(
            sr.planned_bb_week_index(15, gws, {"BB1": (1, 19)}, pl, squad, None, frozenset(("horizon", "bb_prep"))),
            2,
        )


if __name__ == "__main__":
    unittest.main()
