"""FL-353: validate.check_kits warns when a club in the data has no shirt drawn in kits.js."""
import unittest

import validate

SRC = 'const KITS = {\n  ARS: { base: "#e01b24", gk: "#f2a33c" },\n  LIV: { base: "#b80f2a", gk: "#c9e265" },\n};'


def run(shorts, src=SRC):
    w = []
    validate.check_kits({"teams": {str(i): {"short": s} for i, s in enumerate(shorts)}}, w, src)
    return w


class Kits(unittest.TestCase):
    def test_every_club_has_a_shirt(self):
        self.assertEqual(run(["ARS", "LIV"]), [])

    def test_a_promoted_club_is_named(self):
        self.assertIn("No shirt drawn for BUR", run(["ARS", "BUR"])[0])

    def test_no_shirts_found_says_the_check_did_not_run(self):
        self.assertIn("not checked", run(["ARS"], "")[0])

    def test_the_real_file_is_readable(self):
        self.assertEqual(run(["ARS", "TOT"], None), [])


if __name__ == "__main__":
    unittest.main()
