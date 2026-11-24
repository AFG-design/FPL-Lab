"""FL-238 unit tests: zero lookahead (with and without market odds), retrospective odds-timing
labels in stdout and JSON reports, DGW per-fixture counting, own-goal exclusion, unmatched archive
own-goal surfacing, and player-goal reconciliation.
"""
import contextlib
import copy
import io
import unittest

import fplmodel
from tools import team_goal_cal as tgc


def _synthetic_ctx(dgw=False, market_fx=None):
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
            "stats": (
                [
                    {"identifier": "own_goals", "a": [{"value": 1, "element": 2}], "h": []},
                    {"identifier": "goals_scored", "h": [{"value": 1, "element": 1}], "a": [{"value": 1, "element": 2}]},
                ]
                if g == 4 else
                [{"identifier": "goals_scored", "h": [{"value": 2, "element": 1}], "a": [{"value": 1, "element": 2}]}]
            ),
        })
        fid += 1
        if dgw and g == 4:
            fixtures.append({
                "id": fid, "event": g, "team_h": 2, "team_a": 1,
                "team_h_difficulty": 4, "team_a_difficulty": 2,
                "finished": True, "team_h_score": 0, "team_a_score": 3,
                "stats": [{"identifier": "goals_scored", "h": [], "a": [{"value": 3, "element": 1}]}],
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
    ctx = fplmodel.prepare(boot, fixtures, live)
    if market_fx is not None:
        ctx["market_fx"] = dict(market_fx)
    return ctx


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
        r1, m1 = tgc.extract_team_fixtures(base, [4], {})
        r2, m2 = tgc.extract_team_fixtures(mut, [4], {})
        self.assertEqual(len(r1), 2)
        self.assertEqual(m1["odds_timing"], "rating_only_pre_deadline")
        self.assertEqual(m2["odds_timing"], "rating_only_pre_deadline")
        for a, b in zip(r1, r2):
            self.assertAlmostEqual(a["mu_f"], b["mu_f"], places=12)
            self.assertAlmostEqual(a["att"], b["att"], places=12)

    def test_no_lookahead_with_market_odds_present(self):
        dw = fplmodel.DEFAULTS["direct_w"]
        base = _synthetic_ctx(market_fx={4: (2.20, 0.90), 5: (1.80, 1.10)})
        mut = copy.deepcopy(base)
        # Mutate GW4/GW5 outcomes, GW4/GW5 player stats, and future GW5 market odds
        for f in mut["fixtures"]:
            if f["event"] >= 4:
                f["team_h_score"] = 9
                f["team_a_score"] = 0
        for pid in mut["pstats"]:
            for g in (4, 5):
                mut["pstats"][pid][g]["expected_goals"] = "9.9"
        mut["market_fx"][5] = (4.50, 0.20)

        r1, m1 = tgc.extract_team_fixtures(base, [4], {}, odds_timing="unverified_retrospective")
        r2, m2 = tgc.extract_team_fixtures(mut, [4], {}, odds_timing="unverified_retrospective")
        self.assertEqual(m1["odds_used"], 2)
        self.assertEqual(m1["odds_total"], 2)
        self.assertEqual(m1["odds_timing"], "unverified_retrospective")
        self.assertIn("retrospective", m1["odds_timing_label"])
        self.assertIn("unverified", m1["odds_timing_label"])

        for a, b in zip(r1, r2):
            self.assertTrue(a["has_odds"])
            self.assertAlmostEqual(a["mu_f"], b["mu_f"], places=12)
            self.assertAlmostEqual(a["mu_rating"], b["mu_rating"], places=12)
            self.assertAlmostEqual(a["att"], b["att"], places=12)
            lf = 2.20 if a["home"] else 0.90
            self.assertAlmostEqual(a["mu_f"], (1 - dw) * a["mu_rating"] + dw * lf, places=12)

        # Confirm GW4 market_fx is actually used (changing GW4 odds changes GW4 mu_f)
        alt = copy.deepcopy(base)
        alt["market_fx"][4] = (3.00, 0.50)
        r3, _ = tgc.extract_team_fixtures(alt, [4], {}, odds_timing="unverified_retrospective")
        self.assertNotAlmostEqual(r1[0]["mu_f"], r3[0]["mu_f"], places=6)

    def test_report_formats_label_retrospective_unverified_odds_timing(self):
        ctx = _synthetic_ctx(market_fx={4: (2.20, 0.90)})
        og = tgc.own_goals_by_fixture_live(ctx["fixtures"])
        pg = tgc.player_goals_by_fixture_live(ctx["fixtures"])
        rows, meta = tgc.extract_team_fixtures(ctx, [4], og, odds_timing="unverified_retrospective")
        mismatches = tgc.reconcile_player_goals(rows, pg, strict=True)
        data = {
            "2024-25": {
                "gws": "GW4-GW4",
                "n_gws": 1,
                "total_og_excluded": sum(r["og"] for r in rows),
                "unmatched_og": [],
                "goal_sum_mismatches": mismatches,
                "meta": meta,
                "rows": rows,
            }
        }
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            tgc.print_report(data)
        txt = buf.getvalue()
        self.assertIn("retrospective estimate", txt.lower())
        self.assertIn("unverified odds timing", txt.lower())
        self.assertIn("unmatched OG=0", txt)
        self.assertIn("goal-sum mismatches=0", txt)

        slim = tgc.build_json_summary(data)
        self.assertEqual(slim["2024-25"]["meta"]["odds_timing"], "unverified_retrospective")
        self.assertIn("unverified", slim["2024-25"]["meta"]["odds_timing_label"])
        self.assertEqual(slim["2024-25"]["unmatched_og_count"], 0)
        self.assertEqual(slim["2024-25"]["goal_sum_mismatch_count"], 0)

    def test_dgw_counts_each_team_once_per_fixture(self):
        ctx = _synthetic_ctx(dgw=True)
        og = tgc.own_goals_by_fixture_live(ctx["fixtures"])
        pg = tgc.player_goals_by_fixture_live(ctx["fixtures"])
        rows, _ = tgc.extract_team_fixtures(ctx, [4], og)
        self.assertEqual(tgc.reconcile_player_goals(rows, pg, strict=True), [])
        # 2 fixtures in GW4 -> 4 team-fixture rows (2 for team 1, 2 for team 2)
        self.assertEqual(len(rows), 4)
        self.assertEqual(sum(1 for r in rows if r["team"] == 1), 2)
        self.assertEqual(sum(1 for r in rows if r["team"] == 2), 2)

    def test_own_goals_excluded_from_benefiting_side(self):
        ctx = _synthetic_ctx(dgw=False)
        og = tgc.own_goals_by_fixture_live(ctx["fixtures"])
        pg = tgc.player_goals_by_fixture_live(ctx["fixtures"])
        rows, _ = tgc.extract_team_fixtures(ctx, [4], og)
        self.assertEqual(tgc.reconcile_player_goals(rows, pg, strict=True), [])
        home_row = next(r for r in rows if r["home"])
        away_row = next(r for r in rows if not r["home"])
        # GW4 had away player OG = 1, so home raw_goals=2 -> actual non-OG=1; away raw_goals=1 -> actual=1
        self.assertEqual(home_row["raw_goals"], 2)
        self.assertEqual(home_row["og"], 1)
        self.assertEqual(home_row["actual"], 1)
        self.assertEqual(away_row["og"], 0)
        self.assertEqual(away_row["actual"], 1)

    def test_archive_unmatched_own_goals_are_surfaced_not_silently_skipped(self):
        boot = {
            "teams": [
                {"id": 1, "name": "Team A"},
                {"id": 2, "name": "Team B"},
                {"id": 3, "name": "Team C"},
            ]
        }
        fixtures = [{"id": 10, "event": 1, "team_h": 1, "team_a": 2, "finished": True, "team_h_score": 2, "team_a_score": 0}]
        bad_rows = [
            # Unknown fixture ID
            {"element": "1", "fixture": "999", "team": "Team B", "name": "P1", "own_goals": "1", "goals_scored": "0"},
            # Unknown club name (e.g. rename/typo)
            {"element": "2", "fixture": "10", "team": "Unknown FC", "name": "P2", "own_goals": "1", "goals_scored": "0"},
            # Club exists in boot but did not play in fixture 10
            {"element": "3", "fixture": "10", "team": "Team C", "name": "P3", "own_goals": "1", "goals_scored": "0"},
        ]
        with self.assertRaises(ValueError):
            tgc.own_goals_by_fixture_archive("synthetic", boot, fixtures, rows=bad_rows, strict=True)

        og, _, unmatched = tgc.own_goals_by_fixture_archive("synthetic", boot, fixtures, rows=bad_rows, strict=False)
        self.assertEqual(dict(og), {})
        self.assertEqual([u["reason"] for u in unmatched], ["unknown_fixture", "unknown_team", "team_not_in_fixture"])

    def test_archive_deduplication_and_player_goal_reconciliation(self):
        ctx = _synthetic_ctx(dgw=False)
        # Fixture 4 is GW4: Team A (h, id=1) 2 - 1 Team B (a, id=2), with 1 away OG + 1 home goal + 1 away goal.
        # Include a duplicated player-fixture row (as seen in vaastav 2025-26 merged_gw.csv).
        archive_rows = [
            {"element": "1", "fixture": "4", "team": "Team A", "name": "M1", "own_goals": "0", "goals_scored": "1"},
            {"element": "1", "fixture": "4", "team": "Team A", "name": "M1", "own_goals": "0", "goals_scored": "1"},
            {"element": "2", "fixture": "4", "team": "Team B", "name": "M2", "own_goals": "1", "goals_scored": "1"},
        ]
        og, pg, unmatched = tgc.own_goals_by_fixture_archive(
            "synthetic", ctx["boot"], ctx["fixtures"], rows=archive_rows, strict=True
        )
        self.assertEqual(unmatched, [])
        self.assertEqual(og[(4, "h")], 1)
        self.assertEqual(pg[(4, "h")], 1)
        self.assertEqual(pg[(4, "a")], 1)
        rows, _ = tgc.extract_team_fixtures(ctx, [4], og)
        self.assertEqual(tgc.reconcile_player_goals(rows, pg, strict=True), [])

        # If an own goal were missed (og_map empty), reconciliation catches actual_non_og=2 != player_goals=1
        rows_missing_og, _ = tgc.extract_team_fixtures(ctx, [4], {})
        with self.assertRaises(ValueError):
            tgc.reconcile_player_goals(rows_missing_og, pg, strict=True)
        mismatches = tgc.reconcile_player_goals(rows_missing_og, pg, strict=False)
        self.assertEqual(len(mismatches), 1)
        self.assertEqual(mismatches[0]["fixture_id"], 4)
        self.assertEqual(mismatches[0]["side"], "h")
        self.assertEqual(mismatches[0]["actual_non_og"], 2)
        self.assertEqual(mismatches[0]["player_goals"], 1)


if __name__ == "__main__":
    unittest.main()
