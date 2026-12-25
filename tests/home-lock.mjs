// FL-372: Home shows the team you have on FPL, lineup and armbands included, until you lock a plan in; what you lock in
// stays as it was then, whatever later builds or edits do to the plan.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const RIVALS = readFileSync(new URL("../site/js/views/rivals.js", import.meta.url), "utf8");

// 15 players of 4 xP; 16 is a midfielder and 17 a defender worth more. The best XI and captain differ from the FPL team's.
function app() {
  const positions = ["GKP", ...Array(3).fill("DEF"), ...Array(5).fill("MID"), ...Array(2).fill("FWD"), "GKP", "DEF", "DEF", "FWD", "MID", "DEF"];
  const x = i => i === 15 ? 9 : i === 16 ? 8 : i === 14 ? 7 : 4 - i / 100;
  const players = positions.map((pos, i) => ({ id: i + 1, name: "P" + (i + 1), pos, team: i + 1, price: 5, ok: true, status: "a", xp: { 10: x(i), 11: x(i) } }));
  const local = new Map();
  const ctx = vm.createContext({ location: { hash: "" }, setTimeout, clearTimeout, performance, navigator: {}, window: {}, players,
    localStorage: { getItem: k => local.get(k) ?? null, setItem: (k, v) => local.set(k, v) }, document: { querySelector: () => null, querySelectorAll: () => [] } });
  for (const f of ["core/state", "core/model", "core/plan", "views/tpaths"]) vm.runInContext(readFileSync(new URL(`../site/js/${f}.js`, import.meta.url), "utf8"), ctx);
  vm.runInContext(`syncPush = () => {}; render = () => {};
    D = { players, meta: { team_id: 1, next_gw: 10, squad_gw: 9, built: "t" }, squad: players.slice(0, 15).map((p, i) => ({ id: p.id, slot: i + 1, cap: i === 5, vice: i === 6, sell: 5, buy: 5 })),
      manager: { bank: 0, free_transfers: 2 }, plan_rules: {}, chips: [], crowd: null, recommended: { balanced: "best" },
      plans: { best: { weeks: [{ gw: 10, in: [16], out: [9] }, { gw: 11, in: [], out: [] }] } } };
    P = Object.fromEntries(players.map(p => [p.id, p])); T = Object.fromEntries(players.map(p => [p.team, { id: p.team, short: "T" + p.team, fx: {} }]));
    GWS = PG = [10, 11]; S.view = "week"; SB = null; loadSandbox();
    home = () => { const h = homeTeam(), w = withPlan(h.plan, () => scoreMoves(SB.moves).weeks[0]);
      return { locked: h.locked, lost: h.lost, xi: w.team.xi.slice().sort((a, b) => a - b).join(), bench: w.team.bench.join(), cap: w.team.cap, vice: w.team.vice, n: w.n }; };`, ctx);
  return code => { const v = vm.runInContext(code, ctx); return v && typeof v === "object" ? JSON.parse(JSON.stringify(v)) : v; };
}
const FPL = { locked: false, lost: false, xi: "1,2,3,4,5,6,7,8,9,10,11", bench: "12,13,14,15", cap: 6, vice: 7, n: 0 };

test("nothing locked in: Home is the FPL team, with its own XI, bench order and armbands, not the recommended plan", () => {
  const run = app();
  assert.equal(run("SB.moves.length"), 1, "the plan is still the recommendation");
  assert.deepEqual(run("home()"), FPL);
  assert.equal(run("sameAsHome()"), false);
});

test("making or saving a plan doesn't change Home; locking it in does, and Unlock goes back", () => {
  const run = app();
  run("editPlan(() => { SB.moves = [{ gw: 10, out: 4, in: 17 }]; })");
  assert.deepEqual(run("home()"), FPL);
  assert.equal(run("lockPlan()"), "");
  const h = run("home()");
  assert.ok(h.locked && h.n === 1 && h.xi.split(",").includes("17") && h.cap === 17);
  assert.equal(run("sameAsHome()"), true);
  run("unlockPlan()");
  assert.deepEqual(run("home()"), FPL);
  assert.equal(run("mvKey(SB.moves)"), "10:4>17", "unlocking keeps the plan");
});

test("a locked team survives a reload, new projections, a new recommendation and later edits", () => {
  const run = app();
  run("lockPlan()");
  const locked = run("home()");
  run(`P[2].xp = { 10: 30, 11: 30 }; P[13].xp = { 10: 20, 11: 20 }; D.plans.best.weeks[0] = { gw: 10, in: [17], out: [3] }; loadSandbox()`);
  assert.equal(run("mvKey(SB.moves)"), "10:3>17", "the plan follows the new build");
  assert.deepEqual(run("home()"), locked);
  assert.equal(run("sameAsHome()"), false);
  run("setPlan([], 'custom')"); assert.deepEqual(run("home()"), locked);
  run("undoPlan()"); assert.deepEqual(run("home()"), locked);
});

test("a captain change alone can be locked in, and withPlan always puts the plan back", () => {
  const run = app();
  run("setPlan([], 'custom'); setOv(10, o => { o.start = [1,2,3,4,5,6,7,8,9,10,11]; o.bench = [12,13,14,15]; o.order = [13,14,15]; o.cap = 6; o.vice = 7; })");
  assert.equal(run("sameAsHome()"), true, "the same team: nothing to lock in");
  run("setOv(10, o => { o.cap = 8; })");
  assert.equal(run("sameAsHome()"), false);
  run("lockPlan()"); assert.equal(run("home().cap"), 8);
  const was = run("JSON.stringify(completePlan())");
  run("try { withPlan(fplTeam(), () => { throw new Error('x'); }); } catch (e) {}");
  assert.equal(run("JSON.stringify(completePlan())"), was);
});

test("a new gameweek starts from the FPL team; a locked plan that no longer fits says so; an over-budget one is refused", () => {
  const run = app();
  run("lockPlan(); D.meta.next_gw = 11; GWS = PG = [11]; loadSandbox()");
  assert.equal(run("home().locked"), false);
  run("D.meta.next_gw = 10; GWS = PG = [10, 11]; loadSandbox()"); assert.equal(run("home().locked"), true);
  run("delete P[16]; loadSandbox()");
  assert.deepEqual(run("home()"), { ...FPL, lost: true });
  const dear = app(); dear("P[16].price = 9");
  assert.match(dear("lockPlan()"), /£4\.0m over budget in GW10/);
  assert.equal(dear("SB.lock"), null);
});

test("Rivals compares the team Home shows, not a plan that isn't locked in (FL-374)", () => {
  const run = app();
  run(`seasonOver = () => false; rival = { picks: [1,2,3,4,5,6,7,8,16,10,11].map(i => [i, i === 6 ? 2 : 1]).concat([[12, 0], [13, 0], [14, 0], [15, 0]]) };`);
  run(RIVALS);
  const cmp = () => run("(() => { const t = recTeam(), c = cmpDiffs(rival, t); return { cap: t.cap, shared: c.shared, mine: c.mineOnly.map(r => r.id), theirs: c.theirsOnly.map(r => r.id), name: recName() }; })()");
  assert.equal(run("SB.moves.length"), 1, "a plan is suggested: 9 out, 16 in");
  const fpl = { cap: 6, shared: 14, mine: [9], theirs: [16], name: "your FPL team (no changes locked in)" };
  assert.deepEqual(cmp(), fpl);
  assert.equal(run("lockPlan()"), "");
  const l = cmp();
  assert.equal(l.name, "the team you locked in");
  assert.equal(l.shared, 15, "shared players count the signing you locked in");
  assert.ok(l.cap === 16 && l.mine.includes(16));
  run("unlockPlan()");
  assert.deepEqual(cmp(), fpl);
});
