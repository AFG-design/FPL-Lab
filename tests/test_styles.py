"""Style profiles (styles.py, Item 3 Stage 1): shot channels, shrinkage toward the positional prior for low samples,
team leak z/ranks, ESPN team style and pressing, factual match-ups, missing inputs and validate.check_styles.
Synthetic data only."""
import copy
import unittest

import styles
import validate

TEAMS = [{"id": i, "short_name": f"T{i:02d}"} for i in range(1, 13)]


def row(pid, x=0.95, y=0.5, xg=0.2, sit="OpenPlay", stype="RightFoot", side="h", res="SavedShot"):
    return [pid, f"P{pid}", x, y, xg, res, sit, "", side, stype]


def match(h, a, shots):
    return {"date": "2026-09-01", "h": f"T{h:02d}", "a": f"T{a:02d}", "shots": shots}


def el(i, team, etype):
    return {"id": i, "team": team, "element_type": etype, "web_name": f"E{i}"}


class Channels(unittest.TestCase):
    def test_rules_and_order(self):
        self.assertIsNone(styles.channel(0.88, 0.5, "Penalty", "RightFoot"))
        self.assertEqual(styles.channel(0.95, 0.5, "FromCorner", "Head"), "set_piece")   # set piece beats header
        self.assertEqual(styles.channel(0.70, 0.5, "OpenPlay", "Head"), "header")
        self.assertEqual(styles.channel(0.80, 0.5, "OpenPlay", "LeftFoot"), "outside_box")
        self.assertEqual(styles.channel(0.90, 0.10, "OpenPlay", "LeftFoot"), "outside_box")
        self.assertEqual(styles.channel(0.90, 0.50, "OpenPlay", "LeftFoot"), "box_central")
        self.assertEqual(styles.channel(0.90, 0.25, "OpenPlay", "LeftFoot"), "box_wide")


class Players(unittest.TestCase):
    def setUp(self):
        # player 1: a header specialist with a big sample; 2: one shot; 3: mapped, no shots; 4: own goal only
        shots = [row(1, stype="Head", xg=0.3) for _ in range(10)] + [row(1, xg=0.1) for _ in range(5)]
        shots += [row(2, x=0.7, xg=0.05), row(1, sit="Penalty", xg=0.76), row(4, res="OwnGoal", xg=0.5)]
        shots += [row(9, xg=0.2) for _ in range(30)]                                      # FWD pool volume
        self.cache = {"matches": {"m": match(1, 2, shots)}}
        self.els = [el(11, 1, 4), el(12, 1, 3), el(13, 1, 4), el(14, 1, 2), el(19, 1, 4)]
        self.us = {1: 11, 2: 12, 3: 13, 4: 14, 9: 19}

    def test_shrinkage_and_low_sample(self):
        p, pri = styles.player_profiles(self.cache, self.us, self.els)
        big, one, none = p[11], p[12], p[13]
        self.assertAlmostEqual(sum(big["share"].values()), 1, places=3)
        self.assertGreater(big["share"]["header"], 0.6)                    # 3.0 of 3.5 xG, shrunk by 1.0 xG of prior
        self.assertLess(big["share"]["header"], 3.0 / 3.5)
        self.assertEqual(big["pens"], 1)
        self.assertIn("header", big["tags"])
        self.assertTrue(one["low_sample"])
        self.assertEqual(one["tags"], [])
        self.assertEqual(none["share"], {c: round(v, 4) for c, v in pri["FWD"].items()})   # no shots -> the prior
        self.assertTrue(none["low_sample"])
        self.assertEqual(p[14]["shots"], 0)                                 # own goals are not his shots
        self.assertEqual(pri["DEF"], pri["GKP"])                            # thin positions fall back to league

    def test_unpaired_understat_players_are_left_out(self):
        p, _ = styles.player_profiles(self.cache, {1: 11}, self.els)
        self.assertEqual(set(p), {11})


def leak_cache():
    """12 clubs; T01 concedes lots of headers, T02 almost none."""
    ms = {}
    for t in range(1, 13):
        opp = 12 if t != 12 else 1
        sh = [row(1, side="a", xg=0.1) for _ in range(5)]
        if t == 1:
            sh += [row(1, side="a", stype="Head", xg=0.4) for _ in range(6)]
        ms[f"m{t}"] = match(t, opp, sh)
    return {"matches": ms}


class Leaks(unittest.TestCase):
    def test_ranks_z_and_shrinkage(self):
        lk = styles.team_leaks(leak_cache(), {t["short_name"]: t["id"] for t in TEAMS})
        for c in styles.CHANNELS:
            self.assertEqual(sorted(l["rank"][c] for l in lk.values()), list(range(1, 13)))
            self.assertAlmostEqual(sum(l["z"][c] for l in lk.values()), 0, places=1)
        self.assertEqual(lk[1]["rank"]["header"], 1)
        raw = 2.4 / lk[1]["games"]
        self.assertLess(lk[1]["xga_pm"]["header"], raw)                     # shrunk toward the league mean


class TeamStyle(unittest.TestCase):
    def test_pressing_and_low_sample(self):
        def m(mid, opp, st):
            return {"match_id": mid, "opp": opp, "stats": st}
        a = {"totalPasses": 500, "accuratePasses": 450, "totalLongBalls": 50, "totalCrosses": 10, "possessionPct": 60,
             "totalTackles": 10, "interceptions": 5, "foulsCommitted": 5}
        b = dict(a, totalPasses=300, possessionPct=40)
        doc = {"teams": {"1": {"matches": [m("x", 2, a), m("y", 3, a), m("z", 4, a)]},
                         "2": {"matches": [m("x", 1, b)]}}}
        st = styles.team_style(doc, {"seasons": {"2026": {"teams": {"A": {"fpl_id": 1, "season": {"ppda": 9.1}}}}}}, "2026")
        self.assertEqual(st["1"]["press"], 15.0)                            # only match x has the opponent's stats
        self.assertEqual(st["1"]["press_matches"], 1)
        self.assertEqual((st["1"]["long_per100"], st["1"]["low_sample"], st["1"]["ppda_understat"]), (10.0, False, 9.1))
        self.assertTrue(st["2"]["low_sample"])


class Matchups(unittest.TestCase):
    def test_facts_and_exclusions(self):
        lk = styles.team_leaks(leak_cache(), {t["short_name"]: t["id"] for t in TEAMS})
        pri = {"FWD": {c: 0.2 for c in styles.CHANNELS}}
        header_man = {"low_sample": False, "share": {"box_central": 0.2, "box_wide": 0.05, "outside_box": 0.05,
                                                     "header": 0.6, "set_piece": 0.1}}
        players = {11: header_man, 12: dict(header_man, low_sample=True)}
        els = [el(11, 5, 4), el(12, 5, 4)]
        fx = [{"event": 12, "team_h": 5, "team_a": 1, "finished": False},
              {"event": 13, "team_h": 2, "team_a": 5, "finished": False},
              {"event": 11, "team_h": 5, "team_a": 3, "finished": True}]
        out = styles.matchups(players, pri, lk, els, fx, {11, 12, 13})
        self.assertEqual(set(out), {11})                                    # low sample: no match-ups
        g12, g13 = out[11]
        self.assertEqual((g12["gw"], g12["opp"], g12["home"]), (12, 1, True))
        self.assertEqual([(f["ch"], f["dir"]) for f in g12["facts"]], [("header", "weak")])
        self.assertGreater(g12["fit"], g13["fit"])
        self.assertAlmostEqual(g12["fit"], round(sum(header_man["share"][c] * lk[1]["z"][c] for c in styles.CHANNELS), 3))


class Build(unittest.TestCase):
    def boot(self):
        return {"teams": TEAMS, "elements": [el(11, 5, 4)]}

    def test_missing_inputs_give_empty_sections_and_notes(self):
        doc = styles.build_styles(None, None, None, None, self.boot(), [], [12])
        self.assertEqual((doc["players"], doc["fixtures"], doc["meta"]["shots_to"]), ({}, {}, None))
        self.assertEqual(len(doc["meta"]["notes"]), 2)
        self.assertTrue(all(t["leak"] is None and t["style"] is None for t in doc["teams"].values()))

    def test_keep_filters_and_validate_accepts(self):
        cache = leak_cache()
        cache["matches"]["m5"]["shots"] += [row(7, stype="Head", xg=0.5) for _ in range(10)]
        boot = {"teams": TEAMS, "elements": [el(11, 5, 4), el(12, 5, 4)]}
        fx = [{"event": 12, "team_h": 5, "team_a": 1, "finished": False}]
        doc = styles.build_styles(cache, {"11": {"us_id": 7}, "12": {"us_id": 1}}, None, None, boot, fx, [12], keep={11})
        self.assertEqual(set(doc["players"]), {"11"})
        D = {"players": [{"id": 11}], "teams": {str(t["id"]): {} for t in TEAMS}, "meta": {"built": "2026-09-05T00:00:00Z"}}
        errors, warns = [], []
        validate.check_styles(doc, D, errors, warns)
        self.assertEqual((errors, warns), ([], []))
        bad = copy.deepcopy(doc)
        bad["players"]["11"]["share"]["header"] += 0.2
        f = bad["fixtures"]["11"][0]["facts"]
        if f:
            f[0]["dir"] = "strong"
        errors = []
        validate.check_styles(bad, D, errors, [])
        self.assertTrue(any("sum to 1" in e for e in errors))
        errors, warns = [], []
        validate.check_styles(None, D, errors, warns)
        self.assertTrue(warns and not errors)


if __name__ == "__main__":
    unittest.main()
