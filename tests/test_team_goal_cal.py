"""FL-238 unit tests: zero lookahead in mu_f extraction, DGW per-fixture counting, and own-goal exclusion."""
import copy
import unittest

import fplmodel
from tools import team_goal_cal as tgc


def _synthetic_ctx(dgw=False):
    boot = {
        "elements": [
            {"id": 1, "element_type": 3, "team": 1, "web_name": "M1", "now_cost": 80, "status": "a", "news": ""},
            {"id": 2, "element_type": 3, "team": 2, "web_name": "M2", "now_cost": 70, "status": "a", "news": ""},
        ],
        "teams": [
            {"id": 1, "name": "Team A", "short_name": "AAA",
             "strength_attack_home": 1300, "strength_attack_away": 1250,
             "strength_defence_home": 1200, "strength_defence_away": 1150},
            {"id": 2, "name": "Team B", "short_name": "BBB",
             "strength_attack_home": 1000, "strength_attack_away": 950,
             "strength_defence_home": 1000, "strength_defence_away": 950},
        ],
        "events": [{"id": g, "deadline_time": f"2025-08-{g:02d}T10:00:00Z", "finished": g <= 5} for g in range(1, 7)],
        "game_config": {"scoring": {"goals_scored": {"GKP": 10, "DEF": 6, "MID": 5, "FWD": 4}, "assists": 3,
                                    "clean_sheets": {"GKP": 4, "DEF": 4, "MID": 1, "FWD": 0}, "saves": 1,
                                    "goals_conceded": {"GKP": -1, "DEF": -1, "MID": 0, "FWD": 0},
                                    "yellow_cards": -1, "red_cards": -3, "penalties_missed": -2, "own_goals": -2,
                                    "short_play": 1, "long_play": 2, "clearances_blocks_interceptions": 0,
                                    "defensive_contribution": {"GKP": 0, "DEF": 2, "MID": 2, "FWD": 2}}},
    }
    fixtures = []
    live = {}
    fid = 1
    for g in range(1, 6):
        fixtures.append({
            "id": fid, "event": g, "team_h": 1, "team_a": 2,
            "team_h_difficulty": 2, "team_a_difficulty": 4,
            "finished": True, "team_h_score": 2, "team_a_score": 1,
            "stats": [{"identifier": "own_goals", "a": [{"value": 1, "element": 2}], "h": []}] if g == 4 else [],
        })
        fid += 1
        if dgw and g == 4:
            fixtures.append({
                "id": fid, "event": g, "team_h": 2, "team_a": 1,
                "team_h_difficulty": 4, "team_a_difficulty": 2,
                "finished": True, "team_h_score": 0, "team_a_score": 3,
                "stats": [],
            })
            fid += 1
        live[g] = {
            "elements": [
                {"id": pid, "stats": {"minutes": 90, "goals_scored": 1, "assists": 0, "clean_sheets": 0,
                                      "goals_conceded": 1, "saves": 0, "bonus": 0, "expected_goals": "0.8",
                                      "expected_assists": "0.2", "expected_goals_conceded": "1.0", "starts": 1,
                                      "defensive_contribution": 4, "total_points": 7, "yellow_cards": 0,
                                      "red_cards": 0, "penalties_missed": 0, "own_goals": 0},
                 "explain": [{"fixture": g, "stats": [{"identifier": "minutes", "points": 2, "value": 90}]}]}
                for pid in (1, 2)
            ]
        }
    return fplmodel.prepare(boot, fixtures, live)


class TestTeamGoalCal(unittest.TestCase):
    def test_no_lookahead_in_mu_f_and_att(self):
        base = _synthetic_ctx()
        mut = copy.deepcopy(base)
        for f in mut["fixtures"]:
            if f["event"] >= 4:
                f["team_h_score"] = 9
                f["team_a_score"] = 0
        for pid in mut["pstats"]:
            for g in (4, 5):
                mut["pstats"][pid][g]["expected_goals"] = "9.9"
        r1, _ = tgc.extract_team_fixtures(base, [4], {})
        r2, _ = tgc.extract_team_fixtures(mut, [4], {})
        self.assertEqual(len(r1), 2)
        for a, b in zip(r1, r2):
            self.assertAlmostEqual(a["mu_f"], b["mu_f"], places=12)
            self.assertAlmostEqual(a["att"], b["att"], places=12)

    def test_dgw_counts_each_team_once_per_fixture(self):
        ctx = _synthetic_ctx(dgw=True)
        og = tgc.own_goals_by_fixture_live(ctx["fixtures"])
        rows, _ = tgc.extract_team_fixtures(ctx, [4], og)
        # 2 fixtures in GW4 -> 4 team-fixture rows (2 for team 1, 2 for team 2)
        self.assertEqual(len(rows), 4)
        self.assertEqual(sum(1 for r in rows if r["team"] == 1), 2)
        self.assertEqual(sum(1 for r in rows if r["team"] == 2), 2)

    def test_own_goals_excluded_from_benefiting_side(self):
        ctx = _synthetic_ctx(dgw=False)
        og = tgc.own_goals_by_fixture_live(ctx["fixtures"])
        rows, _ = tgc.extract_team_fixtures(ctx, [4], og)
        home_row = next(r for r in rows if r["home"])
        away_row = next(r for r in rows if not r["home"])
        # GW4 had away player OG = 1, so home raw_goals=2 -> actual non-OG=1; away raw_goals=1 -> actual=1
        self.assertEqual(home_row["raw_goals"], 2)
        self.assertEqual(home_row["og"], 1)
        self.assertEqual(home_row["actual"], 1)
        self.assertEqual(away_row["og"], 0)
        self.assertEqual(away_row["actual"], 1)


if __name__ == "__main__":
    unittest.main()
