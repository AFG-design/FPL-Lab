// FL-364: the Chip Coach panel says what the build advised, and says when there is no advice.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const read = f => readFileSync(new URL(`../site/js/${f}.js`, import.meta.url), 'utf8');
const source = read('core/plan').match(/^const coach(Play|Pin) = .*$/gm).join('\n') + '\n' + read('views/chips');   // the shared helpers, not a copy
const names = { wildcard: 'Wildcard', freehit: 'Free Hit', bboost: 'Bench Boost', '3xc': 'Triple Captain' };
const chip = key => ({ key, name: names[key], from: 20, to: 38, used: null, available: true });
const row = (key, state, o = {}) => ({ key, from: 20, to: 38, state, gain: 4, hold: 10.5, forced: false, later: null, ...o });
function coach(chip_coach, g = 22, gw_info = [{ gw: 22, bench_xp: 8, tc_player: 1, tc_xp: 6, squad_playing: 15 }]) {
  const D = { chip_coach, gw_info, chips: Object.keys(names).map(chip) };
  const ctx = vm.createContext({ D, P: { 1: { name: 'Salah', pos: 'MID' }, 2: { name: 'Saka', pos: 'MID' } }, esc: String, f1: n => n.toFixed(1),
    sgn: n => `+${n.toFixed(1)}`, money: n => `£${n.toFixed(1)}m`, pitch: xi => `<i>pitch ${xi}</i>` });
  vm.runInContext(source, ctx);
  const html = vm.runInContext(`chipCoach(${g})`, ctx);
  assert.doesNotMatch(html, /undefined|NaN|null/);
  return html;
}
const advice = (rows, play = null) => ({ gw: 22, play, rows, missing: null });
const team = { xi: [1], bench: [], captain: 1, vice: 1, in: [1], out: [2], bank: 0.2, xp: 58.6 };

test('hold: says so, with each gain and what it waits for, and keeps teams behind Details', () => {
  const html = coach(advice([row('freehit', 'hold', { team }), row('bboost', 'hold', { later: 'big', hold: 20 })]));
  assert.match(html, /Hold your chips this week/);
  assert.match(html, /16 more gameweeks to use them/);
  assert.match(html, /4 or more clubs have a double confirmed later/);
  assert.match(html, /<details[\s\S]*Best Free Hit team if you played it now[\s\S]*pitch 1/);
  assert.doesNotMatch(html, /btn primary/);
});
test('play: names the chip, the gain, the team and one button', () => {
  const html = coach(advice([row('wildcard', 'play', { gain: 22, hold: 19.8, team }), row('bboost', 'hold')], 'wildcard'));
  assert.match(html, /Play your Wildcard in GW22/);
  assert.match(html, /\+22\.0 points, more than the 19\.8 worth waiting for/);
  assert.match(html, /data-chipplan="wildcard:22"/);
  assert.match(html, /Your Wildcard team[\s\S]*Out \(1\)[\s\S]*<td>Saka<\/td><td><b>Salah<\/b>[\s\S]*<details class="coach-more"/);
});
test('Wildcard and Bench Boost as a pair: says so, and the button pins both', () => {
  const html = coach(advice([row('wildcard', 'play', { gain: 34, hold: 30.1, team, bb_gw: 24, pair: true }), row('bboost', 'hold', { hold: null, waits: true })], 'wildcard'));
  assert.match(html, /more than the 30\.1 worth waiting for\. Counted together with your Bench Boost in GW24/);
  assert.match(html, /data-chipplan="wildcard:22,bboost:24"/);
  assert.match(html, /Goes with your Wildcard[\s\S]*<td class="n">Wildcard<\/td>/);
});
test('a Wildcard on hold never says a Bench Boost follows it', () => {
  assert.doesNotMatch(coach(advice([row('wildcard', 'hold', { bb_gw: 24 })])), /Followed by|GW24/);
  assert.match(coach(advice([row('wildcard', 'hold', { bb_gw: 24, pair: true })])), /Counted with a Bench Boost in GW24/);
});
test('Bench Boost after the Wildcard: waits for its best week, then plays', () => {
  assert.match(coach(advice([row('bboost', 'hold', { hold: null, best_gw: 24 })])), /Your bench looks better in GW24[\s\S]*<td class="n">GW24<\/td>/);
  const html = coach(advice([row('bboost', 'play', { gain: 15, hold: 0, best_gw: 22 })], 'bboost'));
  assert.match(html, /\+15\.0 points\. Your bench is at its best this week/);
  assert.doesNotMatch(html, /more than the/);
});
test('forced: says the chip would be lost, not that it beats waiting', () => {
  const html = coach(advice([row('bboost', 'play', { forced: true, hold: 0 })], 'bboost'), 38);
  assert.match(html, /Use it now or lose a chip: they expire after GW38/);
  assert.doesNotMatch(html, /more than the/);
});
test('locked, early, blocked and no-team chips say why', () => {
  assert.match(coach(advice(['wildcard', '3xc'].map(k => row(k, 'locked', { gain: null, hold: null }))), 17), /No chip to play this week[\s\S]*Your next 2 unlock in GW20/);
  const html = coach(advice([row('wildcard', 'early', { gain: null, hold: null, opens: 22 }), row('freehit', 'blocked', { gain: null, hold: null }), row('bboost', 'no_team', { gain: null, hold: null })]), 20);
  assert.match(html, /Weighed from GW22/);
  assert.match(html, /doesn't allow two in a row/);
  assert.match(html, /No team could be worked out/);
});
test('no advice is said, never filled in', () => {
  assert.match(coach(null), /No advice yet/);
  assert.match(coach({ ...advice([]), missing: 'no plan for this gameweek' }), /No advice this update[\s\S]*no plan for this gameweek/);
  assert.match(coach(advice([]), 30), /You've played every chip this season/);
});
