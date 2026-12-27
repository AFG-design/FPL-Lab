// FL-270: Players "Role shift" and "Style edge" quick filter toggles.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const read = f => readFileSync(new URL(`../site/js/${f}`, import.meta.url), 'utf8');
const src = read('views/players.js'), cell = read('components/tags.js').match(/function flagPill[\s\S]*/)[0];   // the shared player cell

function makeCtx({ roleShifts, styles, state = {} } = {}) {
  let renderCalls = 0;
  let rsLoads = 0;
  let styLoads = 0;
  const players = [
    { id: 1, name: 'Neto', full: 'Pedro Neto', team: 1, pos: 'MID', price: 6.2, form: 5.5, pts: 45, xg: 2.1, xa: 1.8, xgi90_4: 0.52, own: 4.2, nailed: 82, xmin: 78, xp1: 5.4, xp: { 12: 5.4, 13: 4.8 }, status: 'a', chance: 100, news: '' },
    { id: 2, name: 'Saka', full: 'Bukayo Saka', team: 2, pos: 'MID', price: 10.1, form: 7.2, pts: 72, xg: 4.0, xa: 3.5, xgi90_4: 0.78, own: 35.0, nailed: 95, xmin: 88, xp1: 7.1, xp: { 12: 7.1, 13: 6.2 }, status: 'a', chance: 100, news: '' },
    { id: 3, name: 'Gusto', full: 'Malo Gusto', team: 1, pos: 'DEF', price: 5.0, form: 4.1, pts: 38, xg: 0.5, xa: 1.4, xgi90_4: 0.25, own: 6.0, nailed: 75, xmin: 74, xp1: 4.2, xp: { 12: 4.2, 13: 4.0 }, status: 'a', chance: 100, news: '' },
    { id: 4, name: 'Raya', full: 'David Raya', team: 2, pos: 'GKP', price: 5.5, form: 4.5, pts: 44, xg: 0, xa: 0, xgi90_4: 0, own: 28.0, nailed: 99, xmin: 90, xp1: 4.5, xp: { 12: 4.5, 13: 4.4 }, status: 'a', chance: 100, news: '' },
  ];
  const P = Object.fromEntries(players.map(p => [p.id, p]));
  const T = { 1: { id: 1, name: 'Chelsea', short: 'CHE' }, 2: { id: 2, name: 'Arsenal', short: 'ARS' } };
  const S = {
    view: 'players', q: '', pos: 'ALL', team: 'ALL', minp: '', maxp: '', minform: '', own: 'any',
    minnail: '', minxmin: '', fxtop: '', rshift: false, sedge: false, sort: 'xp5', dir: -1,
    cmp: [], xh: 5, filtOpen: false,
    ...state,
  };
  const ctx = vm.createContext({
    D: { meta: { next_gw: 12, built: '2026-11-26T12:00:00Z' }, players, squad: [], crowd: null },
    P, T, S,
    MINE: new Set(),
    ROLE_SHIFTS: roleShifts ?? { data: null, loading: null, done: true },
    STYLES: styles ?? { data: null, loading: null, done: true },
    loadRoleShifts: () => { rsLoads++; return Promise.resolve(ctx.ROLE_SHIFTS.data); },
    loadStyles: () => { styLoads++; return Promise.resolve(ctx.STYLES.data); },
    render: () => { renderCalls++; },
    store: { get: () => null, set: () => {} },
    esc: s => String(s ?? ''),
    f1: v => Number(v || 0).toFixed(1),
    money: v => `£${Number(v).toFixed(1)}m`,
    fcGws: () => [12, 13],
    fcLabel: () => 'next 5',
    fcTot: p => ({ sum: (p.xp[12] || 0) + (p.xp[13] || 0) }),
    fcTxt: p => ((p.xp[12] || 0) + (p.xp[13] || 0)).toFixed(1),
    fcButtons: () => '',
    fxFor: () => [{ opp: 2, h: true }],
    xpCell: (id, g) => String(P[id]?.xp?.[g] ?? '–'),
    shirtURL: () => '',
    fplChance: c => `${c}%`,
    playerTags: () => '',
    listTags: () => '',
    icon: () => '',
    term: (_, l) => l,
    stateView: ({ title }) => `<div class="empty">${title}</div>`,
    nextPriceUpdate: () => null,
    priceUpdateTxt: () => '',
  });
  vm.runInContext(cell + src, ctx);
  return { ctx, getCounts: () => ({ renderCalls, rsLoads, styLoads }) };
}

test('Role shift toggle filters only eligible && alert players', () => {
  const roleShifts = {
    done: true,
    data: {
      players: {
        1: { eligible: true, alert: { dir: 'up', label: 'Attacking shift', reasons: [{ text: 'Started at ST' }] } },
        2: { eligible: false, alert: { dir: 'up', label: 'Should ignore', reasons: [{ text: 'Low sample' }] } },
        3: { eligible: true, alert: null },
      },
    },
  };
  const { ctx } = makeCtx({ roleShifts, state: { rshift: true } });
  const html = ctx.vPlayers();
  assert.match(html, />1 player</);
  assert.match(html, />Neto</);
  assert.doesNotMatch(html, />Saka</);
  assert.doesNotMatch(html, />Gusto</);
  assert.match(html, /data-ftoggle="rshift" aria-pressed="true"/);
});

test('Style edge toggle filters only next-GW dir==="weak" players and renders style pill slots', () => {
  const styles = {
    done: true,
    data: {
      fixtures: {
        1: [{ gw: 12, opp: 2, facts: [{ ch: 'box_central', dir: 'weak' }] }],
        2: [{ gw: 12, opp: 1, facts: [{ ch: 'box_central', dir: 'strong' }] }, { gw: 13, opp: 1, facts: [{ ch: 'box_central', dir: 'weak' }] }],
        3: [{ gw: 12, opp: 2, facts: [{ ch: 'header', dir: 'weak' }] }],
      },
    },
  };
  const { ctx } = makeCtx({ styles, state: { sedge: true } });
  const html = ctx.vPlayers();
  assert.match(html, />2 players</);
  assert.match(html, />Neto</);
  assert.match(html, />Gusto</);
  assert.doesNotMatch(html, />Saka</);
  assert.match(html, /data-sty-pid="1" data-sty-gw="12"/);
  assert.match(html, /data-ftoggle="sedge" aria-pressed="true"/);
});

test('Role shift + Style edge compose with position and max price filters', () => {
  const roleShifts = {
    done: true,
    data: {
      players: {
        1: { eligible: true, alert: { dir: 'up', label: 'Attacking shift', reasons: [] } },
        2: { eligible: true, alert: { dir: 'up', label: 'Attacking shift', reasons: [] } },
        3: { eligible: true, alert: { dir: 'up', label: 'Attacking shift', reasons: [] } },
      },
    },
  };
  const styles = {
    done: true,
    data: {
      fixtures: {
        1: [{ gw: 12, opp: 2, facts: [{ ch: 'box_central', dir: 'weak' }] }],
        2: [{ gw: 12, opp: 1, facts: [{ ch: 'box_central', dir: 'weak' }] }],
        3: [{ gw: 12, opp: 2, facts: [{ ch: 'header', dir: 'weak' }] }],
      },
    },
  };
  const { ctx } = makeCtx({ roleShifts, styles, state: { pos: 'MID', maxp: '6.5', rshift: true, sedge: true } });
  const html = ctx.vPlayers();
  assert.match(html, />1 player</);
  assert.match(html, />Neto</);
  assert.doesNotMatch(html, />Saka</);
  assert.doesNotMatch(html, />Gusto</);
  assert.match(html, /Clear filters \(4\)/);
});

test('Unavailable role-shift or style data shows explicit note instead of silently returning 0 rows', () => {
  const { ctx } = makeCtx({
    roleShifts: { done: true, data: null },
    styles: { done: true, data: null },
    state: { rshift: true, sedge: true },
  });
  const html = ctx.vPlayers();
  assert.match(html, />4 players</);
  assert.match(html, /Role-shift data didn't load — filter ignored\./);
  assert.match(html, /Style match-up data didn't load — filter ignored\./);
});

test('Unloaded tactical data triggers fetch and displays loading status', () => {
  const { ctx, getCounts } = makeCtx({
    roleShifts: { done: false, data: null },
    styles: { done: false, data: null },
    state: { rshift: true, sedge: true },
  });
  const html = ctx.vPlayers();
  assert.match(html, /Loading role-shift data…/);
  assert.match(html, /Loading style match-up data…/);
  assert.equal(getCounts().rsLoads, 1);
  assert.equal(getCounts().styLoads, 1);
});

test('Archetype filter matches exact archetype id and renders removable chip', () => {
  const styles = {
    done: true,
    data: {
      archetype_catalog: [
        { id: 'inside_forward', label: 'Inside Forward', group: 'AM/W' },
        { id: 'shot_stopper', label: 'Shot-Stopper', group: 'GK' },
      ],
      archetypes: {
        1: { eligible: true, id: 'inside_forward', label: 'Inside Forward', group: 'AM/W', proof: '0.45 npxG/90' },
        2: { eligible: true, id: 'creator_10', label: 'Creator / #10', group: 'AM/W', proof: '0.35 xA/90' },
        4: { eligible: true, id: 'shot_stopper', label: 'Shot-Stopper', group: 'GK', proof: '3.4 saves/90' },
      },
    },
  };
  const { ctx } = makeCtx({ styles, state: { arch: 'inside_forward' } });
  const html = ctx.vPlayers();
  assert.match(html, />1 player</);
  assert.match(html, />Neto</);
  assert.doesNotMatch(html, />Saka</);
  assert.match(html, /Archetype: Inside Forward/);
});

test('Unavailable archetype data shows explicit note instead of silently returning 0 rows', () => {
  const { ctx } = makeCtx({
    styles: { done: true, data: null },
    state: { arch: 'inside_forward' },
  });
  const html = ctx.vPlayers();
  assert.match(html, />4 players</);
  assert.match(html, /Archetype data didn't load — filter ignored\./);
});

test('My squad & watchlist toggle filters Players to squad + starred players only', () => {
  const { ctx } = makeCtx({ state: { mineOnly: true } });
  ctx.MINE.add(1);
  ctx.isStarred = id => id === 3;
  const html = ctx.vPlayers();
  assert.match(html, />2 players</);
  assert.match(html, />Neto</);
  assert.match(html, />Gusto</);
  assert.doesNotMatch(html, />Saka</);
  assert.match(html, /data-ftoggle="mineOnly" aria-pressed="true"/);
});


