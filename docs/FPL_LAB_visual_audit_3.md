# FPL LAB: visual design audit 3 (25 Nov 2026)

**Date:** 25 Nov 2026, GW12 next (deadline Fri 27 Nov, 18:30). **Code:** `main` at `cb318b4` plus PR #312 (player sheet
width and comma fix). **Data:** a local `build.py 8122679` from 16:52 the same day.
**Scope:** all 17 views (`week`, `afg`, `planner`, `rivals`, `deadlines`, `review`, `fixtures`, `team`, `players`,
`stats`, `xptable`, `chips`, `model`, `health`, `vsmodel`, `school`, `quiz`) at 390 px (phone emulation: touch, mobile
viewport) and 1440 px in dark mode, viewport and full page; all 17 at 390 px and 1280 px in light mode; and 7 opened
states (player sheet, search, Planner's Suggested / Transfer paths / Your plan tabs, Players filters, Rivals → The
field). 123 captures and the raw measurements are in [`docs/audits/2026-11-25/`](audits/2026-11-25/). No application
code, models or `history/` files were changed by this audit.

## 1. Summary

The 18 Nov audit's list is **done**. Every High and Medium item from it landed between 18 and 25 Nov (FL-179 to
FL-208, FL-189, FL-194), and the new screens (Team, Football Quiz, League History) follow the same rules: one `<h1>` per
view as the page title, the same page-title pattern on all 17 views, armband yellow only for the captain, the deadline,
your own players, selection and focus. All automated gates pass: verify 5/5, 571 unit tests, `tap_check` (every control
≥ 40×40 px on touch) and `contrast_check` (73,848 text elements, all ≥ 11 px and AA in both themes).

What's left is **phone-only**, and most of it is invisible to the existing checks because `layout_check.py` opens pages
with a mouse pointer, not touch. The two that matter most: **Stats' sub-tabs print on top of each other on touch phones**
(#1), and on **Players and the xP table not one player row is visible on a phone until you scroll** (#2). Three smaller
bugs follow (#3–#5), then polish.

## 2. Findings, ranked

Impact: **H** / **M** / **L**. Effort: **S** (under an hour, CSS or a few lines of JS), **M** (a few hours), **L** (a day or more).

| # | Finding | Screen | Impact | Effort | Evidence and suggested fix |
|---|---|---|---|---|---|
| 1 | **Sub-tab labels overlap on touch phones** | Stats (also Review) | H | S | On touch at 390 px all 9 Stats tabs are squeezed to **40 px** ("Goals & assists" needs 105 px, "Points leaders" 100 px), so the labels print over each other. Review's GW1–GW11 strip clips each label by 2 px. With a mouse both are fine. Cause: the touch rule `@media (pointer: coarse) { .seg button { min-width: 40px } }` (`views.css`, FL-124 block) replaces the flex default `min-width: auto`, so the buttons shrink below their text inside a strip that already scrolls. Fix: add `flex: none` to `.seg button` in that block. [Evidence](audits/2026-11-25/evidence/01-stats-tabs-overlap-390-touch.webp) |
| 2 | **No player rows on screen on a phone** | Players, xP table (Fixtures nearly) | H | M | At 390 × 844 the first table row starts at **y = 744** (Players) and **y = 754** (xP table) with the bottom nav at 779, so **0 rows** show without scrolling; Fixtures shows 1. Above them sit 6–7 stacked control rows (views, search, horizon, position, filters / teams / price, difficulty key). On desktop the same screens show 9 and 6 rows. Fix: on phones fold the secondary controls behind the existing Filters button (as #199 did on desktop) and keep search + horizon visible; target the first row above y ≈ 450. [Players](audits/2026-11-25/evidence/02-players-first-row-390.webp) · [xP table](audits/2026-11-25/evidence/02-xptable-first-row-390.webp) |
| 3 | **Opening "Calculation" breaks the Transfer paths panel on phones** | Planner → Transfer paths | M | S | `details.tp-calc` sits in a flex row (`.tp-foot`). Closed it is 85 px wide; opened at 390 px it grows to **618 px inside a 332 px panel**, so the explanation text is cut off on both edges ("elect a gameweek…") and the table's last column disappears. Desktop fits. Fix: let the row wrap and give the details `flex: 1 1 100%; min-width: 0`, so its table scrolls inside its own box. [Evidence](audits/2026-11-25/evidence/03-transfer-paths-calculation-open-390.webp) |
| 4 | **`fitCharts is not defined` on phones** | 16 views at 390 px | M | S | `site/js/shell/nav.js:162` adds a resize listener that calls `fitCharts()`, defined later in `stats.js`. Phone browsers fire a resize while the page loads, before `stats.js` runs, so the call throws. Seen on 16 of the phone captures. Impact is a console error (charts are re-fitted on the next render), but it is a real uncaught error. Fix: guard with `typeof fitCharts === "function"` or define it before `nav.js` runs. `layout_check.py` misses it because it doesn't emulate a phone (see #10). |
| 5 | **Captain fixture truncated to "C…"** | This week → GW12 decisions → Captain | M | S | The fixture beside each captain option (`.dcc-fx`, "COV (H)") gets **21 px of the 45 px** it needs at 390 px and 34 px at 1440 px, so it reads "C…" / "CO…". Fix: give the fixture `flex: none` and let the bar shrink instead, or move the fixture under the name. [Evidence](audits/2026-11-25/evidence/05-captain-fixture-truncated.webp) |
| 6 | **Data health says "checking GitHub…" forever when the check fails** | Data health (and the header's refresh state) | M | S | `checkHealth()` (`site/js/data/github.js`) calls the GitHub API without a token (60 calls an hour per IP) and, on failure, returns silently. The "Last refresh run" card then stays on "— checking GitHub…" and "Longest gap" reads "over the last 0 runs". Seen during this audit after ~25 page loads in a few minutes. CLAUDE.md: no silent defaults. Fix: record the failure and show "Couldn't reach GitHub (rate limit or offline); data age above is still correct". |
| 7 | **Phone status strip costs 58 px on every screen** | All views, 390 px | M | M | Content now starts at **y = 156 px** (98 px header, FL-207, plus the 58 px "Updated 25 Nov, 16:52 · Refresh · Sync" row), down from 285 px on 18 Nov. The strip repeats on every view. Fix: show the update time as a small line under the header stats and move Refresh / Sync into More, saving ~40 px on every phone screen. |
| 8 | **Tables scroll sideways with no cue** | 11 views at 390 px; Players, Review, Health at 1440 px | L | S | 30 `.tablebox` scrollers on the 17 main views overflow with no edge fade on phones (more inside opened states). Five overflow by only **7–36 px** (Review 330/318, Stats 325/318, Chips 324/318, Model 346/318, Rivals → The field 325/318): a tiny sideways scroll that a few px of padding would remove. On desktop, Players (1092/1072) and Review (1144/1072) also scroll by 20 px and 72 px. Fix: trim the near-misses; add the existing fade treatment to `.tablebox` when it overflows. |
| 9 | **Player sheet: club line under the drag handle at 320 px** | Player sheet, 320 px | L | S | At 320 px the club line starts 20 px under the drag handle's fade strip; at 390 px it is clear. Unchanged by PR #312 (measured before and after). Fix: 20 px more top padding on `.phead` below 360 px. [Evidence](audits/2026-11-25/evidence/09-sheet-club-line-under-handle-320.webp) |
| 10 | **The layout check never emulates a phone** | Tooling | M | S–M | `scripts/layout_check.py` opens 390 px with a mouse pointer, so touch-only CSS (the FL-124 block) and mobile resize events are never exercised. That is why #1 and #4 passed every gate. Fix: run the 390 px pass with `has_touch` / `is_mobile` (or add a touch pass), and fail on any overflowing button text (`scrollWidth > clientWidth`). This edits a check, so the PR must say why the check was wrong. |
| 11 | **Rivals card titles use their own style** | Rivals | L | S | Rivals' card titles (`.rv-h`: "You vs Ryan", "Season standings", "Title odds") are Barlow Condensed 22 px in sentence case; every other view's section titles are Barlow 22 px uppercase or Inter. Fix: use the shared card-title style. |

## 3. What changed since 18 Nov, verified

| 18 Nov item | Now | Evidence |
|---|---|---|
| Phone header 285 px | **98 px header**, content at 156 px (see #7) | FL-207 · `measurements.json` `contentTop` |
| Health Status hidden at 1440 px | Status beside Source, cells wrap | FL-179 · `health-1440-dark.webp` |
| Two `<h1>`s, 3 `<h3>` styles | **1 `<h1>` on all 17 views**, all page titles in the same place | FL-189 · `measurements.json` `h1`, `firstHeading` |
| Model chart clipped | Fills its panel, labels unclipped | FL-182 · `model-1440-dark.webp` |
| Light-mode owned marker 1.44:1 | Uses `--hi-text` | FL-181 · `players-1280-light.webp` |
| Clashing keyframes | Renamed | FL-180 |
| Planner phone tabs clipped | 2×2 below 640 px; strategy cards show their scroll | FL-186, FL-208 · `planner-390-dark.webp` |
| 15×21 px checkboxes | 24×24 px click area | FL-197 |
| Fixtures sticky column 137 px | Short club names below 640 px | FL-193 · `fixtures-390-dark.webp` |
| Rivals paired pins | Single toggles; card no longer stretches | FL-185 |
| Duplicate Watchlist | Removed | FL-187 |
| FPL School empty | Example report shown | FL-194 · `school-1440-dark.webp` |
| `--hi` yellow overused | Only captain, deadline, your players, selection, focus | FL-192, FL-228 · `measurements.json` `yellow` |
| Phone player sheet 32 px narrow, "Man City , Forward" | Fixed in PR #312 | [Before / after](audits/2026-11-25/evidence/00-player-sheet-before-after-pr312.webp) |

## 4. Checks run

| Command | Result |
|---|---|
| `python3 scripts/verify.py` | **PASS 5/5**: build (477 players, GW12), npm test (0 failures), validate (0 errors, 6 warnings), screens (17 views at 390/1280/1440), squad |
| `python3 -m unittest discover tests` | 571 tests OK (1 skipped) |
| `python3 scripts/tap_check.py` | Every control ≥ 40×40 px on touch |
| `python3 scripts/contrast_check.py` | 73,848 text elements, all ≥ 11 px and AA, both themes, 390 and 1280 px |
| This audit's capture script (phone emulation) | 123 captures; JS errors: `fitCharts is not defined` (#4); console 403s from the GitHub API rate limit (#6, caused by the audit's own burst of loads) |

## 5. Not covered

Live matchday states (no match in play during the audit), real devices and Safari, screen readers, and the Football
Quiz's game flow beyond its start screen.
