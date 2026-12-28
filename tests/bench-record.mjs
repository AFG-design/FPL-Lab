// FL-389: the player sheet only says a man came off the bench when he really did, and how often. It used to say "often"
// from the model's sub chance, which runs about double what happens (Saliba: "often", with none in ten gameweeks).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

function minutesLine(extra) {
  const ctx = vm.createContext({ location: { hash: '' }, document: { querySelector: () => ({ addEventListener() {} }) } });
  for (const file of ['core/state', 'core/model', 'components/player-sheet']) {
    vm.runInContext(readFileSync(new URL(`../site/js/${file}.js`, import.meta.url), 'utf8'), ctx);
  }
  ctx.extra = extra;
  vm.runInContext(`P = {1: {id: 1, name: 'Player', team: 1, pos: 'GKP', chance: null, status: 'a', news: '', xmin: 30, xp1: 2,
    s_min: [90,0,0,20], xp: {11: 2}, xp_detail: {mins: 2}, p_start: .3, psub: .5, ...extra}};
    T = {1: {name: 'Club', short: 'CLB', fx: {11: [{opp: 1, home: true, xgf: 1.2, xga: 1.1}]}}}; PG = [11];`, ctx);
  return vm.runInContext('whyXP(P[1], 11)', ctx);
}

test('real appearances off the bench are given as a count', () => {
  assert.match(minutesLine({ st5: [2, 5], sb5: 1 }), /He started 2 of his club's last 5 games and came off the bench in 1\./);
});

test('none: the bench is not mentioned, however high the model puts his sub chance', () => {
  const html = minutesLine({ st5: [2, 5], sb5: 0 });
  assert.match(html, /He started 2 of his club's last 5 games\./);
  assert.doesNotMatch(html, /bench/);
});

test('data from before the count existed: not mentioned rather than guessed', () => {
  assert.doesNotMatch(minutesLine({ st5: [2, 5] }), /bench/);
});
