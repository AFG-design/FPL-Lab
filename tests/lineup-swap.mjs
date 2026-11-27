// A drag swap remembers only the two players swapped, so the rest of the XI keeps following the projections; a saved
// lineup that has fallen behind the best XI is flagged (lineupBehind) and can be reset without losing the captain.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

function site() {
  // 2 GKP, 5 DEF, 5 MID, 3 FWD. Best XI on these numbers: 1; 3,4,5; 8,9,10,11,12; 13,14 (3-5-2: FWD 15 lowest)
  const positions = ["GKP", "GKP", ...Array(5).fill("DEF"), ...Array(5).fill("MID"), ...Array(3).fill("FWD")];
  const xp = [5, 1, 4, 4.5, 4.4, 2, 1.5, 4.2, 4.1, 4.0, 3.9, 3.8, 6, 5.5, 2.5];
  const players = positions.map((pos, i) => ({ id: i + 1, name: "P" + (i + 1), pos, team: i + 1, price: 5, ok: true, xp: { 10: xp[i] } }));
  const ctx = vm.createContext({ location: { hash: "" }, setTimeout, clearTimeout, players,
    document: { createElement: () => ({ classList: { add() {}, remove() {} }, setAttribute() {} }), body: { appendChild() {} }, querySelectorAll: () => [], querySelector: () => null, addEventListener() {} },
    window: { addEventListener() {} }, addEventListener() {} });
  for (const file of ["core/state", "core/model", "core/plan", "components/drag"]) {
    vm.runInContext(readFileSync(new URL("../site/js/" + file + ".js", import.meta.url), "utf8"), ctx);
  }
  vm.runInContext(`
    D = { players, squad: players.map(p => ({ id: p.id, sell: 5 })), manager: { bank: 0, free_transfers: 1 }, meta: { next_gw: 10 } };
    P = Object.fromEntries(players.map(p => [p.id, p]));
    GWS = PG = [10];
    SB = { gw: 10, rules: { locked: [], banned: [] }, ov: {}, moves: [], chips: {}, source: "" };
    saveSandbox = () => {}; render = () => {}; toast = () => {};
  `, ctx);
  return expr => vm.runInContext(expr, ctx);
}
const ids = a => JSON.parse(JSON.stringify(a)).sort((x, y) => x - y);

test("auto XI is the best 11 by xP", () => {
  const run = site();
  assert.deepEqual(ids(run("bestXI(squadAt(10), 10).xi")), [1, 3, 4, 5, 8, 9, 10, 11, 12, 13, 14]);
});

test("a drag swap saves only the two players swapped", () => {
  const run = site();
  run("dropOn(12, 'pitch', 15)");   // MID 12 (starter) dropped on FWD 15 (sub): 15 starts, 12 is benched
  assert.deepEqual(ids(run("SB.ov[10].start")), [15]);
  assert.deepEqual(ids(run("SB.ov[10].bench")), [12]);
  const xi = ids(run("bestXI(squadAt(10), 10).xi"));
  assert.ok(xi.includes(15) && !xi.includes(12));
  assert.equal(xi.length, 11);
});

test("after a swap, the rest of the XI still follows changed projections", () => {
  const run = site();
  run("dropOn(12, 'pitch', 15)");
  run("P[11].xp[10] = 0.5; P[6].xp[10] = 4.6");   // MID 11 falls away, DEF 6 (a sub) overtakes him
  const xi = ids(run("bestXI(squadAt(10), 10).xi"));
  assert.ok(xi.includes(6), "the sub who overtook a starter now starts");
  assert.ok(!xi.includes(11));
  assert.ok(xi.includes(15) && !xi.includes(12), "your swap still holds");
  // only your own swap differs from the best XI (15 at 2.5 starting over 12 at 3.8), not the rest of the lineup
  const b = run("lineupBehind(10, squadAt(10))");
  assert.deepEqual(ids(b.start), [12]);
  assert.deepEqual(ids(b.bench), [15]);
  assert.ok(Math.abs(b.gap - 1.3) < 1e-9);
});

test("a stale fully locked lineup is flagged, and reset keeps the captain", () => {
  const run = site();
  // the old behaviour: all 11 starters and the bench locked, then projections change
  run("SB.ov[10] = { start: [1, 3, 4, 5, 8, 9, 10, 11, 12, 13, 14], bench: [2, 6, 7, 15], cap: 14 }");
  run("P[11].xp[10] = 0.5; P[6].xp[10] = 4.6");
  const b = run("lineupBehind(10, squadAt(10))");
  assert.ok(b, "flagged");
  assert.ok(Math.abs(b.gap - 4.1) < 1e-9, `gap ${b.gap}`);
  assert.deepEqual(ids(b.start), [6]);
  assert.deepEqual(ids(b.bench), [11]);
  assert.match(run("lineupBehindNote(10, squadAt(10))"), /project 4\.1 xP below the best XI/);
  run("resetLineup(10)");
  assert.equal(run("SB.ov[10].start"), undefined);
  assert.equal(run("SB.ov[10].cap"), 14, "captain choice kept");
  assert.equal(run("lineupBehind(10, squadAt(10))"), null);
  assert.equal(run("bestXI(squadAt(10), 10).cap"), 14);
});

test("reset with no captain or vice choice removes the week's entry", () => {
  const run = site();
  run("SB.ov[10] = { start: [15], bench: [12] }");
  run("resetLineup(10)");
  assert.equal(run("SB.ov[10]"), undefined);
});
