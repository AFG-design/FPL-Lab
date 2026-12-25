"""FL-371: the mid-range cut (fplmodel.mid_cut) and where the projection uses it."""
import math
import unittest

import fplmodel
from tests.test_fwd_assist_mult import _make_ctx

CUT = 0.15


class MidCutShape(unittest.TestCase):
    def test_full_in_the_band_and_nothing_outside(self):
        for x, want in ((0.0, 0), (1.0, 0), (1.5, 0), (1.75, CUT / 2), (2.0, CUT), (3.0, CUT), (3.5, CUT),
                        (3.75, CUT / 2), (4.0, 0), (7.0, 0), (-0.5, 0)):
            self.assertAlmostEqual(fplmodel.mid_cut(x, 1, CUT), want, places=12, msg=f"raw {x}")

    def test_double_gameweek_is_judged_per_match(self):
        self.assertAlmostEqual(fplmodel.mid_cut(5.0, 2, CUT), 2 * CUT)   # 2.5 a match: cut twice
        self.assertEqual(fplmodel.mid_cut(9.0, 2, CUT), 0)               # 4.5 a match: untouched
        self.assertEqual(fplmodel.mid_cut(3.0, 2, CUT), 0)               # 1.5 a match: untouched

    def test_keeps_the_order_of_players_with_as_many_matches(self):
        for nfx in (1, 2):
            for cut in (CUT, 0.49):
                xs = [i / 100 for i in range(0, 1000)]
                ys = [x - fplmodel.mid_cut(x, nfx, cut) for x in xs]
                self.assertTrue(all(b > a for a, b in zip(ys, ys[1:])), f"nfx {nfx}, cut {cut}")


class MidCutInProjection(unittest.TestCase):
    def setUp(self):
        self.ctx = _make_ctx()
        for pid in (3, 4, 5):   # a 50% flag brings these three from 5-7 xP into the band; the others stay above it
            self.ctx["elements"][pid].update(status="d", chance_of_playing_next_round=50)

    def players(self, **params):
        return fplmodel.project(self.ctx, 5, horizon=1, params=dict({"xmins": False}, **params))["players"]

    def check_paths(self, **params):
        """xP is the raw parts minus the cut, and nothing else about the player moves."""
        off, on = self.players(mid_cut=0.0, **params), self.players(mid_cut=CUT, **params)
        moved = 0
        for pid, r in on.items():
            raw = sum(r["detail"][5].values())
            self.assertEqual(r["detail"], off[pid]["detail"])
            self.assertAlmostEqual(off[pid]["xp"][5], raw, places=12)
            self.assertAlmostEqual(r["xp"][5], raw - fplmodel.mid_cut(raw, 1, CUT), places=12)
            moved += r["xp"][5] < off[pid]["xp"][5]
        self.assertGreater(moved, 0, "no player in the band, so this proves nothing")
        self.assertLess(moved, len(on), "nobody above the band, so this proves nothing")

    def test_plain_projection(self):
        self.check_paths()

    def test_after_the_team_goal_cap_too(self):
        self.check_paths(goal_cap=0.3)

    def test_live_default(self):
        self.assertEqual(fplmodel.DEFAULTS["mid_cut"], CUT)

    def test_invalid_values_raise(self):
        for bad in (True, None, "0.15", -0.1, 0.5, math.nan, math.inf):
            with self.assertRaises(ValueError, msg=f"expected ValueError for {bad!r}"):
                self.players(mid_cut=bad)


if __name__ == "__main__":
    unittest.main()
