import unittest

import role_shifts
import validate


def _boot():
    return {
        "teams": [{"id": 1, "name": "Arsenal", "short_name": "ARS"}],
        "elements": [
            {"id": 10, "team": 1, "element_type": 3, "first_name": "Martin", "second_name": "Odegaard", "web_name": "Odegaard"},
            {"id": 11, "team": 1, "element_type": 3, "first_name": "Young", "second_name": "Sub", "web_name": "Sub"},
            {"id": 12, "team": 1, "element_type": 3, "first_name": "Two", "second_name": "Games", "web_name": "TwoGames"},
            {"id": 13, "team": 1, "element_type": 3, "first_name": "Short", "second_name": "Mins", "web_name": "ShortMins"},
        ],
    }


def _gw(mins, threat=20.0, creativity=25.0, xg=0.2, xa=0.2, dc=4.0):
    return {
        "minutes": mins,
        "threat": threat,
        "creativity": creativity,
        "expected_goals": xg,
        "expected_assists": xa,
        "expected_goal_involvements": xg + xa,
        "defensive_contribution": dc,
    }


class TestRoleShifts(unittest.TestCase):
    def test_guardrails_sub_cameos_low_mins_and_fewer_than_3_matches(self):
        boot = _boot()
        pstats = {
            # Player 10: 6 full 90' matches, big surge in last 3
            10: {
                1: _gw(90, threat=12, xg=0.1, xa=0.1),
                2: _gw(90, threat=14, xg=0.1, xa=0.1),
                3: _gw(90, threat=10, xg=0.1, xa=0.1),
                4: _gw(90, threat=55, xg=0.6, xa=0.3),
                5: _gw(90, threat=60, xg=0.7, xa=0.2),
                6: _gw(90, threat=50, xg=0.5, xa=0.4),
            },
            # Player 11: 5 brief sub cameos (<30 mins) -> 0 qualifying matches, excluded
            11: {g: _gw(12, threat=30, xg=0.5, xa=0.0) for g in range(1, 6)},
            # Player 12: only 2 qualifying matches -> ineligible (<3 matches guardrail)
            12: {1: _gw(90, threat=10), 2: _gw(90, threat=80)},
            # Player 13: 3 qualifying matches of 45' each (135' < 180') -> ineligible
            13: {1: _gw(45, threat=15), 2: _gw(45, threat=20), 3: _gw(45, threat=50)},
        }
        doc = role_shifts.build_role_shifts(pstats, None, None, None, boot, built="2026-11-26T12:00:00Z")
        ps = doc["players"]

        # Brief cameos (<30') do not create a qualifying FPL sample
        self.assertNotIn("11", ps)

        # <3 matches guardrail
        p12 = ps["12"]
        self.assertFalse(p12["eligible"])
        self.assertFalse(p12["fpl"]["eligible"])
        self.assertIn("<3 qualifying matches", p12["fpl"]["reason"])
        self.assertIsNone(p12["fpl"]["metrics"]["threat90"]["w3"])
        self.assertIsNone(p12["fpl"]["metrics"]["threat90"]["z3"])

        # <180 rolling mins guardrail
        p13 = ps["13"]
        self.assertFalse(p13["eligible"])
        self.assertFalse(p13["fpl"]["eligible"])
        self.assertIn("<180 mins", p13["fpl"]["reason"])
        self.assertIsNone(p13["fpl"]["metrics"]["threat90"]["z3"])

        # Eligible player with genuine surge in last 3
        p10 = ps["10"]
        self.assertTrue(p10["eligible"])
        self.assertTrue(p10["fpl"]["eligible"])
        th = p10["fpl"]["metrics"]["threat90"]
        self.assertGreater(th["w3"], th["baseline"])
        self.assertGreater(th["d3"], 0)
        self.assertGreater(th["z3"], 1.0)
        # Missing ESPN and Understat inputs explicitly noted, never silently zeroed
        self.assertIsNone(p10["slot"])
        self.assertIsNone(p10["shots"])
        self.assertTrue(any("ESPN" in n for n in doc["meta"]["notes"]))
        self.assertTrue(any("Understat" in n for n in doc["meta"]["notes"]))

    def test_espn_slot_shift_and_understat_shot_distance_shift(self):
        boot = _boot()
        # 6 ESPN matches: Odegaard starts CM (row 3) in matches 1-3, then AM (row 4) in matches 4-6
        espn_matches = {}
        for i in range(1, 7):
            espn_matches[str(i)] = {
                "id": str(i),
                "date": f"2026-09-0{i}T15:00Z",
                "rosters": [{
                    "team_id": "359",
                    "team_name": "Arsenal",
                    "formation": "4-2-3-1" if i >= 4 else "4-3-3",
                    "starters": [{"id": "501", "name": "Martin Odegaard", "pos": "AM" if i >= 4 else "CM"}],
                    "subs": [],
                }],
                "events": [],
            }
        # 6 Understat matches: outside-box ~22m shots in matches 1-3, close ~10m box shots in matches 4-6
        us_matches = {}
        for i in range(1, 7):
            x = 0.91 if i >= 4 else 0.78
            xg = 0.25 if i >= 4 else 0.04
            us_matches[str(i)] = {
                "date": f"2026-09-0{i}",
                "h": "ARS",
                "a": "LEE",
                "shots": [
                    [9001, "Martin Odegaard", x, 0.50, xg, "SavedShot", "OpenPlay", None, "h", "LeftFoot"],
                    [9001, "Martin Odegaard", x, 0.48, xg, "MissedShots", "OpenPlay", None, "h", "LeftFoot"],
                ],
            }
        us_players = {"10": {"us_id": 9001}}

        doc = role_shifts.build_role_shifts(
            {}, {"matches": espn_matches}, {"matches": us_matches}, us_players, boot, built="2026-11-26T12:00:00Z",
        )
        p10 = doc["players"]["10"]
        self.assertTrue(p10["eligible"])

        sl = p10["slot"]
        self.assertTrue(sl["eligible"])
        self.assertTrue(sl["slot_changed"])
        self.assertEqual(sl["slot_shift"], "CM → AM")
        self.assertEqual(sl["row_d3"], 1.0)

        sh = p10["shots"]
        self.assertTrue(sh["eligible"])
        self.assertEqual(sh["w3_shots"], 6)
        # Distance dropped (negative delta), box share rose (positive delta)
        self.assertLess(sh["metrics"]["shot_dist_m"]["d3"], -3.0)
        self.assertGreater(sh["metrics"]["box_share"]["d3"], 0.2)
        self.assertIsNotNone(sh["w3_share"])
        self.assertAlmostEqual(sum(sh["w3_share"].values()), 1.0, places=2)

    def test_validate_check_role_shifts_catches_guardrail_violations(self):
        boot = _boot()
        D = {"players": [{"id": e["id"]} for e in boot["elements"]]}
        # Missing doc -> warning, no error
        errors, warnings = [], []
        validate.check_role_shifts(None, D, errors, warnings)
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), 1)

        # Bad doc: player marked eligible with only 2 matches -> hard error
        bad = {
            "meta": {"guardrails": {"min_matches": 3, "min_recent_mins": 180, "min_recent_shots": 4}},
            "players": {
                "10": {"pos": "MID", "eligible": True, "fpl": {"matches": 2, "w3_mins": 180, "eligible": True, "metrics": {}}},
                "99999": {"pos": "MID", "eligible": False},
            },
        }
        errors, warnings = [], []
        validate.check_role_shifts(bad, D, errors, warnings)
        self.assertTrue(any("fpl eligible with 2 matches" in e for e in errors))
        self.assertTrue(any("99999 is not in data.json" in e for e in errors))

        # Alert on an ineligible player must fail loudly
        bad_al = {
            "meta": {"guardrails": {"min_matches": 3, "min_recent_mins": 180, "min_recent_shots": 4}},
            "players": {
                "10": {"pos": "MID", "eligible": False, "alert": {"dir": "up", "label": "Attacking shift", "reasons": [{"kind": "slot", "text": "x"}]}},
            },
        }
        errors, warnings = [], []
        validate.check_role_shifts(bad_al, D, errors, warnings)
        self.assertTrue(any("has alert while ineligible" in e for e in errors))

    def test_alert_classification_and_gated_dynamic_archetype_refresh(self):
        import styles
        boot = _boot()
        # 6 ESPN matches (CM -> AM) + 6 Understat matches (outside box -> central box)
        espn_matches = {}
        us_matches = {}
        for i in range(1, 7):
            espn_matches[str(i)] = {
                "id": str(i), "date": f"2026-09-0{i}T15:00Z",
                "rosters": [{"team_id": "359", "team_name": "Arsenal", "formation": "4-2-3-1" if i >= 4 else "4-3-3",
                             "starters": [{"id": "501", "name": "Martin Odegaard", "pos": "AM" if i >= 4 else "CM"}], "subs": []}],
                "events": [],
            }
            x = 0.92 if i >= 4 else 0.76
            xg = 0.25 if i >= 4 else 0.04
            us_matches[str(i)] = {
                "date": f"2026-09-0{i}", "h": "ARS", "a": "LEE",
                "shots": [
                    [9001, "Martin Odegaard", x, 0.50, xg, "SavedShot", "OpenPlay", None, "h", "LeftFoot"],
                    [9001, "Martin Odegaard", x, 0.49, xg, "MissedShots", "OpenPlay", None, "h", "LeftFoot"],
                ],
            }
        us_players = {"10": {"us_id": 9001}}
        rs_doc = role_shifts.build_role_shifts({}, {"matches": espn_matches}, {"matches": us_matches}, us_players, boot)
        p10 = rs_doc["players"]["10"]
        self.assertIsNotNone(p10["alert"])
        self.assertEqual(p10["alert"]["dir"], "up")
        self.assertTrue(any(r["kind"] == "slot" for r in p10["alert"]["reasons"]))
        self.assertTrue(any(r["kind"] == "shots" for r in p10["alert"]["reasons"]))

        # Dynamic archetype refresh is OFF by default in styles.py
        self.assertFalse(styles.DYNAMIC_ARCHETYPE_BLEND)
        static_doc = styles.build_styles({"matches": us_matches}, us_players, None, None, boot, [], [7], role_shifts_doc=rs_doc)
        dyn_doc = styles.build_styles({"matches": us_matches}, us_players, None, None, boot, [], [7], role_shifts_doc=rs_doc, dynamic_blend=True)
        self.assertFalse(static_doc["meta"]["dynamic_archetype_blend"])
        self.assertEqual(static_doc["meta"]["dynamic_blended_players"], 0)
        self.assertTrue(dyn_doc["meta"]["dynamic_archetype_blend"])
        self.assertEqual(dyn_doc["meta"]["dynamic_blended_players"], 1)
        # Dynamic blend shifts Odegaard's box_central share upward compared to static season share
        self.assertGreater(dyn_doc["players"]["10"]["share"]["box_central"], static_doc["players"]["10"]["share"]["box_central"])


if __name__ == "__main__":
    unittest.main()
