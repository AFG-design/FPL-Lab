"""FL-352: one XI per club (fplmodel.one_xi, xi_split, project's xi_w / xi_by_pos; validate.check_one_xi)."""
import random
import unittest

import fplmodel
import validate
from tests.test_goal_share import _make_ctx

CLUB = [({1}, 1.0), ({2, 3, 4}, 10.0)]


def _squad(ps, movable=None):
    """2 keepers then outfielders with these start chances."""
    ets = [1, 1] + [2, 3, 4] * len(ps)
    return [(i, ets[i], p, True if movable is None else movable[i]) for i, p in enumerate(ps)]


def _after(rows, moved):
    return {r[0]: moved.get(r[0], r[2]) for r in rows}


class TestOneXi(unittest.TestCase):
    def test_short_club_is_filled_by_fit_players_only(self):
        # outfield adds up to 8.275; nobody reaches the 0.98 cap, so the total is exact
        ps = [0.9, 0.1] + [0.9] * 6 + [0.7, 0.6, 0.5, 0.4, 0.3, 0.375, 0.0]
        mv = [True] * 13 + [False, False]                                      # one doubt (37.5%), one ruled out
        rows = _squad(ps, mv)
        new = _after(rows, fplmodel.one_xi(rows, CLUB, 1.0))
        self.assertAlmostEqual(sum(new[i] for i in (0, 1)), 1.0, places=6)
        self.assertAlmostEqual(sum(new[i] for i in range(2, 15)), 10.0, places=6)
        self.assertEqual((new[13], new[14]), (0.375, 0.0))
        self.assertGreater(new[10] - 0.5, new[2] - 0.9)   # the 50/50 player gains more than the regular

    def test_random_squads_add_up_keep_order_and_stay_in_range(self):
        rng = random.Random(7)
        for _ in range(300):
            rows = _squad([rng.uniform(0.02, 0.97) for _ in range(rng.randint(16, 26))])
            new = _after(rows, fplmodel.one_xi(rows, CLUB, 1.0))
            out = [(r[2], new[r[0]]) for r in rows if r[1] != 1]
            self.assertTrue(all(0 < v <= 0.98 for v in new.values()))
            if max(v for _, v in out) < 0.98:
                self.assertAlmostEqual(sum(v for _, v in out), 10.0, places=5)
            srt = [v for _, v in sorted(out)]
            self.assertEqual(srt, sorted(srt))

    def test_group_that_cannot_be_met_is_left_alone(self):
        rows = _squad([0.8, 0.1] + [0.9] * 8)   # only 8 outfielders
        self.assertEqual({p for p in fplmodel.one_xi(rows, CLUB, 1.0) if p > 1}, set())

    def test_half_strength_goes_half_way(self):
        rows = _squad([0.9, 0.1] + [0.6] * 14)   # 8.4 outfield
        new = _after(rows, fplmodel.one_xi(rows, CLUB, 0.5))
        self.assertAlmostEqual(sum(new[i] for i in range(2, 16)), 9.2, places=6)

    def test_bad_settings_raise(self):
        ctx = _make_ctx()
        for bad in (True, -0.1, 1.1, float("nan"), None, "1"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                fplmodel.project(ctx, 5, horizon=1, params={"xi_w": bad})
        with self.assertRaises(ValueError):
            fplmodel.project(ctx, 5, horizon=1, params={"xi_by_pos": 1})

    def test_project_leaves_a_club_it_cannot_fill(self):
        ctx = _make_ctx()   # 2 and 1 players a club
        a = fplmodel.project(ctx, 5, horizon=2, params={"xi_w": 0.0})["players"]
        b = fplmodel.project(ctx, 5, horizon=2, params={"xi_w": 1.0})["players"]
        self.assertEqual({p: r["xp"] for p, r in a.items()}, {p: r["xp"] for p, r in b.items()})

    def test_split_counts_only_games_before_the_forecast(self):
        ctx = _make_ctx()
        self.assertEqual(fplmodel.xi_split(ctx, 1, 5), {2: 0.0, 3: 5.0, 4: 5.0})
        self.assertIsNone(fplmodel.xi_split(ctx, 1, 1))


class TestOneXiCheck(unittest.TestCase):
    def _players(self, out):
        return [{"team": 1, "pos": "GKP", "start_next": 1.0}] + [{"team": 1, "pos": "MID", "start_next": out / 20} for _ in range(20)]

    def test_warns_only_when_the_line_up_does_not_add_up(self):
        for out, n in ((10.0, 0), (10.2, 0), (8.5, 1), (11.4, 1)):
            w = []
            validate.check_one_xi(self._players(out), w, 1.0)
            self.assertEqual(len(w), n, out)
        w = []
        validate.check_one_xi([{"team": 1, "pos": "MID", "start_next": None}], w, 1.0)   # blank week
        self.assertEqual(w, [])

    def test_ceiling_only_loosens_for_fit_players(self):
        f = validate.start_ceiling
        self.assertEqual(f({"p_start": 0.4, "status": "a", "chance": None}), 0.98)
        self.assertEqual(f({"p_start": 0.0, "status": "a", "chance": None}), 0.0)
        for p in ({"status": "d", "chance": 75}, {"status": "d", "chance": None}, {"status": "i", "chance": 0}):
            self.assertEqual(f({"p_start": 0.4, **p}), validate.fit_start(0.4))


if __name__ == "__main__":
    unittest.main()
