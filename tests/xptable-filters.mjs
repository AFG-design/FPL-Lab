// FL-348: on phones the xP table folds its filters behind one button. A filter that is on while folded must still show.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const js = readFileSync(new URL("../site/js/views/xptable.js", import.meta.url), "utf8");
const css = readFileSync(new URL("../site/styles/views.css", import.meta.url), "utf8");

test("the Filters button counts every folded filter and not the search box, which is never folded", () => {
  assert.match(js, /const nFold = active - \(S\.q \? 1 : 0\);/);
  assert.match(js, /data-xfilt="1" aria-expanded="\$\{fOpen\}">[^\n]*Filters\$\{nFold \? ` \(\$\{nFold\}\)` : ""\}/);
});

test("only position, show, team and price fold; search, the period and Clear filters stay in view", () => {
  assert.equal((js.match(/class="(seg )?xp-f"/g) || []).length, 4);
  assert.doesNotMatch(js.match(/<input type="search" id="q"[^>]*>/)[0], /xp-f/);
  assert.doesNotMatch(js.match(/<button class="btn ghost sm" data-xclear[^\n]*/)[0], /xp-f/);
});

test("the fold is phones only: the rule that hides filters sits inside the 560px block", () => {
  const at = css.indexOf(".xptable:not(.xf-open) .xp-f { display: none; }");
  assert.ok(at > 0);
  assert.match(css.slice(css.lastIndexOf("@media", at), at), /^@media \(max-width: 560px\)/);
});
