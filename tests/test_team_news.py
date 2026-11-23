"""FL-199 unit tests for team_news.py (pre-deadline write-once team-news collector)."""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

import team_news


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


class TeamNewsCollectorTest(unittest.TestCase):
    def test_parse_rss_filters_team_news_and_strips_html(self):
        items = team_news.parse_rss_items(SAMPLE_RSS, "bbc_rss", filter_news=True)
        self.assertEqual(len(items), 1)
        self.assertIn("Saliba", items[0]["title"])
        self.assertEqual(items[0]["summary"], "Arteta confirms Saliba has returned to full training.")

    def test_extract_fpl_news_keeps_only_flagged_or_news_players(self):
        items = team_news.extract_fpl_news(SAMPLE_BOOT)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["id"], 10)
        self.assertEqual(items[0]["team"], "ARS")
        self.assertEqual(items[0]["chance"], 75)

    def test_checkpoints_append_without_overwriting_and_freeze_after_deadline(self):
        with tempfile.TemporaryDirectory() as td:
            # 1. 72h checkpoint (50h before deadline)
            t1 = dt.datetime(2026, 11, 26, 9, 0, tzinfo=dt.timezone.utc)
            p1 = team_news.collect(history_dir=td, now=t1, fetch_boot=lambda: SAMPLE_BOOT, fetch_rss=lambda _: SAMPLE_RSS)
            self.assertTrue(p1 and p1.endswith("team_news_gw12.json"))
            d1 = json.load(open(p1))
            self.assertEqual([s["checkpoint"] for s in d1["snapshots"]], ["72h"])

            # 2. Same window (40h before deadline): no duplicate 72h snapshot
            t_dup = dt.datetime(2026, 11, 26, 19, 0, tzinfo=dt.timezone.utc)
            self.assertIsNone(team_news.collect(history_dir=td, now=t_dup, fetch_boot=lambda: SAMPLE_BOOT, fetch_rss=lambda _: SAMPLE_RSS))

            # 3. 24h checkpoint (10h before deadline): appends cleanly, preserves 72h snapshot
            t2 = dt.datetime(2026, 11, 28, 1, 0, tzinfo=dt.timezone.utc)
            team_news.collect(history_dir=td, now=t2, fetch_boot=lambda: SAMPLE_BOOT, fetch_rss=lambda _: SAMPLE_RSS)
            d2 = json.load(open(p1))
            self.assertEqual([s["checkpoint"] for s in d2["snapshots"]], ["72h", "24h"])
            self.assertEqual(d2["snapshots"][0], d1["snapshots"][0])

            # 4. After deadline: refuses to write or modify existing file (write-once)
            t_after = dt.datetime(2026, 11, 28, 11, 5, tzinfo=dt.timezone.utc)
            self.assertIsNone(team_news.collect(history_dir=td, now=t_after, fetch_boot=lambda: SAMPLE_BOOT, fetch_rss=lambda _: SAMPLE_RSS, force=True))
            self.assertEqual(json.load(open(p1)), d2)

    def test_partial_rss_failure_recorded_explicitly_without_silent_fallback(self):
        def failing_rss(url):
            if "bbc" in url:
                raise OSError("network timeout")
            return SAMPLE_RSS

        with tempfile.TemporaryDirectory() as td:
            t1 = dt.datetime(2026, 11, 28, 9, 0, tzinfo=dt.timezone.utc)
            p = team_news.collect(history_dir=td, now=t1, fetch_boot=lambda: SAMPLE_BOOT, fetch_rss=failing_rss)
            doc = json.load(open(p))
            src = doc["snapshots"][0]["sources"]
            self.assertTrue(src["fpl"]["ok"])
            self.assertFalse(src["bbc_rss"]["ok"])
            self.assertIn("network timeout", src["bbc_rss"]["error"])
            self.assertTrue(src["guardian_rss"]["ok"])
            self.assertEqual(src["guardian_rss"]["count"], 1)


if __name__ == "__main__":
    unittest.main()
