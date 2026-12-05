// FL-305: the Planner's "For your rank" options: a safe captain (most-owned starter), a gamble captain (best starter
// owned by under 15%) and a gamble move (best single transfer to a player owned by under 10%), each with its cost in
// projected points. They never change the plan by themselves.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

function planner(players) {
  const ctx = vm.createContext({ location: { hash: "" } });
  for (const file of ["core/state", "core/model", "core/plan", "views/planner"]) {
    vm.runInContext(readFileSync(new URL("../site/js/" + file + ".js", import.meta.url), "utf8"), ctx);
  }
  Object.assign(ctx, { players });
  vm.runInContext(`
    function term(key, label) { return label; }
    function blankChip() { return ""; }
    T = Object.fromEntries(players.map(p => [p.team, { short: "CLB", fx: {} }]));
    S.mode = "balanced"; GWS = [10, 11]; PG = GWS.slice(0, 2);
    D = { players, meta: { built: "fixture" }, squad: players.slice(0, 4).map(p => ({ id: p.id, sell: 5 })),
          manager: { bank: 0, free_transfers: 1 } };
    P = Object.fromEntries(players.map(p => [p.id, p]));
    SB = { moves: [], rules: { locked: [], banned: [] }, ov: {} };
  `, ctx);
  return expr => vm.runInContext(expr, ctx);
}
const mk = (id, xp, own, pos = "MID") => ({ id, pos, team: id, name: "P" + id, price: 5, own, xp: { 10: xp, 11: xp } });

test("safe is the most-owned starter and gamble the best starter under 15% owned, each with its xP cost", () => {
  const run = planner([mk(1, 7.6, 30), mk(2, 7.0, 76.7), mk(3, 6.0, 8), mk(4, 6.5, 20)]);
  const o = run("capRankOptions([1,2,3,4], 1, 10)");
  assert.equal(o.safe.id, 2);
  assert.ok(Math.abs(o.safe.cost - 0.6) < 1e-9);
  assert.equal(o.gamble.id, 3);
  assert.ok(Math.abs(o.gamble.cost - 1.6) < 1e-9);
  assert.equal(o.safe.isCap, false);
});

test("a Triple Captain week doubles the cost", () => {
  const run = planner([mk(1, 7.6, 30), mk(2, 7.0, 76.7), mk(3, 6.0, 8)]);
  assert.ok(Math.abs(run("capRankOptions([1,2,3], 1, 10, 2).gamble.cost") - 3.2) < 1e-9);
});

test("says so when the captain is already the safe pick or already a gamble", () => {
  const run = planner([mk(1, 7.6, 76.7), mk(2, 7.0, 30), mk(3, 6.0, 8)]);
  assert.equal(run("capRankOptions([1,2,3], 1, 10).safe.isCap"), true);
  const html = run("capRankHTML({ xi: [1,2,3], cap: 1 }, 10, null)");
  assert.match(html, /already the safe pick|your captain is your most-owned starter/);
  const run2 = planner([mk(1, 7.6, 5), mk(2, 7.0, 76.7), mk(3, 6.0, 8)]);
  assert.match(run2("capRankHTML({ xi: [1,2,3], cap: 1 }, 10, null)"), /owned by under 15% already/);
});

test("no low-owned starter and missing ownership are said, not hidden", () => {
  const run = planner([mk(1, 7.6, 40), mk(2, 7.0, 76.7), mk(3, 6.0, null)]);
  const html = run("capRankHTML({ xi: [1,2,3], cap: 1 }, 10, null)");
  assert.match(html, /no starter this week is owned by under 15%/);
  assert.match(html, /1 starter has no ownership figure/);
});

test("the gamble move is the best single transfer to a player owned by under 10%, even when it costs points", () => {
  const players = [mk(1, 2, 30, "DEF"), mk(2, 2, 30, "MID"), mk(3, 2, 30, "FWD"), mk(4, 2, 30, "GKP"),
                   mk(5, 6, 40, "MID"), mk(6, 5, 4, "MID")];
  const run = planner(players);
  run("transferSuggestions(10)");
  const gm = run("gambleMove(10)");
  assert.equal(gm.in, 6);
  assert.equal(run("SB.moves.length"), 0);   // nothing applied by itself
});
