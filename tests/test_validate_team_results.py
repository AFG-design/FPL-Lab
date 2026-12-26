"""validate.check_team_results: matches still being played, or finished without xG, are reported (FL-378)."""
import unittest

import validate


class TeamResults(unittest.TestCase):
    def warnings(self, *trend):
        out = []
        validate.check_team_results({"meta": {"cur_gw": 17}, "teams": {"2": {"short": "AVL", "trend": list(trend)}}}, out)
        return out

    def test_finished_and_live_now_pass(self):
        self.assertEqual(self.warnings({"gw": 16, "xgf": 1.4, "xga": 1.4}, {"gw": 17, "xgf": 0.0, "xga": 0.0, "live": True},
                                       {"gw": 15, "xgf": 0.0, "xga": 0.6}), [])

    def test_missing_results_pass(self):
        for D in ({}, {"teams": {"2": {"short": "AVL"}}}):
            out = []
            validate.check_team_results(D, out)
            self.assertEqual(out, [])

    def test_a_live_mark_left_from_an_earlier_gameweek_is_reported(self):
        got = self.warnings({"gw": 15, "xgf": 0.0, "xga": 0.0, "live": True})
        self.assertEqual(len(got), 1)
        self.assertIn("AVL: the GW15 match is still marked", got[0])

    def test_a_finished_match_without_xg_is_reported(self):
        got = self.warnings({"gw": 16, "xgf": 0.0, "xga": 0.0})
        self.assertEqual(len(got), 1)
        self.assertIn("no xG yet", got[0])


if __name__ == "__main__":
    unittest.main()
