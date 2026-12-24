"""FL-364: the Chip Coach's rules (chip_coach.py), its advice for the live site, and validate.py's check on it."""
import copy
import json
import os
import tempfile
import unittest

import chip_coach as cc
import deadline_snapshot
import validate

SHAPE = (("GKP", 2), ("DEF", 5), ("MID", 5), ("FWD", 3))


def players(k=22, weeks=5):
    """Four squads' worth: ids 1-15 are yours (xP 3), the rest are worth 6; two players a club at most in each 15."""
    pl, i = {}, 0
    for batch in range(4):
        for pos, n in SHAPE:
            for _ in range(n):
                i += 1
                pl[i] = {"pos": pos, "team": i % 15 + 1, "price": 5.0, "ok": True,
                         "xp": {g: 3.0 if batch == 0 else 6.0 for g in range(k, k + weeks)}}
    return pl


SQUAD = list(range(1, 16))
SELL = {i: 5.0 for i in SQUAD}


def plan(k=22, weeks=5, value=180.0, captain=8):
    bench = [2, 7, 12, 15]
    w = {"xi": [i for i in SQUAD if i not in bench], "bench": bench, "captain": captain, "vice": 9, "hits": 0, "xp": 36.0}
    return {"weeks": [dict(w, gw=g) for g in range(k, k + weeks)], "value": value}


def chips(*keys, lo=20, hi=38, available=True):
    return [{"key": x, "name": x, "from": lo, "to": hi, "used": None, "available": available} for x in keys]


def calendar(**over):
    return [{"gw": g, "doubles": over.get(f"d{g}", []), "blanks": over.get(f"b{g}", [])} for g in range(1, 39)]


def advise(k=22, chip_rows=None, pl=None, base=None, cal=None, last_fh=None, sell=None, bank=0.0):
    return cc.advise(k, chip_rows, pl or players(k), SQUAD, sell or SELL, bank, 1, base or plan(k), cal or calendar(), last_fh)


def row(a, key):
    return next(r for r in a["rows"] if r["key"] == key)


class Rules(unittest.TestCase):
    def test_hold_values(self):
        self.assertAlmostEqual(cc.hold_value("TC", 18), 9.7)
        self.assertAlmostEqual(cc.hold_value("BB", 0), 11.0)
        self.assertEqual(cc.hold_value("FH", 10, big=True, some=True), 22.0)
        self.assertEqual(cc.hold_value("BB", 10, some=True), 16.0)
        self.assertEqual(cc.hold_value("WC", 10, big=True, some=True), cc.hold_value("WC", 10))

    def test_later_counts_only_weeks_after_this_one_and_inside_the_window(self):
        self.assertEqual(cc.later("TC", 22, 30, {22: 10, 31: 10}, {25: 10}), (False, False))
        self.assertEqual(cc.later("TC", 22, 30, {30: 4}, {}), (True, True))
        self.assertEqual(cc.later("FH", 22, 30, {30: 4}, {25: 2}), (False, True))

    def test_forced_when_as_many_chips_expire_as_weeks_are_left(self):
        c = {"a": (20, 38), "b": (20, 38)}
        self.assertFalse(cc.forced("a", c, 36))
        self.assertTrue(cc.forced("a", c, 37))
        self.assertFalse(cc.forced("a", {"a": (1, 19), "b": (20, 38)}, 18))   # another window's chips don't count

    def test_pick_plays_one_chip_the_furthest_above_its_hold_value(self):
        rows = [{"id": i, "gain": g, "hold": h, "forced": f} for i, g, h, f in
                [("a", 20, 18, False), ("b", 12, 7, False), ("c", 5, 9, False), ("d", None, None, False)]]
        self.assertEqual(cc.pick(rows)["id"], "b")
        self.assertIsNone(cc.pick(rows[2:]))
        self.assertEqual(cc.pick(rows + [{"id": "e", "gain": 1, "hold": 0.0, "forced": True}])["id"], "e")


class Advice(unittest.TestCase):
    def test_holds_a_small_gain(self):
        a = advise(chip_rows=chips("bboost", "3xc"))
        self.assertIsNone(a["play"])
        self.assertEqual((row(a, "bboost")["gain"], row(a, "bboost")["hold"], row(a, "bboost")["state"]), (12.0, 15.0, "hold"))
        self.assertEqual(row(a, "3xc")["gain"], 3.0)

    def test_plays_a_big_captain(self):
        pl = players()
        pl[8]["xp"][22] = 14.0
        a = advise(chip_rows=chips("bboost", "3xc"), pl=pl)
        self.assertEqual(a["play"], "3xc")
        a = advise(chip_rows=chips("3xc"), pl=pl, cal=calendar(d25=["A"] * 4))
        self.assertEqual((a["play"], row(a, "3xc")["later"]), ("3xc", "big"))   # 14 still beats the 13 for a big double

    def test_a_confirmed_double_raises_what_a_chip_waits_for(self):
        pl = players()
        pl[8]["xp"][22] = 12.0
        self.assertEqual(advise(chip_rows=chips("3xc"), pl=pl)["play"], "3xc")
        self.assertIsNone(advise(chip_rows=chips("3xc"), pl=pl, cal=calendar(d25=["A"] * 4))["play"])

    def test_new_teams_are_legal_and_within_budget(self):
        a = advise(chip_rows=chips("wildcard", "freehit"))
        self.assertEqual(a["play"], "wildcard")
        for key in ("wildcard", "freehit"):
            t = row(a, key)["team"]
            self.assertEqual(len(set(t["xi"] + t["bench"])), 15)
            self.assertEqual(len(t["in"]), len(t["out"]))
            self.assertTrue(set(t["out"]) <= set(SQUAD))

    def test_a_player_you_keep_costs_his_selling_price(self):
        """He has risen to 7.0 and sells for 5.0: selling and buying him back on a Wildcard costs nothing on FPL."""
        pl = players()
        pl[8]["price"], pl[8]["xp"] = 7.0, {g: 20.0 for g in range(22, 27)}
        t = row(advise(chip_rows=chips("freehit"), pl=pl), "freehit")["team"]
        self.assertIn(8, t["xi"])
        self.assertNotIn(8, t["in"])
        self.assertEqual(t["bank"], 0.0)
        self.assertEqual(pl[8]["price"], 7.0)   # the caller's players aren't changed

    def test_bench_boost_goes_with_the_wildcard(self):
        a = advise(chip_rows=chips("wildcard", "bboost"))
        self.assertEqual((a["play"], row(a, "bboost")["waits"], row(a, "bboost")["hold"]), ("wildcard", True, None))
        self.assertIn(row(a, "wildcard")["bb_gw"], range(23, 27))
        used = [dict(chips("wildcard")[0], used=21, available=False)] + chips("bboost")
        a = advise(chip_rows=used)
        self.assertEqual((a["play"], row(a, "bboost")["best_gw"]), ("bboost", 22))   # the same bench every week: play now
        json.dumps(a, allow_nan=False)

    def test_states_without_a_gain(self):
        a = advise(k=20, chip_rows=chips("wildcard", "freehit"), last_fh=19)
        self.assertEqual((row(a, "wildcard")["state"], row(a, "wildcard")["opens"]), ("early", 22))
        self.assertEqual(row(a, "freehit")["state"], "blocked")
        self.assertIsNone(a["play"])
        a = advise(k=17, chip_rows=chips("bboost") + chips("3xc", lo=1, hi=19, available=False))
        self.assertEqual([(r["key"], r["state"]) for r in a["rows"]], [("bboost", "locked")])

    def test_no_plan_or_no_team_gives_no_advice(self):
        a = cc.advise(22, chips("bboost"), {}, SQUAD, SELL, 0.0, 1, None, calendar())
        self.assertEqual((a["play"], a["rows"], a["missing"]), (None, [], "no plan for this gameweek"))
        a = advise(chip_rows=chips("freehit"), sell={i: 1.0 for i in SQUAD},
                   pl={i: dict(p, ok=False) if i > 15 else p for i, p in players().items() if i > 3})
        self.assertEqual((row(a, "freehit")["state"], a["play"]), ("no_team", None))


class Pair(unittest.TestCase):
    """FL-367: the Wildcard and Bench Boost weighed as one move."""
    CHIPS = {"WC": (20, 38), "BB": (20, 38)}

    def weigh(self, k=24, chips=None, wc_value=10.0, pair_value=40.0, last=None, benches=(8, 8, 8, 8, 8), dgw=None):
        pl = {i: {"xp": {k + w: b for w, b in enumerate(benches)}} for i in (1,)}
        base = {"value": 100.0, "xp_total": 100.0, "weeks": [{"gw": k + w, "bench": [1], "xi": [], "captain": 1, "xp": 50.0,
                                                              "hits": 0} for w in range(5)]}
        plan = lambda v: {"xp_total": 100.0 + v, "weeks": base["weeks"]}   # noqa: E731
        self.pairs = {j: plan(pair_value - abs(j - 2)) for j in range(1, 5)}
        rows = cc.weigh(chips or self.CHIPS, k, pl, base, 0, dgw or {}, {}, lambda: plan(wc_value), lambda: None,
                        kind_of=lambda c: c, rules=cc.LIVE, wildcard_bb=self.pairs.get, last_wildcard=last)
        return {r["id"]: r for r in rows}

    def test_pair_beating_both_hold_values_plays_the_wildcard_and_holds_the_bench_boost(self):
        r = self.weigh()
        self.assertEqual(cc.pick(r.values())["id"], "WC")
        self.assertIs(r["WC"]["plan"], self.pairs[2])   # the best Bench Boost week
        self.assertAlmostEqual(r["WC"]["hold"], cc.hold_value("WC", 14) + cc.hold_value("BB", 14))
        self.assertIsNone(cc.pick(self.weigh(pair_value=30.0, benches=(30,) * 5).values()))   # a good bench alone waits

    def test_only_doubles_after_the_plan_raise_the_pairs_hold_value(self):
        self.assertAlmostEqual(self.weigh(dgw={26: 6})["WC"]["hold"], cc.hold_value("WC", 14) + cc.hold_value("BB", 14))
        self.assertAlmostEqual(self.weigh(dgw={33: 6})["WC"]["hold"], cc.hold_value("WC", 14) + 20.0)

    def test_after_the_wildcard_the_bench_boost_takes_the_best_week_left(self):
        only = {"BB": (20, 38)}
        self.assertIsNone(cc.pick(self.weigh(chips=only, last=23, benches=(8, 9, 8, 8, 30)).values()))   # GW25 is better
        self.assertEqual(cc.pick(self.weigh(chips=only, last=23, benches=(9, 8, 8, 8, 30)).values())["id"], "BB")   # GW28 is past it
        self.assertIsNone(cc.pick(self.weigh(chips=only, last=23, benches=(9, 8, 8, 8, 8), dgw={33: 6}).values()))
        self.assertIsNone(cc.pick(self.weigh(chips=only, last=None).values()))

    def test_a_bench_boost_about_to_expire_is_still_played(self):
        r = self.weigh(k=38, chips={"BB": (20, 38)}, last=30)
        self.assertEqual(cc.pick(r.values())["id"], "BB")


class Validate(unittest.TestCase):
    def data(self):
        pl = players()
        a = advise(chip_rows=chips("wildcard", "bboost"), pl=pl)
        return {"meta": {"next_gw": 22}, "chips": chips("wildcard", "bboost"), "manager": {"bank": 0.0}, "chip_coach": a,
                "squad": [{"id": i, "sell": 5.0} for i in SQUAD],
                "players": [{"id": i, "pos": p["pos"], "team": p["team"], "price": p["price"]} for i, p in pl.items()]}

    def run_check(self, change=None):
        d, e, w = copy.deepcopy(self.data()), [], []
        if change:
            change(d)
        validate.check_chip_coach(d, e, w)
        return e, w

    def test_good_advice_passes(self):
        self.assertEqual(self.run_check(), ([], []))

    def test_bad_advice_stops_the_publish(self):
        def two(d):
            d["chip_coach"]["rows"][1]["state"] = "play"
        for name, change in {
            "wrong gameweek": lambda d: d["meta"].update(next_gw=23),
            "already played": lambda d: d["chips"][0].update(available=False),
            "two at once": two,
            "below its hold value": lambda d: d["chip_coach"]["rows"][0].update(gain=1.0),
            "on hold for no reason": lambda d: d["chip_coach"]["rows"][1].update(state="hold", hold=None, waits=False, best_gw=None),
            "waits for a week past its window": lambda d: d["chip_coach"]["rows"][0].update(bb_gw=39),
            "fourteen players": lambda d: d["chip_coach"]["rows"][0]["team"]["bench"].pop(),
            "over budget": lambda d: [p.update(price=6.0) for p in d["players"]],
            "four from a club": lambda d: [p.update(team=1) for p in d["players"]],
        }.items():
            with self.subTest(name):
                self.assertTrue(self.run_check(change)[0])

    def test_missing_plan_is_a_warning_and_older_builds_are_skipped(self):
        e, w = self.run_check(lambda d: d["chip_coach"].update(missing="no plan for this gameweek"))
        self.assertEqual((e, len(w)), ([], 1))
        self.assertEqual(self.run_check(lambda d: d.pop("chip_coach")), ([], []))


class Snapshot(unittest.TestCase):
    def test_advice_is_added_to_the_deadline_snapshot(self):
        with tempfile.TemporaryDirectory() as t:
            deadline_snapshot.write(t, {"gw": 22, "xp": {"1": [3]}})
            deadline_snapshot.add(t, 22, "chip_coach", {"play": None})
            with open(os.path.join(t, "deadline_gw22.json")) as f:
                self.assertEqual(json.load(f), {"gw": 22, "xp": {"1": [3]}, "chip_coach": {"play": None}})
            with self.assertRaises(FileNotFoundError):
                deadline_snapshot.add(t, 23, "chip_coach", {})


if __name__ == "__main__":
    unittest.main()
