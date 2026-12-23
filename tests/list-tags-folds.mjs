// FL-340: a Players row shows at most two tags and counts the rest. FL-341: a folded panel keeps its headline figure and
// stays open across a redraw.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const src = f => readFileSync(new URL(`../site/js/${f}`, import.meta.url), "utf8");
const player = { id: 1, pos: "MID", team: 1, mins4: 360, xgi90_4: 0.9, xgi90: 0.4, status: "a", nailed: 90, xp5: 20, price: 5, yc: 4, sp: { pen: 1 }, upos: "" };
function ctxFor({ shifts = null, S = {}, p = player } = {}) {
  const ctx = vm.createContext({
    D: { meta: { next_gw: 11, built: "x" }, players: [p] }, S, GWS: [11, 12, 13, 14], MINE: new Set(), ROLE_SHIFTS: { data: shifts, done: true },
    fxFor: () => [{ fdr: 2 }], esc: s => String(s ?? ""),
  });
  vm.runInContext(src("components/tags.js"), ctx);
  return ctx;
}
const shift = { players: { 1: { eligible: true, alert: { dir: "up", label: "Attacking shift", reasons: [{ text: "Started at ST" }] } } } };
const shown = html => [...html.matchAll(/class="ptag t-(?!more)[^"]*"[^>]*>([^<]*)</g)].map(m => m[1]);

test("two tags at most: set pieces and a possible ban first, the rest counted and named", () => {
  const html = ctxFor({ shifts: shift }).listTags(player);
  assert.deepEqual(shown(html), ["Pens", "1 yellow from a ban"]);
  // hidden: role shift, Hot, Easy run, Value; where only one tag fits (tablets) the count is one higher
  assert.match(html, /class="ptag t-more" title="Also: ▲ Attacking shift, Hot, Easy run, Value"><span aria-hidden="true">\+4</);
  assert.match(html, /class="ptag t-more-mid" title="Also: 1 yellow from a ban, [^"]*"><span aria-hidden="true">\+5</);
});

test("with the Role shift filter on, the shift is shown first", () => {
  assert.equal(shown(ctxFor({ shifts: shift, S: { rshift: true } }).listTags(player))[0], "▲ Attacking shift");
});

test("role shifts not loaded, not eligible or for a keeper: no shift tag, the others still show", () => {
  for (const [shifts, p] of [[null, player], [{ players: { 1: { ...shift.players[1], eligible: false } } }, player], [shift, { ...player, pos: "GKP" }]]) {
    const html = ctxFor({ shifts, p }).listTags(p);
    assert.doesNotMatch(html, /Attacking shift/);
    assert.equal(shown(html).length, 2);
  }
});

test("a folded panel shows its headline figure and reopens after a redraw if it was open", () => {
  const ctx = vm.createContext({ D: null });
  vm.runInContext(src("components/ui.js"), ctx);
  const draw = () => vm.runInContext('foldPanel("track", "Track record", "GW16: mean miss 1.41 pts", "<p>detail</p>")', ctx);
  assert.match(draw(), /<summary><h2>Track record<\/h2><span class="muted">GW16: mean miss 1\.41 pts<\/span><\/summary>/);
  assert.doesNotMatch(draw(), /<details[^>]* open/);
  vm.runInContext("FOLDS.track = true", ctx);
  assert.match(draw(), /<details[^>]* open/);
});
