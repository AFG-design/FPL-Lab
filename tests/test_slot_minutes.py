import unittest

import slot_minutes
import validate


def _sample_fpl():
    teams = [
        {"id": 1, "name": "Arsenal", "short_name": "ARS"},
        {"id": 2, "name": "Leeds", "short_name": "LEE"},
    ]
    players = [
        {"id": 101, "team": 1, "element_type": 1, "first_name": "David", "second_name": "Raya", "web_name": "Raya"},
        {"id": 102, "team": 1, "element_type": 2, "first_name": "Ben", "second_name": "White", "web_name": "White"},
        {"id": 103, "team": 1, "element_type": 2, "first_name": "William", "second_name": "Saliba", "web_name": "Saliba"},
        {"id": 104, "team": 1, "element_type": 2, "first_name": "Gabriel", "second_name": "Magalhaes", "web_name": "Gabriel"},
        {"id": 105, "team": 1, "element_type": 2, "first_name": "Riccardo", "second_name": "Calafiori", "web_name": "Calafiori"},
        {"id": 106, "team": 1, "element_type": 2, "first_name": "Myles", "second_name": "Lewis-Skelly", "web_name": "Lewis-Skelly"},
        {"id": 107, "team": 1, "element_type": 3, "first_name": "Declan", "second_name": "Rice", "web_name": "Rice"},
        {"id": 108, "team": 1, "element_type": 4, "first_name": "Kai", "second_name": "Havertz", "web_name": "Havertz"},
        {"id": 109, "team": 1, "element_type": 3, "first_name": "Bukayo", "second_name": "Saka", "web_name": "Saka"},
    ]
    return teams, players


def _sample_espn_match():
    return {
        "id": "401879999",
        "rosters": [{
            "team_id": "359",
            "team_name": "Arsenal",
            "formation": "4-3-3",
            "starters": [
                {"id": "1", "name": "David Raya", "pos": "G"},
                {"id": "2", "name": "Ben White", "pos": "RB"},
                {"id": "3", "name": "William Saliba", "pos": "CD-R"},
                {"id": "4", "name": "Gabriel Magalhaes", "pos": "CD-L"},
                {"id": "5", "name": "Riccardo Calafiori", "pos": "LB"},
                {"id": "7", "name": "Declan Rice", "pos": "CM"},
                {"id": "9", "name": "Bukayo Saka", "pos": "RF"},
            ],
            "subs": [
                {"id": "6", "name": "Myles Lewis-Skelly", "pos": "SUB"},
                {"id": "8", "name": "Kai Havertz", "pos": "SUB"},
            ],
        }],
        "events": [
            # Like-for-like LB sub at 70': Lewis-Skelly (D) replaces Calafiori (D); ESPN puts [in, out]
            {"type": "subst", "team_id": "359", "team_name": "Arsenal", "min": 70, "extra": 0,
             "participants": [{"id": "6", "name": "Myles Lewis-Skelly"}, {"id": "5", "name": "Riccardo Calafiori"}]},
            # Tactical sub at 80': Havertz (F) replaces White (D) -> must go to tactical_subs, not RB slot
            {"type": "subst", "team_id": "359", "team_name": "Arsenal", "min": 80, "extra": 0,
             "participants": [{"id": "8", "name": "Kai Havertz"}, {"id": "2", "name": "Ben White"}]},
            # Red card at 60' for Saliba -> stops RCB clock at 60'
            {"type": "red", "team_id": "359", "team_name": "Arsenal", "min": 60, "extra": 0,
             "participants": [{"id": "3", "name": "William Saliba"}]},
        ],
    }


class TestSlotMinutes(unittest.TestCase):
    def test_paired_slots_subs_tactical_and_red_card(self):
        teams, players = _sample_fpl()
        out, stats = slot_minutes.build_slot_minutes([_sample_espn_match()], teams, players)
        self.assertEqual(stats["matches"], 1)
        self.assertEqual(stats["teams"], 1)
        self.assertEqual(stats["unmatched_players"], 0)

        ars = out["1"]
        self.assertEqual(ars["matches"], 1)
        self.assertEqual(ars["total_mins"], 90)
        fm = ars["formations"][0]
        self.assertEqual(fm["name"], "4-3-3")
        self.assertEqual(fm["share_pct"], 100.0)

        by_grid = {s["grid"]: s for s in fm["slots"]}
        # Paired CBs stay separate by grid slot while sharing the clean "CB" label
        self.assertEqual(by_grid["2:2"]["label"], "CB")
        self.assertEqual(by_grid["2:2"]["total_mins"], 60)
        self.assertEqual(by_grid["2:2"]["players"][0]["id"], 103)
        self.assertEqual(by_grid["2:2"]["players"][0]["share_pct"], 100.0)

        self.assertEqual(by_grid["2:4"]["label"], "CB")
        self.assertEqual(by_grid["2:4"]["total_mins"], 90)
        self.assertEqual(by_grid["2:4"]["players"][0]["id"], 104)
        self.assertEqual(by_grid["2:4"]["players"][0]["share_pct"], 100.0)

        # Like-for-like LB sub splits 70' / 20'
        lb = by_grid["2:5"]
        self.assertEqual(lb["label"], "LB")
        self.assertEqual(lb["total_mins"], 90)
        self.assertEqual([(p["id"], p["mins"], p["share_pct"]) for p in lb["players"]], [
            (105, 70, 77.8),
            (106, 20, 22.2),
        ])

        # RB stopped at 80' because replacement was a forward (tactical sub)
        rb = by_grid["2:1"]
        self.assertEqual(rb["label"], "RB")
        self.assertEqual(rb["total_mins"], 80)
        self.assertEqual(len(rb["players"]), 1)
        self.assertEqual(rb["players"][0]["id"], 102)

        # Havertz's 10' credited to tactical_subs, not RB
        self.assertEqual(fm["tactical_subs"], [{"id": 108, "name": "Havertz", "pos": "F", "mins": 10}])

    def test_validate_slot_minutes_passes_and_fails(self):
        teams, players = _sample_fpl()
        # build_summary adds the Last 5 window validate now expects (a summary without it gets a warning)
        m = dict(_sample_espn_match(), date="2026-08-16T14:00Z")
        out, _ = slot_minutes.build_summary([m], teams, players, [])
        good_data = {
            "players": [{"id": p["id"]} for p in players],
            "teams": {"1": {"slots": out["1"]}, "2": {"slots": None}},
            "sources": {"slot_minutes": {"ok": True}},
        }
        errors, warnings = [], []
        validate.check_slot_minutes(good_data, errors, warnings)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

        # Unreadable file warning
        errors, warnings = [], []
        validate.check_slot_minutes({"players": [], "teams": {}, "sources": {"slot_minutes": {"ok": False}}}, errors, warnings)
        self.assertEqual(errors, [])
        self.assertTrue(any("unreadable" in w for w in warnings))

        # Unknown player id must fail
        bad = {
            "players": [{"id": 101}],
            "teams": {"1": {"slots": {
                "matches": 1, "total_mins": 90,
                "formations": [{"name": "4-3-3", "matches": 1, "mins": 90, "share_pct": 100.0,
                                "slots": [{"grid": "1:3", "row": 1, "col": 3, "pos": "G", "label": "GK",
                                           "total_mins": 90, "players": [{"id": 99999, "name": "Ghost", "mins": 90, "share_pct": 100.0}]}],
                                "tactical_subs": []}],
            }}},
            "sources": {},
        }
        errors, warnings = [], []
        validate.check_slot_minutes(bad, errors, warnings)
        self.assertTrue(any("unknown player id 99999" in e for e in errors))

        # Share pct not summing to ~100% must fail
        bad_pct = {
            "players": [{"id": 101}],
            "teams": {"1": {"slots": {
                "matches": 1, "total_mins": 90,
                "formations": [{"name": "4-3-3", "matches": 1, "mins": 90, "share_pct": 100.0,
                                "slots": [{"grid": "1:3", "row": 1, "col": 3, "pos": "G", "label": "GK",
                                           "total_mins": 90, "players": [{"id": 101, "name": "Raya", "mins": 90, "share_pct": 50.0}]}],
                                "tactical_subs": []}],
            }}},
            "sources": {},
        }
        errors, warnings = [], []
        validate.check_slot_minutes(bad_pct, errors, warnings)
        self.assertTrue(any("share_pct sum" in e for e in errors))


def _xi(mid, date, lineup, formation="4-3-3", events=None, team="Arsenal", opp=None):
    """A compact ESPN record. lineup: [(espn id, name, ESPN pos)]; opp adds a bare opponent roster."""
    ros = [{"team_id": "359", "team_name": team, "formation": formation,
            "starters": [{"id": i, "name": n, "pos": pos} for i, n, pos in lineup], "subs": []}]
    if opp:
        ros.append({"team_id": "357", "team_name": opp, "formation": formation,
                    "starters": [{"id": "900", "name": "Nobody Known", "pos": "G"}], "subs": []})
    rec = {"id": mid, "rosters": ros, "events": events or []}
    if date:
        rec["date"] = date
    return rec


BASE = [("1", "David Raya", "G"), ("3", "William Saliba", "CD-R"), ("4", "Gabriel Magalhaes", "CD-L"),
        ("5", "Riccardo Calafiori", "LB"), ("7", "Declan Rice", "CM")]


def _all_slots(window):
    return [sl for fm in window["formations"] for sl in fm["slots"]]


class TestWindows(unittest.TestCase):
    def test_last5_takes_each_clubs_latest_matches_and_shares_sum(self):
        teams, players = _sample_fpl()
        # 7 Arsenal games given out of date order: White at RB in the first 5 by date, Lewis-Skelly in the last 2
        dates = ["2026-09-20", "2026-08-16", "2026-10-04", "2026-08-23", "2026-10-25", "2026-10-18", "2026-08-30"]
        ms = []
        for k, d in enumerate(dates):
            rb = ("2", "Ben White", "RB") if d < "2026-10-05" else ("6", "Myles Lewis-Skelly", "RB")
            ms.append(_xi(f"a{k}", d + "T14:00Z", BASE + [rb]))
        # Leeds blanked twice (postponed): only 3 games, so its "last 5" is all 3
        ms += [_xi(f"l{k}", f"2026-09-0{k + 1}T15:00Z", [("50", "Lucas Perri", "G")], team="Leeds") for k in range(3)]
        out, stats = slot_minutes.build_summary(ms, teams, players, [])
        self.assertEqual(stats["undated_matches"], 0)
        ars = out["1"]
        self.assertEqual(ars["matches"], 7)
        l5 = ars["last5"]
        self.assertEqual(l5["matches"], 5)
        self.assertEqual((l5["from"], l5["to"]), ("2026-08-30", "2026-10-25"))
        self.assertIsNone(l5["gw_from"])          # no FPL fixtures given -> no gameweek labels, dates still shown
        rb_season = next(s for s in _all_slots(ars) if s["label"] == "RB")
        rb_l5 = next(s for s in _all_slots(l5) if s["label"] == "RB")
        self.assertEqual([(p["id"], p["mins"]) for p in rb_season["players"]], [(102, 450), (106, 180)])
        self.assertEqual([(p["id"], p["mins"]) for p in rb_l5["players"]], [(102, 270), (106, 180)])
        self.assertEqual(out["2"]["last5"]["matches"], 3)
        for win in (ars, l5, out["2"], out["2"]["last5"]):
            for sl in _all_slots(win):
                self.assertAlmostEqual(sum(p["share_pct"] for p in sl["players"]), 100.0, delta=0.2)
                self.assertEqual(sum(p["mins"] for p in sl["players"]), sl["total_mins"])
        errors, warnings = [], []
        validate.check_slot_minutes({"players": [{"id": p["id"]} for p in players],
                                     "teams": {k: {"slots": v} for k, v in out.items()},
                                     "sources": {"slot_minutes": {"ok": True, "last_n": 5}}}, errors, warnings)
        self.assertEqual((errors, warnings), ([], []))

    def test_undated_match_blocks_last5_but_counts_for_season(self):
        teams, players = _sample_fpl()
        ms = [_xi(f"a{k}", f"2026-09-{10 + k}T14:00Z", BASE) for k in range(5)] + [_xi("x", None, BASE)]
        out, stats = slot_minutes.build_summary(ms, teams, players, [])
        self.assertEqual(stats["undated_matches"], 1)
        self.assertEqual(out["1"]["matches"], 6)
        self.assertIsNone(out["1"]["last5"])
        self.assertEqual(out["1"]["last5_missing"], 1)
        errors, warnings = [], []
        validate.check_slot_minutes({"players": [{"id": p["id"]} for p in players],
                                     "teams": {"1": {"short": "ARS", "slots": out["1"]}},
                                     "sources": {"slot_minutes": {"ok": True, "undated_matches": 1}}}, errors, warnings)
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), 2)        # the undated count and "no Last 5 window for ARS"

    def test_fpl_fixture_dates_an_undated_match_only_when_unambiguous(self):
        teams, _ = _sample_fpl()
        one = [{"team_h": 1, "team_a": 2, "event": 3, "finished": True, "kickoff_time": "2026-08-30T15:00:00Z"}]
        two = one + [{"team_h": 2, "team_a": 1, "event": 20, "finished": True, "kickoff_time": "2027-01-04T20:00:00Z"}]
        m = _xi("x", None, BASE, opp="Leeds")
        dated, st = slot_minutes.date_matches([m], teams, one)
        self.assertEqual(dated["x"], {"date": "2026-08-30T15:00", "gw": 3, "src": "fpl"})
        self.assertEqual(st["dated_from_fpl"], 1)
        dated, st = slot_minutes.date_matches([m], teams, two)    # met twice, home/away unknown -> ambiguous
        self.assertEqual((dated, st["undated_matches"]), ({}, 1))
        m["rosters"][0]["home_away"] = "away"                    # known: Arsenal away -> the GW20 fixture
        dated, _ = slot_minutes.date_matches([m], teams, two)
        self.assertEqual(dated["x"]["gw"], 20)
        # ESPN's own date wins, FPL only adds the gameweek
        m2 = _xi("y", "2026-08-30T15:00Z", BASE, opp="Leeds")
        dated, _ = slot_minutes.date_matches([m2], teams, two)
        self.assertEqual(dated["y"], {"date": "2026-08-30T15:00", "gw": 3, "src": "espn"})

    def test_starts_and_minutes_per_start(self):
        teams, players = _sample_fpl()
        out, _ = slot_minutes.build_slot_minutes([_sample_espn_match()], teams, players)
        by_id = {p["id"]: p for sl in _all_slots(out["1"]) for p in sl["players"]}
        self.assertEqual((by_id[105]["starts"], by_id[105]["start_mins"]), (1, 70))   # subbed off at 70'
        self.assertEqual((by_id[106]["starts"], by_id[106]["start_mins"]), (0, 0))    # came on: share, no start
        self.assertEqual((by_id[103]["starts"], by_id[103]["start_mins"]), (1, 60))   # red card at 60'

    def test_utility_needs_15pct_and_90_mins_in_a_second_broad_role(self):
        teams, players = _sample_fpl()
        ms = []
        for k in range(5):
            # White: RB x3 then right CB x2 -> utility RB 60% / CB 40%
            white = ("2", "Ben White", "RB" if k < 3 else "CD-R")
            other = ("3", "William Saliba", "CD-R" if k < 3 else "RB")
            # Rice swaps DM sides every game: same broad role (CM), never a utility player
            rice = ("7", "Declan Rice", "DM-L" if k % 2 else "DM-R")
            ms.append(_xi(f"a{k}", f"2026-09-{10 + k}T14:00Z", [BASE[0], BASE[2], BASE[3], white, other, rice]))
        out, _ = slot_minutes.build_summary(ms, teams, players, [])
        util = {u["id"]: u for u in out["1"]["utility"]}
        self.assertEqual([(x["role"], x["pct"]) for x in util[102]["split"]], [("RB", 60.0), ("CB", 40.0)])
        self.assertNotIn(107, util)
        self.assertEqual(out["1"]["last5"]["utility"], out["1"]["utility"])
        # A single 20' spell in another role (< 90') is not enough
        cameo = _xi("c", "2026-09-20T14:00Z", [BASE[0], ("2", "Ben White", "RB"), ("3", "William Saliba", "CD-R")],
                    events=[{"type": "subst", "team_id": "359", "min": 70, "extra": 0,
                             "participants": [{"id": "9", "name": "Bukayo Saka"}, {"id": "3", "name": "William Saliba"}]}])
        solo, _ = slot_minutes.build_slot_minutes([cameo] + [_xi(f"r{k}", None, [("2", "Ben White", "RB")]) for k in range(3)],
                                                  teams, players)
        self.assertEqual(solo["1"]["utility"], [])

    def test_validate_rejects_bad_starts_utility_and_window(self):
        teams, players = _sample_fpl()
        ms = [_xi(f"a{k}", f"2026-09-{10 + k}T14:00Z", BASE + [("2", "Ben White", "RB")]) for k in range(6)]
        out, _ = slot_minutes.build_summary(ms, teams, players, [])
        pl = [{"id": p["id"]} for p in players]

        def run(sl):
            errors, warnings = [], []
            validate.check_slot_minutes({"players": pl, "teams": {"1": {"slots": sl}},
                                         "sources": {"slot_minutes": {"ok": True, "last_n": 5}}}, errors, warnings)
            return errors

        self.assertEqual(run(out["1"]), [])
        import copy
        bad = copy.deepcopy(out["1"])
        bad["formations"][0]["slots"][0]["players"][0]["start_mins"] = 9999
        self.assertTrue(any("impossible" in e for e in run(bad)))
        bad = copy.deepcopy(out["1"])
        bad["utility"] = [{"id": 102, "name": "White", "mins": 100, "split": [{"role": "RB", "mins": 100, "pct": 100.0}]}]
        self.assertTrue(any("utility" in e for e in run(bad)))
        bad = copy.deepcopy(out["1"])
        bad["last5"] = copy.deepcopy(out["1"])          # season (6 matches) passed off as the last 5
        bad["last5"].update({"from": "2026-09-10", "to": "2026-09-15"})
        self.assertTrue(any("last5 has 6 matches" in e for e in run(bad)))


class TestTeamStats(unittest.TestCase):
    """T-06b: ESPN team match stats from the summary boxscore, and the per-club team_stats.json."""

    SUMMARY = {"boxscore": {"teams": [
        {"team": {"id": "359"}, "statistics": [{"name": "possessionPct", "displayValue": "61.5"},
                                               {"name": "totalPasses", "displayValue": "1,012"},
                                               {"name": "passPct", "displayValue": "88%"},
                                               {"name": "label", "displayValue": "n/a"}]},
        {"team": {"id": "357"}, "statistics": [{"name": "possessionPct", "displayValue": "38.5"},
                                               {"name": "totalPasses", "displayValue": "402"}]}]}}

    def test_boxscore_parsing_skips_non_numbers(self):
        st = slot_minutes.team_stats(self.SUMMARY)
        self.assertEqual(st["359"], {"possessionPct": 61.5, "totalPasses": 1012.0, "passPct": 88.0})
        self.assertEqual(slot_minutes.team_stats({}), {})

    def test_extract_attaches_stats_and_none_when_missing(self):
        summ = {"rosters": [{"team": {"id": "359", "displayName": "Arsenal"}, "homeAway": "home", "formation": "4-3-3", "roster": []},
                            {"team": {"id": "357", "displayName": "Leeds"}, "homeAway": "away", "formation": "4-4-2", "roster": []}],
                **self.SUMMARY}
        rec = slot_minutes.extract_espn_match("1", summ)
        self.assertEqual([r["stats"]["possessionPct"] for r in rec["rosters"]], [61.5, 38.5])
        summ.pop("boxscore")
        rec = slot_minutes.extract_espn_match("1", summ)
        self.assertEqual([r["stats"] for r in rec["rosters"]], [None, None])   # missing: None, never zeros

    def test_team_stats_file_counts_pending_and_missing(self):
        teams, _ = _sample_fpl()
        m1 = _xi("a", "2026-09-01T14:00Z", BASE, opp="Leeds")
        m1["rosters"][0].update(stats={"possessionPct": 60.0, "totalPasses": 500.0}, home_away="home")
        m1["rosters"][1]["stats"] = None                                        # ESPN gave Leeds' side nothing
        m2 = _xi("b", "2026-09-08T14:00Z", BASE, opp="Leeds")
        m2["rosters"][0]["stats"] = {"possessionPct": 50.0}
        m3 = _xi("c", "2026-09-15T14:00Z", BASE, opp="Leeds")                  # cached before stats: pending
        dates, _ = slot_minutes.date_matches([m1, m2, m3], teams, [])
        out, st = slot_minutes.build_team_stats([m1, m2, m3], teams, dates)
        self.assertEqual(st, {"stats_pending": 3, "no_team_stats": 1})   # m2 Leeds + both m3 sides
        ars = out["1"]
        self.assertEqual([x["match_id"] for x in ars["matches"]], ["a", "b"])
        self.assertEqual((ars["matches"][0]["opp"], ars["matches"][0]["home"]), (2, True))
        self.assertEqual(ars["season"], {"possessionPct": 55.0})               # mean only of stats in every match
        self.assertNotIn("2", out)


class TestFormationRecords(unittest.TestCase):
    def test_formation_records_season_and_last5(self):
        teams, players = _sample_fpl()
        # 6 matches: first 2 in 3-4-2-1 (GW1 W 2-0 CS, GW2 D 1-1), next 4 in 4-2-3-1 (GW3 L 0-1, GW4 W 3-0 CS, GW5 W 2-1, GW6 D 0-0 CS)
        specs = [
            ("m1", 1, "2026-08-16T14:00Z", "3-4-2-1", True,  2, 0, 1.8, 0.4),
            ("m2", 2, "2026-08-23T14:00Z", "3-4-2-1", False, 1, 1, 1.1, 1.2),
            ("m3", 3, "2026-08-30T14:00Z", "4-2-3-1", True,  0, 1, 0.9, 1.4),
            ("m4", 4, "2026-09-13T14:00Z", "4-2-3-1", False, 3, 0, 2.5, 0.5),
            ("m5", 5, "2026-09-20T14:00Z", "4-2-3-1", True,  2, 1, 1.7, 0.8),
            ("m6", 6, "2026-09-27T14:00Z", "4-2-3-1", False, 0, 0, 0.6, 0.7),
        ]
        matches, fixtures, ars_trend = [], [], []
        for mid, gw, dt_s, form, is_h, gf, ga, xgf, xga in specs:
            m = _xi(mid, dt_s, BASE, formation=form, opp="Leeds")
            m["rosters"][0]["home_away"] = "home" if is_h else "away"
            m["rosters"][1]["home_away"] = "away" if is_h else "home"
            matches.append(m)
            fixtures.append({
                "event": gw, "finished": True, "kickoff_time": dt_s,
                "team_h": 1 if is_h else 2, "team_a": 2 if is_h else 1,
                "team_h_score": gf if is_h else ga, "team_a_score": ga if is_h else gf,
            })
            ars_trend.append({"gw": gw, "opp": 2, "home": is_h, "gf": gf, "ga": ga, "xgf": xgf, "xga": xga})

        summary, _ = slot_minutes.build_summary(matches, teams, players, fixtures)
        enriched = slot_minutes.attach_formation_records(summary, matches, teams, fixtures, {1: ars_trend})

        # Season window: 4-2-3-1 (4 games) and 3-4-2-1 (2 games)
        by_form = {f["name"]: f["rec"] for f in enriched["1"]["formations"]}
        self.assertEqual(by_form["3-4-2-1"], {"n": 2, "w": 1, "d": 1, "l": 0, "gf": 3, "ga": 1, "cs": 1, "xgf": 2.9, "xga": 1.6})
        self.assertEqual(by_form["4-2-3-1"], {"n": 4, "w": 2, "d": 1, "l": 1, "gf": 5, "ga": 2, "cs": 2, "xgf": 5.7, "xga": 3.4})

        # Last 5 window drops GW1 (3-4-2-1 W 2-0), leaving 3-4-2-1 with 1 draw and 4-2-3-1 with 4 games
        l5_by_form = {f["name"]: f["rec"] for f in enriched["1"]["last5"]["formations"]}
        self.assertEqual(l5_by_form["3-4-2-1"], {"n": 1, "w": 0, "d": 1, "l": 0, "gf": 1, "ga": 1, "cs": 0, "xgf": 1.1, "xga": 1.2})
        self.assertEqual(l5_by_form["4-2-3-1"], by_form["4-2-3-1"])

        # validate.check_slot_minutes accepts the enriched summary and catches bad rec
        good_data = {
            "players": [{"id": p["id"]} for p in players],
            "teams": {"1": {"slots": enriched["1"]}},
            "sources": {"slot_minutes": {"ok": True}},
        }
        errors, warnings = [], []
        validate.check_slot_minutes(good_data, errors, warnings)
        self.assertEqual(errors, [])

        # Corrupt rec: w+d+l != n and cs > n must fail validate
        bad_fm = dict(enriched["1"]["formations"][0])
        bad_fm["rec"] = dict(bad_fm["rec"], w=99, cs=99)
        bad_slots = dict(enriched["1"], formations=[bad_fm] + enriched["1"]["formations"][1:])
        bad_errors, _ = [], []
        validate.check_slot_minutes(
            {"players": [{"id": p["id"]} for p in players], "teams": {"1": {"slots": bad_slots}}, "sources": {"slot_minutes": {"ok": True}}},
            bad_errors, [],
        )
        self.assertTrue(any(".rec invalid formation record" in e for e in bad_errors), bad_errors)


if __name__ == "__main__":
    unittest.main()
