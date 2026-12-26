// Team page charts (FL-378): the match-by-match xG chart, matches still being played, ranks in words, and the style map.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const read = f => readFileSync(new URL(`../site/js/${f}`, import.meta.url), 'utf8');
function ctx() {
  const c = vm.createContext({
    T: { 1: { name: 'Arsenal', short: 'ARS' }, 2: { name: 'Leeds', short: 'LEE' } }, D: { meta: {} }, P: {}, S: {},
    esc: s => String(s ?? '').replace(/"/g, '&quot;'), badge: id => `<img alt="${id}">`,
  });
  vm.runInContext(read('views/team.js'), c);
  vm.runInContext(read('components/styles.js'), c);
  return c;
}
const run = (c, code, arg) => { c.arg = arg; return vm.runInContext(code, c); };
const game = (gw, gf, ga, xgf, xga, more = {}) => ({ gw, opp: 2, home: true, gf, ga, xgf, xga, ...more });

test('a match still being played is left out of the results and said in words', () => {
  const c = ctx(), t = { trend: [game(16, 1, 0, 1.4, 0.7), game(17, 2, 0, 0, 0, { live: true })] };
  assert.deepEqual(run(c, 'teamGames(arg).map(x => x.gw).join()', t), '16');
  assert.match(run(c, 'teamLiveNote(arg)', t), /GW17 v Leeds hasn't finished, so it isn't counted yet/);
  assert.equal(run(c, 'teamLiveNote(arg)', { trend: [game(16, 1, 0, 1, 1)] }), '');
  assert.equal(run(c, 'teamGames(arg).length', {}), 0);
});

test('the xG chart shows the last 10 with their own average, and every match says its figures in words', () => {
  const c = ctx();
  const games = [game(1, 0, 9, 9, 9), ...Array.from({ length: 10 }, (_, i) => game(i + 2, 1, 1, 1, 2))];
  const html = run(c, 'xgMatches(arg)', games);
  assert.equal(html.match(/data-fxtip=/g).length, 10);
  assert.match(html, /xG created <b>1\.00<\/b>.*xG conceded <b>2\.00<\/b>/);   // GW1 is outside the 10, so not in the average
  assert.match(html, /aria-label="xG created[^"]*GW11 Leeds \(home\): drew 1–1, xG 1\.0–2\.0"/);
  assert.match(run(c, 'xgMatches(arg)', []), /No games yet/);
});

test('both directions of the xG chart use one scale', () => {
  const html = run(ctx(), 'xgMatches(arg)', [game(1, 1, 0, 2, 4)]);
  assert.deepEqual([...html.matchAll(/<b style="height:([\d.]+)%"/g)].map(m => +m[1]), [50, 100]);
});

test('ranks count from the nearer end', () => {
  const c = ctx();
  assert.deepEqual([1, 2, 10, 11, 18, 20].map(r => run(c, `rankWord(${r}, 20)`)), ['most', '2nd-most', '10th-most', '10th-fewest', '3rd-fewest', 'fewest']);
});

test('a strip flips a measure where fewer means more, and says when a club has no figure', () => {
  const c = ctx(), rows = [{ id: 1, v: 9 }, { id: 2, v: 15 }];
  assert.match(run(c, "styStrip('Pressing', arg, 1, v => v, { flip: true })", rows), /<b>most<\/b>.*<b style="left:100\.0%">/s);
  assert.match(run(c, "styStrip('Pressing', arg, 1, v => v)", [{ id: 1, v: null }, { id: 2, v: 15 }]), /No data/);
});

test('no two crests overlap on the style map, none leaves the frame, and the chosen club stays on its true spot', () => {
  const c = ctx();
  const pts = Array.from({ length: 20 }, (_, i) => ({ id: i + 1, style: { possession: i < 12 ? 50 + i * 0.1 : 32 + i * 1.5, press: i < 12 ? 12 + (i % 3) * 0.1 : 9 + i * 0.3 } }));
  for (const [W, H] of [[254, 340], [324, 340], [540, 480], [1000, 480]]) {
    const { m } = run(c, `styMapLayout(arg, 5, ${W}, ${H})`, pts);
    m.forEach((a, i) => {
      assert.ok(a.x - a.r >= 0 && a.x + a.r <= W && a.y - a.r >= 0 && a.y + a.r <= H, `${W}px: club ${a.t.id} is outside`);
      m.slice(i + 1).forEach(b => assert.ok(Math.hypot(a.x - b.x, a.y - b.y) >= a.r + b.r, `${W}px: ${a.t.id} and ${b.t.id} overlap`));
      if (a.me) assert.deepEqual([a.x, a.y], [a.x0, a.y0]);
    });
  }
});
