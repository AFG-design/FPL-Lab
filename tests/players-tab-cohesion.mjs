// FL-384: the Players tab's three pages show a player, a forecast and a filter the same way.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const read = f => readFileSync(new URL(`../site/${f}`, import.meta.url), 'utf8');
const player = (id, more = {}) => ({ id, name: `P${id}`, full: `Full P${id}`, team: 1, pos: 'DEF', price: 5, pts: 10, mins: 900, nailed: 90, status: 'a',
  chance: 100, news: '', xgi90: 0.1 * id, xgi90_4: 0.2, us: null, xp: { 18: 4, 19: 3 }, ...more });

function load(players, mine = []) {
  const ctx = vm.createContext({ console, location: { hash: '' }, addEventListener() {}, matchMedia: () => ({ matches: false }),
    localStorage: { getItem: () => null, setItem() {} }, document: { querySelector: () => ({ addEventListener() {} }), querySelectorAll: () => [] } });
  for (const f of ['core/state', 'components/tags', 'views/stats', 'views/stats-more']) {
    vm.runInContext(read(`js/${f}.js`), ctx);
  }
  ctx.players = players; ctx.mine = mine;
  vm.runInContext(`D = { meta: { next_gw: 18 }, players }; T = { 1: { id: 1, short: 'MCI' } }; MINE = new Set(mine);
    var shirtURL = () => 'kits/x.webp', fcTot = p => ({ sum: p.xp[18] + p.xp[19] }), fcTxt = p => (p.xp[18] + p.xp[19]).toFixed(1), fcLabel = () => 'next 2', nailedPill = p => p.nailed;`, ctx);
  return code => vm.runInContext(code, ctx);
}

test('all three pages draw a player with the one shared cell', () => {
  for (const f of ['players', 'xptable', 'stats-more']) {
    assert.match(read(`js/views/${f}.js`), /playerCell\(/, f);
    assert.doesNotMatch(read(`js/views/${f}.js`), /class="shirt"/, `${f} draws its own shirt`);
  }
});

test('the shared cell: name, club, position, and "Yours" only for a squad player', () => {
  const run = load([player(1), player(2)], [1]);
  assert.match(run('playerCell(players[0])'), /P1<\/button>.*MCI · DEF<span class="pcell-yours"> · Yours<\/span>/s);
  assert.doesNotMatch(run('playerCell(players[1])'), /Yours/);
  assert.match(run('playerCell(players[0], { hide: ["team", "pos"] })'), /pcell-club"><span class="pcell-yours">Yours/, 'no dot with nothing before it');
});

test('no shirts in the tables, except the ranked top ten (Points leaders)', () => {
  const run = load([player(1)]);
  assert.doesNotMatch(run('playerCell(players[0])'), /<img/);
  assert.doesNotMatch(run('statTable({ rows: players, cols: [] })'), /<img/);
  assert.match(run('statTable({ rows: players, cols: [], rank: true })'), /<img class="shirt"/);
  for (const f of ['players', 'xptable']) assert.doesNotMatch(read(`js/views/${f}.js`), /shirt: true/, f);
});

test('a Stats table sorts by the picked column, high to low, with a missing value last', () => {
  const run = load([player(1, { v: 2 }), player(2, { v: null }), player(3, { v: 9 })]);
  const html = run('S.t1 = "v"; statTable({ key: "t1", rows: players, cols: [{ id: "o", label: "Other", by: p => p.id }, { id: "v", label: "Val", by: p => p.v }] })');
  assert.deepEqual([...html.matchAll(/>(P\d)<\/button>/g)].map(m => m[1]), ['P3', 'P1', 'P2']);
  assert.match(html, /aria-sort="descending"[^>]*>Val ↓/);
  assert.match(run('statTable({ rows: [], cols: [] })'), /No players match these filters/);
});

test("out of position: says so when the shot data doesn't record it, and lists them when it does", () => {
  const without = load([player(1), player(2)])('oopHTML()');
  assert.match(without, /can't be listed: the current shot data doesn't record/);
  assert.doesNotMatch(without, /<h2>Out of position/);
  const withPos = load([player(1, { upos: 'M S' }), player(2, { upos: 'D' })])('oopHTML()');
  assert.match(withPos, /<h2>Out of position/);
  assert.doesNotMatch(withPos, /can't be listed/);
});

test('every Stats section, Players and the xP table have a "What the labels mean" list', () => {
  const run = load([player(1)]);
  const want = [...run('STATS_TABS.map(t => t[0])'), 'players', 'xptable'];
  assert.deepEqual(want.filter(k => !run('Object.keys(STAT_LABELS)').includes(k)), []);
});
