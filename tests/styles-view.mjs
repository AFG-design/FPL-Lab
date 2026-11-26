// Style profiles UI (components/styles.js, Item 3 Stage 2, Beta): facts worded from the data, arrow + words (never
// colour alone), and honest messages for a missing file, an unmatched player and a low sample.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const src = readFileSync(new URL('../site/js/components/styles.js', import.meta.url), 'utf8');

function ctx(styles, players = {}) {
  const els = {};
  const c = vm.createContext({
    D: { meta: { built: 'x' } }, P: players,
    T: { 1: { name: 'Aston Villa', short: 'AVL' }, 2: { name: 'Liverpool', short: 'LIV' }, 9: { name: 'Everton', short: 'EVE' } },
    esc: s => String(s ?? ''),
    fetch: async () => ({ ok: !!styles, json: async () => styles }),
    document: { getElementById: id => els[id] || null, querySelectorAll: () => [] },
  });
  vm.runInContext(src, c);
  return { c, els };
}

const FACT_W = { ch: 'header', share: 0.33, prior: 0.14, opp_rank: 3, opp_xga_pm: 0.2, dir: 'weak' };
const FACT_S = { ch: 'header', share: 0.33, prior: 0.14, opp_rank: 16, opp_xga_pm: 0.05, dir: 'strong' };

test('facts say the share, the position average and the opponent rank, both ways', () => {
  const { c } = ctx(null);
  assert.equal(c.styFact(FACT_W, 'AVL', 20, 'FWD'),
    '33% of his xG comes from headed chances (FWD average 14%) · AVL concede the 3rd-most xG from headed chances (of 20 clubs)');
  assert.match(c.styFact(FACT_S, 'LIV', 20, 'FWD'), /LIV concede the 5th-fewest xG/);   // rank 16 of 20 = 5th-fewest
  assert.equal(vm.runInContext('styOrd(11)', c), '11th');
  assert.equal(vm.runInContext('styOrd(22)', c), '22nd');
});

test('pills carry an arrow and words, not colour alone, and nothing when there is no fact', () => {
  const { c } = ctx(null);
  const up = c.styPill([FACT_W, FACT_S], 'AVL', 20, 'FWD');
  assert.match(up, /▲/);
  assert.match(up, /<span class="sr">Style \(Beta\), plays to a weakness: <\/span>Headers \+1/);
  assert.doesNotMatch(up, /class="[^"]*\b(up|down|good|bad)\b/);   // no shared verdict colours
  assert.match(c.styPill([FACT_S], 'LIV', 20, 'FWD'), /▼.*into a strength/);
  assert.equal(c.styPill([], 'AVL', 20, 'FWD'), '');
});

function cardEl(pid) { return { dataset: { pid: String(pid) }, innerHTML: '', isConnected: true }; }

test('player card: missing file, unmatched player and low sample are said in words', async () => {
  let { c, els } = ctx(null, { 5: { name: 'Barry', pos: 'FWD' } });
  els.stylecard = cardEl(5);
  await c.fillStyleCard(5);
  assert.match(els.stylecard.innerHTML, /didn't load/);

  const doc = { meta: { shots_to: '2026-11-01', channels: ['header'] }, priors: { FWD: { header: 0.14 } }, players: {
    6: { shots: 3, npxg: 0.4, pens: 0, share: { header: 0.2 }, low_sample: true } }, fixtures: {}, teams: {} };
  ({ c, els } = ctx(doc, { 5: { name: 'Barry', pos: 'FWD' }, 6: { name: 'Kid', pos: 'FWD' } }));
  els.stylecard = cardEl(5);
  await c.fillStyleCard(5);
  assert.match(els.stylecard.innerHTML, /No Understat shot profile for Barry/);
  els.stylecard = cardEl(6);
  await c.fillStyleCard(6);
  assert.match(els.stylecard.innerHTML, /Only 3 shots \(0\.4 non-penalty xG\)/);
  assert.match(els.stylecard.innerHTML, /no match-ups are listed/);
  assert.match(els.stylecard.innerHTML, /Shots up to 1 Nov/);
  assert.match(els.stylecard.innerHTML, /not used in xP or the planner/);
});
