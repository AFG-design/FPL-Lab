"""FL-299: the replay reports each strategy's risk against the field, not only its season points.

Play safe and Chase rank exist to change rank, so they are told apart from Balanced by risk (GLOSSARY: how far your
score swings away from the field's). The replay teams beat the field by ~16 points a week, so counting weeks below the
field (or seasons finished above it) reads ~0 / always; the swing is measured around the strategy's own usual lead:
weekly spread, weeks 15+ below / above that lead, and the worst / best 5-GW run against it."""
import os, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import strategy_replay as sr  # noqa: E402
import replay_compare as rc  # noqa: E402


def team(real, field):
    return {"real": real, "field": field, "proj": [0.0] * len(real), "gws": list(range(5, 5 + len(real))),
            "hits": 0, "moves": 0}


class RiskInTheReplaySummary(unittest.TestCase):
    def test_runs_are_measured_around_the_strategys_own_lead(self):
        # lead over the field: 10 every week except a 5-week slump of 0 and a 5-week surge of 20
        lead = [10] * 5 + [0] * 5 + [10] * 5 + [20] * 5 + [10] * 5
        s = sr.summary({"balanced": team([50 + x for x in lead], [50] * len(lead))})["balanced"]
        self.assertEqual(s["risk"]["slump"], -50.0)          # five weeks, each 10 below the usual lead of 10
        self.assertEqual(s["risk"]["surge"], +50.0)
        self.assertEqual(s["vs_field_by_gw"], [float(x) for x in lead])

    def test_steady_lead_has_no_risk_even_far_above_the_field(self):
        s = sr.summary({"safe": team([80] * 10, [50] * 10)})["safe"]
        self.assertEqual((s["risk"]["slump"], s["risk"]["surge"], s["spread"], s["red"], s["green"]), (0, 0, 0, 0, 0))

    def test_a_season_shorter_than_a_run_has_no_run_measure(self):
        s = sr.summary({"chase": team([60, 40, 70], [50, 50, 50])})["chase"]
        self.assertIsNone(s["risk"]["slump"])               # said out loud, not a made-up number
        self.assertIsNone(s["risk"]["surge"])


class RiskInTheCompareReport(unittest.TestCase):
    RES = {"2024-25": {"balanced": {"real": 2000, "spread": 13.0, "red": 4, "green": 5,
                                    "risk": {"slump": -60.0, "surge": 70.0}},
                       "chase": {"real": 1990, "spread": 15.0, "red": 6, "green": 8,
                                 "risk": {"slump": -80.0, "surge": 90.0}}}}

    def test_points_and_risk_read_from_one_result(self):
        cells = [("2024-25", "balanced"), ("2024-25", "chase")]
        pts, risk = rc.read_result(self.RES, cells)
        self.assertEqual(pts, {("2024-25", "balanced"): 2000, ("2024-25", "chase"): 1990})
        self.assertEqual(risk[("2024-25", "chase")], {"spread": 15.0, "red": 6, "green": 8, "slump": -80.0, "surge": 90.0})

    def test_missing_risk_fails_loudly(self):
        res = {"2024-25": {"balanced": {"real": 2000}}}
        with self.assertRaises(KeyError):
            rc.read_result(res, [("2024-25", "balanced")])

    def test_risk_table_averages_over_seeds_per_side(self):
        cells = [("2024-25", "balanced"), ("2024-25", "chase")]
        one = rc.read_result(self.RES, cells)[1]
        two = {c: dict(r, spread=r["spread"] + 2) for c, r in one.items()}
        table = rc.risk_table({"base": {0: one, 1: two}}, cells)
        self.assertIn("| base | 2024-25 | chase | 16.0 | 6.0 | 8.0 | −80 | +90 |", table)

    def test_strategies_can_include_play_safe(self):
        self.assertEqual(rc.cells_for(rc.parse_modes("balanced,safe,chase")),
                         [(s, m) for s in rc.SEASONS for m in ("balanced", "safe", "chase")])
        self.assertEqual(rc.cells_for(rc.parse_modes(None)), rc.CELLS)   # default unchanged: Balanced and Chase

    def test_unknown_strategy_fails_loudly(self):
        with self.assertRaises(SystemExit):
            rc.parse_modes("balanced,wild")


if __name__ == "__main__":
    unittest.main()
