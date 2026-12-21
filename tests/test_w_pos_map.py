"""Unit tests for FL-323 per-metric shrinkage (`w_pos_map`) in fplmodel.py."""
import unittest
import fplmodel


def _mini_ctx():
    boot = {
        "teams": [
            {"id": 1, "name": "A", "short_name": "AAA"},
            {"id": 2, "name": "B", "short_name": "BBB"},
        ],
        "elements": [
            {"id": 1, "element_type": 1, "team": 1, "web_name": "HotGK", "status": "a", "now_cost": 45},
            {"id": 2, "element_type": 1, "team": 2, "web_name": "AvgGK", "status": "a", "now_cost": 45},
            {"id": 3, "element_type": 1, "team": 1, "web_name": "GK3", "status": "a", "now_cost": 45},
            {"id": 4, "element_type": 1, "team": 2, "web_name": "GK4", "status": "a", "now_cost": 45},
            {"id": 5, "element_type": 1, "team": 1, "web_name": "GK5", "status": "a", "now_cost": 45},
        ],
        "events": [{"id": g, "deadline_time": f"2026-08-{10 + g:02d}T10:00:00Z", "finished": g < 4} for g in range(1, 5)],
        "game_config": {"scoring": {
            "goals_scored": {"GKP": 10, "DEF": 6, "MID": 5, "FWD": 4},
            "assists": 3, "clean_sheets": {"GKP": 4, "DEF": 4, "MID": 1, "FWD": 0},
            "goals_conceded": {"GKP": -1, "DEF": -1, "MID": 0, "FWD": 0},
            "saves": 1, "yellow_cards": -1, "red_cards": -3,
            "penalties_missed": -2, "penalties_saved": 5, "own_goals": -2,
            "defensive_contribution": {"GKP": 0, "DEF": 2, "MID": 2, "FWD": 2},
            "short_play": 1, "long_play": 2,
        }},
    }
    fixtures = [
        {"id": g, "event": g, "finished": g < 4, "team_h": 1, "team_a": 2,
         "team_h_score": 1 if g < 4 else None, "team_a_score": 1 if g < 4 else None,
         "team_h_difficulty": 3, "team_a_difficulty": 3,
         "kickoff_time": f"2026-08-{10 + g:02d}T14:00:00Z"}
        for g in range(1, 5)
    ]
    live = {}
    for g in range(1, 4):
        live[g] = {"elements": [
            {"id": 1, "explain": [], "stats": {"minutes": 90, "starts": 1, "saves": 7, "expected_goals": "0", "expected_assists": "0", "bonus": 0, "yellow_cards": 0, "defensive_contribution": 0, "goals_scored": 0, "assists": 0, "total_points": 4}},
            {"id": 2, "explain": [], "stats": {"minutes": 90, "starts": 1, "saves": 2, "expected_goals": "0", "expected_assists": "0", "bonus": 0, "yellow_cards": 0, "defensive_contribution": 0, "goals_scored": 0, "assists": 0, "total_points": 2}},
            {"id": 3, "explain": [], "stats": {"minutes": 90, "starts": 1, "saves": 2, "expected_goals": "0", "expected_assists": "0", "bonus": 0, "yellow_cards": 0, "defensive_contribution": 0, "goals_scored": 0, "assists": 0, "total_points": 2}},
            {"id": 4, "explain": [], "stats": {"minutes": 90, "starts": 1, "saves": 2, "expected_goals": "0", "expected_assists": "0", "bonus": 0, "yellow_cards": 0, "defensive_contribution": 0, "goals_scored": 0, "assists": 0, "total_points": 2}},
            {"id": 5, "explain": [], "stats": {"minutes": 90, "starts": 1, "saves": 2, "expected_goals": "0", "expected_assists": "0", "bonus": 0, "yellow_cards": 0, "defensive_contribution": 0, "goals_scored": 0, "assists": 0, "total_points": 2}},
        ]}
    return fplmodel.prepare(boot, fixtures, live)


class TestWPosMap(unittest.TestCase):
    def test_saves_w_pos_map_shrinks_hot_keeper_toward_position_mean(self):
        ctx = _mini_ctx()
        base = fplmodel.project(ctx, 4, horizon=1, params={"use_flags": False, "xmins": False, "w_pos_map": None})
        shrunk = fplmodel.project(ctx, 4, horizon=1, params={"use_flags": False, "xmins": False, "w_pos_map": {"saves": 2000.0}})
        # HotGK (7 saves/game) shrinks down; AvgGK (2 saves/game, below league avg 3.0) shrinks up
        self.assertLess(shrunk["players"][1]["detail"][4]["saves"], base["players"][1]["detail"][4]["saves"])
        self.assertGreater(shrunk["players"][2]["detail"][4]["saves"], base["players"][2]["detail"][4]["saves"])

    def test_invalid_w_pos_map_raises(self):
        ctx = _mini_ctx()
        for bad in ({"bogus": 500.0}, {"saves": -1.0}, {"saves": True}, {"saves": float("nan")}, "saves"):
            with self.assertRaises(ValueError):
                fplmodel.project(ctx, 4, horizon=1, params={"use_flags": False, "xmins": False, "w_pos_map": bad})


if __name__ == "__main__":
    unittest.main()
