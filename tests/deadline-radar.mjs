// FL-274: Home Deadline Radar (Role shifts & next-GW Style edges for squad + watchlist).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const src = readFileSync(new URL('../site/js/components/styles.js', import.meta.url), 'utf8');

function makeCtx({ rsDoc, stDoc, sq = '1,2', wl = '3', hasPrice = '0' }) {
  const el = { id: 'homeRadarTact', dataset: { gw: '12', sq, wl, hasPrice }, innerHTML: '' };
  const ctx = vm.createContext({
    D: { meta: { built: '2026-11-26T12:00:00Z' } },
    P: {
      1: { id: 1, name: 'Neto', pos: 'MID' },
      2: { id: 2, name: 'Saka', pos: 'MID' },
      3: { id: 3, name: 'Mbeumo', pos: 'MID' },
      99: { id: 99, name: 'OtherGuy', pos: 'FWD' },
    },
    T: { 5: { short: 'LEI' } },
    esc: s => String(s ?? ''),
    fetch: async url => {
      if (String(url).includes('role-shifts.json')) {
        return rsDoc ? { ok: true, json: async () => rsDoc } : { ok: false };
      }
      return stDoc ? { ok: true, json: async () => stDoc } : { ok: false };
    },
    document: {
      getElementById: id => (id === 'homeRadarTact' ? el : null),
      querySelectorAll: () => [],
    },
  });
  vm.runInContext(src, ctx);
  return { ctx, el };
}

test('Deadline Radar surfaces squad/watchlist Role shifts and GW Style edges and ignores untracked players', async () => {
  const rsDoc = {
    players: {
      1: { eligible: true, alert: { dir: 'up', label: 'Attacking shift', reasons: [{ text: 'Started at ST' }] } },
      99: { eligible: true, alert: { dir: 'up', label: 'Should ignore', reasons: [{ text: 'Untracked' }] } },
    },
  };
  const stDoc = {
    teams: { 5: { leak: { rank: { box_central: 2 } } } },
    fixtures: {
      3: [{ gw: 12, opp: 5, facts: [{ ch: 'box_central', dir: 'weak', share: 0.5, prior: 0.3, opp_rank: 2 }] }],
      99: [{ gw: 12, opp: 5, facts: [{ ch: 'box_central', dir: 'weak', share: 0.5, prior: 0.3, opp_rank: 2 }] }],
    },
  };
  const { ctx, el } = makeCtx({ rsDoc, stDoc });
  await ctx.fillDeadlineRadar();
  assert.match(el.innerHTML, /Neto/);
  assert.match(el.innerHTML, /Attacking shift/);
  assert.match(el.innerHTML, /Mbeumo/);
  assert.match(el.innerHTML, /Watchlist/);
  assert.match(el.innerHTML, /Central box/);
  assert.doesNotMatch(el.innerHTML, /OtherGuy/);
});

test('Deadline Radar shows All quiet when no alerts exist', async () => {
  const { ctx, el } = makeCtx({ rsDoc: { players: {} }, stDoc: { teams: {}, fixtures: {} } });
  await ctx.fillDeadlineRadar();
  assert.match(el.innerHTML, /All quiet/);
});

test('Deadline Radar explicitly reports failed loads instead of pretending all quiet', async () => {
  const { ctx, el } = makeCtx({ rsDoc: null, stDoc: null });
  await ctx.fillDeadlineRadar();
  assert.match(el.innerHTML, /Role-shift data didn't load\./);
  assert.match(el.innerHTML, /Style match-up data didn't load\./);
  assert.doesNotMatch(el.innerHTML, /All quiet/);
});
