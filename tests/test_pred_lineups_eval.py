"""FL-321: the rules of the predicted line-ups test (tools/pred_lineups_eval.py), agreed on 27 Dec 2026 before GW18.

Made-up clubs and results only: no network, no raw/, no history/.
"""
import contextlib
import io
import unittest
from unittest.mock import patch

from tools import pred_lineups_eval as pe


def side(ids):
    return {"starters": [{"fpl_id": i} for i in ids]}


def res(brier, xp=(-0.01, -0.02, 0.01)):
    return {"brier": brier, "xp": xp}


BETTER, WORSE, UNSURE = (-0.004, -0.006, -0.001), (0.004, 0.001, 0.006), (-0.001, -0.004, 0.002)


class Saves(unittest.TestCase):
    def doc(self, **snaps):
        return {"gw": 18, "deadline": "2026-12-29T18:00:00Z",
                "snapshots": {k[1:]: {"captured_at": v, "fixtures": {}} for k, v in snaps.items()}}

    def test_three_hours_first_then_a_day_never_one_hour(self):
        early, late, last = "2026-12-28T19:00:00Z", "2026-12-29T15:30:00Z", "2026-12-29T17:10:00Z"
        self.assertEqual(pe.pick_snapshot(self.doc(_24=early, _3=late, _1=last))[0], "3")
        self.assertEqual(pe.pick_snapshot(self.doc(_24=early, _1=last))[0], "24")
        self.assertEqual(pe.pick_snapshot(self.doc(_1=last)), (None, None))
        self.assertEqual(pe.pick_snapshot({}), (None, None))

    def test_a_save_after_the_deadline_raises(self):
        with self.assertRaises(ValueError):
            pe.pick_snapshot(self.doc(_3="2026-12-29T18:00:00Z"))

    def test_only_eleven_different_matched_players_count(self):
        eleven = list(range(1, 12))
        snap = {"fixtures": {"1": {"team_h": 1, "team_a": 2, "home": side(eleven), "away": side(eleven[:10])},
                             "2": {"team_h": 3, "team_a": 4, "home": side(eleven[:10] + [None]), "away": side(eleven[:10] + [1])},
                             "3": {"team_h": 5, "team_a": 6, "home": None, "away": {}}}}
        self.assertEqual(pe.club_lineups(snap), {1: [set(eleven)], 2: [None], 3: [None], 4: [None], 5: [None], 6: [None]})


class Clubs(unittest.TestCase):
    def test_left_out_clubs_are_counted_with_the_reason(self):
        eleven = set(range(1, 12))
        fin, unfin = {"finished": True}, {"finished": False}
        ctx = {"teams": {t: {} for t in range(1, 7)}, "team_fix": {
            1: [(18, 2, True, fin)], 2: [(18, 1, False, fin)], 3: [(18, 4, True, fin), (18, 5, True, fin)],
            4: [(18, 3, False, unfin)], 5: [(17, 3, False, fin)], 6: [(18, 1, True, fin)]}}
        rows = [(p, 3, 0.5, True) for p in range(1, 15)]
        seen = {(1, 18): rows, (2, 18): rows, (6, 18): rows[1:]}   # club 6: player 1 has moved to another club
        good, why = pe.usable_clubs(ctx, 18, {1: [eleven], 2: [None], 3: [eleven], 4: [eleven], 6: [eleven]}, seen)
        self.assertEqual(good, {1: eleven})
        self.assertEqual(dict(why), {"not one finished match": 3, "no full line-up": 1, "a starter has changed clubs since": 1})


class Chances(unittest.TestCase):
    def test_blend_moves_only_the_way_the_line_up_points(self):
        self.assertAlmostEqual(pe.blend(0.60, True, 0.25), 0.665)
        self.assertAlmostEqual(pe.blend(0.60, True, 0.50), 0.73)
        self.assertAlmostEqual(pe.blend(0.60, False, 0.50), 0.355)
        self.assertEqual(pe.blend(0.95, True, 0.50), 0.95)
        self.assertEqual(pe.blend(0.02, False, 0.50), 0.02)

    def squad(self):
        return ([(1, 1, 0.9, True), (2, 1, 0.1, True)] +
                [(p, 3, 0.8, True) for p in range(3, 13)] + [(p, 3, 0.3, True) for p in range(13, 18)] +
                [(18, 4, 0.75, False), (19, 4, 0.0, False)])

    def test_flag_wins_and_the_club_still_adds_up_to_eleven(self):
        listed = {1, *range(3, 11), 18, 19}   # both flagged players are in the predicted line-up
        got = pe.club_chances(self.squad(), listed, 0.5)
        self.assertEqual((got[18], got[19]), (0.75, 0.0))
        self.assertAlmostEqual(got[1] + got[2], 1.0, places=6)
        self.assertAlmostEqual(sum(v for p, v in got.items() if p > 2), 10.0, places=6)
        self.assertGreater(got[3], got[11])   # in it, left out: the same chance before

    def test_no_line_up_is_todays_model(self):
        self.assertEqual(pe.club_chances(self.squad(), None, 0.5), pe.club_chances(self.squad(), {3}, 0))


class Verdict(unittest.TestCase):
    def test_pass_needs_clear_start_chances_and_xp_no_worse(self):
        self.assertEqual(pe.decide({0.25: res(BETTER), 0.5: res(UNSURE)}, False), ("PASS", 0.25))
        self.assertEqual(pe.decide({0.25: res(BETTER, (0.01, 0, 0.02)), 0.5: res(UNSURE)}, False), ("UNCLEAR", None))

    def test_both_pass_takes_the_truer_start_chances(self):
        self.assertEqual(pe.decide({0.25: res(BETTER), 0.5: res((-0.005, -0.009, -0.001))}, False), ("PASS", 0.5))

    def test_clearly_worse_fails_at_once_and_unclear_fails_only_at_the_last_look(self):
        self.assertEqual(pe.decide({0.25: res(WORSE), 0.5: res(WORSE)}, False), ("FAIL", None))
        self.assertEqual(pe.decide({0.25: res(WORSE), 0.5: res(UNSURE)}, False), ("UNCLEAR", None))
        self.assertEqual(pe.decide({0.25: res(UNSURE), 0.5: res(UNSURE)}, True), ("FAIL", None))

    def judged(self, n, first, second=None):
        """judge() on n gameweeks, with compare() giving `first` on 6 gameweeks of rows and `second` on 12."""
        rows = {18 + i: [i] for i in range(n)}
        with patch.object(pe, "compare", lambda r, w: res(first if len(r) == 6 else second)):
            return pe.judge(rows)

    def test_no_scores_before_a_look_is_due(self):
        self.assertEqual(self.judged(5, BETTER)[::3], ("PENDING", None))
        verdict, w, gws, results = self.judged(11, UNSURE)
        self.assertEqual((verdict, w, len(gws), results), ("UNCLEAR", None, 11, None))

    def test_a_late_run_gives_the_same_answer_as_one_on_time(self):
        self.assertEqual(self.judged(9, BETTER), self.judged(6, BETTER))
        self.assertEqual(self.judged(20, UNSURE, BETTER)[0::2], ("PASS", list(range(18, 30))))

    def test_range_resamples_club_matches_not_players(self):
        diffs = [((18, c), d) for c, d in enumerate([-0.10, 0.08, -0.06, 0.07]) for _ in range(500)]
        mean, lo, hi = pe.unit_ci(diffs)
        self.assertAlmostEqual(mean, -0.0025)
        self.assertLess(lo, -0.05)   # 2,000 independent players would give about +/- 0.003
        self.assertGreater(hi, 0.05)


class Main(unittest.TestCase):
    def test_a_gameweek_without_a_save_is_not_counted(self):
        out = io.StringIO()
        with patch.object(pe, "load_ctx", lambda: ({}, {17, 18})), patch.object(pe, "ROOT", "/nonexistent"), \
                contextlib.redirect_stdout(out):
            self.assertEqual(pe.main([]), 0)
        self.assertIn("GW18: not counted", out.getvalue())
        self.assertIn("PENDING: 0 of 6", out.getvalue())


if __name__ == "__main__":
    unittest.main()
