"""FL-296: planner replays give the same answer for the same seed, however busy the machine is.

With a short time limit, a busy machine stops HiGHS at a different point each run, so identical code scored -41 to +107
across seeds. Replays now set optimise.SOLVE_TIME_CAP: every solve runs to its 0.1% gap on one thread (deterministic),
with the cap only as a safety net, and optimise.TIME_STOPS counts any solve the clock still stopped so the report can
say when a run may not repeat. The live build leaves SOLVE_TIME_CAP at None and keeps each call's own limit."""
import os, sys, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, HERE)
import optimise  # noqa: E402
import replay_compare as rc  # noqa: E402
import strategy_replay as sr  # noqa: E402
from test_necessary_hit import setup, GWS  # noqa: E402


class SolveTimeCap(unittest.TestCase):
    def setUp(self):
        self.keep = (optimise.SOLVE_TIME_CAP, optimise.TIME_STOPS[0])
        self.players, self.squad, self.sell, self.bank = setup(0)

    def tearDown(self):
        optimise.SOLVE_TIME_CAP, optimise.TIME_STOPS[0] = self.keep

    def limits_used(self, **kw):
        seen = []
        real = optimise.pulp.HiGHS

        def spy(**args):
            seen.append(args["timeLimit"])
            return real(**args)
        with mock.patch.object(optimise.pulp, "HiGHS", spy):
            optimise.solve(self.players, self.squad, self.sell, self.bank, 1, GWS, max_hits=0, **kw)
        return seen

    def test_live_build_keeps_each_calls_own_limit(self):
        self.assertIsNone(optimise.SOLVE_TIME_CAP)     # the module default the live build runs with
        self.assertEqual(self.limits_used(time_limit=7), [7])

    def test_replay_cap_replaces_the_calls_limit(self):
        optimise.SOLVE_TIME_CAP = 300.0
        self.assertEqual(self.limits_used(time_limit=5), [300.0])

    def test_a_solve_the_clock_stops_is_counted(self):
        optimise.TIME_STOPS[0] = 0
        optimise.SOLVE_TIME_CAP = 1e-6                  # stops before any plan: solve() says so and returns None
        self.assertIsNone(optimise.solve(self.players, self.squad, self.sell, self.bank, 1, GWS, max_hits=0))
        self.assertEqual(optimise.TIME_STOPS[0], 1)

    def test_a_finished_solve_is_not_counted_and_repeats(self):
        optimise.TIME_STOPS[0] = 0
        optimise.SOLVE_TIME_CAP = 300.0
        one = optimise.solve(self.players, self.squad, self.sell, self.bank, 1, GWS, max_hits=0)
        two = optimise.solve(self.players, self.squad, self.sell, self.bank, 1, GWS, max_hits=0)
        self.assertEqual(optimise.TIME_STOPS[0], 0)
        self.assertEqual(one["weeks"], two["weeks"])

    def test_replay_default_cap_is_a_safety_net(self):
        self.assertGreaterEqual(sr.REPLAY_TIME_CAP, 60)   # well above the longest measured solve (22.5 s)


class StopsInTheCompareReport(unittest.TestCase):
    SD = {"planner": {}, "chip_plan": "off", "plan_gws": 5, "params": {}}

    def test_cap_passed_to_the_replay_only_when_given(self):
        self.assertNotIn("--time-cap", rc.replay_cmd(self.SD, 0, "none", 150, "c", "o"))
        cmd = rc.replay_cmd(self.SD, 0, "none", 150, "c", "o", time_cap=120.0)
        self.assertEqual(cmd[-4:-2], ["--time-cap", "120.0"])

    def test_pick_reaches_the_replay_default_app(self):
        """FL-304: the judging replay plays each strategy the way the site picks its plan unless told otherwise."""
        self.assertEqual(rc.replay_cmd(self.SD, 0, "none", 150, "c", "o")[-2:], ["--pick", "app"])
        self.assertEqual(rc.replay_cmd(self.SD, 0, "none", 150, "c", "o", pick="best")[-2:], ["--pick", "best"])

    def test_missing_stop_count_fails_loudly(self):
        with self.assertRaises(KeyError):          # a JSON from before FL-296 is never read as zero stops
            rc.time_stops({"2024-25": {}})
        self.assertEqual(rc.time_stops({"time_stops": 3}), 3)

    def test_no_stops_says_the_runs_repeat(self):
        note = rc.stops_note({"base": {0: 0, 1: 0}, "cand": {0: 0, 1: 0}})
        self.assertTrue(note.startswith("Solves stopped by the clock: none"), note)

    def test_any_stop_is_a_warning_naming_the_run(self):
        note = rc.stops_note({"base": {0: 0, 1: 0}, "cand": {0: 0, 1: 2}})
        self.assertTrue(note.startswith("WARNING"), note)
        self.assertIn("cand seed 1", note)
        self.assertIn("base 0, cand 2", note)


if __name__ == "__main__":
    unittest.main()
