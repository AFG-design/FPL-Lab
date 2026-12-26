"""FL-380: the season review (season_review.py) on the owner's real season, GW1-17 of 2026/27, with GW17 in progress.

tests/fixtures/season_review.json.gz holds what FPL returned on 26 Dec 2026 (picks, transfers, chips, live points: ids
and numbers, no names), the plan saved so far for GW18, and "expected": the five sections the build published from it
BEFORE the code moved out of build.py. So the first test says the move changed nothing, and later that no change to
these rules goes unnoticed. The forecasts and plans for GW8-17 are read from history/, which is write-once.

A rule changed on purpose changes "expected" too: replace only the values the new rule should change, and say so in the PR.
"""
import dataclasses
import gzip
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import season_review  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "season_review.json.gz"


def by_int(d):
    return {int(k): v for k, v in d.items()}


def load(history_dir):
    """(Season, expected sections). history_dir gets its own copies of the saved files, so a test may damage them."""
    with gzip.open(FIXTURE, "rt") as f:
        raw = json.load(f)
    s = raw["season"]
    for g in range(8, 18):
        for kind in ("proj", "deadline"):
            src = ROOT / "history" / f"{kind}_gw{g}.json"
            if src.exists():
                shutil.copy(src, history_dir)
    (history_dir / "deadline_gw18.json").write_text(json.dumps(raw["deadline_gw18"]))
    live = by_int(s.pop("live"))
    elements, unfinished = by_int(s.pop("elements")), by_int(s.pop("unfinished"))
    points, stats = {}, {}
    for g, rows in live.items():
        for i, mins, pts, _ in rows:
            if elements.get(i, {}).get("team") in unfinished.get(g, []):
                continue   # as fplmodel.prepare: a club's points count once its match has finished
            points.setdefault(i, {})[g] = pts
            stats.setdefault(i, {})[g] = {"minutes": mins}
    projected = {int(g): {int(i): {"xp": by_int(p["xp"])} for i, p in pl.items()} for g, pl in s.pop("project").items()}
    season = season_review.Season(
        past_picks=by_int(s.pop("past_picks")), elements=elements, points=points, stats=stats,
        live={g: {"elements": [{"id": i, "stats": {"minutes": m, "total_points": p, "starts": st}} for i, m, p, st in rows]}
              for g, rows in live.items()},
        project=projected.__getitem__, history_dir=str(history_dir), **s)
    return season, raw["expected"]


class Review(unittest.TestCase):
    maxDiff = 4000

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.season, self.expected = load(self.dir)
        self.warned = []

    def build(self, **changes):
        out = season_review.build(dataclasses.replace(self.season, **changes), lambda name, ex: self.warned.append(name))
        return json.loads(json.dumps(out))   # as data.json holds it


class RealSeason(Review):
    def test_every_section_as_published(self):
        out = self.build()
        self.assertEqual(sorted(out), sorted(self.expected))
        for name, section in self.expected.items():
            with self.subTest(name):
                self.assertEqual(out[name], section)
        self.assertEqual(self.warned, [])

    def test_known_facts(self):
        """Chips worked out by hand from FPL's raw points, so "expected" isn't only the code's word for it: the GW2 bench
        scored 2 + 8 + 8 + 2 = 20; the Free Hit team 52 in GW3, when the GW2 team would have scored 36 (34 and the
        captain's 2 again); the GW16 captain 13, counted a third time."""
        out = self.build()
        chips = {c["key"]: (c["gw"], c["earned"]) for c in out["chip_ledger"]}
        self.assertEqual(chips, {"bboost": (2, 20), "freehit": (3, 16), "wildcard": (4, None), "3xc": (16, 13)})
        weeks = {w["gw"]: w for w in out["review"]["weeks"]}
        self.assertEqual(sorted(weeks), list(range(1, 17)))                 # GW17 isn't finished
        self.assertEqual([g for g, w in weeks.items() if "decision" in w], list(range(8, 17)))   # graded from GW8
        self.assertEqual([w["gw"] for w in out["vs_model"]["weeks"]], list(range(10, 17)))
        self.assertEqual([w["gw"] for w in out["journal"]["weeks"]], list(range(10, 18)))   # GW17's deadline has passed
        self.assertEqual(out["vs_model"]["next"]["gw"], 18)

    def test_your_points_are_fpls(self):
        """You vs the model scores your team by FPL's rules: before hits it must equal the points FPL gave you."""
        for w in self.build()["vs_model"]["weeks"]:
            self.assertEqual(w["you"]["pts"], w["fpl_pts"], f"GW{w['gw']}")


    def test_a_hit_comes_off_your_score(self):
        """No hits were taken in GW10-16, so one is made up here."""
        pk = self.season.past_picks[12]
        hit = {**pk, "entry_history": {**pk["entry_history"], "event_transfers_cost": 4}}
        week = lambda out: next(w for w in out["vs_model"]["weeks"] if w["gw"] == 12)
        before, after = week(self.expected), week(self.build(past_picks={**self.season.past_picks, 12: hit}))
        self.assertEqual((after["hits"], after["you_net"]), (4, before["you_net"] - 4))
        self.assertEqual(after["you"], before["you"])


class SomethingMissing(Review):
    def test_picks_not_fetched(self):
        out = self.build(past_picks={**self.season.past_picks, 12: None})
        for name in ("review", "vs_model", "journal"):
            self.assertEqual(out[name]["skipped"], [12], name)
            self.assertNotIn(12, [w["gw"] for w in out[name]["weeks"]], name)
        self.assertNotIn(12, [w["gw"] for w in out["template"]])
        for name in ("vs_model", "journal"):                                # the other weeks are untouched
            self.assertEqual(out[name]["weeks"], [w for w in self.expected[name]["weeks"] if w["gw"] != 12], name)

    def test_picks_not_fetched_for_a_chip(self):
        out = self.build(past_picks={**self.season.past_picks, 2: None})
        chips = {c["key"]: c for c in out["chip_ledger"]}
        self.assertEqual((chips["bboost"]["earned"], chips["bboost"]["why"]), (None, "picks for that gameweek weren't fetched"))
        self.assertIsNone(chips["freehit"]["earned"])                       # it needs GW2's squad to compare with
        self.assertIn("the squad before the Free Hit", chips["freehit"]["why"])

    def test_no_saved_forecast(self):
        (self.dir / "proj_gw12.json").unlink()
        out = self.build()
        w = next(w for w in out["review"]["weeks"] if w["gw"] == 12)
        self.assertEqual((w["proj_src"], w["xi_proj"], w["model_cap"]), ("none", None, None))
        self.assertNotIn("decision", w)
        self.assertIn(12, out["review"]["no_forecast"])
        self.assertNotIn(12, [w["gw"] for w in out["vs_model"]["weeks"]])

    def test_no_saved_plan_uses_your_own_15_and_says_so(self):
        (self.dir / "deadline_gw12.json").unlink()
        out = self.build()
        target = next(w for w in out["vs_model"]["weeks"] if w["gw"] == 12)["target"]
        self.assertEqual((target["basis"], target["assumed"]), ("your 15", True))
        self.assertIn(12, out["journal"]["no_snapshot"])

    def test_damaged_plan_blanks_two_sections_and_warns(self):
        (self.dir / "deadline_gw11.json").write_text('{"plans": ')
        out = self.build()
        self.assertEqual((out["vs_model"], out["journal"]), (None, None))
        self.assertEqual(self.warned, ["You vs the model", "Decision journal"])
        for name in ("review", "chip_ledger", "template"):
            self.assertEqual(out[name], self.expected[name], name)

    def test_damaged_forecast_stops_the_build(self):
        (self.dir / "proj_gw11.json").write_text('{"gw": 11, ')
        with self.assertRaises(ValueError):
            self.build()

    def test_no_top_10k_sample(self):
        self.assertEqual(self.build(template_weeks={})["template"], [])

    def test_before_the_first_deadline(self):
        out = self.build(past_picks={}, picks=None, picks_gw=None, finished_gws=[], cur_gw=0, transfers=[], live={},
                         entry_history={"current": [], "chips": []})
        self.assertEqual((out["review"]["weeks"], out["chip_ledger"], out["template"], out["vs_model"]), ([], [], [], None))
        self.assertEqual(out["journal"], {"weeks": [], "no_snapshot": [], "skipped": []})


if __name__ == "__main__":
    unittest.main()
