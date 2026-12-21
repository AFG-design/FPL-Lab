"""Unit tests for pred_lineups.py (FL-321): checkpoint logic, write-once snapshots, player matching and quota guard.

Synthetic payloads only: no network calls.
"""
import contextlib
import datetime as dt
import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch

import pitchapi as pa
import pred_lineups as pl
import understat as us


class TestPredLineupsUnits(unittest.TestCase):
    def test_pick_checkpoint_windows_and_write_once(self):
        self.assertIsNone(pl.pick_checkpoint(30.0, set()))
        self.assertEqual(pl.pick_checkpoint(30.0, set(), force=True), "early")
        self.assertIsNone(pl.pick_checkpoint(30.0, {"early"}, force=True))
        self.assertEqual(pl.pick_checkpoint(20.0, set()), "24")
        self.assertIsNone(pl.pick_checkpoint(20.0, {"24"}))
        self.assertEqual(pl.pick_checkpoint(2.5, {"24"}), "3")
        self.assertIsNone(pl.pick_checkpoint(2.5, {"24", "3"}))
        self.assertEqual(pl.pick_checkpoint(0.8, {"24", "3"}), "1")
        self.assertIsNone(pl.pick_checkpoint(0.8, {"24", "3", "1"}))
        self.assertIsNone(pl.pick_checkpoint(-0.1, set()))
        self.assertIsNone(pl.pick_checkpoint(0.0, set(), force=True))

    def test_match_starter_pa_id_and_name_fallback(self):
        by_team = {1: [
            {"id": 10, "first_name": "Bukayo", "second_name": "Saka", "web_name": "Saka", "minutes": 900},
            {"id": 11, "first_name": "Declan", "second_name": "Rice", "web_name": "Rice", "minutes": 900},
        ]}
        fid, method = pl.match_starter({"player_id": "p_saka", "name": "B. Saka"}, 1, {"p_saka": 10}, by_team)
        self.assertEqual((fid, method), (10, "pa_id"))
        fid2, method2 = pl.match_starter({"player_id": "p_new", "name": "Declan Rice"}, 1, {}, by_team)
        self.assertEqual((fid2, method2), (11, "name"))
        fid3, _ = pl.match_starter({"player_id": "p_x", "name": "Unknown Youth"}, 1, {}, by_team)
        self.assertIsNone(fid3)


class TestPredLineupsMain(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.hist = os.path.join(self.tmp.name, "history")
        self.now = dt.datetime(2026, 12, 26, 9, 0, 0, tzinfo=dt.timezone.utc)
        self.deadline = "2026-12-26T11:00:00Z"  # 2.0h away -> checkpoint "3"
        self.boot = {
            "events": [
                {"id": 1, "deadline_time": "2026-08-15T10:00:00Z", "finished": True, "is_next": False},
                {"id": 18, "deadline_time": self.deadline, "finished": False, "is_next": True},
            ],
            "teams": [
                {"id": 1, "name": "Arsenal", "short_name": "ARS"},
                {"id": 2, "name": "Chelsea", "short_name": "CHE"},
            ],
            "elements": [
                {"id": 10, "team": 1, "first_name": "Bukayo", "second_name": "Saka", "web_name": "Saka", "minutes": 900},
                {"id": 20, "team": 2, "first_name": "Cole", "second_name": "Palmer", "web_name": "Palmer", "minutes": 900},
            ],
        }
        self.fixtures = [{"id": 180, "event": 18, "finished": False, "kickoff_time": "2026-12-26T12:30:00Z", "team_h": 1, "team_a": 2}]

    def _stub_client(self, quota=14000):
        class FakeClient:
            def __init__(self, key, min_quota=pa.MIN_QUOTA_REMAINING):
                self.quota_remaining = quota
                self.min_quota = min_quota
                self.last_error = None
                self.calls = 0

            def quota_low(self):
                return self.quota_remaining is not None and self.quota_remaining < self.min_quota

            def get(self, path, allow_unrated=False):
                self.calls += 1
                if path == "/v1/leagues":
                    return {"leagues": [{"id": "l_pl", "name": "Premier League", "country_code": "ENG"}]}
                if path.startswith("/v1/leagues/l_pl/matches"):
                    return {"matches": [{
                        "id": "m_180", "date": "2026-12-26", "time_utc": "2026-12-26T12:30:00Z",
                        "home_team": {"id": "t_ars", "name": "Arsenal"},
                        "away_team": {"id": "t_che", "name": "Chelsea"},
                    }]}
                if path == "/v1/matches/m_180/lineups":
                    return {
                        "home": {"confirmed": False, "lineup_type": "predicted", "formation": "4-3-3",
                                 "starters": [{"player_id": "p_saka", "name": "Bukayo Saka"}]},
                        "away": {"confirmed": False, "lineup_type": "predicted", "formation": "4-2-3-1",
                                 "starters": [{"player_id": "p_palm", "name": "Cole Palmer"}]},
                    }
                return None
        return FakeClient

    def test_missing_key_skips_cleanly(self):
        out = io.StringIO()
        with patch.dict(os.environ, {}, clear=True), contextlib.redirect_stdout(out):
            code = pl.main([])
        self.assertEqual(code, 0)
        self.assertIn("skipping", out.getvalue())

    def test_writes_checkpoint_once_and_never_overwrites(self):
        class FixedDateTime(dt.datetime):
            @classmethod
            def now(cls, tz=None):
                return self.now

        out = io.StringIO()
        with patch.dict(os.environ, {"PITCHAPI_KEY": "pk_live_test"}, clear=True), \
                patch.object(pl, "HIST", self.hist), patch.object(pl, "HERE", self.tmp.name), \
                patch.object(pl.dt, "datetime", FixedDateTime), \
                patch.object(pa, "PitchAPIClient", self._stub_client()), \
                patch.object(us, "fpl", lambda p: self.boot if "bootstrap" in p else self.fixtures), \
                contextlib.redirect_stdout(out):
            code1 = pl.main([])
            code2 = pl.main([])
        self.assertEqual(code1, 0)
        self.assertEqual(code2, 0)
        self.assertIn("nothing due", out.getvalue())
        with open(os.path.join(self.hist, "pred_lineups_gw18.json")) as f:
            doc = json.load(f)
        self.assertEqual(list(doc["snapshots"].keys()), ["3"])
        snap = doc["snapshots"]["3"]
        self.assertEqual(snap["fixtures_with_lineups"], 1)
        self.assertEqual(snap["unmatched_count"], 0)
        self.assertEqual(snap["fixtures"]["180"]["home"]["starters"][0]["fpl_id"], 10)
        self.assertEqual(snap["fixtures"]["180"]["away"]["starters"][0]["fpl_id"], 20)

    def test_low_quota_refuses_to_write(self):
        class FixedDateTime(dt.datetime):
            @classmethod
            def now(cls, tz=None):
                return self.now

        out = io.StringIO()
        with patch.dict(os.environ, {"PITCHAPI_KEY": "pk_live_test"}, clear=True), \
                patch.object(pl, "HIST", self.hist), patch.object(pl, "HERE", self.tmp.name), \
                patch.object(pl.dt, "datetime", FixedDateTime), \
                patch.object(pa, "PitchAPIClient", self._stub_client(quota=100)), \
                patch.object(us, "fpl", lambda p: self.boot if "bootstrap" in p else self.fixtures), \
                contextlib.redirect_stdout(out):
            code = pl.main([])
        self.assertEqual(code, 1)
        self.assertFalse(os.path.exists(os.path.join(self.hist, "pred_lineups_gw18.json")))


if __name__ == "__main__":
    unittest.main()
