// FL-393: Players table xP sparklines — rising, dipping, flat, blank breaks, and 1-GW omission.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const read = f => readFileSync(new URL(`../site/js/${f}`, import.meta.url), 'utf8');
const src = read('views/players.js');
const cell = read('components/tags.js').match(/function flagPill[\s\S]*/)[0];

function renderPlayers(players, { gws = [19, 20, 21, 22, 23], blanks = {} } = {}) {
  const P = Object.fromEntries(players.map(p => [p.id, p]));
  const T = { 1: { id: 1, name: 'Liverpool', short: 'LIV' }, 2: { id: 2, name: 'Arsenal', short: 'ARS' } };
  const S = {
    view: 'players', q: '', pos: 'ALL', team: 'ALL', minp: '', maxp: '', minform: '', own: 'any',
    minnail: '', minxmin: '', fxtop: '', arch: '', mineOnly: false, rshift: false, sedge: false,
    sort: 'xp5', dir: -1, cmp: [], xh: gws.length, filtOpen: false,
  };
  const ctx = vm.createContext({
    D: { meta: { next_gw: gws[0], built: '2026-12-29T20:00:00Z' }, players, squad: [], crowd: null },
    P, T, S, MINE: new Set(),
    ROLE_SHIFTS: { data: null, loading: null, done: true },
    STYLES: { data: null, loading: null, done: true },
    store: { get: () => null, set: () => {} },
    esc: s => String(s ?? ''),
    f1: v => Number(v || 0).toFixed(1),
    money: v => `£${Number(v).toFixed(1)}m`,
    fcGws: () => gws,
    fcLabel: () => `next ${gws.length}`,
    fcTot: p => ({ sum: gws.reduce((a, g) => a + (p.xp?.[g] || 0), 0) }),
    fcTxt: p => gws.reduce((a, g) => a + (p.xp?.[g] || 0), 0).toFixed(1),
    fcButtons: () => '',
    fxFor: (tid, g) => blanks[`${tid}:${g}`] ? [] : [{ opp: 2, h: true }],
    xpCell: (id, g) => String(P[id]?.xp?.[g] ?? '–'),
    fplChance: c => `${c}%`,
    playerTags: () => '', listTags: () => '', icon: () => '', term: (_, l) => l,
    stateView: ({ title }) => `<div>${title}</div>`,
    nextPriceUpdate: () => null, priceUpdateTxt: () => '',
  });
  vm.runInContext(cell + src, ctx);
  return ctx.vPlayers();
}

const mk = (id, name, xp) => ({
  id, name, full: name, team: 1, pos: 'MID', price: 7.0, form: 5.0, pts: 60, xg: 2, xa: 2,
  xgi90_4: 0.5, own: 10, nailed: 90, xmin: 85, xp1: xp[19] ?? 0, xp, status: 'a', chance: 100, news: '',
});

test('sparkline marks rising (>= +0.5), dipping (<= -0.5), and flat runs', () => {
  const html = renderPlayers([
    mk(1, 'Riser', { 19: 4.0, 20: 4.5, 21: 5.0, 22: 5.5, 23: 6.0 }),
    mk(2, 'Dipper', { 19: 6.0, 20: 5.6, 21: 5.1, 22: 4.6, 23: 4.2 }),
    mk(3, 'Steady', { 19: 5.0, 20: 5.1, 21: 4.9, 22: 5.0, 23: 5.2 }),
  ]);
  assert.match(html, /xrun-spark up/);
  assert.match(html, /xrun-spark down/);
  assert.match(html, /xrun-spark flat/);
});

test('blank GW breaks the sparkline into separate segments and marks a blank dot', () => {
  const html = renderPlayers(
    [mk(1, 'Blanker', { 19: 5.0, 20: 5.4, 22: 5.8, 23: 6.2 })],
    { blanks: { '1:21': true } },
  );
  assert.match(html, /GW21: no fixture/);
  assert.match(html, /class="xrun-blank"/);
  assert.equal((html.match(/<polyline /g) || []).length, 2, 'polyline splits around the blank GW');
});

test('single-GW forecast period omits the sparkline', () => {
  const html = renderPlayers([mk(1, 'OneWeek', { 19: 5.5 })], { gws: [19] });
  assert.doesNotMatch(html, /xrun-spark/);
});
