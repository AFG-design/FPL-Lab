"""FL-253: unit tests for Wildcard bench weight (WC_BENCH_W = 1.0 on week wc_week + 1)."""
import os
import random
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

from wildcard_fixture import bench_tradeoff

import optimise
import strategy_replay as sr
import validate


def _synthetic_league():
    rng = random.Random(19)
    pos = ["GKP"] * 10 + ["DEF"] * 25 + ["MID"] * 25 + ["FWD"] * 15
    gws = [10, 11, 12, 13, 14]
    players = {}
    for k, p in enumerate(pos, start=1):
        base = rng.uniform(1.5, 6.0)
        players[k] = {
            "pos": p, "team": 1 + k % 15,
            "price": round(4.0 + base * 1.1, 1),
            "xp": {g: round(max(0.0, base + rng.uniform(-1.0, 1.0)), 2) for g in gws},
            "ok": True,
            "p10": {g: 0.1 for g in gws},
            "nailed": 100,
        }
    squad = [1, 2] + [11 + i for i in range(5)] + [36 + i for i in range(5)] + [61 + i for i in range(3)]
    for i in squad:
        players[i]["xp"] = {g: 1.0 for g in gws}
        players[i]["price"] = 4.5
    return players, squad, gws


class WcBenchWeightTest(unittest.TestCase):
    def test_constant_and_planner_settings(self):
        self.assertEqual(optimise.WC_BENCH_W, 1.0)
        self.assertEqual(optimise.planner_settings(5)["wc_bench_w"], 1.0)

    def test_validation_rejects_bad_wc_bench_w_and_wc_week(self):
        players, squad, gws = _synthetic_league()
        for bad_w in (True, False, -0.1, 1.1, float("nan"), float("inf"), "1.0"):
            with self.assertRaises(ValueError, msg=f"expected ValueError for wc_bench_w={bad_w!r}"):
                optimise.solve(players, squad, {}, 2.0, 1, gws, wc_week=0, wc_bench_w=bad_w)
        for bad_idx in (True, -1, len(gws), 1.5, "0"):
            with self.assertRaises(ValueError, msg=f"expected ValueError for wc_week={bad_idx!r}"):
                optimise.solve(players, squad, {}, 2.0, 1, gws, wc_week=bad_idx)

    def test_non_wildcard_solves_unchanged(self):
        players, squad, gws = _synthetic_league()
        r_a = optimise.solve(players, squad, {}, 5.0, 1, gws, max_hits=0, wc_week=None, wc_bench_w=0.1, time_limit=15)
        r_b = optimise.solve(players, squad, {}, 5.0, 1, gws, max_hits=0, wc_week=None, wc_bench_w=1.0, time_limit=15)
        self.assertEqual(r_a["value"], r_b["value"])
        self.assertEqual([w["xi"] for w in r_a["weeks"]], [w["xi"] for w in r_b["weeks"]])
        self.assertEqual([w["bench"] for w in r_a["weeks"]], [w["bench"] for w in r_b["weeks"]])

    def test_wildcard_builds_stronger_week1_bench_and_keeps_plain_value(self):
        players, squad, gws = bench_tradeoff()
        r_old = optimise.solve(players, squad, {}, 2.0, 1, gws, hit=0, ft_value=0, ft_scale=None,
                               max_moves_week=15, freeze_after=1, wc_week=0, wc_bench_w=0.1, time_limit=20)
        r_new = optimise.solve(players, squad, {}, 2.0, 1, gws, hit=0, ft_value=0, ft_scale=None,
                               max_moves_week=15, freeze_after=1, wc_week=0, wc_bench_w=1.0, time_limit=20)
        bench1_old = sum(players[i]["xp"][gws[1]] for i in r_old["weeks"][1]["bench"])
        bench1_new = sum(players[i]["xp"][gws[1]] for i in r_new["weeks"][1]["bench"])
        self.assertGreater(bench1_new, bench1_old + 2.0)
        # VALUE must stay plain XI + captain xP (never inflating value with bench xP)
        xi_cap = round(sum(w["xp"] for w in r_new["weeks"]), 2)
        self.assertAlmostEqual(r_new["value"], xi_cap, places=2)

    def test_bb_timing_preserved_after_wildcard(self):
        """FL-253 preserves existing Bench Boost timing: playing WC on k does not force BB on k+1."""
        players, squad, gws = _synthetic_league()
        # Give bench modest xP (< 11.0 + 0.25 * weeks_left) so BB should NOT trigger on GW11
        for i in squad:
            players[i]["xp"] = {g: 2.0 for g in gws}
        base_plan = optimise.solve(players, squad, {}, 0.0, 1, gws[1:], max_hits=0, time_limit=10)
        sell = {i: players[i]["price"] for i in squad}
        avail = {"BB": (1, 19)}
        cid, _ = sr.choose_chip(
            "solver", gws[1], players, gws[1:], squad, sell, 0.0, 1, base_plan,
            avail, {}, {}, prev_wc_gw=gws[0], wc_bench_w=optimise.WC_BENCH_W,
        )
        self.assertIsNone(cid)

    def test_validate_rejects_missing_or_invalid_wc_bench_w(self):
        import contextlib
        import io
        import json
        import tempfile

        rules = {
            **optimise.planner_settings(5),
            "ft_value": optimise.FT_VALUE,
            "recommend_margin": optimise.RECOMMEND_MARGIN,
            "min_profit": optimise.MIN_PROFIT,
            "tie": optimise.TIE,
        }
        base_D = {
            "meta": {"next_gw": 10},
            "players": [],
            "plans": {"roll": {"value": 10.0, "xp_total": 10.0, "ft_left": 1, "vs_roll": 0.0,
                               "vs_balanced": 0.0, "vs_none": 0.0, "weeks": []}},
            "recommended": {"balanced": "roll"},
            "plan_rules": dict(rules),
        }

        def run_validate(doc):
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
                json.dump(doc, tf)
                path = tf.name
            try:
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = validate.main(path)
                return rc, buf.getvalue()
            finally:
                os.unlink(path)

        # Missing wc_bench_w -> error
        d_miss = {**base_D, "plan_rules": {k: v for k, v in rules.items() if k != "wc_bench_w"}}
        rc, out = run_validate(d_miss)
        self.assertNotEqual(rc, 0)
        self.assertIn("wc_bench_w", out)
        # Out-of-range or bool wc_bench_w -> error
        for bad in (1.5, -0.1, True):
            d_bad = {**base_D, "plan_rules": {**rules, "wc_bench_w": bad}}
            rc, out = run_validate(d_bad)
            self.assertNotEqual(rc, 0, f"expected nonzero rc for {bad!r}")
            self.assertIn("wc_bench_w", out)


if __name__ == "__main__":
    unittest.main()
