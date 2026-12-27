"""Phone, desktop and widescreen layout check: opens every screen at 390px, 1280px and 1440px wide and fails on problems.

    python3 scripts/layout_check.py              # needs site/data.json (see "Run locally" in the README)
    python3 scripts/layout_check.py --out shots  # also where the screenshots go (default: layout-shots/)

Starts its own static server on a free port, so nothing else needs to be running. For each view listed in
VIEWS (site/js/core/state.js, so new screens are covered without editing this file) and each width it checks:
  - no JavaScript errors (uncaught exceptions or console.error);
  - no "This section couldn't be drawn" error card (the per-view error boundary in nav.js);
  - no sideways scroll of the whole page (wide tables scroll inside their own box, which is fine);
  - every file the page loads from this site exists (a 404 on a script, stylesheet or data file fails);
  - the starters on one pitch are all the same size, card and shirt, whatever the formation (FL-366).
It saves a full-page screenshot of every view and width, so a reviewer can look without running anything.
Views with more than one state behind a remembered switch are also opened in each state (VARIANTS: the Planner's Transfer paths and the homepage's
Current GW view), as "<view>-<state>". The Planner is also opened while you edit your team (DRAFT_VARIANTS: a player tapped, a gap, over
budget, ready to save), here and in tap_check.py and contrast_check.py.
The Players screen is also checked with its Columns picker open ("players-columns"), since a popover can push the page sideways.

Missing input fails loudly: no site/data.json or site/data-extra.json, or VIEWS not found in state.js, exits 2 before any check runs.
Files from other sites (e.g. kit images) are not this check's business; their failures are listed, not failed.

Needs Python Playwright: pip install playwright && python3 -m playwright install chromium
"""
import argparse, functools, http.server, json, re, socketserver, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
WIDTHS = {"phone": (390, 844), "desktop": (1280, 900), "wide": (1440, 900)}  # wide: FL-203, big monitors
# extra states to open, set through localStorage before the page loads: (view, name, localStorage key, value)
VARIANTS = [("week", "current", "fpl.home", "current"), ("planner", "paths", "fpl.pview", "compare")]
# FL-368: My team while you edit it, opened by code because a draft is never saved: as VARIANTS, then the JavaScript
DRAFT_VARIANTS = [
    # FL-385: a choice from the decision panel's row on the pitch, with Details open (no row without plans: the plain panel)
    ("planner", "chosen", "fpl.pview", "edit", """document.querySelector('.dec-row [data-choice]:last-of-type')?.click(); document.querySelector('.dec-det')?.setAttribute('open', '')"""),
    ("planner", "tapped", "fpl.pview", "edit", """document.querySelectorAll('[data-sbp]')[4].click()"""),
    # FL-386: a tried swap's answer, filled in from the row's last plan so no solve is waited for (no plans: the list alone)
    ("planner", "trying", "fpl.pview", "edit", """document.querySelectorAll('[data-sbp]')[4].click(); const c = planChoices(), b = document.querySelector('[data-try]:not([disabled])');
        if (c) { const x = c.list[c.list.length - 1]; Object.assign(SWAP, { busy: false, key: tryKey(), gw: SB.gw, out: SB.sel, in: +b.dataset.try, swap: { gw: SB.gw, out: SB.sel, in: +b.dataset.try }, err: '', same: false, res: x, pick: c.rec }); render(); }"""),
    ("planner", "gap", "fpl.pview", "edit", """document.querySelectorAll('[data-sbp]')[4].click(); document.querySelector('[data-rbout]').click();
        document.querySelector('.rb-empty').click(); document.querySelector('.rb-empty.on') || document.querySelector('.rb-empty').click()"""),
    ("planner", "over-budget", "fpl.pview", "edit", """startRebuild(SB.gw); const o = rbIds().find(i => P[i].pos === 'MID' && !rbSwap(i,
        D.players.filter(p => p.pos === 'MID' && !rbIds().includes(p.id)).sort((a, b) => b.price - a.price)[0].id)); render()"""),
    ("planner", "ready", "fpl.pview", "edit", """startRebuild(SB.gw); rbIds().find(i => { const n = D.players.find(p => p.pos === P[i].pos && p.ok !== false
        && !rbIds().includes(p.id) && p.price <= P[i].price - 0.5); return n && !rbSwap(i, n.id); }); render()"""),
]
DRAFT_STATE = {
    "chosen": "!TEAM.on && !!document.querySelector('.dec-det[open]') && (!planChoices() || !!document.querySelector('.dec-row [aria-pressed=\"true\"]'))",
    "tapped": "!!SB.sel && !!document.querySelector('.rb-sheet .rb-row')",
    "trying": "!!SB.sel && (!planChoices() || !!document.querySelector('#tryCard [data-tryuse]'))",
    "gap": "rbDiff().empty === 1 && !!document.querySelector('.rb-sheet .rb-row')",
    "over-budget": "rbDiff().bank < 0 && !!document.querySelector('.rb-fix')",
    "ready": "rbDiff().valid && !!document.querySelector('.rb-gain')",
}


def open_draft(page, var):
    """Put My team into a draft state and raise if it didn't get there, so a check can't pass on the wrong screen."""
    page.evaluate("() => { " + var[4] + " }")
    page.wait_for_timeout(300)
    if not page.evaluate(DRAFT_STATE[var[1]]):
        raise RuntimeError(f"planner-{var[1]}: My team didn't open in this state, so it wasn't checked")


# FL-241: synthetic live-matchday states tested by contrast_check.py and tap_check.py even between gameweeks
LIVE_VARIANTS = [("week", "live-matchday", "fpl.home", "current"), ("xptable", "live-matchday", "fpl.xlive", False)]
# FL-245: synthetic flagged-squad states tested by contrast_check.py even when no squad player is flagged live
FLAG_VARIANTS = [
    ("week", "flagged", None, None),
    ("planner", "flagged", "fpl.pview", "edit"),
    ("players", "flagged", None, None),
]
FLAG_STATES = [
    ("d", 75, "Knock - 75% chance of playing"),
    ("d", 50, "Hamstring - 50% chance of playing"),
    ("d", 25, "Ankle - 25% chance of playing"),
    ("i", 0, "Knee injury - Expected back next month"),
    ("s", 0, "Suspended for 1 match"),
    ("u", 0, "Unavailable - on loan"),
    ("n", None, "Ineligible to face parent club"),
]


def flagged_squad_variant(data):
    """Return a copy of data.json with every CSS flag state (d 75/50/25%, i, s, u, n) applied to squad players
    and cur_finished=True (so Home opens Next GW), ensuring contrast_check.py always measures every flag pill
    on Home, Planner and Players even when nobody in the live squad is flagged."""
    d = json.loads(json.dumps(data))
    if d.get("meta"):
        d["meta"]["cur_finished"] = True
    if d.get("live"):
        d["live"]["finished"] = True
        d["live"]["in_play"] = False
    # Next GW on Home and the Planner show the squad *after* the first planned week's transfers, so a player any plan
    # sells in its first week isn't on screen and can't carry a flag (GW13: every move plan sold Rogers, squad slot 6,
    # so the "u" pill never rendered). Flag only players every plan keeps; fail loudly if too few are left.
    sold = {pid for p in (d.get("plans") or {}).values() for pid in ((p.get("weeks") or [{}])[0].get("out") or ())}
    squad_ids = [s["id"] for s in (d.get("squad") or []) if s["id"] not in sold]
    if d.get("squad") and len(squad_ids) < len(FLAG_STATES):
        raise SystemExit(f"flagged_squad_variant: only {len(squad_ids)} squad players are kept by every plan's first "
                         f"week; {len(FLAG_STATES)} are needed to show every flag state")
    by_id = {p["id"]: p for p in (d.get("players") or [])}
    for pid, (st, ch, news) in zip(squad_ids, FLAG_STATES):
        if pid in by_id:
            by_id[pid]["status"] = st
            by_id[pid]["chance"] = ch
            by_id[pid]["news"] = news
    return d


def live_matchday_variant(data):
    """Return a copy of data.json forced into a live-matchday state (matches in play & still to play),
    so contrast_check.py and tap_check.py always exercise Yet-to-play pills, bench rows and the xP-table
    live-column toggle regardless of whether the build ran mid-matchday or between gameweeks."""
    d = json.loads(json.dumps(data))
    if d.get("meta"):
        d["meta"]["cur_finished"] = False
    if d.get("crowd"):
        d["crowd"]["in_play"] = True
    L = d.get("live")
    if L:
        L["finished"] = False
        L["in_play"] = True
        if d.get("meta") and d["meta"].get("cur_gw"):
            L["gw"] = d["meta"]["cur_gw"]
        rows = L.get("rows") or []
        # Ensure at least the bench rows' clubs have an unstarted fixture so .lv-st.lv-toplay and .lv-bench render
        L["chip"] = None  # The synthetic case needs a bench even in a Bench Boost week.
        bench = [r for r in rows if r["pos"] > 11]
        bench_teams = {r["team"] for r in bench}
        for i, f in enumerate(L.get("fixtures") or ()):
            if f.get("h") in bench_teams or f.get("a") in bench_teams or i >= len(L["fixtures"]) // 2:
                f["started"] = False
                f["done"] = False
            else:
                f["started"] = True
                f["done"] = i == 0
        for r in bench:
            r["mins"] = 0
            r["pts"] = 0
            r["state"] = "to play"
    return d


# FL-366: every pitch whose starters differ in width, card or shirt (a line of five used to shrink its players only)
UNEVEN = """() => [...document.querySelectorAll('.pitchwrap .pitch')].filter(p => p.offsetWidth).flatMap(p => {
  const name = p.getAttribute('aria-label'), spread = sel => {
    const w = [...p.querySelectorAll(sel)].map(e => e.getBoundingClientRect().width);
    return w.length && Math.max(...w) - Math.min(...w) > 1 ? `${Math.round(Math.min(...w))} to ${Math.round(Math.max(...w))}px` : ''; };
  const card = spread('.pc'), shirt = spread('img.shirt');
  return [card && `${name}: cards are ${card} wide`, shirt && `${name}: shirts are ${shirt} wide`].filter(Boolean); })"""


def check_live_view(page, view):
    # Fail if the page loaded but the live controls we intended to measure are missing.
    selector = {"week": ".live-panel .lv-bench .lv-toplay", "xptable": 'button[data-xlive="1"]'}[view]
    page.locator(selector).first.wait_for(state="visible", timeout=5000)


def check_flagged_view(page, view):
    # FL-245: fail loudly if the synthetic flagged squad didn't render every CSS flag state (d, i, s, u, n).
    if view in ("week", "planner"):
        for st in ("d", "i", "s", "u", "n"):
            page.locator(f".flag.{st}").first.wait_for(state="visible", timeout=5000)


def views():
    m = re.search(r"const VIEWS = \[([^\]]*)\]", (SITE / "js" / "core" / "state.js").read_text())
    if not m:
        sys.exit("layout_check: couldn't find `const VIEWS = [...]` in site/js/core/state.js")
    return re.findall(r'"([^"]+)"', m.group(1))


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=str(SITE))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}/"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="layout-shots")
    a = ap.parse_args()
    missing = [f for f in ("data.json", "data-extra.json") if not (SITE / f).exists()]
    if missing:
        print(f"layout_check: site/{', site/'.join(missing)} missing; build first (python3 build.py TEAM_ID site/data.json)")
        sys.exit(2)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    vs = views()
    httpd, url = serve()
    failures, external = [], set()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for size, (w, h) in WIDTHS.items():
            ctx = browser.new_context(viewport={"width": w, "height": h}, service_workers="block")
            for v, var in [(v, None) for v in vs] + [(x[0], x) for x in VARIANTS + DRAFT_VARIANTS if x[0] in vs]:
                page = ctx.new_page()
                if var:
                    page.add_init_script(f"localStorage.setItem({var[2]!r}, JSON.stringify({var[3]!r}))")
                name = v if not var else f"{v}-{var[1]}"
                errs = []
                page.on("pageerror", lambda e, errs=errs: errs.append(f"uncaught: {e}"))
                # "Failed to load resource" console lines duplicate the response check below, which tells this site's
                # files (fail) from other sites' (listed only), so they're skipped here.
                page.on("console", lambda m, errs=errs: errs.append(f"console.error: {m.text}")
                        if m.type == "error" and not m.text.startswith("Failed to load resource") else None)

                def on_response(r, errs=errs):
                    if r.status >= 400:
                        (errs.append(f"{r.status} {r.url[len(url) - 1:]}") if r.url.startswith(url) else external.add(f"{r.status} {r.url}"))
                page.on("response", on_response)
                page.on("requestfailed", lambda r: external.add(f"failed {r.url}") if not r.url.startswith(url) else None)

                page.goto(f"{url}#{v}")
                try:
                    page.wait_for_selector(f".view-{v}", timeout=20000)
                except Exception:
                    errs.append("view never rendered (.view-%s missing after 20 s)" % v)
                page.wait_for_timeout(800)   # late renders: kit images, extra data for some views
                if var and len(var) > 4:
                    open_draft(page, var)
                if page.locator(".state.error").count():
                    errs.append("error card shown: " + page.locator(".state.error h2").first.inner_text())
                sw, cw = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
                if sw > cw + 1:
                    wide = page.evaluate("""cw => [...document.querySelectorAll('#app *')]
                        .filter(e => e.getBoundingClientRect().right > cw + 1 && !e.closest('.tablebox'))
                        .slice(0, 3).map(e => e.tagName.toLowerCase() + (e.className && typeof e.className === 'string' ? '.' + e.className.trim().split(/\\s+/).join('.') : ''))""", cw)
                    errs.append(f"page scrolls sideways: {sw}px content in a {cw}px window (widest: {', '.join(wide) or 'outside #app'})")
                errs += page.evaluate(UNEVEN)
                page.screenshot(path=str(out / f"{name}-{size}.png"), full_page=True)
                if v == "players" and not var:
                    # The Columns picker is a popover, closed by default: open it and check again, as "players-columns".
                    # If the picker is missing, that is a failure too (not skipped quietly).
                    if page.locator(".colpick").count():
                        sw2 = page.evaluate("document.querySelector('.colpick').open = true, document.documentElement.scrollWidth")
                        if sw2 > cw + 1:
                            errs.append(f"page scrolls sideways with the Columns picker open: {sw2}px content in a {cw}px window")
                        page.screenshot(path=str(out / f"players-columns-{size}.png"), full_page=True)
                    else:
                        errs.append("Columns picker (.colpick) not found, so its open state wasn't checked")
                status = "ok" if not errs else "FAIL"
                print(f"{status:4} {size:7} {name}")
                failures += [f"{name} @ {w}px: {e}" for e in errs]
                page.close()
            ctx.close()
        browser.close()
    httpd.shutdown()
    if external:
        print(f"\n{len(external)} requests to other sites failed (not counted as failures), e.g. {sorted(external)[0]}")
    print(f"\nScreenshots in {out}/")
    if failures:
        print(f"\n{len(failures)} problem(s):")
        for f in failures:
            print("  - " + f)
        sys.exit(1)
    print(f"All {len(vs)} views fine at {', '.join(f'{w}px' for w, _ in WIDTHS.values())}.")


if __name__ == "__main__":
    main()
