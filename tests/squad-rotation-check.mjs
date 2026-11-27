// FL-275: Squad Rotation & Bench-Cover Check ("Hidden traps").
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const src = readFileSync(new URL('../site/js/components/rating.js', import.meta.url), 'utf8');

function makeCtx({ players, teams, fixtures = {}, pg = [12, 13, 14, 15, 16] }) {
  const P = Object.fromEntries(players.map(p => [p.id, p]));
  const ctx = vm.createContext({
    D: { squad: [], players, crowd: null },
    P,
    T: teams,
    PG: pg,
    esc: s => String(s ?? ''),
    fxFor: (tid, gw) => fixtures[`${tid}:${gw}`] || [{ opp: 99, d: 2, h: true }],
    fxText: (p, gw) => {
      const fx = fixtures[`${p.team}:${gw}`] || [{ opp: 99, d: 2, h: true }];
      return fx.length ? `OPP (${fx[0].d})` : 'Blank';
    },
  });
  vm.runInContext(src, ctx);
  return ctx;
}

test('Flags starter with <70% ESPN last-5 minute share, thin bench cover, and defender FDR clash', () => {
  const players = [
    { id: 1, name: 'RotMid', pos: 'MID', team: 1, status: 'a', nailed: 78 },
    { id: 2, name: 'DefA', pos: 'DEF', team: 1, status: 'a', nailed: 90 },
    { id: 3, name: 'DefB', pos: 'DEF', team: 2, status: 'a', nailed: 90 },
    { id: 4, name: 'DefC', pos: 'DEF', team: 3, status: 'a', nailed: 90 },
    { id: 5, name: 'BenchGK', pos: 'GKP', team: 1, status: 'a', nailed: 20 },
    { id: 6, name: 'BenchGood', pos: 'MID', team: 1, status: 'a', nailed: 85 },
    { id: 7, name: 'BenchWeak1', pos: 'DEF', team: 1, status: 'a', nailed: 40 },
    { id: 8, name: 'BenchWeak2', pos: 'FWD', team: 1, status: 'a', nailed: 30 },
  ];
  const teams = {
    1: {
      short: 'ARS',
      slots: {
        last5: {
          matches: 5, total_mins: 450,
          formations: [{
            slots: [
              { players: [{ id: 1, mins: 260 }, { id: 2, mins: 450 }] },
            ],
          }],
        },
      },
    },
    2: { short: 'CHE' },
    3: { short: 'LIV' },
  };
  const fixtures = {
    '1:14': [{ opp: 9, d: 5, h: false }],
    '2:14': [{ opp: 8, d: 4, h: false }],
    '3:14': [{ opp: 7, d: 4, h: false }],
  };
  const ctx = makeCtx({ players, teams, fixtures });
  const me = { xi: [1, 2, 3, 4], bench: [5, 6, 7, 8] };
  const w0 = { sq: [1, 2, 3, 4, 5, 6, 7, 8] };
  // FL-275's panel is now items in Home's "Before the deadline" list (squadTrapsItems): one counted item per trap
  const items = ctx.squadTrapsItems(me, w0), html = items.map(t => t[1]).join(" ");
  assert.equal(items.filter(t => t[2]).length, 3);
  assert.match(html, /1 starter with rotation risk/);
  assert.match(html, /RotMid/);
  assert.match(html, /58% of ARS's mins/);
  assert.match(html, /Thin bench cover: 1 of 3 outfield subs nailed/);
  assert.match(html, /GW14 defender fixture clash: 4 of 4 in tough\/blank games|GW14 defender fixture clash: 3 of 4 in tough\/blank games/);
});

test('Says no hidden traps when starters are nailed, bench has 2+ nailed outfielders, and no defender clash', () => {
  const players = [
    { id: 1, name: 'NailedMid', pos: 'MID', team: 1, status: 'a', nailed: 92 },
    { id: 2, name: 'DefA', pos: 'DEF', team: 1, status: 'a', nailed: 90 },
    { id: 3, name: 'DefB', pos: 'DEF', team: 2, status: 'a', nailed: 90 },
    { id: 4, name: 'DefC', pos: 'DEF', team: 3, status: 'a', nailed: 90 },
    { id: 5, name: 'BenchGK', pos: 'GKP', team: 1, status: 'a', nailed: 20 },
    { id: 6, name: 'BenchGood1', pos: 'MID', team: 1, status: 'a', nailed: 85 },
    { id: 7, name: 'BenchGood2', pos: 'DEF', team: 1, status: 'a', nailed: 78 },
    { id: 8, name: 'BenchWeak', pos: 'FWD', team: 1, status: 'a', nailed: 30 },
  ];
  const teams = {
    1: { short: 'ARS', slots: { last5: { matches: 5, total_mins: 450, formations: [{ slots: [{ players: [{ id: 1, mins: 420 }, { id: 2, mins: 450 }] }] }] } } },
    2: { short: 'CHE' },
    3: { short: 'LIV' },
  };
  const ctx = makeCtx({ players, teams });
  const items = ctx.squadTrapsItems({ xi: [1, 2, 3, 4], bench: [5, 6, 7, 8] }, { sq: [1, 2, 3, 4, 5, 6, 7, 8] });
  // clear: one uncounted "good" line that says what was checked
  assert.equal(items.length, 1);
  assert.deepEqual([items[0][0], items[0][2]], ["good", false]);
  assert.match(items[0][1], /no hidden traps/);
});
