import unittest
from unittest.mock import patch
import backtest


class TestBacktestTopXpBands(unittest.TestCase):
    def test_projected_xp_bands_cumulative_and_empty_omitted(self):
        ctx = {
            "elements": {
                1: {"element_type": 4, "now_cost": 140},
                2: {"element_type": 3, "now_cost": 80},
                3: {"element_type": 2, "now_cost": 45},
            },
            "pstats": {
                1: {4: {"minutes": 90}},
                2: {4: {"minutes": 90}},
                3: {4: {"minutes": 90}},
            },
            "pts_gw": {
                1: {5: 8},
                2: {5: 4},
                3: {5: 2},
            },
        }
        fake_res = {
            "players": {
                1: {"xp": {5: 5.5}, "has_prior": True},
                2: {"xp": {5: 3.8}, "has_prior": True},
                3: {"xp": {5: 2.1}, "has_prior": False},
            }
        }
        with patch.object(backtest, "project", return_value=fake_res):
            seg = backtest.segments(ctx, [5])

        pxp = seg["Projected xP"]
        self.assertEqual(pxp["xP >= 3.5"]["n"], 2)
        self.assertAlmostEqual(pxp["xP >= 3.5"]["bias"], ((5.5 - 8) + (3.8 - 4)) / 2, places=10)
        self.assertEqual(pxp["xP >= 5.0"]["n"], 1)
        self.assertAlmostEqual(pxp["xP >= 5.0"]["bias"], 5.5 - 8, places=10)

        # When no player reaches 5.0+, xP >= 5.0 is omitted cleanly (no zero-division)
        fake_low = {
            "players": {
                1: {"xp": {5: 4.0}, "has_prior": True},
                2: {"xp": {5: 2.0}, "has_prior": True},
                3: {"xp": {5: 1.5}, "has_prior": False},
            }
        }
        with patch.object(backtest, "project", return_value=fake_low):
            seg_low = backtest.segments(ctx, [5])
        self.assertIn("xP >= 3.5", seg_low["Projected xP"])
        self.assertNotIn("xP >= 5.0", seg_low["Projected xP"])


if __name__ == "__main__":
    unittest.main()
