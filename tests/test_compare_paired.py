"""--compare scores the projection-picked segments (Top 30 projected, Projected xP bands) on the base run's members in
both runs, so a rescale that only pulls more players into a band is not reported as that band getting worse."""
import io, json, os, sys, tempfile, unittest
from contextlib import redirect_stdout
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import backtest  # noqa: E402

CTX = {"elements": {i: {"element_type": 4, "now_cost": 80} for i in range(1, 5)},
       "pstats": {i: {4: {"minutes": 90}} for i in range(1, 5)},
       "pts_gw": {1: {5: 6}, 2: {5: 2}, 3: {5: 2}, 4: {5: 1}}}


def run(xps):
    rows = []
    res = {"players": {i: {"xp": {5: x}, "has_prior": True} for i, x in xps.items()}}
    with patch.object(backtest, "project", return_value=res):
        seg = backtest.segments(CTX, [5], rows_out=rows)
    return {"headline": {"n": 4, "mae": 1, "rmse": 1, "corr": 0.5, "bias": 0}, "segments": seg, "rows": rows}


def compare(a, b):
    with tempfile.TemporaryDirectory() as d:
        pa, pb = os.path.join(d, "a.json"), os.path.join(d, "b.json")
        json.dump(a, open(pa, "w")); json.dump(b, open(pb, "w"))
        out = io.StringIO()
        with redirect_stdout(out), patch.object(backtest, "COMPARE_N", 1):
            flagged = backtest.compare(pa, pb)
    return flagged, out.getvalue()


class ComparePaired(unittest.TestCase):
    def test_segments_records_rows(self):
        r = run({1: 5.5, 2: 3.0, 3: 2.0, 4: 1.0})
        self.assertEqual(sorted(tuple(x) for x in r["rows"]), [(5, 1, 5.5, 6), (5, 2, 3.0, 2), (5, 3, 2.0, 2), (5, 4, 1.0, 1)])

    def test_membership_churn_alone_does_not_trip(self):
        # Player 1 stays at 5.5 (bias -0.5). The rescale lifts players 2 and 3 (who scored 2) over 5.0, which by run
        # membership moves the band's bias from -0.5 to +2.0. On the base members nothing changed.
        base = run({1: 5.5, 2: 3.0, 3: 3.0, 4: 1.0})
        new = run({1: 5.5, 2: 5.2, 3: 5.2, 4: 1.0})
        flagged, out = compare(base, new)
        self.assertNotIn("xP >= 5.0 (", out.split("past the limits")[-1])
        self.assertIn("paired on the base run's members", out)

    def test_real_worsening_on_the_same_players_still_trips(self):
        base = run({1: 5.5, 2: 3.0, 3: 3.0, 4: 1.0})
        new = run({1: 9.0, 2: 3.0, 3: 3.0, 4: 1.0})   # player 1 over-projected by 3 instead of under by 0.5
        flagged, out = compare(base, new)
        self.assertIn("Projected xP / xP >= 5.0", out)

    def test_files_without_rows_say_membership_is_per_run(self):
        base, new = run({1: 5.5, 2: 3.0, 3: 3.0, 4: 1.0}), run({1: 5.5, 2: 5.2, 3: 5.2, 4: 1.0})
        del base["rows"]
        _, out = compare(base, new)
        self.assertIn("each run's own members", out)


if __name__ == "__main__":
    unittest.main()
