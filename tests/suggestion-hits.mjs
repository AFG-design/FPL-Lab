// Run the Planner's actual suggestion engine with a small, deterministic transfer market.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

function planner(mode, spare = false, pair = false, horizon = 2) {
  const ctx = vm.createContext({ location: { hash: "" } });
  for (const file of ["core/state", "core/model", "core/plan", "views/planner"]) {
    vm.runInContext(readFileSync(new URL("../site/js/" + file + ".js", import.meta.url), "utf8"), ctx);
  }
  const positions = ["DEF", "MID", "FWD", "GKP", "DEF", "MID", "FWD", "GKP"];
  const players = positions.map((pos, i) => ({
    id: i + 1, pos, team: i + 1, name: String(i + 1), price: 5,
    xp: { 10: i === 4 ? 15 : 1, 11: i === 4 ? 15 : 1 },
  }));
  // In the pair case the upgrade costs £1m more and a keeper sale funds it.
  if (pair) { players[4].price++; players[7].price--; }
  Object.assign(ctx, { players, mode, spare, pair, horizon });
  vm.runInContext(`
    function term(key, label) { return label; }
    function blankChip() { return ""; }
    T = Object.fromEntries(players.map(p => [p.team, { short: "CLB", fx: {} }]));
    S.mode = mode; GWS = [10, 11]; PG = GWS.slice(0, horizon);
    D = { players, meta: { built: "fixture" }, squad: players.slice(0,4).map(p => ({ id: p.id, sell: 5 })),
          manager: { bank: 0, free_transfers: (pair ? 2 : 1) + Number(spare) } };
    P = Object.fromEntries(players.map(p => [p.id, p]));
    SB = { moves: [{ gw: 11, out: 2, in: 6 }, { gw: 11, out: 3, in: 7 }],
           rules: { locked: [2,3], banned: [] }, ov: {} };
  `, ctx);
  return expr => vm.runInContext(expr, ctx);
}

for (const pair of [false, true]) {
  const kind = pair ? "pair" : "single";
  const list = pair ? "pairSuggestions(10)" : "transferSuggestions(10)";
  for (const mode of ["balanced", "safe", "chase"]) {   // FL-300: Chase rank no longer takes a hit for points
    test(kind + " in " + mode + " cannot spend GW11's rolled transfer", () => {
      assert.equal(planner(mode, false, pair)(list + ".length"), 0);
      assert.equal(planner(mode, false, pair, 1)(list + ".length"), 0);
    });
    test(kind + " in " + mode + " can use a spare free transfer", () => {
      assert.ok(planner(mode, true, pair)(list + ".length") > 0);
    });
  }
}

// FL-300: a necessary hit. GW10's free transfer is already used (2 -> 6), and starter 1 can't play: selling him for
// the 15-point defender costs a -4 this week, which is the only hit any strategy may suggest.
function necessaryCase(mode, { status = "i", chance = 0, maxHits = null } = {}) {
  const run = planner(mode, false, false);
  run(`players[0].status = ${JSON.stringify(status)}; players[0].chance = ${chance}; players[0].xp = { 10: 0, 11: 0 };
       D.manager.free_transfers = 1; D.plan_rules = { necessary_hits: 1, min_profit: 1.1 };
       SB.moves = [{ gw: 10, out: 2, in: 6 }]; SB.rules = { locked: [], banned: [], maxHits: ${maxHits} };`);
  return run;
}
for (const mode of ["balanced", "safe", "chase"]) {
  test(mode + ": a necessary hit is suggested when a starter has no chance of playing", () => {
    const run = necessaryCase(mode);
    assert.ok(run(`transferSuggestions(10).some(s => s.out === 1 && s.in === 5 && s.hitWeeks.length === 1 && s.hitWeeks[0].gw === 10)`));
    assert.match(run("suggestionsHTML(10)"), /Necessary hit/);
  });
}
test("no hit when the flag isn't 'no chance' (doubtful, or a flag with no chance given)", () => {
  for (const [status, chance] of [["d", 25], ["i", null]]) {
    assert.ok(necessaryCase("balanced", { status, chance })("transferSuggestions(10).every(s => !s.hitWeeks.length)"));
  }
});
test("'Hits: No hits' turns the necessary hit off", () => {
  assert.ok(necessaryCase("balanced", { maxHits: 0 })("transferSuggestions(10).every(s => !s.hitWeeks.length)"));
});
