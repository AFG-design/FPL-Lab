// Team view: slot-minutes pitch map, drilldown, tactical subs, and honest unavailable fallback.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const teamSrc = readFileSync(new URL('../site/js/views/team.js', import.meta.url), 'utf8');

function makeCtx(slots = null) {
  const players = [
    { id: 1, name: 'Raya', pos: 'GKP', team: 1, price: 5.5, mins: 900, p_start: 0.99, nailed: 99, xp5: 22.0, status: 'a', chance: 100 },
    { id: 2, name: 'Saliba', pos: 'DEF', team: 1, price: 6.0, mins: 900, p_start: 0.98, nailed: 98, xp5: 25.0, status: 'a', chance: 100 },
    { id: 3, name: 'Calafiori', pos: 'DEF', team: 1, price: 5.8, mins: 630, p_start: 0.72, nailed: 75, xp5: 19.5, status: 'd', chance: 75 },
    { id: 4, name: 'Lewis-Skelly', pos: 'DEF', team: 1, price: 4.5, mins: 270, p_start: 0.28, nailed: 30, xp5: 9.0, status: 'a', chance: 100 },
    { id: 5, name: 'Saka', pos: 'MID', team: 1, price: 10.1, mins: 850, p_start: 0.96, nailed: 96, xp5: 34.2, status: 'a', chance: 100 },
    { id: 6, name: 'Havertz', pos: 'FWD', team: 1, price: 8.2, mins: 810, p_start: 0.91, nailed: 91, xp5: 28.4, status: 'a', chance: 100 },
  ];
  const P = Object.fromEntries(players.map(p => [p.id, p]));
  const T = {
    1: {
      id: 1, short: 'ARS', name: 'Arsenal', code: 3, att: 1.25, def: 0.82,
      slots,
      trend: [{ gw: 1, opp: 2, home: true, gf: 2, ga: 0, xgf: 2.1, xga: 0.6 }],
      fx: { 12: [{ opp: 2, home: true, xgf: 2.0, xga: 0.7, fdr: 2 }] },
      sp: { for: 0.55, against: 0.25, games: 10 },
    },
    2: { id: 2, short: 'LEE', name: 'Leeds', code: 2, att: 0.95, def: 1.12, slots: null, trend: [], fx: {}, sp: null },
  };
  const D = {
    meta: { next_gw: 12 },
    players,
    teams: T,
    squad: [{ id: 5 }],
    setpieces: { now: { 1: { pen: [5], cor: [5], fk: [5] } } },
    sources: { slot_minutes: slots ? { ok: true, built: '2026-11-24T12:00:00Z', matches: 10, teams: 20 } : { ok: null, skipped: 'API_FOOTBALL_KEY not set' } },
  };
  const ctx = vm.createContext({
    D, P, T, GWS: [12], MINE: new Set([5]),
    S: { club: 1, teamForm: null, teamSlot: null },
    store: { get: () => null, set: () => {} },
    esc: s => String(s ?? ''),
    rankFmt: n => n == null ? "–" : n.toLocaleString("en-GB").replace("-", "−"),
    f1: x => Number(x || 0).toFixed(1),
    badge: id => `<img alt="${id}">`,
    statBadge: (l, v) => `<div><dt>${l}</dt><dd>${v}</dd></div>`,
    teamStrength: () => ({ pts: 88, win: 70, att: 125, def: 120 }),
    likelyXI: () => players.slice(0, 5),
    squadBadge: id => (id === 5 ? '<span>Yours</span>' : ''),
    fplChance: c => (c == null ? '?' : `${c}%`),
    fdrChip: x => `<span>${T[x.opp].short}</span>`,
    wdl: () => ({ w: 0.65, d: 0.2, l: 0.15 }),
    csChance: () => 0.48,
    lineChart: () => '<svg></svg>',
    nailedPill: p => `<span>${p.nailed}%</span>`,
    xpg: () => 6.4,
    stateView: ({ title }) => `<div>${title}</div>`,
  });
  vm.runInContext(teamSrc, ctx);
  return ctx;
}

test('Team view shows honest Not collected state and model Likely XI when slot minutes are absent', () => {
  const ctx = makeCtx(null);
  const html = vm.runInContext('vTeam()', ctx);
  assert.match(html, /Not collected/);
  assert.match(html, /ESPN/);
  assert.match(html, /Model likely XI/);
  assert.match(html, /Start chance from model \(not slot minutes\)/);
  assert.doesNotMatch(html, /class="tm-pitch"/);
});

test('Team view renders formation selector, pitch slots, drilldown bars and tactical subs when slot data exists', () => {
  const slots = {
    matches: 10,
    total_mins: 900,
    formations: [{
      name: '4-3-3', matches: 10, mins: 900, share_pct: 100.0,
      slots: [
        { grid: '1:1', row: 1, col: 1, pos: 'G', label: 'GK', total_mins: 900, players: [{ id: 1, name: 'Raya', mins: 900, share_pct: 100.0 }] },
        { grid: '2:2', row: 2, col: 2, pos: 'D', label: 'RCB', total_mins: 900, players: [{ id: 2, name: 'Saliba', mins: 900, share_pct: 100.0 }] },
        { grid: '2:4', row: 2, col: 4, pos: 'D', label: 'LB', total_mins: 900, players: [
          { id: 3, name: 'Calafiori', mins: 630, share_pct: 70.0 },
          { id: 4, name: 'Lewis-Skelly', mins: 270, share_pct: 30.0 },
        ] },
      ],
      tactical_subs: [{ id: 6, name: 'Havertz', pos: 'F', mins: 25 }],
    }],
  };
  const ctx = makeCtx(slots);
  const html = vm.runInContext('vTeam()', ctx);
  assert.match(html, /class="tm-pitch"/);
  assert.match(html, /4-3-3/);
  assert.match(html, /Saliba/);
  assert.match(html, /Calafiori/);
  assert.match(html, /Lewis-Skelly/);
  assert.match(html, /70\.0%/);
  assert.match(html, /Tactical subs \(out-of-position\)/);
  assert.match(html, /Havertz/);
});

// T-02..T-04: Season | Last 5 windows, FPL flags, average minutes per start and utility callouts
function windowed() {
  const form = (lb, mins, extra = {}) => ({
    matches: mins / 90, total_mins: mins, utility: [],
    formations: [{
      name: '4-3-3', matches: mins / 90, mins, share_pct: 100.0, tactical_subs: [],
      slots: [
        { grid: '1:3', row: 1, col: 3, pos: 'G', label: 'GK', role: 'GK', total_mins: mins, players: [{ id: 1, name: 'Raya', mins, share_pct: 100.0, starts: mins / 90, start_mins: mins }] },
        { grid: '2:5', row: 2, col: 5, pos: 'D', label: 'LB', role: 'LB', total_mins: mins, players: lb },
      ],
    }],
    ...extra,
  });
  const season = form([
    { id: 3, name: 'Calafiori', mins: 630, share_pct: 70.0, starts: 8, start_mins: 520 },
    { id: 4, name: 'Lewis-Skelly', mins: 270, share_pct: 30.0, starts: 2, start_mins: 170 },
  ], 900, {
    utility: [{ id: 4, name: 'Lewis-Skelly', mins: 400, split: [{ role: 'LB', mins: 270, pct: 67.5 }, { role: 'CM', mins: 130, pct: 32.5 }] }],
  });
  season.last5 = form([
    { id: 4, name: 'Lewis-Skelly', mins: 360, share_pct: 80.0, starts: 4, start_mins: 345 },
    { id: 3, name: 'Calafiori', mins: 90, share_pct: 20.0, starts: 1, start_mins: 65 },
  ], 450, { from: '2026-10-18', to: '2026-11-21', gw_from: 8, gw_to: 12 });
  return season;
}

test('Team view defaults to Last 5 and recalculates shares, starters and averages for Season', () => {
  const ctx = makeCtx(windowed());
  ctx.S.teamWin = 'last5';
  let html = vm.runInContext('vTeam()', ctx);
  assert.match(html, /data-twin="last5" aria-pressed="true"/);
  assert.match(html, /Last 5 matches, GW8–GW12/);
  assert.match(html, /80\.0%/);                         // Lewis-Skelly leads the LB slot recently
  assert.match(html, /86'\/start/);                     // 345 / 4 starts on his slot card
  ctx.S.teamWin = 'season';
  html = vm.runInContext('vTeam()', ctx);
  assert.match(html, /data-twin="season" aria-pressed="true"/);
  assert.match(html, /Season: 10 finished matches/);
  assert.match(html, /70\.0%/);
  assert.match(html, /8 starts here · avg 65' per start/);
  assert.doesNotMatch(html, /Last 5 isn't available|hasn't been built/);
});

test('Team view shows the FPL flag with its news, and utility players with their split', () => {
  const ctx = makeCtx(windowed());
  ctx.P[3].news = 'Knock - 75% chance of playing';
  ctx.S.teamWin = 'season';
  ctx.S.teamSlot = '2:5';
  const html = vm.runInContext('vTeam()', ctx);
  assert.match(html, /class="tm-sl-flag warn" title="Knock - 75% chance of playing">75%</);
  assert.match(html, /Knock - 75% chance of playing<\/div>/);  // news visible in the drill-down, not only on hover
  assert.match(html, />Utility</);
  assert.match(html, /LB 68% \/ CM 33%/);
  assert.match(html, /Utility players/);
});

test('Team view falls back to Season and says why when a club has no Last 5', () => {
  const sl = windowed();
  sl.last5 = null;
  sl.last5_missing = 2;
  const ctx = makeCtx(sl);
  ctx.S.teamWin = 'last5';
  const html = vm.runInContext('vTeam()', ctx);
  assert.match(html, /2 of its matches have no kickoff date yet/);
  assert.match(html, /data-twin="season" aria-pressed="true"/);
  assert.match(html, /data-twin="last5" aria-pressed="false" disabled/);
  assert.match(html, /Season: 10 finished matches/);
});
