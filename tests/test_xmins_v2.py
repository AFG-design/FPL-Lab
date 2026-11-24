import datetime as dt
import math
import unittest
from collections import defaultdict
import xmins


def _make_ctx(future_mins=0, cost_change_start=0):
    elements = {
        1: {"id": 1, "team": 1, "element_type": 4, "now_cost": 75 + cost_change_start,
            "cost_change_start": cost_change_start},
        2: {"id": 2, "team": 1, "element_type": 4, "now_cost": 55, "cost_change_start": 0},
        3: {"id": 3, "team": 1, "element_type": 4},  # missing now_cost & no history & no prior
    }
    pstats = {
        1: {
            1: {"minutes": 75, "starts": 1},
            2: {"minutes": 70, "starts": 1},
            3: {"minutes": 90, "starts": 1},
            4: {"minutes": future_mins, "starts": 1 if future_mins else 0},
        },
        2: {
            1: {"minutes": 15, "starts": 0},
            2: {"minutes": 0, "starts": 0},
            3: {"minutes": 0, "starts": 0},
            4: {"minutes": future_mins, "starts": 1 if future_mins else 0},
        },
        3: {},
    }
    team_fix = {
        1: [(g, 2, True, {"kickoff_time": f"2026-09-{g:02d}T15:00:00Z"}) for g in range(1, 6)]
    }
    priors = {"1": {"mins": 2400}}
    return {"elements": elements, "pstats": pstats, "team_fix": team_fix, "priors": priors}


def _run_feats(ctx, as_of=4, feats=None):
    team_gws = {1: {1, 2, 3, 4, 5}}
    kick = {(1, g): dt.date(2026, 9, g) for g in range(1, 6)}
    upcoming = defaultdict(lambda: defaultdict(list))
    upcoming[1][as_of].append((2, True))
    return xmins.features(ctx, as_of, team_gws, kick, upcoming, feats=feats)


class TestXminsV2(unittest.TestCase):
    def test_v2_feature_values_and_missing_nan(self):
        ctx = _make_ctx()
        feats = xmins._load()[0]
        fv = _run_feats(ctx, as_of=4, feats=feats)
        f1 = dict(zip(feats, fv[1]))
        f2 = dict(zip(feats, fv[2]))
        f3 = dict(zip(feats, fv[3]))

        # pid 1: started 3 straight (75, 70, 90), sole FWD starter at club
        self.assertEqual(f1["start_streak"], 3.0)
        self.assertEqual(f1["bench_streak"], 0.0)
        self.assertEqual(f1["last_subbed_off"], 0.0)
        self.assertAlmostEqual(f1["mins_when_start_5"], (75 + 70 + 90) / 3.0)
        self.assertAlmostEqual(f1["subbed_off_rate_5"], 2.0 / 3.0)
        self.assertAlmostEqual(f1["season_start_rate"], 1.0)
        self.assertAlmostEqual(f1["team_pos_start_share_5"], 1.0)
        self.assertAlmostEqual(f1["team_pos_mins_share_5"], 235.0 / 250.0)
        self.assertEqual(f1["team_pos_starters_3"], 0.0)
        self.assertEqual(f1["zero_mins_last_3"], 0.0)
        self.assertAlmostEqual(f1["price_m"], 7.5)
        self.assertAlmostEqual(f1["prior_mins"], 2400.0)

        # pid 2: 0 starts, 2 zero-minute rows in last 3 -> mins_when_start_5 & subbed_off_rate_5 are NaN
        self.assertEqual(f2["start_streak"], 0.0)
        self.assertEqual(f2["bench_streak"], 3.0)
        self.assertEqual(f2["zero_mins_last_3"], 2.0)
        self.assertEqual(f2["team_pos_starters_3"], 1.0)  # pid 1 started at same club & pos
        self.assertTrue(math.isnan(f2["mins_when_start_5"]))
        self.assertTrue(math.isnan(f2["subbed_off_rate_5"]))
        self.assertTrue(math.isnan(f2["prior_mins"]))

        # pid 3: no history, no now_cost, no prior -> all NaN (no silent fill)
        for k in ("start_streak", "bench_streak", "mins_when_start_5", "team_pos_start_share_5",
                  "team_pos_starters_3", "price_m", "prior_mins"):
            self.assertTrue(math.isnan(f3[k]), f"{k} should be NaN for zero-history player")

    def test_causal_ignores_future_gws_and_in_season_price_drift(self):
        feats = xmins._load()[0]
        fv_a = _run_feats(_make_ctx(future_mins=0, cost_change_start=0), as_of=4, feats=feats)
        fv_b = _run_feats(_make_ctx(future_mins=90, cost_change_start=6), as_of=4, feats=feats)
        for pid in (1, 2):
            for a, b in zip(fv_a[pid], fv_b[pid]):
                if math.isnan(a):
                    self.assertTrue(math.isnan(b))
                else:
                    self.assertEqual(a, b)

    def test_base_21_subset_still_works(self):
        ctx = _make_ctx()
        del ctx["priors"]
        base_feats = ["round", "was_home", "history_gws", "last_minutes", "last_starts", "minutes_avg_3"]
        fv = _run_feats(ctx, as_of=4, feats=base_feats)
        self.assertEqual(len(fv[1]), len(base_feats))


if __name__ == "__main__":
    unittest.main()
