"""Unit tests for chip-aware multi-GW planning in optimise.solve (bb_week, tc_week)."""
import unittest
import optimise


def _fixture():
    """15-man squad + 2 upgrades:
    - Player 16 (DEF): strong bench upgrade (+4.0 xP on GW12, sits on bench behind 5.0-xP starters).
    - Player 17 (MID): huge GW13 captain target (12.0 xP on GW13, 3.0 xP other weeks) vs current MID 8 (6.0 xP every week).
    """
    gws = [11, 12, 13]
    players = {}
    # 2 GKPs (1..2)
    players[1] = {"pos": "GKP", "team": 1, "price": 5.0, "xp": {11: 4.5, 12: 4.5, 13: 4.5}, "ok": True}
    players[2] = {"pos": "GKP", "team": 2, "price": 4.0, "xp": {11: 0.5, 12: 0.5, 13: 0.5}, "ok": True}
    # 5 DEFs (3..7): 3..6 are strong starters, 7 is a dead bench DEF (0.5 xP)
    for i in range(3, 7):
        players[i] = {"pos": "DEF", "team": i, "price": 5.0, "xp": {11: 5.0, 12: 5.0, 13: 5.0}, "ok": True}
    players[7] = {"pos": "DEF", "team": 7, "price": 4.5, "xp": {11: 0.5, 12: 0.5, 13: 0.5}, "ok": True}
    # 5 MIDs (8..12): 8..11 are strong starters, 12 is a dead bench MID (0.5 xP)
    for i in range(8, 12):
        players[i] = {"pos": "MID", "team": i, "price": 7.0, "xp": {11: 6.0, 12: 6.0, 13: 6.0}, "ok": True}
    players[12] = {"pos": "MID", "team": 12, "price": 4.5, "xp": {11: 0.5, 12: 0.5, 13: 0.5}, "ok": True}
    # 3 FWDs (13..15): 13..14 start, 15 is bench (0.5 xP)
    for i in range(13, 15):
        players[i] = {"pos": "FWD", "team": i, "price": 7.0, "xp": {11: 5.5, 12: 5.5, 13: 5.5}, "ok": True}
    players[15] = {"pos": "FWD", "team": 15, "price": 4.5, "xp": {11: 0.5, 12: 0.5, 13: 0.5}, "ok": True}
    # Candidate 16 (DEF): 4.5 xP in GW12 (would still be on bench behind 5.0 DEFs, so only worth buying for BB!)
    players[16] = {"pos": "DEF", "team": 16, "price": 4.5, "xp": {11: 4.5, 12: 4.5, 13: 4.5}, "ok": True}
    # Candidate 17 (MID): 6.75 xP in GW13 vs MID 8's 6.0 every week.
    # Without TC: +0.75 * 2 * decay^2 (0.8464) = 1.27 < marginal FT value (1.45) -> holds FT.
    # With TC: +0.75 * 3 * decay^2 (0.8464) = 1.90 > 1.45 -> buys 17 and Triple Captains him.
    players[17] = {"pos": "MID", "team": 17, "price": 7.0, "xp": {11: 2.0, 12: 2.0, 13: 6.75}, "ok": True}
    return players, list(range(1, 16)), gws


class ChipPlanningTest(unittest.TestCase):
    def test_validation_rejects_bad_or_conflicting_weeks(self):
        players, squad, gws = _fixture()
        for bad in (-1, 3, True, False, 1.5, "1"):
            with self.assertRaises(ValueError):
                optimise.solve(players, squad, {}, 0.0, 1, gws, bb_week=bad)
            with self.assertRaises(ValueError):
                optimise.solve(players, squad, {}, 0.0, 1, gws, tc_week=bad)
        with self.assertRaises(ValueError):
            optimise.solve(players, squad, {}, 0.0, 1, gws, bb_week=1, tc_week=1)
        with self.assertRaises(ValueError):
            optimise.solve(players, squad, {}, 0.0, 1, gws, wc_week=0, bb_week=0)
        with self.assertRaises(ValueError):
            optimise.solve(players, squad, {}, 0.0, 1, gws, wc_week=0, tc_week=0)

    def test_bb_week_upgrades_bench_and_counts_all_15(self):
        players, squad, gws = _fixture()
        base = optimise.solve(players, squad, {}, 0.0, 1, gws, max_hits=0)
        bb = optimise.solve(players, squad, {}, 0.0, 1, gws, max_hits=0, bb_week=1)
        self.assertIsNotNone(base)
        self.assertIsNotNone(bb)
        # Without BB, bench DEF 7 -> 16 isn't worth spending a FT (bench_w=0.08 -> ~0.32 xP < FT value)
        base_ins = [i for w in base["weeks"] for i in w["in"]]
        self.assertNotIn(16, base_ins)
        # With BB in GW12 (index 1), solver upgrades DEF 7 -> 16 by GW12!
        bb_sq_w1 = set(bb["weeks"][1]["xi"]) | set(bb["weeks"][1]["bench"])
        self.assertIn(16, bb_sq_w1)
        # Weekly xp on bb_week equals all 15 players + captain
        w1 = bb["weeks"][1]
        expected_w1_xp = sum(players[i]["xp"][12] for i in bb_sq_w1) + players[w1["captain"]]["xp"][12]
        self.assertAlmostEqual(w1["xp"], expected_w1_xp, places=2)
        # Bench still ordered cleanly (weakest 4 on bench, strongest 11 in XI)
        self.assertEqual(len(w1["xi"]), 11)
        self.assertEqual(len(w1["bench"]), 4)
        self.assertEqual(w1["bench"][0], 2)  # backup GKP first

    def test_tc_week_targets_captain_and_counts_3x(self):
        players, squad, gws = _fixture()
        base = optimise.solve(players, squad, {}, 0.0, 1, gws, max_hits=0)
        tc = optimise.solve(players, squad, {}, 0.0, 1, gws, max_hits=0, tc_week=2)
        self.assertIsNotNone(base)
        self.assertIsNotNone(tc)
        # Without TC: 8->17 in GW13 gives +1.0 starter +1.0 cap = +2.0 xP, vs FT_SCALE[0]=2.25 -> holds FT!
        base_ins = [i for w in base["weeks"] for i in w["in"]]
        self.assertNotIn(17, base_ins)
        # With TC in GW13 (index 2): 8->17 gives +1.0 starter +2.0 cap = +3.0 xP > 2.25 -> buys 17 and captains him!
        w2 = tc["weeks"][2]
        self.assertEqual(w2["captain"], 17)
        expected_w2_xp = sum(players[i]["xp"][13] for i in w2["xi"]) + 2 * players[17]["xp"][13]
        self.assertAlmostEqual(w2["xp"], expected_w2_xp, places=2)


if __name__ == "__main__":
    unittest.main()
