"""FL-148 / FL-307: planner rules in CLAUDE.md match optimise.py and strategy_replay.py.

Play safe and Chase rank were retired from the live planner in FL-307 (13 Dec 2026); their settings stay in
strategy_replay.py so replays can still retest them after a big model change.
"""
from pathlib import Path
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
