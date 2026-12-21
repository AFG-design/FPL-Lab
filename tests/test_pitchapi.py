"""Unit tests for pitchapi.py (FL-288): shot-row conversion, player/PPDA extraction, quota guard and main().

Synthetic payloads only: no network calls.
"""
import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch

import pitchapi as pa
import understat as us
import validate


def make_shot(sid="s_abc123", pid="p_111111", name="Bukayo Saka", tid="t_ars",
              x=94.5, y=34.0, xg=0.42, ev="Goal", sit="FromCorner", stype="LeftFoot",
              minute=32, blocked=False):
    return {
        "id": sid,
        "player": {"id": pid, "name": name},
        "team_id": tid,
        "x": x,
        "y": y,
        "expected_goals": xg,
        "event_type": ev,
        "situation": sit,
        "shot_type": stype,
        "minute": minute,
        "is_blocked": blocked,
    }


class TestPitchAPISchema(unittest.TestCase):
    def test_stable_int_id_deterministic_and_safe(self):
        a = pa.stable_int_id("p_4NUmpH")
        b = pa.stable_int_id("p_4NUmpH")
        c = pa.stable_int_id("p_other1")
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)
        self.assertGreater(a, 0)
        self.assertLess(a, 2**53)
        with self.assertRaises(ValueError):
            pa.stable_int_id("")

    def test_shot_row_normalises_coords_and_enums(self):
        row = pa.shot_row(make_shot(ev="AttemptSaved", blocked=True, sit="ThrowInSetPiece", stype="Header"),
                          "m_1", "t_ars")
        self.assertEqual(len(row), us.V3_LEN)
        self.assertEqual(us.row_problems(row), [])
        self.assertAlmostEqual(row[2], 0.9, places=3)
        self.assertAlmostEqual(row[3], 0.5, places=3)
        self.assertEqual(row[5], "BlockedShot")
        self.assertEqual(row[6], "SetPiece")
        self.assertEqual(row[8], "h")
        self.assertEqual(row[9], "Head")
        self.assertEqual(row[11], 32)
        self.assertEqual(row[12], "ThrowInSetPiece")

    def test_shot_row_rejects_missing_or_out_of_range(self):
        with self.assertRaises(KeyError):
            pa.shot_row({"id": "s_1", "player": {"id": "p_1", "name": "A"}}, "m_1", "t_ars")
        with self.assertRaises(ValueError):
            pa.shot_row(make_shot(x=120.0), "m_1", "t_ars")
        with self.assertRaises(ValueError):
            pa.shot_row(make_shot(minute=150), "m_1", "t_ars")

    def test_match_shots_deduplicates_by_id(self):
        s = make_shot()
        rows = pa.match_shots({"periods": [{"shots": [s, dict(s)]}]}, "m_1", "t_ars")
        self.assertEqual(len(rows), 1)

    def test_extract_match_players_and_ppda(self):
        players = [{
            "player": {"id": "p_1", "name": "Bukayo Saka"},
            "team_id": "t_ars",
            "stats": [
                {"key": "top_stats", "stats": {
                    "Minutes played": {"key": "minutes_played", "stat": {"value": 90}},
                    "Chances created": {"key": "chances_created", "stat": {"value": 4}},
                    "Big chances created": {"key": "big_chance_created_team_title", "stat": {"value": 2}},
                    "Total shots": {"key": "total_shots", "stat": {"value": 3}},
                }},
                {"key": "attack", "stats": {
                    "xG Non-penalty": {"key": "expected_goals_non_penalty", "stat": {"value": 0.65}},
                }},
            ],
        }]
        adv_p = {"players": [{
            "player": {"id": "p_1", "name": "Bukayo Saka"},
            "passing": {"key_passes": 4},
            "creation": {"xg_chain": 1.1, "xg_buildup": 0.4},
        }]}
        res = pa.extract_match_players(players, adv_p, "t_ars", "Arsenal", "Chelsea")
        self.assertEqual(res["p_1"]["cc"], 4)
        self.assertEqual(res["p_1"]["bcc"], 2)
        self.assertEqual(res["p_1"]["mins"], 90)
        self.assertAlmostEqual(res["p_1"]["xgchain"], 1.1)

        adv = {"teams": [
            {"team": {"id": "t_ars"}, "defending": {"opponent_passes": 200, "defensive_actions": 20}},
            {"team": {"id": "t_che"}, "defending": {"opponent_passes": 300, "defensive_actions": 25}},
        ]}
        pp = pa.extract_match_ppda(adv, "t_ars")
        self.assertEqual(pp, {"h": [200, 20], "a": [300, 25]})


class TestPitchAPIMain(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.join(self.tmp.name, "understat")
        self.boot = {
            "events": [{"id": 1, "deadline_time": "2026-08-15T10:00:00Z", "finished": True}],
            "teams": [
                {"id": 1, "name": "Arsenal", "short_name": "ARS"},
                {"id": 2, "name": "Chelsea", "short_name": "CHE"},
            ],
            "elements": [
                {"id": 10, "team": 1, "first_name": "Bukayo", "second_name": "Saka", "web_name": "Saka", "minutes": 90},
                {"id": 20, "team": 2, "first_name": "Cole", "second_name": "Palmer", "web_name": "Palmer", "minutes": 90},
            ],
        }
        self.fixtures = [{"event": 1, "kickoff_time": "2026-08-16T14:00:00Z", "team_h": 1, "team_a": 2}]

    def _stub_client(self, quota=14000, unrated=False):
        class FakeClient:
            def __init__(self, key, min_quota=pa.MIN_QUOTA_REMAINING):
                self.quota_remaining = quota
                self.min_quota = min_quota
                self.last_error = None

            def quota_low(self):
                return self.quota_remaining is not None and self.quota_remaining < self.min_quota

            def get(self, path, allow_unrated=False):
                if path == "/v1/leagues":
                    return {"leagues": [{"id": "l_pl", "name": "Premier League", "country_code": "ENG"}]}
                if path.startswith("/v1/leagues/l_pl/matches"):
                    return {"matches": [{
                        "id": "m_1", "date": "2026-08-16", "status": "finished",
                        "home_team": {"id": "t_ars", "name": "Arsenal"},
                        "away_team": {"id": "t_che", "name": "Chelsea"},
                    }]}
                if path == "/v1/matches/m_1/shots":
                    return {"periods": [{"shots": [
                        make_shot(sid="s_1", pid="p_saka", name="Bukayo Saka", tid="t_ars", xg=0.55, sit="FromCorner"),
                        make_shot(sid="s_2", pid="p_palm", name="Cole Palmer", tid="t_che", xg=0.2, sit="RegularPlay"),
                    ]}]}
                if path == "/v1/matches/m_1/players":
                    return [
                        {"player": {"id": "p_saka", "name": "Bukayo Saka"}, "team_id": "t_ars",
                         "stats": [{"key": "top_stats", "stats": {
                             "Minutes played": {"key": "minutes_played", "stat": {"value": 90}},
                             "Chances created": {"key": "chances_created", "stat": {"value": 3}},
                             "Big chances created": {"key": "big_chance_created_team_title", "stat": {"value": 1}},
                             "Total shots": {"key": "total_shots", "stat": {"value": 1}},
                         }}]},
                        {"player": {"id": "p_palm", "name": "Cole Palmer"}, "team_id": "t_che",
                         "stats": [{"key": "top_stats", "stats": {
                             "Minutes played": {"key": "minutes_played", "stat": {"value": 90}},
                             "Chances created": {"key": "chances_created", "stat": {"value": 2}},
                             "Total shots": {"key": "total_shots", "stat": {"value": 1}},
                         }}]},
                    ]
                if path == "/v1/matches/m_1/advanced":
                    if unrated:
                        return None
                    return {"teams": [
                        {"team": {"id": "t_ars"}, "defending": {"opponent_passes": 220, "defensive_actions": 22}},
                        {"team": {"id": "t_che"}, "defending": {"opponent_passes": 270, "defensive_actions": 30}},
                    ]}
                if path == "/v1/matches/m_1/advanced/players":
                    return {"players": []}
                return None
        return FakeClient

    def test_missing_key_exits_1_without_overwriting(self):
        os.makedirs(self.dir, exist_ok=True)
        existing = {"meta": {"matches": 5}, "players": {"10": {"shots": 1}}, "teams": {}}
        with open(os.path.join(self.dir, "fpl_players.json"), "w") as f:
            json.dump(existing, f)
        out = io.StringIO()
        with patch.dict(os.environ, {}, clear=True), \
                patch.object(pa, "OUTDIR", self.dir), patch.object(us, "OUTDIR", self.dir), \
                contextlib.redirect_stdout(out):
            code = pa.main([])
        self.assertEqual(code, 1)
        with open(os.path.join(self.dir, "fpl_players.json")) as f:
            saved = json.load(f)
        self.assertEqual(saved["meta"]["matches"], 5)
        self.assertIn("PITCHAPI_KEY", saved["meta"]["error"]["message"])

    def test_end_to_end_passes_validate_check_understat_files(self):
        out = io.StringIO()
        with patch.dict(os.environ, {"PITCHAPI_KEY": "pk_live_test"}, clear=True), \
                patch.object(pa, "PitchAPIClient", self._stub_client()), \
                patch.object(us, "fpl", lambda p: self.boot if "bootstrap" in p else self.fixtures), \
                patch.object(pa, "OUTDIR", self.dir), patch.object(us, "OUTDIR", self.dir), \
                patch.object(pa, "HERE", self.tmp.name), contextlib.redirect_stdout(out):
            code = pa.main([])
        self.assertEqual(code, 0, out.getvalue())
        with open(os.path.join(self.dir, "fpl_players.json")) as f:
            fp = json.load(f)
        self.assertEqual(fp["meta"]["source"], "pitchapi")
        self.assertEqual(fp["meta"]["matches"], 1)
        self.assertEqual(fp["meta"]["players"], 2)
        self.assertEqual(fp["players"]["10"]["cc"], 3)
        self.assertEqual(fp["players"]["10"]["bcc"], 1)
        self.assertAlmostEqual(fp["players"]["10"]["sp_xg"], 0.55)
        errors, warnings = [], []
        validate.check_understat_files(errors, warnings, self.dir)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_low_quota_stops_before_fetching_matches(self):
        out = io.StringIO()
        with patch.dict(os.environ, {"PITCHAPI_KEY": "pk_live_test"}, clear=True), \
                patch.object(pa, "PitchAPIClient", self._stub_client(quota=100)), \
                patch.object(us, "fpl", lambda p: self.boot if "bootstrap" in p else self.fixtures), \
                patch.object(pa, "OUTDIR", self.dir), patch.object(us, "OUTDIR", self.dir), \
                patch.object(pa, "HERE", self.tmp.name), contextlib.redirect_stdout(out):
            code = pa.main([])
        self.assertEqual(code, 1)
        self.assertIn("quota low", out.getvalue())


if __name__ == "__main__":
    unittest.main()
