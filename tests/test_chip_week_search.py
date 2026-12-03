"""FL-298: chip-week search for Bench Boost and Triple Captain in the season replay (--chips solver --chip-plan search).

The plan is re-solved with the chip pinned to each plan week so transfers are planned around it. The hold value is a
calendar rule, with no fitted numbers: hold for a confirmed double later in the chip window (Bench Boost: 4+ teams
doubling; Triple Captain: the team of a top-10 projected player), otherwise the best week in the plan, and play anyway
when the window is closing."""
import os, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import optimise  # noqa: E402
import strategy_replay as sr  # noqa: E402
from test_chip_planning import _fixture  # noqa: E402


def search_fns(players, squad, gws):
    """The two solvers the replay hands choose_chip: a quick one to compare chip weeks and the strategy's own plan."""
    def solve(pins):
        return optimise.solve(players, squad, {}, 0.0, 1, gws, max_hits=0, **pins)
    return solve, solve


def choose(k, chips, dgw=None, dgw_teams=None, gws=None, players=None):
    p, squad, g = _fixture()
    players = players or p
    gws = gws or g
    base = optimise.solve(players, squad, {}, 0.0, 1, gws, max_hits=0)
    sell = {i: players[i]["price"] for i in squad}               # choose_chip's own budget step needs these
    return sr.choose_chip("solver", k, players, gws, squad, sell, 0.0, 1, base, chips, dgw or {}, {},
                          chip_plan="search", dgw_teams=dgw_teams or {}, chip_search=search_fns(players, squad, gws))


class ChipWeekSearch(unittest.TestCase):
    def test_triple_captain_goes_to_the_best_week_with_transfers_planned_for_it(self):
        cid, plan = choose(11, {"TC": (1, 38)})
        self.assertIsNone(cid)                                   # not this week...
        self.assertIsNotNone(plan)                               # ...but this week's moves follow the chip plan
        self.assertEqual(plan["weeks"][2]["captain"], 17)        # GW13: buys player 17 and triple captains him
        self.assertIn(17, [i for w in plan["weeks"] for i in w["in"]])

    def test_chip_week_this_week_is_played(self):
        p, squad, gws = _fixture()
        for g in gws:                                            # make GW11 the big captain week
            p[8]["xp"][g] = 12.0 if g == 11 else 6.0
        cid, plan = choose(11, {"TC": (1, 38)}, players=p)
        self.assertEqual(cid, "TC")
        self.assertEqual(plan["weeks"][0]["captain"], 8)

    def test_closing_window_forces_the_chip_now(self):
        cid, _ = choose(11, {"BB": (1, 11)})
        self.assertEqual(cid, "BB")

    def test_bench_boost_held_for_a_big_double_after_the_plan(self):
        cid, plan = choose(11, {"BB": (1, 38)}, dgw={20: 4})
        self.assertIsNone(cid)
        self.assertIsNone(plan)                                  # held: the normal plan stands
        cid, plan = choose(11, {"BB": (1, 38)}, dgw={20: 3})     # 3 teams isn't big enough to wait for
        self.assertIsNotNone(plan)

    def test_triple_captain_held_only_for_a_double_of_a_top_player_team(self):
        cid, plan = choose(11, {"TC": (1, 38)}, dgw={20: 1}, dgw_teams={20: {8}})     # team 8: a 6.0 xP starter
        self.assertIsNone(plan)
        cid, plan = choose(11, {"TC": (1, 38)}, dgw={20: 1}, dgw_teams={20: {99}})    # no top player there
        self.assertIsNotNone(plan)

    def test_a_double_outside_the_chip_window_is_not_held_for(self):
        cid, plan = choose(11, {"BB1": (1, 19)}, dgw={25: 6})
        self.assertIsNotNone(plan)

    def test_bench_boost_and_triple_captain_never_share_a_week(self):
        cid, plan = choose(11, {"BB": (1, 38), "TC": (1, 38)})
        self.assertIsNotNone(plan)
        self.assertNotEqual(plan.get("chip_weeks", {}).get("BB"), plan.get("chip_weeks", {}).get("TC"))


class SearchOptions(unittest.TestCase):
    def test_search_is_a_chip_plan_option(self):
        self.assertEqual(sr.parse_chip_plan("search"), frozenset({"search"}))

    def test_search_does_not_mix_with_other_bench_boost_and_triple_captain_rules(self):
        for spec in ("search+horizon", "search+hold", "all"):
            parts = sr.parse_chip_plan(spec)
            if "search" in parts:
                with self.assertRaises(ValueError, msg=spec):
                    sr.check_chip_plan(parts)

    def test_search_needs_the_strategy_solvers(self):
        p, squad, gws = _fixture()
        base = optimise.solve(p, squad, {}, 0.0, 1, gws, max_hits=0)
        with self.assertRaises(ValueError):
            sr.choose_chip("solver", 11, p, gws, squad, {i: p[i]["price"] for i in squad}, 0.0, 1, base,
                           {"TC": (1, 38)}, {}, {},
                           chip_plan="search")

    def test_confirmed_double_teams_follow_the_confirmation_dates(self):
        fx = [{"event": 20, "team_h": 1, "team_a": 2}, {"event": 20, "team_h": 1, "team_a": 3},
              {"event": 21, "team_h": 4, "team_a": 5}]
        conf = {"2099-00": [{"gw": 20, "kind": "DGW", "confirmed_at": "2099-01-05T00:00:00Z"}]}
        boot = {"events": [{"id": g, "deadline_time": f"2099-{1 + g // 28:02d}-{1 + g % 28:02d}T11:00:00Z"}
                           for g in range(1, 39)]}
        self.assertEqual(sr.causal_dgw_teams(fx, "2099-00", 10, conf_dates=conf, boot=boot), {20: {1}})
        self.assertEqual(sr.causal_dgw_teams(fx, "2099-00", 1, conf_dates=conf, boot=boot), {})


if __name__ == "__main__":
    unittest.main()
