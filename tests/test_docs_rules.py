"""FL-148 / FL-307: planner rules in CLAUDE.md match optimise.py and strategy_replay.py.

Play safe and Chase rank were retired from the live planner in FL-307 (13 Dec 2026); their settings stay in
strategy_replay.py so replays can still retest them after a big model change.
"""
from datetime import date, datetime
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import optimise  # noqa: E402
import strategy_replay  # noqa: E402


class PlannerRules(unittest.TestCase):
    def test_safe_and_chase_retired_from_optimise_and_documented(self):
        text = (ROOT / "CLAUDE.md").read_text()
        self.assertIn("Play safe and Chase rank were retired", text)
        for name in ("SAFE_BUDGET", "CHASE_BUDGET", "STRATEGY"):
            self.assertFalse(hasattr(optimise, name), f"optimise.{name} should be removed in FL-307")

    def test_replay_keeps_retired_strategy_settings(self):
        self.assertIn("safe", strategy_replay.REPLAY_STRATEGY)
        self.assertIn("chase", strategy_replay.REPLAY_STRATEGY)
        self.assertIn("safe", strategy_replay.REPLAY_BUDGETS)
        self.assertIn("chase", strategy_replay.REPLAY_BUDGETS)


if __name__ == "__main__":
    unittest.main()


class ModelLogIndex(unittest.TestCase):
    """FL-315: every model-log entry from 2 Dec 2026 on (when the "Tested, not adopted" index started) whose heading
    says it wasn't adopted has each FL ID in its heading somewhere in the index. Sessions kept skipping the written
    rule, and a missing line once led a session to call a tested idea untested (FL-290). Entries without an FL ID in
    the heading can't be matched and aren't checked; dated headings it can't parse fail the test rather than pass."""

    NEGATIVE = re.compile(r"don't adopt|do not adopt|not adopted|\breject|none helps", re.I)
    HEADING = re.compile(r"^## (\d{1,2} [A-Z][a-z]{2} \d{4}) — (.*)$", re.M)

    def test_not_adopted_entries_are_indexed(self):
        text = (ROOT / "docs" / "model-log.md").read_text()
        self.assertIn("## Tested, not adopted: index", text, "the index heading is missing")
        index = text.split("## Tested, not adopted: index", 1)[1].split("\n## ", 1)[0]
        missing = []
        for day, title in self.HEADING.findall(text):
            if datetime.strptime(day, "%d %b %Y").date() < date(2026, 12, 2) or not self.NEGATIVE.search(title):
                continue
            missing += [f"{fl} ({day}: {title[:60]})" for fl in re.findall(r"FL-\d+", title) if fl not in index]
        self.assertEqual(missing, [], "add a line to the 'Tested, not adopted' index in docs/model-log.md for: "
                         + "; ".join(missing))
