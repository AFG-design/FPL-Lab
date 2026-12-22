"""FL-334: Foreign-league priors for PL newcomers with no priors.json entry.

Runs on the made-up league in tests/test_fwd_assist_mult.py, never the gitignored raw/ files: CI has none when the unit
tests run (FL-336)."""
import unittest

import fplmodel as fm
from tests.test_fwd_assist_mult import _make_ctx


class ForeignPriorsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        c = _make_ctx()
        cls.boot, cls.fixtures = c["boot"], c["fixtures"]
        cls.live = {g: {"elements": [{"id": pid, "stats": gs[g], "explain": []} for pid, gs in c["pstats"].items()]}
                    for g in (1, 2, 3)}
        # One established PL player (a forward, in priors.json) and one newcomer (a midfielder, not in it)
        cls.est_id, cls.new_id = 4, 3
        cls.priors = {"players": {str(cls.est_id): {
            "season": "2025/26", "mins": 3000, "dc_mins": 3000, "start_rate": 0.9, "xg90": 0.5, "xa90": 0.15,
            "bonus90": 0.5, "saves90": 0.0, "dc90": 3.0, "yc90": 0.1}}}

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
