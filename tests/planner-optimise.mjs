// FL-363: the one Optimise button. The browser's answer follows the same "fewest moves that do as well" rule as the
// build's recommended plan (optimise.recommended), the build's plan is used straight away only when nothing of yours
// would change it, and solving in the background falls back to the page when it can't run.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";
import makeHighs from "../site/vendor/highs.js";
import solver from "../site/plan-solver.js";

const highs = await makeHighs();
const RULES = JSON.parse(readFileSync(new URL("./fixtures/plan_rules.json", import.meta.url), "utf8"));
// two upgrades are on offer: 16 for a midfielder (worth a lot) and 17 for a defender (worth `small` a week)
function planner({ small = 0, worker } = {}) {
  const positions = ["GKP", "GKP", ...Array(5).fill("DEF"), ...Array(5).fill("MID"), ...Array(3).fill("FWD"), "MID", "DEF"];
  const x = i => i === 15 ? 9 : i === 16 ? 4 + small : i === 7 ? 8 : 4;
  const players = positions.map((pos, i) => ({ id: i + 1, name: "P" + (i + 1), pos, team: i + 1, price: 5, ok: true, status: "a", xp: { 10: x(i), 11: x(i) } }));
  const local = new Map();
  const ctx = vm.createContext({ location: { hash: "" }, setTimeout, clearTimeout, performance, navigator: { hardwareConcurrency: 4 }, window: { FPLSolver: solver }, highs, players, RULES,
    localStorage: { getItem: k => local.get(k) ?? null, setItem: (k, v) => local.set(k, v) },
    document: { querySelector: () => null, querySelectorAll: () => [] }, ...(worker ? { Worker: worker } : {}) });
  for (const file of ["core/state", "core/model", "core/plan", "components/rating", "views/tpaths", "views/planner-decision", "views/planner", "views/planner-views"]) {
    vm.runInContext(readFileSync(new URL("../site/js/" + file + ".js", import.meta.url), "utf8"), ctx);
  }
  vm.runInContext(`
    syncPush = () => {}; render = () => {};
    D = { players, meta: { team_id: 1, next_gw: 10, built: "t" }, squad: players.slice(0, 15).map(p => ({ id: p.id, sell: 5, buy: 5 })),
      manager: { bank: 0, free_transfers: 2 }, plan_rules: RULES, chips: [], crowd: null, recommended: {}, plans: {} };
    P = Object.fromEntries(players.map(p => [p.id, p])); T = Object.fromEntries(players.map(p => [p.team, { id: p.team, short: "T" + p.team, fx: {} }]));
    GWS = PG = [10, 11]; S.mode = "balanced"; SB = null; loadSandbox(); SOLVE.highs = highs;
  `, ctx);
  return expr => vm.runInContext(expr, ctx);
}
const week1 = r => r.moves.filter(m => m.gw === 10).length;

test("fewest: a second move worth less than the margin is dropped; one worth more is kept", async () => {
  const best = await planner()(`optimiseMoves("balanced", { fewest: true, week1Moves: null })`);
  assert.equal(week1(best), 1);
  assert.ok(best.moves.some(m => m.in === 16));
  const two = await planner({ small: 6 })(`optimiseMoves("balanced", { fewest: true })`);
  assert.equal(two.moves.length, 2, "both upgrades clear the margin");
});

test("fewest never returns a plan more than the margin below the best one", async () => {
  for (const small of [0.5, 1, 1.5, 2, 3]) {
    const run = planner({ small });
    const free = await run(`optimiseMoves("balanced")`), few = await run(`optimiseMoves("balanced", { fewest: true })`);
    assert.ok(week1(few) <= week1(free));
    const gain = r => run(`gainVsNone(scoreMoves(${JSON.stringify(r.moves)}), baseScore())`), a = gain(few), b = gain(free);
    assert.ok(Number.isFinite(a) && a >= b - RULES.recommend_margin - 1e-6, `small=${small}: ${a} vs ${b}`);
  }
});

test("the build's plan answers Optimise at once, but only when nothing of yours would change it", async () => {
  const run = planner();
  run(`D.plans = { balanced_1: { weeks: [{ gw: 10, moves: [] }, { gw: 11, moves: [] }] } }; recommendedPlan = () => "balanced_1"`);
  assert.equal(run("serverBest()"), "balanced_1");
  for (const change of ["SB.rules.locked = [1]", "SB.rules.banned = [1]", "SB.rules.bookings = [{ gw: 10, out: 9, in: 16 }]", "SB.rules.maxHits = 0",
    "SB.ov = { 10: { cap: 8 } }", "SB.chips = { wildcard: 10 }", "PG = [10]", `recommendedPlan = () => null`]) {
    const r = planner();
    r(`D.plans = { balanced_1: { weeks: [{ gw: 10, moves: [] }, { gw: 11, moves: [] }] } }; recommendedPlan = () => "balanced_1"; ${change}`);
    assert.equal(r("serverBest()"), null, change);
  }
});

test("Optimise replaces the plan, keeps your captain, and asking again changes nothing and leaves Undo alone", async () => {
  const run = planner();
  run(`SB.ov = { 10: { cap: 9, start: [1], bench: [2] } }`);
  await run("optimiseTeam()");
  assert.match(run("SOLVE.msg"), /^Done/);
  assert.ok(run("SB.moves.some(m => m.in === 16)"));
  assert.equal(run("SB.ov[10].cap"), 9);
  assert.equal(run("SB.ov[10].start.length"), 0, "hand-set starters are cleared so the optimiser's lineup shows");
  const prev = run("JSON.stringify(SB.prev)"), plan = run("JSON.stringify(SB.moves)");
  await run("optimiseTeam()");
  assert.equal(run("JSON.stringify(SB.moves)"), plan);
  assert.equal(run("OPT.res.same"), true);
  assert.equal(run("JSON.stringify(SB.prev)"), prev, "Undo still goes back to the plan before Optimise");
});

test("Keep my moves: the moves already in the plan stay", async () => {
  const run = planner();
  run(`setPlan([{ gw: 10, out: 10, in: 16 }], "custom"); OPT.keep = true`);
  await run("optimiseTeam()");
  assert.ok(run("SB.moves.some(m => m.gw === 10 && m.out === 10 && m.in === 16)"));
  assert.equal(run("SB.rules.bookings?.length || 0"), 0, "they aren't turned into saved bookings");
});

test("no background thread: the answer still comes, solved on the page", async () => {
  class Broken { constructor() { setTimeout(() => this.onerror?.(), 0); } postMessage() {} terminate() {} }
  const run = planner({ worker: Broken });
  assert.equal(run("pool.off"), false);
  const r = await run(`optimiseMoves("balanced", { fewest: true })`);
  assert.equal(run("pool.off"), true);
  assert.ok(r.moves.some(m => m.in === 16));
});

test("Stop ends the solve and leaves the plan as it was", async () => {
  class Silent { postMessage() {} terminate() {} }
  const run = planner({ worker: Silent });
  const before = run("JSON.stringify(SB)"), p = run("optimiseTeam()");
  await new Promise(r => setTimeout(r, 50));
  run("stopSolve()");
  await p;
  assert.equal(run("SOLVE.msg"), "stopped");
  assert.equal(run("SOLVE.busy"), false);
  assert.equal(run("JSON.stringify(SB)"), before);
});

test("Fill completes a draft with gaps, keeps everyone else and doesn't buy back who you took out", async () => {
  const run = planner({ small: 6 });
  run(`SB.gw = 10; startRebuild(10); rbRemoveSlot(RB.slots.findIndex(s => s.id === 9))`);
  await run("rbFill()");
  assert.equal(run("rbDiff().empty"), 0, run("RB.msg"));
  assert.equal(run("rbDiff().week"), 1);
  assert.ok(run("RB.slots.some(s => s.id === 16)"));
  assert.match(run("RB.msg"), /^Filled 1 open slot/);
  assert.equal(run("SB.moves.length"), 0, "nothing changes in the plan until it's saved");
});

test("the squad rating charges no hit for a Wildcard week's moves, as the plan's own gain doesn't", () => {
  const run = planner({ small: 1 });
  run(`D.rating = { gws: [10, 11], best: { squad: D.squad.map(s => s.id), weeks: [80, 80] }, field: [40, 40], budget: 75 };
    D.manager.free_transfers = 1; setPlan([{ gw: 10, out: 9, in: 16 }, { gw: 10, out: 3, in: 17 }], "custom")`);
  assert.equal(run("squadRatingData().plan.hits"), 1);
  run(`SB.chips = { wildcard: 10 }`);
  assert.equal(run("squadRatingData().plan.hits"), 0, "and the cached figure isn't reused");
});

test("the same signings and sales paired up differently count as the same plan", async () => {
  const run = planner({ small: 6 });
  await run("optimiseTeam()");
  assert.equal(run("SB.moves.filter(m => m.gw === 10).length"), 2);
  run(`setPlan(SB.moves.slice().reverse().map(m => ({ ...m })), "custom", SB.solved)`);
  const prev = run("JSON.stringify(SB.prev)");
  await run("optimiseTeam()");
  assert.equal(run("OPT.res.same"), true);
  assert.equal(run("JSON.stringify(SB.prev)"), prev);
});

// FL-365: My team opens on the squad you own on FPL; the plan waits beside it until you optimise or make a move.
const REC = `D.plans = { best: { weeks: [{ gw: 10, in: [16], out: [9] }, { gw: 11, in: [], out: [] }] } }; D.recommended = { balanced: "best" };`;
const go = (run, view) => run(`S.view = "${view}"; S.pview = "edit"; teamFirst()`);
function opened(saved) {
  const run = planner();
  run(REC);
  run("planScore = (pl, moves) => scoreMoves(moves, null)");   // these plans carry moves only, no lineups
  if (saved) run(`store.set(sbKey(), ${JSON.stringify(saved)})`);
  run("TEAM.on = true; loadSandbox()");
  return run;
}

test("My team opens on your FPL squad, while every other page still reads the recommended plan", () => {
  const run = opened();
  go(run, "week"); assert.equal(run("SB.moves.length"), 1);
  go(run, "planner");
  assert.equal(run("SB.moves.length"), 0);
  assert.equal(run("squadAt(10).join() === D.squad.map(s => s.id).join()"), true);
  run("S.pview = 'compare'; teamFirst()"); assert.equal(run("SB.moves.length"), 1, "Compare reads the plan");
  go(run, "planner"); go(run, "week");
  assert.equal(run("mvKey(SB.moves)"), "10:9>16");
  assert.equal(run("SB.source"), "plan:best");
});

test("Optimise from your FPL team makes it the plan; Undo shows your FPL team again and keeps following the build", async () => {
  const run = opened(); go(run, "planner");
  await run("optimiseTeam()"); run("teamFirst()");
  assert.equal(run("mvKey(SB.moves)"), "10:9>16");
  assert.equal(run("TEAM.on"), false);
  assert.equal(run("optSay()"), "", "a new plan needs no message: the decision panel shows it");
  run("undoPlan(); teamFirst()");
  assert.equal(run("SB.moves.length"), 0);
  assert.equal(run("store.get(sbKey()).auto"), true);
  run(`D.plans.best.weeks[0] = { gw: 10, in: [17], out: [3] }; loadSandbox()`);
  go(run, "week"); assert.equal(run("mvKey(SB.moves)"), "10:3>17", "a new build's recommendation replaces the old one");
});

test("a saved plan is set aside, not lost: options, saves and sync keep it, and Undo restores it", () => {
  const saved = { moves: [{ gw: 11, out: 3, in: 17 }], source: "custom", ov: {}, updated: 5 };
  const run = opened(saved); go(run, "planner");
  assert.equal(run("SB.moves.length"), 0);
  assert.equal(run("SB.auto"), false);
  run("SB.rules.locked = [1]; setOv(10, o => { o.cap = 5; })");   // a lock and a captain set on the FPL team
  const kept = run("store.get(sbKey())");
  assert.equal(kept.moves.length, 1); assert.equal(kept.moves[0].in, 17); assert.equal(kept.ov[10].cap, 5);
  run("editPlan(() => { SB.moves = [{ gw: 10, out: 9, in: 16 }]; }); teamFirst()");   // a transfer from the FPL team
  assert.equal(run("mvKey(SB.moves)"), "10:9>16");
  run("undoPlan(); teamFirst()");
  assert.equal(run("SB.moves.length"), 0, "back on the FPL team");
  go(run, "week"); assert.equal(run("mvKey(SB.moves)"), "11:3>17");
});

test("optimising to no moves still replaces a saved plan, and Undo brings it back", async () => {
  const run = opened({ moves: [{ gw: 11, out: 3, in: 17 }], source: "custom", ov: {}, updated: 5 });
  run("SB.rules.banned = [16, 17]"); go(run, "planner");
  await run("runReplan()");
  assert.match(run("optSay()"), /Keep your team/);
  go(run, "week"); assert.equal(run("SB.moves.length"), 0);
  run("undoPlan()"); assert.equal(run("mvKey(SB.moves)"), "11:3>17");
});
