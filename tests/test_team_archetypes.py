"""Tests for FL-273 free-data Team Tactical Archetypes in styles.py."""
import unittest

import styles


class TestTeamArchetypes(unittest.TestCase):
    def test_low_sample_guardrail(self):
        st = {"1": {"matches": 2, "low_sample": True, "possession": 65.0, "pass_pct": 89.0, "long_per100": 6.0, "press": 8.5}}
        res = styles.classify_team_archetypes(st)
        self.assertFalse(res["1"]["eligible"])
        self.assertIsNone(res["1"]["attack"])
        self.assertIsNone(res["1"]["defence"])

    def test_attacking_and_defensive_archetypes(self):
        st = {
            "1": {"matches": 11, "low_sample": False, "possession": 64.8, "pass_pct": 88.7, "long_per100": 6.8, "cross_per100": 3.0,
                  "press": 10.5, "fouls_pm": 10.5, "clear_pm": 17.7, "blocks_pm": 4.8, "opp_offsides_pm": 2.2, "opp_pass_pct": 79.6},
            "2": {"matches": 11, "low_sample": False, "possession": 39.4, "pass_pct": 77.8, "long_per100": 17.6, "cross_per100": 4.6,
                  "press": 16.2, "fouls_pm": 10.9, "clear_pm": 30.0, "blocks_pm": 2.9, "opp_offsides_pm": 2.8, "opp_pass_pct": 86.5},
            "3": {"matches": 11, "low_sample": False, "possession": 47.0, "pass_pct": 78.5, "long_per100": 13.0, "cross_per100": 5.1,
                  "press": 11.8, "fouls_pm": 13.8, "clear_pm": 27.0, "blocks_pm": 3.8, "opp_offsides_pm": 1.4, "opp_pass_pct": 81.0},
            "4": {"matches": 11, "low_sample": False, "possession": 46.0, "pass_pct": 82.0, "long_per100": 11.0, "cross_per100": 2.8,
                  "press": 12.2, "fouls_pm": 11.0, "clear_pm": 23.0, "blocks_pm": 3.5, "opp_offsides_pm": 4.0, "opp_pass_pct": 85.0},
            "5": {"matches": 11, "low_sample": False, "possession": 51.0, "pass_pct": 84.0, "long_per100": 10.5, "cross_per100": 3.5,
                  "press": 12.6, "fouls_pm": 9.5, "clear_pm": 23.0, "blocks_pm": 3.7, "opp_offsides_pm": 2.0, "opp_pass_pct": 82.0},
        }
        res = styles.classify_team_archetypes(st)
        self.assertEqual(res["1"]["attack"]["id"], "possession_control")
        self.assertEqual(res["1"]["defence"]["id"], "high_press")
        self.assertEqual(res["2"]["attack"]["id"], "direct_long_ball")
        self.assertEqual(res["2"]["defence"]["id"], "low_block")
        self.assertEqual(res["3"]["attack"]["id"], "wide_crossing")
        self.assertEqual(res["3"]["defence"]["id"], "aggressive_physical")
        self.assertEqual(res["4"]["attack"]["id"], "counter_attacking")
        self.assertEqual(res["4"]["defence"]["id"], "mid_block")
        self.assertEqual(res["5"]["attack"]["id"], "balanced_att")
        self.assertEqual(res["5"]["defence"]["id"], "mid_block")

    def test_build_styles_exports_team_archetypes(self):
        boot = {"teams": [{"id": 1, "short_name": "MCI"}], "elements": []}
        ts = {"teams": {"1": {"matches": [
            {"match_id": f"m{i}", "opp": 2, "stats": {
                "possessionPct": 65.0, "totalPasses": 600, "accuratePasses": 540, "totalLongBalls": 40,
                "totalCrosses": 18, "totalTackles": 15, "interceptions": 10, "foulsCommitted": 10,
                "totalClearance": 18, "blockedShots": 4, "offsides": 2,
            }} for i in range(4)
        ]}, "2": {"matches": [
            {"match_id": f"m{i}", "opp": 1, "stats": {
                "possessionPct": 35.0, "totalPasses": 300, "accuratePasses": 230, "totalLongBalls": 55,
                "totalCrosses": 12, "totalTackles": 20, "interceptions": 12, "foulsCommitted": 12,
                "totalClearance": 32, "blockedShots": 5, "offsides": 3,
            }} for i in range(4)
        ]}}}
        doc = styles.build_styles(None, {}, ts, None, boot, [], [12])
        arch = doc["teams"]["1"]["archetype"]
        self.assertTrue(arch["eligible"])
        self.assertEqual(arch["attack"]["id"], "possession_control")
        self.assertEqual(arch["defence"]["id"], "high_press")


if __name__ == "__main__":
    unittest.main()
