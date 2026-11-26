"""Unit tests for backup-GK bench weight (GK_BENCH_W = 0.02) in optimise.solve."""
import math
import unittest
import optimise


def _fixture():
    """15-man squad with a strong starting GK (4.5 xP) and a £4.0m non-playing backup GK (0.0 xP),
    plus a £4.0m playing backup GK candidate (pid=16, 4.0 xP/wk) over 4 GWs."""
    gws = [11, 12, 13, 14]
    players = {}
    players[1] = {"pos": "GKP", "team": 1, "price": 5.0, "xp": {g: 4.5 for g in gws}, "ok": True}
    players[2] = {"pos": "GKP", "team": 2, "price": 4.0, "xp": {g: 0.0 for g in gws}, "ok": True}
    for i in range(3, 8):
        players[i] = {"pos": "DEF", "team": i, "price": 5.0, "xp": {g: 4.0 for g in gws}, "ok": True}
    for i in range(8, 13):
        players[i] = {"pos": "MID", "team": i, "price": 6.5, "xp": {g: 5.0 for g in gws}, "ok": True}
    for i in range(13, 16):
        players[i] = {"pos": "FWD", "team": i, "price": 7.0, "xp": {g: 5.5 for g in gws}, "ok": True}
    # Playing backup GK at same £4.0m price: 4.0 xP/wk * (1 + 0.9 + 0.81 + 0.729) = 13.76 decayed xP.
    # With ft0=1 over 4 GWs, 0 moves -> 5 FTs vs 1 move -> 4 FTs (marginal FT value = 1.25):
    # At flat bench_w=0.10: +1.38 > 1.25 -> wastes a FT upgrading backup GK!
    # At gk_bench_w=0.02: +0.28 < 1.25 -> keeps backup GK and banks the FT!
    players[16] = {"pos": "GKP", "team": 16, "price": 4.0, "xp": {g: 4.0 for g in gws}, "ok": True}
    return players, list(range(1, 16)), gws


class GkBenchWeightTest(unittest.TestCase):
    def test_validation_rejects_bad_gk_bench_w(self):
        players, squad, gws = _fixture()
        for bad in (-0.1, 1.1, True, False, float("nan"), float("inf"), "0.02"):
            with self.assertRaises(ValueError):
                optimise.solve(players, squad, {}, 0.0, 1, gws, gk_bench_w=bad)

    def test_default_stops_wasting_ft_on_backup_gk(self):
        players, squad, gws = _fixture()
        # With ft0=1 over 5 GWs, 0 moves ends at 5 FTs vs 1 move ends at 4 FTs (marginal FT value = 1.25).
        flat = optimise.solve(players, squad, {}, 0.0, 1, gws, max_hits=0, gk_bench_w=optimise.BENCH_W)
        low_gk = optimise.solve(players, squad, {}, 0.0, 1, gws, max_hits=0)  # default GK_BENCH_W = 0.02
        self.assertIsNotNone(flat)
        self.assertIsNotNone(low_gk)
        flat_ins = [i for w in flat["weeks"] for i in w["in"]]
        low_ins = [i for w in low_gk["weeks"] for i in w["in"]]
        self.assertIn(16, flat_ins, "flat 0.10 bench_w should spend a FT on the backup GK")
        self.assertNotIn(16, low_ins, "gk_bench_w=0.02 should NOT waste a FT on the backup GK")

    def test_bb_week_still_values_backup_gk_at_full_weight(self):
        players, squad, gws = _fixture()
        bb = optimise.solve(players, squad, {}, 0.0, 1, gws, max_hits=0, bb_week=1)
        self.assertIsNotNone(bb)
        # On BB GW12, backup GK 16 gives +3.8 real points -> worth the FT even with gk_bench_w=0.02!
        sq_w1 = set(bb["weeks"][1]["xi"]) | set(bb["weeks"][1]["bench"])
        self.assertIn(16, sq_w1)

    def test_planner_settings_exports_gk_bench_w(self):
        s = optimise.planner_settings(5)
        self.assertEqual(s["gk_bench_w"], optimise.GK_BENCH_W)


if __name__ == "__main__":
    unittest.main()
