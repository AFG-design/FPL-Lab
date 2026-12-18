"""FL-317: the PR template matches CLAUDE.md and the PR rules check that reads it.

The two reason headings live in scripts/pr_rules_check.py; the template names them inside an HTML comment. A test
here, rather than a note, so renaming one side fails CI instead of leaving the template pointing at a heading the
check no longer reads.
Missing: no template file fails here (GitHub would silently open PRs with an empty description).
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / ".github" / "pull_request_template.md"
spec = importlib.util.spec_from_file_location("pr_rules_check", ROOT / "scripts" / "pr_rules_check.py")
prc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prc)

# CLAUDE.md, How to work and Missing data; the verify skill's summary.
REQUIRED = ["What was wrong", "What changed", "What it's worth", "Missing, late or ambiguous data", "Verify"]


class PrTemplate(unittest.TestCase):
    def setUp(self):
        self.text = TEMPLATE.read_text()

    def test_has_every_required_section(self):
        for title in REQUIRED:
            self.assertRegex(self.text, rf"(?m)^## {title}\s*$", title)

    def test_names_the_headings_the_check_reads(self):
        for title in (prc.HISTORY_SECTION, prc.CHECK_SECTION):
            self.assertRegex(self.text, rf"(?m)^## {title}\s*$", f"template should offer '## {title}'")

    def test_untouched_template_gives_no_reason(self):
        for title in (prc.HISTORY_SECTION, prc.CHECK_SECTION):
            self.assertIsNone(prc.section(self.text, title), title)

    def test_a_filled_in_reason_counts(self):
        filled = self.text.replace("<!-- Only if", "## Why the check changed\nThe old test was wrong.\n\n<!-- Only if", 1)
        self.assertEqual(prc.section(filled, prc.CHECK_SECTION), "The old test was wrong.")
        self.assertIsNone(prc.section(filled, prc.HISTORY_SECTION))


if __name__ == "__main__":
    unittest.main()
