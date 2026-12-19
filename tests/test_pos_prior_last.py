"""FL-283: GW1-2 positional prior from last season, not 0.

Old: fplmodel built each position's average rates only from this season's players with 180+ minutes. Before GW3
nobody qualifies, so every positional rate was 0 and every player's xG, xA, bonus, saves and DefCon rates were pulled
towards 0 by the w_pos pseudo-minutes. New: a position with fewer than POS_MIN_REG regulars uses last season's
positional rates from priors.json (pos_prior_last) and says so in project()'s "pos_prior_src"; with no regulars and
no priors it keeps the old 0 but marks the position "none". validate.py errors on a malformed pos_prior_src and warns when the fallback is in use.
"""
import unittest

import fplmodel
from fplmodel import POS_LAST_MIN_MINS, pos_prior_last
import validate


def prior(mins, xg90=0.0, dc90=0.0, dc_mins=None, **kw):
    p = {"mins": mins, "xg90": xg90, "xa90": 0.0, "bonus90": 0.0, "saves90": 0.0, "yc90": 0.0, "dc90": dc90}
    if dc_mins is not None:
        p["dc_mins"] = dc_mins
    p.update(kw)
    return p


def ctx(priors, types):
    return {"priors": priors, "elements": {pid: {"element_type": t} for pid, t in types.items()}}


class PosPriorLast(unittest.TestCase):
    def test_minutes_weighted_by_position_now(self):
        c = ctx({"1": prior(3000, xg90=0.6), "2": prior(1000, xg90=0.2), "3": prior(2000, xg90=0.1)},
                {1: 4, 2: 4, 3: 3})
        out = pos_prior_last(c)
        self.assertAlmostEqual(out["FWD"]["xg"], (0.6 * 3000 + 0.2 * 1000) / 4000)
        self.assertAlmostEqual(out["MID"]["xg"], 0.1)
        self.assertNotIn("DEF", out)          # no qualifying player: left out (project() then marks DEF "none")

    def test_short_priors_and_unknown_players_are_left_out(self):
        c = ctx({"1": prior(POS_LAST_MIN_MINS - 1, xg90=5.0), "2": prior(2000, xg90=0.3), "99": prior(3000, xg90=9.0)},
                {1: 4, 2: 4})
        self.assertAlmostEqual(pos_prior_last(c)["FWD"]["xg"], 0.3)

    def test_defcon_weighted_by_recorded_minutes(self):
        # FL-176: dc90 is over dc_mins; dc_mins 0 (no DefCon season) doesn't count as 0 DefCon
        c = ctx({"1": prior(3000, dc90=8.0, dc_mins=1500), "2": prior(3000, dc90=0.0, dc_mins=0),
                 "3": prior(1000, dc90=6.0)}, {1: 2, 2: 2, 3: 2})
        self.assertAlmostEqual(pos_prior_last(c)["DEF"]["dc"], (8.0 * 1500 + 6.0 * 1000) / 2500)


class ValidateSrc(unittest.TestCase):
    def run_check(self, src):
        errors, warnings = [], []
        validate.check_pos_prior_src({"meta": {"pos_prior_src": src}}, errors, warnings)
        return errors, warnings

    def test_this_season_is_quiet(self):
        self.assertEqual(self.run_check({p: "this season" for p in ("GKP", "DEF", "MID", "FWD")}), ([], []))

    def test_fallback_warns(self):
        e, w = self.run_check({"GKP": "this season", "DEF": "this season", "MID": "this season", "FWD": "last season"})
        self.assertEqual(e, [])
        self.assertIn("FWD", w[0])

    def test_none_warns(self):
        e, w = self.run_check({"GKP": "none", "DEF": "this season", "MID": "this season", "FWD": "this season"})
        self.assertEqual(e, [])
        self.assertIn("GKP", w[0])
        self.assertIn("are 0", w[0])

    def test_malformed_errors(self):
        e, _ = self.run_check({"GKP": "this season", "DEF": "guess"})
        self.assertTrue(e and "DEF" in e[0] and "MID" in e[0])

    def test_absent_or_season_over_not_checked(self):
        self.assertEqual(self.run_check(None), ([], []))


class Defaults(unittest.TestCase):
    def test_on_by_default(self):
        self.assertIs(fplmodel.DEFAULTS["pos_last"], True)


if __name__ == "__main__":
    unittest.main()


class ProjectEndToEnd(unittest.TestCase):
    """Synthetic league (tests/test_fwd_assist_mult.py): 2 players per position, all 90 minutes every week."""

    def setUp(self):
        from tests.test_fwd_assist_mult import _make_ctx
        self.make = _make_ctx

    def priors(self):
        return {str(p): prior(3000, xg90=0.3, xa90=0.2, bonus90=0.4, dc90=6.0, dc_mins=3000, start_rate=1.0)
                for p in range(1, 7)}

    def test_gw2_uses_last_season_and_lifts_rates(self):
        # GW2: everyone has 90 minutes (< 180), so no regulars; the old code's positional rates were all 0
        ctx = self.make()
        ctx["priors"] = self.priors()
        old = fplmodel.project(ctx, 2, 1, {"pos_last": False, "xmins": False})
        new = fplmodel.project(ctx, 2, 1, {"xmins": False})
        self.assertEqual(set(new["pos_prior_src"].values()), {"last season"})
        self.assertEqual(set(old["pos_prior_src"].values()), {"none"})   # the old collapse, now visible
        o, n = old["players"][3]["detail"][2], new["players"][3]["detail"][2]   # MID
        for part in ("goals", "assists", "bonus", "dc"):
            self.assertGreater(n[part], o[part], part)
        self.assertEqual(n["mins"], o["mins"])   # minutes don't use the positional average

    def test_gw1_without_priors_is_marked_none(self):
        # priors.json didn't load: rates as before (positional average 0) but marked for validate.py's Health warning
        r = fplmodel.project(self.make(), 1, 1, {"xmins": False})
        self.assertEqual(set(r["pos_prior_src"].values()), {"none"})

    def test_few_regulars_and_no_priors_keeps_this_season(self):
        r = fplmodel.project(self.make(), 5, 1, {"xmins": False})   # 2 regulars per position, no priors: as before
        self.assertEqual(set(r["pos_prior_src"].values()), {"this season"})
