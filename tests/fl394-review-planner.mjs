// FL-394: Review in-chart chip callouts and Planner 1-click bench swap for flagged starters.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const read = f => readFileSync(new URL(`../site/js/${f}`, import.meta.url), 'utf8');

test('rankChart pins chip callouts and staggers adjacent chip weeks across two rows', () => {
  const ctx = vm.createContext({
    esc: s => String(s ?? ''),
    rankFmt: n => Number(n).toLocaleString('en-GB'),
    CHIP_SHORT: { wildcard: 'WC', freehit: 'FH', bboost: 'BB', '3xc': 'TC' },
    CHIP_NAME: { wildcard: 'Wildcard', freehit: 'Free Hit', bboost: 'Bench Boost', '3xc': 'Triple Captain' },
  });
  vm.runInContext(read('views/review.js'), ctx);
  const h = Array.from({ length: 18 }, (_, k) => ({
    gw: k + 1,
    rank: Math.max(10000, 800000 - k * 42000),
    pts: 55 + (k % 5) * 6,
    chip: k === 1 ? 'bboost' : k === 2 ? 'freehit' : k === 3 ? 'wildcard' : k === 15 ? '3xc' : null,
  }));
  const svg = ctx.rankChart(h);
  assert.match(svg, /<text class="rc-lbl"[^>]*>BB<\/text>/);
  assert.match(svg, /<text class="rc-lbl"[^>]*>FH<\/text>/);
  assert.match(svg, /<text class="rc-lbl"[^>]*>WC<\/text>/);
  // Adjacent chip pills stagger between y="4" and y="24"
  assert.match(svg, /class="rc-pill"[^>]*y="4"/);
  assert.match(svg, /class="rc-pill"[^>]*y="24"/);
  // Without chips, no callouts are drawn
  const plain = ctx.rankChart([{ gw: 1, rank: 500000, pts: 50 }, { gw: 2, rank: 400000, pts: 60 }]);
  assert.doesNotMatch(plain, /rc-callout/);
});

test('decisionFlags offers a 1-click legal bench swap for a flagged starter, never for a benched player', () => {
  const players = [
    { id: 1, name: 'Raya', pos: 'GKP', chance: 100, status: 'a', xp: { 19: 4.3 } },
    { id: 2, name: 'Gabriel', pos: 'DEF', chance: 100, status: 'a', xp: { 19: 5.5 } },
    { id: 3, name: 'Saliba', pos: 'DEF', chance: 100, status: 'a', xp: { 19: 5.1 } },
    { id: 4, name: 'Hall', pos: 'DEF', chance: 100, status: 'a', xp: { 19: 4.8 } },
    { id: 5, name: 'Saka', pos: 'MID', chance: 25, status: 'd', news: 'Hamstring', xp: { 19: 1.6 } },
    { id: 6, name: 'Salah', pos: 'MID', chance: 100, status: 'a', xp: { 19: 7.4 } },
    { id: 7, name: 'Palmer', pos: 'MID', chance: 100, status: 'a', xp: { 19: 6.8 } },
    { id: 8, name: 'Wirtz', pos: 'MID', chance: 100, status: 'a', xp: { 19: 5.2 } },
    { id: 9, name: 'Haaland', pos: 'FWD', chance: 100, status: 'a', xp: { 19: 6.1 } },
    { id: 10, name: 'Isak', pos: 'FWD', chance: 100, status: 'a', xp: { 19: 6.0 } },
    { id: 11, name: 'Jackson', pos: 'FWD', chance: 100, status: 'a', xp: { 19: 4.4 } },
    // Bench
    { id: 12, name: 'Dubravka', pos: 'GKP', chance: 0, status: 'i', news: 'Knee', xp: { 19: 0 } },
    { id: 13, name: 'Rogers', pos: 'MID', chance: 100, status: 'a', xp: { 19: 4.5 } },
    { id: 14, name: 'Van Hecke', pos: 'DEF', chance: 100, status: 'a', xp: { 19: 3.9 } },
    { id: 15, name: 'Tavernier', pos: 'MID', chance: 50, status: 'd', news: 'Knock', xp: { 19: 5.0 } },
  ];
  const P = Object.fromEntries(players.map(p => [p.id, p]));
  const ctx = vm.createContext({
    D: { squad: players.map(p => ({ id: p.id })) },
    P, PG: [19], SOLVE: { busy: false },
    esc: s => String(s ?? ''),
    sgn: v => (v >= 0 ? '+' : '−') + Math.abs(v).toFixed(1),
    noChance: p => p.chance === 0 || p.status === 'i',
    xpg: (id, g) => P[id]?.xp?.[g] ?? 0,
  });
  vm.runInContext(read('views/planner-decision.js'), ctx);

  const team = { xi: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11], bench: [12, 13, 14, 15] };
  const html = ctx.decisionFlags([], team);
  // Picks Rogers (13, unflagged, 4.5 xP) over Tavernier (15, flagged) and Van Hecke (14, 3.9 xP)
  assert.match(html, /data-flagswap="5:13"/);
  assert.match(html, /Start Rogers \(\+2\.9 xP\)/);

  // If Saka is already on the bench (and only Dubravka is flagged on bench), no swap button appears
  const benchedTeam = { xi: [1, 2, 3, 4, 13, 6, 7, 8, 9, 10, 11], bench: [12, 5, 14, 15] };
  const htmlBenched = ctx.decisionFlags([], benchedTeam);
  assert.doesNotMatch(htmlBenched, /data-flagswap/);
});
