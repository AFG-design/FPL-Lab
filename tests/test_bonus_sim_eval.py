"""FL-335: tools/bonus_sim_eval.py, the match BPS contest used to test simulated Bonus (never in the live build)."""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "tools")]
import bonus_sim_eval as B  # noqa: E402
import fplmodel  # noqa: E402

ROW = dict(bps=0, minutes=90, goals_scored=0, assists=0, clean_sheets=0, goals_conceded=0, saves=0, yellow_cards=0,
           red_cards=0, own_goals=0, penalties_missed=0, penalties_saved=0)


def side(first, g90):
    """Eleven certain starters: (pid, fx args), with `g90` for the first forward."""
    pos = ["GKP"] + ["DEF"] * 4 + ["MID"] * 4 + ["FWD"] * 2
    return [(first + i, (p, 1.0, 0.0, 1.0, 90, 0, g90 if i == 9 else 0.05, 0.1, 1.5, 1.5, 3.0 if p == "GKP" else 0.0,
                         0.0, 0.0, 0.1)) for i, p in enumerate(pos)]


class BonusSimTest(unittest.TestCase):
    def test_top3_follows_fpl_ties(self):
        cases = [([30, 20, 10, 5], [3, 2, 1, 0]), ([30, 30, 10, 5], [3, 3, 1, 0]), ([30, 20, 20, 5], [3, 2, 2, 0]),
                 ([30, 20, 10, 10], [3, 2, 1, 1]), ([30, -999, -999, -999], [3, 0, 0, 0])]
        for bps, want in cases:
            self.assertEqual(B.top3(np.array(bps, float)[:, None])[:, 0].tolist(), want)

    def test_baseline_strips_events_and_the_rule_change(self):
        s = dict(ROW, bps=30, goals_scored=1, goals_conceded=2)
        self.assertEqual(B.baseline(s, "DEF", 2023), 30 - 6 - 14)
        self.assertEqual(B.baseline(s, "DEF", 2024), 30 - 6 - 14 + 8)
        self.assertEqual(B.baseline(s, "MID", 2024), 30 - 6 - 20)

    def test_match_pays_a_real_pot_and_favours_the_scorer(self):
        sides = [side(0, 0.8), side(100, 0.1)]
        run = lambda: B.match_bonus(np.random.default_rng(1), sides, {p: 5.0 for s in sides for p, _ in s},  # noqa: E731
                                    fplmodel.DEFAULTS)
        b = run()
        self.assertTrue(6.0 <= sum(b.values()) <= 7.0, sum(b.values()))
        self.assertGreater(b[9], b[109] + 0.3)
        self.assertEqual(b, run())   # same seed, same answer

    def test_anchor_missing_and_position_change(self):
        avg = {p: 10.0 for p in B.POS_N}
        old = dict(B._PAST)
        try:
            B._PAST.update({2098: ({"1": ("MID", 900, 12.0)}, avg), 2099: ({"1": ("MID", 1800, 13.0), "2": ("FWD", 900, 9.0)}, avg)})
            mins, diff = B.anchor("1", "MID", 2100)
            self.assertAlmostEqual(mins, 1500)
            self.assertAlmostEqual(diff, (900 * 2 + 2 * 1800 * 3) / 4500)
            self.assertIsNone(B.anchor("2", "MID", 2100))
            self.assertIsNone(B.anchor("9", "MID", 2100))
            self.assertIsNone(B.anchor("1", "GKP", 2100))
        finally:
            B._PAST.clear(); B._PAST.update(old)

    def test_bad_settings_raise(self):
        for p in ({"bonus_sim_w": 1.5}, {"bonus_sim_w": True}, {"bonus_sim_w": 0.2, "bonus_sim_prior": 1},
                  {"bonus_sim_w": 0.2, "sim": 100}):
            with self.assertRaises(ValueError):
                B.project({}, 5, 1, p)


if __name__ == "__main__":
    unittest.main()
