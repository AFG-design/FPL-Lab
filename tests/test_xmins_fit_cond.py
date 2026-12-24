import unittest
import fplmodel


def _make_ctx(status_log=None):
    boot = {
        "teams": [
            {"id": 1, "short_name": "AAA", "name": "Team A"},
            {"id": 2, "short_name": "BBB", "name": "Team B"},
        ],
        "elements": [
            {"id": 1, "web_name": "FitStarter", "element_type": 3, "team": 1, "now_cost": 80,
             "status": "a", "yellow_cards": 0, "chance_of_playing_next_round": None, "news": "", "penalties_order": None},
            {"id": 2, "web_name": "Doubtful", "element_type": 3, "team": 1, "now_cost": 80,
             "status": "d", "yellow_cards": 0, "chance_of_playing_next_round": 75, "news": "Knock - 75% chance", "penalties_order": None},
            {"id": 3, "web_name": "MissingFromLog", "element_type": 3, "team": 2, "now_cost": 65,
             "status": "a", "yellow_cards": 0, "chance_of_playing_next_round": 100, "news": "", "penalties_order": None},
        ],
        "game_config": {"scoring": {
            "short_play": 1, "long_play": 2, "assists": 3, "saves": 1,
            "goals_scored": {"GKP": 10, "DEF": 6, "MID": 5, "FWD": 4},
            "clean_sheets": {"GKP": 4, "DEF": 4, "MID": 1, "FWD": 0},
            "goals_conceded": {"GKP": -1, "DEF": -1, "MID": 0, "FWD": 0},
            "defensive_contribution": {"GKP": 0, "DEF": 2, "MID": 2, "FWD": 2},
        }},
    }
    fixtures = []
    for g in range(1, 8):
        fixtures.append({
            "id": g, "event": g, "team_h": 1, "team_a": 2,
            "finished": g < 5, "team_h_score": 1 if g < 5 else None, "team_a_score": 1 if g < 5 else None,
            "team_h_difficulty": 3, "team_a_difficulty": 3,
            "kickoff_time": f"2026-09-{g:02d}T15:00:00Z",
        })
    live = {}
    for g in range(1, 5):
        live[g] = {"elements": [
            {"id": pid, "explain": [], "stats": {
                "minutes": 90, "starts": 1, "total_points": 5,
                "goals_scored": 0, "assists": 0, "clean_sheets": 0, "goals_conceded": 1,
                "saves": 0, "bonus": 0, "yellow_cards": 0, "red_cards": 0,
                "expected_goals": "0.25", "expected_assists": "0.15", "defensive_contribution": 5,
            }} for pid in (1, 2, 3)
        ]}
    return fplmodel.prepare(boot, fixtures, live, None, None, status_log=status_log)


class TestXminsFitCond(unittest.TestCase):
    def test_validation(self):
        ctx = _make_ctx()
        for bad in (True, False, 0, 0.5, -0.5, 1.01, float("nan"), float("inf"), None, "0.96"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    fplmodel.project(ctx, 5, horizon=2, params={"xmins_fit_div": bad})

    def test_live_unflagged_k0_only_and_flagged_untouched(self):
        ctx = _make_ctx()
        base = fplmodel.project(ctx, 5, horizon=2, params={"use_flags": True, "xmins_fit_div": 1.0})["players"]
        cand = fplmodel.project(ctx, 5, horizon=2, params={"use_flags": True, "xmins_fit_div": 0.96})["players"]

        # Unflagged starter (pid=1): k==0 (GW5) lifted, k==1 (GW6) untouched
        expected_ps = min(0.98, base[1]["start_next"] / 0.96)
        self.assertAlmostEqual(cand[1]["start_next"], expected_ps, places=10)
        self.assertLessEqual(cand[1]["start_next"] + cand[1]["sub_next"], 1.0 + 1e-12)
        self.assertGreater(cand[1]["xp"][5], base[1]["xp"][5])
        self.assertEqual(cand[1]["xp"][6], base[1]["xp"][6])

        # Doubtful player (pid=2, av=0.75): obeys exact Bayes P(start) = av * P(start | fit) on GW5, GW6 untouched
        self.assertAlmostEqual(cand[2]["start_next"], 0.75 * expected_ps, places=10)
        self.assertEqual(cand[2]["xp"][6], base[2]["xp"][6])

    def test_backtest_requires_status_snapshot(self):
        # Without status_log (archive behaviour): no silent default, identical to 1.0
        ctx_no_log = _make_ctx(status_log=None)
        b0 = fplmodel.project(ctx_no_log, 5, horizon=2, params={"use_flags": False, "xmins_fit_div": 1.0})["players"]
        c0 = fplmodel.project(ctx_no_log, 5, horizon=2, params={"use_flags": False, "xmins_fit_div": 0.96})["players"]
        for pid in (1, 2, 3):
            self.assertEqual(c0[pid]["xp"], b0[pid]["xp"])
            self.assertEqual(c0[pid]["start_next"], b0[pid]["start_next"])

        # With sparse status_log for GW5 (pid 2 ruled out 'i', pid 1 & 3 unflagged)
        slog = {"gws": {"5": {"2": ["i", 0]}}}
        ctx_log = _make_ctx(status_log=slog)
        b1 = fplmodel.project(ctx_log, 5, horizon=2, params={"use_flags": False, "xmins_fit_div": 1.0})["players"]
        c1 = fplmodel.project(ctx_log, 5, horizon=2, params={"use_flags": False, "xmins_fit_div": 0.96})["players"]

        # pid 1 & 3 (unflagged in GW5 snapshot): lifted on GW5 only, GW6 untouched
        for pid in (1, 3):
            self.assertAlmostEqual(c1[pid]["start_next"], min(0.98, b1[pid]["start_next"] / 0.96), places=10)
            self.assertEqual(c1[pid]["xp"][6], b1[pid]["xp"][6])
        # pid 2 (ruled out in GW5 snapshot): still 0 on GW5 and untouched on GW6
        self.assertEqual(c1[2]["xp"][5], 0.0)
        self.assertEqual(c1[2]["xp"][6], b1[2]["xp"][6])

        # For GW6 (no snapshot in status_log): untouched (no silent default)
        b6 = fplmodel.project(ctx_log, 6, horizon=1, params={"use_flags": False, "xmins_fit_div": 1.0})["players"]
        c6 = fplmodel.project(ctx_log, 6, horizon=1, params={"use_flags": False, "xmins_fit_div": 0.96})["players"]
        for pid in (1, 2, 3):
            self.assertEqual(c6[pid]["xp"], b6[pid]["xp"])


if __name__ == "__main__":
    unittest.main()
