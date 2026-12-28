// FL-358: the Chips page's cup-weekend forecast panel.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const source = readFileSync(new URL('../site/js/views/chips.js', import.meta.url), 'utf8');
const weekend = { key: 'league_cup_final', name: 'League Cup final', date: '2027-03-21', gw: 30, clubs: {}, other: 0,
  matches: [{ id: 1, h: 1, a: 2, p: 0.849 }, { id: 2, h: 3, a: 4, p: 0.03 }] };
function panel(cup_blanks, g = 17) {
  const D = { cup_blanks, teams: { 1: { name: 'Man City' }, 2: { name: 'Man Utd' }, 3: { name: 'Spurs' }, 4: { name: 'Hull' } }, squad: [{ id: 9 }] };
  const ctx = vm.createContext({ D, P: { 9: { name: 'Haaland', team: 1 } }, esc: String, ukTime: s => s });
  vm.runInContext(source, ctx);
  return vm.runInContext(`cupBlanks(${g})`, ctx);
}
test('shows the chance, the date and your players; leaves out matches under 5%', () => {
  const html = panel({ ok: true, meta: { missing: [], error: null }, weekends: [weekend] });
  assert.match(html, /GW30 forecast: League Cup final, 21 March/);
  assert.match(html, /Man City v Man Utd.*Your players: Haaland.*85%/s);
  assert.doesNotMatch(html, /Spurs|undefined|NaN/);
});
test('only settled matches are called certain', () => {
  const at = p => panel({ ok: true, meta: {}, weekends: [{ ...weekend, matches: [{ id: 1, h: 1, a: 2, p }] }] });
  assert.match(at(1), /Certain/);
  assert.match(at(0.993), /99%/);
});
test('missing, unreadable, failed and left-out data are said', () => {
  assert.match(panel(undefined), /forecast of likely blanks isn't collected yet/);
  assert.match(panel({ ok: false, meta: {}, weekends: [] }), /couldn't be read/);
  const html = panel({ ok: true, meta: { built: 'Monday', missing: ['FA Cup semi-finals: ESPN has no full draw yet'], error: { at: 'x', message: 'y' } }, weekends: [weekend] });
  assert.match(html, /Not in the forecast: FA Cup semi-finals: ESPN has no full draw yet\./);
  assert.match(html, /last update failed, so this is the forecast from Monday/);
});
test('a weekend whose matches FPL has already moved is not shown', () => {
  assert.equal(panel({ ok: true, meta: {}, weekends: [{ ...weekend, matches: [weekend.matches[1]] }] }), '');
});
test('a weekend already past is not shown', () => {
  assert.equal(panel({ ok: true, meta: { missing: [] }, weekends: [weekend] }, 31), '');
});
// FL-390: FPL's own list and the forecast share one panel, and it is always there
function weeks(season_gws, cup_blanks, g = 17) {
  const ctx = vm.createContext({ D: { season_gws, cup_blanks, squad: [], teams: { 1: { name: 'Man City' }, 2: { name: 'Man Utd' } } }, P: {}, esc: String, ukTime: s => s });
  vm.runInContext(source, ctx);
  return vm.runInContext(`blankWeeks(${g})`, ctx);
}
test('blanks and doubles in the fixture list come first, then the forecast', () => {
  const html = weeks([{ gw: 16, doubles: ['OLD'], blanks: [] }, { gw: 29, doubles: ['MCI'], blanks: [] }, { gw: 31, doubles: [], blanks: ['ARS', 'CHE'] }],
    { ok: true, meta: {}, weekends: [{ ...weekend, matches: [weekend.matches[0]] }] });
  assert.match(html, /In FPL's fixture list: GW29 double: MCI; GW31 blank: ARS, CHE\.[\s\S]*GW30 forecast: League Cup final/);
  assert.doesNotMatch(html, /OLD|None in/);   // a double already played isn't news
});
test('none scheduled and no forecast weekend left: said in one line', () => {
  const html = weeks([{ gw: 18, doubles: [], blanks: [] }], { ok: true, meta: {}, weekends: [] });
  assert.match(html, /None in FPL's fixture list yet/);
  assert.doesNotMatch(html, /forecast|undefined/);
});
