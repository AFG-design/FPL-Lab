// FL-346: Model's opening banner (the running score against FPL's own projections) and the Chips page's locked and
// finished states say only what the data supports.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const read = f => readFileSync(new URL(`../site/js/${f}`, import.meta.url), 'utf8');
const side = (mae, corr = 0.4) => ({ mae, rmse: 2.5, corr });
const wk = (gw, a, b) => ({ gw, ours: side(a), fpl: side(b) });
function banner(weeks, season = { ours: side(1.8), fpl: side(1.9, 0.3) }) {
  const ctx = vm.createContext({ esc: String, store: { get: () => null }, S: {}, D: {} });
  vm.runInContext(read('components/ui.js') + read('views/model.js'), ctx);
  Object.assign(ctx, { W: weeks, SE: season });
  return vm.runInContext('h2hBanner(W, SE, tally(W, w => w.ours?.mae, w => w.fpl?.mae, { lower: true }))', ctx);
}

test('FPL Lab ahead, FPL ahead and level each name the right side', () => {
  assert.match(banner([wk(8, 1.7, 2.1), wk(9, 1.8, 1.9), wk(10, 2, 1.9), wk(11, 1, 2)]), /FPL Lab was closer to real points in 3 of 4 gameweeks\./);
  assert.match(banner([wk(8, 2.1, 1.7)]), />FPL was closer to real points in 1 of 1 gameweek\.[\s\S]*Too early to judge/);
  assert.match(banner([wk(8, 1, 2), wk(9, 2, 1)]), /Level after 2 gameweeks\./);
});

test('nothing scored: no 0–0; a missing season figure is a dash and nobody is marked better', () => {
  const html = banner([wk(8, null, 1.9)], { ours: side(null, null), fpl: side(1.9, null) });
  assert.match(html, /No gameweek could be scored yet/);
  assert.doesNotMatch(html, /mdl-score|0\.00|NaN|undefined|null/);
  assert.match(html, /Average miss<\/dt><dd><b>–<\/b>/);
  assert.match(html, /Correlation<\/dt><dd><b>–<\/b><span>FPL –/);
});

const chips = (g, list) => {
  const D = { meta: { next_gw: g }, plans: {}, gw_info: [], season_gws: [], chips: list };
  const ctx = vm.createContext({ D, P: {}, esc: String, f1: n => n.toFixed(1) });
  vm.runInContext(read('views/chips.js'), ctx);
  return vm.runInContext('benchBoostCompare = () => ""; vChips()', ctx);
};
const c1 = { key: 'wildcard', name: 'Wildcard', from: 2, to: 19, used: 4, available: false };
const c2 = { key: 'wildcard', name: 'Wildcard', from: 20, to: 38, used: null, available: true };

test('a second-half chip is not called Available before GW20', () => {
  assert.match(chips(17, [c1, c2]), /Unlocks GW20/);
  assert.doesNotMatch(chips(17, [c1, c2]), />Available</);
  assert.match(chips(20, [c1, c2]), />Available</);
});

test('the first set folds to one line only once every chip in it is used or expired', () => {
  assert.match(chips(17, [c1, c2]), /<b>Wildcard<\/b> used GW4/);
  assert.match(chips(20, [{ ...c1, used: null }, c2]), /<b>Wildcard<\/b> expired GW19/);
  const open = chips(17, [{ ...c1, used: null, available: true }, c2]);
  assert.doesNotMatch(open, /chips-done/);
  assert.match(open, /Chips renew at GW20/);
});
