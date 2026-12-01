// This week default tab: Current GW opens automatically while a gameweek is live (even if the user
// viewed Next deadline before the deadline), and switches back to Next deadline once the GW finishes.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

function loadHome(meta, initialStorage = {}) {
  const local = new Map(Object.entries(initialStorage));
  const ctx = vm.createContext({
    location: { hash: "" },
    localStorage: {
      getItem: k => (local.has(k) ? local.get(k) : null),
      setItem: (k, v) => local.set(k, v),
      removeItem: k => local.delete(k),
    },
    document: { querySelectorAll: () => [], querySelector: () => null },
  });
  for (const file of ["core/state", "views/home"]) {
    vm.runInContext(readFileSync(new URL("../site/js/" + file + ".js", import.meta.url), "utf8"), ctx);
  }
  vm.runInContext(`D = { meta: ${JSON.stringify(meta)} }; const seasonOver = () => !!D.meta.season_over;`, ctx);
  return { run: expr => vm.runInContext(expr, ctx), local };
}

test("opens Current GW by default when a live gameweek starts, even if Next deadline was saved pre-deadline", () => {
  const { run, local } = loadHome(
    { cur_gw: 13, next_gw: 14, cur_finished: false, season_over: false },
    { "fpl.home": JSON.stringify("next"), "fpl.home.phase": JSON.stringify("plan:13") },
  );
  assert.equal(run("homeView()"), "current");
  assert.equal(local.get("fpl.home"), JSON.stringify("next"), "default switch does not overwrite storage");
});

test("returns to Next deadline once the live gameweek finishes", () => {
  const { run } = loadHome(
    { cur_gw: 13, next_gw: 14, cur_finished: true, season_over: false },
    { "fpl.home": JSON.stringify("current"), "fpl.home.phase": JSON.stringify("live:13") },
  );
  assert.equal(run("homeView()"), "next");
});

test("remembers an explicit tab choice within the same live gameweek phase", () => {
  const { run } = loadHome(
    { cur_gw: 13, next_gw: 14, cur_finished: false, season_over: false },
    { "fpl.home": JSON.stringify("next"), "fpl.home.phase": JSON.stringify("live:13") },
  );
  assert.equal(run("homeView()"), "next");
});

test("respects a direct fpl.home override with no stored phase (used by visual checks)", () => {
  const { run } = loadHome(
    { cur_gw: 13, next_gw: 14, cur_finished: false, season_over: false },
    { "fpl.home": JSON.stringify("next") },
  );
  assert.equal(run("homeView()"), "next");
});
