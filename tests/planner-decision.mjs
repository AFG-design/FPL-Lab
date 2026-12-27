// FL-385: Planner → My team's decision panel. The row's figures are each plan's gain minus waiting's; the panel says where
// it stands when there's no row, a player is out, the plan needs a hit or is over budget; and a row from an old solve is
// never shown for new settings.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";
import makeHighs from "../site/vendor/highs.js";
import solver from "../site/plan-solver.js";

const highs = await makeHighs();
const RULES = JSON.parse(readFileSync(new URL("./fixtures/plan_rules.json", import.meta.url), "utf8"));
// 15 players at 4 a week (8, a midfielder, 8); on offer: 16 (MID, 9 a week) and 17 (DEF, 4 + small)
function app({ small = 0, ft = 2, width = 1280, plans = true, rec = "one" } = {}) {
  const positions = ["GKP", "GKP", ...Array(5).fill("DEF"), ...Array(5).fill("MID"), ...Array(3).fill("FWD"), "MID", "DEF"];
  const x = i => i === 15 ? 9 : i === 16 ? 4 + small : i === 7 ? 8 : 4;
  const players = positions.map((pos, i) => ({ id: i + 1, name: "P" + (i + 1), pos, team: i + 1, price: 5, ok: true, status: "a", news: "", nailed: 90, dist: {}, xp: { 10: x(i), 11: x(i) } }));
  const local = new Map();
  const ctx = vm.createContext({ location: { hash: "" }, setTimeout, clearTimeout, performance, navigator: { hardwareConcurrency: 4 }, innerWidth: width, window: { FPLSolver: solver }, highs, players, RULES, ft, small,
    localStorage: { getItem: k => local.get(k) ?? null, setItem: (k, v) => local.set(k, v) },
    document: { querySelector: () => null, querySelectorAll: () => [] } });
  for (const f of ["core/state", "core/model", "components/ui", "core/plan", "components/rating", "components/moves-summary", "views/tpaths", "views/planner-decision", "views/planner", "views/planner-views"]) {
    vm.runInContext(readFileSync(new URL("../site/js/" + f + ".js", import.meta.url), "utf8"), ctx);
  }
  vm.runInContext(`
    syncPush = () => {}; render = () => {}; whyIn = whyOut = () => "";
    const wk = (gw, i, o) => ({ gw, in: i, out: o, xi: [], bench: [], captain: 0 });
    D = { players, meta: { team_id: 1, next_gw: 10, built: "t" }, squad: players.slice(0, 15).map(p => ({ id: p.id, sell: 5, buy: 5 })),
      manager: { bank: 0, free_transfers: ft }, plan_rules: RULES, chips: [], crowd: null, recommended: ${plans} ? { balanced: "${rec}" } : {},
      plans: ${plans} ? { roll: { vs_roll: 0, weeks: [wk(10, [], []), wk(11, [16], [9])] },
        one: { vs_roll: 5, weeks: [wk(10, [16], [9]), wk(11, [], [])] },
        two: { vs_roll: 5, weeks: [wk(10, [16, 17], [9, 3]), wk(11, [], [])] } } : {} };
    P = Object.fromEntries(players.map(p => [p.id, p])); T = Object.fromEntries(players.map(p => [p.team, { id: p.team, short: "T" + p.team, fx: {} }]));
    GWS = PG = [10, 11]; S.mode = "balanced"; SB = null; loadSandbox(); SOLVE.highs = highs; TEAM.on = true;
  `, ctx);
  return expr => vm.runInContext(expr, ctx);
}
const text = h => h.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
const panel = run => run("moveDecision(sandboxSummary())");
const row = html => [...html.matchAll(/data-choice="([^"]+)" aria-pressed="(\w+)"[^>]*class="(\w*)"[^>]*><span>([^<]+)<\/span>.*?<b>([^<]+)<\/b>/g)].map(m => ({ k: m[1], on: m[2] === "true", rec: m[3] === "rec", name: m[4], v: m[5] }));

test("before you optimise: the build's plans in a row against waiting, which is 0, with the pick marked and none chosen", () => {
  const run = app(), html = panel(run), r = row(html);
  assert.deepEqual(r.map(x => x.name), ["Wait", "1 move", "2 moves"]);
  assert.equal(r[0].v, "0");
  assert.deepEqual(r.map(x => x.rec), [false, true, false]);
  assert.ok(r.every(x => !x.on));
  const want = run(`(() => { const g = k => pvKeyScore(k); return gainVsNone(g("one").sc, pvBase()) - gainVsNone(g("roll").sc, pvBase()); })()`);
  assert.equal(r[1].v, run(`(() => { const g = k => r1(gainVsNone(pvKeyScore(k).sc, pvBase())); return sgn(g("one") - g("roll")); })()`), "the figures as shown add up");
  assert.ok(want > 0 && want < run(`gainVsNone(pvKeyScore("one").sc, pvBase())`), "waiting makes its move later, so it isn't worth nothing");
  assert.match(text(html), /Model's pick Make 1 move now .* vs waiting a week/);
  assert.match(html, /data-optimise="1">Optimise my team/);
  assert.doesNotMatch(html, /data-undo=/, "the pick's moves aren't yours to remove yet");
});

test("choosing one puts exactly that plan on the pitch; the pick is one tap away", () => {
  const run = app();
  run(`useChoice("two"); TEAM.on = false`);
  assert.equal(run("SB.moves.length"), 2);
  const html = panel(run);
  assert.deepEqual(row(html).filter(x => x.on).map(x => x.k), ["two"]);
  assert.match(html, /data-optimise="1">Use the model's pick/, "the build has already answered it, so Optimise puts the pick back at once");
  assert.equal(run("serverBest()"), "one");
  assert.match(text(html), /^Your plan Make 2 moves now/);
  assert.match(html, /data-lockin="1">Lock in/);
});

test("the pick is to wait: said first, with no gain beside it and the reason from the same figures and threshold", () => {
  const html = panel(app({ rec: "roll" }));
  assert.match(text(html), /Model's pick Wait this week/);
  assert.doesNotMatch(html, /dec-gain/);
  assert.match(html, /class="dec-why">(The best move now gains|No move now beats waiting)/);
  assert.match(html, /Wait and you'll have 3 free transfers in GW11/);
});

test("no plans in the build: no figures, and it says why instead of guessing", () => {
  const html = panel(app({ plans: false }));
  assert.equal(row(html).length, 0);
  assert.doesNotMatch(html, /dec-gain|undefined|NaN/);
  assert.match(text(html), /Find your best moves This update has no ready-made plan/);
});

test("an option set: the build's row no longer answers it; Optimise does, with a plan for each number of moves", async () => {
  const run = app({ small: 6 });
  run("SB.rules.banned = [17]");
  assert.equal(run("planChoices()"), null);
  assert.match(text(panel(run)), /Set in Options: .*Optimise to compare/);
  await run("optimiseTeam()"); run("TEAM.on = false");
  const r = row(panel(run));
  assert.deepEqual(r.slice(0, 2).map(x => x.name), ["Wait", "1 move"]);
  assert.equal(r.filter(x => x.rec && x.on).length, 1, "the answer is the pick and it's on the pitch");
  assert.ok(run("planChoices().list.every(x => x.moves.every(m => m.in !== 17))"), "every choice keeps to the rule");
  run("SB.rules.banned = [16]");
  assert.equal(run("planChoices()"), null, "a row solved for other settings isn't shown for these");
});

test("every choice's label is the number of moves its plan makes now", async () => {
  const run = app({ small: 6, ft: 3 });
  run("SB.rules.maxHits = 0"); await run("runReplan()"); assert.match(run("SOLVE.msg"), /^Done/);
  const n = JSON.parse(run("JSON.stringify(planChoices().list.map(x => [x.n, x.moves.filter(m => m.gw === 10).length, scoreMoves(x.moves).weeks[0].hits]))"));
  assert.ok(n.length >= 3);
  n.forEach(([a, b, hits], i) => { assert.equal(a, b); assert.equal(hits, 0); if (i) assert.ok(a > n[i - 1][0]); });
});

test("your own player out: named with FPL's news, and what the plan does with him", () => {
  const run = app();
  run(`Object.assign(P[9], { status: "i", chance: 0, news: "Knee injury" })`);
  assert.match(text(panel(run)), /P9 has no chance of playing in GW10\. Knee injury\. This plan sells him now\./);
  run(`Object.assign(P[4], { status: "d", chance: 50, news: "Knock" })`);
  assert.match(text(panel(run)), /P9 has no chance of playing in GW10\. P4 has a 50% chance of playing in GW10\. This plan sells P9 now and keeps P4\./);
  run(`Object.assign(P[9], { chance: null }); P[4].chance = 75`);
  assert.doesNotMatch(panel(run), /dec-flag/, "a flag with no chance isn't called out; 75% isn't called doubtful");
  const none = app({ plans: false }); none(`Object.assign(P[9], { status: "i", chance: 0, news: "Knee injury" })`);
  assert.doesNotMatch(panel(none), /This plan/, "there's no plan yet to speak for");
});

test("over budget: says so, hides the gain, and can't be locked in", () => {
  const run = app();
  run(`useChoice("one"); TEAM.on = false; P[16].price = 6`);
  const html = panel(run);
  assert.match(text(html), /This plan is £1\.0m over budget in GW10\. FPL won't accept it until that's fixed\./);
  assert.doesNotMatch(html, /data-lockin|dec-gain/);
  assert.match(html, /Optimise again/);
});

test("a hit is counted in words and figures", () => {
  const run = app({ ft: 1 });
  run(`useChoice("two"); TEAM.on = false`);
  assert.match(text(panel(run)), /2 moves, 1 free · 1 hit \(−4\)/);
});

test("on a phone later moves wait in Details; on a wide screen they show", () => {
  const go = width => { const run = app({ width }); run(`setPlan([{ gw: 10, out: 9, in: 16 }, { gw: 11, out: 3, in: 17 }], "custom"); TEAM.on = false`); return panel(run); };
  assert.match(go(390), /GW11 moves, details/); assert.doesNotMatch(go(390), /class="mv-later"/);
  assert.match(go(1280), /class="mv-later" open/); assert.doesNotMatch(go(1280), /GW11 moves, details/);
});

test("Compare marks nothing as in use until you use a plan", () => {
  const run = app();
  assert.equal(run("SB.auto"), true);
  assert.equal(run("tpRows().filter(r => r.active).length"), 0);
  run(`useChoice("one")`);
  assert.deepEqual(JSON.parse(run("JSON.stringify(tpRows().filter(r => r.active).map(r => r.key))")), ["m:balanced"]);
});

test("your FPL team on the pitch with a plan of your own saved: it says so and offers it back; the build's own plan isn't yours", () => {
  const run = app();
  run(`S.view = "planner"; S.pview = "edit"; teamFirst()`);
  assert.doesNotMatch(panel(run), /Show my plan/);
  run(`TEAM.on = false; teamFirst(); useChoice("two"); TEAM.on = true; teamFirst()`);
  const html = panel(run);
  assert.match(text(html), /Model's pick .*Your own plan \(2 moves\) is still saved\./);
  assert.match(html, /data-teamview="plan">Show my plan/);
});

test("a plan you've locked in: after a reload the main button leads back to it, not to a new one", () => {
  const run = app();
  run(`S.view = "planner"; S.pview = "edit"; useChoice("two"); lockPlan(); TEAM.on = true; teamFirst()`);
  const html = panel(run);
  assert.match(text(html), /Your own plan \(2 moves\) is locked in\./);
  assert.match(html, /class="btn primary opt-go" data-teamview="plan">Show my plan/);
  assert.equal([...html.matchAll(/btn primary/g)].length, 1);
});

test("no transfers at all isn't the row's Wait, and the panel says so", () => {
  const run = app();
  run(`setPlan([], "custom"); TEAM.on = false`);
  const html = panel(run);
  assert.ok(row(html).every(x => !x.on));
  assert.match(html, /No transfers in any of these weeks\. The model's pick scores [\d.]+ more\./);
});

test("more moves that show more than the margin above the pick are never called too little", () => {
  const run = app(), note = gap => { run(`CHOICE.key = choiceKey(); CHOICE.rec = "a"; CHOICE.list = [["w", 0, 1], ["a", 1, 3], ["b", 2, 3 + ${gap}]].map(([k, n, gain]) => ({ k, n, gain, moves: [], solved: null, sc: pvBase() }))`); return text(panel(run)); };
  assert.match(note(1), /Making 2 projects 1\.0 more, too little to use another transfer/);
  assert.match(note(1.8), /Making 2 projects 1\.8 more here, but not once your bench and less certain later weeks are weighed/);
});
