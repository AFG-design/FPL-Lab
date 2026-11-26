// Role-Shift UI (Rank 4 Stage 2 / T-12): pill rendering, player-sheet breakdown, and 3-match guardrail.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const src = readFileSync(new URL('../site/js/components/styles.js', import.meta.url), 'utf8');

function makeCtx(rsDoc) {
  const card = { id: 'roleshiftcard', dataset: { pid: '10' }, innerHTML: '' };
  const pillSlot10 = { isConnected: true, dataset: { rsPid: '10' }, innerHTML: '' };
  const pillSlot11 = { isConnected: true, dataset: { rsPid: '11' }, innerHTML: '' };
  const ctx = vm.createContext({
    D: { meta: { built: '2026-11-26T12:00:00Z' } },
    P: { 10: { id: 10, name: 'Neto', pos: 'MID' }, 11: { id: 11, name: 'NewKid', pos: 'MID' } },
    T: {},
    esc: s => String(s ?? ''),
    fetch: async () => ({ ok: true, json: async () => rsDoc }),
    document: {
      getElementById: id => (id === 'roleshiftcard' ? card : null),
      querySelectorAll: () => [pillSlot10, pillSlot11],
    },
  });
  vm.runInContext(src, ctx);
  return { ctx, card, pillSlot10, pillSlot11 };
}

test('Role-shift pill and player-sheet breakdown render only when eligible && alert', async () => {
  const rsDoc = {
    meta: { guardrails: { min_matches: 3 } },
    players: {
      10: {
        pos: 'MID', eligible: true,
        alert: { dir: 'up', label: 'Attacking shift', reasons: [{ kind: 'slot', text: 'Started at ST in 2 of last 3 starts (was RWB, pitch depth +1.0 rows)' }] },
      },
      11: { pos: 'MID', eligible: false, alert: null },
    },
  };
  const { ctx, card, pillSlot10, pillSlot11 } = makeCtx(rsDoc);
  await ctx.fillRoleShiftCard(10);
  assert.match(card.innerHTML, /Attacking shift/);
  assert.match(card.innerHTML, /Started at ST in 2 of last 3 starts/);
  assert.match(card.innerHTML, /not used in xP or the planner/);

  await ctx.fillRoleShiftPills(ctx.document);
  assert.match(pillSlot10.innerHTML, /Attacking shift/);
  assert.equal(pillSlot11.innerHTML, '');
});

test('Ineligible player card states the 3-match minimum guardrail plainly', async () => {
  const rsDoc = {
    meta: { guardrails: { min_matches: 3 } },
    players: { 10: { pos: 'MID', eligible: false, alert: null } },
  };
  const { ctx, card } = makeCtx(rsDoc);
  await ctx.fillRoleShiftCard(10);
  assert.match(card.innerHTML, /Below the 3-match minimum/);
  assert.doesNotMatch(card.innerHTML, /Attacking shift/);
});

test('Cheaper similar players lists up to 3 cheaper fit players with the same archetype sorted by xp5', () => {
  const { ctx } = makeCtx({});
  ctx.D.players = [
    { id: 1, name: 'Saka', team: 1, price: 10.1, status: 'a', xp5: 32.0 },
    { id: 2, name: 'Mbeumo', team: 2, price: 7.8, status: 'a', xp5: 27.5 },
    { id: 3, name: 'Neto', team: 3, price: 6.2, status: 'a', xp5: 24.0 },
    { id: 4, name: 'InjuredWing', team: 2, price: 6.5, status: 'i', xp5: 28.0 },
    { id: 5, name: 'Salah', team: 4, price: 13.0, status: 'a', xp5: 35.0 },
    { id: 6, name: 'CreatorGuy', team: 3, price: 6.0, status: 'a', xp5: 26.0 },
  ];
  ctx.P = Object.fromEntries(ctx.D.players.map(p => [p.id, p]));
  ctx.T = { 1: { short: 'ARS' }, 2: { short: 'BRE' }, 3: { short: 'CHE' }, 4: { short: 'LIV' } };
  ctx.MINE = new Set([2]);
  const stDoc = {
    archetypes: {
      1: { eligible: true, id: 'inside_forward', label: 'Inside Forward', group: 'AM/W', proof: '0.57 npxG/90' },
      2: { eligible: true, id: 'inside_forward', label: 'Inside Forward', group: 'AM/W', proof: '0.47 npxG/90' },
      3: { eligible: true, id: 'inside_forward', label: 'Inside Forward', group: 'AM/W', proof: '0.35 npxG/90' },
      4: { eligible: true, id: 'inside_forward', label: 'Inside Forward', group: 'AM/W', proof: '0.40 npxG/90' },
      5: { eligible: true, id: 'inside_forward', label: 'Inside Forward', group: 'AM/W', proof: '0.62 npxG/90' },
      6: { eligible: true, id: 'creator_10', label: 'Creator / #10', group: 'AM/W', proof: '0.35 xA/90' },
    },
  };
  const html = ctx.similarCheaper(stDoc, 1);
  assert.match(html, /Cheaper Inside Forward options/);
  assert.match(html, /Mbeumo/);
  assert.match(html, /Neto/);
  assert.ok(html.indexOf('Mbeumo') < html.indexOf('Neto'));
  assert.match(html, /Yours/);
  assert.match(html, /data-try="3"/);
  assert.doesNotMatch(html, /InjuredWing/);
  assert.doesNotMatch(html, /Salah/);
  assert.doesNotMatch(html, /CreatorGuy/);
});

