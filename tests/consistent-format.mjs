// FL-369: one way to write numbers and chips. The shared helpers round before they pick a sign, use a true minus and
// separate thousands; a page never prints FPL's own chip code; Data health says when GitHub couldn't be reached.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

const read = f => readFileSync(new URL(`../site/js/${f}.js`, import.meta.url), "utf8");
const app = (files, extra = {}) => {
  const ctx = vm.createContext({ location: { hash: "" }, ...extra });
  for (const f of files) vm.runInContext(read(f), ctx);
  return expr => vm.runInContext(expr, ctx);
};

test("a signed figure takes its sign from the number shown", () => {
  const run = app(["core/state"]);
  assert.deepEqual(["0.04", "-0.04", "0", "0.05", "-0.25", "-0.26", "null"].map(x => run(`sgn(${x})`)), ["±0.0", "±0.0", "±0.0", "+0.1", "−0.3", "−0.3", "±0.0"]);
});

test("whole numbers: thousands separated, a true minus, a dash when missing", () => {
  const run = app(["core/state"]);
  assert.deepEqual(["1092", "-6724", "0", "null", "undefined"].map(x => run(`rankFmt(${x})`)), ["1,092", "−6,724", "0", "–", "–"]);
});

test("Data health: asking GitHub, not reached and no runs each say so, the same way in every place", () => {
  const text = health => {
    const run = app(["core/state", "views/health"], { HEALTH: health, ukTime: String, foldPanel: (k, title, cur) => `[${title}: ${cur}]` });
    run("D = { sources: {}, meta: { built: new Date().toISOString() } }");
    return run("vHealth()");
  };
  const n = (s, t) => s.split(t).length - 1;
  assert.equal(n(text({ checked: 0 }), "checking GitHub…"), 3);
  const lost = text({ checked: 0, failed: true });
  assert.equal(n(lost, "GitHub not reached"), 3);
  assert.doesNotMatch(lost, /checking GitHub|last 0 runs/i);
  assert.equal(n(text({ checked: 1, runs: [] }), "no runs listed"), 3);
});

test("each page has one name on phones and desktop", () => {
  const src = read("shell/nav"), pick = n => vm.runInNewContext(src.match(new RegExp(`const ${n} = (\\[[\\s\\S]*?\\]);\\n`))[1]);
  const side = Object.fromEntries(pick("NAV").flatMap(([, items]) => items));
  for (const [v, l] of pick("BOTTOM")) if (v !== "more") assert.equal(l, side[v]);
});

test("the offline copy keeps the planner's solver, which index.html doesn't list", () => {
  const sw = readFileSync(new URL("../site/sw.js", import.meta.url), "utf8");
  for (const f of ["plan-solver.js", "plan-worker.js"]) assert.ok(sw.includes(`"${f}"`), `${f} missing from sw.js: npm run sw`);
});
