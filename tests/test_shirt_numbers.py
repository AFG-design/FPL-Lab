"""FL-353: shirt numbers from ESPN's squads (shirt_numbers.py), and the Data health warnings about shirts."""
import datetime as dt
import json
import os
import tempfile
import unittest
from unittest import mock

import shirt_numbers as sn
import validate

BOOT = {"events": [{"deadline_time": "2026-08-14T17:30:00Z"}],
        "teams": [{"id": 1, "name": "Arsenal", "short_name": "ARS"}, {"id": 2, "name": "Leeds", "short_name": "LEE"}],
        "elements": [{"id": 10, "team": 1, "first_name": "Bukayo", "second_name": "Saka", "web_name": "Saka"},
                     {"id": 11, "team": 1, "first_name": "Declan", "second_name": "Rice", "web_name": "Rice"},
                     {"id": 20, "team": 2, "first_name": "Lucas", "second_name": "Perri", "web_name": "Perri"}]}
TEAMS = {"sports": [{"leagues": [{"teams": [{"team": {"id": "359", "displayName": "Arsenal"}},
                                            {"team": {"id": "357", "displayName": "Leeds United"}}]}]}]}
ROSTER = {"359": {"athletes": [{"displayName": "Bukayo Saka", "jersey": "7"}, {"displayName": "Declan Rice", "jersey": "41"}]},
          "357": {"athletes": [{"displayName": "Lucas Perri", "jersey": "1"}]}}


def espn(fail=()):
    def get(url, *_, **__):
        if url.endswith("/teams"):
            if "teams" in fail:
                raise OSError("down")
            return TEAMS
        club = url.split("/teams/")[1].split("/")[0]
        if club in fail:
            raise OSError("down")
        return ROSTER[club]
    return get


class ClubNumbers(unittest.TestCase):
    squad = [e for e in BOOT["elements"] if e["team"] == 1]

    def test_matches_names_and_skips_what_it_cannot_use(self):
        got = sn.club_numbers([{"displayName": "Bukayo Saka", "jersey": "7"}, {"displayName": "Declan Rice"},
                               {"displayName": "Nobody Known", "jersey": "88"}], self.squad)
        self.assertEqual(got, ({10: 7}, 1, 0))

    def test_out_of_range_number_is_left_out(self):
        for bad in ("0", "100", "x", ""):
            self.assertEqual(sn.club_numbers([{"displayName": "Bukayo Saka", "jersey": bad}], self.squad)[0], {})

    def test_two_players_with_one_number_are_both_left_out(self):
        got = sn.club_numbers([{"displayName": "Bukayo Saka", "jersey": "7"}, {"displayName": "Declan Rice", "jersey": "7"}], self.squad)
        self.assertEqual(got, ({}, 0, 2))


class Collect(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = os.path.join(d.name, "shirt_numbers.json")

    def run_main(self, fail=()):
        with mock.patch.object(sn, "PATH", self.path), mock.patch.object(sn, "fpl_bootstrap", lambda: BOOT), \
                mock.patch.object(sn, "get_json", espn(fail)), mock.patch.object(sn.time, "sleep"), mock.patch("builtins.print"):
            code = sn.main()
        with open(self.path) as f:
            return code, json.load(f)

    def age(self, **meta):
        with open(self.path) as f:
            doc = json.load(f)
        for c in doc["clubs"].values():
            c["fetched"] = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=2)).isoformat()
        doc["meta"].update(meta)
        with open(self.path, "w") as f:
            json.dump(doc, f)

    def test_first_run_and_no_second_request_the_same_day(self):
        code, doc = self.run_main()
        self.assertEqual((code, doc["clubs"]["1"]["numbers"], doc["clubs"]["2"]["numbers"]), (0, {"10": 7, "11": 41}, {"20": 1}))
        self.assertIsNone(doc["meta"]["error"])
        self.assertEqual(self.run_main(fail=("teams", "359", "357")), (0, doc))   # nothing due, so nothing asked

    def test_a_club_that_fails_keeps_its_last_numbers_and_says_so(self):
        self.run_main()
        self.age()
        code, doc = self.run_main(fail=("359",))
        self.assertEqual((code, doc["clubs"]["1"]["numbers"]), (1, {"10": 7, "11": 41}))
        self.assertIn("ARS", doc["meta"]["error"]["message"])

    def test_espn_down_keeps_everything(self):
        self.run_main()
        self.age()
        code, doc = self.run_main(fail=("teams",))
        self.assertEqual((code, len(doc["clubs"])), (1, 2))
        self.assertIn("club list", doc["meta"]["error"]["message"])

    def test_last_seasons_numbers_are_dropped(self):
        self.run_main()
        self.age(season=2025)
        self.assertEqual(self.run_main(fail=("359",))[1]["clubs"].keys(), {"2"})


class Health(unittest.TestCase):
    def warn(self, players=(), src={"error": None}, code=3):
        w = []
        validate.check_kits({"teams": {"1": {"short": "ARS", "code": code}}, "players": list(players),
                             "sources": {"shirt_numbers": src}}, w)
        return w

    def test_good_data_is_quiet(self):
        self.assertEqual(self.warn([{"name": "Saka", "team": 1, "num": 7}, {"name": "New", "team": 1, "num": None}]), [])

    def test_a_club_with_no_shirt_drawn_is_named(self):
        self.assertIn("ARS", self.warn(code=99999)[0])

    def test_missing_failed_or_shared_numbers_are_reported(self):
        self.assertIn("not collected", self.warn(src=None)[0])
        self.assertIn("down", self.warn(src={"error": {"message": "ARS: down"}})[0])
        self.assertIn("Rice 7", self.warn([{"name": "Saka", "team": 1, "num": 7}, {"name": "Rice", "team": 1, "num": 7}])[0])
        self.assertIn("Saka 0", self.warn([{"name": "Saka", "team": 1, "num": 0}])[0])


if __name__ == "__main__":
    unittest.main()
