"""FL-388: the model's own team (follow_model.py): it is carried forward, never started again from your squad."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import follow_model  # noqa: E402

SHAPE = ["GKP"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
POS = {i: p for i, p in enumerate(SHAPE, 1)}
POS[16] = "MID"      # not owned at first
XI = [1, 3, 4, 5, 6, 8, 9, 10, 11, 13, 14]
BENCH = [2, 7, 12, 15]


def week(gw, **changes):
    return {"gw": gw, "source": "live", "built": "x", "plan": "roll", "ft": 1, "out": [], "in": [], "hits": 0, "xi": XI,
            "bench": BENCH, "captain": 13, "vice": 8, "exp": 50.0, "squad": list(range(1, 16)),
            "buy": {str(i): 5.0 for i in range(1, 16)}, "bank": 1.0, "ft_next": 2, **changes}


def players(gws, xp=None, price=5.0):
    return {i: {"pos": POS[i], "team": i, "price": price, "xp": {g: (xp or {}).get(i, 3.0) for g in gws}, "ok": True, "p10": {},
                "nailed": 100, "out": False} for i in POS}


def live(points, missed=()):
    return {"elements": [{"id": i, "stats": {"minutes": 0 if i in missed else 90, "total_points": points.get(i, 2)}} for i in POS]}


class Plan(unittest.TestCase):
    GWS = [11, 12, 13, 14, 15]

    def test_moves_carry_forward(self):
        """A clear upgrade is bought from the team's own money and free transfers, at FPL's selling price."""
        pl = players(self.GWS, {16: 9.0, 12: 0.5})
        pl[12]["price"] = 5.5           # bought at 5.0: sells for 5.2
        pl[16]["price"] = 6.0
        w = follow_model.plan_week(11, self.GWS, pl, week(10), "live", "now")
        self.assertEqual((w["out"], w["in"], w["hits"]), ([12], [16], 0))
        self.assertEqual((w["bank"], w["ft"], w["ft_next"]), (0.2, 2, 2))
        self.assertIn(16, w["squad"])
        self.assertNotIn("12", w["buy"])
        self.assertEqual(w["buy"]["16"], 6.0)
        after = follow_model.plan_week(12, self.GWS, pl, w, "live", "now")   # it keeps him: not your squad again
        self.assertIn(16, after["squad"])
        self.assertEqual(after["in"], [])

    def test_owned_player_missing_from_the_forecast_raises(self):
        pl = players(self.GWS)
        del pl[7]
        with self.assertRaisesRegex(ValueError, r"\[7\]"):
            follow_model.plan_week(11, self.GWS, pl, week(10), "live", "now")

    def test_sell_price(self):
        self.assertEqual([follow_model.sell_price(5.0, p) for p in (4.8, 5.0, 5.1, 5.2, 5.5)], [4.8, 5.0, 5.0, 5.1, 5.2])


class Weeks(unittest.TestCase):
    def test_gap_is_carried_over_and_said(self):
        out = follow_model.fill({10: week(10), 12: week(12)}, 12)
        self.assertEqual([out[g]["source"] for g in (10, 11, 12)], ["live", "carried", "live"])
        self.assertEqual((out[11]["squad"], out[11]["out"], out[11]["ft_next"]), (out[10]["squad"], [], 3))

    def test_live_file_wins_over_the_seed(self):
        with tempfile.TemporaryDirectory() as tmp:
            seed = Path(tmp) / "seed.json"
            seed.write_text(json.dumps({"weeks": [week(10, source="rebuilt"), week(11, source="rebuilt")]}))
            follow_model.save(tmp, week(11))
            self.assertEqual({g: w["source"] for g, w in follow_model.load(seed, tmp).items()}, {10: "rebuilt", 11: "live"})

    def test_no_seed_raises(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(OSError):
            follow_model.load(Path(tmp) / "none.json", tmp)

    def test_committed_seed_is_one_team(self):
        """Every rebuilt week's squad is the week before's with its moves made, within budget and FPL's shape."""
        with tempfile.TemporaryDirectory() as tmp:   # no live files: the seed alone
            weeks = list(follow_model.load(ROOT / "follow_seed.json", tmp).values())
        self.assertEqual(weeks[0]["gw"], follow_model.START_GW)
        for a, b in zip(weeks, weeks[1:]):
            self.assertEqual(b["gw"], a["gw"] + 1)
            self.assertEqual(set(b["squad"]), set(a["squad"]) - set(b["out"]) | set(b["in"]))
            self.assertEqual(b["ft"], a["ft_next"])
        for w in weeks:
            self.assertEqual((len(set(w["squad"])), set(w["xi"] + w["bench"])), (15, set(w["squad"])))
            self.assertGreaterEqual(w["bank"], 0)
            self.assertLessEqual(len(w["in"]), w["ft"] + w["hits"])


class Section(unittest.TestCase):
    def build(self, weeks=None, you=(10, 11), avg=(50, 40), **live_changes):
        lives = {10: live({13: 10}), 11: live({13: 10, 8: 6}, missed=(13,)), **live_changes}
        return follow_model.section(weeks or {10: week(10), 11: week(11, hits=1), 12: week(12)}, lives, [9, 10, 11],
                                    [{"id": 10, "average_entry_score": avg[0]}, {"id": 11, "average_entry_score": avg[1]}],
                                    [{"gw": g, "you_net": 60} for g in you], [{"gw": 11, "key": "3xc", "earned": 13}], POS, 12)

    def test_scores_with_fpl_rules(self):
        out = self.build()
        # GW10: ten players on 2 and the captain 10 twice. GW11: he didn't play, so the vice's 6 count twice, a
        # substitute brings 2, and the hit costs 4.
        self.assertEqual([w["model"] for w in out["weeks"]], [10 * 2 + 20, 9 * 2 + 12 + 2 - 4])
        self.assertEqual(out["total"], {"model": 68, "you": 120, "avg": 90, "chip_pts": 13})
        self.assertEqual((out["beat_avg"], out["skipped"], out["next"]["gw"]), (0, [], 12))

    def test_missing_points_or_average_leaves_the_week_out_of_every_total(self):
        for changes in ({"you": (10,)}, {"avg": (50, None)}, {"avg": (50, 0)}):
            with self.subTest(changes):
                out = self.build(**changes)
                self.assertEqual((out["skipped"], out["total"]["model"], out["total"]["avg"]), ([11], 40, 50))

    def test_no_team_for_the_week_to_come(self):
        self.assertIsNone(self.build(weeks={10: week(10), 11: week(11)})["next"])


if __name__ == "__main__":
    unittest.main()
