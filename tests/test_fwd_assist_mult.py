"""FL-248: unit tests for fwd_assist_mult (FWD-only assist multiplier in fplmodel.py)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fplmodel


def _make_ctx():
    teams = [{"id": 1, "short_name": "T1"}, {"id": 2, "short_name": "T2"}]
    elements = [
        {"id": 1, "element_type": 1, "team": 1, "web_name": "GKP1", "status": "a", "yellow_cards": 0, "chance_of_playing_next_round": None, "now_cost": 45, "penalties_order": None},
        {"id": 2, "element_type": 2, "team": 1, "web_name": "DEF1", "status": "a", "yellow_cards": 0, "chance_of_playing_next_round": None, "now_cost": 50, "penalties_order": None},
        {"id": 3, "element_type": 3, "team": 1, "web_name": "MID1", "status": "a", "yellow_cards": 0, "chance_of_playing_next_round": None, "now_cost": 80, "penalties_order": None},
        {"id": 4, "element_type": 4, "team": 1, "web_name": "FWD1", "status": "a", "yellow_cards": 0, "chance_of_playing_next_round": None, "now_cost": 90, "penalties_order": None},
        {"id": 5, "element_type": 3, "team": 2, "web_name": "MID2", "status": "a", "yellow_cards": 0, "chance_of_playing_next_round": None, "now_cost": 70, "penalties_order": None},
        {"id": 6, "element_type": 4, "team": 2, "web_name": "FWD2", "status": "a", "yellow_cards": 0, "chance_of_playing_next_round": None, "now_cost": 75, "penalties_order": None},
    ]
    fixtures = [
        {"id": g, "event": g, "team_h": 1 if g % 2 else 2, "team_a": 2 if g % 2 else 1,
         "team_h_score": 2 if g < 5 else None, "team_a_score": 1 if g < 5 else None,
         "team_h_difficulty": 3, "team_a_difficulty": 3,
         "kickoff_time": f"2026-09-{g:02d}T14:00:00Z", "finished": g < 5}
        for g in range(1, 6)
    ]
    scoring = {
        "short_play": 1, "long_play": 2,
        "goals_scored": {"GKP": 10, "DEF": 6, "MID": 5, "FWD": 4},
        "assists": 3,
        "clean_sheets": {"GKP": 4, "DEF": 4, "MID": 1, "FWD": 0},
        "goals_conceded": {"GKP": -1, "DEF": -1, "MID": 0, "FWD": 0},
        "saves": 1,
        "defensive_contribution": {"GKP": 0, "DEF": 2, "MID": 2, "FWD": 2},
    }
    boot = {"elements": elements, "teams": teams, "game_config": {"scoring": scoring},
            "events": [{"id": g, "finished": g < 5, "deadline_time": f"2026-09-{g:02d}T11:30:00Z"} for g in range(1, 6)]}
    live = {}
    for g in range(1, 5):
        live[g] = {"elements": [
            {"id": 1, "stats": {"minutes": 90, "starts": 1, "goals_scored": 0, "assists": 0, "clean_sheets": 0, "goals_conceded": 1, "saves": 3, "bonus": 0, "yellow_cards": 0, "red_cards": 0, "total_points": 3, "expected_goals": "0.00", "expected_assists": "0.02", "defensive_contribution": 0}, "explain": []},
            {"id": 2, "stats": {"minutes": 90, "starts": 1, "goals_scored": 0, "assists": 0, "clean_sheets": 0, "goals_conceded": 1, "saves": 0, "bonus": 0, "yellow_cards": 0, "red_cards": 0, "total_points": 2, "expected_goals": "0.05", "expected_assists": "0.15", "defensive_contribution": 10}, "explain": []},
            {"id": 3, "stats": {"minutes": 90, "starts": 1, "goals_scored": 1, "assists": 1, "clean_sheets": 0, "goals_conceded": 1, "saves": 0, "bonus": 2, "yellow_cards": 0, "red_cards": 0, "total_points": 12, "expected_goals": "0.45", "expected_assists": "0.35", "defensive_contribution": 4}, "explain": []},
            {"id": 4, "stats": {"minutes": 90, "starts": 1, "goals_scored": 1, "assists": 0, "clean_sheets": 0, "goals_conceded": 1, "saves": 0, "bonus": 1, "yellow_cards": 0, "red_cards": 0, "total_points": 7, "expected_goals": "0.60", "expected_assists": "0.20", "defensive_contribution": 2}, "explain": []},
            {"id": 5, "stats": {"minutes": 90, "starts": 1, "goals_scored": 0, "assists": 1, "clean_sheets": 0, "goals_conceded": 2, "saves": 0, "bonus": 0, "yellow_cards": 0, "red_cards": 0, "total_points": 5, "expected_goals": "0.25", "expected_assists": "0.30", "defensive_contribution": 4}, "explain": []},
            {"id": 6, "stats": {"minutes": 90, "starts": 1, "goals_scored": 1, "assists": 0, "clean_sheets": 0, "goals_conceded": 2, "saves": 0, "bonus": 1, "yellow_cards": 0, "red_cards": 0, "total_points": 7, "expected_goals": "0.50", "expected_assists": "0.18", "defensive_contribution": 2}, "explain": []},
        ]}
    return fplmodel.prepare(boot, fixtures, live)


class FwdAssistMultTest(unittest.TestCase):
    def test_invalid_values_raise(self):
        ctx = _make_ctx()
        for bad in (True, False, -0.1, float("nan"), float("inf"), "1.8", None):
            with self.assertRaises(ValueError, msg=f"expected ValueError for {bad!r}"):
                fplmodel.project(ctx, 5, horizon=1, params={"fwd_assist_mult": bad, "xmins": False})

    def test_non_fwd_outputs_identical_across_all_three_sites(self):
        ctx = _make_ctx()
        base = fplmodel.project(ctx, 5, horizon=1, params={"fwd_assist_mult": 1.2, "xmins": False, "fx_out": True, "sim": 200})["players"]
        cand = fplmodel.project(ctx, 5, horizon=1, params={"fwd_assist_mult": 1.8, "xmins": False, "fx_out": True, "sim": 200})["players"]
        for pid in (1, 2, 3, 5):  # GKP, DEF, MID
            self.assertEqual(base[pid], cand[pid], f"non-FWD player {pid} changed")
        for pid in (4, 6):  # FWD
            # 1. detail["assists"] scales by 1.8 / 1.2 = 1.5
            self.assertAlmostEqual(cand[pid]["detail"][5]["assists"], base[pid]["detail"][5]["assists"] * 1.5, places=10)
            # 2. fx_out a90 arg (index 7) scales by 1.5
            self.assertAlmostEqual(cand[pid]["fx"][5][0]["args"][7], base[pid]["fx"][5][0]["args"][7] * 1.5, places=10)
            # 3. xp shifts by cal_slope * delta_assists
            da = cand[pid]["detail"][5]["assists"] - base[pid]["detail"][5]["assists"]
            self.assertAlmostEqual(cand[pid]["xp"][5], base[pid]["xp"][5] + fplmodel.DEFAULTS["cal_slope"] * da, places=10)


if __name__ == "__main__":
    unittest.main()
