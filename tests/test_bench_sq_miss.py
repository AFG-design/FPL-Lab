"""FL-289: bench.py's pooled squared-miss interval for the accuracy-change route (docs/model-changes.md, ADR 0001)."""
import os, sys, unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bench  # noqa: E402


def rows(shift):
    # 12 gameweeks x 3 players; real points 6, 2, 1; the base forecasts 3 for everyone
    return {g: [(1, "FWD", 3.0 + shift, 6.0), (2, "MID", 3.0 + shift, 2.0), (3, "DEF", 3.0, 1.0)] for g in range(1, 13)}


def run(shift):
    res = {s: {"current model": bench.score(rows(0.0)), "candidate": bench.score(rows(shift))} for s in bench.POOL}
    for s in bench.POOL:
        for v in res[s].values():
            v["_scores"] = {}
    with patch.object(bench, "scores_ci", return_value={}), patch.object(bench, "fmt_scores_ci", return_value=[]):
        bench.pooled(res, ["current model", "candidate"], quiet=True)
    return res["_pooled"]["candidate"]["sq_miss"]


class PooledSquaredMiss(unittest.TestCase):
    def test_score_keeps_per_gw_squared_miss(self):
        m = bench.score(rows(0.0))
        self.assertEqual(m["_per"]["sse"][1], ((3 - 6) ** 2 + (3 - 2) ** 2 + (3 - 1) ** 2, 3))

    def test_difference_is_per_player_week_and_signed(self):
        # +0.5 on two players: (2.5^2 - 3^2) + (1.5^2 - 1^2) = -2.75 + 1.25 = -1.5 per GW over 3 player-weeks
        est, lo, hi, n = run(0.5)
        self.assertAlmostEqual(est, -0.5)
        self.assertEqual(n, 2 * 12 * 3)
        self.assertAlmostEqual(lo, -0.5); self.assertAlmostEqual(hi, -0.5)   # same every GW: no spread

    def test_worse_candidate_is_positive(self):
        est, _, _, _ = run(-1.0)
        self.assertGreater(est, 0)


if __name__ == "__main__":
    unittest.main()
