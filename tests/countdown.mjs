// FL-376: the countdown shown in the header, Home and Deadlines. Under an hour it shows minutes alone, never "0h 14m".
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const src = readFileSync(new URL("../site/js/shell/nav.js", import.meta.url), "utf8");
const fn = src.slice(src.indexOf("function countdown("), src.indexOf("const ukTime"));
const now = Date.parse("2026-12-26T00:00:00Z");
class At extends Date { constructor(...a) { super(...(a.length ? a : [now])); } }
const ctx = vm.createContext({ Date: At });
vm.runInContext(fn, ctx);
const left = min => ctx.countdown(new Date(now + min * 6e4).toISOString());

test("days and hours, hours and minutes, then minutes alone", () => {
  assert.equal(left(52 * 60), "2d 4h");
  assert.equal(left(24 * 60), "1d 0h");
  assert.equal(left(10 * 60 + 36), "10h 36m");
  assert.equal(left(60), "1h 0m");
  assert.equal(left(59), "59m");
  assert.equal(left(14), "14m");
});
test("a passed deadline says so, and a missing one shows a dash", () => {
  assert.equal(left(0), "Passed");
  assert.equal(left(-5), "Passed");
  assert.equal(ctx.countdown(null), "–");
});
test("in a sentence it never says \"Passed left\" (FL-353)", () => {
  const line = min => ctx.timeLeft(new Date(now + min * 6e4).toISOString());
  assert.equal(line(52 * 60), "2d 4h left");
  assert.equal(line(14), "14m left");
  assert.equal(line(-5), "deadline passed");
  assert.equal(ctx.timeLeft(null), "no deadline yet");
  for (const f of ["home", "live"]) assert.doesNotMatch(readFileSync(new URL(`../site/js/views/${f}.js`, import.meta.url), "utf8"), /countdown\([^)]*\)\} left/);
});
