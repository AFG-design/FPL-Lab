"""FL-235: opt-in --bucketed four-area backtest (per-season and pooled) in backtest.py."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import backtest  # noqa: E402


def _make_season_a():
    """Synthetic season A: positive play_cal (+0.20), positive xP bias (+1.0), positive Top-50 Spearman (+1.0)."""
    return {
        "season": "2024-25",
        "gws": [4, 5],
        # (p_play, y_play, p60, y60, xmin, act_mins)
        "minutes": [
            (0.90, 1.0, 0.80, 1.0, 80.0, 90.0),
            (0.50, 0.0, 0.20, 0.0, 30.0, 0.0),
        ],
        "team_cs": [(0.40, 1.0), (0.30, 0.0)],
        "player_cs": [(0.35, 1.0), (0.25, 0.0)],
        # (eg, ag, ea, aa)
        "ga": [
            (0.60, 1.0, 0.20, 0.0),
            (0.10, 0.0, 0.40, 1.0),
        ],
        # GW4 & GW5: strictly increasing actuals with predicted xP -> Spearman = +1.0
        "xp_by_gw": {
            4: [(1, 6.0, 5.0), (2, 4.0, 3.0), (3, 2.0, 1.0), (4, 1.0, 0.0)],
            5: [(1, 5.0, 4.0), (2, 3.0, 2.0), (3, 2.0, 1.0), (4, 1.0, 0.0)],
        },
    }


def _make_season_b():
    """Synthetic season B: different sample size, negative play_cal, negative xP bias, negative Top-50 Spearman."""
    return {
        "season": "2025-26",
        "gws": [4, 5, 6],
        "minutes": [
            (0.60, 1.0, 0.50, 1.0, 60.0, 90.0),
            (0.70, 1.0, 0.60, 1.0, 70.0, 80.0),
            (0.40, 1.0, 0.30, 0.0, 45.0, 20.0),
            (0.10, 0.0, 0.05, 0.0, 10.0, 0.0),
        ],
        "team_cs": [(0.20, 0.0), (0.50, 0.0), (0.60, 1.0)],
        "player_cs": [(0.10, 0.0), (0.50, 0.0), (0.70, 1.0)],
        "ga": [
            (0.20, 0.0, 0.10, 0.0),
            (0.80, 2.0, 0.50, 0.0),
            (0.05, 0.0, 0.05, 0.0),
        ],
        # Strictly reversed order -> Spearman = -1.0; negative bias (pred < act)
        "xp_by_gw": {
            4: [(1, 5.0, 2.0), (2, 4.0, 5.0), (3, 3.0, 7.0), (4, 2.0, 9.0)],
            5: [(1, 5.0, 1.0), (2, 4.0, 4.0), (3, 3.0, 8.0), (4, 2.0, 10.0)],
            6: [(1, 5.0, 3.0), (2, 4.0, 6.0), (3, 3.0, 9.0), (4, 2.0, 12.0)],
        },
    }


class BucketedBacktestTest(unittest.TestCase):
    def test_exact_four_area_metrics(self):
        obs = _make_season_a()
        res = backtest.summarize_bucketed(obs)

        # 1. Minutes
        m = res["minutes"]
        self.assertEqual(m["n"], 2)
        self.assertAlmostEqual(m["play_brier"], ((0.9 - 1.0) ** 2 + (0.5 - 0.0) ** 2) / 2)
        self.assertAlmostEqual(m["play_cal"], ((0.9 - 1.0) + (0.5 - 0.0)) / 2)  # +0.20
        self.assertAlmostEqual(m["p60_brier"], ((0.8 - 1.0) ** 2 + (0.2 - 0.0) ** 2) / 2)
        self.assertAlmostEqual(m["p60_cal"], ((0.8 - 1.0) + (0.2 - 0.0)) / 2)   # 0.0
        self.assertAlmostEqual(m["xmin_mae"], (10.0 + 30.0) / 2)
        self.assertAlmostEqual(m["xmin_rmse"], math.sqrt((10.0 ** 2 + 30.0 ** 2) / 2))

        # 2. Clean sheets
        c = res["clean_sheets"]
        self.assertEqual(c["team_n"], 2)
        self.assertAlmostEqual(c["team_brier"], ((0.4 - 1.0) ** 2 + (0.3 - 0.0) ** 2) / 2)
        self.assertAlmostEqual(c["team_logloss"], (-math.log(0.4) - math.log(0.7)) / 2)
        self.assertEqual(c["player_n"], 2)
        self.assertAlmostEqual(c["player_brier"], ((0.35 - 1.0) ** 2 + (0.25 - 0.0) ** 2) / 2)
        self.assertAlmostEqual(c["player_logloss"], (-math.log(0.35) - math.log(0.75)) / 2)

        # 3. Goals & assists
        g = res["goals_assists"]
        self.assertEqual(g["n"], 2)
        self.assertAlmostEqual(g["goals_mae"], (0.4 + 0.1) / 2)
        self.assertAlmostEqual(g["goals_rmse"], math.sqrt((0.4 ** 2 + 0.1 ** 2) / 2))
        self.assertAlmostEqual(g["assists_mae"], (0.2 + 0.6) / 2)
        self.assertAlmostEqual(g["assists_rmse"], math.sqrt((0.2 ** 2 + 0.6 ** 2) / 2))
        self.assertAlmostEqual(g["ga_mae"], (abs(0.8 - 1.0) + abs(0.5 - 1.0)) / 2)
        self.assertAlmostEqual(g["ga_rmse"], math.sqrt(((0.8 - 1.0) ** 2 + (0.5 - 1.0) ** 2) / 2))

        # 4. Total xP
        x = res["xp"]
        self.assertEqual(x["n"], 8)
        self.assertEqual(x["gws"], 2)
        self.assertAlmostEqual(x["mae"], 1.0)
        self.assertAlmostEqual(x["rmse"], 1.0)
        self.assertAlmostEqual(x["bias"], 1.0)
        self.assertAlmostEqual(x["top50_spearman"], 1.0)

    def test_seasons_computed_independently_never_copied_or_derived_from_pooled(self):
        """Fails if any season row is copied from another season or derived from pooled numbers."""
        data = {"2024-25": _make_season_a(), "2025-26": _make_season_b()}
        report = backtest.bucketed_eval(
            seasons=("2024-25", "2025-26"),
            collector=lambda s, params=None, gws=None: data[s],
        )
        s1 = report["seasons"]["2024-25"]
        s2 = report["seasons"]["2025-26"]
        pooled = report["pooled"]

        # Each season must match its own standalone calculation exactly
        self.assertEqual(s1, backtest.summarize_bucketed(_make_season_a()))
        self.assertEqual(s2, backtest.summarize_bucketed(_make_season_b()))

        # Every headline metric must differ across 2024-25, 2025-26, and pooled (catches copy-paste or pooling leakage)
        checks = [
            ("minutes", "play_brier"), ("minutes", "play_cal"),
            ("minutes", "p60_brier"), ("minutes", "p60_cal"),
            ("minutes", "xmin_mae"), ("minutes", "xmin_rmse"),
            ("clean_sheets", "team_brier"), ("clean_sheets", "team_logloss"),
            ("clean_sheets", "player_brier"), ("clean_sheets", "player_logloss"),
            ("goals_assists", "goals_rmse"), ("goals_assists", "goals_mae"),
            ("goals_assists", "assists_rmse"), ("goals_assists", "assists_mae"),
            ("goals_assists", "ga_rmse"), ("goals_assists", "ga_mae"),
            ("xp", "rmse"), ("xp", "mae"), ("xp", "bias"), ("xp", "top50_spearman"),
        ]
        for area, metric in checks:
            v1, v2, vp = s1[area][metric], s2[area][metric], pooled[area][metric]
            self.assertNotAlmostEqual(v1, v2, places=6, msg=f"{area}.{metric} identical across seasons")
            self.assertNotAlmostEqual(v1, vp, places=6, msg=f"{area}.{metric} 2024-25 equals pooled")
            self.assertNotAlmostEqual(v2, vp, places=6, msg=f"{area}.{metric} 2025-26 equals pooled")

        # Pooled Top-50 Spearman must weight by GW count (2 GWs at +1.0, 3 GWs at -1.0 -> -0.2), NOT (1 - 1)/2 = 0.0
        self.assertAlmostEqual(pooled["xp"]["top50_spearman"], (2 * 1.0 + 3 * (-1.0)) / 5)

        # Mutating 2025-26 must change 2025-26 and pooled, while leaving 2024-25 bit-for-bit identical
        data_mut = {"2024-25": _make_season_a(), "2025-26": _make_season_b()}
        data_mut["2025-26"]["xp_by_gw"][4] = [(1, 5.0, 20.0), (2, 4.0, 10.0), (3, 3.0, 5.0), (4, 2.0, 0.0)]
        report_mut = backtest.bucketed_eval(
            seasons=("2024-25", "2025-26"),
            collector=lambda s, params=None, gws=None: data_mut[s],
        )
        self.assertEqual(report_mut["seasons"]["2024-25"], s1)
        self.assertNotEqual(report_mut["seasons"]["2025-26"]["xp"], s2["xp"])
        self.assertNotEqual(report_mut["pooled"]["xp"], pooled["xp"])

    def test_top50_tie_break_uses_pid_not_actuals(self):
        """Top-50 selection must never peek at actual points when breaking predicted xP ties."""
        # 51 players all tied at xP=4.0 except pid 1..50; pid 51 has huge actual points (20)
        rows = [(pid, 4.0 + (0.01 if pid <= 49 else 0.0), float(pid)) for pid in range(1, 50)]
        # pid 50 and pid 51 tie on predicted xP=4.0; pid 50 has actual=0, pid 51 has actual=100
        rows.append((51, 4.0, 100.0))
        rows.append((50, 4.0, 0.0))
        obs = {"minutes": [], "team_cs": [], "player_cs": [], "ga": [], "xp_by_gw": {4: rows}}
        sp1 = backtest.summarize_bucketed(obs)["xp"]["top50_spearman"]

        # Reversing input order must give the exact same Spearman (pid 50 picked over pid 51, not actual=100)
        obs2 = {"minutes": [], "team_cs": [], "player_cs": [], "ga": [], "xp_by_gw": {4: list(reversed(rows))}}
        sp2 = backtest.summarize_bucketed(obs2)["xp"]["top50_spearman"]
        self.assertAlmostEqual(sp1, sp2)

    def test_empty_observations_return_none_not_zero(self):
        obs = {"minutes": [], "team_cs": [], "player_cs": [], "ga": [], "xp_by_gw": {}}
        res = backtest.summarize_bucketed(obs)
        self.assertEqual(res["minutes"]["n"], 0)
        self.assertIsNone(res["minutes"]["play_brier"])
        self.assertIsNone(res["clean_sheets"]["team_brier"])
        self.assertIsNone(res["goals_assists"]["ga_rmse"])
        self.assertIsNone(res["xp"]["top50_spearman"])


class CollectBucketedSeasonFixtureTest(unittest.TestCase):
    """FL-244: fixture-based tests for collect_bucketed_season(), including DGW fx_cs/used matching and error path."""

    def _make_fixture(self):
        sc = {
            "goals_scored": {"GKP": 10, "DEF": 6, "MID": 5, "FWD": 4},
            "assists": 3,
            "clean_sheets": {"GKP": 4, "DEF": 4, "MID": 1, "FWD": 0},
        }
        # GW4 is a double gameweek for team 1 (two home games vs team 2: 1-0 CS and 1-2 no CS -> tests fx_cs/used),
        # while team 3 plays a single home game vs team 4 (2-0 CS).
        fixtures = [
            {"event": 4, "team_h": 1, "team_a": 2, "team_h_score": 1, "team_a_score": 0},
            {"event": 4, "team_h": 1, "team_a": 2, "team_h_score": 1, "team_a_score": 2},
            {"event": 4, "team_h": 3, "team_a": 4, "team_h_score": 2, "team_a_score": 0},
        ]
        elements = {
            10: {"id": 10, "element_type": 2, "team": 1},  # DEF on DGW team 1
            30: {"id": 30, "element_type": 2, "team": 3},  # DEF on single-GW team 3
            40: {"id": 40, "element_type": 4, "team": 4},  # FWD on single-GW team 4 (CS points = 0)
        }
        # All 3 players played in GW3 so _in_pool(..., k=4) is True
        pstats = {
            10: {3: {"minutes": 90}, 4: {"minutes": 180, "clean_sheets": 1, "goals_scored": 0, "assists": 0}},
            30: {3: {"minutes": 90}, 4: {"minutes": 90, "clean_sheets": 1, "goals_scored": 1, "assists": 0}},
            40: {3: {"minutes": 60}, 4: {"minutes": 45, "clean_sheets": 0, "goals_scored": 0, "assists": 1}},
        }
        pts_gw = {10: {4: 10}, 30: {4: 12}, 40: {4: 4}}
        ctx = {"scoring": sc, "fixtures": fixtures, "elements": elements, "pstats": pstats, "pts_gw": pts_gw}
        proj = {
            "upcoming": {
                1: {4: [(2, True, 1.5, 0.8, 3), (2, True, 1.4, 1.2, 3)]},
                2: {4: [(1, False, 0.8, 1.5, 3), (1, False, 1.2, 1.4, 3)]},
                3: {4: [(4, True, 1.6, 0.9, 2)]},
                4: {4: [(3, False, 0.9, 1.6, 4)]},
            },
            "players": {
                10: {"xp": {4: 8.5}, "detail": {4: {"cs": 3.0, "goals": 0.6, "assists": 0.3}},
                     "start_next": 0.9, "sub_next": 0.05, "p60_next": 0.85, "xmin": 160.0},
                30: {"xp": {4: 5.5}, "detail": {4: {"cs": 1.6, "goals": 0.6, "assists": 0.3}},
                     "start_next": 0.8, "sub_next": 0.1, "p60_next": 0.75, "xmin": 78.0},
                40: {"xp": {4: 3.2}, "detail": {4: {"cs": 0.0, "goals": 1.2, "assists": 0.6}},
                     "start_next": 0.6, "sub_next": 0.2, "p60_next": 0.5, "xmin": 62.0},
            },
        }
        return ctx, proj

    def test_collect_bucketed_season_dgw_team_cs_and_single_fixture_filtering(self):
        import bench
        from unittest import mock
        from fplmodel import DEFAULTS

        ctx, proj = self._make_fixture()
        with mock.patch.object(bench, "_season", return_value=(ctx, lambda pid, gw: ctx["elements"][pid]["team"])), \
             mock.patch.object(bench, "_xg_at", return_value={}), \
             mock.patch.object(backtest, "project", return_value=proj):
            obs = backtest.collect_bucketed_season("2025-26", gws=[4])

        # Team CS: 6 projected team-fixture sides (2 for team 1 vs 2, 2 for team 2 vs 1, 1 for team 3, 1 for team 4)
        self.assertEqual(len(obs["team_cs"]), 6)
        cs_k = DEFAULTS["cs_k"]
        # First two entries are team 1's two home games vs team 2: 1-0 (y=1.0) and 1-2 (y=0.0) matched in order via used
        self.assertAlmostEqual(obs["team_cs"][0][0], math.exp(-cs_k * 0.8))
        self.assertEqual(obs["team_cs"][0][1], 1.0)
        self.assertAlmostEqual(obs["team_cs"][1][0], math.exp(-cs_k * 1.2))
        self.assertEqual(obs["team_cs"][1][1], 0.0)
        # Team 3 kept CS (2-0 -> 1.0), team 4 did not (0.0)
        self.assertEqual(obs["team_cs"][4][1], 1.0)
        self.assertEqual(obs["team_cs"][5][1], 0.0)

        # Total xP includes all 3 pool players (including DGW pid 10)
        self.assertEqual(sorted(pid for pid, _, _ in obs["xp_by_gw"][4]), [10, 30, 40])
        # Single-fixture areas (minutes, ga) exclude DGW pid 10 -> only pid 30 and pid 40
        self.assertEqual(len(obs["minutes"]), 2)
        self.assertAlmostEqual(obs["minutes"][0][0], 0.9)   # pid 30: start_next 0.8 + sub_next 0.1
        self.assertAlmostEqual(obs["minutes"][1][0], 0.8)   # pid 40: start_next 0.6 + sub_next 0.2
        # Player CS only scores positions with clean_sheets > 0 -> pid 30 (DEF) only, not pid 40 (FWD)
        self.assertEqual(len(obs["player_cs"]), 1)
        self.assertAlmostEqual(obs["player_cs"][0][0], 1.6 / 4.0)
        self.assertEqual(obs["player_cs"][0][1], 1.0)
        # Goals & assists: pid 30 (eg=0.1, ag=1, ea=0.1, aa=0), pid 40 (eg=0.3, ag=0, ea=0.2, aa=1)
        self.assertEqual(len(obs["ga"]), 2)
        self.assertAlmostEqual(obs["ga"][0][0], 0.1)
        self.assertAlmostEqual(obs["ga"][1][0], 0.3)

    def test_collect_bucketed_season_raises_when_play_prob_missing(self):
        import bench
        from unittest import mock

        ctx, proj = self._make_fixture()
        proj["players"][30]["start_next"] = None
        proj["players"][30]["sub_next"] = None
        with mock.patch.object(bench, "_season", return_value=(ctx, lambda pid, gw: ctx["elements"][pid]["team"])), \
             mock.patch.object(bench, "_xg_at", return_value={}), \
             mock.patch.object(backtest, "project", return_value=proj):
            with self.assertRaises(ValueError) as cm:
                backtest.collect_bucketed_season("2025-26", gws=[4])
        self.assertIn("missing p_play_next and start_next/sub_next", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
