"""FL-300: no strategy takes a hit for points; the only hit is a necessary hit (GLOSSARY).

A necessary hit is allowed in the first plan week, at most optimise.NECESSARY_HITS, when Balanced's best hit-free plan
(free transfers and bench used) would still start a player with no chance of playing ("out", from optimise.no_chance).
It is kept only if it starts fewer such players and beats the hit-free plan by MIN_PROFIT."""
import os, random, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import optimise  # noqa: E402
import strategy_replay as sr  # noqa: E402
from test_plan_properties import league, random_squad, selling, problems  # noqa: E402

GWS = [11, 12, 13]


def setup(n_out, seed=7):
    """A random league and squad with n_out of the squad's five defenders ruled out (0 xP, "out") for the whole plan,
    and everyone else in the squad doing fine. The XI needs three defenders, so with 4 out and one free transfer the
    best hit-free XI still starts one player who can't play."""
    rng = random.Random(seed)
    players = league(rng, GWS)
    for p in players.values():
        p["ok"] = True
    squad = random_squad(rng, players)
    defs = [i for i in squad if players[i]["pos"] == "DEF"]
    for i in defs[:n_out]:
        players[i].update(xp={g: 0.0 for g in GWS}, out=True)
    for i in squad:
        if i not in defs[:n_out]:
            players[i]["xp"] = {g: 4.0 for g in GWS}
    return players, squad, selling(rng, players, squad), 5.0


def plans_for(n_out, modes=("balanced", "safe", "chase")):
    players, squad, sell, bank = setup(n_out)
    eo = {i: 0.2 for i in players}
    plans, notes = optimise.strategy_plans(players, squad, sell, bank, 1, GWS, [("best", None), ("roll", 0)],
                                           eo=eo, modes=modes, strategies=sr.REPLAY_STRATEGY,
                                           budgets=sr.REPLAY_BUDGETS, time_limit=20)
    return plans, notes, players, squad, sell, bank


class NecessaryHit(unittest.TestCase):
    def test_hit_taken_when_free_transfers_and_bench_cannot_field_eleven_who_play(self):
        plans, notes, players, squad, sell, bank = plans_for(4)
        self.assertTrue(any(n.startswith("necessary hit allowed this week") for n in notes), notes)
        for key in ("best", "safe_best", "chase_best"):
            pl = plans[key]
            self.assertEqual([w["hits"] for w in pl["weeks"]], [1, 0, 0], key)
            self.assertTrue(pl["necessary_hit"], key)
            self.assertEqual(optimise.no_chance_starters(pl, players), [], key)
            self.assertGreaterEqual(pl["hit_gain"], optimise.MIN_PROFIT, key)
            self.assertEqual(problems(pl, players, squad, sell, bank, 1, max_hits=1), [], key)

    def test_no_hit_when_the_free_transfer_is_enough(self):
        plans, notes, *_ = plans_for(3)
        self.assertFalse(any(n.startswith("necessary hit allowed") for n in notes), notes)
        for key, pl in plans.items():
            self.assertEqual(sum(w["hits"] for w in pl["weeks"]), 0, key)

    def test_no_hit_for_points_alone(self):
        """A weak squad where a -4 would pay on points: nobody is ruled out, so no strategy takes it."""
        players, squad, sell, bank = setup(0)
        for i in squad:
            players[i]["xp"] = {g: 0.5 for g in GWS}
        plans, _ = optimise.strategy_plans(players, squad, sell, bank, 1, GWS, [("best", None), ("two", 2)],
                                           eo={i: 0.2 for i in players}, time_limit=20)
        self.assertNotIn("two", plans)   # two moves on one free transfer needs a hit that isn't necessary
        for key, pl in plans.items():
            self.assertEqual(sum(w["hits"] for w in pl["weeks"]), 0, key)


class NoChance(unittest.TestCase):
    def test_follows_fpl_flags(self):
        self.assertTrue(optimise.no_chance("u", None))
        for st in ("i", "s", "n"):
            self.assertTrue(optimise.no_chance(st, 0))
            self.assertFalse(optimise.no_chance(st, None))    # flagged with no chance given: the model assumes 50%
            self.assertFalse(optimise.no_chance(st, 25))
        self.assertFalse(optimise.no_chance("d", 0))         # doubtful is never 'no chance'
        self.assertFalse(optimise.no_chance("a", None))

    def test_per_week_hit_cap(self):
        players, squad, sell, bank = setup(0)
        with self.assertRaises(ValueError):
            optimise.solve(players, squad, sell, bank, 1, GWS, max_hits=[1, 0])


if __name__ == "__main__":
    unittest.main()
