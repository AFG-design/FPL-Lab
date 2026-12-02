"""backtest.py --bucketed: the segment breakdown (position, price, xP band, position x xP band, top 30) for past
seasons, and --compare on two --bucketed --json files, per season, with the projection-picked segments paired."""
import io, json, os, sys, tempfile, unittest
from contextlib import redirect_stdout
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import backtest  # noqa: E402

EMPTY = {"minutes": [], "team_cs": [], "player_cs": [], "ga": [], "xp_by_gw": {}}


def obs(rows):
    """rows: (gw, pid, pos, cost, xp, actual)"""
    o = dict(EMPTY, seg_rows=[list(r) for r in rows])
    o["xp_by_gw"] = {}
    for k, pid, _, _, x, a in rows:
        o["xp_by_gw"].setdefault(k, []).append((pid, x, a))
    return o


ROWS = [(4, 1, "FWD", 80, 3.5, 5), (4, 2, "FWD", 60, 1.0, 1), (4, 3, "DEF", None, 2.5, 2), (5, 1, "FWD", 80, 5.5, 2)]


class BucketedSegments(unittest.TestCase):
    def test_groups_and_values(self):
        seg = backtest.bucketed_segments(ROWS_AS_LISTS := [list(r) for r in ROWS])
        self.assertEqual(seg["Position"]["FWD"]["n"], 3)
        self.assertAlmostEqual(seg["Position"]["FWD"]["bias"], ((3.5 - 5) + (1.0 - 1) + (5.5 - 2)) / 3)
        self.assertEqual(seg["Position x xP band"]["FWD 3–4"]["n"], 1)
        self.assertEqual(seg["Position x xP band"]["FWD 5+"]["n"], 1)
        self.assertEqual(seg["Price (at arrival)"]["unknown"]["n"], 1)   # no price: its own bucket, not guessed
        self.assertEqual(seg["Projected xP"]["xP >= 5.0"]["n"], 1)
        self.assertEqual(seg["Top 30 projected"]["top 30 each GW"]["n"], 4)
        self.assertNotIn("Gameweek", seg)
        self.assertEqual(ROWS_AS_LISTS, [list(r) for r in ROWS])

    def test_eval_reports_segments_per_season_and_pooled(self):
        data = {"2024-25": obs(ROWS), "2025-26": obs(ROWS)}
        rep = backtest.bucketed_eval(seasons=("2024-25", "2025-26"), collector=lambda s, params=None, gws=None: data[s])
        self.assertEqual(rep["seasons"]["2024-25"]["segments"]["Position"]["FWD"]["n"], 3)
        self.assertEqual(rep["pooled"]["segments"]["Position"]["FWD"]["n"], 6)
        self.assertEqual(len(rep["rows"]["2025-26"]), 4)

    def test_old_collector_without_seg_rows_says_so(self):
        rep = backtest.bucketed_eval(seasons=("2024-25",), collector=lambda s, params=None, gws=None: dict(EMPTY))
        self.assertIsNone(rep["seasons"]["2024-25"]["segments"])
        out = io.StringIO()
        with redirect_stdout(out):
            backtest.print_bucketed(rep)
        self.assertIn("no segment rows", out.getvalue())

    def test_compare_bucketed_files_per_season_paired(self):
        base = {"2024-25": obs(ROWS)}
        moved = [(4, 1, "FWD", 80, 3.5, 5), (4, 2, "FWD", 60, 1.0, 1), (4, 3, "DEF", None, 2.5, 2), (5, 1, "FWD", 80, 9.5, 2)]
        new = {"2024-25": obs(moved)}
        ra = backtest.bucketed_eval(seasons=("2024-25",), collector=lambda s, params=None, gws=None: base[s])
        rb = backtest.bucketed_eval(seasons=("2024-25",), collector=lambda s, params=None, gws=None: new[s])
        with tempfile.TemporaryDirectory() as d:
            pa, pb = os.path.join(d, "a.json"), os.path.join(d, "b.json")
            json.dump(ra, open(pa, "w")); json.dump(rb, open(pb, "w"))
            out = io.StringIO()
            with redirect_stdout(out), patch.object(backtest, "COMPARE_N", 1):
                flagged = backtest.compare(pa, pb)
        text = out.getvalue()
        self.assertIn("2024-25", text)
        self.assertIn("paired on the base run's members", text)
        self.assertIn("Projected xP / xP >= 5.0", text)
        self.assertGreater(flagged, 0)

    def test_position_band_churn_alone_does_not_trip(self):
        # Player 2 is lifted from FWD 0–2 into FWD 3–4; player 1, already in FWD 3–4, is unchanged.
        base_rows = [(4, 1, "FWD", 80, 3.5, 5), (4, 2, "FWD", 60, 1.0, 1)]
        new_rows = [(4, 1, "FWD", 80, 3.5, 5), (4, 2, "FWD", 60, 3.9, 1)]
        ra = backtest.bucketed_eval(seasons=("2024-25",), collector=lambda s, params=None, gws=None: obs(base_rows))
        rb = backtest.bucketed_eval(seasons=("2024-25",), collector=lambda s, params=None, gws=None: obs(new_rows))
        with tempfile.TemporaryDirectory() as d:
            pa, pb = os.path.join(d, "a.json"), os.path.join(d, "b.json")
            json.dump(ra, open(pa, "w")); json.dump(rb, open(pb, "w"))
            out = io.StringIO()
            with redirect_stdout(out), patch.object(backtest, "COMPARE_N", 1):
                backtest.compare(pa, pb)
        flagged_line = out.getvalue().split("past the limits")[-1]
        self.assertNotIn("FWD 3–4", flagged_line)
        self.assertIn("FWD 0–2", flagged_line)   # player 2's own band really got worse (1.0 -> 3.9 vs 1 real)


if __name__ == "__main__":
    unittest.main()
