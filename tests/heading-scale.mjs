// FL-189: one visible main heading (h1) on every screen, consistent .page-title layout matching Planner,
// no duplicate h1 from #teamName, and one section-heading style for h3 on Home.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const src = f => readFileSync(new URL(`../site/js/${f}`, import.meta.url), "utf8");

test("index.html topbar uses p.team-name for #teamName so screens never have a second h1", () => {
  const html = readFileSync(new URL("../site/index.html", import.meta.url), "utf8");
  assert.doesNotMatch(html, /<h1[^>]*id="teamName"/);
  assert.match(html, /<p class="team-name" id="teamName">/);
});

test("components.css and views.css give Home one section-heading style for h3 and use p.dc-head / p.dash-lbl for labels", () => {
  const comp = readFileSync(new URL("../site/styles/components.css", import.meta.url), "utf8");
  assert.doesNotMatch(comp, /\.view-week\s+\.panel\s*>\s*h3|\.view-week\s+\.bar\s+h3/);
  const home = src("views/home.js");
  assert.doesNotMatch(home, /<article class="dcard"><h3>/);
  assert.match(home, /<article class="dcard"><p class="dc-head">/);
  assert.match(home, /<p class="dash-lbl">/);
});

test("every screen renders exactly one h1, with Planner's header.page-title on every non-hero screen (including Deadlines, Stats and Health)", () => {
  const mem = {};
  const ctx = vm.createContext({
    location: { hash: "" },
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    localStorage: { getItem: k => (k in mem ? mem[k] : null), setItem: (k, v) => { mem[k] = v; } },
    document: { querySelector: () => null, querySelectorAll: () => [], addEventListener() {} },
    addEventListener() {},
    requestAnimationFrame: () => 0,
    performance: { now: () => 0 },
    console,
  });
  for (const f of [
    "core/state.js", "core/model.js", "components/ui.js", "components/tags.js", "components/badge.js",
    "components/pitch.js", "core/plan.js", "views/scores.js", "views/live.js", "views/week.js",
    "views/home.js", "views/afg.js", "views/planner-decision.js", "views/planner.js", "views/planner-views.js", "views/tpaths.js",
    "views/decisions.js", "views/rivals.js", "views/rivals-hof.js", "views/fixtures.js", "views/players.js", "views/stats.js",
    "views/stats-more.js", "views/xptable.js", "views/chips.js", "views/review.js", "views/vsmodel.js",
    "views/model.js", "views/health.js", "views/school.js", "views/quiz.js", "components/explain.js", "components/watchlist.js",
    "components/reasons.js", "components/rating.js", "components/moves-summary.js",
  ]) {
    vm.runInContext(src(f), ctx);
  }

  vm.runInContext(`
    const F = [{ opp: 2, home: true, xgf: 1.4, xga: 1.0, fdr: 2 }];
    T = {};
    for (let t = 1; t <= 20; t++) {
      T[t] = { id: t, name: "Club " + t, short: "C" + t, att: 1, def: 1, fx: { 11: F, 12: F }, far: [[11, 2, 1, 2], [12, 2, 0, 3]], trend: [{ opp: 2, home: 1, xgf: 1.2, xga: 0.9, gf: 1, ga: 0 }] };
    }
    const mkP = (id, pos, team, price, x) => ({
      id, name: "P" + id, full: "Player " + id, pos, team, price, sell: price,
      xp: { 11: x, 12: x }, xp1: x, xp5: x * 2, form: 4, pts: 40, pts4: 16, mins: 900, mins4: 360,
      xg: 2, xa: 1, xgi90: 0.4, xgi90_4: 0.45, xgi90_6: 0.42, g_xg: 0.2, goals: 2, assists: 1, bonus: 4,
      bps_season: 150, bf4: { bps90: 20 }, bf6: { top3: 2, apps: 6, bonus: 4 },
      dc_rate: 0.2, own: 10, nailed: 90, xmin: 85, p_start: 0.95, status: "a", chance: 100, news: "",
      price_proj: [10], tin: 1000, tout: 500, s_pts: [4, 5], s_xgi: [0.4, 0.5],
      us: { sp_xg90: 0.1, sp_shots: 2, sp_headers: 1, op_xg90: 0.2, pen_xg: 0, shots90: 2, sib90: 1.5, sib90_4: 1.5, bc90: 0.3, bc_4: 1, bc_scored: 1, bc: 2, cc90: 1.2, bcc90: 0.2 }
    });
    const sq = [
      mkP(1, "GKP", 1, 4.5, 4), mkP(2, "GKP", 2, 4.0, 1),
      mkP(3, "DEF", 3, 4.5, 4), mkP(4, "DEF", 4, 4.5, 4), mkP(5, "DEF", 5, 4.5, 4), mkP(6, "DEF", 6, 4.0, 2), mkP(7, "DEF", 7, 4.0, 1),
      mkP(8, "MID", 8, 6.5, 5), mkP(9, "MID", 9, 6.5, 5), mkP(10, "MID", 10, 6.5, 5), mkP(11, "MID", 11, 5.5, 4), mkP(12, "MID", 12, 5.0, 2),
      mkP(13, "FWD", 13, 7.5, 6), mkP(14, "FWD", 14, 7.0, 5), mkP(15, "FWD", 15, 5.5, 2),
    ];
    D = {
      meta: { next_gw: 11, cur_gw: 10, picks_gw: 10, squad_gw: 10, cur_finished: true, team_id: 1, built: "2026-11-20T12:00:00Z", deadline: "2026-11-21T11:00:00Z", league_goals: 1.4 },
      manager: { team: "My Team", name: "Mgr", rank: 1000, points: 600, gw_points: 55, bank: 1.0, free_transfers: 2 },
      players: sq,
      squad: sq.map(p => ({ id: p.id, sell: p.price })),
      lineup: { current_xi: [1, 3, 4, 5, 8, 9, 10, 11, 13, 14, 6] },
      chips: [{ key: "wildcard", name: "Wildcard", available: true, used: null, from: 1, to: 19 }, { key: "3xc", name: "Triple Captain", available: true, used: null, from: 1, to: 19 }],
      season_gws: [{ gw: 11, doubles: [], blanks: [] }],
      gw_info: [{ gw: 11, squad_playing: 15, bench_xp: 8, tc_player: 13, tc_xp: 6 }],
      history: [{ gw: 10, pts: 55, rank: 1000, gw_rank: 50000, hit: 0 }],
      plans: {},
      week: { gw: 11, deadline: "2026-11-21T11:00:00Z", deadlines: [[11, "2026-11-21T11:00:00Z"]], fixtures: [["2026-11-21T12:30:00Z", 1, 2]], price_updates: [], europe: [] },
      live: { gw: 10, finished: true, in_play: false, points: 55, average: 50, hits: 0, fixtures: [{ h: 1, a: 2, hs: 1, as: 0, done: true, started: true, ko: "2026-11-14T15:00:00Z" }], rows: sq.map((p, k) => ({ id: p.id, team: p.team, pos: k + 1, pts: 4, prov: 0, mins: 90, bps: 20, bonus: 0, cap: k === 12, vice: k === 7, mult: k === 12 ? 2 : 1, xp: 4 })) },
      afg: { gw: 11, seasons: ["2024-25"], set: { hot: 0.3, euro: -0.2, new_mgr: 0.2, cap: 1.5 }, p: Object.fromEntries(sq.map(p => [p.id, { x: 4, n: 0, m: 3, why: [] }])), board: [] },
      crowd: { gw: 10, in_play: false, top10k: { n: 1000, own: {}, cap: {}, eo: {}, chips: {}, hits: 0.2 }, near: { n: 500, own: {}, cap: {}, eo: {}, chips: {}, hits: 0.2 }, leagues: [{ id: 1, name: "L1", size: 10, my_rank: 1, rows: [{ id: 1, me: true, rank: 1, last_rank: 1, total: 600, gw_pts: 55, team: "My Team", player: "Mgr", picks: sq.slice(0, 11).map(p => [p.id, 1]) }] }] },
      review: { weeks: [{ gw: 10, pts: 55, avg: 50, rank: 1000, captain: 13, cap_pts: 12, best_cap: 13, best_cap_pts: 12, cap_lost: 0, bench_pts: 4, best_possible: 60, hits: 0, moves: [], team: sq.map((p, k) => [p.id, k + 1, k === 12 ? 2 : k < 11 ? 1 : 0, 4, 90, 4]), autosubs: [] }], transfers: [], totals: { cap_lost: 0, bench: 4, tx_gain: 0, hits: 0, wc_gain: 0 } },
      vs_model: { from_gw: 10, run: 1, best: 1, held: 0, record: { W: 1, D: 0, L: 0 }, trail: [{ gw: 10 }], milestones: [], weeks: [{ gw: 10, res: "W", you_net: 55, fpl_pts: 55, hits: 0, xp: Object.fromEntries(sq.map(p => [p.id, 4])), pts: Object.fromEntries(sq.map(p => [p.id, 4])), you: { xi: sq.slice(0, 11).map(p => p.id), bench: sq.slice(11).map(p => p.id), cap: 13, vice: 8, armband: 13, subs: [], pts: 55, formation: "3-4-3" }, target: { basis: "suggested", plan: "roll", par: 50, pts: 50, exp: 48, hits: 0, xi: sq.slice(0, 11).map(p => p.id), bench: sq.slice(11).map(p => p.id), captain: 13, vice: 8, armband: 13, subs: [] } }] },
      accuracy: { gws: [1, 10], n: 1000, corr: 0.45, base_corr: 0.38, rmse: 2.1, base_rmse: 2.3, mae: 1.5, buckets: [[2, 100, 2.5, 2.4]], weeks: [{ gw: 10, n: 100, corr: 0.45, mae: 1.5, top_pred: 5.0, top_act: 5.2 }] },
      sources: { fpl: { built: "2026-11-20T12:00:00Z", gw: 10, players: 600 } },
      school: { relay: "https://relay.example", others: [] },
    };
    P = Object.fromEntries(sq.map(p => [p.id, p]));
    MINE = new Set(sq.map(p => p.id));
    GWS = [11, 12];
    PG = [11, 12];
    SB = { gw: 11, moves: [], ov: {}, chips: {}, source: "plan:roll", rules: { locked: [], banned: [] } };
    S.trendTeam = 1;
    HEALTH = { runs: [], last: null };
    POLL = { timer: 0, busy: false, ok: 0, err: 0 };
    REFRESH = { busy: false, msg: "" };
    ukTime = iso => String(iso || "");
    countdown = () => "2d 3h";
    timeLeft = () => "2d 3h left";
    QUIZ.loaded = true;
    QUIZ.questions = [{ date: "2026-11-20", category: "PL", question: "Top 5 scorers", answers: [1, 2, 3, 4, 5].map(r => ({ rank: r, name: "A" + r, stat: "10" })) }];
    QUIZ.dailyQuestion = QUIZ.questions[0];
    QUIZ.current = QUIZ.questions[0];
  `, ctx);

  const views = [
    ["week (next)", "S.home = 'next'; vWeek()", false],
    ["week (current)", "S.home = 'current'; vWeek()", false],
    ["planner", "vPlanner()", true],
    ["rivals", "vRivals()", true],
    ["deadlines", "vDeadlines()", true],
    ["afg", "vAfg()", true],
    ["players", "vPlayers()", true],
    ["stats", "vStats()", true],
    ["xptable", "vXpTable()", true],
    ["fixtures", "vFixtures()", true],
    ["school", "vSchool()", true],
    ["chips", "vChips()", true],
    ["review", "vReview()", true],
    ["vsmodel", "vVsModel()", true],
    ["model", "vModel()", true],
    ["health", "vHealth()", true],
    ["quiz", "vQuiz()", true],
  ];

  for (const [name, expr, wantPageTitle] of views) {
    const html = vm.runInContext(expr, ctx);
    const h1s = html.match(/<h1\b[^>]*>[\s\S]*?<\/h1>/g) || [];
    assert.equal(h1s.length, 1, `${name}: expected exactly 1 <h1>, got ${h1s.length} (${h1s.join(", ")})`);
    if (wantPageTitle) {
      assert.match(html, /<header class="page-title"><h1>[^<]+<\/h1><p>[^<]+<\/p><\/header>/, `${name}: expected Planner-style <header class="page-title"><h1>…</h1><p>…</p></header>`);
    }
  }
});

test("Home keeps the active page heading above the alert when rendering fails", () => {
  const ctx = vm.createContext({
    S: {}, D: { meta: { cur_gw: 10, next_gw: 11 } },
    store: { get: () => null }, console: { error() {} },
    rivalrySummary: () => "",
  });
  vm.runInContext(src("components/ui.js"), ctx);
  vm.runInContext(src("views/home.js"), ctx);
  const failure = new Error("Home renderer failed");
  const fail = () => { throw failure; };
  ctx.vNext = ctx.vCurrent = fail;
  for (const [tab, title] of [["next", "Next deadline"], ["current", "Current GW"]]) {
    ctx.S.home = tab;
    const html = vm.runInContext("vHome()", ctx);
    assert.deepEqual(html.match(/<h1\b[^>]*>.*?<\/h1>/gs), [`<h1>${title}</h1>`]);
    assert.match(html, /<\/h1>[\s\S]*role="alert"/);
  }
});
