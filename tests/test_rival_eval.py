"""FL-308: tools/rival_eval.py counts wins from a gap correctly and fails loudly on missing data."""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("rival_eval", ROOT / "tools" / "rival_eval.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)


def res(team_pts):
    """A --save-picks result for one season: {team: {gw: pts}}."""
    return {"2025-26": {t: {"real_by_gw": {str(g): p for g, p in w.items()}} for t, w in team_pts.items()}}


class RivalEval(unittest.TestCase):
    def test_win_counts_ties_as_half(self):
        self.assertEqual(ev.win(-10, 11), 1.0)
        self.assertEqual(ev.win(-10, 10), 0.5)
        self.assertEqual(ev.win(10, -11), 0.0)

    def test_pair_diffs_is_you_minus_rival_over_the_window(self):
        rival = res({"balanced": {29: 50, 30: 60}})
        you = res({"balanced": {29: 55, 30: 60}, "rivalchase": {29: 40, 30: 90}, "rivalprotect": {29: 50, 30: 60}})
        [(season, row)] = ev.pair_diffs(you, rival, ["2025-26"], "t")
        self.assertEqual(row, {"balanced": 5, "rivalchase": 20, "rivalprotect": 0})

    def test_behind_uses_chase_and_ahead_uses_protect(self):
        rows = [{"balanced": 5, "rivalchase": 25, "rivalprotect": -15}]
        out = ev.evaluate(rows, gaps=(-20, 10), boot=50)
        self.assertEqual(out[-20]["team"], "rivalchase")
        self.assertEqual(out[-20]["diff"], 1.0)     # chase catches up (−20 + 25 > 0), Balanced doesn't (−20 + 5)
        self.assertEqual(out[10]["team"], "rivalprotect")
        self.assertEqual(out[10]["diff"], -1.0)     # protect loses the lead (10 − 15 < 0), Balanced keeps it

    def test_mismatched_weeks_fail(self):
        rival = res({"balanced": {29: 50, 30: 60}})
        you = res({"balanced": {29: 55}, "rivalchase": {29: 40}, "rivalprotect": {29: 50}})
        with self.assertRaises(SystemExit):
            ev.pair_diffs(you, rival, ["2025-26"], "t")

    def test_missing_team_or_save_picks_fails(self):
        with self.assertRaises(SystemExit):
            ev.weekly({"2025-26": {"balanced": {}}}, "2025-26", "balanced", "t")
        with self.assertRaises(SystemExit):
            ev.weekly({"2025-26": {}}, "2025-26", "rivalchase", "t")


if __name__ == "__main__":
    unittest.main()
