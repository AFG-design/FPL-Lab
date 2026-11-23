"""Unit tests for tools/strong_att_odds_exp.py and tools/strong_att_forward.py."""
import datetime as dt
import json
import math
import os
import tempfile
import unittest

from tools.strong_att_odds_exp import (
    BASE_DIRECT_W,
    CAND_STRONG_DIRECT_W,
    CS_K,
    summarise_subset,
)
from tools.strong_att_forward import (
    _select_pre_deadline_snapshot,
    build_gw_record,
    score_forward_logs,
)


class TestStrongAttOddsExp(unittest.TestCase):
    def test_summarise_subset_og_vs_cs_accounting(self):
        """Own goal excluded from act_no_og, but still breaks opposing keeper CS (opp_cs == 0)."""
        rows = [
            {
                "season": "test",
                "gw": 1,
                "base_mu": 2.0,
                "cand_mu": 1.8,
                "base_p_cs": math.exp(-CS_K * 2.0),
                "cand_p_cs": math.exp(-CS_K * 1.8),
                "raw_goals": 1,   # 1 own goal scored by opponent
                "og": 1,
                "act_no_og": 0,   # non-OG goals = 0
                "opp_cs": 0,      # opposing keeper did NOT keep a CS because raw_goals == 1
            },
            {
                "season": "test",
                "gw": 2,
                "base_mu": 1.5,
                "cand_mu": 1.4,
                "base_p_cs": math.exp(-CS_K * 1.5),
                "cand_p_cs": math.exp(-CS_K * 1.4),
                "raw_goals": 0,
                "og": 0,
                "act_no_og": 0,
                "opp_cs": 1,      # opposing keeper kept a CS
            },
        ]
        s = summarise_subset(rows)
        self.assertEqual(s["n"], 2)
        self.assertAlmostEqual(s["mean_delta_mu"], -0.15, places=6)
        self.assertAlmostEqual(s["mean_abs_delta_mu"], 0.15, places=6)
        self.assertAlmostEqual(s["max_abs_delta_mu"], 0.20, places=6)
        self.assertAlmostEqual(s["goals"]["act_no_og"], 0.0, places=6)
        self.assertAlmostEqual(s["goals"]["act_raw"], 0.5, places=6)
        self.assertAlmostEqual(s["cs"]["act_rate"], 0.5, places=6)
        # Candidate is lower -> closer to 0 non-OG goals -> negative delta MAE
        self.assertLess(s["goals"]["delta_mae"], 0.0)

    def test_select_pre_deadline_snapshot_rejects_post_deadline(self):
        dl = dt.datetime(2026, 11, 21, 11, 0, 0, tzinfo=dt.timezone.utc)
        hist_bad = {
            "snapshots": {
                "post": {"built": "2026-11-21T11:00:00+00:00", "rows": [{"fixture": 1, "lam_h": 1.5, "lam_a": 1.0}]}
            }
        }
        with self.assertRaises(ValueError):
            _select_pre_deadline_snapshot(hist_bad, dl)

        hist_ok = {
            "snapshots": {
                "72": {"built": "2026-11-18T11:00:00+00:00", "rows": [{"fixture": 1, "lam_h": 1.5, "lam_a": 1.0}]},
                "3": {"built": "2026-11-21T08:00:00+00:00", "rows": [{"fixture": 1, "lam_h": 1.6, "lam_a": 0.9}]},
                "late": {"built": "2026-11-21T12:00:00+00:00", "rows": [{"fixture": 1, "lam_h": 2.0, "lam_a": 0.5}]},
            }
        }
        label, built, rows = _select_pre_deadline_snapshot(hist_ok, dl)
        self.assertEqual(label, "3")
        self.assertEqual(built, "2026-11-21T08:00:00+00:00")
        self.assertEqual(rows[0]["lam_h"], 1.6)

    def test_build_gw_record_refuses_finished_gw_and_works_on_gw11(self):
        # GW10 is finished in raw/fixtures.json -> must refuse
        with self.assertRaises(ValueError):
            build_gw_record(10)

        # GW11 is unfinished and has pre-deadline snapshots in history/fixture_odds_gw11.json
        rec = build_gw_record(11)
        self.assertEqual(rec["gw"], 11)
        self.assertEqual(rec["odds_snapshot_label"], "3")
        self.assertEqual(len(rec["rows"]), 20)
        self.assertEqual(rec["missing_odds"], 0)
        for r in rec["rows"]:
            if not r["is_strong"]:
                self.assertAlmostEqual(r["base_mu"], r["cand_mu"], places=5)
            else:
                expected_base = (1.0 - BASE_DIRECT_W) * r["mu_rating"] + BASE_DIRECT_W * r["lam_mkt"]
                expected_cand = (1.0 - CAND_STRONG_DIRECT_W) * r["mu_rating"] + CAND_STRONG_DIRECT_W * r["lam_mkt"]
                self.assertAlmostEqual(r["base_mu"], expected_base, places=4)
                self.assertAlmostEqual(r["cand_mu"], expected_cand, places=4)

    def test_score_forward_logs_flags_post_deadline_and_scores_valid(self):
        with tempfile.TemporaryDirectory() as td:
            # Valid record pointing to a finished GW10 fixture (using min_gw=10 for test)
            with open("raw/fixtures.json") as fh:
                fx = json.load(fh)
            f10 = next(f for f in fx if f.get("event") == 10 and f.get("finished"))
            valid_rec = {
                "gw": 10,
                "deadline": "2026-11-06T18:30:00Z",
                "odds_snapshot_built": "2026-11-06T15:30:00Z",
                "rows": [
                    {
                        "gw": 10,
                        "fixture_id": f10["id"],
                        "team": f10["team_h"],
                        "home": True,
                        "is_strong": True,
                        "base_mu": 2.0,
                        "cand_mu": 1.9,
                        "base_p_cs": math.exp(-CS_K * 2.0),
                        "cand_p_cs": math.exp(-CS_K * 1.9),
                    }
                ],
            }
            invalid_rec = dict(valid_rec, gw=11, odds_snapshot_built="2026-11-06T19:00:00Z")
            with open(os.path.join(td, "strong_att_exp_gw10.json"), "w") as fh:
                json.dump(valid_rec, fh)
            with open(os.path.join(td, "strong_att_exp_gw11.json"), "w") as fh:
                json.dump(invalid_rec, fh)

            res = score_forward_logs(hist_dir=td, min_gw=10, max_gw=12)
            self.assertEqual(res["recorded_gws"], [10])
            self.assertEqual(len(res["invalid_files"]), 1)
            self.assertEqual(res["summary"]["n"], 1)
            self.assertIn("PENDING", res["verdict"])


if __name__ == "__main__":
    unittest.main()
