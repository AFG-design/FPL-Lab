"""FL-333: a half-downloaded archive file must never be read, and a season with no results must never be scored as 0."""
import io, os, sys, tempfile, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import archive  # noqa: E402
import strategy_replay  # noqa: E402


class ArchiveDownload(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = os.path.join(tmp.name, "archive", "2024-25")
        p = mock.patch.object(archive, "HERE", tmp.name)
        p.start()
        self.addCleanup(p.stop)

    def test_file_is_not_visible_until_complete(self):
        path = os.path.join(self.dir, "merged_gw.csv")
        seen = []
        real_replace = os.replace

        def replace(src, dst):
            seen.append((os.path.exists(path), open(src, "rb").read()))
            real_replace(src, dst)

        with mock.patch.object(archive.urllib.request, "urlopen", return_value=io.BytesIO(b"GW,element\n5,1\n")), \
                mock.patch.object(archive.os, "replace", replace):
            self.assertEqual(archive._file("2024-25", "gws/merged_gw.csv"), path)
        self.assertEqual(seen, [(False, b"GW,element\n5,1\n")])
        self.assertEqual(os.listdir(self.dir), ["merged_gw.csv"])

    def test_failed_download_leaves_nothing_behind(self):
        body = mock.MagicMock()
        body.__enter__.return_value.read.side_effect = OSError("cut off")
        with mock.patch.object(archive.urllib.request, "urlopen", return_value=body):
            with self.assertRaises(OSError):
                archive._file("2024-25", "gws/merged_gw.csv")
        self.assertEqual(os.listdir(self.dir), [])


class WeekScored(unittest.TestCase):
    def test_week_without_minutes_stops_the_replay(self):
        with self.assertRaisesRegex(ValueError, "2024-25 GW5"):
            strategy_replay.check_week_scored("2024-25", 5, {1: 0, 2: 0})

    def test_played_week_passes(self):
        strategy_replay.check_week_scored("2024-25", 5, {1: 0, 2: 90})


if __name__ == "__main__":
    unittest.main()
