"""FL-308: the rival replay's own arithmetic (tools/rival_replay.py). The replay itself needs the season archives."""
import os, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import optimise  # noqa: E402
import rival_replay as rr  # noqa: E402


def ep(season, start, seed, gaps, sd=30.0):
    return {"season": season, "seed": seed, "rival": 0, "start": start, "rival_real": 0, "shared": 5,
            "sides": {n: {"gap": g, "mu": 0.0, "sd": sd, "moves": 0, "caps_changed": 0} for n, g in gaps.items()}}


def runs(bonus):
    out = []
    for season in ("2024-25", "2025-26"):
        eps = [ep(season, s, 0, {n: s + (0 if n == "balanced" else bonus) for n in ("balanced", *rr.VARIANTS)})
               for s in rr.STARTS]
        out.append({"settings": {"x": 1}, "season": season, "seed": 0, "time_stops": 0, "episodes": eps})
    return out


class RivalReplay(unittest.TestCase):
    def test_captain_changes_only_when_shared_and_cheap(self):
        w = {"xi": [1, 2, 3], "captain": 1, "vice": 2, "in": []}
        xp = {1: 6.0, 2: 5.5, 3: 3.0}.get
        self.assertEqual(rr.swap_captain(w, {1: 2.0}, xp)["captain"], 2)
        self.assertEqual(rr.swap_captain(w, {1: 1.0}, xp)["captain"], 1)            # he owns him but captains another
        self.assertEqual(rr.swap_captain(w, {1: 2.0}, xp, cost=0.4)["captain"], 1)  # too dear

    def test_shared_players_cancel(self):
        pl = {1: {"pos": "MID", "xp": {5: 5.0}}, 2: {"pos": "MID", "xp": {5: 5.0}}}
        self.assertEqual(optimise.spread(pl, {1: 2.0}, {1: 2.0}, 5), 0.0)
        self.assertGreater(optimise.spread(pl, {1: 2.0}, {2: 2.0}, 5), 0.0)

    def test_same_plan_scores_zero_and_fails(self):
        _, res = rr.report(runs(0))
        for r in res.values():
            self.assertEqual((r["hit"], r["pts"], r["model"], r["pass"]), (0, 0, 0, False))

    def test_a_real_gain_is_seen(self):
        _, res = rr.report(runs(100))
        self.assertTrue(all(r["hit"] > 0 and r["pts"] == 100 for r in res.values()))

    def test_more_swing_helps_only_from_behind_and_cost_hurts(self):
        same = rr.model_catch_up(0, 30, 0, 30)
        self.assertAlmostEqual(same, 0.25, places=9)
        self.assertGreater(rr.model_catch_up(0, 30, 0, 36), same)
        self.assertLess(rr.model_catch_up(0, 30, -10, 30), same)

    def test_mixed_or_repeated_runs_stop(self):
        a = runs(0)
        with self.assertRaises(SystemExit):
            rr.report(a + a)
        a[1]["settings"] = {"x": 2}
        with self.assertRaises(SystemExit):
            rr.report(a)


if __name__ == "__main__":
    unittest.main()
