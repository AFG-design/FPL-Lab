"""scripts/fetch_raw.py writes the raw/ files backtest.py reads, and a failed download leaves the old raw/ untouched."""
import json, os, sys, tempfile, unittest
from unittest.mock import patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import fetch_raw  # noqa: E402

BOOT = {"events": [{"id": 1, "is_current": False, "finished": True},
                   {"id": 2, "is_current": True, "finished": False},
                   {"id": 3, "is_current": False, "finished": False}]}


def fake_get(path):
    if path == "/bootstrap-static/":
        return BOOT
    if path == "/fixtures/":
        return [{"id": 1}]
    return {"elements": [], "path": path}


class FetchRaw(unittest.TestCase):
    def test_writes_bootstrap_fixtures_and_live_up_to_current(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "raw")
            with patch.object(fetch_raw, "get", side_effect=fake_get):
                fetch_raw.fetch(out)
            self.assertEqual(sorted(os.listdir(out)), ["bootstrap.json", "fixtures.json", "live1.json", "live2.json"])
            self.assertEqual(json.load(open(os.path.join(out, "live2.json")))["path"], "/event/2/live/")

    def test_failed_download_keeps_previous_raw(self):
        def failing(path):
            if path == "/event/2/live/":
                raise OSError("network down")
            return fake_get(path)
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "raw")
            os.mkdir(out)
            open(os.path.join(out, "bootstrap.json"), "w").write('{"old": true}')
            with patch.object(fetch_raw, "get", side_effect=failing):
                with self.assertRaises(OSError):
                    fetch_raw.fetch(out)
            self.assertEqual(os.listdir(out), ["bootstrap.json"])
            self.assertEqual(json.load(open(os.path.join(out, "bootstrap.json"))), {"old": True})
            self.assertEqual([n for n in os.listdir(d) if n.startswith(".raw-")], [])

    def test_no_current_gameweek_fails_loudly(self):
        boot = {"events": [{"id": 1, "is_current": False, "finished": False}]}
        with tempfile.TemporaryDirectory() as d:
            with patch.object(fetch_raw, "get", return_value=boot):
                with self.assertRaises(SystemExit):
                    fetch_raw.fetch(os.path.join(d, "raw"))


if __name__ == "__main__":
    unittest.main()
