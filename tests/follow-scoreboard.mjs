// FL-388: the model scoreboard on You vs the model says what the data says: ahead, behind or level, chips, and gaps.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";

const src = fs.readFileSync(new URL("../site/js/views/vsmodel.js", import.meta.url), "utf8");
const ctx = vm.createContext({
  P: { 1: { name: "Saka" }, 2: { name: "Palmer" } }, esc: String, f1: x => x.toFixed(1), FOLDS: {}, CHIP_NAME: { "3xc": "Triple Captain" },
  xpg: () => 5, luPitch: () => "<pitch>",
});
vm.runInContext(src, ctx);
const week = (gw, model, you, avg, more = {}) => ({ gw, model, you, avg, source: "live", chip: null, chip_pts: null, out: [], in: [], ...more });
const board = (weeks, more = {}) => ctx.vmScoreboard({
  from_gw: 10, weeks, skipped: [], next: null, beat_avg: weeks.filter(w => w.model > w.avg).length,
  total: { model: weeks.reduce((a, w) => a + w.model, 0), you: weeks.reduce((a, w) => a + w.you, 0), avg: weeks.reduce((a, w) => a + w.avg, 0), chip_pts: weeks.reduce((a, w) => a + (w.chip_pts || 0), 0) }, ...more,
});

test("the answer matches the totals, whichever way they go", () => {
  const up = board([week(10, 77, 68, 55), week(11, 41, 60, 45)]);
  assert.match(up, /<b>18 points ahead of the average manager<\/b> and <b>10 points behind you<\/b>\. It beat the average in 1 of 2 gameweeks\./);
  assert.match(board([week(10, 40, 40, 41)]), /<b>1 point behind the average manager<\/b> and <b>level with you<\/b>\. It beat the average in 0 of 1 gameweek\./);
});

test("chip points are taken off only when there are some", () => {
  assert.doesNotMatch(board([week(10, 77, 68, 55)]), /without chip points/);
  const html = board([week(16, 87, 99, 68, { chip: "3xc", chip_pts: 13 })]);
  assert.match(html, /You without chip points<small class="muted">Triple Captain GW16: 13<\/small><\/th><td class="n"><b>86<\/b>/);
  assert.doesNotMatch(board([week(20, 87, 99, 68, { chip: "wildcard" })]), /without chip points/);
});

test("rebuilt, carried and left-out weeks are named; none are claimed when there are none", () => {
  const html = board([week(10, 1, 1, 1, { source: "rebuilt", out: [1], in: [2] }), week(11, 1, 1, 1, { source: "carried" })], { skipped: [12] });
  assert.match(html, /GW10: worked out afterwards/);
  assert.match(html, /GW11: nothing was saved before the deadline/);
  assert.match(html, /GW12 left out of every total/);
  assert.match(html, /Saka → Palmer/);
  assert.doesNotMatch(board([week(18, 1, 1, 1)]), /worked out afterwards|nothing was saved|left out/);
});

test("no data, and no finished week yet", () => {
  assert.match(ctx.vmScoreboard(null), /isn't in this data update/);
  assert.match(board([]), /starts once GW10 has finished/);
});
