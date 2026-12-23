"""FL-308: the rival-aware captain rule and the armband pass, as pre-registered in docs/fl-308-preregistration.md."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import rival_captain_replay as R  # noqa: E402

XP = {1: 6.0, 2: 5.7, 3: 5.2, 4: 4.0, 5: 3.0}


def week(xi, mult=2):
    return {"xi": xi, "bench": [], "no_cap": 50, "mult": mult}


class RivalCap(unittest.TestCase):
    def test_base_is_the_highest_xp_starter(self):
        self.assertEqual(R.base_cap([3, 1, 2], XP), 1)

    def test_behind_takes_a_differential_within_the_threshold(self):
        a, b = week([1, 2, 3]), week([1, 4, 5])
        self.assertEqual(R.rival_cap(a, b, -10, 0.5, XP), 2)    # 5.7 >= 6.0 - 0.5, and B doesn't start him
        self.assertEqual(R.rival_cap(a, b, -10, 0.2, XP), 1)    # no differential close enough: Base

    def test_ahead_covers_the_rival_captain(self):
        a, b = week([1, 2, 3]), week([2, 4, 5])
        self.assertEqual(R.rival_cap(a, b, 10, 0.5, XP), 2)     # B's captain is 2, in A's XI and within 0.5
        self.assertEqual(R.rival_cap(a, b, 0, 0.5, XP), 2)      # level counts as ahead
        self.assertEqual(R.rival_cap(a, b, 10, 0.1, XP), 1)     # too far below A's best: Base

    def test_ahead_falls_back_to_a_shared_starter(self):
        a, b = week([1, 2, 3]), week([9, 2, 5])                 # B's captain 9 isn't in A's XI
        self.assertEqual(R.rival_cap(a, b, 10, 0.5, {**XP, 9: 8.0}), 2)


class CapBonus(unittest.TestCase):
    def test_bonus_and_armband_pass(self):
        live = {1: (10, 90), 2: (3, 0), 3: (7, 60)}
        self.assertEqual(R.cap_bonus(week([1, 2, 3]), 1, XP, live), 10)
        self.assertEqual(R.cap_bonus(week([1, 2, 3], mult=3), 1, XP, live), 20)
        self.assertEqual(R.cap_bonus(week([1, 2, 3]), 2, XP, live), 10)   # 2 didn't play: next highest xP who did (1)
        self.assertEqual(R.cap_bonus(week([2]), 2, XP, live), 0)          # nobody played


if __name__ == "__main__":
    unittest.main()
