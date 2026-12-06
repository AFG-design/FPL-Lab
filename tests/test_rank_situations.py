"""FL-306: strategies judged by situation. The tool reads replay results' weekly lead over the field and compares the
tails of H-week stretches with Balanced's, paired by seed."""
import os, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import rank_situations as rs  # noqa: E402


def res(**strats):
    return {"2024-25": {k: {"vs_field_by_gw": v} for k, v in strats.items()}}


class Stretches(unittest.TestCase):
    def test_every_stretch_that_fits(self):
        self.assertEqual(rs.stretches([1, 2, 3, 4], 2), [3, 5, 7])
        self.assertEqual(rs.stretches([1, 2], 3), [])

    def test_percentile_is_linear_between_ranks(self):
        self.assertEqual(rs.pct([0, 10], 50), 5.0)
        self.assertEqual(rs.pct(list(range(101)), 95), 95.0)


class Compare(unittest.TestCase):
    def test_a_wilder_strategy_has_a_higher_top_and_lower_bottom(self):
        steady = [10] * 20
        wild = [10 + (15 if i % 2 else -15) * (1 if i < 10 else 2) for i in range(20)]
        base = {s: res(balanced=steady, chase=wild) for s in (0, 1, 2)}
        rows, notes = rs.compare(base, {"chase": (base, "chase")}, 4)
        label, avg, diff = rows[1]
        self.assertEqual(diff[95][0], 0.0)          # 4-week sums of an alternating series cancel: no tail gain
        wild2 = [10 + (30 if i in (3, 4, 5, 6) else 0) for i in range(20)]
        base2 = {s: res(balanced=steady, chase=wild2) for s in (0, 1, 2)}
        rows2, _ = rs.compare(base2, {"chase": (base2, "chase")}, 4)
        self.assertGreater(rows2[1][2][95][0], 0)
        self.assertEqual(rs.verdicts(rows2)["chase"], (95, True))

    def test_safe_is_judged_on_the_bottom_tail(self):
        steady = [10] * 20
        dip = [10 - (30 if i in (3, 4, 5, 6) else 0) for i in range(20)]
        base = {s: res(balanced=dip, safe=steady) for s in (0, 1)}
        rows, _ = rs.compare(base, {"safe": (base, "safe")}, 4)
        self.assertEqual(rs.verdicts(rows)["safe"][0], 5)
        self.assertTrue(rs.verdicts(rows)["safe"][1])

    def test_missing_strategy_fails_loudly(self):
        base = {0: res(balanced=[1] * 10)}
        with self.assertRaises(SystemExit):
            rs.compare(base, {"chase": (base, "chase")}, 4)

    def test_short_season_is_said_and_a_seed_with_none_fails(self):
        base = {0: {"2024-25": {"balanced": {"vs_field_by_gw": [1] * 10}},
                    "2025-26": {"balanced": {"vs_field_by_gw": [1, 2]}}}}
        _, notes = rs.compare(base, {}, 4)
        self.assertTrue(any("2025-26" in n and "left out" in n for n in notes), notes)
        with self.assertRaises(SystemExit):
            rs.compare({0: res(balanced=[1, 2])}, {}, 4)

    def test_mismatched_seasons_fail_loudly(self):
        base = {0: {"2024-25": {"balanced": {"vs_field_by_gw": [1] * 10}},
                    "2025-26": {"balanced": {"vs_field_by_gw": [1] * 10}}}}
        cand = {0: res(chase=[1] * 10)}
        with self.assertRaises(SystemExit):
            rs.compare(base, {"chase": (cand, "chase")}, 4)


if __name__ == "__main__":
    unittest.main()
