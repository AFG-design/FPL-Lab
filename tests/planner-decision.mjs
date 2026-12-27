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

/* ---------- FL-386: try a move, and a chip beside the pitch ---------- */
const start = (run, out) => run(`S.view = "planner"; S.pview = "edit"; TEAM.on = true; teamFirst(); SB.gw = 10; SB.sel = ${out}; toasts = []; toast = t => toasts.push(t)`);
const card = run => text(run("tryCard()"));

test("trying a swap: the best plan around it, with as many moves now as the pick, set against the pick; your plan is untouched", async () => {
  const run = app({ small: 1 });
  start(run, 3);
  const plan = run("JSON.stringify([fullPlan(), TEAM.on, SB.prev])");
  await run("tryMove(3, 17)");
  const r = JSON.parse(run(`JSON.stringify({ now: SWAP.res.moves.filter(m => m.gw === 10), later: SWAP.res.moves.filter(m => m.gw === 11), n: planChoices().list.find(x => x.k === planChoices().rec).n,
    d: r1(r1(SWAP.res.gain) - r1(planChoices().list.find(x => x.k === planChoices().rec).gain)) })`));
  assert.deepEqual(r.now, [{ gw: 10, out: 3, in: 17 }]);
  assert.equal(r.n, 1, "the pick makes one move, so the try does too");
  assert.ok(r.later.some(m => m.in === 16), "the rest of the plan is worked out again around the swap");
  assert.ok(r.d < 0);
  assert.match(card(run), new RegExp(`^−${Math.abs(r.d).toFixed(1)} P3 → P17 projected points against the model's pick`));
  assert.equal(run("JSON.stringify([fullPlan(), TEAM.on, SB.prev])"), plan);
  run("tryUse()");
  assert.deepEqual(JSON.parse(run("JSON.stringify(SB.moves.filter(m => m.gw === 10))")), [{ gw: 10, out: 3, in: 17 }]);
  assert.match(panel(run), new RegExp(`The model's pick scores ${Math.abs(r.d).toFixed(1)} more\\.`), "the panel agrees with the card");
});

test("a swap the pick already makes says so; one no plan can hold says why", async () => {
  const run = app();
  start(run, 9);
  await run("tryMove(9, 16)");
  assert.match(card(run), /The model's pick already makes this move\./);
  run("SB.rules.locked = [3]; SB.sel = 3");
  await run("tryMove(3, 17)");
  assert.match(card(run), /P3 → P17: no plan fits .*locked/);
  assert.doesNotMatch(run("tryCard()"), /data-tryuse/);
});

test("a player your plan signed: same week, his transfer is replaced; earlier, it is booked too", () => {
  const run = app();
  run("useChoice('one'); TEAM.on = false");
  const book = (gw, out, inn) => JSON.parse(run(`JSON.stringify(tryBookings(${gw}, ${out}, ${inn}))`));
  assert.deepEqual(book(10, 16, 8), [{ gw: 10, out: 9, in: 8 }]);
  assert.deepEqual(book(11, 16, 8), [{ gw: 10, out: 9, in: 16 }, { gw: 11, out: 16, in: 8 }]);
  assert.deepEqual(book(11, 3, 17), [{ gw: 11, out: 3, in: 17 }]);
  assert.equal(run("canTry(10, 9)"), false, "the man he replaced isn't a signing");
  run("SB.chips = { freehit: 10 }");
  assert.equal(run("canTry(10, 17)"), false, "a Free Hit's moves can't be booked");
  assert.equal(run("canTry(11, 17)"), true);
});

test("a try is dropped when your settings change while it runs, and never shown for another player", async () => {
  const run = app();
  start(run, 3);
  const p = run("tryMove(3, 17)");
  run("SB.rules.banned = [16]; tryStop()");
  await p;
  assert.equal(run("SWAP.busy"), false);
  assert.equal(card(run), "");
  await run("tryMove(3, 17)");
  assert.notEqual(card(run), "");
  run("SB.sel = 4");
  assert.equal(card(run), "");
});

test("the chip beside the pitch: only chips open that week, when the next ones open, and nothing without the data", () => {
  const run = app(), ctl = g => run(`chipControl(${g})`);
  assert.equal(ctl(10), "", "no chip data");
  run(`D.chips = [{ key: "bboost", available: true, from: 11, to: 19 }, { key: "3xc", available: false, used: 4, from: 1, to: 19 }]`);
  assert.match(ctl(10), /data-sbgw="11">Chips from GW11</);
  assert.match(ctl(11), /<option value="bboost">Bench Boost<\/option>/);
  assert.doesNotMatch(ctl(11), /Triple Captain/);
  run("SB.chips = { bboost: 11 }");
  assert.match(ctl(11), /Bench Boost ✕/);
  run("D.chips[0].from = 20; SB.chips = {}");
  assert.match(text(ctl(10)), /^Chips from GW20$/);
  assert.doesNotMatch(ctl(10), /data-sbgw/, "outside the plan's weeks there's no gameweek to open");
  run("D.chips[0].available = false");
  assert.match(text(ctl(10)), /^No chips left$/);
});

test("adding a chip works the plan out again; one Undo takes back both; a failed solve leaves no chip behind", async () => {
  const run = app();
  run(`D.chips = [{ key: "bboost", available: true, from: 1, to: 19 }]`);
  start(run, null);
  await run(`playChip("bboost", 11)`);
  assert.deepEqual(JSON.parse(run("JSON.stringify([SB.chips, TEAM.on, SB.moves.length > 0, planChoices().solved])")), [{ bboost: 11 }, false, true, true]);
  assert.match(run("toasts.at(-1)"), /with Bench Boost in GW11/);
  run("undoPlan()");
  assert.deepEqual(JSON.parse(run("JSON.stringify([SB.chips, TEAM.on])")), [{}, true]);
  run(`optimiseMoves = async () => { throw new Error("no plan") }`);
  await run(`playChip("bboost", 11)`);
  assert.deepEqual(JSON.parse(run("JSON.stringify([SB.chips, TEAM.on])")), [{}, true]);
  assert.match(run("toasts.at(-1)"), /No plan found with Bench Boost\. Your plan hasn't changed\./);
});

// FL-387: the second set of chips, seen from the Planner and the steps to follow on FPL
const CHIPS = `D.chips = ["wildcard", "freehit", "bboost", "3xc"].map(key => ({ key, available: true, from: 9, to: 38 }))`;
const COACH = (key, o = "") => `D.chip_coach = { gw: 10, play: "${key}", rows: [{ key: "${key}", state: "play", gain: 12.1, from: 9, to: 38, ${o} }] }`;

test("the Planner repeats the Chip Coach's call with a button, until the plan plays that chip", () => {
  const run = app();
  run(CHIPS);
  assert.doesNotMatch(text(panel(run)), /Chip Coach/, "no advice in the data");
  run(COACH("3xc"));
  assert.match(text(panel(run)), /Chip Coach: play your Triple Captain in GW10\. Projected gain: \+12\.1 points\./);
  assert.match(panel(run), /data-chipplan="3xc:10"/);
  run("SB.chips = { '3xc': 10 }");
  assert.doesNotMatch(text(panel(run)), /Chip Coach/);
  run(`SB.chips = {}; ${COACH("wildcard", "bb_gw: 11")}`);
  assert.match(panel(run), /data-chipplan="wildcard:10,bboost:11"/);
  run(COACH("bboost", "forced: true"));
  assert.match(text(panel(run)), /Use it now or lose a chip after GW38/);
  run(`D.chip_coach.rows[0].state = "hold"`);
  assert.doesNotMatch(text(panel(run)), /Chip Coach/, "hold: nothing to do here");
  run(`${COACH("3xc")}; D.chip_coach.gw = 9`);
  assert.doesNotMatch(text(panel(run)), /Chip Coach/, "advice for another gameweek");
});

test("one chip a gameweek: the one you add replaces the one that was there", () => {
  const run = app(), chips = () => JSON.parse(run("JSON.stringify(SB.chips)"));
  run(`${CHIPS}; SB.chips = { bboost: 10, '3xc': 11 }; setChipPin("freehit", 10)`);
  assert.deepEqual(chips(), { "3xc": 11, freehit: 10 });
  run(`setChipPin("wildcard", 10, { bboost: 11 })`);
  assert.deepEqual(chips(), { bboost: 11, wildcard: 10 });
  run(`setChipPin("wildcard", null)`);
  assert.deepEqual(chips(), { bboost: 11 });
});

test("a Free Hit's moves count that gameweek only, and never as free transfers used", () => {
  const run = app();
  run(`${CHIPS}; editPlan(() => { SB.moves = [{ gw: 10, out: 9, in: 16 }]; })`);
  assert.match(text(panel(run)), /xP to GW11.*P9 → P16 \+10\.0/);
  assert.match(text(panel(run)), /1 of 2 free used/);
  run("SB.chips = { freehit: 10 }");
  assert.match(text(panel(run)), /xP in GW10.*P9 → P16 \+5\.0/);
  assert.match(text(panel(run)), /1 move, covered by your Free Hit/);
  assert.doesNotMatch(text(panel(run)), /free used/);
  assert.match(text(panel(run)), /Gains cover GW10–GW11/, "the plan's own gain still covers every week");
});

test("the steps for FPL say to turn the chip on, and what the moves cost without it", () => {
  const run = app({ ft: 1 }), steps = () => run("movesSummaryText(10)");
  run(`${CHIPS}; editPlan(() => { SB.moves = [{ gw: 10, out: 9, in: 16 }, { gw: 10, out: 3, in: 17 }]; })`);
  assert.match(steps(), /Transfers \(2, −4 hit\)/);
  assert.doesNotMatch(steps(), /Turn on/);
  run("SB.chips = { freehit: 10 }");
  assert.match(steps(), /Transfers \(2, covered by your Free Hit\):\nTurn on your Free Hit before you confirm these transfers\. Without it, they cost 4 points\. Your own squad comes back for GW11\./);
  run("SB.chips = { wildcard: 10 }");
  assert.match(steps(), /Turn on your Wildcard before you confirm these transfers\. Without it, they cost 4 points\.\n/);
  run("SB.chips = { '3xc': 10 }; SB.moves.pop()");
  assert.match(steps(), /Transfers \(1, free\)[\s\S]*Turn on your Triple Captain on FPL's Pick Team page, then save your team\.$/);
});
