import unittest
import fplmodel


def _make_ctx(future_xg="0.00"):
    boot = {
        "teams": [
            {"id": 1, "short_name": "AAA", "name": "Team A"},
            {"id": 2, "short_name": "BBB", "name": "Team B"},
        ],
        "elements": [
            {"id": 1, "web_name": "FocalStriker", "element_type": 4, "team": 1, "now_cost": 120,
             "status": "a", "yellow_cards": 0, "chance_of_playing_next_round": None, "news": "", "penalties_order": 1},
            {"id": 2, "web_name": "SupportMid", "element_type": 3, "team": 1, "now_cost": 65,
             "status": "a", "yellow_cards": 0, "chance_of_playing_next_round": None, "news": "", "penalties_order": None},
            {"id": 3, "web_name": "NewSigning", "element_type": 4, "team": 2, "now_cost": 70,
             "status": "a", "yellow_cards": 0, "chance_of_playing_next_round": None, "news": "", "penalties_order": None},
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
            "finished": g < 5, "team_h_score": 4 if g < 5 else None, "team_a_score": 1 if g < 5 else None,
            "team_h_difficulty": 3, "team_a_difficulty": 3,
            "kickoff_time": f"2026-09-{g:02d}T15:00:00Z",
        })
    live = {}
    for g in range(1, 6):
        # GW1-4: pid 1 takes 90% of Team A's xG (0.45 / 0.50); pid 2 takes 0.05; pid 3 has only a tx<=0.05 week.
        xg1 = future_xg if g == 5 else "0.45"
        xg2 = "0.05"
        xg3 = "0.02" if g == 4 else "0.00"
        m3 = 90 if g == 4 else 0
        live[g] = {"elements": [
            {"id": 1, "explain": [], "stats": {
                "minutes": 90, "starts": 1, "total_points": 9,
                "goals_scored": 1, "assists": 0, "clean_sheets": 0, "goals_conceded": 1,
                "saves": 0, "bonus": 2, "yellow_cards": 0, "red_cards": 0,
                "expected_goals": xg1, "expected_assists": "0.10", "defensive_contribution": 2,
            }},
            {"id": 2, "explain": [], "stats": {
                "minutes": 90, "starts": 1, "total_points": 4,
                "goals_scored": 0, "assists": 1, "clean_sheets": 0, "goals_conceded": 1,
                "saves": 0, "bonus": 0, "yellow_cards": 0, "red_cards": 0,
                "expected_goals": xg2, "expected_assists": "0.25", "defensive_contribution": 6,
            }},
            {"id": 3, "explain": [], "stats": {
                "minutes": m3, "starts": 1 if m3 else 0, "total_points": 2 if m3 else 0,
                "goals_scored": 0, "assists": 0, "clean_sheets": 0, "goals_conceded": 2 if m3 else 0,
                "saves": 0, "bonus": 0, "yellow_cards": 0, "red_cards": 0,
                "expected_goals": xg3, "expected_assists": "0.00", "defensive_contribution": 1,
            }},
        ]}
    return fplmodel.prepare(boot, fixtures, live, None, None)


class TestGoalShare(unittest.TestCase):
    def test_validation(self):
        ctx = _make_ctx()
        for bad in (True, False, -0.01, 1.01, float("nan"), float("inf"), float("-inf"), None, "0.25"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    fplmodel.project(ctx, 5, horizon=2, params={"goal_share_w": bad})

    def test_lifts_only_goals_and_syncs_fx_out(self):
        ctx = _make_ctx()
        base = fplmodel.project(ctx, 5, horizon=2, params={"goal_share_w": 0.0, "fx_out": True})
        cand = fplmodel.project(ctx, 5, horizon=2, params={"goal_share_w": 0.25, "fx_out": True})

        # Focal striker (pid=1) has high share of team xG in a high-mu_f fixture: goals & fx_out g90 lift,
        # while all non-goal scoring parts remain identical.
        for g in (5, 6):
            bd = base["players"][1]["detail"][g]
            cd = cand["players"][1]["detail"][g]
            self.assertGreater(cd["goals"], bd["goals"])
            for k in bd:
                if k != "goals":
                    self.assertEqual(cd[k], bd[k], f"part {k} changed in GW{g}")
            b_g90 = base["players"][1]["fx"][g][0]["args"][6]
            c_g90 = cand["players"][1]["fx"][g][0]["args"][6]
            self.assertGreater(c_g90, b_g90)
            self.assertAlmostEqual(cd["goals"] / bd["goals"], c_g90 / b_g90, places=6)

        # NewSigning (pid=3, only a tx <= 0.05 week): finite, positive, no zero-division
        self.assertGreater(cand["players"][3]["detail"][5]["goals"], 0.0)
        self.assertFalse(cand["players"][3]["xp"][5] != cand["players"][3]["xp"][5])

    def test_causal_ignores_future_gws(self):
        ctx_a = _make_ctx(future_xg="0.00")
        ctx_b = _make_ctx(future_xg="4.50")
        pa = fplmodel.project(ctx_a, 5, horizon=2, params={"goal_share_w": 0.25})["players"]
        pb = fplmodel.project(ctx_b, 5, horizon=2, params={"goal_share_w": 0.25})["players"]
        for pid in (1, 2, 3):
            self.assertEqual(pa[pid]["xp"], pb[pid]["xp"])
            self.assertEqual(pa[pid]["detail"], pb[pid]["detail"])

    def test_sim_uses_blended_g90(self):
        ctx = _make_ctx()
        # Use w=1.0 and sim=2000 so the g90_eff lift (+17%) clears uncoupled Poisson RNG noise
        # (rng.poisson consumes a variable draw count per sample, so small deltas at sim=500 are noisy).
        b_sim = fplmodel.project(ctx, 5, horizon=1, params={"goal_share_w": 0.0, "sim": 2000, "sim_match": False})
        c_sim = fplmodel.project(ctx, 5, horizon=1, params={"goal_share_w": 1.0, "sim": 2000, "sim_match": False})
        # Focal striker sim haul chance (p10+) and spread rise with higher blended g90_eff
        self.assertGreater(c_sim["players"][1]["dist"][5]["p10"], b_sim["players"][1]["dist"][5]["p10"])
        self.assertGreater(c_sim["players"][1]["dist"][5]["sd"], b_sim["players"][1]["dist"][5]["sd"])


if __name__ == "__main__":
    unittest.main()
