"""Tests for FL-271 free-data player archetypes in styles.py."""
import unittest

import styles


class TestArchetypes(unittest.TestCase):
    def test_min_minutes_guardrail(self):
        elems = [{"id": 1, "element_type": 4, "minutes": 180, "expected_goals": 2.0, "expected_assists": 0.5}]
        res = styles.classify_archetypes(elems, {}, {}, {})
        self.assertFalse(res[1]["eligible"])
        self.assertIsNone(res[1]["id"])
        self.assertIn("270", res[1]["proof"])

    def test_strikers_poacher_vs_target_man(self):
        elems = [
            {"id": 10, "element_type": 4, "minutes": 900, "expected_goals": 8.0, "expected_assists": 0.8},
            {"id": 11, "element_type": 4, "minutes": 900, "expected_goals": 4.0, "expected_assists": 0.4},
        ]
        us = {
            "10": {"mins": 900, "npxg": 7.5, "shots": 35, "sib": 32, "head_xg": 1.2, "kp": 5, "xgbuildup": 0.8},
            "11": {"mins": 900, "npxg": 3.8, "shots": 20, "sib": 18, "head_xg": 1.6, "kp": 4, "xgbuildup": 0.5},
        }
        shots = {
            10: {"shots": 35, "share": {"header": 0.15, "box_central": 0.65}},
            11: {"shots": 20, "share": {"header": 0.42, "box_central": 0.45}},
        }
        res = styles.classify_archetypes(elems, us, shots, {})
        self.assertEqual(res[10]["id"], "poacher")
        self.assertEqual(res[11]["id"], "target_man")

    def test_cb_defcon_vs_set_piece_and_dm_destroyer(self):
        elems = [
            {"id": 20, "element_type": 2, "minutes": 900, "defensive_contribution": 105, "expected_assists": 0.2},
            {"id": 21, "element_type": 2, "minutes": 900, "defensive_contribution": 70, "expected_assists": 0.2},
            {"id": 22, "element_type": 3, "minutes": 900, "defensive_contribution": 112, "expected_assists": 0.5},
        ]
        us = {
            "20": {"mins": 900, "head_xg": 0.2, "sp_xg": 0.2, "xgbuildup": 1.0, "xgchain": 1.2},
            "21": {"mins": 900, "head_xg": 1.5, "sp_xg": 0.5, "xgbuildup": 1.0, "xgchain": 1.5},
            "22": {"mins": 900, "xgbuildup": 1.5, "kp": 4},
        }
        rs = {"players": {
            "20": {"slot": {"season_slot": "CB"}},
            "21": {"slot": {"season_slot": "CB"}},
            "22": {"slot": {"season_slot": "DM"}},
        }}
        res = styles.classify_archetypes(elems, us, {}, rs)
        self.assertEqual(res[20]["id"], "defcon_cb")
        self.assertEqual(res[21]["id"], "set_piece_cb")
        self.assertEqual(res[22]["id"], "destroyer_dm")

    def test_gk_shot_stopper_vs_clean_sheet(self):
        elems = [
            {"id": 30, "element_type": 1, "minutes": 900, "saves": 36, "expected_goals_conceded": 14.0, "goals_conceded": 11},
            {"id": 31, "element_type": 1, "minutes": 900, "saves": 18, "expected_goals_conceded": 8.5, "goals_conceded": 8},
        ]
        res = styles.classify_archetypes(elems, {}, {}, {})
        self.assertEqual(res[30]["id"], "shot_stopper")
        self.assertEqual(res[31]["id"], "low_vol_gk")

    def test_balanced_player_gets_no_forced_label(self):
        elems = [{"id": 40, "element_type": 3, "minutes": 900, "expected_goals": 1.0, "expected_assists": 0.8, "defensive_contribution": 30}]
        us = {"40": {"mins": 900, "npxg": 1.0, "shots": 10, "sib": 4, "kp": 8, "xgbuildup": 1.0, "xgchain": 1.5}}
        res = styles.classify_archetypes(elems, us, {}, {})
        self.assertTrue(res[40]["eligible"])
        self.assertIsNone(res[40]["id"])
        self.assertIsNone(res[40]["label"])

    def test_build_styles_exports_archetypes_filtered_by_keep(self):
        boot = {
            "teams": [{"id": 1, "short_name": "ARS"}],
            "elements": [
                {"id": 1, "element_type": 1, "team": 1, "minutes": 900, "saves": 35, "expected_goals_conceded": 12.0, "goals_conceded": 9},
                {"id": 2, "element_type": 1, "team": 1, "minutes": 900, "saves": 35, "expected_goals_conceded": 12.0, "goals_conceded": 9},
            ],
        }
        doc = styles.build_styles(None, {}, None, None, boot, [], [12], keep={1})
        self.assertIn("archetypes", doc)
        self.assertIn("archetype_catalog", doc)
        self.assertEqual(list(doc["archetypes"].keys()), ["1"])
        self.assertEqual(doc["archetypes"]["1"]["id"], "shot_stopper")


if __name__ == "__main__":
    unittest.main()
