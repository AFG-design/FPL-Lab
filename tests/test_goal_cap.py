"""Unit tests for FL-246: downward-only team goal cap (goal_cap)."""
import unittest
from collections import defaultdict

import fplmodel as M


def _make_ctx(double_gw=False):
    scoring = {
        "short_play": 1, "long_play": 2,
        "goals_scored": {"GKP": 10, "DEF": 6, "MID": 5, "FWD": 4},
        "assists": 3,
        "clean_sheets": {"GKP": 4, "DEF": 4, "MID": 1, "FWD": 0},
        "goals_conceded": {"GKP": -1, "DEF": -1, "MID": 0, "FWD": 0},
        "saves": 1,
        "defensive_contribution": {"GKP": 0, "DEF": 2, "MID": 2, "FWD": 2},
    }
    teams = [
        {"id": 1, "short_name": "OVR", "name": "Overshoot FC"},
        {"id": 2, "short_name": "UND", "name": "Undershoot FC"},
    ]
    elements = [
        # Team 1: 4 high-xG attackers so sum(eg) > mu_f
        {"id": 1, "team": 1, "element_type": 4, "now_cost": 80, "status": "a", "yellow_cards": 0, "news": "", "chance_of_playing_next_round": 100},
        {"id": 2, "team": 1, "element_type": 3, "now_cost": 75, "status": "a", "yellow_cards": 0, "news": "", "chance_of_playing_next_round": 100},
        {"id": 3, "team": 1, "element_type": 3, "now_cost": 70, "status": "a", "yellow_cards": 0, "news": "", "chance_of_playing_next_round": 100},
        {"id": 4, "team": 1, "element_type": 2, "now_cost": 50, "status": "a", "yellow_cards": 0, "news": "", "chance_of_playing_next_round": 100},
        # Team 2: 2 low-xG players so sum(eg) < mu_f
        {"id": 5, "team": 2, "element_type": 4, "now_cost": 55, "status": "a", "yellow_cards": 0, "news": "", "chance_of_playing_next_round": 100},
        {"id": 6, "team": 2, "element_type": 1, "now_cost": 45, "status": "a", "yellow_cards": 0, "news": "", "chance_of_playing_next_round": 100},
    ]
    boot = {"teams": teams, "elements": elements, "game_config": {"scoring": scoring}}
    fixtures = []
    live = {}
    for g in range(1, 5):
        fixtures.append({
            "id": g, "event": g, "finished": True,
            "team_h": 1 if g % 2 else 2, "team_a": 2 if g % 2 else 1,
            "team_h_score": 1, "team_a_score": 1,
            "team_h_difficulty": 3, "team_a_difficulty": 3,
            "kickoff_time": f"2026-09-{g:02d}T14:00:00Z",
        })
        els = []
        for el in elements:
            pid = el["id"]
            xg = "0.85" if pid in (1, 2, 3) else ("0.25" if pid == 4 else ("0.15" if pid == 5 else "0.00"))
            els.append({
                "id": pid,
                "explain": [],
                "stats": {
                    "minutes": 90, "starts": 1, "expected_goals": xg, "expected_assists": "0.10",
                    "bonus": 1, "saves": 3 if pid == 6 else 0, "yellow_cards": 0,
                    "defensive_contribution": 10 if pid == 4 else 2,
                    "goals_scored": 0, "assists": 0, "clean_sheets": 0, "goals_conceded": 1, "total_points": 2,
                },
            })
        live[g] = {"elements": els}
    fixtures.append({
        "id": 10, "event": 5, "finished": False,
        "team_h": 1, "team_a": 2, "team_h_score": None, "team_a_score": None,
        "team_h_difficulty": 3, "team_a_difficulty": 3, "kickoff_time": "2026-10-01T14:00:00Z",
    })
    if double_gw:
        fixtures.append({
            "id": 11, "event": 5, "finished": False,
            "team_h": 2, "team_a": 1, "team_h_score": None, "team_a_score": None,
            "team_h_difficulty": 3, "team_a_difficulty": 3, "kickoff_time": "2026-10-04T14:00:00Z",
        })
    return M.prepare(boot, fixtures, live, priors={})


class TestGoalCap(unittest.TestCase):
    def test_default_is_none_and_validation(self):
        self.assertIsNone(M.DEFAULTS["goal_cap"])
        ctx = _make_ctx()
        for bad in (True, False, 0, 0.0, -0.5, float("nan"), float("inf"), "1.0"):
            with self.assertRaises(ValueError, msg=f"Should reject {bad!r}"):
                M.project(ctx, 5, horizon=1, params={"goal_cap": bad, "xmins": False})

    def test_downward_only_cap_and_no_scale_up(self):
        ctx = _make_ctx()
        base = M.project(ctx, 5, horizon=1, params={"goal_cap": None, "xmins": False, "fx_out": True})
        capped = M.project(ctx, 5, horizon=1, params={"goal_cap": 1.0, "xmins": False, "fx_out": True})
        scoring = ctx["scoring"]

        by_team_base, by_team_cap = defaultdict(float), defaultdict(float)
        for pid, el in ctx["elements"].items():
            t = el["team"]
            gpts = scoring["goals_scored"][M.POS[el["element_type"]]]
            by_team_base[t] += base["players"][pid]["detail"][5]["goals"] / gpts
            by_team_cap[t] += capped["players"][pid]["detail"][5]["goals"] / gpts

        mu1 = base["upcoming"][1][5][0][2]
        mu2 = base["upcoming"][2][5][0][2]
        self.assertGreater(by_team_base[1], mu1)
        self.assertAlmostEqual(by_team_cap[1], mu1, places=6)
        self.assertLess(by_team_base[2], mu2)
        self.assertAlmostEqual(by_team_cap[2], by_team_base[2], places=12)

        for pid in base["players"]:
            db, dc = base["players"][pid]["detail"][5], capped["players"][pid]["detail"][5]
            self.assertLessEqual(dc["goals"], db["goals"] + 1e-12)
            for k in ("mins", "assists", "cs", "gc", "dc", "bonus", "cards"):
                self.assertEqual(dc.get(k, 0.0), db.get(k, 0.0))

    def test_double_gw_and_sim(self):
        ctx = _make_ctx(double_gw=True)
        base = M.project(ctx, 5, horizon=1, params={"goal_cap": None, "xmins": False, "sim": 50})
        capped = M.project(ctx, 5, horizon=1, params={"goal_cap": 1.0, "xmins": False, "sim": 50})
        scoring = ctx["scoring"]
        mu_sum = sum(fx[2] for fx in base["upcoming"][1][5])
        t1_cap = sum(
            capped["players"][pid]["detail"][5]["goals"] / scoring["goals_scored"][M.POS[ctx["elements"][pid]["element_type"]]]
            for pid in (1, 2, 3, 4)
        )
        self.assertAlmostEqual(t1_cap, mu_sum, places=6)
        self.assertIn(5, capped["players"][1]["dist"])


if __name__ == "__main__":
    unittest.main()
