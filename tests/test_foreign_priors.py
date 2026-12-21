"""FL-334: Foreign-league priors for PL newcomers with no priors.json entry."""
import json
import os
import unittest

import fplmodel as fm

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class ForeignPriorsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boot = json.load(open(os.path.join(HERE, "raw", "bootstrap.json")))
        cls.fixtures = json.load(open(os.path.join(HERE, "raw", "fixtures.json")))
        cls.live = {g: json.load(open(os.path.join(HERE, "raw", f"live{g}.json"))) for g in (1, 2, 3)}
        cls.priors = json.load(open(os.path.join(HERE, "priors.json")))
        # Pick one established PL player (in priors.json) and one newcomer (not in priors.json)
        pr_ids = set(cls.priors["players"].keys())
        cls.est_id = next(e["id"] for e in cls.boot["elements"] if str(e["id"]) in pr_ids and e["minutes"] >= 180)
        cls.new_id = next(e["id"] for e in cls.boot["elements"] if str(e["id"]) not in pr_ids and e["minutes"] >= 180 and e["element_type"] in (2, 3, 4))

    def test_none_is_identical(self):
        c0 = fm.prepare(self.boot, self.fixtures, self.live, self.priors)
        c1 = fm.prepare(self.boot, self.fixtures, self.live, self.priors, foreign_priors=None)
        p0 = fm.project(c0, 3, horizon=1, params=fm.DEFAULTS)["players"]
        p1 = fm.project(c1, 3, horizon=1, params=fm.DEFAULTS)["players"]
        self.assertEqual(p0[self.new_id]["xp"][3], p1[self.new_id]["xp"][3])

    def test_newcomer_blends_xg_xa_dc_only_and_established_ignored(self):
        fp = {
            "players": {
                str(self.new_id): {"league": "LaLiga", "mins": 1800.0, "xg90": 0.90, "xa90": 0.50, "dc90": 14.0},
                str(self.est_id): {"league": "LaLiga", "mins": 1800.0, "xg90": 2.50, "xa90": 2.50, "dc90": 30.0},
            }
        }
        c0 = fm.prepare(self.boot, self.fixtures, self.live, self.priors)
        c1 = fm.prepare(self.boot, self.fixtures, self.live, self.priors, foreign_priors=fp)
        p0 = fm.project(c0, 3, horizon=1, params=fm.DEFAULTS)["players"]
        p1 = fm.project(c1, 3, horizon=1, params=fm.DEFAULTS)["players"]
        # Established player completely unaffected by foreign_priors
        self.assertAlmostEqual(p0[self.est_id]["xg90"], p1[self.est_id]["xg90"], places=10)
        self.assertAlmostEqual(p0[self.est_id]["xp"][3], p1[self.est_id]["xp"][3], places=10)
        # Newcomer xG, xA, DC move clearly upward toward the foreign prior
        self.assertGreater(p1[self.new_id]["xg90"], p0[self.new_id]["xg90"])
        self.assertGreater(p1[self.new_id]["xa90"], p0[self.new_id]["xa90"])
        self.assertGreater(p1[self.new_id]["dc90"], p0[self.new_id]["dc90"])
        # Bonus stays untouched (not pulled toward 0.0)
        self.assertAlmostEqual(
            p0[self.new_id]["detail"][3].get("bonus", 0.0),
            p1[self.new_id]["detail"][3].get("bonus", 0.0),
            places=6,
        )


if __name__ == "__main__":
    unittest.main()
