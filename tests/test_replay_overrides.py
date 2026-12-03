"""FL-297: tools/replay_compare.py's planner overrides reach the functions that use them, and the replay can change
plan length and chip handling per side.

Before FL-297, --planner set optimise.DECAY (etc.) after solve() had already bound its keyword defaults, so the
override was silently ignored and the replay judged the unchanged planner."""
import importlib.util, os, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import replay_compare as rc  # noqa: E402


def fresh_optimise():
    """A private copy of optimise.py, so overrides in one test can't leak into the real module or another test."""
    spec = importlib.util.spec_from_file_location("optimise_copy", os.path.join(ROOT, "optimise.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class PlannerOverridesReachTheFunctions(unittest.TestCase):
    def test_solve_uses_overridden_decay_and_bench_weights(self):
        op = fresh_optimise()
        rc.apply_planner(op, {"DECAY": 0.8, "BENCH_W": 0.2, "GK_BENCH_W": 0.05, "WC_BENCH_W": 0.5,
                              "HIT": 6, "MAX_MOVES_WEEK": 3})
        d = op.solve.__kwdefaults__
        self.assertEqual((d["decay"], d["bench_w"], d["gk_bench_w"], d["wc_bench_w"], d["hit"], d["max_moves_week"]),
                         (0.8, 0.2, 0.05, 0.5, 6, 3))

    def test_banked_free_transfer_value_follows_ft_value(self):
        op = fresh_optimise()
        rc.apply_planner(op, {"FT_SCALE": None, "FT_VALUE": 2.0})
        self.assertEqual(op.ft_bonus(3), 6.0)
        self.assertEqual(op.solve.__kwdefaults__["ft_value"], 2.0)

    def test_recommended_plan_margin_follows_min_profit(self):
        op = fresh_optimise()
        plans = {"roll": {"vs_roll": 0.0}, "one": {"vs_roll": 1.5}}
        self.assertEqual(op.recommended(plans)["balanced"], "one")      # 1.5 clears the default margin of 1.1
        rc.apply_planner(op, {"MIN_PROFIT": 2.0})
        self.assertEqual(op.recommended(plans)["balanced"], "roll")     # but not a margin of 2.0

    def test_every_constant_used_as_a_default_is_rebound(self):
        """Any optimise.py setting a function takes as a default (now or added later) follows an override."""
        op = fresh_optimise()
        links = rc.default_links(op)
        self.assertIn(("solve", "decay", "DECAY"), links)
        for func, param, const in links:
            op = fresh_optimise()
            rc.apply_planner(op, {const: 0.123})
            f = getattr(op, func)
            got = (f.__kwdefaults__ or {}).get(param)
            if got is None:
                import inspect
                got = inspect.signature(f).parameters[param].default
            self.assertEqual(got, 0.123, f"{func}({param}=...) still uses the old {const}")


class PerSideReplayOptions(unittest.TestCase):
    SIDE = {"params": {}, "planner": {}, "chip_plan": "off", "plan_gws": 5}

    def test_command_carries_chips_chip_plan_and_plan_length(self):
        cmd = rc.replay_cmd(dict(self.SIDE, chip_plan="horizon", plan_gws=6), seed=3, chips="solver",
                            sim=150, cache_dir="c", out="o")
        joined = " ".join(cmd)
        self.assertIn("--chips solver", joined)
        self.assertIn("--chip-plan horizon", joined)
        self.assertIn("--plan-gws 6", joined)
        self.assertIn("--seed 3", joined)

    def test_sides_differing_only_in_plan_length_are_compared(self):
        self.assertNotEqual(rc.side({}, {}, "off", 5), rc.side({}, {}, "off", 6))

    def test_identical_sides_still_refused(self):
        with self.assertRaises(SystemExit):
            rc.main(["--plan-gws", "6", "--base-plan-gws", "6"])

    def test_bad_chip_plan_and_plan_length_fail_loudly(self):
        for argv in (["--chip-plan", "nonsense"], ["--plan-gws", "0"], ["--chips", "all"]):
            with self.assertRaises(SystemExit, msg=argv):
                rc.main(argv)


class ReplayPlanLength(unittest.TestCase):
    def setUp(self):
        import strategy_replay
        self.sr = strategy_replay
        self.keep = strategy_replay.H

    def tearDown(self):
        self.sr.H = self.keep

    def test_default_plan_length_keeps_existing_cache_names(self):
        self.sr.H = 5
        self.assertEqual(self.sr._plan_tag(), "")

    def test_other_plan_length_gets_its_own_cache(self):
        self.sr.H = 6
        self.assertEqual(self.sr._plan_tag(), "_h6")


if __name__ == "__main__":
    unittest.main()
