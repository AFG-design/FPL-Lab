// Editing My team in the Planner (fpl.team / official FPL style; the Build tab until FL-368):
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
  for (const file of ["core/state", "core/model", "core/plan", "views/tpaths", "views/planner-decision", "views/planner", "views/planner-views"]) {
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

  // Confirm commits both moves atomically into SB.moves and restarts the draft from the saved plan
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

// FL-363: the draft used to start after the week's planned moves but count its free transfers from before them, so a
// second edit looked free (or was charged twice). The whole week's transfers are one count.
test("a draft on a week that already has moves counts the whole week once, and saving replaces that week", () => {
  const run = app();
  run(`setPlan([{ gw: 12, out: 10, in: 25 }, { gw: 13, out: 11, in: 26 }], "custom"); startRebuild(12)`);
  assert.equal(run(`rbDiff().week`), 1, "the planned move is this week's one transfer");
  assert.equal(run(`rbDiff().movesCount`), 0, "nothing to save yet");
  assert.equal(run(`rbBank()`), run(`bankAt(12)`), "the bank is the plan's");
  run(`rbRemoveSlot(RB.slots.findIndex(s => s.id === 14)); rbAddPlayer(30)`);
  assert.equal(run(`rbDiff().week`), 2);
  assert.equal(run(`rbConfirm()`), 2);
  assert.deepEqual(JSON.parse(run(`JSON.stringify(SB.moves.filter(m => m.gw === 12).map(m => m.in).sort())`)), [25, 30]);
  assert.equal(run(`SB.moves.filter(m => m.gw === 13).length`), 1, "a later move that still works is kept");
  assert.equal(run(`scoreMoves(SB.moves).weeks[0].hits`), 0, "2 transfers, 2 free: no hit");
});

test("putting the original player back saves a week with no transfers", () => {
  const run = app();
  run(`setPlan([{ gw: 12, out: 10, in: 25 }], "custom"); startRebuild(12); rbRemoveSlot(RB.slots.findIndex(s => s.id === 25))`);
  assert.equal(run(`rbAddPlayer(10)`), true);
  assert.equal(run(`rbBank()`), 0.5, "he costs what you'd have sold him for, not a round trip");
  assert.equal(run(`rbConfirm()`), 0);
  assert.equal(run(`SB.moves.length`), 0);
});

test("a draft restarts from the plan when the plan changes elsewhere, and says so if it had edits", () => {
  const run = app();
  run(`sandboxSummary = () => scoreMoves(SB.moves)`);
  run(`startRebuild(12); rbRemoveSlot(0); setPlan([{ gw: 12, out: 10, in: 25 }], "custom")`);
  run(`SB.gw = 12; rbSync()`);
  assert.equal(run(`rbDiff().empty`), 0);
  assert.ok(run(`RB.slots.some(s => s.id === 25)`));
  assert.match(run(`RB.msg`), /unsaved GW12 changes were dropped/);
});

test("Fill asks the solver to keep the draft, never buys back who you took out, and plans a Wildcard as one", () => {
  const run = app();
  const spec = (chip, g = 12) => JSON.parse(run(`JSON.stringify(rbFillSpec({ gw: ${g}, ft: 2, chip: ${JSON.stringify(chip)} }, ${g}))`));
  run(`startRebuild(12); rbRemoveSlot(RB.slots.findIndex(s => s.id === 10))`);
  let s = spec(null);
  assert.equal(s.rules.locked.length, 14);
  assert.deepEqual(s.rules.banned, [10]);
  assert.equal(s.chips.wildcard, undefined, "within the free transfers: an ordinary week");
  run(`setPlan([{ gw: 12, out: 10, in: 25 }], "custom"); startRebuild(12); rbRemoveSlot(RB.slots.findIndex(s => s.id === 25))`);
  assert.deepEqual(spec(null).rules.banned, [25], "a planned signing you take out isn't bought again; the player he replaced may stay");
  run(`undoPlan(); startRebuild(12); rbRemoveSlot(RB.slots.findIndex(s => s.id === 10))`);
  run(`rbRemoveSlot(RB.slots.findIndex(s => s.id === 11)); rbRemoveSlot(RB.slots.findIndex(s => s.id === 14))`);
  s = spec(null);
  assert.equal(s.chips.wildcard, 12, "3 changes on 2 free transfers: still answered (the hit is shown before saving)");
  run(`rbClearAll()`);
  s = spec(null);
  assert.deepEqual([s.rules.locked, s.rules.banned, s.chips.wildcard, s.fewest], [[], [], undefined, true], "all cleared, no chip: the best plan your free transfers allow");
  assert.equal(spec("wildcard").chips.wildcard, 12);
  assert.deepEqual(spec("freehit").gws, [12], "a Free Hit squad lasts one week");
});

// FL-368: My team turns into the draft while it differs from the plan, and back when it doesn't
test("a swap is one undoable step, needs the same position, a new player and room at his club, and may go over budget", () => {
  const run = app();
  run(`startRebuild(12)`);
  assert.equal(run(`rbDirty()`), false);
  assert.match(run(`rbSwap(14, 25)`), /is a MID/);
  assert.match(run(`rbSwap(14, 13)`), /already in your team/);
  assert.match(run(`rbSwap(29, 30)`), /isn't in the team/);
  assert.equal(run(`RB.history.length`), 0, "a refused swap changes nothing");
  assert.equal(run(`rbSwap(14, 29)`), "");
  assert.equal(run(`rbBank()`), -3, "0.5 + 7.0 - 10.5: over budget is shown, not blocked");
  assert.equal(run(`rbDiff().valid`), false);
  assert.equal(run(`rbConfirm()`), false, "but it can't be saved");
  assert.equal(run(`SB.moves.length`), 0);
  assert.equal(run(`rbDirty()`), true);
  assert.equal(run(`rbUndo()`), true);
  assert.equal(run(`rbDirty()`), false, "one Undo takes the whole swap back");
  run(`P[29].team = 1; P[1].team = P[2].team = P[3].team = 1`);
  assert.match(run(`rbSwap(14, 29)`), /4 players from Team 1: FPL allows 3/);
});

test("a gap remembers the player who left, not a signing tried in between", () => {
  const run = app();
  run(`startRebuild(12); rbSwap(10, 25); rbRemoveSlot(RB.slots.findIndex(s => s.id === 25))`);
  assert.equal(run(`RB.slots.find(s => !s.id).was`), 10);
});

test("the gain shown before saving is the gain after saving, hits and later moves included", () => {
  const run = app();
  run(`setPlan([{ gw: 13, out: 10, in: 25 }], "custom"); SB.gw = 12; startRebuild(12)`);
  run(`rbSwap(10, 26); rbSwap(11, 27); rbSwap(9, 24)`);   // 3 transfers on 2 free; the GW13 sale of #10 can't happen now
  const p = JSON.parse(run(`JSON.stringify((() => { const p = rbPlanned(), sc = scoreMoves(p.moves, null, p.chips); return { lost: p.lost, hits: sc.weeks[0].hits, gain: gainVsNone(sc, baseScore()) }; })())`));
  assert.equal(p.lost, 1);
  assert.equal(p.hits, 1);
  assert.equal(run(`rbConfirm()`), 3);
  assert.ok(Math.abs(run(`gainVsNone(scoreMoves(SB.moves), baseScore())`) - p.gain) < 1e-9);
  assert.match(run(`RB.msg`), /1 later move no longer fits, so it was dropped/);
});

test("Play Wildcard instead changes nothing until the draft is saved, then plays it in place of the week's chip; Undo takes both back", () => {
  const run = app();
  run(`D.chips.push({ key: "bboost", available: true, from: 2, to: 19 }); setChipPin("bboost", 12); startRebuild(12)`);
  run(`rbSwap(10, 25); rbSwap(11, 26); rbSwap(12, 27); RB.wc = true`);
  assert.deepEqual(JSON.parse(run(`JSON.stringify(SB.chips)`)), { bboost: 12 }, "the plan keeps its chip while you edit");
  assert.deepEqual(JSON.parse(run(`JSON.stringify(rbWeek(scoreMoves(SB.moves).weeks[0], rbDiff()))`)), { chip: "wildcard", free: true, hits: 0 });
  assert.equal(run(`rbConfirm()`), 3);
  assert.deepEqual(JSON.parse(run(`JSON.stringify(SB.chips)`)), { wildcard: 12 });
  assert.equal(run(`scoreMoves(SB.moves).weeks[0].hits`), 0);
  run(`undoPlan()`);
  assert.deepEqual(JSON.parse(run(`JSON.stringify([SB.moves.length, SB.chips])`)), [0, { bboost: 12 }]);
});

test("unsaved changes survive a redraw and a data refresh, and are dropped out loud when the week, the squad or a player goes", () => {
  const run = app();
  const edit = () => run(`SB.gw = 12; startRebuild(12); rbSwap(10, 25); rbSync()`);
  edit();
  assert.equal(run(`RB.slots.some(s => s.id === 25)`), true);
  assert.equal(run(`RB.msg`), "");
  run(`SB.gw = 13; rbSync()`);
  assert.match(run(`RB.msg`), /unsaved GW12 changes were dropped/);
  edit(); run(`D.meta.next_gw = 13; rbSync()`);
  assert.match(run(`RB.msg`), /dropped/, "a new gameweek's data");
  run(`D.meta.next_gw = 12`); edit(); run(`delete P[25]; rbSync()`);
  assert.match(run(`RB.msg`), /dropped/, "his signing left the data");
  assert.equal(run(`rbDirty()`), false);
});

test("suggested swaps never cost a hit you haven't been told about, and leave locked and never-pick players alone", () => {
  const run = app();
  run(`startRebuild(12)`);
  const pairs = () => [...run(`(() => { const diff = rbDiff(), p = rbPlanned(), sc = scoreMoves(p.moves, null, p.chips), now = sandboxSummary().gain;
    return rbSwapsHTML(12, diff, { sc, now, gain: gainVsNone(sc, baseScore()) - now, legal: diff.valid }); })()`).matchAll(/data-rbpair="(\d+):(\d+)"/g)].map(m => [+m[1], +m[2]]);
  run(`D.players.forEach(p => { p.status = "a"; }); rbSwap(10, 25)`);
  assert.ok(pairs().length > 0, "one of two free transfers left: there is a swap to offer");
  run(`SB.rules.locked = [1, 2, 3, 4, 5, 6, 7]; SB.rules.banned = [29]`);
  assert.ok(pairs().every(([o, i]) => o > 7 && i !== 29), JSON.stringify(pairs()));
  run(`SB.rules.locked = []; rbSwap(11, 26)`);
  assert.ok(pairs().every(([o]) => o === 25 || o === 26), "both free transfers used: only this week's signings can change");
});
