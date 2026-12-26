"""FL-377: every replay starts with the squad the 5-gameweek version picks, whatever --plan-gws is, so a plan-length
comparison judges the weekly planning and not a different first squad.

Before the fix the starting squad was solved over the plan's own length: a plan of 8 started with players whose good
fixtures come in weeks 6-8, and the two sides of the comparison were never the same team."""
import os, sys, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import strategy_replay as sr  # noqa: E402

SEASON, K = "2024-25", 5
SHAPE = {"GKP": 4, "DEF": 10, "MID": 10, "FWD": 6}   # twice a squad: half good now, half good from week 6
ET = {"GKP": 1, "DEF": 2, "MID": 3, "FWD": 4}


def pool():
    """{pid: (pos, club, now)}: `now` players score well in weeks 1-5 of the plan, the others only from week 6."""
    out, pid = {}, 0
    for pos, n in SHAPE.items():
        for i in range(n):
            pid += 1
            out[pid] = (pos, pid % 15 + 1, i % 2 == 0)
    return out


POOL = pool()


def fake_projections(ctx, team_at, price, k, last, sim, season=None, conf_dates=None, n=None):
    gws = list(range(k, min(k + (n or sr.H), last + 1)))
    pl = {}
    for pid, (pos, club, now) in POOL.items():
        xp = {g: (4.0 + pid / 100 if now else 1.0) if g < k + 5 else (1.0 if now else 30.0) for g in gws}
        if not now and pid % 4 == 0:
            xp[k] = 9.0                       # good this week only: a plan shorter than 5 weeks would start with him
        pl[pid] = {"pos": pos, "team": club, "price": 5.0, "xp": xp, "ok": True, "p10": {g: 0.0 for g in gws},
                   "nailed": 100, "name": str(pid)}
    return pl, gws


def start_squad(plan_gws, seed=0):
    """The squad a one-week replay with this plan length starts from."""
    seen = {}

    def spy(m, pl, squad, *a, **k):
        seen["squad"] = sorted(squad)
        return real(m, pl, squad, *a, **k)

    real = sr.solve_mode_plan
    ctx = {"elements": {p: {"element_type": ET[v[0]], "team": v[1]} for p, v in POOL.items()}, "pts_gw": {},
           "pstats": {}, "fixtures": [], "boot": {}}
    prices = {g: {p: 5.0 for p in POOL} for g in range(K, 39)}
    with mock.patch.object(sr, "H", plan_gws), \
            mock.patch.object(sr.bench, "_season", return_value=(ctx, lambda pid, k: None)), \
            mock.patch.object(sr, "season_tables", return_value=(prices, {})), \
            mock.patch.object(sr, "load_fixture_dates", return_value={}), \
            mock.patch.object(sr, "check_week_scored"), \
            mock.patch.object(sr, "make_projections", fake_projections), \
            mock.patch.object(sr, "solve_mode_plan", spy):
        sr.replay(SEASON, K, K, 0, modes=("balanced",), seed=seed, quiet=True)
    return seen["squad"]


class SameStartWhateverThePlanLength(unittest.TestCase):
    def test_longer_plans_start_with_the_five_gameweek_squad(self):
        for seed in (0, 3):
            five = start_squad(5, seed)
            for n in (6, 8):
                self.assertEqual(start_squad(n, seed), five, f"plan of {n}, seed {seed}")

    def test_a_shorter_plan_starts_with_the_five_gameweek_squad(self):
        self.assertEqual(start_squad(1), start_squad(5))

    def test_seeds_still_change_the_start(self):
        self.assertNotEqual(start_squad(5, 0), start_squad(5, 3))


if __name__ == "__main__":
    unittest.main()
