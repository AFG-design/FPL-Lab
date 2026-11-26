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
