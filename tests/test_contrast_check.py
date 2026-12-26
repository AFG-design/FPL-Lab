"""FL-381: the contrast check (scripts/contrast_check.py) leaves out text completely behind a solid pinned panel, and
nothing else.

The check stretches a phone screen to fit the whole page, which put the Planner's footer under the open player list. The
footer was judged on the player rows covering it, so the check passed or failed on the day's players.
"""
from pathlib import Path
import base64
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from contrast_check import COLLECT, MEASURE, MIN_PX  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

# grey text on a white page, 1.6:1: too faint wherever it is measured. The panel covers the foot of the screen (y 200 on).
PAGE = """<body style="margin:0;background:#fff;color:#ccc;font:16px/20px sans-serif">
<p style="position:absolute;margin:0;top:%dpx;left:10px;width:300px;white-space:nowrap">Faint words to measure here</p>
<div style="position:fixed;left:%dpx;right:0;top:200px;bottom:0;%s">
<b style="position:absolute;top:60px;left:10px;color:%s">Panel words</b></div></body>"""
SOLID = "background:#111"


class CoveredText(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.addClassCleanup(cls.pw.stop)
        browser = cls.pw.chromium.launch()
        cls.addClassCleanup(browser.close)
        cls.page, cls.blank = (browser.new_page(viewport={"width": 390, "height": 400}) for _ in range(2))

    def ratio(self, top, left=0, panel=SOLID, panel_text="#fff"):
        """Contrast measured for the faint words and for the panel's own words; None when left out."""
        self.page.set_content(PAGE % (top, left, panel, panel_text))
        items = self.page.evaluate(COLLECT, MIN_PX)
        png = base64.b64encode(self.page.screenshot()).decode()
        got = {it["text"]: m and m["cr"] for it, m in zip(items, self.blank.evaluate(MEASURE, [png, items]))}
        return got["Faint words to measure here"], got["Panel words"]

    def test_behind_a_solid_panel_is_left_out(self):
        self.assertIsNone(self.ratio(300)[0])

    def test_in_sight_is_measured(self):
        self.assertLess(self.ratio(100)[0], 4.5)

    def test_partly_covered_is_measured(self):
        self.assertIsNotNone(self.ratio(300, left=120)[0])

    def test_under_a_see_through_layer_is_measured(self):
        for panel in ("background:rgb(0 0 0 / 10%)", "", SOLID + ";opacity:.5"):
            with self.subTest(panel):
                self.assertIsNotNone(self.ratio(300, panel=panel)[0])

    def test_the_panels_own_text_is_measured(self):
        self.assertLess(self.ratio(100, panel_text="#333")[1], 4.5)


if __name__ == "__main__":
    unittest.main()
