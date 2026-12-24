// FL-356: the number on Current GW's cards (points, bonus, defensive contributions).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

function setup(row = {}, saved = null, pos = 'DEF') {
  const r = { id: 1, team: 1, pos: 2, bps: 30, bonus: 0, prov: 0, dc: 11, dc_pts: 2, ...row };
  const ctx = vm.createContext({ store: { get: k => (k === 'fpl.livenum' ? saved : null), set() {} }, S: {}, D: { live: { rows: [r] }, meta: {} },
    P: { 1: { name: 'One', pos, team: 1, status: 'a' } }, T: { 1: { name: 'Club' } }, esc: String });
  vm.runInContext(readFileSync(new URL('../site/js/components/pitch.js', import.meta.url), 'utf8'), ctx);
  ctx.x = { r, st: { key: 'done', label: 'Finished' }, played: true, pts: 12, mult: 2, counts: true, role: 'cap', note: '' };
  return { ctx, run: e => vm.runInContext(e, ctx) };
}
test('points is the default and keeps the armband', () => {
  const o = setup().run('liveItem(x)');
  assert.equal(o.big, '12'); assert.equal(o.c.x2, 'C ×2');
});
test('defensive contributions show the count and the points earned, before the armband', () => {
  const o = setup({}, 'dc').run('liveItem(x)');
  assert.equal(o.big, '11'); assert.equal(o.c.sub, '+2 pts'); assert.equal(o.c.x2, undefined);
  assert.match(o.label, /11 defensive contributions, 2 points from them/);
});
test('provisional bonus says so', () => {
  const o = setup({ prov: 3 }, 'bonus').run('liveItem(x)');
  assert.equal(o.big, '3'); assert.match(o.c.sub, /provisional/);
});
test('no figure is a dash, never 0', () => {
  const f = setup({}, 'dc'); f.run('D.live.rows.push({ id: 2, dc: 4 }); x.r.dc = null');
  assert.equal(f.run('liveItem(x).big'), '–');
  assert.equal(setup({}, 'dc', 'GKP').run('liveItem(x).big'), '–');
  const g = setup({}, 'bonus'); g.run("x.played = false; x.st = { key: 'toplay', label: 'To play' }");
  assert.equal(g.run('liveItem(x).big'), '–');
});
test('data built before the field existed: DefCon is not offered and a saved choice falls back to points', () => {
  const f = setup({ dc: undefined }, 'dc');
  assert.equal(f.run('liveNum()'), 'pts'); assert.doesNotMatch(f.run('liveNumToggle()'), /DefCon/);
});
