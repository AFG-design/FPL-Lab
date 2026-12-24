"""FL-355: bans from yellow cards. The rules are the Premier League's: 5 cards by the club's 19th match = 1 match,
10 by the 32nd = 2, 15 by the 38th = 3; the ban starts with the club's next match."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fplmodel as F

C = F.CAREFUL


def run(yellows, qs, first_no):
    """Chance of missing each match. qs are the chances of a card before CAREFUL is applied, so 1 means CAREFUL."""
    state, out = {(yellows, 0): 1.0}, []
    for i, q in enumerate(qs):
        b, state = F.ban_step(state, q, first_no + i)
        out.append(b)
    assert abs(sum(state.values()) - 1) < 1e-12
    return out


class BanStep(unittest.TestCase):
    def test_fifth_card_misses_exactly_the_next_match(self):
        self.assertEqual(run(4, [1, 0, 0], 10), [0, C, 0])

    def test_chance_of_the_ban_is_the_chance_of_the_card(self):
        a = run(4, [0.2, 0.2, 0.2], 10)
        self.assertAlmostEqual(a[1], 0.2 * C)
        self.assertAlmostEqual(a[2], (1 - 0.2 * C) * 0.2 * C)

    def test_five_card_cut_off_is_the_19th_match(self):
        self.assertEqual(run(4, [1, 0], 19)[1], C)
        self.assertEqual(run(4, [1, 0], 20)[1], 0)

    def test_ten_cards_is_two_matches_until_the_32nd(self):
        self.assertEqual(run(9, [1, 0, 0, 0], 32), [0, C, C, 0])
        self.assertEqual(run(9, [1, 0], 33), [0, 0])

    def test_already_past_five_or_far_from_it_is_no_risk_next_match(self):
        self.assertEqual(run(5, [1, 0], 10)[1], 0)
        self.assertEqual(run(2, [1, 0], 10)[1], 0)

    def test_three_cards_can_reach_the_ban_in_two_matches(self):
        self.assertAlmostEqual(run(3, [0.5, 0.5, 0.0], 10)[2], 0.5 * 0.5 * C)

    def test_careful_only_when_the_next_card_brings_a_ban(self):
        _, after = F.ban_step({(4, 0): 1.0}, 0.2, 20)   # past the 19th match: the fifth card costs nothing
        self.assertAlmostEqual(after[(5, 0)], 0.2)
        _, after = F.ban_step({(3, 0): 1.0}, 0.2, 10)
        self.assertAlmostEqual(after[(4, 0)], 0.2)


class MatchNumbers(unittest.TestCase):
    def test_counts_matches_played_not_gameweeks(self):
        fx = lambda i, g, t: (g, 2, True, {"id": i, "kickoff_time": t})
        # GW2's match was moved to a double in GW4: it is the club's 3rd match, not its 2nd
        n = F.match_numbers({1: [fx(1, 1, "2026-08-20"), fx(3, 3, "2026-09-03"), fx(2, 4, "2026-09-08"),
                                 fx(4, 4, "2026-09-11")]})
        self.assertEqual([n[(1, i)] for i in (1, 3, 2, 4)], [1, 2, 3, 4])

    def test_undated_fixture_stays_in_its_gameweek(self):
        fx = lambda i, g, t: (g, 2, True, {"id": i, "kickoff_time": t})
        n = F.match_numbers({1: [fx(1, 1, "2026-08-20"), fx(2, 2, None), fx(3, 3, "2026-09-03")]})
        self.assertEqual([n[(1, i)] for i in (1, 2, 3)], [1, 2, 3])


class Setting(unittest.TestCase):
    def test_must_be_a_bool(self):
        with self.assertRaises(ValueError):
            F.project({}, 1, 1, {"ban_risk": 1})


if __name__ == "__main__":
    unittest.main()
