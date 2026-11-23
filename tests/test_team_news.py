"""FL-199 unit tests for team_news.py (pre-deadline write-once team-news collector)."""
import datetime as dt
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

import team_news
from scripts import refresh


SAMPLE_BOOT = {
    "teams": [{"id": 1, "short_name": "ARS"}, {"id": 2, "short_name": "MCI"}],
    "events": [
        {"id": 11, "finished": True, "deadline_time": "2026-11-21T11:00:00Z"},
        {"id": 12, "finished": False, "deadline_time": "2026-11-28T11:00:00Z"},
    ],
    "elements": [
        {"id": 10, "web_name": "Saliba", "team": 1, "status": "d", "chance_of_playing_next_round": 75,
         "news": "Hamstring injury - 75% chance of playing", "news_added": "2026-11-27T09:00:00Z"},
        {"id": 20, "web_name": "Haaland", "team": 2, "status": "a", "chance_of_playing_next_round": 100,
         "news": "", "news_added": None},
    ],
}

SAMPLE_RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
  <title>Premier League</title>
  <item>
    <title>Arsenal team news: Saliba back in training ahead of weekend</title>
    <description><![CDATA[<p>Arteta confirms Saliba has returned to full training.</p>]]></description>
    <link>https://example.com/arsenal-team-news</link>
    <pubDate>Fri, 27 Nov 2026 10:00:00 GMT</pubDate>
  </item>
  <item>
    <title>Transfer gossip: striker linked with January move</title>
    <description>Contract talks continue.</description>
    <link>https://example.com/gossip</link>
    <pubDate>Fri, 27 Nov 2026 09:00:00 GMT</pubDate>
  </item>
</channel></rss>"""

POST_DEADLINE_RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
  <title>Premier League</title>
  <item>
    <title>Pre-deadline injury update: Saliba fit</title>
    <description>Confirmed before deadline.</description>
    <link>https://example.com/pre</link>
    <pubDate>Sat, 28 Nov 2026 10:30:00 GMT</pubDate>
  </item>
  <item>
    <title>Post-deadline injury update: late withdrawal</title>
    <description>Published after deadline.</description>
    <link>https://example.com/post</link>
    <pubDate>Sat, 28 Nov 2026 11:05:00 GMT</pubDate>
  </item>
</channel></rss>"""


def _load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


class TeamNewsCollectorTest(unittest.TestCase):
    def test_parse_rss_filters_team_news_strips_html_and_drops_post_deadline(self):
        dl = dt.datetime(2026, 11, 28, 11, 0, tzinfo=dt.timezone.utc)
        items = team_news.parse_rss_items(SAMPLE_RSS, "bbc_rss", filter_news=True, deadline=dl)
        self.assertEqual(len(items), 1)
        self.assertIn("Saliba", items[0]["title"])
        self.assertEqual(items[0]["summary"], "Arteta confirms Saliba has returned to full training.")

        items_dl = team_news.parse_rss_items(POST_DEADLINE_RSS, "bbc_rss", filter_news=True, deadline=dl)
        self.assertEqual([i["title"] for i in items_dl], ["Pre-deadline injury update: Saliba fit"])

    def test_extract_fpl_news_keeps_only_flagged_or_news_and_drops_post_deadline(self):
        dl = dt.datetime(2026, 11, 28, 11, 0, tzinfo=dt.timezone.utc)
        boot = json.loads(json.dumps(SAMPLE_BOOT))
        boot["elements"].append({
            "id": 30, "web_name": "LateOut", "team": 1, "status": "i", "chance_of_playing_next_round": 0,
            "news": "Injured after deadline", "news_added": "2026-11-28T11:01:00Z",
        })
        items = team_news.extract_fpl_news(boot, deadline=dl)
        self.assertEqual([i["id"] for i in items], [10])
        self.assertEqual(items[0]["team"], "ARS")
        self.assertEqual(items[0]["chance"], 75)

    def test_due_checkpoint_uses_tightest_window(self):
        self.assertEqual(team_news.due_checkpoint(50.0, set()), "72h")
        self.assertEqual(team_news.due_checkpoint(12.0, set()), "24h")
        self.assertEqual(team_news.due_checkpoint(2.0, set()), "3h")
        self.assertIsNone(team_news.due_checkpoint(2.0, {"3h"}))
        self.assertIsNone(team_news.due_checkpoint(0.0, set()))

    def test_checkpoints_append_without_overwriting_and_freeze_after_deadline(self):
        with tempfile.TemporaryDirectory() as td:
            # 1. 72h checkpoint (50h before deadline)
            t1 = dt.datetime(2026, 11, 26, 9, 0, tzinfo=dt.timezone.utc)
            p1 = team_news.collect(history_dir=td, now=t1, fetch_boot=lambda: SAMPLE_BOOT, fetch_rss=lambda _: SAMPLE_RSS)
            self.assertTrue(p1 and p1.endswith("team_news_gw12.json"))
            d1 = _load_json(p1)
            self.assertEqual([s["checkpoint"] for s in d1["snapshots"]], ["72h"])

            # 2. Same window (40h before deadline): no duplicate 72h snapshot
            t_dup = dt.datetime(2026, 11, 26, 19, 0, tzinfo=dt.timezone.utc)
            self.assertIsNone(team_news.collect(history_dir=td, now=t_dup, fetch_boot=lambda: SAMPLE_BOOT, fetch_rss=lambda _: SAMPLE_RSS))

            # 3. 24h checkpoint (10h before deadline): appends cleanly, preserves 72h snapshot
            t2 = dt.datetime(2026, 11, 28, 1, 0, tzinfo=dt.timezone.utc)
            team_news.collect(history_dir=td, now=t2, fetch_boot=lambda: SAMPLE_BOOT, fetch_rss=lambda _: SAMPLE_RSS)
            d2 = _load_json(p1)
            self.assertEqual([s["checkpoint"] for s in d2["snapshots"]], ["72h", "24h"])
            self.assertEqual(d2["snapshots"][0], d1["snapshots"][0])

            # 4. After deadline: refuses to write or modify existing file (write-once)
            t_after = dt.datetime(2026, 11, 28, 11, 5, tzinfo=dt.timezone.utc)
            self.assertIsNone(team_news.collect(history_dir=td, now=t_after, fetch_boot=lambda: SAMPLE_BOOT, fetch_rss=lambda _: SAMPLE_RSS, force=True))
            self.assertEqual(_load_json(p1), d2)

    def test_fetch_straddling_deadline_refuses_to_write(self):
        """If a run starts just before deadline but finishes at/after deadline, it must NOT write."""
        times = iter([
            dt.datetime(2026, 11, 28, 10, 59, 55, tzinfo=dt.timezone.utc),  # start: 5s before deadline
            dt.datetime(2026, 11, 28, 11, 0, 2, tzinfo=dt.timezone.utc),    # finish: 2s after deadline
        ])
        with tempfile.TemporaryDirectory() as td:
            res = team_news.collect(
                history_dir=td,
                clock=lambda: next(times),
                fetch_boot=lambda: SAMPLE_BOOT,
                fetch_rss=lambda _: SAMPLE_RSS,
            )
            self.assertIsNone(res)
            self.assertFalse(os.path.exists(os.path.join(td, "team_news_gw12.json")))

    def test_concurrent_runs_cannot_erase_earlier_snapshots(self):
        """Two overlapping collect() calls must preserve all snapshots and leave no lock files in history/."""
        with tempfile.TemporaryDirectory() as td:
            # Seed a 72h snapshot first
            t_seed = dt.datetime(2026, 11, 26, 9, 0, tzinfo=dt.timezone.utc)
            path = team_news.collect(history_dir=td, now=t_seed, fetch_boot=lambda: SAMPLE_BOOT, fetch_rss=lambda _: SAMPLE_RSS)
            self.assertIsNotNone(path)

            # Launch two concurrent runs that both start reading the same 72h file before either writes:
            # Worker A (24h checkpoint, slower RSS) and Worker B (3h checkpoint, faster RSS)
            barrier = threading.Barrier(2)
            errors = []

            def worker(t_now, delay_s):
                try:
                    def slow_rss(_url):
                        barrier.wait(timeout=5)
                        if delay_s:
                            time.sleep(delay_s)
                        return SAMPLE_RSS
                    team_news.collect(history_dir=td, now=t_now, fetch_boot=lambda: SAMPLE_BOOT, fetch_rss=slow_rss)
                except Exception as exc:
                    errors.append(exc)

            t_a = dt.datetime(2026, 11, 28, 1, 0, tzinfo=dt.timezone.utc)   # 10h -> 24h checkpoint
            t_b = dt.datetime(2026, 11, 28, 9, 0, tzinfo=dt.timezone.utc)   # 2h  -> 3h checkpoint
            ta = threading.Thread(target=worker, args=(t_a, 0.15))
            tb = threading.Thread(target=worker, args=(t_b, 0.0))
            ta.start(); tb.start()
            ta.join(timeout=10); tb.join(timeout=10)
            self.assertEqual(errors, [])

            doc = _load_json(path)
            cps = [s["checkpoint"] for s in doc["snapshots"]]
            self.assertEqual(len(cps), 3)
            self.assertEqual(cps[0], "72h")
            self.assertEqual(set(cps), {"72h", "24h", "3h"})
            # No lock or temp files left inside history/
            self.assertEqual(os.listdir(td), ["team_news_gw12.json"])

    def test_partial_and_total_rss_failure_recorded_explicitly(self):
        def failing_rss(url):
            if "bbc" in url:
                raise OSError("network timeout")
            return SAMPLE_RSS

        with tempfile.TemporaryDirectory() as td:
            t1 = dt.datetime(2026, 11, 28, 9, 0, tzinfo=dt.timezone.utc)
            p = team_news.collect(history_dir=td, now=t1, fetch_boot=lambda: SAMPLE_BOOT, fetch_rss=failing_rss)
            doc = _load_json(p)
            src = doc["snapshots"][0]["sources"]
            self.assertTrue(src["fpl"]["ok"])
            self.assertFalse(src["bbc_rss"]["ok"])
            self.assertIn("network timeout", src["bbc_rss"]["error"])
            self.assertTrue(src["guardian_rss"]["ok"])
            self.assertEqual(src["guardian_rss"]["count"], 1)

    def test_refresh_build_finishes_even_when_team_news_fails(self):
        """If team_news.py exits non-zero (e.g. FPL/RSS outage), refresh.build still runs build.py and validate.py."""
        calls = []
        run_calls = []

        def fake_call(cmd, env=None):
            calls.append(cmd[1])
            return 1 if cmd[1] == "team_news.py" else 0

        def fake_run(cmd, check=False):
            run_calls.append(cmd[1])
            return mock.Mock(returncode=0)

        with mock.patch.object(refresh.subprocess, "call", side_effect=fake_call), \
             mock.patch.object(refresh.subprocess, "run", side_effect=fake_run):
            refresh.build("dummy-key")

        self.assertIn("team_news.py", calls)
        self.assertEqual(run_calls, ["build.py", "validate.py"])


if __name__ == "__main__":
    unittest.main()
