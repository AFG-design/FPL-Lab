// FL-313: Re-plan with a fixed week-1 move count (the Rebuild row's "Use k FT") returns a plan with that many moves.
// Before, optimiseMoves' keep-squad baseline kept week1Moves while allowing no moves, so it was infeasible and every
// such Re-plan stopped with "No plan found (Infeasible)", even for a fit squad.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";
import makeHighs from "../site/vendor/highs.js";
import solver from "../site/plan-solver.js";

const highs = await makeHighs();
const RULES = JSON.parse(readFileSync(new URL("./fixtures/plan_rules.json", import.meta.url), "utf8"));
function planner() {
  // a fit squad 1-15 (2 GKP, 5 DEF, 5 MID, 3 FWD) at 5 xP a GW; 16 and 17 are better defenders on the market
  const positions = ["GKP", "GKP", ...Array(5).fill("DEF"), ...Array(5).fill("MID"), ...Array(3).fill("FWD"), "DEF", "DEF"];
  const players = positions.map((pos, i) => ({ id: i + 1, pos, team: i + 1, price: 5, ok: true, status: "a", chance: null,
    xp: { 10: i >= 15 ? 9 : 5, 11: i >= 15 ? 9 : 5 } }));
  const ctx = vm.createContext({ location: { hash: "" }, setTimeout, window: { FPLSolver: solver }, highs, players, RULES });
  for (const file of ["core/state", "core/model", "core/plan", "views/planner-decision", "views/planner", "views/planner-views"]) {
    vm.runInContext(readFileSync(new URL("../site/js/" + file + ".js", import.meta.url), "utf8"), ctx);
  }
  vm.runInContext(`
    D = { players, squad: players.slice(0, 15).map(p => ({ id: p.id, sell: 5 })),
      manager: { bank: 0, free_transfers: 2 }, plan_rules: RULES,
      crowd: { top10k: { n: 100, cap: {}, eo: {} } } };
    P = Object.fromEntries(players.map(p => [p.id, p]));
    GWS = PG = [10, 11];
    SB = { rules: { locked: [], banned: [] }, ov: {}, moves: [] };
    SOLVE.highs = highs;
  `, ctx);
  return expr => vm.runInContext(expr, ctx);
}

for (const k of [1, 2]) {
  test(`"Use ${k} FT" (week1Moves ${k}, as the Rebuild row asks) makes ${k} move(s) this week, no hit`, async () => {
    const r = await planner()(`optimiseMoves("balanced", { poolExtra: [16, 17], week1Moves: ${k}, maxMovesWeek: 3, skipProfitRule: true })`);
    const now = r.moves.filter(m => m.gw === 10);
    assert.equal(now.length, k, JSON.stringify(r.moves));
    assert.ok(now.every(m => m.in === 16 || m.in === 17), JSON.stringify(now));
  });
}
