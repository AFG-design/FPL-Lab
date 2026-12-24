"""FL-358: the cup-weekend forecast (cup_blanks.py) and its validate.py check. No network."""
import copy
import unittest

import cup_blanks as C
import validate

LEAGUE = {"Arsenal", "Leeds", "Man City", "Bristol City", "Bristol Rvs", "Oxford"}


def tie(comp, rnd, date, h, a, won=None, hg=0, ag=0, season=2026):
    return {"id": f"{h}{a}{date}", "date": date, "comp": comp, "season": season, "round": rnd, "h": h, "a": a,
            "done": won is not None, "hg": hg, "ag": ag, "won": won, "neutral": False}


def third_round(won=None):
    return [tie(C.FA, "third-round", "2027-01-09", f"H{i}", f"A{i}", won) for i in range(32)]


def semis(first=None):
    f = first or {}
    return [tie(C.LC, "semifinals", "2027-01-12", "X", "Y", **f), tie(C.LC, "semifinals", "2027-01-13", "V", "W"),
            tie(C.LC, "semifinals", "2027-02-03", "Y", "X"), tie(C.LC, "semifinals", "2027-02-04", "W", "V")]


class Names(unittest.TestCase):
    def test_club(self):
        self.assertEqual(C.club("Manchester City", LEAGUE), "Man City")
        self.assertEqual(C.club("Leeds United", LEAGUE), "Leeds")
        self.assertEqual(C.club("Bristol Rovers", LEAGUE), "Bristol Rvs")
        self.assertEqual(C.club("Oxford City", LEAGUE), "Oxford City")     # not Oxford United
        self.assertEqual(C.club("Tamworth", LEAGUE), "Tamworth")


class State(unittest.TestCase):
    def test_nothing_after_the_date_is_used(self):
        s = C.cup_state(third_round("h") + semis(dict(won="h", hg=3)), 2026, "2027-01-09")
        self.assertTrue(all(w is None for _, _, w in s["fa"]))
        self.assertEqual([x[2] for x in s["semis"]], [0, 0])
        s = C.cup_state(third_round("h") + semis(dict(won="h", hg=3)), 2026, "2027-01-20")
        self.assertEqual({w for _, _, w in s["fa"]}, {f"H{i}" for i in range(32)})
        self.assertEqual([x[2] for x in s["semis"]], [3, 0])

    def test_part_drawn_round_is_ignored(self):
        part = [tie(C.FA, "fourth-round", "2027-02-13", "H0", "H1")]
        self.assertEqual(C.cup_state(third_round("h") + part, 2026, "2027-01-20")["fa_round"], "third-round")

    def test_not_drawn_yet(self):
        s = C.cup_state([], 2026, "2026-12-01")
        self.assertEqual((s["fa"], s["semis"], s["finalists"]), (None, None, None))
        self.assertEqual(C.play({}, s, 10), {})


class Forecast(unittest.TestCase):
    def setUp(self):
        self.short = {1: "H0", 2: "A0", 3: "X", 4: "Y"}
        self.fixtures = [{"id": 1, "event": 30, "kickoff_time": "2027-03-20T15:00:00Z", "team_h": 1, "team_a": 3},
                         {"id": 2, "event": 30, "kickoff_time": "2027-03-20T15:00:00Z", "team_h": 2, "team_a": 4},
                         {"id": 3, "event": 33, "kickoff_time": "2027-04-24T14:00:00Z", "team_h": 1, "team_a": 2}]
        self.dates = {"league_cup_final": "2027-03-21", "fa_cup_semis": "2027-04-24"}

    def run_it(self, ties, today="2026-12-24", dates=None):
        return C.forecast([], ties, self.fixtures, self.short, 2026, self.dates if dates is None else dates, today, sims=4000)

    def test_even_clubs(self):
        w, missing = self.run_it(third_round() + semis())
        self.assertEqual((missing, [x["gw"] for x in w]), ([], [30, 33]))
        self.assertAlmostEqual(w[0]["clubs"]["3"], 0.5, delta=0.03)
        self.assertAlmostEqual(sum(w[0]["clubs"].values()) + w[0]["other"], 2, delta=0.01)
        self.assertAlmostEqual(sum(w[1]["clubs"].values()) + w[1]["other"], 4, delta=0.01)
        # H0 and A0 meet in the third round, so at most one gets through: the chances add up
        self.assertAlmostEqual(w[1]["matches"][0]["p"], w[1]["clubs"]["1"] + w[1]["clubs"]["2"], delta=0.002)

    def test_known_finalists_are_certain(self):
        legs = semis(dict(won="h"))
        for t in legs:
            t.update(done=True, won="h")
        w, _ = self.run_it(legs + [tie(C.LC, "final", "2027-03-21", "X", "V")], today="2027-02-06")
        self.assertEqual({m["id"]: m["p"] for m in w[0]["matches"]}, {1: 1.0, 2: 0.0})

    def test_missing_is_named_not_guessed(self):
        w, missing = self.run_it(third_round(), dates={"fa_cup_semis": "2027-04-24"})
        self.assertEqual([x["key"] for x in w], ["fa_cup_semis"])
        self.assertEqual(missing, ["League Cup final: date not known"])
        _, missing = self.run_it(third_round())
        self.assertEqual(missing, ["League Cup final: ESPN has no full draw yet"])

    def test_past_weekend_is_dropped(self):
        w, missing = self.run_it(third_round() + semis(), today="2027-03-22")
        self.assertEqual(([x["key"] for x in w], missing), (["fa_cup_semis"], []))

    def test_validate(self):
        w, missing = self.run_it(third_round() + semis())
        D = {"meta": {"built": "2026-12-24T12:00:00Z"}, "teams": {str(i): {} for i in range(1, 5)},
             "cup_blanks": {"ok": True, "meta": {"built": "2026-12-24T11:00:00+00:00", "missing": missing, "error": None}, "weekends": w}}

        def check(change=lambda c: None):
            d = copy.deepcopy(D)
            change(d)
            errors, warnings = [], []
            validate.check_cup_blanks(d, errors, warnings)
            return len(errors), len(warnings)
        self.assertEqual(check(), (0, 0))
        self.assertEqual(check(lambda d: d["cup_blanks"]["weekends"][0]["clubs"].update({"3": 0.99})), (1, 0))
        self.assertEqual(check(lambda d: d["cup_blanks"]["weekends"][0]["matches"][0].update(p=1.2)), (1, 0))
        self.assertEqual(check(lambda d: d["teams"].pop("4")), (1, 0))   # club 4 is only in the first weekend
        self.assertEqual(check(lambda d: d["cup_blanks"].update(ok=False)), (0, 1))
        self.assertEqual(check(lambda d: d["cup_blanks"]["meta"].update(built="2026-12-19T11:00:00+00:00")), (0, 1))
        self.assertEqual(check(lambda d: d["cup_blanks"]["meta"].update(error={"message": "x"})), (0, 1))
        self.assertEqual(check(lambda d: d.pop("cup_blanks")), (0, 0))


if __name__ == "__main__":
    unittest.main()
