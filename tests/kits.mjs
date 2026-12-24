// FL-353: our own club shirts (site/js/components/kits.js).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const ctx = vm.createContext({ T: { 1: { short: 'ARS' }, 2: { short: 'ZZZ' } }, encodeURIComponent });
vm.runInContext(readFileSync(new URL('../site/js/components/kits.js', import.meta.url), 'utf8'), ctx);
const run = e => vm.runInContext(e, ctx);

test('every shirt has the colours it needs, all valid', () => {
  for (const [club, k] of Object.entries(run('KITS'))) {
    for (const f of ['base', 'trim', 'gk']) assert.match(k[f] || '', /^#[0-9a-f]{6}$/, `${club} ${f}`);
    for (const f of ['sleeves', 'stripes']) if (k[f]) assert.match(k[f], /^#[0-9a-f]{6}$/, `${club} ${f}`);
    assert.notEqual(k.gk, k.base, `${club}: keeper in the outfield colour`);
  }
});
test('a keeper gets his own shirt', () => {
  assert.notEqual(run("shirtURL({team:1,pos:'GKP'})"), run("shirtURL({team:1,pos:'MID'})"));
});
test('a club with no shirt drawn gets the grey "?" one, and only then', () => {
  assert.match(run("kitSVG('ZZZ')"), />\?</);
  assert.match(run("kitSVG(undefined)"), />\?</);
  assert.doesNotMatch(run("kitSVG('ARS')"), />\?</);
});
test('nothing loads from outside the site', () => {
  assert.match(run("shirtURL({team:2,pos:'DEF'})"), /^data:image\/svg\+xml,/);
  assert.doesNotMatch(run("kitSVG('ARS')").replace('http://www.w3.org/2000/svg', ''), /https?:/);
});
test('no page still loads the official shirts', () => {
  for (const f of ['js/components/pitch.js', 'js/views/home.js', 'js/views/review.js', 'js/views/xptable.js', 'sw.js'])
    assert.doesNotMatch(readFileSync(new URL(`../site/${f}`, import.meta.url), 'utf8'), /\/shirts\/|shirtSet/, f);
});
