"""The teams of one replay run are independent: a team's stand-in entry for a held player missing from the week's
projections is priced from its own purchase, never from another strategy's.

Before the fix the stand-in went into the list every team shares, priced by whichever team added it first, so Chase's
selling price depended on Balanced's purchase (2024-25 seed 0: Chase 2,027 beside Balanced and Play safe, 2,058
alone)."""
import os, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import strategy_replay as sr  # noqa: E402

CTX = {"elements": {9: {"element_type": 4, "team": 3}}}
GWS = [20, 21]


class HeldStandIns(unittest.TestCase):
    def test_each_team_prices_its_stand_in_from_its_own_purchase(self):
        shared = {1: {"pos": "MID", "price": 5.0}}
        bal = sr.held_stand_ins(shared, {"squad": [1, 9], "buy": {1: 5.0, 9: 6.0}}, 20, CTX, {}, GWS)
        chase = sr.held_stand_ins(shared, {"squad": [1, 9], "buy": {1: 5.0, 9: 7.5}}, 20, CTX, {}, GWS)
        self.assertEqual(bal[9]["price"], 6.0)
        self.assertEqual(chase[9]["price"], 7.5)
        self.assertNotIn(9, shared)                          # the shared list is never changed

    def test_this_weeks_price_wins_when_there_is_one(self):
        out = sr.held_stand_ins({}, {"squad": [9], "buy": {9: 6.0}}, 20, CTX, {20: {9: 6.4}}, GWS)
        self.assertEqual(out[9]["price"], 6.4)

    def test_stand_in_scores_nothing_and_cannot_be_bought(self):
        p = sr.held_stand_ins({}, {"squad": [9], "buy": {9: 6.0}}, 20, CTX, {}, GWS)[9]
        self.assertEqual((p["pos"], p["team"], p["xp"], p["ok"]), ("FWD", 3, {20: 0.0, 21: 0.0}, False))

    def test_nothing_missing_returns_the_same_list(self):
        shared = {1: {"price": 5.0}}
        self.assertIs(sr.held_stand_ins(shared, {"squad": [1], "buy": {1: 5.0}}, 20, CTX, {}, GWS), shared)


if __name__ == "__main__":
    unittest.main()
