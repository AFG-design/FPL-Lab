"""Tactical Engine T-05: Understat shot cache v3, incremental re-fetch, PPDA, the FPL id map and its 5% gate, the
outage path and the validate.py file checks. Synthetic data only: no network."""
import contextlib
import copy
import io
import json
import os
import tempfile
import unittest
import warnings
from unittest.mock import patch

import understat
import validate

IDS = iter(range(1, 10**6))


def shot(pid, side="h", minute=30, last="Pass", xg=0.1, **kw):
    s = {"id": str(next(IDS)), "minute": str(minute), "lastAction": last, "player_id": str(pid), "player": f"P{pid}",
         "X": "0.9", "Y": "0.5", "xG": str(xg), "result": "SavedShot", "situation": "OpenPlay", "player_assisted": "",
         "shotType": "RightFoot"}
    s.update(kw)
    return s


def date(mid, h, a, day):
    return {"id": mid, "isResult": True, "datetime": f"2026-08-{day:02d} 15:00:00",
            "h": {"title": h, "short_title": h[:3].upper()}, "a": {"title": a, "short_title": a[:3].upper()}}


def history(day, h_a, att, dfn, oatt, odfn):
    return {"date": f"2026-08-{day:02d} 15:00:00", "h_a": h_a, "ppda": {"att": att, "def": dfn},
            "ppda_allowed": {"att": oatt, "def": odfn}, "deep": 5, "deep_allowed": 3}


class ShotRows(unittest.TestCase):
    def test_v3_row_keeps_v2_positions_and_appends_id_minute_last_action(self):
        r = understat.shot_row(shot(7, minute=55, last="Throughball"), "a")
        self.assertEqual(len(r), understat.V3_LEN)
        self.assertEqual(r[:2] + r[8:10], [7, "P7", "a", "RightFoot"])   # build.py/fplmodel read positions 0-9
        self.assertEqual(r[11:], [55, "Throughball"])

    def test_missing_required_field_raises(self):
        for k in ("id", "minute", "lastAction", "X", "xG"):
            s = shot(7)
            s[k] = None
            with self.assertRaises(KeyError):
                understat.shot_row(s, "h")

    def test_duplicate_shot_ids_are_stored_once(self):
        s = shot(7)
        self.assertEqual(len(understat.match_shots({"shots": {"h": [s, dict(s)], "a": []}})), 1)


class Gate(unittest.TestCase):
    def cache(self):
        return {"season": "2026", "v": 3, "matches": {"1": {"date": "2026-08-01", "h": "ARS", "a": "CHE",
                                                           "shots": understat.match_shots({"shots": {"h": [shot(7), shot(8)], "a": []}})}}}

    def test_good_and_v2_rows_pass(self):
        c = self.cache()
        c["matches"]["2"] = {"date": "2026-08-02", "h": "ARS", "a": "CHE",
                             "shots": [[7, "P7", 0.9, 0.5, 0.1, "Goal", "OpenPlay", "", "h", "Head"]]}
        self.assertEqual(understat.cache_problems(c, self.cache()), [])

    def test_schema_nulls_duplicates_drops_and_lost_shots(self):
        prev = self.cache()
        bad = copy.deepcopy(prev)
        bad["matches"]["1"]["shots"][0][2] = None
        self.assertTrue(any("bad X" in e for e in understat.cache_problems(bad)))
        bad = copy.deepcopy(prev)
        bad["matches"]["1"]["shots"][1][10] = bad["matches"]["1"]["shots"][0][10]
        self.assertTrue(any("duplicate" in e for e in understat.cache_problems(bad)))
        self.assertTrue(any("dropped" in e for e in understat.cache_problems({"matches": {}}, prev)))
        fewer = copy.deepcopy(prev)
        fewer["matches"]["1"]["shots"].pop()
        self.assertTrue(any("lost shots" in e for e in understat.cache_problems(fewer, prev)))


class Incremental(unittest.TestCase):
    def test_new_and_refetch_with_guards_and_idempotent(self):
        m1, m2, m3 = date("1", "Arsenal", "Chelsea", 1), date("2", "Chelsea", "Arsenal", 8), date("3", "Arsenal", "Leeds", 15)
        cache = {"matches": {"1": {"date": "2026-08-01", "h": "ARS", "a": "CHE",
                                   "shots": [[7, "P7", 0.9, 0.5, 0.1, "Goal", "OpenPlay", "", "h", "Head"]] * 3}}}
        resp = {"1": {"shots": {"h": [shot(7)], "a": []}},                    # re-fetch with FEWER shots: keep cached
                "2": {"shots": {"h": [shot(8), shot(9)], "a": [shot(7, "a")]}},
                "3": {"shots": {"h": [shot(7, lastAction=None)], "a": []}}}   # incomplete: not stored
        calls = []

        def one(mid):
            calls.append(mid)
            return copy.deepcopy(resp[mid])

        added, redone, problems = understat.update_matches(cache, [m2, m3], [m1], one)
        self.assertEqual((added, redone), (1, 0))
        self.assertEqual(len(cache["matches"]["1"]["shots"]), 3)
        self.assertNotIn("3", cache["matches"])
        self.assertEqual(len(problems), 2)
        snap = copy.deepcopy(cache)
        understat.update_matches(cache, [m2], [], one)                       # re-running a match: no duplicates
        self.assertEqual(cache, snap)


class Ppda(unittest.TestCase):
    def league(self):
        return {"dates": [date("1", "Arsenal", "Chelsea", 1), date("2", "Chelsea", "Arsenal", 8)],
                "teams": {"83": {"title": "Arsenal", "history": [history(1, "h", 100, 10, 300, 20), history(8, "a", 50, 10, 150, 30),
                                                                   history(20, "h", 80, 0, 10, 5)]}}}

    def test_ratios_season_totals_and_join(self):
        teams, unjoined = understat.ppda_season(self.league(), {"Arsenal": 1})
        a = teams["Arsenal"]
        self.assertEqual(a["fpl_id"], 1)
        self.assertEqual([(m["match_id"], m["opp"], m["ppda"], m["oppda"]) for m in a["matches"]],
                         [("1", "Chelsea", 10.0, 15.0), ("2", "Chelsea", 5.0, 5.0), (None, None, None, 2.0)])
        self.assertEqual(unjoined, 1)                                         # day 20 has no match in dates
        self.assertEqual(a["season"]["ppda"], round(230 / 20, 2))           # sum over sum, not a mean of ratios
        self.assertEqual(a["season"]["oppda"], round(460 / 55, 2))

    def test_no_team_data_raises(self):
        with self.assertRaises(ValueError):
            understat.ppda_season({"dates": []}, {})


def us_player(i, name, title, mins=900):
    return {"id": str(i), "player_name": name, "team_title": title, "time": str(mins), "games": "10", "position": "F",
            "shots": "3", "key_passes": "1", "npxG": "0.5", "xGChain": "1.0", "xGBuildup": "0.5"}


def element(i, team, first, second):
    return {"id": i, "team": team, "first_name": first, "second_name": second, "web_name": second, "known_name": "",
            "minutes": 900}


class Mapping(unittest.TestCase):
    def test_mover_override_and_id_map(self):
        by_team = {1: [element(11, 1, "Bukayo", "Saka")], 2: [element(21, 2, "Cole", "Palmer"), element(22, 2, "Tom", "Nobody")]}
        us = {1: us_player(1, "Bukayo Saka", "Arsenal"), 2: us_player(2, "Cole Palmer", "Arsenal,Chelsea"),
              3: us_player(3, "Zzz Qqq", "Chelsea"), 4: us_player(4, "Bench Kid", "Chelsea", mins=0)}
        titles = {"Arsenal": 1, "Chelsea": 2}
        m, rej = understat.match_players(us, by_team, titles, {3: 22})
        self.assertEqual({k: v[0] for k, v in m.items()}, {1: 11, 2: 21, 3: 22})   # mover found at his new club
        doc = understat.id_map_doc("2026", us, titles, m, rej, {3: 22})
        self.assertEqual(doc["map"]["3"]["method"], "override")
        self.assertEqual(doc["meta"]["active"], 3)                          # 0 minutes is not active
        self.assertEqual(doc["meta"]["unmapped_pct"], 0.0)


class Main(unittest.TestCase):
    """understat.main() with FPL and Understat stubbed: outage, gate and incremental runs."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.join(self.tmp.name, "understat")
        warnings.simplefilter("ignore", ResourceWarning)
        self.addCleanup(warnings.resetwarnings)
        self.boot = {"events": [{"id": 1, "finished": True, "deadline_time": "2026-08-01T10:00:00Z"}],
                     "teams": [{"id": 1, "short_name": "ARS"}, {"id": 2, "short_name": "CHE"}],
                     "elements": [element(11, 1, "Bukayo", "Saka"), element(21, 2, "Cole", "Palmer")]}
        self.league = {"players": [us_player(1, "Bukayo Saka", "Arsenal"), us_player(2, "Cole Palmer", "Chelsea")],
                       "dates": [date("1", "Arsenal", "Chelsea", 1)],
                       "teams": {"83": {"title": "Arsenal", "history": [history(1, "h", 100, 10, 300, 20)]},
                                 "80": {"title": "Chelsea", "history": [history(1, "a", 300, 20, 100, 10)]}}}
        self.match = {"shots": {"h": [shot(1)], "a": [shot(2, "a")]}}
        self.calls = []

    def run_main(self, league="same", argv=()):
        lg = self.league if league == "same" else league

        def fetch(url, referer):
            self.calls.append(url)
            return copy.deepcopy(lg) if "getLeagueData" in url else copy.deepcopy(self.match)

        out = io.StringIO()
        with patch.object(understat, "fpl", lambda p: self.boot if "bootstrap" in p else [{"event": 1, "kickoff_time": "x", "team_h": 1, "team_a": 2}]), \
                patch.object(understat, "fetch", fetch), patch.object(understat, "OUTDIR", self.dir), \
                patch.object(understat, "HERE", self.tmp.name), patch.object(understat, "SEASON", None), \
                patch.object(understat.time, "sleep", lambda s: None), contextlib.redirect_stdout(out):
            code = understat.main(list(argv))
        return code, out.getvalue()

    def read(self, name):
        with open(os.path.join(self.dir, name)) as f:
            return json.load(f)

    def test_full_run_writes_every_file_and_second_run_fetches_nothing_new(self):
        code, _ = self.run_main()
        self.assertEqual(code, 0)
        self.assertEqual(len(self.read("shots.json")["matches"]["1"]["shots"][0]), understat.V3_LEN)
        self.assertEqual(self.read("ppda.json")["seasons"]["2026"]["teams"]["Arsenal"]["season"]["ppda"], 10.0)
        self.assertEqual(self.read("id_map.json")["meta"]["unmapped_pct"], 0.0)
        self.assertIsNone(self.read("fpl_players.json")["meta"]["error"])
        self.calls.clear()
        self.run_main()
        self.assertEqual([u for u in self.calls if "getMatchData" in u], [])   # incremental: nothing re-downloaded

    def test_v2_cache_is_refetched_within_budget(self):
        os.makedirs(self.dir)
        v2 = {"season": "2026", "v": 2, "matches": {"1": {"date": "2026-08-01", "h": "ARS", "a": "CHE",
                                                          "shots": [[1, "P1", 0.9, 0.5, 0.1, "Goal", "OpenPlay", "", "h", "Head"]]}}}
        with open(os.path.join(self.dir, "shots.json"), "w") as f:
            json.dump(v2, f)
        self.run_main()
        rows = self.read("shots.json")["matches"]["1"]["shots"]
        self.assertEqual({len(r) for r in rows}, {understat.V3_LEN})
        self.assertEqual(self.read("fpl_players.json")["meta"]["needs_refetch"], 0)

    def test_outage_keeps_files_records_error_and_exits_1(self):
        self.run_main()
        before = {n: self.read(n) for n in ("shots.json", "ppda.json", "id_map.json")}
        code, printed = self.run_main(league=None)
        self.assertEqual(code, 1)
        self.assertIn("previous data kept", printed)
        self.assertEqual({n: self.read(n) for n in before}, before)
        self.assertIn("unavailable", self.read("fpl_players.json")["meta"]["error"]["message"])

    def test_more_than_5pct_unmapped_keeps_previous_mapping(self):
        self.run_main()
        good = self.read("fpl_players.json")["players"]
        self.league["players"].append(us_player(3, "Unknown Person", "Chelsea"))   # 1 of 3 active = 33%
        code, printed = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("have no FPL id", printed)
        self.assertEqual(self.read("fpl_players.json")["players"], good)
        self.assertEqual(self.read("id_map.json")["meta"]["unmapped"], 0)        # previous map kept

    def test_dry_run_writes_nothing(self):
        code, printed = self.run_main(argv=["--dry-run"])
        self.assertEqual(code, 0)
        self.assertIn("dry run", printed)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "fpl_players.json")))

    def test_backfill_refuses_current_season_and_resumes(self):
        code, _ = self.run_main(argv=["--backfill", "2026"])
        self.assertEqual(code, 2)
        self.league["dates"].append(date("2", "Chelsea", "Arsenal", 8))
        code, _ = self.run_main(argv=["--backfill", "2025", "--max", "1"])
        self.assertEqual((code, len(self.read("shots_2025.json")["matches"])), (0, 1))
        self.calls.clear()
        self.run_main(argv=["--backfill", "2025"])
        self.assertEqual(len([u for u in self.calls if "getMatchData" in u]), 1)   # only the missing match
        c = self.read("shots_2025.json")
        self.assertTrue(c["complete"])
        self.assertIn("2025", self.read("ppda.json")["seasons"])

    def test_validate_checks_the_files(self):
        self.run_main()
        errors, warns = [], []
        validate.check_understat_files(errors, warns, self.dir)
        self.assertEqual((errors, warns), ([], []))
        idm = self.read("id_map.json")
        idm["meta"]["unmapped_pct"] = 7.5
        with open(os.path.join(self.dir, "id_map.json"), "w") as f:
            json.dump(idm, f)
        c = self.read("shots.json")
        c["matches"]["1"]["shots"][0][11] = None
        with open(os.path.join(self.dir, "shots.json"), "w") as f:
            json.dump(c, f)
        self.run_main(league=None)                                             # leaves meta.error behind
        errors, warns = [], []
        validate.check_understat_files(errors, warns, self.dir)
        self.assertTrue(any("unmapped" in e for e in errors))
        self.assertTrue(any("shot_id/minute/lastAction" in e for e in errors))
        self.assertTrue(any("Understat collector" in w for w in warns))


if __name__ == "__main__":
    unittest.main()
