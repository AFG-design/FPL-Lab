// Run by tests/test_planner_parity.py (it needs PuLP, which CI installs after npm test).
// FL-075: the browser solver reads the server's planner settings (data.json plan_rules, optimise.planner_settings)
// instead of its own copies, so Re-plan solves the same problem as the server's plans. Before, it used a smaller
// shortlist (82 players, not 124), ownership for 2 weeks (not the whole plan) and its own variance formula, and could
// find a worse plan than the server's Balanced one (1.2-5.1 points over 5 GWs on test squads).
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import test from "node:test";
import makeHighs from "../../site/vendor/highs.js";
import solver from "../../site/plan-solver.js";

const highs = await makeHighs();
const RULES = JSON.parse(readFileSync(new URL("../fixtures/plan_rules.json", import.meta.url), "utf8"));

test("server and browser use the same HiGHS release", () => {
  const native = execFileSync("python3", ["-c", "import highspy; print(highspy.Highs().version())"], { encoding: "utf8" });
  assert.equal(native.trim(), highs.version.string);
});

// A seeded synthetic league: 20 clubs, 200 players, 5 gameweeks; the squad is a cheap, weak 15. The same case goes to
// optimise.solve (native HiGHS) and to plan-solver.js (HiGHS); both must reach the same plan value.
const PY = `
import json, random, sys
import optimise
rng = random.Random(7)
pos = ["GKP"] * 24 + ["DEF"] * 64 + ["MID"] * 70 + ["FWD"] * 42
gws = [11, 12, 13, 14, 15]
players = {}
for k, p in enumerate(pos, start=1):
    base = rng.uniform(1.0, 6.5)
    players[k] = {"pos": p, "team": 1 + k % 20, "price": round(4.0 + base * 1.2 + rng.uniform(-0.5, 0.5), 1),
                  "xp": {g: round(max(0.0, base + rng.uniform(-1.5, 1.5)), 2) for g in gws}, "ok": True,
                  "p10": {g: round(min(0.4, base / 20), 3) for g in gws}, "nailed": 100}
squad = [1, 2] + [25 + i for i in range(5)] + [89 + i for i in range(5)] + [159 + i for i in range(3)]
for i in squad:
    players[i]["xp"] = {g: 1.0 for g in gws}
    players[i]["price"] = 4.5
eo = {i: round(rng.uniform(0, 0.6), 3) for i in players}
mode = sys.argv[1]
st = {} if mode == "balanced" else dict(optimise.STRATEGY[mode], eo=eo, eo_weeks=optimise.EO_WEEKS or len(gws))
r = optimise.solve(players, squad, {}, 2.0, 1, gws, max_hits=0, time_limit=60, **st)
print(json.dumps({"players": {str(k): v for k, v in players.items()}, "squad": squad, "gws": gws, "eo": eo,
                  "value": r["value"], "moves": sum(len(w["in"]) for w in r["weeks"])}))
`;

for (const mode of ["balanced", "chase"]) {
  test(`${mode}: the browser solver reaches the server's plan value with the shipped settings`, async () => {
    const py = JSON.parse(execFileSync("python3", ["-c", PY, mode], { encoding: "utf8", cwd: new URL("../..", import.meta.url).pathname }));
    const players = Object.fromEntries(Object.entries(py.players).map(([k, v]) => [+k, v]));
    const st = RULES.strategy[mode] || {};
    const inp = { players, squad: py.squad, sell: {}, bank: 2.0, ft0: 1, gws: py.gws, maxHits: 0,
      ...solver.settingsFrom(RULES),
      ...(mode === "balanced" ? {} : { eo: py.eo, lam: st.lam, haulW: st.haul_w || 0, nailW: st.nail_w || 0, hitMargin: st.hit_margin || 0 }) };
    const r = await solver.solve(highs, inp);
    // both solvers stop at a 0.1% gap: allow that much of the plan's value
    assert.ok(Math.abs(r.value - py.value) <= 0.002 * py.value, `browser ${r.value.toFixed(2)} v server ${py.value.toFixed(2)}`);
  });
}

// FL-253: Wildcard parity — both solvers apply plan_rules.wc_bench_w (1.0) on week wc_week + 1 for Wildcard
// squad selection only, reaching the same objective and plan value without affecting non-Wildcard solves.
const PY_WC = `
import json, random
import optimise
rng = random.Random(7)
pos = ["GKP"] * 24 + ["DEF"] * 64 + ["MID"] * 70 + ["FWD"] * 42
gws = [11, 12, 13, 14, 15]
players = {}
for k, p in enumerate(pos, start=1):
    base = rng.uniform(1.0, 6.5)
    players[k] = {"pos": p, "team": 1 + k % 20, "price": round(4.0 + base * 1.2 + rng.uniform(-0.5, 0.5), 1),
                  "xp": {g: round(max(0.0, base + rng.uniform(-1.5, 1.5)), 2) for g in gws}, "ok": True,
                  "p10": {g: round(min(0.4, base / 20), 3) for g in gws}, "nailed": 100}
squad = [1, 2] + [25 + i for i in range(5)] + [89 + i for i in range(5)] + [159 + i for i in range(3)]
for i in squad:
    players[i]["xp"] = {g: 1.0 for g in gws}
    players[i]["price"] = 4.5
tot_budget = 100.0
bank = round(tot_budget - sum(players[i]["price"] for i in squad), 1)
import sys
if sys.argv[1] == "tradeoff":
    sys.path.insert(0, "tests")
    from wildcard_fixture import bench_tradeoff
    players, squad, gws = bench_tradeoff()
    bank = 2.0
r = optimise.solve(players, squad, {}, bank, 1, gws, hit=0, ft_value=0, ft_scale=None,
                   max_moves_week=15, freeze_after=1, wc_week=0, wc_bench_w=optimise.WC_BENCH_W, time_limit=60)
r_old = optimise.solve(players, squad, {}, bank, 1, gws, hit=0, ft_value=0, ft_scale=None,
                       max_moves_week=15, freeze_after=1, wc_week=0, wc_bench_w=optimise.BENCH_W, time_limit=60)
bench1_xp = sum(players[i]["xp"][gws[1]] for i in r["weeks"][1]["bench"])
bench1_xp_old = sum(players[i]["xp"][gws[1]] for i in r_old["weeks"][1]["bench"])
print(json.dumps({"players": {str(k): v for k, v in players.items()}, "squad": squad, "bank": bank, "gws": gws,
                  "week": r["weeks"][1], "value": r["value"], "bench1_xp": bench1_xp, "bench1_xp_old": bench1_xp_old}))
`;

for (const scenario of ["seeded", "tradeoff"]) test(`FL-253 wildcard: browser and server agree on the ${scenario} squad`, async () => {
  const py = JSON.parse(execFileSync("python3", ["-c", PY_WC, scenario], { encoding: "utf8", cwd: new URL("../..", import.meta.url).pathname }));
  const players = Object.fromEntries(Object.entries(py.players).map(([k, v]) => [+k, v]));
  const settings = solver.settingsFrom(RULES);
  assert.equal(settings.wcBenchW, RULES.wc_bench_w);
  const baseInp = {
    players, squad: py.squad, sell: {}, bank: py.bank, ft0: 1, gws: py.gws,
    ...settings, ftValue: 0, ftScale: null, hit: 0, freezeAfter: 1,
    chips: { wildcard: py.gws[0] },
  };
  const r = await solver.solve(highs, baseInp);
  const rOld = await solver.solve(highs, { ...baseInp, wcBenchW: settings.benchW });
  const bench1 = r.weeks[1].squad.filter(i => !r.weeks[1].xi.includes(i)).reduce((s, i) => s + players[i].xp[py.gws[1]], 0);
  const bench1Old = rOld.weeks[1].squad.filter(i => !rOld.weeks[1].xi.includes(i)).reduce((s, i) => s + players[i].xp[py.gws[1]], 0);
  assert.ok(Math.abs(r.value - py.value) <= 0.005 * py.value, `WC value: browser ${r.value.toFixed(2)} v server ${py.value.toFixed(2)}`);
  // A weak player starting over a stronger legal substitute was the original parity failure.
  for (const week of [py.week, r.weeks[1]]) {
    const bench = week.bench || week.squad.filter(i => !week.xi.includes(i));
    for (const sub of bench) for (const starter of week.xi) {
      if (starter === week.captain) continue;
      const trial = week.xi.map(i => players[i === starter ? sub : i].pos);
      const count = pos => trial.filter(p => p === pos).length;
      if (count("GKP") === 1 && count("DEF") >= 3 && count("MID") >= 2 && count("FWD") >= 1) {
        assert.ok(players[sub].xp[week.gw] <= players[starter].xp[week.gw], `GW${week.gw}: ${sub} should start over ${starter}`);
      }
    }
  }
  if (scenario === "tradeoff") {
    assert.ok(bench1 > bench1Old + 2.0, `expected WC bench_w=1.0 to lift week-1 bench xP (${bench1.toFixed(2)} vs ${bench1Old.toFixed(2)})`);
    assert.ok(py.bench1_xp > py.bench1_xp_old + 2.0, `expected server WC bench_w=1.0 to lift week-1 bench xP (${py.bench1_xp.toFixed(2)} vs ${py.bench1_xp_old.toFixed(2)})`);
    assert.ok(r.weeks[1].squad.includes(16) && !r.weeks[1].xi.includes(16));
  }
  // Older/cached data.json without wcBenchW falls back cleanly to that build's own benchW (matches rOld)
  const { wcBenchW: _, ...noWcBench } = baseInp;
  const rCached = await solver.solve(highs, noWcBench);
  assert.ok(Math.abs(rCached.value - rOld.value) <= 0.005 * rOld.value, `cached fallback ${rCached.value.toFixed(2)} v old ${rOld.value.toFixed(2)}`);
  // Invalid wcBenchW values must still throw loudly
  assert.throws(() => solver.buildLP({ ...baseInp, wcBenchW: 1.5 }), /wcBenchW/);
  assert.throws(() => solver.buildLP({ ...baseInp, wcBenchW: -0.1 }), /wcBenchW/);
  assert.throws(() => solver.buildLP({ ...baseInp, wcBenchW: Number.NaN }), /wcBenchW/);
});



test("both solvers and all three server strategies honour the same low-return GW11 booking", async () => {
  const py = JSON.parse(execFileSync("python3", ["-c", `
import json, optimise
pos = ["GKP"]*2 + ["DEF"]*5 + ["MID"]*5 + ["FWD"]*3 + ["MID"]
players = {i: dict(pos=p, team=i, price=5, xp={10:4, 11:4 if i != 16 else 0}, ok=True)
           for i, p in enumerate(pos, 1)}
squad = list(range(1,16))
booking = {"gw":11,"out":9,"in":16}
plans, notes = optimise.strategy_plans(players, squad, {}, 0, 1, [10,11], [("best",None),("roll",0)],
                                       eo={i:0.5 for i in players}, bookings=[booking])
for key in ("best","safe_best","chase_best"):
    weeks = plans[key]["weeks"]
    assert 16 not in weeks[0]["in"] and 9 in weeks[1]["out"] and 16 in weeks[1]["in"], key
print(json.dumps(dict(players=players, squad=squad, booking=booking, value=plans["best"]["value"])))
`], { encoding: "utf8" }));
  const r = await solver.solve(highs, { ...solver.settingsFrom(RULES), players: py.players,
    squad: py.squad, bank: 0, ft0: 1, gws: [10, 11], maxHits: 0, bookings: [py.booking] });
  assert.deepEqual(r.moves, [py.booking]);
  assert.ok(Math.abs(r.value - py.value) < 0.01);
});

test("FL-217: server and browser solvers match on weighted fixture scenarios", async () => {
  const py = JSON.parse(execFileSync("python3", ["-c", `
import json, optimise
pos = ["GKP"]*2 + ["DEF"]*5 + ["MID"]*5 + ["FWD"]*3 + ["MID", "MID"]
players = {i: dict(pos=p, team=i, price=5.0, xp={33: 4.0, 34: 4.0}, ok=True)
           for i, p in enumerate(pos, 1)}
squad = list(range(1, 16))
xp_a = {i: {33: 4.0, 34: 4.0} for i in players}
xp_b = {i: {33: 4.0, 34: 4.0} for i in players}
# Scenario A (60%): pid 16 doubles in GW33 (12.0) and blanks GW34 (0.0); pid 8 plays GW33 (10.0) & blanks GW34
xp_a[16] = {33: 12.0, 34: 0.0}
xp_a[8] = {33: 10.0, 34: 0.0}
# Scenario B (40%): pid 16 & pid 8 play normally (5.0 each); pid 9 stars in GW33 (11.0)
xp_b[16] = {33: 5.0, 34: 5.0}
xp_b[8] = {33: 5.0, 34: 5.0}
xp_b[9] = {33: 11.0, 34: 5.0}
sc = [{"name": "Move", "prob": 0.6, "xp": xp_a}, {"name": "Stay", "prob": 0.4, "xp": xp_b}]
r = optimise.solve(players, squad, {}, 1.0, 1, [33, 34], max_hits=0, scenarios=sc)
print(json.dumps({
    "players": players, "squad": squad, "scenarios": sc,
    "value": r["value"], "sc_values": [s["value"] for s in r["scenarios"]],
    "w0_caps": [s["captain"] for s in r["weeks"][0]["scenarios"]],
}))
`], { encoding: "utf8" }));
  const players = Object.fromEntries(Object.entries(py.players).map(([k, v]) => [+k, v]));
  const scenarios = py.scenarios.map(s => ({
    name: s.name, prob: s.prob,
    xp: Object.fromEntries(Object.entries(s.xp).map(([k, v]) => [+k, v])),
  }));
  const r = await solver.solve(highs, {
    ...solver.settingsFrom(RULES),
    players, squad: py.squad, sell: {}, bank: 1.0, ft0: 1, gws: [33, 34], maxHits: 0, scenarios,
  });
  assert.ok(Math.abs(r.value - py.value) < 0.05, `browser ${r.value} v server ${py.value}`);
  assert.equal(r.scenarios.length, 2);
  assert.deepEqual(r.weeks[0].scenarios.map(s => s.captain), py.w0_caps);
  assert.throws(() => solver.buildLP({
    ...solver.settingsFrom(RULES),
    players, squad: py.squad, sell: {}, bank: 1.0, ft0: 1, gws: [33, 34], maxHits: 0,
    scenarios: [{ name: "Bad", prob: 0.6, xp: scenarios[0].xp }],
  }), /sum to 1\.0/);
});

for (const [chip, arg] of [["bboost", "bb_week=1"], ["3xc", "tc_week=2"]]) {
  test(`chip-aware parity (${chip}): server and browser reach the same plan value`, async () => {
    const py = JSON.parse(execFileSync("python3", ["-c", `
import json, random, optimise
rng = random.Random(11)
pos = ["GKP"] * 10 + ["DEF"] * 25 + ["MID"] * 30 + ["FWD"] * 15
gws = [11, 12, 13]
players = {}
for k, p in enumerate(pos, start=1):
    base = rng.uniform(1.0, 6.5)
    players[k] = {"pos": p, "team": 1 + k % 20, "price": round(4.0 + base * 1.2 + rng.uniform(-0.5, 0.5), 1),
                  "xp": {g: round(max(0.0, base + rng.uniform(-1.5, 1.5)), 2) for g in gws}, "ok": True,
                  "p10": {g: round(min(0.4, base / 20), 3) for g in gws}, "nailed": 100}
squad = [1, 2] + [11 + i for i in range(5)] + [36 + i for i in range(5)] + [66 + i for i in range(3)]
for i in squad:
    players[i]["xp"] = {g: 1.0 for g in gws}
    players[i]["price"] = 4.5
r = optimise.solve(players, squad, {}, 2.0, 1, gws, max_hits=0, time_limit=60, ${arg})
print(json.dumps({"players": {str(k): v for k, v in players.items()}, "squad": squad, "gws": gws, "value": r["value"]}))
`], { encoding: "utf8", cwd: new URL("../..", import.meta.url).pathname }));
    const players = Object.fromEntries(Object.entries(py.players).map(([k, v]) => [+k, v]));
    const chipGw = chip === "bboost" ? py.gws[1] : py.gws[2];
    const r = await solver.solve(highs, {
      ...solver.settingsFrom(RULES), players, squad: py.squad, sell: {}, bank: 2.0, ft0: 1,
      gws: py.gws, maxHits: 0, chips: { [chip]: chipGw },
    });
    assert.ok(Math.abs(r.value - py.value) <= 0.002 * py.value, `${chip}: browser ${r.value.toFixed(2)} v server ${py.value.toFixed(2)}`);
  });
}

test("backup-GK bench weight parity: server and browser skip backup-GK upgrade and reject bad gkBenchW", async () => {
  const py = JSON.parse(execFileSync("python3", ["-c", `
import json, optimise
gws = [11, 12, 13, 14]
players = {
    1: {"pos": "GKP", "team": 1, "price": 5.0, "xp": {g: 4.5 for g in gws}, "ok": True},
    2: {"pos": "GKP", "team": 2, "price": 4.0, "xp": {g: 0.0 for g in gws}, "ok": True},
    16: {"pos": "GKP", "team": 16, "price": 4.0, "xp": {g: 4.0 for g in gws}, "ok": True},
}
for i in range(3, 8): players[i] = {"pos": "DEF", "team": i, "price": 5.0, "xp": {g: 4.0 for g in gws}, "ok": True}
for i in range(8, 13): players[i] = {"pos": "MID", "team": i, "price": 6.5, "xp": {g: 5.0 for g in gws}, "ok": True}
for i in range(13, 16): players[i] = {"pos": "FWD", "team": i, "price": 7.0, "xp": {g: 5.5 for g in gws}, "ok": True}
squad = list(range(1, 16))
r = optimise.solve(players, squad, {}, 0.0, 1, gws, max_hits=0)
print(json.dumps({"players": {str(k): v for k, v in players.items()}, "squad": squad, "gws": gws, "value": r["value"],
                  "moves": sum(len(w["in"]) for w in r["weeks"])}))
`], { encoding: "utf8", cwd: new URL("../..", import.meta.url).pathname }));
  const players = Object.fromEntries(Object.entries(py.players).map(([k, v]) => [+k, v]));
  const settings = solver.settingsFrom(RULES);
  assert.equal(settings.gkBenchW, RULES.gk_bench_w);
  const r = await solver.solve(highs, { ...settings, players, squad: py.squad, sell: {}, bank: 0.0, ft0: 1, gws: py.gws, maxHits: 0 });
  assert.equal(py.moves, 0);
  assert.equal(r.moves.length, 0);
  assert.ok(Math.abs(r.value - py.value) < 0.01);
  // Older/cached data.json without gkBenchW falls back cleanly to benchW (and buys backup GK 16)
  const { gkBenchW: _, ...cached } = settings;
  const rCached = await solver.solve(highs, { ...cached, players, squad: py.squad, sell: {}, bank: 0.0, ft0: 1, gws: py.gws, maxHits: 0 });
  assert.ok(rCached.moves.some(m => m.in === 16));
  // Invalid gkBenchW throws loudly
  assert.throws(() => solver.buildLP({ ...settings, gkBenchW: 1.5, players, squad: py.squad, bank: 0.0, ft0: 1, gws: py.gws }), /gkBenchW/);
  assert.throws(() => solver.buildLP({ ...settings, gkBenchW: -0.1, players, squad: py.squad, bank: 0.0, ft0: 1, gws: py.gws }), /gkBenchW/);
});


