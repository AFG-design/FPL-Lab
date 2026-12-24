"""validate.check_live_defcon: the DefCon numbers on Current GW's cards are whole numbers or missing, never nonsense."""
import unittest

import validate


class LiveDefcon(unittest.TestCase):
    def errors(self, *rows):
        out = []
        validate.check_live_defcon({"live": {"rows": list(rows)}}, out)
        return out

    def test_real_missing_and_older_rows_pass(self):
        self.assertEqual(self.errors({"id": 1, "dc": 12, "dc_pts": 2}, {"id": 2, "dc": 0, "dc_pts": 0},
                                     {"id": 3, "dc": None, "dc_pts": None}, {"id": 4}), [])

    def test_no_live_section_passes(self):
        for D in ({}, {"live": None}):
            out = []
            validate.check_live_defcon(D, out)
            self.assertEqual(out, [])

    def test_bad_numbers_stop_the_publish(self):
        for row in ({"id": 5, "dc": -1}, {"id": 5, "dc": 3.5}, {"id": 5, "dc_pts": 3}, {"id": 5, "dc_pts": "2"}):
            self.assertEqual(len(self.errors(row)), 1, row)
            self.assertIn("player 5", self.errors(row)[0])


if __name__ == "__main__":
    unittest.main()
