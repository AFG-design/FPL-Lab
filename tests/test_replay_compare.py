"""FL-293: tools/replay_compare.py's verdict ("no clear harm" over paired seeds) and its input checks."""
import os, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import replay_compare as rc  # noqa: E402

CELLS = rc.CELLS


def sides(diffs, base=2000):
    """diffs: per seed, the four cell differences -> (base, cand) dicts keyed by seed."""
    b = {s: {c: base for c in CELLS} for s in range(len(diffs))}
    c = {s: {cell: base + d for cell, d in zip(CELLS, ds)} for s, ds in enumerate(diffs)}
    return b, c


# FL-292: V3 minus today's model on seeds 0-4 (2024-25 Bal, Chase; 2025-26 Bal, Chase)
V3 = [(-20, -63, 37, 63), (-8, 158, 8, 14), (78, -78, -68, 39), (54, -18, -10, 29), (-90, 4, -44, -20)]


class Verdict(unittest.TestCase):
    def test_v3_seeds_0_to_4(self):
        v = rc.verdict(*sides(V3))
        self.assertEqual(v["totals"], [17, 172, -29, 55, -150])
        self.assertAlmostEqual(v["mean"], 13.0)
        self.assertTrue(v["lo"] < 0 < v["hi"])
        self.assertTrue(v["pass"])

    def test_clear_harm_fails(self):
        v = rc.verdict(*sides([(-40, -40, -30, -40)] * 3 + [(-30, -50, -40, -30), (-35, -35, -35, -35)]))
        self.assertLess(v["hi"], 0)
        self.assertFalse(v["pass"])

    def test_weak_cell_is_bold_but_does_not_decide(self):
        v = rc.verdict(*sides([(-60, 40, 10, 10)] * 5))
        out = rc.report(v)
        self.assertIn("**-60.0**", out)
        self.assertTrue(v["pass"])

    def test_unpaired_seeds_are_left_out(self):
        b, c = sides(V3)
        del c[4]
        self.assertEqual(rc.verdict(b, c)["seeds"], [0, 1, 2, 3])


class Inputs(unittest.TestCase):
    def test_seeds(self):
        self.assertEqual(rc.parse_seeds("0-4"), [0, 1, 2, 3, 4])
        self.assertEqual(rc.parse_seeds("5-9"), [5, 6, 7, 8, 9])
        self.assertEqual(rc.parse_seeds("0,2,7"), [0, 2, 7])
        with self.assertRaises(SystemExit):
            rc.parse_seeds("3")

    def test_planner_names_must_exist(self):
        self.assertEqual(rc.planner_overrides('{"MIN_PROFIT": 1.2}'), {"MIN_PROFIT": 1.2})
        for bad in ('{"MIN_PROFT": 1.2}', '{"min_profit": 1.2}', "[1]", "nope"):
            with self.assertRaises(SystemExit, msg=bad):
                rc.planner_overrides(bad)

    def test_identical_sides_refused(self):
        with self.assertRaises(SystemExit):
            rc.main(["--params", "{}", "--planner", "{}"])


if __name__ == "__main__":
    unittest.main()
