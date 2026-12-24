"""FL-217 unit tests: weighted fixture scenarios validation, two-stage MILP (shared transfers,
per-scenario XI/captain), strategy_plans compliance, and fplmodel projection integration.
"""
import unittest

import fplmodel
import optimise
import scenarios as sc_mod


def _base_squad():
    """Minimal valid 15-man squad (2 GKP, 5 DEF, 5 MID, 3 FWD) + 3 transfer targets."""
    # (id, pos, team, price, base_xp)
    spec = [
        (1, "GKP", 1, 5.0, 4.0), (2, "GKP", 2, 4.5, 3.5),
        (3, "DEF", 1, 5.5, 4.5), (4, "DEF", 2, 5.0, 4.0), (5, "DEF", 3, 5.0, 4.0),
        (6, "DEF", 4, 4.5, 3.5), (7, "DEF", 5, 4.5, 3.0),
        (8, "MID", 1, 9.0, 6.0), (9, "MID", 2, 8.0, 5.5), (10, "MID", 3, 7.0, 5.0),
        (11, "MID", 4, 6.5, 4.5), (12, "MID", 5, 5.5, 3.5),
        (13, "FWD", 6, 9.0, 6.0), (14, "FWD", 7, 7.5, 5.0), (15, "FWD", 8, 6.0, 4.0),
        # Transfer targets
        (16, "MID", 9, 9.0, 6.0),   # Team 9 star (doubles in one scenario)
        (17, "MID", 10, 9.0, 6.0),  # Team 10 star (steady single)
        (18, "FWD", 11, 9.0, 6.0),  # Team 11 star
    ]
    players = {}
    for pid, pos, team, price, x in spec:
        players[pid] = {
            "pos": pos, "team": team, "price": price, "ok": True,
            "xp": {33: x, 34: x},
            "p10": {33: 0.15, 34: 0.15},
            "nailed": 95,
        }
    squad = list(range(1, 16))
    sell = {pid: players[pid]["price"] for pid in squad}
    return players, squad, sell


class TestScenarioValidation(unittest.TestCase):
    def test_validate_scenarios_rejects_bad_inputs(self):
        fixtures = [
            {"id": 100, "event": 34, "team_h": 1, "team_a": 2, "finished": False},
            {"id": 101, "event": 1, "team_h": 1, "team_a": 2, "finished": True},
        ]
        # Empty / wrong type
        for bad in ([], None, "x", [123]):
            with self.assertRaises(ValueError):
                sc_mod.validate_scenarios(bad, fixtures)
        # Probs not summing to 1.0 (no silent renormalisation)
        with self.assertRaises(ValueError):
            sc_mod.validate_scenarios([
                {"name": "A", "prob": 0.6, "moves": []},
                {"name": "B", "prob": 0.3, "moves": []},
            ], fixtures)
        # Non-positive / bool / NaN prob
        for bad_p in (0.0, -0.2, 1.2, True, float("nan")):
            with self.assertRaises(ValueError):
                sc_mod.validate_scenarios([{"name": "A", "prob": bad_p, "moves": []}], fixtures)
        # Duplicate names
        with self.assertRaises(ValueError):
            sc_mod.validate_scenarios([
                {"name": "A", "prob": 0.5, "moves": []},
                {"name": "A", "prob": 0.5, "moves": []},
            ], fixtures)
        # Unknown fixture
        with self.assertRaises(ValueError):
            sc_mod.validate_scenarios([
                {"name": "A", "prob": 1.0, "moves": [{"fixture_id": 999, "to_gw": 33}]},
            ], fixtures)
        # Finished fixture cannot be rescheduled
        with self.assertRaises(ValueError):
            sc_mod.validate_scenarios([
                {"name": "A", "prob": 1.0, "moves": [{"fixture_id": 101, "to_gw": 33}]},
            ], fixtures)
        # Invalid to_gw
        for bad_gw in (0, 39, True, "33"):
            with self.assertRaises(ValueError):
                sc_mod.validate_scenarios([
                    {"name": "A", "prob": 1.0, "moves": [{"fixture_id": 100, "to_gw": bad_gw}]},
                ], fixtures)
        # Duplicate move for same fixture in one scenario
        with self.assertRaises(ValueError):
            sc_mod.validate_scenarios([
                {"name": "A", "prob": 1.0, "moves": [
                    {"fixture_id": 100, "to_gw": 33},
                    {"fixture_id": 100, "to_gw": None},
                ]},
            ], fixtures)
        # Valid spec with None (blank) and int to_gw passes
        sc_mod.validate_scenarios([
            {"name": "Move", "prob": 0.6, "moves": [{"fixture_id": 100, "to_gw": 33}]},
            {"name": "Blank", "prob": 0.4, "moves": [{"fixture_id": 100, "to_gw": None}]},
        ], fixtures)
        # Historical replay (as_of_gw=29): finished future fixture allowed; past fixture rejected
        archive_fx = [
            {"id": 100, "event": 34, "team_h": 1, "team_a": 2, "finished": True},
            {"id": 101, "event": 28, "team_h": 1, "team_a": 2, "finished": True},
        ]
        sc_mod.validate_scenarios(
            [{"name": "Move", "prob": 1.0, "moves": [{"fixture_id": 100, "to_gw": 33}]}],
            archive_fx, as_of_gw=29,
        )
        with self.assertRaises(ValueError):
            sc_mod.validate_scenarios(
                [{"name": "Past", "prob": 1.0, "moves": [{"fixture_id": 101, "to_gw": 33}]}],
                archive_fx, as_of_gw=29,
            )


class TestStochasticOptimiser(unittest.TestCase):
    def test_single_scenario_matches_plain_solve(self):
        players, squad, sell = _base_squad()
        gws = [33, 34]
        plain = optimise.solve(players, squad, sell, 1.0, 1, gws, ft_scale=None, ft_value=0)
        sc = [{"name": "Only", "prob": 1.0, "players": players}]
        stoch = optimise.solve(players, squad, sell, 1.0, 1, gws, ft_scale=None, ft_value=0, scenarios=sc)
        self.assertIsNotNone(plain)
        self.assertIsNotNone(stoch)
        self.assertAlmostEqual(stoch["xp_total"], plain["xp_total"], places=2)
        self.assertAlmostEqual(stoch["value"], plain["value"], places=2)
        self.assertEqual(len(stoch["scenarios"]), 1)
        self.assertAlmostEqual(stoch["scenarios"][0]["xp_total"], plain["xp_total"], places=2)
        for w_p, w_s in zip(plain["weeks"], stoch["weeks"]):
            self.assertEqual(w_s["in"], w_p["in"])
            self.assertEqual(w_s["out"], w_p["out"])
            self.assertEqual(w_s["captain"], w_p["captain"])

    def test_per_scenario_lineup_and_captain_beats_averaged_xp(self):
        players, squad, sell = _base_squad()
        gws = [33]
        # Scenario A (50%): pid 8 (MID, team 1) has 12.0 xP, pid 9 (MID, team 2) blanks (0.0 xP)
        # Scenario B (50%): pid 8 blanks (0.0 xP), pid 9 has 12.0 xP
        # Both are in the starting squad; other mids/bench have 3.5-5.0 xP.
        xp_a = {pid: dict(r["xp"]) for pid, r in players.items()}
        xp_b = {pid: dict(r["xp"]) for pid, r in players.items()}
        xp_a[8][33] = 12.0
        xp_a[9][33] = 0.0
        xp_b[8][33] = 0.0
        xp_b[9][33] = 12.0
        sc = [
            {"name": "Team1 plays", "prob": 0.5, "xp": xp_a},
            {"name": "Team2 plays", "prob": 0.5, "xp": xp_b},
        ]
        # No transfers (freeze_after=0) so we directly test lineup & captain adaptability
        res = optimise.solve(players, squad, sell, 0.0, 1, gws, week1_moves=0, freeze_after=0,
                             ft_scale=None, ft_value=0, scenarios=sc)
        self.assertIsNotNone(res)
        w0_sc = res["weeks"][0]["scenarios"]
        self.assertEqual(len(w0_sc), 2)
        # Scenario A starts & captains 8, benches 9
        self.assertEqual(w0_sc[0]["captain"], 8)
        self.assertIn(8, w0_sc[0]["xi"])
        self.assertIn(9, w0_sc[0]["bench"])
        # Scenario B starts & captains 9, benches 8
        self.assertEqual(w0_sc[1]["captain"], 9)
        self.assertIn(9, w0_sc[1]["xi"])
        self.assertIn(8, w0_sc[1]["bench"])

        # Compare against single-lineup averaged-xP solution (cannot adapt XI/captain per scenario)
        avg_players = sc_mod.average_scenario_players(players, sc, gws)
        avg_res = optimise.solve(avg_players, squad, sell, 0.0, 1, gws, week1_moves=0, freeze_after=0,
                                 ft_scale=None, ft_value=0)
        # Two-stage expected points must strictly beat single-lineup averaged-xP
        self.assertGreater(res["xp_total"], avg_res["xp_total"] + 5.0)
        # Expected total equals probability-weighted average of per-scenario totals
        expected = 0.5 * res["scenarios"][0]["xp_total"] + 0.5 * res["scenarios"][1]["xp_total"]
        self.assertAlmostEqual(res["xp_total"], expected, places=2)

    def test_strategy_plans_with_scenarios_respects_hit_rules(self):
        players, squad, sell = _base_squad()
        gws = [33, 34]
        xp_a = {pid: dict(r["xp"]) for pid, r in players.items()}
        xp_b = {pid: dict(r["xp"]) for pid, r in players.items()}
        # Target 16 doubles in GW33 under Scenario A (60%), singles under B (40%)
        xp_a[16][33] = 14.0
        xp_b[16][33] = 6.0
        sc = [
            {"name": "DGW33", "prob": 0.6, "xp": xp_a},
            {"name": "SGW33", "prob": 0.4, "xp": xp_b},
        ]
        eo = {pid: 0.3 for pid in players}
        plans, _ = optimise.strategy_plans(players, squad, sell, 1.0, 1, gws,
                                           [("roll", 0), ("one", 1), ("two", 2)], eo=eo, scenarios=sc)
        self.assertIn("roll", plans)
        self.assertIn("one", plans)
        # Balanced and Play safe never take a hit
        for k, pl in plans.items():
            if not k.startswith("chase_"):
                self.assertEqual(sum(w["hits"] for w in pl["weeks"]), 0, f"{k} took a hit")
            self.assertIn("scenarios", pl)
            self.assertEqual(len(pl["scenarios"]), 2)


class TestProjectScenarios(unittest.TestCase):
    def test_project_scenarios_creates_blank_and_double(self):
        boot = {
            "teams": [
                {"id": 1, "short_name": "AAA", "name": "Team A"},
                {"id": 2, "short_name": "BBB", "name": "Team B"},
                {"id": 3, "short_name": "CCC", "name": "Team C"},
                {"id": 4, "short_name": "DDD", "name": "Team D"},
            ],
            "elements": [
                {"id": 1, "web_name": "StarA", "element_type": 4, "team": 1, "now_cost": 100,
                 "status": "a", "yellow_cards": 0, "chance_of_playing_next_round": None, "news": ""},
                {"id": 2, "web_name": "StarC", "element_type": 4, "team": 3, "now_cost": 100,
                 "status": "a", "yellow_cards": 0, "chance_of_playing_next_round": None, "news": ""},
            ],
            "game_config": {"scoring": {
                "short_play": 1, "long_play": 2, "assists": 3, "saves": 1,
                "goals_scored": {"GKP": 10, "DEF": 6, "MID": 5, "FWD": 4},
                "clean_sheets": {"GKP": 4, "DEF": 4, "MID": 1, "FWD": 0},
                "goals_conceded": {"GKP": -1, "DEF": -1, "MID": 0, "FWD": 0},
                "defensive_contribution": {"GKP": 0, "DEF": 2, "MID": 2, "FWD": 2},
            }},
        }
        fixtures = [
            {"id": 1, "event": 1, "team_h": 1, "team_a": 2, "finished": True, "team_h_score": 2, "team_a_score": 1,
             "team_h_difficulty": 3, "team_a_difficulty": 3, "kickoff_time": "2026-08-15T15:00:00Z"},
            {"id": 2, "event": 1, "team_h": 3, "team_a": 4, "finished": True, "team_h_score": 1, "team_a_score": 1,
             "team_h_difficulty": 3, "team_a_difficulty": 3, "kickoff_time": "2026-08-15T15:00:00Z"},
            # Upcoming GW2 and GW3
            {"id": 3, "event": 2, "team_h": 1, "team_a": 3, "finished": False, "team_h_score": None, "team_a_score": None,
             "team_h_difficulty": 3, "team_a_difficulty": 3, "kickoff_time": "2026-08-22T15:00:00Z"},
            {"id": 4, "event": 2, "team_h": 2, "team_a": 4, "finished": False, "team_h_score": None, "team_a_score": None,
             "team_h_difficulty": 3, "team_a_difficulty": 3, "kickoff_time": "2026-08-22T15:00:00Z"},
            {"id": 5, "event": 3, "team_h": 1, "team_a": 4, "finished": False, "team_h_score": None, "team_a_score": None,
             "team_h_difficulty": 3, "team_a_difficulty": 3, "kickoff_time": "2026-08-29T15:00:00Z"},
            {"id": 6, "event": 3, "team_h": 3, "team_a": 2, "finished": False, "team_h_score": None, "team_a_score": None,
             "team_h_difficulty": 3, "team_a_difficulty": 3, "kickoff_time": "2026-08-29T15:00:00Z"},
        ]
        live = {1: {"elements": [
            {"id": 1, "explain": [], "stats": {"minutes": 90, "starts": 1, "total_points": 8, "goals_scored": 1,
             "assists": 0, "clean_sheets": 0, "goals_conceded": 1, "saves": 0, "bonus": 2, "yellow_cards": 0,
             "red_cards": 0, "expected_goals": "0.60", "expected_assists": "0.10", "defensive_contribution": 2}},
            {"id": 2, "explain": [], "stats": {"minutes": 90, "starts": 1, "total_points": 6, "goals_scored": 1,
             "assists": 0, "clean_sheets": 0, "goals_conceded": 1, "saves": 0, "bonus": 0, "yellow_cards": 0,
             "red_cards": 0, "expected_goals": "0.50", "expected_assists": "0.10", "defensive_contribution": 2}},
        ]}}
        ctx = fplmodel.prepare(boot, fixtures, live)
        specs = [
            {"name": "Move fx3 GW2->GW3", "prob": 0.6, "moves": [{"fixture_id": 3, "to_gw": 3}]},
            {"name": "Keep original", "prob": 0.4, "moves": []},
        ]
        out = sc_mod.project_scenarios(ctx, 2, 2, specs, params={"sim": 0})
        self.assertEqual(len(out), 2)
        # Under Move: pid 1 (team 1) blanks in GW2 (0.0 xP) and doubles in GW3 (> 1.5x single GW3)
        self.assertEqual(out[0]["xp"][1][2], 0.0)
        self.assertGreater(out[0]["xp"][1][3], 1.5 * out[1]["xp"][1][3])
        # Under Keep: pid 1 plays in both GW2 and GW3
        self.assertGreater(out[1]["xp"][1][2], 0.0)


class TestValidateScenariosCheck(unittest.TestCase):
    def test_validate_catches_bad_probs_and_missing_plan_summaries(self):
        import validate
        base_d = {
            "meta": {"next_gw": 33, "built": "2026-04-01T12:00:00Z"},
            "manager": {"bank": 1.0, "free_transfers": 1},
            "squad": [{"id": i, "slot": i, "buy": 5.0, "sell": 5.0} for i in range(1, 16)],
            "players": [{"id": i, "pos": p, "team": i, "price": 5.0, "xp": {"33": 4.0}, "xp5": 20.0}
                        for i, p in enumerate(["GKP"]*2 + ["DEF"]*5 + ["MID"]*5 + ["FWD"]*3, 1)],
            "teams": {str(i): {"short": f"T{i:02d}", "name": f"Team {i}"} for i in range(1, 16)},
            "plans": {
                "roll": {
                    "weeks": [{"gw": 33, "in": [], "out": [], "xi": list(range(1, 12)), "bench": list(range(12, 16)),
                               "captain": 1, "vice": 2, "ft": 1, "hits": 0, "bank": 1.0, "xp": 48.0}],
                    "xp_total": 48.0, "ft_left": 2, "value": 51.0, "vs_none": 0.0, "vs_balanced": 0.0, "vs_roll": 0.0,
                }
            },
            "scenarios": [
                {"name": "Move", "prob": 0.6, "moves": []},
                {"name": "Stay", "prob": 0.3, "moves": []},
            ],
        }
        errs = []
        validate.check_scenarios(base_d, errs)
        self.assertTrue(any("probabilities sum to" in e for e in errs), errs)
        self.assertTrue(any("scenarios summary missing" in e for e in errs), errs)

        # Fix probs and add matching plan scenarios -> 0 errors
        base_d["scenarios"][1]["prob"] = 0.4
        base_d["plans"]["roll"]["scenarios"] = [
            {"name": "Move", "prob": 0.6, "xp_total": 50.0, "value": 53.0},
            {"name": "Stay", "prob": 0.4, "xp_total": 45.0, "value": 48.0},
        ]
        errs2 = []
        validate.check_scenarios(base_d, errs2)
        self.assertEqual(errs2, [])


if __name__ == "__main__":
    unittest.main()
