// Exercise Re-plan's orchestration and the shipped WASM solver together.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";
import makeHighs from "../site/vendor/highs.js";
import solver from "../site/plan-solver.js";

const highs = await makeHighs();
// data.json plan_rules as build.py writes them (optimise.py's values), FL-075: the browser solver reads these
const RULES = JSON.parse(readFileSync(new URL("./fixtures/plan_rules.json", import.meta.url), "utf8"));
function planner() {
  const positions = ["GKP", "GKP", ...Array(5).fill("DEF"), ...Array(5).fill("MID"), ...Array(3).fill("FWD"), "MID"];
  const players = positions.map((pos, i) => ({
    id: i + 1, pos, team: i + 1, price: 5, ok: true,
    // 8 is the best current captain; 16 is a profitable planned signing.
    xp: { 10: i === 15 ? 20 : i === 7 ? 8 : 4, 11: i === 15 ? 20 : i === 7 ? 8 : 4 },
  }));
  const ctx = vm.createContext({ location: { hash: "" }, setTimeout,
    window: { FPLSolver: solver }, highs, players, RULES });
  for (const file of ["core/state", "core/model", "core/plan", "views/planner-decision", "views/planner", "views/planner-views"]) {
    vm.runInContext(readFileSync(new URL("../site/js/" + file + ".js", import.meta.url), "utf8"), ctx);
  }
  vm.runInContext(`
    D = { players, squad: players.slice(0, 15).map(p => ({ id: p.id, sell: 5 })),
      manager: { bank: 0, free_transfers: 1 }, plan_rules: RULES,
      crowd: { top10k: { n: 100, cap: {}, eo: Object.fromEntries(players.map(p => [p.id, 50])) } } };
    P = Object.fromEntries(players.map(p => [p.id, p]));
    GWS = PG = [10, 11];
    SB = { rules: { locked: [], banned: [] }, ov: {}, moves: [{ gw: 10, out: 9, in: 16 }] };
    SOLVE.highs = highs;
  `, ctx);
  return expr => vm.runInContext(expr, ctx);
}

for (const mode of ["balanced", "safe", "chase"]) {
  for (const captain of [16, 9]) {
    test(`${mode}: Re-plan honours captain ${captain === 16 ? "planned signing" : "current squad player"} with an independent baseline`, async () => {
      const run = planner();
      const result = await run(`optimiseMoves("${mode}", { ov: { 10: { cap: ${captain} }, 11: { cap: ${captain} } }, poolExtra: [16] })`);
      assert.equal(result.none.moves.length, 0);
      for (const week of result.none.weeks) {
        assert.equal(week.captain, 8, "baseline captains the best projected current player");
        assert.equal(week.xi.length, 11);
        assert.ok(week.xi.includes(8));
        assert.ok(!week.xi.includes(16));
      }
      for (const gw of [10, 11]) {
        assert.equal(result.solved[gw].cap, captain);
        assert.ok(result.solved[gw].xi.includes(captain));
        assert.equal(result.solved[gw].sq.length, 15);
      }
      assert.ok(result.moves.some(m => m.gw === 10 && m.in === 16));
    });
  }
}

for (const mode of ['balanced', 'safe', 'chase']) {
  test(`${mode}: saving forbids moves only this week and preserves active plan`, async () => {
    const run = planner();
    run('D.manager.free_transfers = 5');
    const before = run('JSON.stringify(SB)');
    const result = await run(`optimiseMoves('${mode}', { week1Moves: 0 })`);
    assert.ok(result.moves.every(m => m.gw !== 10));
    assert.ok(result.moves.some(m => m.gw === 11), 'profitable later moves remain possible');
    assert.equal(run('ftTable([])[0].next'), 5);
    assert.equal(run('JSON.stringify(SB)'), before);
  });
}

test('keeping the suggested sale permits a different legal transfer', async () => {
  const run = planner();
  const result = await run('optimiseMoves("balanced", { rules: { locked: [9], banned: [], maxHits: 0 } })');
  assert.ok(result.moves.some(m => m.in === 16));
  assert.ok(result.moves.every(m => m.out !== 9));
  assert.ok(Object.values(result.solved).every(w => w.sq.includes(9)));
});

for (const mode of ["balanced", "safe", "chase"]) {
  test(`${mode}: Re-plan buys the booked player in the specified week even below the profit threshold`, async () => {
    const run = planner();
    run("P[16].xp = {10: 0, 11: 0}; SB.rules.bookings = [{gw: 11, out: 9, in: 16}]");
    const res = await run(`optimiseMoves("${mode}")`);
    assert.deepEqual(Array.from(res.moves, m => [m.gw, m.out, m.in]), [[11, 9, 16]]);
    assert.equal(res.none.moves.length, 0);
  });
}

test("an impossible booking leaves the active plan intact and reports the conflict", async () => {
  const run = planner();
  run(`SB.rules.bookings = [{gw: 10, out: 9, in: 16}]; P[16].price = 15;
       performance = {now: () => 0}; render = () => {}; sbKey = () => "team";`);
  const before = run("JSON.stringify(SB)");
  await run("runReplan()");
  assert.match(run("SOLVE.msg"), /£10.0m net with £0.0m available/);
  assert.equal(run("JSON.stringify(SB)"), before);
  run("SB.rules.locked = [9]");
  await assert.rejects(run('optimiseMoves("balanced")'), /locked/);
});

test("Re-plan identifies a first-week club limit, hit limit, and Free Hit conflict", async () => {
  const run = planner();
  run("SB.rules.bookings = [{gw: 10, out: 9, in: 16}]; for (const id of [1,2,3,16]) P[id].team = 1");
  await assert.rejects(run('optimiseMoves("safe")'), /more than three players from one club/);
  run("D.manager.free_transfers = 0");
  await assert.rejects(run('optimiseMoves("balanced")'), /only 0 free/);
  await assert.rejects(run('optimiseMoves("balanced", {chips:{freehit:10}})'), /Free Hit/);
});
