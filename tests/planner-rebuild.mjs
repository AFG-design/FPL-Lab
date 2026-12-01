// Multi-player squad rebuild (fpl.team / official FPL style) in the Planner:
// empty pitch slots credit real selling value to the live bank, allowing multi-move funding upgrades,
// Clear all 15, Auto-fill empty, and one atomic Confirm with full Undo.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

function app() {
  // 15 squad players (2 GKP, 5 DEF, 5 MID, 3 FWD) + 15 market players (same pos mix, distinct clubs)
  const posList = ["GKP", "GKP", ...Array(5).fill("DEF"), ...Array(5).fill("MID"), ...Array(3).fill("FWD")];
  const players = [];
  posList.forEach((pos, i) => {
    // Squad players: price 6.0 (MID #10 priced 9.0, sell 8.8; FWD #14 priced 7.0, sell 7.0)
    const price = i === 9 ? 9.0 : i === 13 ? 7.0 : 5.5;
    players.push({
      id: i + 1, name: `Sq${i + 1}`, full: `Squad ${i + 1}`, pos, team: (i % 15) + 1,
      price, ok: true, nailed: 100, dist: {}, xp: { 12: 4, 13: 4 },
    });
  });
  posList.forEach((pos, i) => {
    // Market players: cheap MID #25 (5.0), premium FWD #29 (10.5, high xP), others 5.0
    const id = 16 + i;
    const price = id === 25 ? 5.0 : id === 29 ? 10.5 : 5.0;
    const x = id === 29 ? 9 : 5;
    players.push({
      id, name: `Mkt${id}`, full: `Market ${id}`, pos, team: (i % 15) + 1,
      price, ok: true, nailed: 100, dist: {}, xp: { 12: x, 13: x },
    });
  });
  const local = new Map();
  const ctx = vm.createContext({
    location: { hash: "" }, setTimeout, players,
    localStorage: { getItem: k => local.get(k) ?? null, setItem: (k, v) => local.set(k, v) },
    document: { querySelectorAll: () => [], querySelector: () => null },
  });
  for (const file of ["core/state", "core/model", "core/plan", "views/tpaths", "views/planner", "views/planner-views"]) {
    vm.runInContext(readFileSync(new URL("../site/js/" + file + ".js", import.meta.url), "utf8"), ctx);
  }
  vm.runInContext(`
    syncPush = () => {}; render = () => {};
    D = {
      players,
      meta: { team_id: 1, next_gw: 12, built: "t" },
      squad: players.slice(0, 15).map(p => ({ id: p.id, sell: p.id === 10 ? 8.8 : p.price, buy: p.price })),
      manager: { bank: 0.5, free_transfers: 2 },
      chips: [{ key: "wildcard", available: true, from: 2, to: 19 }, { key: "freehit", available: true, from: 2, to: 19 }],
      crowd: null,
      plan_rules: { ft_value: 1.5, tie: 0.1, min_profit: 1, strategy: {} },
      recommended: {},
      plans: {},
    };
    P = Object.fromEntries(players.map(p => [p.id, p]));
    T = Object.fromEntries(Array.from({ length: 15 }, (_, k) => [k + 1, { id: k + 1, short: "T" + (k + 1), name: "Team " + (k + 1) }]));
    GWS = PG = [12, 13];
    S.mode = "balanced"; SB = null; loadSandbox();
  `, ctx);
  return expr => vm.runInContext(expr, ctx);
}

test("multi-move rebuild credits real selling prices to live bank and confirms atomically with Undo", () => {
  const run = app();
  // Start rebuild on GW12: bank starts at 0.5, MID #10 sells for 8.8, FWD #14 sells for 7.0
  run(`startRebuild(12)`);
  const midIdx = run(`RB.slots.findIndex(s => s.id === 10)`);
  const fwdIdx = run(`RB.slots.findIndex(s => s.id === 14)`);
  run(`rbRemoveSlot(${midIdx})`);
  assert.equal(run(`rbBank()`), 9.3, "0.5 bank + 8.8 real selling price of MID #10");
  run(`rbRemoveSlot(${fwdIdx})`);
  assert.equal(run(`rbBank()`), 16.3, "9.3 + 7.0 selling price of FWD #14");
  assert.equal(run(`rbDiff().valid`), false, "cannot confirm while 2 slots are empty");

  // Buy cheap MID #25 (5.0) + premium FWD #29 (10.5) -> total 15.5 <= 16.3, leaving 0.8 bank
  assert.equal(run(`rbAddPlayer(25)`), true);
  assert.equal(run(`rbAddPlayer(29)`), true);
  assert.equal(run(`rbBank()`), 0.8);
  assert.equal(run(`rbDiff().valid`), true);

  // Confirm commits both moves atomically into SB.moves and refreshes RB on the Rebuild tab
  assert.equal(run(`rbConfirm()`), 2);
  assert.equal(run(`RB.active`), true);
  assert.equal(run(`rbDiff().movesCount`), 0);
  assert.equal(run(`SB.moves.length`), 2);
  assert.equal(run(`bankAt(12)`), 0.8);

  // Single Undo restores the entire pre-rebuild plan
  run(`undoPlan()`);
  assert.equal(run(`SB.moves.length`), 0);
  assert.equal(run(`bankAt(12)`), 0.5);
});

test("multi-step Undo and Redo step backward and forward through rebuild edits", () => {
  const run = app();
  run(`startRebuild(12)`);
  const midIdx = run(`RB.slots.findIndex(s => s.id === 10)`);
  const fwdIdx = run(`RB.slots.findIndex(s => s.id === 14)`);
  run(`rbRemoveSlot(${midIdx})`);
  run(`rbRemoveSlot(${fwdIdx})`);
  run(`rbAddPlayer(25)`);
  assert.equal(run(`rbDiff().empty`), 1);
  assert.equal(run(`RB.history.length`), 3);

  // Undo add -> back to 2 empty slots
  assert.equal(run(`rbUndo()`), true);
  assert.equal(run(`rbDiff().empty`), 2);
  assert.equal(run(`RB.future.length`), 1);

  // Undo second remove -> back to 1 empty slot
  assert.equal(run(`rbUndo()`), true);
  assert.equal(run(`rbDiff().empty`), 1);

  // Redo twice -> back to MID #25 added and 1 empty slot
  assert.equal(run(`rbRedo()`), true);
  assert.equal(run(`rbRedo()`), true);
  assert.equal(run(`rbDiff().empty`), 1);
  assert.equal(run(`RB.slots.some(s => s.id === 25)`), true);
});

test("Clear all 15 credits full squad selling value and Auto-fill empty completes a valid 15-man squad", () => {
  const run = app();
  run(`startRebuild(12)`);
  run(`rbClearAll()`);
  assert.equal(run(`rbDiff().empty`), 15);
  // 0.5 + 13*5.5 + 8.8 + 7.0 = 87.8
  assert.equal(run(`rbBank()`), 87.8);

  run(`rbAutoFill()`);
  const d = JSON.parse(run(`JSON.stringify(rbDiff())`));
  assert.equal(d.empty, 0, "all 15 slots filled");
  assert.equal(d.over.length, 0, "respects 3-per-club limit");
  assert.ok(d.bank >= -0.001, `within budget (bank=${d.bank})`);
  assert.equal(d.valid, true);
});

test("rbOptOptions and rbOptSpec build FT-aware solver specs (Use all N FT, k FT, Auto, Best 15)", () => {
  const run = app();
  const wk4 = { gw: 12, ft: 4, chip: null };
  const opts = JSON.parse(run(`JSON.stringify(rbOptOptions(${JSON.stringify(wk4)}))`));
  assert.deepEqual(opts, [
    ["allft", "Use all 4 FT"],
    ["1", "Use 1 FT"],
    ["2", "Use 2 FT"],
    ["3", "Use 3 FT"],
    ["auto", "Best plan (may roll)"],
    ["wc15", "Best 15 (Wildcard)"],
  ]);

  const specAll = JSON.parse(run(`JSON.stringify(rbOptSpec("allft", ${JSON.stringify(wk4)}, 12))`));
  assert.equal(specAll.week1Moves, 4);
  assert.equal(specAll.maxMovesWeek, 4);
  assert.equal(specAll.skipProfitRule, true);

  const spec2 = JSON.parse(run(`JSON.stringify(rbOptSpec("2", ${JSON.stringify(wk4)}, 12))`));
  assert.equal(spec2.week1Moves, 2);
  assert.equal(spec2.skipProfitRule, true);

  const specAuto = JSON.parse(run(`JSON.stringify(rbOptSpec("auto", ${JSON.stringify(wk4)}, 12))`));
  assert.equal(specAuto.week1Moves, null);
  assert.equal(specAuto.skipProfitRule, false);

  const specWc = JSON.parse(run(`JSON.stringify(rbOptSpec("wc15", ${JSON.stringify(wk4)}, 12))`));
  assert.equal(specWc.chips.wildcard, 12);
  assert.equal(specWc.skipProfitRule, true);
});
