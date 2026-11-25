import unittest

import slot_minutes
import validate


def _sample_fpl():
    teams = [
        {"id": 1, "name": "Arsenal", "short_name": "ARS"},
        {"id": 2, "name": "Leeds", "short_name": "LEE"},
    ]
    players = [
        {"id": 101, "team": 1, "first_name": "David", "second_name": "Raya", "web_name": "Raya"},
        {"id": 102, "team": 1, "first_name": "Ben", "second_name": "White", "web_name": "White"},
        {"id": 103, "team": 1, "first_name": "William", "second_name": "Saliba", "web_name": "Saliba"},
        {"id": 104, "team": 1, "first_name": "Gabriel", "second_name": "Magalhaes", "web_name": "Gabriel"},
        {"id": 105, "team": 1, "first_name": "Riccardo", "second_name": "Calafiori", "web_name": "Calafiori"},
        {"id": 106, "team": 1, "first_name": "Myles", "second_name": "Lewis-Skelly", "web_name": "Lewis-Skelly"},
        {"id": 107, "team": 1, "first_name": "Declan", "second_name": "Rice", "web_name": "Rice"},
        {"id": 108, "team": 1, "first_name": "Kai", "second_name": "Havertz", "web_name": "Havertz"},
        {"id": 109, "team": 1, "first_name": "Bukayo", "second_name": "Saka", "web_name": "Saka"},
    ]
    return teams, players


def _sample_match():
    return {
        "fixture": {"id": 9001, "status": {"elapsed": 90}},
        "lineups": [{
            "team": {"id": 42, "name": "Arsenal"},
            "formation": "4-3-3",
            "startXI": [
                {"player": {"id": 1, "name": "D. Raya", "pos": "G", "grid": "1:1"}},
                {"player": {"id": 2, "name": "B. White", "pos": "D", "grid": "2:1"}},
                {"player": {"id": 3, "name": "W. Saliba", "pos": "D", "grid": "2:2"}},
                {"player": {"id": 4, "name": "Gabriel", "pos": "D", "grid": "2:3"}},
                {"player": {"id": 5, "name": "R. Calafiori", "pos": "D", "grid": "2:4"}},
                {"player": {"id": 7, "name": "D. Rice", "pos": "M", "grid": "3:2"}},
                {"player": {"id": 9, "name": "B. Saka", "pos": "F", "grid": "4:1"}},
            ],
            "substitutes": [
                {"player": {"id": 6, "name": "M. Lewis-Skelly", "pos": "D"}},
                {"player": {"id": 8, "name": "K. Havertz", "pos": "F"}},
            ],
        }],
        "events": [
            # Like-for-like LB sub at 70': Lewis-Skelly (D) replaces Calafiori (D)
            {"team": {"id": 42}, "time": {"elapsed": 70, "extra": None}, "type": "subst", "detail": "Substitution 1",
             "player": {"id": 5, "name": "R. Calafiori"}, "assist": {"id": 6, "name": "M. Lewis-Skelly"}},
            # Tactical sub at 80': Havertz (F) replaces White (D) -> must go to tactical_subs, not RB slot
            {"team": {"id": 42}, "time": {"elapsed": 80, "extra": None}, "type": "subst", "detail": "Substitution 2",
             "player": {"id": 2, "name": "B. White"}, "assist": {"id": 8, "name": "K. Havertz"}},
            # Red card at 60' for Saliba -> stops RCB clock at 60'
            {"team": {"id": 42}, "time": {"elapsed": 60, "extra": None}, "type": "Card", "detail": "Red Card",
             "player": {"id": 3, "name": "W. Saliba"}, "assist": {"id": None, "name": None}},
        ],
    }


class TestSlotMinutes(unittest.TestCase):
    def test_paired_slots_subs_tactical_and_red_card(self):
        teams, players = _sample_fpl()
        out, stats = slot_minutes.build_slot_minutes([_sample_match()], teams, players)
        self.assertEqual(stats["matches"], 1)
        self.assertEqual(stats["teams"], 1)
        self.assertEqual(stats["unmatched_players"], 0)

        ars = out["1"]
        self.assertEqual(ars["matches"], 1)
        self.assertEqual(ars["total_mins"], 90)
        fm = ars["formations"][0]
        self.assertEqual(fm["name"], "4-3-3")
        self.assertEqual(fm["share_pct"], 100.0)

        by_grid = {s["grid"]: s for s in fm["slots"]}
        # Paired CBs stay separate: RCB (2:2) stopped at 60' on red card, LCB (2:3) played full 90'
        self.assertEqual(by_grid["2:2"]["label"], "RCB")
        self.assertEqual(by_grid["2:2"]["total_mins"], 60)
        self.assertEqual(by_grid["2:2"]["players"][0]["id"], 103)
        self.assertEqual(by_grid["2:2"]["players"][0]["share_pct"], 100.0)

        self.assertEqual(by_grid["2:3"]["label"], "LCB")
        self.assertEqual(by_grid["2:3"]["total_mins"], 90)
        self.assertEqual(by_grid["2:3"]["players"][0]["id"], 104)
        self.assertEqual(by_grid["2:3"]["players"][0]["share_pct"], 100.0)

        # Like-for-like LB sub splits 70' / 20'
        lb = by_grid["2:4"]
        self.assertEqual(lb["label"], "LB")
        self.assertEqual(lb["total_mins"], 90)
        self.assertEqual([(p["id"], p["mins"], p["share_pct"]) for p in lb["players"]], [
            (105, 70, 77.8),
            (106, 20, 22.2),
        ])

        # RB stopped at 80' because replacement was a forward (tactical sub)
        rb = by_grid["2:1"]
        self.assertEqual(rb["label"], "RB")
        self.assertEqual(rb["total_mins"], 80)
        self.assertEqual(len(rb["players"]), 1)
        self.assertEqual(rb["players"][0]["id"], 102)

        # Havertz's 10' credited to tactical_subs, not RB
        self.assertEqual(fm["tactical_subs"], [{"id": 108, "name": "Havertz", "pos": "F", "mins": 10}])

    def test_validate_slot_minutes_passes_and_fails(self):
        teams, players = _sample_fpl()
        out, _ = slot_minutes.build_slot_minutes([_sample_match()], teams, players)
        good_data = {
            "players": [{"id": p["id"]} for p in players],
            "teams": {"1": {"slots": out["1"]}, "2": {"slots": None}},
            "sources": {"slot_minutes": {"ok": True}},
        }
        errors, warnings = [], []
        validate.check_slot_minutes(good_data, errors, warnings)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

        # Unreadable file warning
        errors, warnings = [], []
        validate.check_slot_minutes({"players": [], "teams": {}, "sources": {"slot_minutes": {"ok": False}}}, errors, warnings)
        self.assertEqual(errors, [])
        self.assertTrue(any("unreadable" in w for w in warnings))

        # Unknown player id must fail
        bad = {
            "players": [{"id": 101}],
            "teams": {"1": {"slots": {
                "matches": 1, "total_mins": 90,
                "formations": [{"name": "4-3-3", "matches": 1, "mins": 90, "share_pct": 100.0,
                                "slots": [{"grid": "1:1", "row": 1, "col": 1, "pos": "G", "label": "GK",
                                           "total_mins": 90, "players": [{"id": 99999, "name": "Ghost", "mins": 90, "share_pct": 100.0}]}],
                                "tactical_subs": []}],
            }}},
            "sources": {},
        }
        errors, warnings = [], []
        validate.check_slot_minutes(bad, errors, warnings)
        self.assertTrue(any("unknown player id 99999" in e for e in errors))

        # Share pct not summing to ~100% must fail
        bad_pct = {
            "players": [{"id": 101}],
            "teams": {"1": {"slots": {
                "matches": 1, "total_mins": 90,
                "formations": [{"name": "4-3-3", "matches": 1, "mins": 90, "share_pct": 100.0,
                                "slots": [{"grid": "1:1", "row": 1, "col": 1, "pos": "G", "label": "GK",
                                           "total_mins": 90, "players": [{"id": 101, "name": "Raya", "mins": 90, "share_pct": 50.0}]}],
                                "tactical_subs": []}],
            }}},
            "sources": {},
        }
        errors, warnings = [], []
        validate.check_slot_minutes(bad_pct, errors, warnings)
        self.assertTrue(any("share_pct sum" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
