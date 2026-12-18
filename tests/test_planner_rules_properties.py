"""FL-311: the live planner's hard rules (CLAUDE.md, Tabs and planner), thrown many random leagues and squads.

The live build plans with Balanced only (FL-307), calling optimise.strategy_plans the way build.py does: options best,
roll, one, two (and three with 3+ free transfers), then vs_roll per plan and optimise.recommended. Each case is a
random league and squad from test_plan_properties (seeded random.Random, no Hypothesis: no new dependency): an
injury crisis that needs a necessary hit, a weak squad where a -4 would pay on points, or a few random injuries (see
case()). Every solve runs to its gap (optimise.SOLVE_TIME_CAP, as in replays), so each seed gives the same
answer however busy the machine is; a failure prints the seed.

Properties, for every plan the planner returns:
  1. No hit for points: no hits after week 1; at most NECESSARY_HITS in week 1; a squad with nobody ruled out never
     gets a hit.
  2. A hit is only ever a necessary hit (GLOSSARY): an independent probe (solve() with ruled-out players' week-1 xP set
     to OUT_PENALTY, no hits) still starts a ruled-out player; the plan with the hit starts fewer of them, is marked
     necessary_hit, and beats the hit-free plan by at least MIN_PROFIT.
  3. Rolling is always weighed: a Roll plan exists and makes no week-1 move; a plan with a week-1 move beats Roll by at
     least MIN_PROFIT; a plan with any move beats keeping the squad by at least MIN_PROFIT; the recommended plan is
     Roll unless the one it picks beats Roll by at least MIN_PROFIT.
  4. Every plan keeps FPL's rules (test_plan_properties.problems: shape, clubs, bank, XI, free transfers, totals).
And one metamorphic property: a squad already far better than anyone it could buy gets no moves, and Roll is
recommended.

Missing: if strategy_plans returns no plans or no Roll plan for a case built to have one, the test fails with the
seed and the planner's notes (never skipped). Ambiguous inputs ("out" with no chance given) are build.py's job
(optimise.no_chance), tested in test_necessary_hit.NoChance; here "out" is set directly.
Run: python3 -m unittest tests.test_planner_rules_properties
"""
import random
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import optimise  # noqa: E402
from test_plan_properties import league, random_squad, selling, problems  # noqa: E402

SEEDS = range(500, 524)   # 24 random leagues and squads (about 2 minutes; most of it the crisis cases' extra solves)
GWS = [11, 12, 13]
TIME_CAP = 120   # seconds: a safety cap only; solves run to their gap (deterministic)
EPS = 1e-6


def live_options(ft0):
    """build.py's move options."""
    options = [("best", None), ("roll", 0), ("one", 1), ("two", 2)]
    return options + [("three", 3)] if ft0 >= 3 else options


def case(seed):
    """(players, squad, sell, bank, ft0, ruled_out) for one seed: a random league and squad, and one of three kinds:
    - crisis (about 1 in 4): four of the five defenders ruled out for the whole plan, one free transfer. The XI needs
      three defenders, so no hit-free plan can field eleven who can play: the case a necessary hit is for. Random
      injuries alone almost never get there (the bench and free transfers cover them), so without this the hit rule
      would pass without being tested (test_cases_cover_the_rules). In half of them the defenders on the market are
      middling (1.5 xP a week: 4.5 over the plan for a -4, about +0.5), so the hit gains a little but not the profit
      rule's MIN_PROFIT, and must be refused. Poorer ones (a hit that loses points) would be dropped by the
      rolling check anyway and wouldn't test the hit's own profit rule;
    - weak squad (about 1 in 4): everyone 0.5 xP a week, so a -4 would pay on points alone;
    - otherwise 0-4 random squad players ruled out for the first week only.
    Ruled out = "out" and 0 xP in those weeks, as build.py sets from optimise.no_chance."""
    rng = random.Random(seed)
    players = league(rng, GWS)
    squad = random_squad(rng, players)
    kind = rng.random()
    ft0 = rng.randint(1, 5)
    if kind < 0.25:
        ruled_out, weeks, ft0 = [i for i in squad if players[i]["pos"] == "DEF"][:4], GWS, 1
        if kind < 0.125:   # a thin market: a hit for a second defender gains about +0.5, under the profit rule
            for i, p in players.items():
                if p["pos"] == "DEF" and i not in squad:
                    p["xp"] = {g: 1.5 for g in GWS}
    else:
        if kind < 0.5:
            for i in squad:
                players[i]["xp"] = {g: 0.5 for g in GWS}
        ruled_out, weeks = rng.sample(squad, rng.choice([0, 0, 1, 2, 3, 4])), GWS[:1]
    for i in ruled_out:
        players[i]["out"] = True
        players[i]["xp"] = {**players[i]["xp"], **{g: 0.0 for g in weeks}}
    sell = selling(rng, players, squad)
    bank = round(rng.uniform(0, 3), 1)
    return players, squad, sell, bank, ft0, ruled_out


def plan_live(players, squad, sell, bank, ft0):
    """strategy_plans + vs_roll + recommended, as build.py runs them."""
    plans, notes = optimise.strategy_plans(players, squad, sell, bank, ft0, GWS, live_options(ft0))
    if "roll" in plans:
        for pl in plans.values():
            pl["vs_roll"] = round(pl["value"] - plans["roll"]["value"], 2)
    return plans, notes, optimise.recommended(plans)["balanced"]


def probe_out(players, squad, sell, bank, ft0):
    """Independent of strategy_plans: the fewest ruled-out starters any hit-free plan can field this week (ruled-out
    players' week-1 xP set to OUT_PENALTY so free transfers and the bench go to replacing them first)."""
    pen = {i: (dict(p, xp={**p["xp"], GWS[0]: optimise.OUT_PENALTY}) if p.get("out") else p) for i, p in players.items()}
    r = optimise.solve(pen, squad, sell, bank, ft0, GWS, max_hits=0)
    return None if r is None else len(optimise.no_chance_starters(r, players))


def moves(plan, week=None):
    weeks = plan["weeks"] if week is None else [plan["weeks"][week]]
    return sum(len(w["in"]) for w in weeks)


class PlannerRuleProperties(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._cap = optimise.SOLVE_TIME_CAP
        optimise.SOLVE_TIME_CAP = TIME_CAP
        cls.cases = {}
        for seed in SEEDS:
            players, squad, sell, bank, ft0, ruled_out = case(seed)
            plans, notes, rec = plan_live(players, squad, sell, bank, ft0)
            cls.cases[seed] = dict(players=players, squad=squad, sell=sell, bank=bank, ft0=ft0, ruled_out=ruled_out,
                                   plans=plans, notes=notes, rec=rec)

    @classmethod
    def tearDownClass(cls):
        optimise.SOLVE_TIME_CAP = cls._cap

    def each(self):
        """(seed, case) for every case that has plans and a Roll plan; a case without them fails here, by seed."""
        out = []
        for seed, c in self.cases.items():
            with self.subTest(seed=seed, check="has plans"):
                self.assertTrue(c["plans"], f"seed {seed}: no plans; notes: {c['notes']}")
                self.assertIn("roll", c["plans"], f"seed {seed}: no Roll plan; notes: {c['notes']}")
                out.append((seed, c))
        return out

    def test_cases_cover_the_rules(self):
        """The generator must reach the cases the rules are about, or the properties pass without testing anything."""
        hit_cases = sum(any(sum(w["hits"] for w in pl["weeks"]) for pl in c["plans"].values())
                        for c in self.cases.values())
        refused = sum(len(c["ruled_out"]) == 4 and c["ft0"] == 1 and not any(sum(w["hits"] for w in pl["weeks"])
                      for pl in c["plans"].values()) for c in self.cases.values())
        roll_recs = sum(c["rec"] == "roll" for c in self.cases.values())
        move_recs = sum(c["rec"] not in (None, "roll") for c in self.cases.values())
        self.assertGreater(hit_cases, 0, "no case took a necessary hit")
        self.assertGreater(refused, 0, "no injury crisis where the hit didn't pay and was refused")
        self.assertGreater(roll_recs, 0, "no case recommended rolling")
        self.assertGreater(move_recs, 0, "no case recommended a move")

    def test_no_hit_for_points(self):
        for seed, c in self.each():
            for k, pl in c["plans"].items():
                hits = [w["hits"] for w in pl["weeks"]]
                self.assertEqual(hits[1:], [0] * (len(hits) - 1), f"seed {seed} {k}: a hit after week 1")
                self.assertLessEqual(hits[0], optimise.NECESSARY_HITS, f"seed {seed} {k}: {hits[0]} hits in week 1")
                if not c["ruled_out"]:
                    self.assertEqual(hits[0], 0, f"seed {seed} {k}: a hit with nobody ruled out")

    def test_a_hit_is_only_a_necessary_hit(self):
        for seed, c in self.each():
            hit_plans = {k: pl for k, pl in c["plans"].items() if sum(w["hits"] for w in pl["weeks"])}
            if not hit_plans:
                continue
            need = probe_out(c["players"], c["squad"], c["sell"], c["bank"], c["ft0"])
            free = optimise.solve(c["players"], c["squad"], c["sell"], c["bank"], c["ft0"], GWS, max_hits=0)
            for k, pl in hit_plans.items():
                with self.subTest(seed=seed, plan=k):
                    self.assertTrue(need, f"seed {seed} {k}: a hit though a hit-free plan can field eleven who can play")
                    self.assertTrue(pl.get("necessary_hit"), f"seed {seed} {k}: hit not marked necessary")
                    self.assertLess(len(optimise.no_chance_starters(pl, c["players"])), need,
                                    f"seed {seed} {k}: the hit doesn't field more players who can play")
                    # judged against the best hit-free plan solved here, not the plan's own hit_gain (the "two" option
                    # shares Balanced's hit plan without one: it has no hit-free plan of its own to compare with)
                    if free is not None:
                        self.assertGreaterEqual(pl["value"] - free["value"], optimise.MIN_PROFIT - optimise.TIE,
                                                f"seed {seed} {k}: hit gains {pl['value'] - free['value']:+.2f} on no hit")

    def test_rolling_is_always_weighed(self):
        for seed, c in self.each():
            plans = c["plans"]
            roll, none_v = plans["roll"], None
            self.assertEqual(moves(roll, 0), 0, f"seed {seed}: Roll moves in week 1")
            for k, pl in plans.items():
                if moves(pl, 0):
                    self.assertGreaterEqual(pl["value"] - roll["value"], optimise.MIN_PROFIT - EPS,
                                            f"seed {seed} {k}: a week-1 move under the profit rule against rolling")
                if moves(pl):
                    self.assertGreaterEqual(pl["vs_none"], optimise.MIN_PROFIT - EPS,
                                            f"seed {seed} {k}: moves under the profit rule against keeping the squad")
                else:
                    none_v = pl["value"]
            if none_v is not None:   # a plan with no moves is the keep-squad plan: nothing may score below it
                for k, pl in plans.items():
                    self.assertGreaterEqual(pl["value"], none_v - optimise.TIE, f"seed {seed} {k}: worse than no moves")
            rec = c["rec"]
            self.assertIn(rec, optimise.RECOMMEND_OPTIONS, f"seed {seed}: recommended {rec}")
            if rec != "roll":
                self.assertGreaterEqual(plans[rec]["vs_roll"], optimise.MIN_PROFIT - 0.01,
                                        f"seed {seed}: recommends {rec} for {plans[rec]['vs_roll']} over rolling")

    def test_the_profit_bar_asks_for_a_gain(self):
        """The properties above read MIN_PROFIT from optimise.py, as it is a tuned setting (FL-301). The rule under it
        is fixed: no moves for the sake of it, only for a projected net gain, so the bar must stay above zero, and the
        recommended plan uses the same bar (FL-110)."""
        self.assertGreater(optimise.MIN_PROFIT, 0)
        self.assertEqual(optimise.RECOMMEND_MARGIN, optimise.MIN_PROFIT)

    def test_every_plan_keeps_fpl_rules(self):
        for seed, c in self.each():
            for k, pl in c["plans"].items():
                self.assertEqual(problems(pl, c["players"], c["squad"], c["sell"], c["bank"], c["ft0"],
                                          max_hits=optimise.NECESSARY_HITS), [], f"seed {seed} {k}")


class BestSquadStays(unittest.TestCase):
    def test_a_squad_nobody_can_improve_makes_no_moves(self):
        """Metamorphic: make every squad player far better than anyone on the market. No move can then gain, so every
        plan keeps the squad and Roll is recommended."""
        cap = optimise.SOLVE_TIME_CAP
        optimise.SOLVE_TIME_CAP = TIME_CAP
        try:
            for seed in range(600, 604):
                rng = random.Random(seed)
                players = league(rng, GWS)
                squad = random_squad(rng, players)
                for i in squad:
                    players[i]["xp"] = {g: 20.0 for g in GWS}
                sell, bank, ft0 = selling(rng, players, squad), round(rng.uniform(0, 3), 1), rng.randint(1, 5)
                plans, notes, rec = plan_live(players, squad, sell, bank, ft0)
                with self.subTest(seed=seed):
                    self.assertIn("roll", plans, notes)
                    for k, pl in plans.items():
                        self.assertEqual(moves(pl), 0, f"seed {seed} {k}: moves out of a squad nobody can improve")
                    self.assertEqual(rec, "roll", f"seed {seed}")
        finally:
            optimise.SOLVE_TIME_CAP = cap


if __name__ == "__main__":
    unittest.main()
