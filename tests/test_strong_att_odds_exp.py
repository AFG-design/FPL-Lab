"""Self-contained unit tests for tools/strong_att_odds_exp.py and tools/strong_att_forward.py.

Uses synthetic minimal FPL payloads so tests never depend on gitignored raw/ files or network.
"""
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
    record_auto,
    score_forward_logs,
)


def _synthetic_fpl_data():
    """Build minimal valid (boot, fx, lives) payloads with GW1-10 finished and GW11-12 upcoming."""
    teams = [
        {"id": 1, "name": "Strong FC", "short_name": "STR", "code": 1},
        {"id": 2, "name": "Mid FC", "short_name": "MID", "code": 2},
        {"id": 3, "name": "Weak FC", "short_name": "WEA", "code": 3},
        {"id": 4, "name": "Other FC", "short_name": "OTH", "code": 4},
    ]
    elements = [
        {
            "id": i, "code": 100 + i, "web_name": f"P{i}", "team": ((i - 1) % 4) + 1,
            "element_type": 3, "now_cost": 60, "status": "a", "news": "",
            "chance_of_playing_next_round": 100, "minutes": 900,
            "expected_goals": "3.0", "expected_assists": "2.0",
            "goals_scored": 3, "assists": 2, "clean_sheets": 3,
            "goals_conceded": 10, "saves": 0, "bonus": 5, "bps": 200,
            "yellow_cards": 1, "red_cards": 0, "penalties_missed": 0,
            "penalties_saved": 0, "own_goals": 0, "starts": 10,
            "total_points": 45, "selected_by_percent": "5.0",
        }
        for i in range(1, 5)
    ]
    events = []
    for g in range(1, 10):
        events.append({
            "id": g, "deadline_time": f"2026-09-{g:02d}T11:00:00Z",
            "finished": True, "is_current": False, "is_next": False,
        })
    events.extend([
        {"id": 10, "deadline_time": "2026-11-06T18:30:00Z", "finished": True, "is_current": True, "is_next": False},
        {"id": 11, "deadline_time": "2026-11-21T11:00:00Z", "finished": False, "is_current": False, "is_next": False},
        {"id": 12, "deadline_time": "2026-11-27T18:30:00Z", "finished": False, "is_current": False, "is_next": True},
    ])
    boot = {
        "teams": teams,
        "elements": elements,
        "element_types": [
            {"id": 1, "singular_name_short": "GKP"},
            {"id": 2, "singular_name_short": "DEF"},
            {"id": 3, "singular_name_short": "MID"},
            {"id": 4, "singular_name_short": "FWD"},
        ],
        "events": events,
        "game_config": {
            "scoring": {
                "short_play": 1, "long_play": 2, "assists": 3, "saves": 1,
                "goals_scored": {"GKP": 10, "DEF": 6, "MID": 5, "FWD": 4},
                "clean_sheets": {"GKP": 4, "DEF": 4, "MID": 1, "FWD": 0},
                "goals_conceded": {"GKP": -1, "DEF": -1, "MID": 0, "FWD": 0},
                "yellow_cards": -1, "red_cards": -3, "own_goals": -2,
                "penalties_saved": 5, "penalties_missed": -2,
            }
        },
    }
    fx = []
    fid = 1
    # GW1-10: Strong FC (team 1) scores heavily so its pre-deadline att > 1.10
    for g in range(1, 11):
        fx.append({
            "id": fid, "event": g, "finished": True, "kickoff_time": f"2026-09-{g:02d}T14:00:00Z",
            "team_h": 1, "team_a": 3, "team_h_score": 4, "team_a_score": 0,
            "team_h_difficulty": 2, "team_a_difficulty": 4, "stats": [],
        })
        fid += 1
        fx.append({
            "id": fid, "event": g, "finished": True, "kickoff_time": f"2026-09-{g:02d}T14:00:00Z",
            "team_h": 2, "team_a": 4, "team_h_score": 1, "team_a_score": 1,
            "team_h_difficulty": 3, "team_a_difficulty": 3, "stats": [],
        })
        fid += 1
    # GW11 & GW12 upcoming
    for g, ko in ((11, "2026-11-21T15:00:00Z"), (12, "2026-11-28T15:00:00Z")):
        fx.append({
            "id": fid, "event": g, "finished": False, "kickoff_time": ko,
            "team_h": 1, "team_a": 2, "team_h_score": None, "team_a_score": None,
            "team_h_difficulty": 2, "team_a_difficulty": 4, "stats": [],
        })
        fid += 1
        fx.append({
            "id": fid, "event": g, "finished": False, "kickoff_time": ko,
            "team_h": 3, "team_a": 4, "team_h_score": None, "team_a_score": None,
            "team_h_difficulty": 3, "team_a_difficulty": 3, "stats": [],
        })
        fid += 1

    lives = {}
    for g in range(1, 11):
        lives[g] = {
            "elements": [
                {"id": i, "explain": [], "stats": {
                    "minutes": 90, "goals_scored": 1 if i == 1 else 0, "assists": 0,
                    "clean_sheets": 1 if i == 1 else 0, "goals_conceded": 0 if i == 1 else 2,
                    "own_goals": 0, "penalties_saved": 0, "penalties_missed": 0,
                    "yellow_cards": 0, "red_cards": 0, "saves": 0, "bonus": 0, "bps": 20,
                    "expected_goals": "3.0" if i == 1 else "0.8", "expected_assists": "0.2",
                    "starts": 1, "total_points": 8 if i == 1 else 2,
                }}
                for i in range(1, 5)
            ]
        }
    return boot, fx, lives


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

    def test_build_gw_record_refuses_finished_gw_and_computes_strong_vs_non_strong(self):
        boot, fx, lives = _synthetic_fpl_data()
        gw11_fx = [f for f in fx if f["event"] == 11]
        with tempfile.TemporaryDirectory() as td:
            # GW10 is finished -> must refuse
            with self.assertRaises(ValueError):
                build_gw_record(10, hist_dir=td, boot=boot, fx=fx, lives=lives, priors_path=os.path.join(td, "none"), odds_path=os.path.join(td, "none"))

            # GW11 is unfinished with a valid pre-deadline snapshot
            with open(os.path.join(td, "fixture_odds_gw11.json"), "w") as fh:
                json.dump({
                    "gw": 11,
                    "deadline": "2026-11-21T11:00:00Z",
                    "snapshots": {
                        "3": {
                            "built": "2026-11-21T08:00:00+00:00",
                            "rows": [{"fixture": f["id"], "lam_h": 2.4, "lam_a": 0.9} for f in gw11_fx],
                        }
                    },
                }, fh)
            rec = build_gw_record(11, hist_dir=td, boot=boot, fx=fx, lives=lives, priors_path=os.path.join(td, "none"), odds_path=os.path.join(td, "none"))
            self.assertEqual(rec["gw"], 11)
            self.assertEqual(rec["odds_snapshot_label"], "3")
            self.assertEqual(len(rec["rows"]), 4)
            self.assertEqual(rec["missing_odds"], 0)
            self.assertTrue(any(r["is_strong"] for r in rec["rows"]))
            for r in rec["rows"]:
                if not r["is_strong"]:
                    self.assertAlmostEqual(r["base_mu"], r["cand_mu"], places=5)
                else:
                    expected_base = (1.0 - BASE_DIRECT_W) * r["mu_rating"] + BASE_DIRECT_W * r["lam_mkt"]
                    expected_cand = (1.0 - CAND_STRONG_DIRECT_W) * r["mu_rating"] + CAND_STRONG_DIRECT_W * r["lam_mkt"]
                    self.assertAlmostEqual(r["base_mu"], expected_base, places=4)
                    self.assertAlmostEqual(r["cand_mu"], expected_cand, places=4)

    def test_record_auto_lifecycle_and_deadline_freeze(self):
        """record_auto waits for odds, captures 72h, refreshes on 24h, skips duplicate, freezes after deadline."""
        boot, fx, lives = _synthetic_fpl_data()
        gw12_fx = [f for f in fx if f["event"] == 12]
        rows_72 = [{"fixture": f["id"], "lam_h": 1.8, "lam_a": 1.1} for f in gw12_fx]
        rows_24 = [{"fixture": f["id"], "lam_h": 1.9, "lam_a": 1.0} for f in gw12_fx]

        with tempfile.TemporaryDirectory() as td:
            none_p = os.path.join(td, "none")
            # 1. No fixture_odds_gw12.json yet -> skip cleanly
            r0 = record_auto(
                now=dt.datetime(2026, 11, 24, 12, 0, tzinfo=dt.timezone.utc),
                hist_dir=td, boot=boot, fx=fx, lives=lives, priors_path=none_p, odds_path=none_p,
            )
            self.assertEqual(r0["action"], "skip")
            self.assertFalse(os.path.exists(os.path.join(td, "strong_att_exp_gw12.json")))

            # 2. 72h snapshot arrives -> records GW12
            fo_path = os.path.join(td, "fixture_odds_gw12.json")
            with open(fo_path, "w") as fh:
                json.dump({
                    "gw": 12,
                    "deadline": "2026-11-27T18:30:00Z",
                    "snapshots": {"72": {"built": "2026-11-24T19:07:00+00:00", "rows": rows_72}},
                }, fh)
            r1 = record_auto(
                now=dt.datetime(2026, 11, 24, 19, 8, tzinfo=dt.timezone.utc),
                hist_dir=td, boot=boot, fx=fx, lives=lives, priors_path=none_p, odds_path=none_p,
            )
            self.assertEqual(r1["action"], "recorded")
            self.assertEqual(r1["snapshot_label"], "72")
            out_path = os.path.join(td, "strong_att_exp_gw12.json")
            with open(out_path) as fh:
                saved1 = json.load(fh)
            self.assertEqual(saved1["first_recorded_at"], "2026-11-24T19:08:00Z")
            self.assertEqual(saved1["recorded_at"], "2026-11-24T19:08:00Z")

            # 3. Same snapshot on next hourly refresh -> no-op skip
            r2 = record_auto(
                now=dt.datetime(2026, 11, 25, 10, 0, tzinfo=dt.timezone.utc),
                hist_dir=td, boot=boot, fx=fx, lives=lives, priors_path=none_p, odds_path=none_p,
            )
            self.assertEqual(r2["action"], "skip")

            # 4. 24h snapshot arrives before deadline -> updates while preserving first_recorded_at
            with open(fo_path, "w") as fh:
                json.dump({
                    "gw": 12,
                    "deadline": "2026-11-27T18:30:00Z",
                    "snapshots": {
                        "72": {"built": "2026-11-24T19:07:00+00:00", "rows": rows_72},
                        "24": {"built": "2026-11-26T19:07:00+00:00", "rows": rows_24},
                    },
                }, fh)
            r3 = record_auto(
                now=dt.datetime(2026, 11, 26, 19, 8, tzinfo=dt.timezone.utc),
                hist_dir=td, boot=boot, fx=fx, lives=lives, priors_path=none_p, odds_path=none_p,
            )
            self.assertEqual(r3["action"], "updated")
            self.assertEqual(r3["snapshot_label"], "24")
            with open(out_path) as fh:
                saved2 = json.load(fh)
            self.assertEqual(saved2["first_recorded_at"], "2026-11-24T19:08:00Z")
            self.assertEqual(saved2["recorded_at"], "2026-11-26T19:08:00Z")

            # 5. After deadline passes -> strictly frozen, refuses to touch file
            r4 = record_auto(
                now=dt.datetime(2026, 11, 27, 18, 30, tzinfo=dt.timezone.utc),
                hist_dir=td, boot=boot, fx=fx, lives=lives, priors_path=none_p, odds_path=none_p,
            )
            self.assertEqual(r4["action"], "skip")
            self.assertIn("frozen", r4["reason"])

    def test_record_auto_via_api_without_raw_dir(self):
        """As in CI: no raw/ folder, so record_auto fetches boot, fixtures and live GWs from the FPL API.

        Regression: record_auto passed use_api=True with the fetched boot/fx, but build_gw_record ignored use_api
        once boot/fx were supplied and listed raw/ for the live GWs, crashing with FileNotFoundError on every refresh.
        """
        from unittest import mock
        import tools.strong_att_forward as saf

        boot, fx, lives = _synthetic_fpl_data()
        rows = [{"fixture": f["id"], "lam_h": 1.8, "lam_a": 1.1} for f in fx if f["event"] == 12]

        def fake_fpl(path):
            if path == "/bootstrap-static/":
                return boot
            if path == "/fixtures/":
                return fx
            g = int(path.split("/")[2])
            return lives.get(g, {"elements": []})   # synthetic data has GW1-10 played; GW11 is unplayed

        with tempfile.TemporaryDirectory() as td:
            none_p = os.path.join(td, "none")
            with open(os.path.join(td, "fixture_odds_gw12.json"), "w") as fh:
                json.dump({"gw": 12, "deadline": "2026-11-27T18:30:00Z",
                           "snapshots": {"72": {"built": "2026-11-24T19:07:00+00:00", "rows": rows}}}, fh)
            with mock.patch.object(saf.odds_mod, "fpl", side_effect=fake_fpl) as fpl:
                r = record_auto(
                    now=dt.datetime(2026, 11, 24, 19, 8, tzinfo=dt.timezone.utc),
                    raw_dir=os.path.join(td, "no_raw_here"), hist_dir=td, priors_path=none_p, odds_path=none_p,
                )
            self.assertEqual(r["action"], "recorded")
            self.assertIn(mock.call("/event/10/live/"), fpl.call_args_list)

    def test_score_forward_logs_checks_both_timestamps_and_missed_gws(self):
        boot, fx, _ = _synthetic_fpl_data()
        f10 = next(f for f in fx if f["event"] == 10 and f["finished"])
        with tempfile.TemporaryDirectory() as td:
            valid_rec = {
                "gw": 10,
                "deadline": "2026-11-06T18:30:00Z",
                "odds_snapshot_built": "2026-11-06T15:30:00Z",
                "recorded_at": "2026-11-06T15:31:00Z",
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
            # Post-deadline recorded_at must be flagged invalid even if odds_snapshot_built was pre-deadline
            late_rec = dict(valid_rec, gw=11, deadline="2026-11-21T11:00:00Z",
                            odds_snapshot_built="2026-11-21T08:00:00Z",
                            recorded_at="2026-11-21T11:05:00Z")
            with open(os.path.join(td, "strong_att_exp_gw10.json"), "w") as fh:
                json.dump(valid_rec, fh)
            with open(os.path.join(td, "strong_att_exp_gw11.json"), "w") as fh:
                json.dump(late_rec, fh)

            res = score_forward_logs(
                hist_dir=td,
                min_gw=10,
                max_gw=12,
                now=dt.datetime(2026, 11, 23, 13, 0, tzinfo=dt.timezone.utc),
                boot=boot,
                fx=fx,
            )
            self.assertEqual(res["recorded_gws"], [10])
            self.assertEqual(res["missed_gws"], [11])
            self.assertEqual(res["next_eligible"]["gw"], 12)
            self.assertEqual(len(res["invalid_files"]), 1)
            self.assertEqual(res["summary"]["n"], 1)
            self.assertIn("PENDING", res["verdict"])

    def _verdict(self, n, gw38):
        """Verdict with `n` scored strong-attack fixtures and GW38 in state `gw38` (None: not in the bootstrap)."""
        from unittest import mock
        import tools.strong_att_forward as saf
        boot, fx, _ = _synthetic_fpl_data()
        boot["events"] = [e for e in boot["events"] if e["id"] != 38]
        if gw38 is not None:
            boot["events"].append({"id": 38, "deadline_time": "2027-05-30T13:30:00Z", "finished": gw38})
        summary = {"n": n,
                   "goals": {"delta_mae": -0.1, "delta_mae_ci": (-0.2, -0.05),
                             "delta_dev": -0.1, "delta_dev_ci": (-0.2, -0.05)},
                   "cs": {"delta_ll": 0.0, "delta_ll_ci": (-0.01, 0.01)}}
        with tempfile.TemporaryDirectory() as td, mock.patch.object(saf, "summarise_subset", return_value=summary):
            return [score_forward_logs(hist_dir=td, max_gw=m, boot=boot, fx=fx,
                                       now=dt.datetime(2027, 4, 20, tzinfo=dt.timezone.utc))["verdict"]
                    for m in (33, 38)]

    def test_no_verdict_before_gw38_has_finished(self):
        for gw38 in (False, None):
            for v in self._verdict(100, gw38):   # --max-gw 33 can't bring it forward
                self.assertTrue(v.startswith("PENDING"), v)
        self.assertTrue(self._verdict(100, True)[1].startswith("PASS"))
        self.assertTrue(self._verdict(99, True)[1].startswith("PENDING"))


if __name__ == "__main__":
    unittest.main()
