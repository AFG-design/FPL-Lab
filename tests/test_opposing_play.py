"""FL-220: the experiment charges actual opposing starters once per fixture."""
import unittest

import optimise


class OpposingPlay(unittest.TestCase):
    def test_double_counts_two_fixtures_but_bench_and_captain_add_no_pairs(self):
        positions = ["GKP"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        players = {i: {"pos": pos, "team": 10+i, "price": 5, "xp": {1: i}, "ok": True}
                   for i, pos in enumerate(positions, 1)}
        for i in (1, 2, 7):
            players[i]["team"] = 1
        players[15]["team"] = 2
        squad = list(players)
        args = (players, squad, {}, 0, 1, [1])
        base = optimise.solve(*args, max_moves_week=0)
        candidate = optimise.solve(*args, max_moves_week=0, opposing_penalty=0.5,
                                   opposing_fixtures={1: [(1, 2), (2, 1)]})
        self.assertEqual(candidate["weeks"][0]["captain"], 15)
        self.assertEqual(candidate["value"], base["value"])
        self.assertEqual(base["objective"] - candidate["objective"], 2.0)
