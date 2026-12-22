"""FL-334: Foreign-league priors for PL newcomers with no priors.json entry.

Runs on the committed season_end_api.json.gz, not raw/ (gitignored, only there after a local fetch or build).
"""
import gzip
import json
from pathlib import Path
import unittest

import fplmodel as fm

ROOT = Path(__file__).resolve().parent.parent


class ForeignPriorsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        api = json.load(gzip.open(ROOT / "tests" / "fixtures" / "season_end_api.json.gz"))
        cls.boot = api["/bootstrap-static/"]
        cls.fixtures = api["/fixtures/"]
        cls.live = {g: api[f"/event/{g}/live/"] for g in range(1, 11)}
        cls.priors = json.load(open(ROOT / "priors.json"))
        cls.nxt = next(e["id"] for e in cls.boot["events"] if e["is_next"])
        # Pick one established PL player (in priors.json) and one newcomer (not in priors.json)
        pr_ids = set(cls.priors["players"].keys())
        cls.est_id = next(e["id"] for e in cls.boot["elements"] if str(e["id"]) in pr_ids and e["minutes"] >= 180)
        cls.new_id = next(e["id"] for e in cls.boot["elements"] if str(e["id"]) not in pr_ids and e["minutes"] >= 180 and e["element_type"] in (2, 3, 4))

    def test_none_is_identical(self):
        c0 = fm.prepare(self.boot, self.fixtures, self.live, self.priors)
        c1 = fm.prepare(self.boot, self.fixtures, self.live, self.priors, foreign_priors=None)
        p0 = fm.project(c0, self.nxt, horizon=1, params=fm.DEFAULTS)["players"]
        p1 = fm.project(c1, self.nxt, horizon=1, params=fm.DEFAULTS)["players"]
        self.assertEqual(p0[self.new_id]["xp"][self.nxt], p1[self.new_id]["xp"][self.nxt])

    def test_newcomer_blends_xg_xa_dc_only_and_established_ignored(self):
        fp = {
            "players": {
                str(self.new_id): {"league": "LaLiga", "mins": 1800.0, "xg90": 0.90, "xa90": 0.50, "dc90": 14.0},
                str(self.est_id): {"league": "LaLiga", "mins": 1800.0, "xg90": 2.50, "xa90": 2.50, "dc90": 30.0},
            }
        }
        c0 = fm.prepare(self.boot, self.fixtures, self.live, self.priors)
        c1 = fm.prepare(self.boot, self.fixtures, self.live, self.priors, foreign_priors=fp)
        p0 = fm.project(c0, self.nxt, horizon=1, params=fm.DEFAULTS)["players"]
        p1 = fm.project(c1, self.nxt, horizon=1, params=fm.DEFAULTS)["players"]
        # Established player completely unaffected by foreign_priors
        self.assertAlmostEqual(p0[self.est_id]["xg90"], p1[self.est_id]["xg90"], places=10)
        self.assertAlmostEqual(p0[self.est_id]["xp"][self.nxt], p1[self.est_id]["xp"][self.nxt], places=10)
        # Newcomer xG, xA, DC move clearly upward toward the foreign prior
        self.assertGreater(p1[self.new_id]["xg90"], p0[self.new_id]["xg90"])
        self.assertGreater(p1[self.new_id]["xa90"], p0[self.new_id]["xa90"])
        self.assertGreater(p1[self.new_id]["dc90"], p0[self.new_id]["dc90"])
        # Bonus stays untouched (not pulled toward 0.0)
        self.assertAlmostEqual(
            p0[self.new_id]["detail"][self.nxt].get("bonus", 0.0),
            p1[self.new_id]["detail"][self.nxt].get("bonus", 0.0),
            places=6,
        )


if __name__ == "__main__":
    unittest.main()
