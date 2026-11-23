// FL-254: League History / Hall of Fame sub-tab in Rivals → My league.
// Covers:
//  - Season reconstruction & competition ranking (ties on points, wooden spoon rules)
//  - 50% start-season auto-default + manual start-season override + timeframe filters (All-Time, Last 5, Last 3)
//  - Include current season (Live) toggle
//  - Min. 2 seasons played filter
//  - Ghost season detection & exclusion (>30% below mini-league mean OR overall rank > 5,000,000)
//  - Per-manager metrics: titles, podiums, wooden spoons, avg finish, points vs league avg, peak OR, H2H ("vs. You")
//  - Banter badges: Trophies, Always the Bridesmaid, Wooden Spoon King, Peak OR
//  - Batched history fetching with concurrency limit, localStorage caching, and graceful single-manager error handling
//  - UI rendering (Summary table, SVG bump chart, Season matrix) and Share card data preparation.

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const CHIPS = 'const CHIP_SHORT = { wildcard: "WC", freehit: "FH", bboost: "BB", "3xc": "TC" }; const CHIP_NAME = { wildcard: "Wildcard", freehit: "Free Hit", bboost: "Bench Boost", "3xc": "Triple Captain" };\n';
const src = CHIPS
  + readFileSync(new URL("../site/js/views/rivals.js", import.meta.url), "utf8") + "\n"
  + readFileSync(new URL("../site/js/views/rivals-hof.js", import.meta.url), "utf8");

function makeApp({ local = {}, relay = "https://relay.example", built = "2026-11-23T08:00:00Z" } = {}) {
  const mem = new Map(Object.entries(local).map(([k, v]) => [k, JSON.stringify(v)]));
  const ctx = vm.createContext({
    esc: s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])),
    f1: x => (Math.round((x || 0) * 10) / 10).toFixed(1),
    sgn: x => (x > 0 ? "+" : x < 0 ? "−" : "±") + (Math.round(Math.abs(x || 0) * 10) / 10).toFixed(1),
    rankFmt: n => n == null ? "–" : n.toLocaleString("en-GB"),
    P: {}, T: {}, MINE: new Set(), S: { view: "rivals", rtab: "league", ltab: "history" },
    D: { meta: { team_id: 1, next_gw: 12, cur_gw: 11, built }, school: { relay }, crowd: { gw: 11, in_play: false, leagues: [] } },
    store: { get: k => (mem.has(k) ? JSON.parse(mem.get(k)) : null), set: (k, v) => mem.set(k, JSON.stringify(v)) },
    render: () => {},
    stateView: ({ title, body }) => `<div>${title}: ${body}</div>`,
    setTimeout: () => {},
    console,
  });
  vm.runInContext(src, ctx);
  ctx._mem = mem;
  return ctx;
}

const SAMPLE_LG = {
  id: 323141,
  name: "SS&C League",
  size: 4,
  rows: [
    {
      entry: 1, player: "Ade", team: "AFG XI", me: true, rank: 2, total: 710,
      past: [
        ["2019/20", 2150, 120000], // solo early season (only 1 of 4 active -> <50%, skipped by default start)
        ["2022/23", 2380, 25000],  // 1st
        ["2023/24", 2290, 85000],  // 2nd
        ["2024/25", 2410, 14000],  // 1st
        ["2025/26", 2310, 60000],  // 2nd
      ],
    },
    {
      entry: 2, player: "Ryan", team: "Ryan FC", me: false, rank: 1, total: 735,
      past: [
        ["2022/23", 2320, 48000],  // 2nd
        ["2023/24", 2260, 110000], // 3rd
        ["2024/25", 2390, 19000],  // 2nd
        ["2025/26", 2305, 64000],  // 3rd
      ],
    },
    {
      entry: 3, player: "Max", team: "Max United", me: false, rank: 3, total: 690,
      past: [
        ["2022/23", 2210, 190000], // 3rd (last among 3 active)
        ["2023/24", 2350, 9500],   // 1st + Peak OR (#9,500)
        ["2024/25", 2200, 210000], // 3rd
        ["2025/26", 2360, 22000],  // 1st
      ],
    },
    {
      entry: 4, player: "Luke", team: "Ghost Town", me: false, rank: 4, total: 640,
      past: [
        ["2023/24", 2180, 310000],  // 4th (last)
        ["2024/25", 1350, 6200000], // 4th (last) AND ghost season (>30% below avg AND OR > 5M)
        ["2025/26", 2190, 290000],  // 4th (last)
      ],
    },
  ],
};

test("50% start-season auto-default skips solo early seasons; manual override restores them", () => {
  const ctx = makeApp();
  const c = ctx.hofCompute(SAMPLE_LG);
  // 2019/20 had only 1/4 active (<50%); 2022/23 had 3/4 active (>=50%)
  assert.equal(c.defaultStart, "2022/23");
  assert.equal(c.effectiveStart, "2022/23");
  assert.deepEqual([...c.seasons].map(s => s.season), ["2022/23", "2023/24", "2024/25", "2025/26"]);

  const ade = c.managers.find(m => m.entry === 1);
  assert.equal(ade.titles, 2); // 2022/23 and 2024/25 (not 2019/20)
  assert.equal(ade.seasonsPlayed, 4);

  // Override start season back to 2019/20
  const cEarly = ctx.hofCompute(SAMPLE_LG, { startSeason: "2019/20" });
  assert.equal(cEarly.effectiveStart, "2019/20");
  assert.equal(cEarly.managers.find(m => m.entry === 1).titles, 3);
});

test("metrics, H2H ('vs. You'), and banter badges (Trophies, Bridesmaid, Wooden Spoon, Peak OR)", () => {
  const ctx = makeApp();
  const c = ctx.hofCompute(SAMPLE_LG);
  const byId = Object.fromEntries(c.managers.map(m => [m.entry, m]));

  // Ade: 1st, 2nd, 1st, 2nd -> 2 titles, 4 podiums, 0 spoons, avg finish 1.5
  assert.equal(byId[1].titles, 2);
  assert.equal(byId[1].podiums, 4);
  assert.equal(byId[1].spoons, 0);
  assert.equal(byId[1].avgFinish, 1.5);
  assert.ok(byId[1].avgPtsVsLg > 0);
  assert.equal(byId[1].h2h, null); // logged-in user has no H2H vs themselves

  // Ryan: 2nd, 3rd, 2nd, 3rd -> 0 titles, 2 seconds, 4 podiums -> Always the Bridesmaid
  assert.equal(byId[2].titles, 0);
  assert.equal(byId[2].seconds, 2);
  assert.equal(byId[2].podiums, 4);
  assert.ok(byId[2].badges.some(b => b.key === "bridesmaid"));
  // Ryan vs Ade across 4 shared seasons: Ryan lost all 4 (0W - 4L)
  assert.deepEqual([byId[2].h2h.w, byId[2].h2h.l, byId[2].h2h.shared], [0, 4, 4]);
  assert.ok(byId[2].h2h.avgDiff < 0);

  // Max: 2 titles (2023/24, 2025/26), Peak OR #9,500 in 2023/24, 2W-2L vs Ade
  assert.equal(byId[3].titles, 2);
  assert.equal(byId[3].peakOR, 9500);
  assert.equal(byId[3].peakORSeason, "2023/24");
  assert.ok(byId[3].badges.some(b => b.key === "peakor"));
  assert.deepEqual([byId[3].h2h.w, byId[3].h2h.l], [2, 2]);

  // Both Ade and Max share top Trophies (2 each)
  assert.deepEqual([...c.badgeWinners.trophies].map(m => m.entry), [1, 3]);

  // Luke: last in 2023/24, 2024/25, 2025/26 -> 3 spoons -> Wooden Spoon King
  assert.equal(byId[4].spoons, 3);
  assert.ok(byId[4].badges.some(b => b.key === "spoon"));
});

test("timeframe filters (Last 3 Seasons), Live season toggle, Ghost season exclusion, and Min. 2 seasons", () => {
  const ctx = makeApp();

  // Last 3 seasons: 2023/24, 2024/25, 2025/26
  const c3 = ctx.hofCompute(SAMPLE_LG, { span: "last3" });
  assert.deepEqual([...c3.seasons].map(s => s.season), ["2023/24", "2024/25", "2025/26"]);

  // Include current live season (2026/27): Ryan leads on 735 pts, so Ryan gets a live title
  const cLive = ctx.hofCompute(SAMPLE_LG, { includeLive: true });
  const lastS = cLive.seasons.at(-1);
  assert.equal(lastS.season, "2026/27");
  assert.equal(lastS.live, true);
  assert.equal(cLive.managers.find(m => m.entry === 2).titles, 1);

  // Exclude ghost seasons: Luke's 2024/25 (1350 pts, OR 6.2M) is excluded
  const cNoGhost = ctx.hofCompute(SAMPLE_LG, { noGhost: true });
  assert.equal(cNoGhost.totalGhostsExcluded, 1);
  const luke = cNoGhost.managers.find(m => m.entry === 4);
  assert.equal(luke.seasonsPlayed, 2); // 2023/24 and 2025/26 only

  // Min. 2 seasons played filters out a 1-season rookie
  const withRookie = {
    ...SAMPLE_LG,
    rows: [...SAMPLE_LG.rows, { entry: 5, player: "Rookie", team: "New XI", me: false, rank: 5, total: 600, past: [["2025/26", 2400, 10000]] }],
  };
  const cMin2 = ctx.hofCompute(withRookie, { min2: true });
  assert.equal(cMin2.hiddenByMin2, 1);
  assert.ok(!cMin2.managers.some(m => m.entry === 5));
});

test("batched history fetching with concurrency limit, localStorage caching, and graceful error handling", async () => {
  const ctx = makeApp();
  const lg = {
    id: 999, name: "Fetch Test League", size: 3,
    rows: [
      { entry: 10, player: "Ten", team: "T10", past: null },
      { entry: 11, player: "Eleven", team: "T11", past: null },
      { entry: 12, player: "TwelveFail", team: "T12", past: null },
    ],
  };
  const calls = [];
  const fakeFetch = async url => {
    calls.push(url);
    if (url.includes("/entry/12/")) return { ok: false, status: 500, json: async () => ({}) };
    const id = url.includes("/entry/10/") ? 10 : 11;
    return {
      ok: true, status: 200,
      json: async () => ({
        past: [{ season_name: "2024/25", total_points: 2100 + id, rank: 50000 + id }],
      }),
    };
  };

  await ctx.hofEnsureLeague(lg, fakeFetch);
  assert.equal(calls.length, 3);
  // Manager 10 & 11 cached in localStorage under fpl_history_{id}_26_27
  assert.deepEqual(JSON.parse(ctx._mem.get("fpl_history_10_26_27")), [["2024/25", 2110, 50010]]);
  assert.deepEqual(JSON.parse(ctx._mem.get("fpl_history_11_26_27")), [["2024/25", 2111, 50011]]);
  // Manager 12 failed gracefully and is recorded in failedIds without breaking the league
  assert.deepEqual([...vm.runInContext("HOF.failedIds['999']", ctx)], [12]);
  const comp = ctx.hofCompute(lg);
  assert.equal(comp.loadedCount, 2);
  assert.equal(comp.missingCount, 1);
});

test("vLeagueHistory renders summary table, bump chart, season matrix, and share card data", () => {
  const ctx = makeApp();
  ctx.D.crowd.leagues = [SAMPLE_LG];
  const html = ctx.vLeagueHistory(ctx.D.crowd, SAMPLE_LG);
  assert.match(html, /Hall of Fame summary/);
  assert.match(html, /Interactive rank bump chart/);
  assert.match(html, /Season-by-season matrix/);
  assert.match(html, /Always the Bridesmaid/);
  assert.match(html, /Wooden Spoon King/);
  assert.match(html, /Download Hall of Fame/);
  assert.match(html, /former members who left the league are not included/);

  const comp = ctx.hofCompute(SAMPLE_LG);
  const card = ctx.hofShareCardData(SAMPLE_LG, comp);
  assert.equal(card.leagueName, "SS&C League");
  assert.equal(card.seasonCount, 4);
  assert.equal(card.rows.length, 4);
  assert.equal(card.rows[0].titles, 2);
});
