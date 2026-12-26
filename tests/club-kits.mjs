// FL-353: our own club shirts. Every club FPL lists has its pictures, shirts are asked for by club code and position, and
// the captain on Home is seen from behind with his name and number, or from the front when his number isn't known.
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const read = f => readFileSync(new URL(`../site/js/${f}`, import.meta.url), "utf8");
const src = read("components/pitch.js");
const ctx = vm.createContext({ esc: s => String(s).replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`) });
vm.runInContext(src.slice(src.indexOf("const kitId"), src.indexOf("const PHOTO_BASE")) + ";Object.assign(globalThis, { shirtURL, shirtSet });globalThis.ink = [...KIT_DARK, ...Object.keys(KIT_INK)];", ctx);
const kits = new URL("../site/kits/", import.meta.url), has = f => existsSync(new URL(f, kits));
const codes = Object.values(JSON.parse(`{${readFileSync(new URL("../tools/kits/kits.py", import.meta.url), "utf8")
  .match(/CODE = dict\(([\s\S]*?)\)/)[1].replace(/(\w+)=(\d+)/g, '"$1":$2')}}`));
const saka = { name: "Saka", tcode: 3, pos: "MID", num: 7 }, raya = { name: "Raya", tcode: 3, pos: "GKP", num: 1 };

test("all 20 clubs have a shirt, a goalkeeper's shirt and both backs, in every size the page asks for", () => {
  assert.equal(new Set(codes).size, 20);
  for (const c of codes) for (const pos of ["MID", "GKP"]) {
    const p = { ...saka, tcode: c, pos };
    const files = [ctx.shirtURL(p), ctx.shirtSet(p), ctx.shirtBack(p, "x", 1)].join(" ").match(/kits\/[\w-]+\.webp/g);
    assert.ok(files.length >= 6);
    for (const f of files) assert.ok(has(f.slice(5)), `missing site/${f}`);
  }
});
test("lettering colours are only set for shirts that exist", () => {
  for (const id of ctx.ink) assert.ok(has(`back_${id}-220.webp`), `no shirt ${id}`);
});
test("a goalkeeper gets the goalkeeper's shirt", () => {
  assert.equal(ctx.shirtURL(saka), "kits/shirt_3-110.webp");
  assert.equal(ctx.shirtURL(raya), "kits/shirt_3_1-110.webp");
});
test("the back shows his name in capitals and his number, and the whole shirt goes if its picture fails", () => {
  const b = ctx.shirtBack({ ...saka, name: "Groß" }, "hb-kit", 140);
  assert.match(b, />GROSS<\/text>/);
  assert.match(b, />7<\/text>/);
  assert.match(b, /onerror="this\.parentElement\.remove\(\)"/);
  assert.match(b, /aria-hidden="true"/);
});
test("a long name is set smaller, so it stays between the sleeves", () => {
  const size = name => +ctx.shirtBack({ ...saka, name }, "x", 1).match(/font-size:(\d+)px/)[1];
  assert.equal(size("Saka"), size("Wirtz"));
  assert.ok(size("Calvert-Lewin") < size("Wirtz"));
});
test("no number known: no back, and Home falls back to the front", () => {
  assert.equal(ctx.shirtBack({ ...saka, num: null }, "x", 1), "");
  assert.equal(ctx.shirtBack({ ...saka, num: undefined }, "x", 1), "");
  assert.match(read("views/home.js"), /shirtBack\(cp, "hb-kit", 140\) \|\| kit\(cp, "hb-kit", 140\)/);
});
test("no page asks FPL for its shirt pictures any more", () => {
  for (const f of ["components/pitch.js", "views/home.js", "views/review.js", "views/xptable.js"]) assert.doesNotMatch(read(f), /img\/shirts/);
});
