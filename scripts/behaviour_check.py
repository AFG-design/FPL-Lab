"""Behaviour checks: planner interactions and offline recovery that the layout check doesn't exercise.

    python3 scripts/behaviour_check.py      # needs site/data.json and site/data-extra.json, like layout_check.py

Starts its own static server and a headless Chromium, then runs each check against the real site and data:
  - Re-plan with a ban on a player you own: must succeed and sell him (it used to fail with "No plan found").
  - Re-plan with a lock on a player you don't own: must succeed and buy him.
  - Re-plan with no locks or bans: must still succeed (regression guard for the two above).
  - Re-plan's lineups and captains are the ones shown for its plan (Balanced, and Chase/Play safe when the build has
    field ownership), and editing the plan clears them.
  - Vice-captain chosen with the captain left automatic: your vice must be used, and the captain must not be him.
  - Free Hit week: the Planner says plans start from the restored squad, and says nothing in a normal week.
  - Player detail: a data-extra.json from another build is never merged and ends in an error with Try again; one
    failed download is recovered by a retry.
  - Homepage switch: Next deadline / Current GW keeps your plan, lineup and captain choices untouched, remembers the
    view you picked (but not the first-visit default), opens on Current GW only while FPL says a gameweek is under
    way, and the tabs work from the keyboard. In a finished gameweek Current GW shows FPL's own points.
  - Transfer paths (Planner): every row's Net xP is its cells minus 4 per hit, taken once, and vs Hold is Net minus
    Hold's; Hold has no hits; a free-transfer path has none and a paid one exactly -4; bank uses selling prices, not
    market prices; an over-budget path is flagged and can't be used; Use plan gives Your plan the same total and marks
    the row active; 3 and 6 GW horizons; selecting cells never changes saved paths; paths from an older squad show no
    totals until recalculated; a missing strategy shows no numbers; Optimise makes a new path without touching the
    others, and an impossible one fails with a reason and changes nothing.
  - Decision panel (Planner): nothing runs past its border at ten widths, whichever plan is chosen (FL-387).
  - Lineup cards: drawn as Cards with no style switch, also with the retired Kits style saved (FL-382) and when storage
    is blocked; the bench reads GK, 1, 2, 3; in Current GW the captain's
    actual points carry the armband once (never doubled again); one difficulty chip per fixture (two in a double, "No
    match" in a blank); the three-week run only in the Planner; prices only while you edit My team, matching the selling price;
    "×2" only on the projected captain.
  - Set-piece tags: Pens / 2nd on pens / Corners / FKs from FPL's taker order show on player lists; no duty, no tag.
  - News text: FPL's injury note in the Planner's transfer reasons is shown as text, never read as HTML.
  - Squad uplift (K1): 'With your plan' is the squad after its moves, scored like the rating; no moves = same.
  - One confidence scale (U1): Home's decision cards use only Strong / Marginal / Coin flip, plus a Field's pick tag.
  - Move reason (U2): a planned move on Home's Transfers card has a one-line reason (xP over the plan, money).
  - Plan expiry (D4): a saved path whose signing turns doubtful or whose club blanks shows Review; reviewed clears it.
  - Fixture horizon (C5): Rest of season to GW38, estimates marked past the model's weeks, Matches column, sorting.
  - Planner redesign: swapping a player in My team is a draft (no change until Save); the gain shown is the real change
    in the plan's gain; My FPL team marks who the draft sells; another gameweek asks first and another page keeps the
    draft; over budget can't be saved and offers fixes; Cancel changes and Undo restore the plan; a captain chosen for one gameweek changes that week only and Back to auto clears it; saving a
    plan (with a name that looks like HTML), clearing the moves, then Use plan on it in Compare brings it back, This week
    follows it, Undo restores the previous plan, and a reload keeps both the plan and the saved one.
  - The decision (FL-385): each choice in My team's row puts its plan on the pitch; its figure is that plan's gain minus
    the waiting plan's; one choice is marked as the model's pick.
  - Service worker: a 500 for data.json must not replace the good offline copy, and the page gets that copy back.

Missing input fails loudly: no site/data.json or site/data-extra.json exits 2 before any check runs. If the data has no
cheap enough player to lock (it always should), that check fails with the reason rather than being skipped.
Needs Python Playwright: pip install playwright && python3 -m playwright install chromium
"""
import functools, http.server, json, os, socketserver, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

SITE = Path(__file__).resolve().parent.parent / "site"


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    httpd = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(SITE)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}/"


# Runs in the page. Sets the rules, runs Re-plan in Balanced mode and reports what came back.
REPLAN = """async ({ ban, lock }) => {
  SB.rules.banned = ban; SB.rules.locked = lock; SB.moves = []; S.mode = "balanced";
  await runReplan();
  return { msg: SOLVE.msg, moves: SB.moves.map(m => ({ out: m.out, in: m.in, gw: m.gw })) };
}"""


def check_replan(page):
    fails = []
    info = page.evaluate("""() => {
      const owned = D.squad.map(s => s.id), ok = new Set(owned);
      // an owned outfield player to ban; the cheapest available defender we don't own to lock (always affordable
      // by selling any defender)
      const ban = owned.find(i => P[i] && P[i].pos !== "GKP");
      const lock = D.players.filter(p => p.pos === "DEF" && !ok.has(p.id) && p.ok !== false).sort((a, b) => a.price - b.price)[0]?.id;
      return { ban, lock, banName: P[ban]?.name, lockName: P[lock]?.name };
    }""")
    if not info["ban"] or not info["lock"]:
        return [f"Re-plan: couldn't pick test players from this data ({info})"]

    # Exercise the booking controls with current player IDs, including edit and removal.
    sale, weeks = page.evaluate("""() => {
      S.pview = 'edit'; S.ptab = 'rules'; SB.sel = null; render();
      return [D.squad.find(s => P[s.id]?.pos === 'DEF').id, PG];
    }""")
    page.locator("#bookEditor summary").click()
    form = page.locator("#bookForm")
    form.locator("[name=out]").select_option(str(sale))
    form.locator("[name=buy]").select_option(str(info["lock"]))
    form.locator("[name=gw]").select_option(str(weeks[-1]))
    form.locator("button").click()
    expected = {"gw": weeks[-1], "out": sale, "in": info["lock"]}
    if page.evaluate("store.get(sbKey()).rules.bookings") != [expected]:
        fails.append("Booked transfer was not saved with the selected players and gameweek")
    page.locator("[data-book-edit]").click()
    form.locator("[name=gw]").select_option(str(weeks[0]))
    form.locator("button").click()
    if page.evaluate("SB.rules.bookings[0].gw") != weeks[0]:
        fails.append("Editing the booked gameweek did not take effect")
    page.locator("[data-book-remove]").click()
    if page.evaluate("store.get(sbKey()).rules.bookings"):
        fails.append("Removing the booking left a saved constraint")

    r = page.evaluate(REPLAN, {"ban": [], "lock": []})
    if not r["msg"].startswith("Done"):
        fails.append(f"Re-plan with no rules: {r['msg']}")

    r = page.evaluate(REPLAN, {"ban": [info["ban"]], "lock": []})
    if not r["msg"].startswith("Done"):
        fails.append(f"Re-plan banning owned {info['banName']}: {r['msg']}")
    elif not any(m["out"] == info["ban"] for m in r["moves"]):
        fails.append(f"Re-plan banning owned {info['banName']}: he isn't sold ({r['moves']})")

    r = page.evaluate(REPLAN, {"ban": [], "lock": [info["lock"]]})
    if not r["msg"].startswith("Done"):
        fails.append(f"Re-plan locking non-owned {info['lockName']}: {r['msg']}")
    elif not any(m["in"] == info["lock"] for m in r["moves"]):
        fails.append(f"Re-plan locking non-owned {info['lockName']}: he isn't bought ({r['moves']})")

    # Re-plan's own lineups and captains are what's shown (FL-307: Balanced only)
    for mode in ("balanced",):
        r = page.evaluate("""async (mode) => {
          if (mode !== "balanced" && !fieldEO()) return { skip: true };
          SB.rules.banned = []; SB.rules.locked = []; SB.moves = []; SB.ov = {}; S.mode = mode;
          await runReplan();
          if (!SOLVE.msg.startsWith("Done")) return { msg: SOLVE.msg };
          const sc = scoreMoves(SB.moves), bad = [];
          sc.weeks.forEach(w => {
            const s = SB.solved?.[w.gw];
            if (!s) { bad.push(`GW${w.gw}: no solved lineup kept`); return; }
            const same = s.xi.length === w.team.xi.length && s.xi.every(i => w.team.xi.includes(i));
            if (!same || w.team.cap !== s.cap || !w.team.fromPlan) bad.push(`GW${w.gw}: shown XI/captain differ from Re-plan's`);
          });
          editPlan(() => {});                                   // any edit clears them
          const cleared = SB.solved === null && !scoreMoves(SB.moves).weeks.some(w => w.team.fromPlan);
          return { msg: SOLVE.msg, bad, cleared };
        }""", mode)
        if r.get("skip"):
            print(f"  (Re-plan lineups, {mode}: no field-ownership data in this build, not checked)")
            if os.environ.get("GITHUB_ACTIONS"):
                print(f"::warning title=Behaviour check::Re-plan lineups ({mode}) not checked: no field-ownership data")
            continue
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::notice title=Behaviour check::Re-plan lineups ({mode}) checked: shown XI and captain match the solver")
        if not r["msg"].startswith("Done"):
            fails.append(f"Re-plan lineups ({mode}): {r['msg']}")
            continue
        fails += [f"Re-plan lineups ({mode}): {b}" for b in r["bad"]]
        if not r["cleared"]:
            fails.append(f"Re-plan lineups ({mode}): editing the plan didn't clear Re-plan's lineups")

    # FL-253: Wildcard Re-plan through the normal browser UI — reads plan_rules.wc_bench_w = 1.0, returns a valid
    # 15-player squad, leaves Bench Boost timing flexible, and still succeeds on older/cached data lacking wc_bench_w.
    wc = page.evaluate("""async () => {
      const keepWcW = D.plan_rules?.wc_bench_w;
      const keepChips = { ...(SB.chips || {}) };
      const keepDChips = JSON.parse(JSON.stringify(D.chips || []));
      try {
        // Ensure a Wildcard is available for PG[0] in this browser check even if the live team already used WC1
        D.chips = keepDChips.map(c => c.key === "wildcard" && c.from <= PG[0] && c.to >= PG[0] ? { ...c, available: true } : c);
        if (!D.chips.some(c => c.key === "wildcard" && c.available && c.from <= PG[0] && c.to >= PG[0])) {
          D.chips.push({ key: "wildcard", available: true, from: PG[0], to: PG[PG.length - 1] });
        }
        const shipped = D.plan_rules?.wc_bench_w;
        const parsed = window.FPLSolver.settingsFrom(D.plan_rules)?.wcBenchW;
        SB.rules.banned = []; SB.rules.locked = []; SB.moves = []; SB.ov = {}; S.mode = "balanced";
        setChipPin("wildcard", PG[0]);
        await runReplan();
        const freshMsg = SOLVE.msg;
        const bbPinned = SB.chips.bboost != null;
        const sc = scoreMoves(SB.moves);
        const w0 = sc.weeks[0];
        const sq = w0 ? squadAt(PG[0], SB.moves, SB.chips) : [];
        const shape = { GKP: 0, DEF: 0, MID: 0, FWD: 0 };
        const clubs = {};
        sq.forEach(i => { const p = P[i]; if (p) { shape[p.pos] = (shape[p.pos] || 0) + 1; clubs[p.team] = (clubs[p.team] || 0) + 1; } });
        const maxClub = Math.max(0, ...Object.values(clubs));
        const validSquad = sq.length === 15 && shape.GKP === 2 && shape.DEF === 5 && shape.MID === 5 && shape.FWD === 3
          && maxClub <= 3 && w0 && w0.team.xi.length === 11 && w0.team.xi.includes(w0.team.cap)
          && w0.bank >= -0.05 && w0.hits === 0;
        // Older/cached data.json (pre-FL-253) lacks plan_rules.wc_bench_w: must still succeed cleanly
        delete D.plan_rules.wc_bench_w;
        SB.moves = []; SB.ov = {}; setChipPin("wildcard", PG[0]);
        await runReplan();
        const cachedMsg = SOLVE.msg;
        const cachedSq = squadAt(PG[0], SB.moves, SB.chips);
        return {
          shipped, parsed, freshMsg, bbPinned, validSquad, sqLen: sq.length, shape, maxClub,
          bank: w0?.bank, hits: w0?.hits, xiLen: w0?.team?.xi?.length, cachedMsg, cachedSqLen: cachedSq.length,
        };
      } finally {
        if (keepWcW !== undefined) D.plan_rules.wc_bench_w = keepWcW;
        D.chips = keepDChips;
        SB.chips = keepChips;
      }
    }""")
    if wc["shipped"] != 1 or wc["parsed"] != 1:
        fails.append(f"FL-253 Wildcard: expected wc_bench_w=1.0, got shipped={wc['shipped']!r} parsed={wc['parsed']!r}")
    if not wc["freshMsg"].startswith("Done"):
        fails.append(f"FL-253 Wildcard Re-plan failed: {wc['freshMsg']}")
    elif not wc["validSquad"]:
        fails.append(f"FL-253 Wildcard Re-plan invalid squad (len={wc['sqLen']}, shape={wc['shape']}, maxClub={wc['maxClub']}, bank={wc['bank']}, hits={wc['hits']}, xi={wc['xiLen']})")
    if wc["bbPinned"]:
        fails.append("FL-253 Wildcard Re-plan unexpectedly pinned Bench Boost")
    if not wc["cachedMsg"].startswith("Done") or wc["cachedSqLen"] != 15:
        fails.append(f"FL-253 Wildcard cached-data fallback failed: msg={wc['cachedMsg']!r} sqLen={wc['cachedSqLen']}")

    page.evaluate("() => { SB.rules.banned = []; SB.rules.locked = []; SB.moves = []; SB.chips = {}; SB.solved = null; S.mode = 'balanced'; }")
    return fails


def check_vice(page):
    r = page.evaluate("""() => {
      const g = GWS[0], ids = D.squad.map(s => s.id);
      const auto = bestXI(ids, g, {});
      const pick = auto.xi.find(i => i !== auto.cap && i !== auto.vice);       // a starter who is neither
      const a = bestXI(ids, g, { vice: pick });                                 // vice only, captain automatic
      const b = bestXI(ids, g, { vice: auto.cap });                             // vice = the model's own captain
      const c = bestXI(ids, g, { cap: auto.vice, vice: pick });                 // both chosen (worked before)
      return { auto, pick, a, b, c };
    }""")
    fails, auto, pick = [], r["auto"], r["pick"]
    if r["a"]["vice"] != pick or r["a"]["cap"] != auto["cap"]:
        fails.append(f"vice only: wanted C {auto['cap']} V {pick}, got C {r['a']['cap']} V {r['a']['vice']}")
    if r["b"]["vice"] != auto["cap"] or r["b"]["cap"] == auto["cap"]:
        fails.append(f"vice = model captain: wanted V {auto['cap']} and a different captain, got C {r['b']['cap']} V {r['b']['vice']}")
    if r["c"]["cap"] != auto["vice"] or r["c"]["vice"] != pick:
        fails.append(f"captain and vice: wanted C {auto['vice']} V {pick}, got C {r['c']['cap']} V {r['c']['vice']}")
    return [f"Vice-captain {f}" for f in fails]


def check_fh_note(page):
    """During a Free Hit week the Planner must say plans start from the restored squad (and stay quiet otherwise)."""
    r = page.evaluate("""() => {
      const keep = { v: S.view, pv: S.pview, fh: D.meta.fh_restored, pg: D.meta.picks_gw, sg: D.meta.squad_gw };
      const txt = () => document.querySelector(".view-planner")?.innerText || "";
      S.view = "planner"; S.pview = "mine";
      D.meta.fh_restored = false; render(); const off = txt();
      D.meta.fh_restored = true; D.meta.picks_gw = 10; D.meta.squad_gw = 9; render(); const on = txt();
      Object.assign(D.meta, { fh_restored: keep.fh, picks_gw: keep.pg, squad_gw: keep.sg }); S.view = keep.v; S.pview = keep.pv; render();
      return { off: off.includes("Free Hit active"), on: on.includes("Free Hit active in GW10") && on.includes("your GW9 team") };
    }""")
    fails = []
    if not r["on"]:
        fails.append("Free Hit note: missing from the Planner when the squad was restored")
    if r["off"]:
        fails.append("Free Hit note: shown when no Free Hit is active")
    return fails


# Timing-safe helpers for the focus checks. The app re-draws a view and then moves focus, and background work after load
# (plan sync, player detail) can re-draw once more, so a check reads focus by waiting up to `ms` for it rather than
# looking once. It still fails if focus never arrives.
def wait_true(page, js, ms=3000):
    try:
        page.wait_for_function(js, timeout=ms)
        return True
    except Exception:
        return False


# the plan as saved, without its save time: a background save of the same plan isn't a change
PLAN_JS = "JSON.stringify((({ updated, ...r }) => r)(sbState()))"


def check_extra(browser, url):
    """Player detail (data-extra.json): a file from another build is never merged, a failed download is retried, and
    when every try fails Stats shows an error with Try again (not a blank or half-filled page)."""
    fails = []
    real = (SITE / "data-extra.json").read_text()

    def run(handler, expect):
        ctx = browser.new_context(service_workers="block")
        ctx.add_init_script("window.__fastRetry = true")
        calls = []
        def route(r):
            calls.append(1)
            handler(r, len(calls))
        ctx.route("**/data-extra.json*", route)
        page = ctx.new_page()
        page.goto(f"{url}#stats")
        page.wait_for_function("() => typeof D !== 'undefined' && D && (EXTRA.ready || EXTRA.failed)", timeout=30000)
        got = page.evaluate("""() => ({ ready: EXTRA.ready, failed: EXTRA.failed,
            merged: Object.values(P).some(p => p.s_pts !== undefined),
            err: !!document.querySelector('#retryExtra') })""")
        ctx.close()
        return got, len(calls)

    old = json.loads(real); old["built"] = "2000-01-01T00:00:00+00:00"
    # 1) always from another build: never merged, ends in the error state with Try again
    got, n = run(lambda r, k: r.fulfill(status=200, content_type="application/json", body=json.dumps(old)), "failed")
    if got["ready"] or got["merged"]:
        fails.append(f"Detail: a file from another build was merged ({got})")
    if not got["failed"] or not got["err"]:
        fails.append(f"Detail: mismatched builds didn't end in an error with Try again ({got})")
    if n < 2:
        fails.append(f"Detail: mismatched file wasn't retried ({n} request)")
    # 2) one failed download, then the right file: retried and merged
    got, n = run(lambda r, k: r.fulfill(status=500, body="err") if k == 1 else r.fulfill(status=200, content_type="application/json", body=real), "ready")
    if not got["ready"] or not got["merged"] or got["failed"]:
        fails.append(f"Detail: one failed download wasn't recovered by a retry ({got}, {n} requests)")
    return fails


def check_home(browser, url):
    """The homepage's two views share one plan and never change it; the view choice is remembered."""
    out = []
    ctx = browser.new_context(service_workers="block")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(f"homepage uncaught: {e}"))
    page.goto(f"{url}#week")
    page.wait_for_selector(".home", timeout=20000)
    page.wait_for_load_state("networkidle")
    want = page.evaluate("gwInProgress() ? 'current' : 'next'")
    if page.evaluate("S.home") != want:
        out.append(f"first visit opened {page.evaluate('S.home')}, expected {want} (gameweek in progress: {want == 'current'})")
    if page.evaluate("localStorage.getItem('fpl.home')") is not None:
        out.append("the first-visit default was stored as if you had picked it")
    # a hand-made plan with a captain choice, then switch back and forth
    before = page.evaluate("""() => {
      // a legal move from the squad you own: one out of the planned squad could be a signing, and would be dropped
      const g = D.meta.next_gw, sq = D.squad.map(s => s.id), out = sq.find(i => P[i].pos === "MID"), cc = clubCounts(sq.filter(i => i !== out));
      const inn = D.players.filter(p => p.pos === "MID" && !sq.includes(p.id) && p.price <= sellPrice(out) && (cc[p.team] || 0) < 3).sort((a, b) => b.price - a.price)[0].id;
      editPlan(() => { SB.moves = [{ gw: g, out, in: inn }]; });
      const xi = myTeam().xi; setOv(g, o => { o.cap = xi[xi.length - 1]; });
      render();
      return JSON.stringify((({ updated, ...r }) => r)(sbState()));
    }""")
    page.click("#hometab-current")
    page.wait_for_selector('.home-current')
    page.wait_for_selector('#hometab-current[aria-selected="true"]')
    page.press("#hometab-current", "ArrowLeft")   # focuses the tab and presses in one step, so a re-draw can't slip between
    page.wait_for_selector(".home-next")
    if not wait_true(page, "document.activeElement && document.activeElement.id === 'hometab-next'"):
        out.append("arrow key switched the view but focus didn't follow the tab")
    if page.evaluate(PLAN_JS) != before:
        out.append("switching views changed the plan, lineup or captain choices")
    if page.evaluate("JSON.parse(localStorage.getItem('fpl.home'))") != "next":
        out.append("the view you picked wasn't remembered")
    # FL-372: Home's team is the one on FPL until you lock the plan in; until then the draft is only beside it
    if "your active draft, not in your team yet" not in page.inner_text(".dboard").lower():
        out.append("a hand-edited plan isn't labelled as your draft, not in your team yet")
    team = "[...document.querySelectorAll('.home-pitch [data-p]')].map(x => +x.dataset.p).sort((a, b) => a - b).join()"
    fpl = page.evaluate("D.squad.map(s => s.id).sort((a, b) => a - b).join()")
    if page.evaluate(team) != fpl:
        out.append("Home's team changed before the plan was locked in")
    page.click("[data-lockin]")
    planned = page.evaluate("squadAt(D.meta.next_gw).sort((a, b) => a - b).join()")
    if planned == fpl or page.evaluate(team) != planned:
        out.append("locking the plan in didn't put its transfer in Home's team")
    if not wait_true(page, "document.activeElement?.dataset.unlock === '1'"):
        out.append("focus didn't move from Lock in to Unlock")
    page.evaluate("editPlan(() => { SB.moves = []; }); render()")
    if page.evaluate(team) != planned:
        out.append("editing the plan changed the locked-in team")
    page.evaluate("undoPlan(); render()")
    page.reload()
    page.wait_for_selector(".home-next .pitchwrap")
    if page.evaluate(team) != planned:
        out.append("the locked-in team didn't survive a reload")
    page.click("[data-unlock]")
    if page.evaluate(team) != fpl:
        out.append("Unlock didn't bring back the FPL team")
    before = page.evaluate(PLAN_JS)
    page.reload()
    page.wait_for_selector(".home")
    if page.evaluate("S.home") != "next":
        out.append("after a reload the remembered view wasn't used")
    if page.evaluate(PLAN_JS) != before:
        out.append("the plan didn't survive a reload")
    # finished gameweek: Current GW shows FPL's points, not a recomputed total
    fin = page.evaluate("D.meta.cur_finished && D.live && D.live.gw === D.meta.cur_gw ? D.live.points : null")
    if fin is not None:
        page.click("#hometab-current")
        page.wait_for_selector(".home-current")
        if not page.inner_text(".hero h1").lower().startswith(f"{fin} points"):
            out.append(f"finished gameweek: hero doesn't show FPL's {fin} points")
    ctx.close()
    return out + errs


TPATHS = r"""async () => {
  const out = [], near = (a, b) => Math.abs(a - b) < 1e-6;
  // Start this isolated scenario with two FTs: one move now leaves two next week, so three then cost four points.
  D.manager.free_transfers = 2;
  _pv = { key: "", res: {} }; // discard rows calculated with the live allowance
  setDrafts([]); setPlan([], "custom"); SB.ov = {}; S.mode = "balanced"; setHorizon(5);
  const g = PG[0], g2 = PG[1], sq = squadAt(g), bank = D.manager.bank;
  const best = (pos, not, cap, curSq) => {
    const cc = clubCounts(curSq);
    return D.players.filter(p => p.pos === pos && !not.includes(p.id) && p.ok !== false && p.price <= cap + 1e-9 && (cc[p.team] || 0) < 3).sort((a, b) => xpFrom(b.id, g, 5) - xpFrom(a.id, g, 5))[0];
  };
  // a player you own whose selling price differs from his market price, if there is one
  const sv = D.squad.find(s => Math.abs(s.sell - P[s.id].price) > 0.05) || D.squad.find(s => P[s.id].pos !== "GKP");
  const inn = best(P[sv.id].pos, sq, sv.sell + bank, sq.filter(i => i !== sv.id));
  const free = [{ gw: g, out: sv.id, in: inn.id }];
  const sq2 = sq.map(i => i === sv.id ? inn.id : i), used = [...sq2], outs = sq2.filter(i => P[i].pos === "DEF" && i !== inn.id).slice(0, 3);
  let curSq = [...sq2];
  const paid = [...free, ...outs.map(o => { const b = best("DEF", used, sellPrice(o), curSq.filter(i => i !== o)); used.push(b.id); curSq = curSq.map(i => i === o ? b.id : i); return { gw: g2, out: o, in: b.id }; })];
  const rich = D.players.filter(p => p.pos === "FWD" && !sq.includes(p.id)).sort((a, b) => b.price - a.price)[0];
  const cheapF = sq.filter(i => P[i].pos === "FWD").sort((a, b) => sellPrice(a) - sellPrice(b))[0];
  const broke = [{ gw: g, out: cheapF, in: rich.id }];
  setDrafts([{ id: "free", name: "Free", moves: free, ov: {}, mode: "balanced" }, { id: "paid", name: "Paid", moves: paid, ov: {}, mode: "balanced" },
             { id: "broke", name: "Broke", moves: broke, ov: {}, mode: "balanced" }]);
  let rows = tpRows();
  const hold = rows[0], R = k => rows.find(r => r.key === k);
  if (hold.sc.weeks.some(w => w.hits)) out.push("Hold has a hit");
  rows.filter(r => r.sc).forEach(r => {
    const sum = r.sc.weeks.reduce((a, w) => a + w.team.pts, 0), hits = r.sc.weeks.reduce((a, w) => a + w.hits, 0);
    if (!near(r.sc.tot, sum - 4 * hits)) out.push(`${r.name}: Net ${r.sc.tot} isn't the cells ${sum} minus 4 x ${hits} hits`);
    if (r.sc.weeks.length !== PG.length) out.push(`${r.name}: ${r.sc.weeks.length} cells for ${PG.length} GWs`);
  });
  const fr = R("d:free"), pd = R("d:paid"), bk = R("d:broke");
  if (fr.sc.weeks.some(w => w.hits)) out.push("free-transfer path took a hit");
  const pw = pd.sc.weeks.find(w => w.gw === g2);
  if (!(pw.n === 3 && pw.hits === 1)) out.push(`paid path GW${g2}: ${pw.n} moves, ${pw.hits} hits (expected 3 moves, 1 hit)`);
  if (!near(pd.sc.tot, pd.sc.weeks.reduce((a, w) => a + w.team.pts, 0) - 4)) out.push("paid path: the hit isn't taken exactly once");
  const want = Math.round((bank + sv.sell - inn.price) * 10) / 10, got = fr.sc.weeks[0].bank;
  if (!near(got, want)) out.push(`bank after selling ${P[sv.id].name}: ${got}, expected ${want} from his selling price ${sv.sell} (market ${P[sv.id].price})`);
  if (!bk.problems.length) out.push(`over-budget path (${P[rich.id].name} for ${P[cheapF.id].name}) isn't flagged`);
  // the table's own text: the gain column is Net minus Hold
  TP.sel = "hold"; TP.gw = null; S.pview = "compare"; setView("planner");
  document.querySelectorAll(".tp-row").forEach(tr => {
    const cells = tr.querySelectorAll("td"); if (cells.length < PG.length + 3) return;
    const net = +cells[PG.length].textContent, gain = cells[PG.length + 1].textContent.trim();
    if (gain === "—") return;
    const v = +gain.replace("−", "-").replace("±", "");
    if (Math.abs(v - (net - hold.sc.tot)) > 0.051) out.push(`row "${tr.querySelector(".tp-nm").textContent.trim()}": vs Hold ${gain} but Net ${net} − Hold ${hold.sc.tot.toFixed(1)}`);
  });
  // Opening a path may record review facts, but cannot edit any other saved field.
  const withoutReview = () => JSON.stringify(getDrafts().map(({review, ...d}) => d));
  const before = withoutReview();
  document.querySelector('[data-tpcell="d:paid|' + g2 + '"]').click();
  document.querySelector('[data-tprow="d:free"]').click();
  document.querySelector('[data-tpcell="hold|' + g + '"]').click();
  if (withoutReview() !== before) out.push("selecting cells changed the saved paths");
  if (!document.querySelector(".tp-strip")) out.push("selecting a cell didn't open the detail strip");
  // an invalid path can't be used
  const planBefore = JSON.stringify(SB.moves);
  document.querySelector('[data-tpuse="d:broke"]').click();
  if (JSON.stringify(SB.moves) !== planBefore) out.push("an over-budget path became the active plan");
  // Use plan: Your plan shows the same total, and the row is marked active
  for (const k of ["m:balanced", "d:paid", "d:free", "hold"]) {
    const r = tpRows().find(x => x.key === k); if (!r || !r.sc) continue;
    const b = document.querySelector(`[data-tpuse="${k}"]`); if (!b) { out.push(`${k}: no Use plan button`); continue; }
    b.click();
    if (k === "hold") {   // clearing moves takes a second tap
      if (!SB.moves.length) { out.push("Clear my plan cleared the moves without asking"); }
      document.querySelector('[data-tpuse="hold"]').click();
    }
    const a = scoreMoves(SB.moves).tot, row = tpRows().find(x => x.key === k);
    if (!near(a, r.sc.tot)) out.push(`Use plan on ${r.name}: Your plan totals ${a.toFixed(2)}, the table ${r.sc.tot.toFixed(2)}`);
    if (!row.active) out.push(`Use plan on ${r.name}: row isn't marked active`);
    if (!sameMoves(myTeam().score.weeks.length ? SB.moves : [], r.moves)) out.push(`Use plan on ${r.name}: This week doesn't follow it`);
  }
  // a saved path whose Net has moved by 0.5+ since it was saved is flagged; within 0.5 it isn't
  const ds0 = tpIds(getDrafts()), fi = ds0.findIndex(d => d.id === "free");
  ds0[fi] = { ...tpStamp(ds0[fi]) }; setDrafts(ds0);
  if (tpRows().find(r => r.key === "d:free").moved) out.push("a path saved on this forecast is flagged as moved");
  ds0[fi] = { ...ds0[fi], net: ds0[fi].net + 0.6 }; setDrafts(ds0);
  if (!tpRows().find(r => r.key === "d:free").moved) out.push("a path whose Net moved by 0.6 isn't flagged");
  // editing a saved path in Your plan: changes can be saved back to it
  setView("planner"); S.pview = "compare"; render();
  document.querySelector('[data-tpuse="d:free"]').click();
  S.pview = "edit"; render();
  if (!document.querySelector(".tp-editbar")) out.push("Your plan doesn't say which saved path it's editing");
  editPlan(() => SB.moves.splice(0, 1)); render();
  document.querySelector("[data-tpesave]")?.click();
  if (getDrafts().find(d => d.id === "free").moves.length !== 0) out.push("Save changes to path didn't save the edit back");
  S.pview = "compare"; tpEditing(null); setView("planner");
  // horizons
  for (const h of [3, 6]) { if (h > GWS.length) continue; setHorizon(h); const rr = tpRows(); if (rr.filter(r => r.sc).some(r => r.sc.weeks.length !== PG.length)) out.push(`${h}-GW horizon: rows don't all have ${PG.length} cells`); }
  setHorizon(5);
  // a path made for an older squad: no totals until recalculated
  const oldKey = `fpl.sb.${D.meta.team_id}.${D.meta.next_gw - 1}.1-2-3.drafts`;
  store.set(oldKey, [{ name: "Old", moves: [{ gw: D.meta.next_gw - 1, out: 1, in: 2 }, ...free], ov: {}, mode: "balanced" }]);
  setDrafts(getDrafts().filter(d => d.id !== "broke"));
  rows = tpRows(); const old = rows.find(r => r.kind === "old");
  if (!old) out.push("a path from an older squad wasn't shown"); else if (old.sc) out.push("a path from an older squad shows totals");
  setView("planner");
  document.querySelector('[data-tprecalc]')?.click();
  const rec = getDrafts().find(d => d.name === "Old");
  if (!rec) out.push("recalculating an older path didn't add it"); else if (rec.moves.length !== 1) out.push(`recalculated path kept ${rec.moves.length} moves, expected 1 (the past-GW move dropped)`);
  if ((store.get(oldKey) || []).length) out.push("the older path wasn't removed after recalculating");
  // missing model plan: no numbers in its place
  const keep = { ...D.plans }; Object.keys(D.plans).forEach(k => delete D.plans[k]);
  _pv = { key: "", res: {} };
  const mb = tpRows().find(r => r.key === "m:balanced");
  if (!mb || mb.sc || !mb.missing) out.push("missing model plan still shows numbers");
  Object.assign(D.plans, keep); _pv = { key: "", res: {} };
  // Optimise: a new path, others untouched; an impossible one fails and changes nothing
  setDrafts(getDrafts().slice(0, 1)); TP.sel = "hold"; TP.mode = "balanced";
  const keepPaths = JSON.stringify(getDrafts());
  await tpOptimise();
  const after = getDrafts();
  if (after.length !== 2 || JSON.stringify(after.slice(0, 1)) !== keepPaths) out.push(`Optimise from Hold: ${TP.msg}`);
  const club = D.players.filter(p => !sq.includes(p.id) && p.team === D.players.find(q => !sq.includes(q.id)).team).slice(0, 4).map(p => p.id);
  const rulesKeep = JSON.parse(JSON.stringify(SB.rules));
  SB.rules.locked = club; TP.sel = "hold";
  const keep2 = JSON.stringify(getDrafts());
  await tpOptimise();
  if (!/^Optimise failed/.test(TP.msg)) out.push(`impossible locks: expected a failure message, got "${TP.msg}"`);
  if (JSON.stringify(getDrafts()) !== keep2) out.push("a failed Optimise changed the saved paths");
  SB.rules = rulesKeep; store.set(oldKey, null); setDrafts([]);
  return out;
}"""


# Deterministic GW10 fixture. Use the real scorer, path activation, Re-plan and sync reader.
# The isolated page closes after this check. No plan is written to GitHub.
COMPLETE_PLAN = r"""async () => {
  const errors = [], check = (ok, msg) => { if (!ok) errors.push(msg); };
  syncPush = () => {}; render = () => {}; setSyncMsg = () => {};
  const positions = ["GKP","DEF","DEF","DEF","MID","MID","MID","MID","FWD","FWD","FWD","GKP","DEF","DEF","MID"];
  const players = positions.map((pos, i) => ({ id: i+1, pos, team: i+1, price: 5, status: "a", nailed: 100,
    xp: { 10: [12,12,10,10,10,10,10,10,10,10,10,0,0,0,0][i] } }));
  P = Object.fromEntries(players.map(p => [p.id,p]));
  T = Object.fromEntries(players.map(p => [p.team, { short: "T", fx: {} }]));
  GWS = PG = [10]; S.mode = "balanced";
  D = { players, meta: { team_id: "regression", next_gw: 10, built: "fixture" }, plans: {},
    squad: players.map(p => ({ id: p.id, sell: 5 })), manager: { bank: 0, free_transfers: 1 } };
  loadSandbox();
  const sq = squadAt(10), xi = sq.slice(0,11), bench = sq.slice(11);
  const solved = { 10: { sq, xi, cap: 1, vice: 4, bench } };
  SB.ov = { 10: { cap: 3, vice: 2 } }; SB.solved = { 10: { sq, xi, cap: 2 } };
  tpEditing("previous");
  const previous = JSON.stringify(completePlan());
  const score = () => scoreMoves(SB.moves);
  check(score().tot === 124 && score().weeks[0].team.cap === 3, "fixture should start on 124 with captain 3");
  const draft = { id: "path", name: "Path", moves: [], solved, mode: "balanced", ov: {} };
  setDrafts([draft]);
  tpActivate({ ...draft, kind: "model", pk: "best" });
  const team = score().weeks[0].team;
  check(score().tot === 126 && team.cap === 1 && team.vice === 4 && S.mode === "balanced"
    && !Object.keys(SB.ov).length, "Use plan did not apply 126, captain 1 and the path's vice");
  undoPlan();
  check(JSON.stringify(completePlan()) === previous && tpEditing() === "previous"
    && score().tot === 124 && score().weeks[0].team.cap === 3, "Undo did not restore the complete 124-point plan");
  tpActivate({ ...draft, kind: "draft", key: "d:path", d: draft });
  check(tpEditInfo().same, "a freshly applied path should match its saved state");
  optimiseMoves = async () => ({ moves: [], solved: { 10: { ...solved[10], xi: [...xi.slice(0,10),15], bench: [12,13,14,11] } } });
  await runReplan();
  check(!tpEditInfo().same && tpEditBar().includes("data-tpesave"), "XI-only Re-plan did not offer Save changes");
  SB.solved = { 10: { ...solved[10], cap: 2 } };
  check(!tpEditInfo().same && tpEditBar().includes("data-tpesave"), "captain-only change did not offer Save changes");
  P[16] = { ...P[1], id: 16 };
  SB.moves = [{ gw: 10, out: 1, in: 16 }]; rememberPlan();
  D.meta.next_gw = 11; GWS = PG = [11]; loadSandbox(); undoPlan();
  check(!SB.prev && !SB.moves.length, "GW10 Undo survived the GW11 deadline");

  const legacy = { moves: [{ gw: 11, out: 1, in: 16 }], source: "custom", updated: Date.now()+1000, ov: { 11: { cap: 3 } },
    drafts: [{ id: "old", name: "Old path", moves: [] }] };
  syncGet = async () => ({ doc: { plans: { [sbKey()]: legacy } } });
  await syncPull();
  check(SB.updated === legacy.updated && SB.moves[0]?.in === 16 && SB.ov[11]?.cap === 3 && SB.solved === null
    && getDrafts()[0]?.id === "old", "legacy synced plan or draft did not load");
  legacy.mode = "balanced"; legacy.updated++;
  await syncPull();
  check(S.mode === "balanced" && store.get(sbKey()).mode === "balanced", "synced plan mode did not persist locally");
  return errors;
}"""


def check_tpaths(browser, url):
    ctx = browser.new_context(service_workers="block")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(f"transfer paths uncaught: {e}"))
    page.goto(f"{url}#planner")
    page.wait_for_selector(".view-planner", timeout=20000)
    try:
        out = page.evaluate(TPATHS)
        out += page.evaluate(COMPLETE_PLAN)
    except Exception as e:
        out = [f"transfer paths check crashed: {e}"]
    ctx.close()
    return out + errs


def check_lineup(browser, url):
    out = []
    ctx = browser.new_context(service_workers="block")
    ctx.add_init_script("localStorage.setItem('fpl.lineup', 'kits')")   # someone who had the retired Kits style saved
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(f"lineup uncaught: {e}"))
    page.goto(f"{url}#week")
    page.wait_for_selector(".home")
    page.wait_for_load_state("networkidle")
    # Home opens on Current GW during matches. These assertions exercise the projected XI.
    page.click("#hometab-next")
    page.wait_for_selector(".home-next .pitchwrap")
    if not page.locator(".pitchwrap.lu-cards").count():
        out.append("the lineup isn't Cards with the retired Kits style saved")
    if page.locator("[data-lineup]").count():
        out.append("the retired Cards | Kits switch is still on the page")
    slots = page.evaluate("[...document.querySelectorAll('.lu-bench .lu-slot')].map(x => x.textContent)")
    if slots != ["GK", "1", "2", "3"]:
        out.append(f"bench slots read {slots}, expected GK, 1, 2, 3")
    chk = page.evaluate("""() => {
      const out = [], g = D.meta.next_gw, t = withPlan(homeTeam().plan, myTeam), card = id => document.querySelector(`.view-week .pitch [data-p="${id}"]`);
      t.xi.forEach(i => { const n = fxFor(P[i].team, g).length, c = card(i).querySelectorAll('.lu-sub .fdr').length;
        if (c !== Math.max(1, n)) out.push(`${P[i].name}: ${c} fixture chips for ${n} fixtures`); });
      if (document.querySelector('.view-week .lu-run, .view-week .lu-price')) out.push("Home shows the Planner's run or prices");
      const x2 = [...document.querySelectorAll('.view-week .lu-mult')].map(e => e.closest('[data-p]').dataset.p);
      if (x2.length !== 1 || +x2[0] !== t.cap) out.push(`×2 shown on ${x2.length} cards, expected only the captain`);
      // a double and a blank
      const a = t.xi.find(i => P[i].pos !== 'GKP'), b = t.xi.find(i => P[i].team !== P[a].team && P[i].pos !== 'GKP');
      const keepA = T[P[a].team].fx[g], keepB = T[P[b].team].fx[g];
      T[P[a].team].fx[g] = []; T[P[b].team].fx[g] = [...keepB, { opp: Object.keys(T).map(Number).find(x => x !== P[b].team && x !== P[a].team), home: false, fdr: 4 }];
      render();
      if (!/No match/.test(card(a).querySelector('.lu-sub').textContent)) out.push("a blank gameweek doesn't say No match");
      if (card(b).querySelectorAll('.lu-sub .fdr').length !== 2) out.push("a double gameweek doesn't show two chips");
      T[P[a].team].fx[g] = keepA; T[P[b].team].fx[g] = keepB; render();
      return out; }""")
    out += chk
    page.evaluate("() => { S.pview = 'mine'; setView('planner'); }")
    page.wait_for_selector(".view-planner .pitchwrap")
    if not page.locator(".view-planner .lu-run").count() or page.locator(".view-planner .lu-price").count():
        out.append("My team should show the run but no prices")
    # the prices show once you edit (FL-368: Build is part of My team)
    page.evaluate("() => document.querySelector('.view-planner [data-sbp]').click()")
    page.click("[data-rbout]")
    page.wait_for_selector(".view-planner .lu-price")
    bad = page.evaluate("""() => [...document.querySelectorAll('.view-planner .lu-pc')].filter(c => {
      const id = +(c.dataset.sbp || c.dataset.p), owned = D.squad.some(s => s.id === id), want = owned ? `Sell ${money(sellPrice(id))}` : `Buy ${money(P[id].price)}`;
      return c.querySelector('.lu-price')?.textContent !== want; }).map(c => c.getAttribute('aria-label').split(',')[0])""")
    if bad:
        out.append(f"The draft's prices don't match the selling-price rule: {bad[:3]}")
    page.wait_for_selector(".view-planner .pitchwrap")
    if not page.locator(".view-planner .pitchwrap.lu-cards").count():
        out.append("the Planner's lineup isn't Cards")
    page.reload()
    page.wait_for_selector(".pitchwrap")
    # Current GW: the captain's number is his points times the armband, once
    # Switch with the tab, as a visitor does. Setting S.home directly here (the page was reloaded on the Planner, so Home
    # hasn't drawn yet) is replaced by the saved choice ("next", clicked above) when Home first syncs to the gameweek
    # phase (#347), and Current GW never appears.
    page.evaluate("() => setView('week')")
    page.click("#hometab-current")
    page.wait_for_selector(".home-current")
    cap = page.evaluate("""() => { const s = liveState(); if (!s) return null; const r = s.capOut ? s.vice : s.cap; if (!r) return null;
      const el = document.querySelector(`.pitch [data-p="${r.id}"] .xp`); return el ? [el.textContent, r.live, s.mult(r)] : null; }""")
    if page.locator(".home-current .lu-mult").filter(has_not_text="C ×").count():
        out.append("Current GW marks ×2 on a number that already includes the armband")
    if cap and cap[0] not in ("–", str(cap[1] * cap[2])):
        out.append(f"captain card shows {cap[0]}, expected {cap[1]} x {cap[2]} = {cap[1] * cap[2]}")
    ctx.close()
    # storage blocked: Cards, no error
    ctx = browser.new_context(service_workers="block")
    ctx.add_init_script("Storage.prototype.getItem = () => { throw new Error('blocked'); }; Storage.prototype.setItem = () => { throw new Error('blocked'); };")
    page = ctx.new_page()
    page.on("pageerror", lambda e: errs.append(f"lineup (storage blocked) uncaught: {e}"))
    page.goto(f"{url}#week")
    page.wait_for_selector(".home")
    page.wait_for_load_state("networkidle")
    if not page.locator(".pitchwrap.lu-cards").count():
        out.append("with storage blocked the lineup isn't Cards")
    ctx.close()
    return out + errs


def check_sp_tags(page):
    """Set-piece tags (S4): FPL's taker order shows as one tag on player lists, even where only 2 other tags fit."""
    r = page.evaluate("""() => {
      const tagText = p => { const d = document.createElement("div"); d.innerHTML = playerTags(p, 2); return d.textContent; };
      const find = f => D.players.find(f);
      const cases = [
        [find(p => p.sp?.pen === 1), "Pens"], [find(p => p.sp?.pen === 2), "2nd on pens"],
        [find(p => p.sp?.cor === 1), "Corners"], [find(p => p.sp?.fk === 1), "FKs"]];
      const none = find(p => !p.sp || (!p.sp.pen && !p.sp.cor && !p.sp.fk));
      return { cases: cases.filter(([p]) => p).map(([p, want]) => ({ name: p.name, want, got: tagText(p) })),
               none: none ? { name: none.name, got: tagText(none) } : null,
               missing: cases.filter(([p]) => !p).map(([, w]) => w) };
    }""")
    fails = [f"Set-piece tag: {c['name']} should show '{c['want']}' (tags: {c['got'] or 'none'})"
             for c in r["cases"] if c["want"] not in c["got"]]
    if r["none"] and any(w in r["none"]["got"] for w in ("Pens", "Corners", "FKs")):
        fails.append(f"Set-piece tag: {r['none']['name']} has no FPL duty but shows one ({r['none']['got']})")
    if r["missing"]:
        print(f"  (set-piece tags: no player in this build for {', '.join(r['missing'])}, not checked)")
    return fails


def check_news_escaped(page):
    """FPL's news note is shown as text, never read as HTML, in the Planner's transfer reasons (whyOut)."""
    r = page.evaluate("""() => {
      const p = D.players.find(x => P[x.id]) , keep = { st: p.status, news: p.news };
      p.status = "d"; p.news = '<img src=x data-bad="1">Knock & <b>doubt</b>';
      const html = whyOut(p.id, PG[0]);
      const box = document.createElement("div"); box.innerHTML = html;
      Object.assign(p, { status: keep.st, news: keep.news });
      return { tags: box.querySelectorAll("img, b").length, text: box.textContent };
    }""")
    fails = []
    if r["tags"]:
        fails.append(f"News text: the note was read as HTML in transfer reasons ({r['tags']} tags made)")
    if "<img" not in r["text"] or "Knock & " not in r["text"]:
        fails.append(f"News text: the note wasn't shown as written ({r['text'][:80]})")
    return fails


def check_uplift(page):
    """K1: the squad rating's "With your plan" figure is the squad after the plan's moves, scored like the rating
    (best XI + captain, minus 4 a hit), and with no moves it equals the squad as it stands."""
    r = page.evaluate("""() => {
      const keep = SB.moves.slice(), out = {};
      SB.moves = []; RATE.key = ""; const a = squadRatingData();
      out.none = a ? { same: a.plan.score === a.score && Math.abs(a.plan.pts - a.mine) < 1e-9, moves: a.plan.moves.length } : null;
      const rec = recommendedPlan();
      const mv = rec ? planMoves(D.plans[rec]) : [];
      SB.moves = mv; RATE.key = ""; const b = squadRatingData();
      if (b && mv.length) {
        const gws = b.gws; let ft = Math.min(5, D.manager.free_transfers), pts = 0;
        gws.forEach(g => { const n = mv.filter(m => m.gw === g).length, h = Math.max(0, n - ft); ft = n > ft ? 1 : Math.min(5, ft - n + 1);
          pts += bestXI(squadAt(g, mv), g, null).pts - 4 * h; });
        out.plan = { got: b.plan.pts, want: pts, moves: b.plan.moves.length };
        // the full rating moved from Home to Planner → My team (Home keeps a one-line summary linking to it)
        S.pview = "plan"; setView("planner");
        out.shown = !!document.querySelector(".rate-uplift") && document.querySelector(".rating").textContent.includes(b.score + " → " + b.plan.score);
      }
      SB.moves = keep; RATE.key = ""; render();
      return out;
    }""")
    fails = []
    if r.get("none") and (not r["none"]["same"] or r["none"]["moves"]):
        fails.append(f"Uplift: with no moves the plan figure differs from the squad ({r['none']})")
    if r.get("plan"):
        if abs(r["plan"]["got"] - r["plan"]["want"]) > 1e-6:
            fails.append(f"Uplift: plan points {r['plan']['got']:.2f}, expected {r['plan']['want']:.2f}")
        if not r.get("shown"):
            fails.append("Uplift: the 'score to score with plan' line isn't shown on Planner → My team")
    else:
        print("  (uplift: the recommended plan has no moves this build; only the no-moves case checked)")
    return fails


def check_one_scale(page):
    """U1: every verdict on Home's decision cards and the Planner's captain table uses Strong / Marginal / Coin flip
    (whose pick it is, "Your pick" / "Optimiser's pick", is the only other label). "Field's pick" is a tag beside it."""
    r = page.evaluate("""() => {
      const SCALE = ["Strong", "Marginal", "Coin flip"], WHO = ["Your pick", "Optimiser's pick"];
      S.home = "next"; setView("week");
      const cards = [...document.querySelectorAll(".dcard .pillwrap")].map(w => [...w.querySelectorAll(".pill")].map(x => x.textContent));
      const bad = cards.filter(p => !SCALE.includes(p[0]) || p.slice(1).some(t => t !== "Field's pick"));
      // the lineup verdict follows the bench gap on the one-week scale (CUT_WEEK, FL-127)
      return { n: cards.length, bad, cards };
    }""")
    fails = []
    if r["n"] != 3:
        fails.append(f"One scale: expected 3 decision cards on Home, found {r['n']}")
    fails += [f"One scale: a Home card shows {b} (only Strong / Marginal / Coin flip, plus a Field's pick tag)" for b in r["bad"]]
    for gap, want in ((1.2, "Coin flip"), (1.7, "Marginal"), (2.2, "Strong")):
        got = page.evaluate(f"verdict({gap}, ...CUT_WEEK).t")
        if got != want:
            fails.append(f"One scale: a {gap}-point lineup/captain gap reads {got}, expected {want}")
    return fails


def check_move_reason(page):
    """U2: each move planned for the next GW has a one-line reason on Home's Transfers card: the players' own xP over the
    plan length and the money, from your real selling price."""
    r = page.evaluate("""() => {
      const keep = { moves: SB.moves.slice(), src: SB.source, solved: SB.solved }, g = D.meta.next_gw, sq = squadAt(g);
      const out = sq.find(i => P[i].pos === "MID");
      const inn = D.players.filter(p => p.pos === "MID" && !sq.includes(p.id) && p.price <= sellPrice(out) + D.manager.bank).sort((a, b) => b.xp5 - a.xp5)[0].id;
      SB.moves = [{ gw: g, out, in: inn }]; SB.solved = null; S.home = "next"; setView("week");
      const li = document.querySelector(".dc-moves li .dc-why");
      const d = xpFrom(inn, g, PG.length) - xpFrom(out, g, PG.length), cash = Math.round((sellPrice(out) - P[inn].price) * 10) / 10;
      const res = { text: li ? li.textContent : null, want: [P[inn].name, sgn(d), P[out].name, cash > 0 ? "frees" : cash < 0 ? "costs" : "same money"] };
      Object.assign(SB, keep); render();
      return res;
    }""")
    if r["text"] is None:
        return ["Move reason: no one-line reason under a planned move on Home"]
    missing = [w for w in r["want"] if w not in r["text"]]
    return [f"Move reason: '{r['text']}' is missing {missing}"] if missing else []


def check_plan_expiry(page):
    """D4: a saved path that relies on a player who has since become doubtful, or whose club now blanks, shows Review
    with the changes listed; Mark as reviewed clears it; a path saved before this was recorded shows no flag."""
    r = page.evaluate("""() => {
      const keepD = getDrafts(), out = {};
      const g = PG[0], g2 = PG[1], sq = squadAt(g);
      const o = sq.find(i => P[i].pos === "MID"), inn = D.players.filter(p => p.pos === "MID" && !sq.includes(p.id) && p.status === "a" && fxFor(p.team, g2).length === 1)[0];
      const d = tpStamp({ id: "exp", name: "Expiry test", moves: [{ gw: g, out: o, in: inn.id }], ov: {}, mode: "balanced", saved: Date.now() });
      out.clean = tpChanges(d).worse.length;
      const keepP = { st: inn.status, ch: inn.chance }, keepFx = T[inn.team].fx[g2];
      inn.status = "d"; inn.chance = 25; T[inn.team].fx[g2] = [];
      const ch = tpChanges(d);
      out.worse = ch.worse;
      setDrafts([d]); TP.sel = "d:exp"; TP.gw = g; S.view = "planner"; S.pview = "compare"; render();
      out.pill = !!document.querySelector(".tp-review");
      out.box = document.querySelector(".tp-review-box")?.textContent || "";
      document.querySelector("[data-plan-reviewed]")?.click();
      out.cleared = !(tpChanges(getDrafts()[0])?.worse.length) && !document.querySelector(".tp-review");
      const old = { ...d }; delete old.deps;
      out.oldFlag = tpChanges(old);
      Object.assign(inn, { status: keepP.st, chance: keepP.ch }); T[inn.team].fx[g2] = keepFx;
      setDrafts(keepD); render();
      return { ...out, name: inn.name, g2 };
    }""")
    fails = []
    if r["clean"]:
        fails.append(f"Plan expiry: a just-saved path already shows {r['clean']} change(s)")
    if not any("25%" in w for w in r["worse"]):
        fails.append(f"Plan expiry: {r['name']} going to 25% wasn't flagged ({r['worse']})")
    if not any(f"GW{r['g2']} now a blank" in w for w in r["worse"]):
        fails.append(f"Plan expiry: a new blank in GW{r['g2']} wasn't flagged ({r['worse']})")
    if not r["pill"] or "What changed?" not in r["box"]:
        fails.append("Plan expiry: the Review pill or the change list isn't shown in Transfer paths")
    if not r["cleared"]:
        fails.append("Plan expiry: Mark as reviewed didn't clear the flag")
    if r["oldFlag"] is not None:
        fails.append("Plan expiry: a path saved before this was recorded shows a flag")
    return fails


def check_fixture_horizon(page):
    """C5: Fixtures reaches the rest of the season with FPL difficulty, marks estimated cells past the model's weeks,
    counts matches in Difficulty mode and sorts by Avg, total or team."""
    r = page.evaluate("""() => {
      const keep = { v: S.view, m: S.fxMode, n: S.fxN, s: S.fxSort }, out = {};
      S.view = "fixtures"; S.fxMode = "fdr"; S.fxN = "all"; S.fxSort = "avg"; render();
      const heads = [...document.querySelectorAll(".fixtures thead th")].map(h => h.textContent.trim());
      const gwHeads = heads.filter(h => /^GW[0-9]+$/.test(h));
      const last = Math.max(...Object.values(T).flatMap(t => (t.far || []).map(f => f[0])));
      out.gws = [gwHeads[0], gwHeads[gwHeads.length - 1], gwHeads.length, "GW" + GWS[0], "GW" + last, last - GWS[0] + 1];
      out.matchesCol = heads.includes("Matches");
      const rowMatches = [...document.querySelectorAll(".fixtures tbody tr")].map(tr => +tr.children[2].textContent);
      out.matchesOk = rowMatches.every(x => x > 0);
      S.fxMode = "att"; render();
      out.est = document.querySelectorAll(".fixtures .fx-est").length;
      out.estInModelWeeks = [...document.querySelectorAll(".fixtures tbody tr:first-child td.fxc")].slice(0, GWS.length).some(td => td.querySelector(".fx-est"));
      S.fxSort = "team"; render();
      // The full name, which the page sorts by. Since FL-193 the cell also holds a short code (.fx-short) after it.
      const names = [...document.querySelectorAll(".fixtures tbody .fx-club .fx-full")].map(x => x.textContent);
      out.sortedTeam = names.join("|") === [...names].sort((a, b) => a.localeCompare(b)).join("|");
      S.fxSort = "total"; render();
      const tots = [...document.querySelectorAll(".fixtures tbody tr")].map(tr => +tr.children[3].textContent);
      out.sortedTotal = tots.every((x, k) => k === 0 || tots[k - 1] >= x);
      Object.assign(S, { view: keep.v, fxMode: keep.m, fxN: keep.n, fxSort: keep.s }); render();
      return out;
    }""")
    f, g = [], r["gws"]
    if g[0] != g[3] or g[1] != g[4] or g[2] != g[5]:
        f.append(f"Fixture horizon: Rest of season shows {g[0]}–{g[1]} ({g[2]} GWs), expected {g[3]}–{g[4]} ({g[5]})")
    if not r["matchesCol"] or not r["matchesOk"]:
        f.append("Fixture horizon: Difficulty mode has no Matches column, or a team shows no matches")
    if not r["est"] or r["estInModelWeeks"]:
        f.append(f"Fixture horizon: estimate marking wrong ({r['est']} estimated cells; any in the model's weeks: {r['estInModelWeeks']})")
    if not r["sortedTeam"] or not r["sortedTotal"]:
        f.append(f"Fixture horizon: sorting by team ({r['sortedTeam']}) or total ({r['sortedTotal']}) doesn't order the rows")
    return f


def check_sw(browser, url):
    ctx = browser.new_context(service_workers="allow")
    page = ctx.new_page()
    page.goto(url)
    page.wait_for_function("() => navigator.serviceWorker.controller !== null", timeout=20000)
    page.evaluate("() => fetch('data.json?t=' + Date.now(), { cache: 'no-store' })")   # a good copy in the cache
    # the cache write happens after the response is handed back, so wait for it (up to 10 s)
    good = page.evaluate("""async () => {
      for (let n = 0; n < 50; n++) { const r = await caches.match('data.json'); if (r) return (await r.json()).meta.built; await new Promise(f => setTimeout(f, 200)); }
      return null;
    }""")
    fails = []
    if not good:
        fails.append("Service worker: no offline copy of data.json after a good load")
    # the server now fails; the service worker sees a 500 (routes apply to its requests too)
    ctx.route("**/data.json*", lambda route: route.fulfill(status=500, body="server error"))
    got = page.evaluate("async () => { const r = await fetch('data.json?t=' + Date.now(), { cache: 'no-store' }); return { s: r.status, built: r.ok ? (await r.json()).meta.built : null }; }")
    page.wait_for_timeout(1000)   # give a (wrong) cache write time to land before looking
    kept = page.evaluate("async () => { const r = await caches.match('data.json'); return r ? { s: r.status, built: r.ok ? (await r.json()).meta.built : null } : null; }")
    if good and (not kept or kept["s"] != 200 or kept["built"] != good):
        fails.append(f"Service worker: a 500 replaced the offline copy (now {kept})")
    if good and (got["s"] != 200 or got["built"] != good):
        fails.append(f"Service worker: a 500 wasn't answered from the offline copy (page got {got})")
    ctx.close()
    return fails


def check_vs_model(page):
    """F1d: You vs the model shows, for every finished week, your after-hits points and the model's target exactly as
    the data has them, the right result word, 11 players on each pitch, and the assumed note only on assumed weeks.
    No vs_model in the data: the empty state must show instead."""
    r = page.evaluate("""() => {
      const V = D.vs_model, out = [];
      setView("vsmodel");
      if (!V || !V.weeks || !V.weeks.length) return document.querySelector(".view-vsmodel .state") ? [] : ["no data but no empty state"];
      const word = { W: "Win", D: "Draw", L: "Defeat" };
      // F1e streak card: headline run, one circle per week (+ "?" for the week to come), record, wildcards held
      const head = document.querySelector(".vm-run b")?.textContent.trim();
      const wantHead = V.run ? `${V.run} win${V.run === 1 ? "" : "s"} in a row` : "No winning run";
      if (head !== wantHead) out.push(`streak says '${head}', data run ${V.run}`);
      const dots = [...document.querySelectorAll(".vm-dot .vm-l")].map(d => d.textContent.trim());
      const wantDots = V.weeks.map(w => w.res).concat(V.next && V.next.gw ? ["?"] : []);
      if (dots.join() !== wantDots.join()) out.push(`circles ${dots} but data ${wantDots}`);
      const rec = [...document.querySelectorAll(".vm-rec b")].map(b => +b.textContent);
      if (rec.join() !== [V.record.W, V.record.D, V.record.L].join()) out.push(`record shows ${rec}, data ${JSON.stringify(V.record)}`);
      if (document.querySelectorAll(".vm-wc.on").length !== V.held) out.push(`wildcards shown don't match ${V.held} held`);
      for (const w of V.weeks) {
        S.vmgw = String(w.gw); render();
        const nums = [...document.querySelectorAll(".vm-score .vm-side b")].map(b => b.textContent.trim());
        if (nums[0] !== String(w.you_net) || nums[1] !== String(w.target.par)) out.push(`GW${w.gw}: shows ${nums} but data has ${w.you_net} v ${w.target.par}`);
        const res = document.querySelector(".vm-res")?.textContent.trim();
        if (res !== word[w.res]) out.push(`GW${w.gw}: result says ${res}, data ${w.res}`);
        const xi = [...document.querySelectorAll(".vm-cols .pitch")].map(p => p.querySelectorAll(".lu-pc").length);
        if (xi.length !== 2 || xi.some(n => n !== 11)) out.push(`GW${w.gw}: pitches have ${xi} players`);
        if (!!document.querySelector(".vm-assumed") !== !!w.target.assumed) out.push(`GW${w.gw}: assumed note ${w.target.assumed ? "missing" : "shown wrongly"}`);
      }
      if (V.next && V.next.target) {
        S.vmgw = "n" + V.next.gw; render();
        const par = document.querySelectorAll(".vm-score .vm-side b")[1]?.textContent.trim();
        // FL-109: the week to come has no score to beat until it is played (par null, shown as a dash)
        const wantPar = V.next.target.par == null ? "–" : String(V.next.target.par);
        if (par !== wantPar) out.push(`next GW: target shows ${par}, data ${V.next.target.par}`);
      }
      S.vmgw = null; setView("planner");
      return out;
    }""")
    return [f"You vs the model: {x}" for x in r]


def check_review_no_forecast(page):
    """F1f: a gameweek with no forecast saved before its deadline shows "no saved forecast" in Review, with no xP on its
    cards and no decision grade; weeks with a saved forecast keep theirs."""
    r = page.evaluate("""() => {
      const R = D.review, out = [];
      if (!R || !R.weeks) return out;
      const none = R.weeks.filter(w => w.proj_src === "none" && w.team), saved = R.weeks.filter(w => w.proj_src === "snapshot" && w.team);
      for (const w of none.slice(0, 1).concat(saved.slice(-1))) {
        S.revGw = w.gw; setView("review");
        const meta = [...document.querySelectorAll(".pc.past .pc-meta")].map(m => m.textContent);
        const note = [...document.querySelectorAll(".view-review .panel")].find(p => p.querySelector("[data-revgw]"))?.textContent || "";
        if (w.proj_src === "none") {
          if (meta.some(t => t.includes("xP"))) out.push(`GW${w.gw}: cards show xP with no saved forecast`);
          if (!/no saved forecast/i.test(note)) out.push(`GW${w.gw}: doesn't say "no saved forecast"`);
        } else if (!meta.some(t => t.includes("xP"))) out.push(`GW${w.gw}: saved forecast but no xP on the cards`);
      }
      if (R.weeks.some(w => w.proj_src === "none" && w.decision)) out.push("a week with no saved forecast is graded");
      setView("planner");
      return out;
    }""")
    return [f"Review: {x}" for x in r]


def check_journal(page):
    """D5a: the journal panel shows one row per move in each group exactly as the data has them, and a week with no
    entry says why instead of drawing nothing. Uses a made-up entry built from next week's suggestion, because the first
    real entry only exists once a deadline with a saved snapshot has passed."""
    r = page.evaluate("""() => {
      const out = [], V = D.vs_model, J = D.journal;
      if (!J) return ["no journal in the data"];
      setView("vsmodel");
      if (V && V.weeks && V.weeks.length) {
        S.vmgw = String(V.weeks[0].gw); render();
        const p = document.querySelector(".j-panel");
        if (!p) out.push("no journal panel"); else if (!J.weeks.some(e => e.gw === V.weeks[0].gw) && !/No entry|saved/.test(p.textContent)) out.push("empty week doesn't say why");
      }
      const t = V && V.next && V.next.target;
      if (t && t.out.length) {
        const keep = J.weeks, row = id => ({ xp1: 1, xp5: 5, start: 0.9, xmin: 80, status: "a", chance: null, fx: [], absent: false });
        const mv = t.out.map((o, k) => [o, t.in[k]]), players = {};
        mv.flat().concat([t.captain]).forEach(i => players[i] = row(i));
        J.weeks = [{ gw: V.next.gw, chip: null, hits: 0, you: { moves: mv.slice(0, 1), captain: t.captain },
          model: { plan: t.plan, moves: mv, hits: 0, captain: t.captain }, both: mv.slice(0, 1), yours: [], skipped: mv.slice(1), players }];
        S.vmgw = "n" + V.next.gw; render();
        const counts = [...document.querySelectorAll(".j-grp")].map(g => g.querySelectorAll(".j-row").length);
        const want = [1, 0, mv.length - 1];
        if (counts.join() !== want.join()) out.push(`groups show ${counts}, data ${want}`);
        J.weeks = keep;
      }
      S.vmgw = null; setView("planner");
      return out;
    }""")
    return [f"Journal: {x}" for x in r]


def check_reasons(page):
    """D5b: a Why not? saved from the dialog shows on the move, survives a reload from storage, never runs a note as
    HTML, and sync merges item by item with the newest edit winning."""
    r = page.evaluate("""() => {
      const out = [], V = D.vs_model, t = V && V.next && V.next.target;
      if (!t || !t.out.length) return out;
      const keep = JSON.stringify(REASONS), g = V.next.gw, o = t.out[0], i = t.in[0];
      REASONS.items = {}; S.vmgw = "n" + g; setView("vsmodel");
      const b = document.querySelector(`[data-reason="${g}:${o}:${i}:whynot"]`);
      if (!b) { out.push("no Why not? on the week to come"); return out; }
      b.click();
      document.querySelector('#dlgBody [data-rtag="fixtures"]').click();
      document.querySelector("#rsNote").value = '<img src=x onerror="window.__xss=1">';
      document.querySelector("#rsSave").click();
      const shown = document.querySelector(`[data-reason="${g}:${o}:${i}:whynot"]`);
      if (!shown || !/Fixtures/.test(shown.textContent)) out.push("saved reason not shown on the move");
      if (shown && shown.querySelector("img")) out.push("note was drawn as HTML");
      if (window.__xss) out.push("note ran as script");
      if (!(JSON.parse(localStorage.getItem("fpl.reasons")).items[`${g}:${o}-${i}`] || {}).tags?.includes("fixtures")) out.push("not saved to storage");
      const k = `${g}:${o}-${i}`, mine = REASONS.items[k];
      mergeReasons({ items: { [k]: { ...mine, tags: ["gut"], t: mine.t - 1000 } } });
      if (REASONS.items[k].tags[0] !== "fixtures") out.push("an older synced copy overwrote a newer edit");
      mergeReasons({ items: { [k]: { ...mine, tags: ["gut"], t: mine.t + 1000 }, "1:2-3": { gw: 1, out: 2, in: 3, tags: ["price"], t: 5 } } });
      if (REASONS.items[k].tags[0] !== "gut" || !REASONS.items["1:2-3"]) out.push("a newer synced copy wasn't taken");
      Object.assign(REASONS, JSON.parse(keep)); store.set("fpl.reasons", REASONS);
      if ($("#dlg").open) $("#dlg").close();
      S.vmgw = null; setView("planner");
      return out;
    }""")
    return [f"Reasons: {x}" for x in r]


def check_journal_summary(page):
    """D5d: with no results the summary says when it starts; with results it adds each group and each reason exactly,
    with "+" meaning the call paid off (a skipped suggestion that lost points counts as + for you)."""
    r = page.evaluate(r"""() => {
      const out = [], J = D.journal, V = D.vs_model;
      if (!J) return out;
      const keepW = J.weeks, keepR = JSON.stringify(REASONS);
      J.weeks = []; setView("vsmodel");
      if (!/starts once/.test(document.querySelector(".j-sum")?.textContent || "")) out.push("empty summary doesn't say when it starts");
      const row = { xp1: 1, xp5: 5, start: 0.9, xmin: 80, status: "a", chance: null, fx: [], absent: false, xp: [1, 1, 1, 1, 1] };
      const chk = (st, m) => ({ started: st, mins: m, start_chance: 0.9, xmin: 80 });
      const mv = (o, i, gain) => ({ out: o, in: i, out_pts: 2, in_pts: 2 + gain, gain, proj_gain: 1, check: { in: chk(gain > 0, gain > 0 ? 90 : 0), out: chk(true, 90) } });
      J.weeks = [{ gw: 90, chip: null, hits: 0, you: { moves: [[1, 2], [3, 4]], captain: 2 }, model: { plan: "best", moves: [[1, 2], [5, 6]], hits: 0, captain: 2 },
        both: [[1, 2]], yours: [[3, 4]], skipped: [[5, 6]], players: { 1: row, 2: row, 3: row, 4: row, 5: row, 6: row },
        outcome: { gws: [90], of: 5, moves: { "1-2": mv(1, 2, 3), "3-4": mv(3, 4, 6), "5-6": mv(5, 6, -4) }, captain: null } }];
      REASONS.items = {}; setReason(90, 3, 4, "why", ["gut"], ""); setReason(90, 5, 6, "whynot", ["minutes"], "");
      render();
      const t = document.querySelector(".j-sum").textContent;
      if (!/own moves gained \+6/.test(t)) out.push("your calls total wrong");
      if (!/would have gained −4/.test(t)) out.push("skipped total wrong");
      if (!/Overriding the model: \+10/.test(t)) out.push("override total wrong");
      const tags = [...document.querySelectorAll(".j-sum tbody")].pop().textContent;
      if (!/Why:Gutfeel1\+6/.test(tags.replace(/\s+/g, "")) || !/Whynot:Minutesrisk1\+4/.test(tags.replace(/\s+/g, ""))) out.push(`reason rows wrong: ${tags.replace(/\s+/g, " ")}`);
      if (!/1 of 3 players it gave a 75%\+ start chance didn't start|1 of 6 players/.test(t)) out.push("start-chance miss line wrong");
      J.weeks = keepW; Object.assign(REASONS, JSON.parse(keepR)); store.set("fpl.reasons", REASONS);
      setView("planner");
      return out;
    }""")
    return [f"Journal summary: {x}" for x in r]


PLANNER_FLOWS = r"""async () => {
  const out = [], near = (a, b) => Math.abs(a - b) < 0.051, num = t => +String(t).replace("−", "-").replace("±", "").replace(/[^0-9.\-]/g, "");
  syncPush = () => {};
  setDrafts([]); setPlan([], "custom"); SB.prev = null;
  S.view = "planner"; S.pview = "edit"; SB.gw = PG[0]; SB.sel = null; render();
  // 1. swap a player: a draft first (the plan unchanged), the gain shown is the plan's real change, Save, Undo
  const g = PG[0], sq = squadAt(g), all = s => [...document.querySelectorAll(s)], seen = s => all(s).find(e => e.offsetWidth);
  const before = JSON.stringify(SB.moves), gain0 = sandboxSummary().gain;
  const swapNow = row => { row.querySelector("[data-try]").click(); document.querySelector("#tryCard [data-rbswap]").click(); if (SWAP.busy) out.push("swapping by hand left the try running"); };   // FL-386: Try first, or just swap him in
  const planIs = what => { if (JSON.stringify(SB.moves) !== before) out.push(`${what} changed the plan`); };
  let done = false;
  for (const id of sq) {
    document.querySelector(`[data-sbp="${id}"]`).click();
    if (document.activeElement !== document.querySelector("#selHead")) { out.push("focus didn't move to the player's panel"); break; }
    const row = all(".rb-row[data-cand]").find(r => !/short/.test(r.textContent) && r.querySelector("[data-try]:not([disabled])") && r.querySelector(".rb-n .up"));
    if (!row) { document.querySelector("[data-cancel]").click(); continue; }
    const inn = +row.dataset.cand;
    swapNow(row);
    planIs("a swap that isn't saved");
    if (!/Not saved yet/.test(document.querySelector(".opt-say")?.textContent || "")) out.push("an unsaved swap doesn't say it isn't saved");
    if (!/unsaved/.test(document.querySelector("#pvtab-edit").textContent)) out.push("the My team tab doesn't say unsaved");
    const shown = num(document.querySelector(".rb-gain b")?.textContent || "NaN");
    // your real FPL team is one tap away while you edit
    seen('[data-rbview="real"]').click();
    if (all(".rb-gone").length !== 1 || all(".rb-out").length !== 1) out.push("My FPL team doesn't mark the player the draft sells");
    if (document.querySelector("[data-rbrem]")) out.push("My FPL team can be edited");
    seen('[data-rbview="draft"]').click();
    // another gameweek asks first
    seen(`[data-sbgw="${PG[1]}"]`).click();
    if (SB.gw !== g || !seen('[data-rbleave="stay"]')) out.push("another gameweek opened without asking about unsaved changes");
    seen('[data-rbleave="stay"]')?.click();
    // another page and back keeps the draft
    setView("week"); setView("planner");
    if (!rbIds().includes(inn)) out.push("the draft was lost by opening another page");
    planIs("looking around");
    seen("[data-rbconfirm]").click();
    const m = SB.moves.find(x => x.gw === g && x.in === inn);
    if (!m || m.out !== id) out.push("Save didn't make the move");
    if (!near(sandboxSummary().gain - gain0, shown)) out.push(`the gain shown was ${shown}, the plan changed by ${(sandboxSummary().gain - gain0).toFixed(2)}`);
    document.querySelector("[data-undoplan]")?.click();
    planIs("Save then Undo");
    done = true; break;
  }
  if (!done) out.push("no player had an affordable upgrade to test the swap with");
  // over budget: shown as short, can't be saved, says how to fix it; Cancel changes puts everything back
  let dear = null;
  for (const id of sq) {
    document.querySelector(`[data-sbp="${id}"]`).click();
    dear = all(".rb-row[data-cand]").find(r => /short/.test(r.textContent) && r.querySelector("[data-try]:not([disabled])"));
    if (dear) break;
    document.querySelector("[data-cancel]").click();
  }
  if (!dear) out.push("no player was out of reach to test going over budget with");
  else {
    swapNow(dear);
    if (!/over budget/.test(document.querySelector(".opt-say").textContent)) out.push("an unaffordable swap doesn't say over budget");
    if (all("[data-rbconfirm]").some(b => !b.disabled)) out.push("a draft over budget can be saved");
    if (!/affordable/.test(document.querySelector(".rb-review")?.textContent || "")) out.push("over budget offers no way to fix it");
    document.querySelector("[data-rbdrop]").click();
    if (rbDirty() || !seen("[data-optimise]")) out.push("Cancel changes didn't go back to My team");
    planIs("Cancel changes");
  }
  // 2. a captain for one week only
  const g2 = PG[1]; SB.sel = null; SB.gw = g2; render();   // the captain panel is for the gameweek you're looking at
  const caps0 = scoreMoves(SB.moves).weeks.map(w => w.team.cap);
  const btn = document.querySelector(`[data-setcap^="${g2}:"]:not([data-setcap="${g2}:0"])`);
  const pick = +btn.dataset.setcap.split(":")[1]; btn.click();
  const caps1 = scoreMoves(SB.moves).weeks.map(w => w.team.cap);
  PG.forEach((x, k) => { if (x === g2 ? caps1[k] !== pick : caps1[k] !== caps0[k]) out.push(`captain override for GW${g2} changed GW${x}`); });
  if (SB.ov[g2]?.cap !== pick || Object.entries(SB.ov).some(([x, o]) => +x !== g2 && o.cap)) out.push("captain override not stored for that week only");
  if (myTeam().cap !== caps0[0] && g2 !== PG[0]) out.push("This week's captain moved with a later week's override");
  document.querySelector(`[data-setcap="${g2}:0"]`)?.click();
  if (SB.ov[g2]?.cap) out.push("Back to auto didn't clear the override");
  if (scoreMoves(SB.moves).weeks.map(w => w.team.cap).join() !== caps0.join()) out.push("Back to auto didn't restore the automatic captains");
  // 3. save -> activate -> Undo (reload is checked from Python)
  const nasty = '<img src=x onerror="window.__xss=1">';
  const o = sq.find(i => P[i].pos === "MID"), cc = clubCounts(sq.filter(i => i !== o));
  const n = D.players.filter(p => p.pos === "MID" && !sq.includes(p.id) && p.ok !== false && p.price <= bankAt(g) + sellPrice(o) && (cc[p.team] || 0) < 3).sort((a, b) => xpFrom(b.id, g, 5) - xpFrom(a.id, g, 5))[0];
  makeTransfer(g, o, n.id); saveSandbox();
  SB.gw = g; render();
  document.querySelector("[data-draftsave]").click();
  if (getDrafts().map(d => d.name).join() !== "Plan 1") out.push("Save plan didn't save the plan as Plan 1");
  if (document.querySelector("[data-draftsave]")) out.push("a plan that's already saved still offers Save plan");
  setDrafts(getDrafts().map(d => ({ ...d, name: nasty })));
  S.pview = "compare"; render();
  if (window.__xss) out.push("a saved plan's name ran as HTML");
  const dk = tpRows().find(r => r.kind === "draft");
  if (!dk.active) out.push("the saved plan matching the active one isn't marked active in Compare");
  setPlan([], "custom"); saveSandbox(); SB.prev = null; render();
  const mk = document.querySelector(`[data-tpuse="${dk.key}"]`);
  if (!mk || mk.textContent.trim() !== "Use plan") out.push(`saved plan's action reads "${mk?.textContent}", expected Use plan`);
  mk.click();
  if (!SB.moves.some(x => x.in === n.id)) out.push("Use plan didn't apply the saved plan");
  if (!myTeam().xi.concat(myTeam().bench).includes(n.id)) out.push("This week doesn't follow the activated draft");
  // FL-374: Rivals compares the team Home shows, so a draft reaches it only once it's locked in
  if (n.id in recTeam().mult) out.push("Rivals uses a draft that isn't locked in");
  const noLock = lockPlan();
  if (noLock) out.push("the activated draft can't be locked in: " + noLock);
  else if (myTeam().xi.includes(n.id) && !(n.id in recTeam().mult)) out.push("Rivals doesn't use the draft once it's locked in");
  unlockPlan();
  // FL-240: during a live matchday Home opens on Current GW; switch to Next GW to verify the draft signing.
  S.home = "next"; setView("week"); if (!document.querySelector("#app").innerText.includes(P[n.id].name)) out.push("This week page doesn't show the activated draft's signing");
  S.pview = "edit"; setView("planner");
  if (!document.querySelector(".dec [data-undoplan]")) out.push("no Undo under the plan after Use plan");
  document.querySelector(".dec [data-undoplan]").click();
  if (SB.moves.length) out.push("Undo after Use plan didn't restore the previous plan");
  if (myTeam().xi.concat(myTeam().bench).includes(n.id)) out.push("This week still shows the draft after Undo");
  if (n.id in recTeam().mult) out.push("Rivals still uses the draft after unlocking and Undo");
  // 4. My team (which old "suggest" links open) says whose plan it shows; browsing its weeks changes nothing
  const keep = JSON.stringify(completePlan());
  S.pview = "suggest"; render();
  PG.forEach(g => document.querySelector(`[data-sbgw="${g}"]`).click());
  if (JSON.stringify(completePlan()) !== keep) out.push("browsing the gameweeks changed the plan");
  // 5. the decision panel (FL-385): each choice puts its plan on the pitch, and its figure is that plan's gain minus waiting's
  const dec = () => document.querySelector(".dec"), row = () => [...document.querySelectorAll(".dec-row [data-choice]")];
  if (!/^(Your plan|Model's pick)/.test(dec().querySelector(".dec-lbl").textContent)) out.push("My team doesn't say whose plan it shows");
  if (!Object.keys(D.plans || {}).length) { if (row().length) out.push("choices shown without any plans in the build"); }
  else {
    const wait = planChoices().list.find(x => !x.n), names = row().map(b => b.dataset.choice);
    if (names.length < 2) out.push("the build has plans but the panel offers no choices");
    if (row().filter(b => b.classList.contains("rec")).length !== 1) out.push("the row doesn't mark exactly one model's pick");
    for (const k of names) {
      const b = row().find(x => x.dataset.choice === k), shown = num(b.querySelector("b").textContent), label = b.querySelector("span").textContent;
      b.click();
      const now = SB.moves.filter(m => m.gw === PG[0]).length, real = r1(r1(sandboxSummary().gain) - r1(wait ? wait.gain : 0));   // as shown, to one decimal
      if (!near(real, shown)) out.push(`${label}: the row says ${shown}, the plan gains ${real.toFixed(2)}`);
      if (label !== (now ? `${now} move${now === 1 ? "" : "s"}` : "Wait")) out.push(`${label}: the plan makes ${now} moves this gameweek`);
      if (row().find(x => x.dataset.choice === k).getAttribute("aria-pressed") !== "true") out.push(`${label}: not shown as chosen`);
      if (document.activeElement?.dataset.choice !== k) out.push(`${label}: focus left the row`);
    }
  }
  window.__flow = { draft: n.id, name: nasty };
  return out;
}"""


def check_panel_fits(browser, url):
    """FL-387: the Planner's decision panel keeps everything inside its border at every width, for each choice, a long
    title and the Chip Coach's line. Its heading once pushed the whole panel up to 35px past it between 1001 and 1350px."""
    out = []
    ctx = browser.new_context(service_workers="block")
    page = ctx.new_page()
    page.goto(f"{url}#planner")
    page.wait_for_selector(".view-planner .dec", timeout=20000)
    for w in (320, 390, 768, 1001, 1100, 1280, 1400, 1440, 1920, 2560):
        page.set_viewport_size({"width": w, "height": 900})
        out += page.evaluate("""w => {
          const out = [], keep = D.chip_coach;
          const past = label => {
            const d = document.querySelector(".dec"), cs = getComputedStyle(d), edge = d.getBoundingClientRect().right - parseFloat(cs.paddingRight) - parseFloat(cs.borderRightWidth);
            d.querySelector(".dec-det")?.setAttribute("open", "");
            const by = Math.max(0, ...[...d.querySelectorAll("*")].filter(e => e.checkVisibility() && !e.closest(".tablebox table")).map(e => e.getBoundingClientRect().right - edge));
            if (by > 1) out.push(`${w}px, ${label}: ${by.toFixed(1)}px past the panel's edge`);
          };
          past("as it opens");
          const n = document.querySelectorAll(".dec-row [data-choice]").length;
          for (let i = 0; i < n; i++) { const b = document.querySelectorAll(".dec-row [data-choice]")[i], l = b.querySelector("span").textContent; b.click(); past(l); }
          D.chip_coach = { gw: PG[0], play: "3xc", rows: [{ key: "3xc", state: "play", gain: 12.1, from: PG[0], to: 38 }] };
          render();
          document.querySelector("#decH").textContent = "Make 12 moves now";
          if (!document.querySelector(".dec-coach")) out.push(`${w}px: no Chip Coach line`);
          past("12 moves and a chip to play");
          D.chip_coach = keep; useChoice(planChoices()?.rec || ""); render();
          return out;
        }""", w)
    ctx.close()
    return out


def check_planner_flows(browser, url):
    ctx = browser.new_context(service_workers="block")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(f"planner flows uncaught: {e}"))
    page.goto(f"{url}#planner")
    page.wait_for_selector(".view-planner", timeout=20000)
    try:
        out = page.evaluate(PLANNER_FLOWS)
        # the plan (fullPlan: the pitch opens on your FPL team) and the saved one both survive a reload
        state = page.evaluate("() => ({ moves: JSON.stringify(fullPlan().moves), mode: S.mode, drafts: getDrafts().map(d => d.name) })")
        page.reload()
        page.wait_for_selector(".view-planner", timeout=20000)
        after = page.evaluate("() => ({ moves: JSON.stringify(fullPlan().moves), mode: S.mode, drafts: getDrafts().map(d => d.name) })")
        if after != state:
            out.append(f"reload lost the plan or drafts: {state} -> {after}")
        if not page.locator(".dec [data-teamview='plan']").count():
            out.append("after a reload the panel doesn't offer your saved plan back")
        page.evaluate("() => { S.pview = 'compare'; setView('planner'); }")
        if page.evaluate("() => !!window.__xss"):
            out.append("a draft name ran as HTML after reload")
        page.evaluate("() => { setDrafts([]); setPlan([], 'custom'); }")
    except Exception as e:
        out = [f"planner flows check crashed: {e}"]
    ctx.close()
    return out + errs


def main():
    missing = [f for f in ("data.json", "data-extra.json") if not (SITE / f).exists()]
    if missing:
        print(f"behaviour_check: site/{', site/'.join(missing)} missing; build first (python3 build.py TEAM_ID site/data.json)")
        sys.exit(2)
    httpd, url = serve()
    failures = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(service_workers="block")
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(f"uncaught: {e}"))
        page.goto(f"{url}#planner")
        page.wait_for_selector(".view-planner", timeout=20000)
        for name, fn in (("vice", lambda: check_vice(page)), ("replan", lambda: check_replan(page)),
                         ("free hit note", lambda: check_fh_note(page)),
                         ("set-piece tags", lambda: check_sp_tags(page)),
                         ("news text", lambda: check_news_escaped(page)),
                         ("squad uplift", lambda: check_uplift(page)),
                         ("one confidence scale", lambda: check_one_scale(page)),
                         ("move reason", lambda: check_move_reason(page)),
                         ("plan expiry", lambda: check_plan_expiry(page)),
                         ("fixture horizon", lambda: check_fixture_horizon(page)),
                         ("you vs the model", lambda: check_vs_model(page)),
                         ("review: no saved forecast", lambda: check_review_no_forecast(page)),
                         ("decision journal", lambda: check_journal(page)),
                         ("journal reasons", lambda: check_reasons(page)),
                         ("journal summary", lambda: check_journal_summary(page))):
            got = fn()
            failures += got
            print(("✗ " if got else "✓ ") + name)
        failures += errs
        ctx.close()
        got = check_extra(browser, url)
        failures += got
        print(("✗ " if got else "✓ ") + "player detail")
        got = check_lineup(browser, url)
        failures += got
        print(("✗ " if got else "✓ ") + "lineup styles")
        got = check_panel_fits(browser, url)
        failures += got
        print(("✗ " if got else "✓ ") + "decision panel fits")
        got = check_planner_flows(browser, url)
        failures += got
        print(("✗ " if got else "✓ ") + "planner flows")
        got = check_tpaths(browser, url)
        failures += got
        print(("✗ " if got else "✓ ") + "transfer paths")
        got = check_home(browser, url)
        failures += got
        print(("✗ " if got else "✓ ") + "homepage views")
        got = check_sw(browser, url)
        failures += got
        print(("✗ " if got else "✓ ") + "service worker")
        browser.close()
    httpd.shutdown()
    if failures:
        print("\n".join(["", "Failures:"] + [f"  - {f}" for f in failures]))
        if os.environ.get("GITHUB_ACTIONS"):   # also as annotations, so they show on the PR's checks page
            for f in failures:
                print(f"::error title=Behaviour check::{f}")
        sys.exit(1)
    print("All behaviour checks passed.")


if __name__ == "__main__":
    main()
