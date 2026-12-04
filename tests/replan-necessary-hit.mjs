// FL-300: Re-plan (the browser optimiser) takes a necessary hit only when no hit-free plan can field eleven who play,
// for every strategy, and never otherwise. Same rule as optimise.strategy_plans (tests/test_necessary_hit.py).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";
import makeHighs from "../site/vendor/highs.js";
import solver from "../site/plan-solver.js";

const highs = await makeHighs();
const RULES = JSON.parse(readFileSync(new URL("./fixtures/plan_rules.json", import.meta.url), "utf8"));
function planner(nOut) {
  // squad 1-15 (2 GKP, 5 DEF 3-7, 5 MID, 3 FWD); 16 and 17 are fit defenders on the market
  const positions = ["GKP", "GKP", ...Array(5).fill("DEF"), ...Array(5).fill("MID"), ...Array(3).fill("FWD"), "DEF", "DEF"];
  const players = positions.map((pos, i) => {
    const out = i >= 2 && i < 2 + nOut;   // the first nOut defenders are ruled out (FPL: injured, 0%)
    return { id: i + 1, pos, team: i + 1, price: 5, ok: true, status: out ? "i" : "a", chance: out ? 0 : null,
             xp: { 10: out ? 0 : 5, 11: out ? 0 : 5 } };
  });
  const ctx = vm.createContext({ location: { hash: "" }, setTimeout, window: { FPLSolver: solver }, highs, players, RULES });
  for (const file of ["core/state", "core/model", "core/plan", "views/planner", "views/planner-views"]) {
    vm.runInContext(readFileSync(new URL("../site/js/" + file + ".js", import.meta.url), "utf8"), ctx);
  }
  vm.runInContext(`
    D = { players, squad: players.slice(0, 15).map(p => ({ id: p.id, sell: 5 })),
      manager: { bank: 0, free_transfers: 1 }, plan_rules: RULES,
      crowd: { top10k: { n: 100, cap: {}, eo: Object.fromEntries(players.map(p => [p.id, 50])) } } };
    P = Object.fromEntries(players.map(p => [p.id, p]));
    GWS = PG = [10, 11];
    SB = { rules: { locked: [], banned: [] }, ov: {}, moves: [] };
    SOLVE.highs = highs;
  `, ctx);
  return expr => vm.runInContext(expr, ctx);
}
const gw10 = r => r.moves.filter(m => m.gw === 10);

for (const mode of ["balanced", "safe", "chase"]) {
  test(`${mode}: four defenders out, one free transfer: one necessary hit fields eleven who play`, async () => {
    const r = await planner(4)(`optimiseMoves("${mode}", { poolExtra: [16, 17] })`);
    assert.equal(gw10(r).length, 2);
    assert.ok(gw10(r).every(m => m.out >= 3 && m.out <= 6), JSON.stringify(gw10(r)));
  });
  test(`${mode}: three defenders out: the free transfer is enough, no hit`, async () => {
    const r = await planner(3)(`optimiseMoves("${mode}", { poolExtra: [16, 17] })`);
    assert.ok(gw10(r).length <= 1, JSON.stringify(r.moves));
  });
}
test("'Hits: No hits' turns the necessary hit off", async () => {
  const run = planner(4);
  run("SB.rules.maxHits = 0");
  const r = await run(`optimiseMoves("balanced", { rules: SB.rules, poolExtra: [16, 17] })`);
  assert.ok(gw10(r).length <= 1, JSON.stringify(r.moves));
});
