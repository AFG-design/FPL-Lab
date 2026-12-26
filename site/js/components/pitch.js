// PlayerCard and PitchView: one lineup component for Home (Next deadline, Current GW) and the Planner.
// Two styles share the same items (data, numbers, labels) and actions; each has its own markup and CSS:
//   Cards  a see-through tile like FPL's own pitch: the shirt (role/flag/IN badges in the corners), a white name bar, then the number
//          with its unit and this gameweek's fixtures or match state, then a footer for what that screen adds
//          (the next-3 run and Sell/Buy price in the Planner, auto-sub notes in Current GW)
//   Kits   a kit above a small dark nameplate, so more of the pitch shows (markup unchanged from before)
// The style is a display preference (S.lineup, localStorage "fpl.lineup"): Cards when nothing is saved or storage is
// unavailable. Switching re-draws the same lineup, so the squad, captain, bench order, gameweek and plan don't change.
// Form and longer fixture runs live in the player panel (tap a player), not on the card.
// Fixtures are FPL's difficulty chips (number printed, capitals = home), one per match: a double gameweek shows two, a
// blank shows "No match". The Planner adds a three-week run (o.run) and, in Your plan, each player's price (o.price:
// your real selling price for players you own, the buying price for planned signings). The captain's projected
// number shows "×2" beside it; Current GW's actual points already include the armband and are never marked again.
// Missing or ambiguous data: no difficulty from FPL -> the chip says 3 (fdrChip's default, as everywhere else); an id
// missing from the data isn't drawn; projections resting on assumptions keep their dotted "assumed" mark (Cards also
// say "Assumed" in words). A footer line is only drawn when its data exists: no run past the last gameweek in the data,
// no price without o.price, no note when nothing applies. Nothing is filled in.
// A player outside the projections (FPL School's D.school.others) is drawn only when the item says who he is
// (o.np: { name, pos, team }): a plain card with no shirt and no number, saying "No projection", not tappable (the player
// panel needs the projections). Every other screen passes ids from P and never sets o.np, so nothing changes there.
S.lineup = store.get("fpl.lineup") === "kits" ? "kits" : "cards";
function lineupToggle() {
  return `<div class="seg lu-toggle" role="group" aria-label="Lineup style">${[["cards", "Cards"], ["kits", "Kits"]].map(([k, l]) =>
    `<button type="button" data-lineup="${k}" aria-pressed="${S.lineup === k}">${l}</button>`).join("")}</div>`;
}
// the gameweek's fixtures as short text, every fixture of a double gameweek included
function fxShort(p, g) {
  const fx = fxFor(p.team, g);
  if (!fx.length) return { txt: "No match", lbl: `no match in GW${g}` };
  return { txt: fx.map(x => `${T[x.opp].short}${fx.length > 1 ? "" : " "}(${x.home ? "H" : "A"})`).join("+"),
    lbl: `${fx.length > 1 ? `${fx.length} matches in GW${g}: ` : ""}${fx.map(x => `${T[x.opp].name} ${x.home ? "at home" : "away"}`).join(" and ")}` };
}
// one card. o: { id, big (the number, HTML), bigCls, sub (text under the name) or subHtml, ex (an extra line, HTML),
// role ("cap" | "vice" | "capvice"), act (data attribute, default "p"), sel, fresh, cls, label, bench (its bench slot) }
// the card's outer tag: a button that opens the player panel, or a plain box for a player with no projection
const luTag = (o, p, cls) => p.np
  ? `<span class="${cls} lu-np" role="group" style="--club:${clubCol(p)}" aria-label="${esc(o.label)}">`
  : `<button type="button" class="${cls}" data-${o.act || "p"}="${o.id}" style="--club:${clubCol(p)}" aria-label="${esc(o.label)}">`;
const luShirt = p => p.np ? "" : `<img class="shirt" src="${shirtURL(p)}" srcset="${shirtSet(p)}" sizes="90px" alt="" loading="lazy" onerror="this.remove()">`;
function luCard(o) {
  const p = P[o.id] || (o.np ? { ...o.np, status: "a", np: true } : null); if (!p) return "";
  const end = p.np ? "</span>" : "</button>";
  if (S.lineup !== "kits") return luCardC(o, p, end);
  const role = o.role === "cap" || o.role === "capvice" ? '<span class="lu-role" aria-hidden="true">C</span>' : o.role === "vice" ? '<span class="lu-role v" aria-hidden="true">V</span>' : "";
  // long names get a slightly smaller face where cards are narrow, instead of breaking mid-word
  const cls = ["pc", "lu-pc", o.sel ? "sel" : "", o.fresh ? "newin" : "", p.name.length >= 10 ? "lu-long" : "", o.cls || ""].join(" ").trim();
  return `${luTag(o, p, cls)}
    <span class="lu-box">${o.bench ? `<span class="lu-slot" aria-hidden="true">${o.bench}</span>` : ""}
    <span class="lu-kit">${flag(p)}${luShirt(p)}${role}</span>
    <span class="lu-txt"><span class="nm">${esc(p.name)}${o.fresh ? '<span class="lu-in" aria-hidden="true">IN</span>' : ""}</span>
      <span class="lu-line"><span class="xp${o.bigCls ? " " + o.bigCls : ""}">${o.big}</span><span class="lu-sub">${o.subHtml ?? esc(o.sub)}</span></span>${o.ex ? `<span class="lu-ex">${o.ex}</span>` : ""}</span></span>${end}`;
}
// Cards: the same item as three stacked parts. o.c holds what only this layout shows in words:
// { big (number without the inline ×2), unit ("xP" | "pts"), x2 (multiplier beside the number), asm, sub, foot: [HTML] }
function luCardC(o, p, end) {
  const c = o.c || {};
  const role = o.role === "cap" || o.role === "capvice" ? '<span class="lu-role" aria-hidden="true">C</span>' : o.role === "vice" ? '<span class="lu-role v" aria-hidden="true">V</span>' : "";
  const inB = o.fresh ? '<span class="lu-in" aria-hidden="true">IN</span>' : "";
  // badges beside the shirt, never on it: bench slot (or IN on the pitch) on the left; role, availability and a bench IN
  // on the right. Narrow cards put them over the shirt's outer edge (CSS)
  const left = o.bench ? `<span class="lu-slot" aria-hidden="true">${o.bench}</span>` : inB;
  const right = `${role}${flag(p)}${o.bench ? inB : ""}`;
  const len = p.name.length, size = len >= 13 ? "lu-xlong" : len >= 10 ? "lu-long" : "";
  const big = c.big ?? o.big;
  const cls = ["pc", "lu-pc", "luc", o.sel ? "sel" : "", o.fresh ? "newin" : "", size, o.cls || ""].join(" ").replace(/\s+/g, " ").trim();
  return `${luTag(o, p, cls)}
    <span class="lu-box">
    <span class="lu-id">${left ? `<span class="lu-bdg l">${left}</span>` : ""}${right ? `<span class="lu-bdg r">${right}</span>` : ""}<span class="lu-kit">${luShirt(p)}</span>
      <span class="nm">${esc(p.name)}</span></span>
    <span class="lu-pts"><span class="xp${o.bigCls ? " " + o.bigCls : ""}">${big}</span>${c.unit && big !== "–" ? `<span class="lu-unit">${c.unit}</span>` : ""}${c.x2 ? `<span class="lu-mult">${c.x2}</span>` : ""}</span>
    ${c.asm ? '<span class="lu-asm">Assumed</span>' : ""}${o.subHtml || c.sub !== "" ? `<span class="lu-sub">${o.subHtml ?? esc(c.sub ?? o.sub)}</span>` : ""}
    ${c.foot?.length ? `<span class="lu-foot">${c.foot.map(f => `<span class="lu-fl">${f}</span>`).join("")}</span>` : ""}</span>${end}`;
}
// bench slots in FPL's order: the keeper, then outfield subs 1, 2, 3 (an item's own o.np.pos when he isn't in P)
const luPos = x => P[x.id]?.pos ?? x.np?.pos;
const benchSlots = items => { let n = 0; return items.map(x => luPos(x) === "GKP" ? "GK" : String(++n)); };
// keyFold: the key sits behind a "Key" toggle (Home and the Planner's plan, where you know it); elsewhere it shows in full
function luPitch(xi, bench, { key = "", note = "", label = "Starting XI", keyFold = false } = {}) {
  const lines = ["GKP", "DEF", "MID", "FWD"].map(pos => xi.filter(x => luPos(x) === pos));
  const rows = lines.map(l => `<div class="row">${l.map(luCard).join("")}</div>`).join("");
  const slots = benchSlots(bench);
  // the busiest row decides when the whole lineup switches to the stacked card layout, so one lineup never mixes them
  const most = Math.min(5, Math.max(3, ...lines.map(l => l.length)));
  return `<div class="pitchwrap lu lu-${S.lineup} lu-r${most}"><div class="pitch" role="group" aria-label="${label}">${rows}</div>
    <div class="bench lu-bench" role="group" aria-label="Bench, in substitution order"><span class="lbl">Bench</span>${bench.map((x, k) => luCard({ ...x, bench: slots[k], cls: (x.cls || "") + " lu-bn" })).join("")}</div>
    ${note ? `<p class="bench-note">${note}</p>` : ""}${keyFold ? `<details class="pitch-keyfold"><summary>Key</summary><div class="pitch-key">${key}</div></details>` : `<div class="pitch-key">${key}</div>`}</div>`;
}

/* ---------- projected points (Next deadline, Planner) ---------- */
// this gameweek's fixtures as difficulty chips: one per match, "No match" for a blank
function fxChipsGw(p, g) {
  const fx = fxFor(p.team, g);
  return fx.length ? fx.map(x => fdrChip(x, { gw: g, size: "xs" })).join("") : '<span class="fdr blank xs">No match</span>';
}
// the following n gameweeks as small dots coloured by difficulty: split for a double, hollow for a blank
function runDots(p, g, n) {
  const gws = GWS.filter(x => x > g).slice(0, n);
  if (!gws.length) return { html: "", lbl: "" };
  const dot = gw => {
    const fx = fxFor(p.team, gw);
    if (!fx.length) return '<i class="lu-dot blank"></i>';
    return `<i class="lu-dot${fx.length > 1 ? " dbl" : ""}">${fx.map(x => `<b class="d${Math.min(5, Math.max(1, x.fdr || 3))}"></b>`).join("")}</i>`;
  };
  const lbl = gws.map(gw => { const fx = fxFor(p.team, gw); return fx.length ? fx.map(x => `${T[x.opp].short} ${x.home ? "home" : "away"} (${Math.min(5, Math.max(1, x.fdr || 3))})`).join(" and ") : "no match"; }).join(", ");
  return { html: `<span class="lu-run" aria-hidden="true" title="Next ${gws.length}: ${esc(lbl)}">${gws.map(dot).join("")}</span>`, lbl: `next ${gws.length}: ${lbl}`, n: gws.length };
}
function projItem(id, g, o) {
  const p = P[id]; if (!p) return null;
  const role = o.cap === id ? "cap" : o.vice === id ? "vice" : "";
  const fx = fxShort(p, g), fresh = !!o.fresh?.has(id), asm = isAsm(id, g), x = xpg(id, g);
  const run = o.run ? runDots(p, g, o.run) : null;
  const owned = D.squad.some(s => s.id === id);
  const price = o.price ? (owned ? { txt: `sells ${money(sellPrice(id))}`, lbl: `selling price ${money(sellPrice(id))}` } : { txt: money(p.price), lbl: `costs ${money(p.price)}` }) : null;
  const ex = run || price ? `${run ? run.html : ""}${price ? `<span class="lu-price">${price.txt}</span>` : ""}` : "";
  const label = `${p.name}, ${T[p.team].name}, ${f1(x)} projected points in GW${g}${role === "cap" ? `, captain: ${f1(2 * x)} with the armband` : role === "vice" ? ", vice-captain" : ""}${asm ? " (assumed, no official data)" : ""}, ${fx.lbl}${run?.lbl ? `, ${run.lbl}` : ""}${price ? `, ${price.lbl}` : ""}${fresh ? ", new signing in your plan" : ""}${p.status !== "a" ? `, ${p.news || "flagged"}${p.chance != null ? `, ${fplChance(p.chance)} chance of playing` : ", no chance given"}` : ""}. Opens player details`;
  // Cards footer: the run with its words, and the price saying which one it is (your selling price, never market value)
  const foot = [];
  if (run?.html) foot.push(`<span class="lu-fk">Next ${run.n}</span>${run.html}`);
  if (price) foot.push(owned ? `<span class="lu-price sell">Sell ${money(sellPrice(id))}</span>` : `<span class="lu-price buy">Buy ${money(p.price)}</span>`);
  return { id, big: `${f1(x)}${role === "cap" ? '<small class="lu-x">×2</small>' : ""}`, bigCls: asm ? "asm" : "", subHtml: fxChipsGw(p, g), ex, role, act: o.act, sel: o.sel === id, fresh, label,
    c: { big: f1(x), unit: "xP", x2: role === "cap" ? "×2" : "", asm, foot } };
}
function pitch(xi, bench, g, o = {}) {
  const it = id => projItem(id, g, o);
  return luPitch(xi.map(it).filter(Boolean), bench.map(it).filter(Boolean), {
    keyFold: !!o.keyFold,
    key: `<span>Big number: projected points for GW${g}; the captain's ×2 is marked, not added</span>${S.lineup !== "kits" ? "<span>Assumed: no official return date or chance, so the projection rests on our defaults</span>" : ""}<span>C captain · V vice · % chance of playing · IN new signing</span>${o.run ? `<span>Dots: the next ${o.run} gameweeks' difficulty (split = double, hollow = blank)</span>` : ""}${o.price ? "<span>Price: your selling price for players you own, the buying price for signings</span>" : ""}${fdrKey()}`,
  });
}

// Our own club shirts (FL-353), drawn by tools/kits and named by FPL's club code; _1 is the goalkeeper's. A club with no
// drawing (a promoted club before its kit is made) shows no shirt, and Data health says which (validate.py check_kits).
const kitId = p => `${p.tcode}${p.pos === "GKP" ? "_1" : ""}`;
const shirtURL = p => `kits/shirt_${kitId(p)}-110.webp`;
const shirtSet = p => [110, 220, 440].map(w => `kits/shirt_${kitId(p)}-${w}.webp ${w}w`).join(", ");
// The back of the shirt with his name and number, for the captain on Home. The picture is blank; the lettering is drawn on
// it here, dark on the light shirts below, in the club's own colour for Villa and Chelsea, white on the rest. No shirt
// number for him in ESPN's squad list (shirt_numbers.py): "", and the caller shows the front instead.
const KIT_DARK = new Set(["2", "6", "31", "43", "54", "88", "2_1", "3_1", "4_1", "7_1", "11_1", "31_1", "40_1", "56_1", "94_1"]);
const KIT_INK = { 7: "#a9cdf0", 8: "#e9e050" };
function shirtBack(p, cls, w) {
  if (!p.num) return "";
  const id = kitId(p), nm = p.name.toUpperCase(), gk = p.pos === "GKP";
  const [ny, ns, y, s, width] = gk ? [150, 38, 330, 178, 150] : [136, 68, 348, 279, 222];   // the keeper's shirt is drawn smaller, to fit its sleeves
  // the sizes are styles because the site's own rule for text in drawings (components.css) would override attributes
  return `<span class="${cls} back"><img src="kits/back_${id}-220.webp" srcset="kits/back_${id}-220.webp 220w, kits/back_${id}-440.webp 440w" sizes="${w}px" alt="" onerror="this.parentElement.remove()"><svg viewBox="0 0 440 580" aria-hidden="true" fill="${KIT_INK[id] || (KIT_DARK.has(id) ? "#161828" : "#f8f8f6")}">
    <text x="220" y="${ny}" style="font-size:${Math.min(ns, Math.round(width / (nm.length * 0.45)))}px">${esc(nm)}</text><text x="220" y="${y}" style="font-size:${s}px">${p.num}</text></svg></span>`;
}
const PHOTO_BASE = "https://resources.premierleague.com/premierleague25/photos/players/110x140";
const photoURL = p => `${PHOTO_BASE}/${p.tmp ? "placeholder" : p.code}.png`;

/* ---------- actual points (Current GW) ---------- */
// x: { r (live row), st (match state), played, pts (what counts, armband applied), mult, counts, role, note }.
// The number already includes the armband (FPL's convention for actual points), so it is never doubled again; the
// card says "C ×2" and the key says so too. "–" for a player whose matches haven't started.
// The number can be switched (FL-356, S.liveNum, localStorage "fpl.livenum"): points, bonus, or defensive contributions.
// Bonus and defensive contributions are the player's own, before the armband, and the card says what they are. Missing:
// a player yet to play, or with no figure in FPL's feed, shows "–"; when nobody has defensive figures (data built before
// FL-356) that choice isn't offered and a saved one falls back to points.
S.liveNum = store.get("fpl.livenum") || "pts";
const liveNums = () => [["pts", "Points"], ["bonus", "Bonus"], ...((D.live?.rows || []).some(r => r.dc != null) ? [["dc", "DefCon"]] : [])];
const liveNum = () => liveNums().some(([k]) => k === S.liveNum) ? S.liveNum : "pts";
function liveNumToggle() {
  const now = liveNum();
  return `<div class="seg lu-toggle" role="group" aria-label="Number on the cards">${liveNums().map(([k, l]) =>
    `<button type="button" data-livenum="${k}" aria-pressed="${now === k}">${l}</button>`).join("")}</div>`;
}
const LIVE_KEY = {
  bonus: "Big number: his own bonus points, before the armband. Under it: his score in the bonus points system (BPS)",
  dc: "Big number: his own defensive contributions this gameweek. Under it: the points they earned, before the armband. Keepers can't earn them",
};
function liveStat(x, p) {
  const r = x.r, off = x.st.key === "toplay" && !x.played;
  if (liveNum() === "bonus") {
    const v = r.bonus || r.prov || 0;
    return { big: off ? "–" : String(v), unit: "bonus", sub: off ? x.st.label : `${r.bps} BPS${!r.bonus && r.prov ? ", provisional" : ""}`, hot: !off && v > 0,
      say: off ? "" : `, ${v} bonus point${v === 1 ? "" : "s"}${!r.bonus && r.prov ? " (provisional)" : ""}, ${r.bps} in the bonus points system` };
  }
  const none = off || r.dc == null || p.pos === "GKP";
  return { big: none ? "–" : String(r.dc), unit: "DefCon", sub: off ? x.st.label : none ? (p.pos === "GKP" ? "Keeper" : "No data") : r.dc_pts ? `+${r.dc_pts} pts` : "No points", hot: !none && r.dc_pts > 0,
    say: none ? "" : `, ${r.dc} defensive contributions, ${r.dc_pts || 0} points from them` };
}
function liveItem(x) {
  const p = P[x.r.id]; if (!p) return null;
  const big = x.st.key === "toplay" && !x.played ? "–" : String(x.pts);
  const word = x.st.key === "done" ? "" : x.st.label;   // a finished match needs no word for it
  const sub = x.note || [word, x.mult > 1 ? `C ×${x.mult}` : ""].filter(Boolean).join(" · ");
  const role = x.role === "capvice" ? "capvice" : x.role;
  const label = `${p.name}, ${T[p.team].name}, ${x.st.label}${big === "–" ? "" : `, ${x.pts} actual point${x.pts === 1 ? "" : "s"}${x.mult > 1 ? ` including the ×${x.mult} armband` : ""}`}${x.counts === false ? ", not counted (bench)" : ""}${x.note ? ", " + x.note : ""}${role === "cap" ? ", captain" : role === "capvice" ? ", vice-captain wearing the armband" : role === "vice" ? ", vice-captain" : ""}${p.status !== "a" ? `, ${p.news || "flagged"}` : ""}. Opens player details`;
  // Cards (FL-351): the match state, only when it adds something (a finished match needs no word for it). A bench player who doesn't count says so in words, or that he didn't play. "C ×2" beside the number marks the
  // armband (the key says it's included). The screen-reader label always gives the state in full.
  const state = x.counts === false && !x.note && x.st.key !== "dnp" ? "Not counted" : x.st.key === "done" ? "" : x.st.label;
  const foot = [];
  if (x.note) foot.push(esc(x.note));
  if (liveNum() !== "pts") {
    const m = liveStat(x, p), say = label.replace(/\. Opens player details$/, `${m.say}. Opens player details`);
    return { id: x.r.id, big: m.big, sub: m.sub, role, label: say, cls: `lvc${m.hot ? " haul" : ""}`, c: { unit: m.unit, sub: m.sub, foot } };
  }
  return { id: x.r.id, big, sub, role, label, cls: `lvc lvc-${x.st.key}${x.counts === false ? " lvc-nocount" : x.pts >= 10 && big !== "–" ? " haul" : ""}`,
    c: { unit: big === "1" ? "pt" : "pts", x2: x.mult > 1 ? `C ×${x.mult}` : "", sub: state, foot } };
}
function livePitch(xi, bench, benchNote, key) {
  return luPitch(xi.map(liveItem).filter(Boolean), bench.map(liveItem).filter(Boolean), { key, keyFold: true, note: benchNote, label: "Starting XI as submitted" });
}
