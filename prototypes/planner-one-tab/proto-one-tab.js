// PROTOTYPE, throwaway: the Planner's Build tab folded into My team. Loaded after the real scripts; overrides a few
// of their functions. The question: does one tab that changes while you edit feel clearer than My team + Build?
//   Nothing changed yet   My team as it is today.
//   Player tapped         his actions (Take out first), then his replacements, his sale already counted in the money.
//   Squad changed         a draft: X on every player, gaps to fill, bank/transfers/hit, one main button (Fill, then Save).
// The draft is the real Build draft (RB, planner.js), so money, hits, Fill and Save are the site's own sums.
PVIEWS.splice(1, 1);
const mxPhone = () => innerWidth <= 1000;
const mxDirty = () => { if (!RB.active || RB.gw !== SB.gw) return false; const d = rbDiff(); return !!(d.empty || d.movesCount); };
const mxMoney = v => v < -0.001 ? "−" + money(-v) : money(Math.max(0, v));
let mxAsk = null;   // the gameweek you tried to open with unsaved changes

const _remove = rbRemoveSlot;
rbRemoveSlot = function (i) { const was = RB.slots[i]?.id; _remove(i); if (was) RB.slots[i].was = was; if (mxPhone()) RB.sel = null; };

const _options = optOptions;
optOptions = function () {
  return _options().replace(`<span class="lbl">Hits</span>`, `<span class="lbl">Start again</span><div><button type="button" class="btn sm" data-rbclear="1">Clear all 15</button> <span class="muted">Build GW${SB.gw} from an empty pitch. Nothing changes until you save.</span></div><span class="lbl">Hits</span>`);
};

/* ---------- players to bring in ---------- */
// out: a player still in the team (each row swaps with him); without it, the rows fill the open gaps
function mxMarket(g, out) {
  const slots = RB.slots.map(s => s.id === out ? { ...s, id: null } : s), ids = slots.map(s => s.id).filter(Boolean), owned = new Set(ids);
  const bank = Math.round((rbBank() + (out ? rbSellVal(out, g) : 0)) * 10) / 10, cc = clubCounts(ids), H = planLeft(g);
  const gap = RB.sel != null ? RB.slots[RB.sel] : null, pos = out ? P[out].pos : gap && !gap.id ? gap.pos : RB.pos, q = (RB.q || "").trim().toLowerCase();
  const open = p => slots.some(s => !s.id && s.pos === p);
  const from = out || gap?.was, base = from ? xpFrom(from, g, H) : null;
  const list = D.players.filter(p => !owned.has(p.id) && p.id !== out && p.ok !== false && (pos === "ALL" ? open(p.pos) : p.pos === pos)
    && (RB.team === "ALL" || String(p.team) === String(RB.team)) && (!RB.aff || p.price <= bank + 1e-9)
    && (!q || `${p.name} ${p.full || ""} ${T[p.team].short} ${T[p.team].name}`.toLowerCase().includes(q)))
    .map(p => ({ p, v: xpFrom(p.id, g, H) })).sort((a, b) => RB.sort === "price" ? a.p.price - b.p.price : RB.sort === "gw" ? xpg(b.p.id, g) - xpg(a.p.id, g) : b.v - a.v).slice(0, 40);
  const clubs = Object.values(T).sort((a, b) => a.short.localeCompare(b.short));
  return `<div class="filters mx-filt"><input type="search" id="rbq" value="${esc(RB.q)}" placeholder="Search" aria-label="Search players">
      <select id="rbteam" class="sel" aria-label="Club"><option value="ALL">All clubs</option>${clubs.map(c => `<option value="${c.id}" ${String(RB.team) === String(c.id) ? "selected" : ""}>${esc(c.short)}</option>`).join("")}</select>
      <select id="rbsort" class="sel" aria-label="Sort"><option value="xp" ${RB.sort === "xp" ? "selected" : ""}>${H}-GW xP</option><option value="gw" ${RB.sort === "gw" ? "selected" : ""}>GW${g} xP</option><option value="price" ${RB.sort === "price" ? "selected" : ""}>Price</option></select></div>
    <div class="mx-sub"><label class="rb-aff"><input type="checkbox" id="rbaff" ${RB.aff ? "checked" : ""}> Only players I can afford</label><span>${money(bank)} to spend</span></div>
    <div class="mx-list">${list.map(({ p, v }) => {
      const full = (cc[p.team] || 0) >= 3, short = p.price - bank;
      return `<div class="mx-row"><div class="mx-who"><button type="button" class="pname linkish" data-p="${p.id}">${esc(p.name)}</button> <span class="muted">${T[p.team].short}${pos === "ALL" ? " · " + p.pos : ""}</span><small>${PG.filter(x => x >= g).slice(0, 3).map(x => fxFor(p.team, x).map(oppTxt).join("+") || "–").join(", ")}</small></div>
        <div class="mx-n"><b>${f1(v)}</b><small>${base == null ? `${H}-GW xP` : `<span class="${v > base ? "up" : "down"}">${sgn(v - base)}</span>`}</small></div>
        <div class="mx-n"><b>${money(p.price)}</b><small class="${short > 0.001 ? "down" : ""}">${short > 0.001 ? money(short) + " short" : `${money(-short)} left`}</small></div>
        <button type="button" class="btn sm" ${out ? `data-mxswap="${p.id}"` : `data-rbadd="${p.id}"`} ${full ? "disabled" : ""} aria-label="${out ? `Swap in ${esc(p.name)} for ${esc(P[out].name)}` : `Add ${esc(p.name)}`}">${full ? "3 owned" : out ? "Swap in" : "Add"}</button></div>`;
    }).join("") || `<p class="muted">No players match.</p>`}</div>`;
}

/* ---------- a player tapped ---------- */
selPanel = function () {
  const g = SB.gw, id = SB.sel, p = P[id], edit = mxDirty(), t = scoreMoves(SB.moves).weeks.find(w => w.gw === g).team;
  const inXI = t.xi.includes(id), ov = SB.ov[g] || {}, locked = SB.rules.locked.includes(id), isCap = t.cap === id && t.capMine;
  return `<div class="bar mx-head"><h3 id="selHead" tabindex="-1">${esc(p.name)} <span class="muted">${T[p.team].short} · sells for ${money(rbSellVal(id, g))}</span></h3><button class="btn sm" data-cancel="1">Close</button></div>
    <div class="acts mx-acts"><button class="btn sm mx-out" data-mxout="${id}">Take out</button>${edit ? "" : `${inXI ? `<button class="btn sm ${isCap ? "primary" : ""}" data-act="cap">Captain${isCap ? " ✓" : ""}</button><button class="btn sm ${ov.vice === id ? "primary" : ""}" data-act="vice">Vice${ov.vice === id ? " ✓" : ""}</button>` : ""}
      <button class="btn sm" data-act="${inXI ? "bench" : "start"}">${inXI ? "Bench" : "Start"}</button><button class="btn sm ${locked ? "primary" : ""}" data-act="lock">Lock${locked ? "ed ✓" : ""}</button>`}</div>
    <h4 class="mx-h4">Or swap him for</h4>${mxMarket(g, id)}`;
};

/* ---------- the draft ---------- */
function mxKpis(diff, wk, hits, freeChip) {
  const k = (l, v, c = "") => `<span class="opt-k"><small>${l}</small><b class="${c}">${v}</b></span>`;
  return `<div class="opt-ks mx-ks">${k("Bank", mxMoney(diff.bank), diff.bank < -0.001 ? "down" : "")}${k("Transfers", freeChip ? `${diff.week} free` : `${diff.week} of ${wk.ft}`)}${k("Hit", hits ? `−${4 * hits}` : "None", hits ? "down" : "")}${k(`GW${SB.gw} xP`, diff.empty ? "–" : f1(rbXp(RB.slots, SB.gw, wk.chip)))}</div>`;
}
function mxEditor() {
  const g = SB.gw, wk = sandboxSummary().weeks.find(w => w.gw === g), diff = rbDiff(), busy = SOLVE.busy;
  const freeChip = wk.chip === "wildcard" || wk.chip === "freehit", hits = freeChip ? 0 : Math.max(0, diff.week - wk.ft);
  const bad = diff.bank < -0.001 || diff.over.length;
  const main = busy ? solveBusy() : diff.empty ? `<button type="button" class="btn primary opt-go" data-rbfill="1">Fill ${diff.empty === 15 ? "the team" : `${diff.empty} gap${diff.empty === 1 ? "" : "s"}`} for me</button>`
    : `<button type="button" class="btn primary opt-go" data-rbconfirm="1" ${diff.valid ? "" : "disabled"}>Save to my plan${hits ? ` (−${4 * hits})` : ""}</button>`;
  const nm = i => esc(P[i].name), plan = new Set(RB.plan), cur = new Set(RB.slots.map(s => s.id).filter(Boolean));
  const outs = RB.plan.filter(i => !cur.has(i)), ins = [...cur].filter(i => !plan.has(i));
  const names = l => l.length > 4 ? `${l.length} players` : l.map(nm).join(", ");
  const line = `<span class="out">▼ ${names(outs)}</span>${ins.length ? ` <span class="in">▲ ${names(ins)}</span>` : ""}`;
  const ask = `<span class="mx-ask">${diff.valid ? `<button class="btn sm" data-mxleave="save">Save</button>` : ""}<button class="btn sm" data-mxleave="drop">Throw away</button><button class="btn sm" data-mxleave="stay">Keep editing</button></span>`;
  const say = mxAsk ? `<b>GW${g} has unsaved changes.</b> <span class="mx-wideonly">${ask}</span>`
    : busy ? "Finding the best players for the money. Usually 5 to 20 seconds."
    : diff.over.length ? `<b class="down">More than 3 players from ${diff.over.join(", ")}.</b>`
    : diff.bank < -0.001 ? `<b class="down">${money(-diff.bank)} over budget.</b> Take someone else out, or pick a cheaper player.`
    : diff.empty ? `<b>Pick a player for each gap</b>, or let it fill them for you.` : `<b>Not saved yet.</b> Your plan changes when you press Save.`;
  const wc = hits && !diff.empty && chipWindow("wildcard", g) ? `<button type="button" class="btn sm" data-qchip="wildcard">Play Wildcard instead</button>` : "";
  const base = new Set(RB.base), slots = benchSlots(RB.slots.filter(s => s.bench).map(s => ({ id: s.id, np: { pos: s.pos } })));
  const slot = ([s, i], k) => {
    if (!s.id) return `<button type="button" class="rb-empty${RB.sel === i ? " on" : ""}" data-rbsel="${i}" aria-pressed="${RB.sel === i}" aria-label="Empty ${s.pos} slot, tap to pick"><span class="rb-plus" aria-hidden="true">+</span><span>${s.pos}</span>${s.was ? `<small class="mx-was">${nm(s.was)} out</small>` : ""}</button>`;
    return `<span class="rb-slot">${luCard({ ...projItem(s.id, g, { act: "sbp", sel: SB.sel, fresh: new Set(base.has(s.id) ? [] : [s.id]), price: true }), bench: s.bench ? slots[k] : "", cls: s.bench ? "lu-bn" : "" })}<button type="button" class="rb-x" data-rbrem="${i}" aria-label="Take out ${nm(s.id)}"><span aria-hidden="true">✕</span></button></span>`;
  };
  const at = f => RB.slots.map((s, i) => [s, i]).filter(([s]) => f(s)), lines = ["GKP", "DEF", "MID", "FWD"].map(p => at(s => !s.bench && s.pos === p));
  const most = Math.min(5, Math.max(3, ...lines.map(l => l.length))), gap = RB.sel != null && !RB.slots[RB.sel].id ? RB.slots[RB.sel] : null;
  const side = SB.sel ? `<div class="panel mx-side mx-sheet" id="candPanel">${selPanel()}</div>`
    : diff.empty ? `<div class="panel mx-side ${gap ? "mx-sheet" : "mx-wide"}" id="mxMarket"><div class="bar mx-head"><h3>${gap ? `Pick a ${gap.pos}` : "Players to bring in"}</h3>${gap ? `<button class="btn sm mx-close" data-mxclose="1">Close</button>` : ""}</div>${mxMarket(g)}</div>`
    : mxReview(g);
  return `<section class="panel opt mx-opt" aria-label="Your changes">
    <div class="opt-top"><span class="mx-main">${main}</span><p class="opt-say" role="status">${say}</p></div>
    <div class="mx-line2">${mxKpis(diff, wk, hits, freeChip)}<div class="rb-acts">${wc}<button type="button" class="btn sm" data-rbundo="1" ${RB.history.length && !busy ? "" : "disabled"}>Undo</button><button type="button" class="btn sm" data-rbredo="1" ${RB.future.length && !busy ? "" : "disabled"}>Redo</button><button type="button" class="btn sm" data-mxdrop="1" ${busy ? "disabled" : ""}>Cancel changes</button></div></div>
  </section>
  <div class="gwsel" role="group" aria-label="Gameweek">${plGwButtons(g).replace(/(aria-pressed="true">.*?<\/small><small>)[^<]*/, "$1unsaved")}</div>
  <div class="grid2 lu-cols pl-cols"><div style="min-width:0;display:grid;gap:10px;align-content:start">
      <div class="bar lu-bar"><h3>GW${g} draft</h3>${lineupToggle()}</div>
      <div class="pitchwrap lu lu-${S.lineup} lu-r${most} rb-wrap"><div class="pitch" role="group" aria-label="Draft starting XI">${lines.map(l => `<div class="row">${l.map(slot).join("")}</div>`).join("")}</div>
        <div class="bench lu-bench" role="group" aria-label="Draft bench"><span class="lbl">Bench</span>${at(s => s.bench).map(slot).join("")}</div></div>
      ${diff.empty ? `<p class="mx-line">${line}</p>` : ""}</div>
    ${side}</div>
  <div class="mx-bar${SB.sel || gap ? " mx-hid" : ""}">${mxAsk ? `<span class="mx-askb"><b>GW${g} isn't saved</b>${ask}</span>` : `${mxKpis(diff, wk, hits, freeChip)}${!diff.empty && bad && !busy ? `<b class="down mx-why">${diff.bank < -0.001 ? `${money(-diff.bank)} over budget` : `Over 3 from ${diff.over[0]}`}</b>` : main.replace(" for me<", "<").replace("Save to my plan", "Save")}`}</div>`;
}
// one more swap: for each player you kept, the best replacement the bank allows, by what it does to the whole team.
// Over budget, these are the swaps that make the draft affordable.
function mxSwaps(g, now, legal) {
  const ids = RB.slots.map(s => s.id), base = new Set(RB.base), bank = rbBank(), H = planLeft(g), cc = clubCounts(ids);
  const tot = sq => PG.filter(x => x >= g).reduce((a, x) => a + bestXI(sq, x, {}).pts, 0), was = tot(ids), used = new Set();
  const rows = ids.filter(i => base.has(i)).flatMap(o => {
    const room = bank + rbSellVal(o, g), i = D.players.filter(p => p.pos === P[o].pos && !ids.includes(p.id) && p.ok !== false && p.status === "a" && p.price <= room + 1e-9 && ((cc[p.team] || 0) - (P[o].team === p.team ? 1 : 0)) < 3)
      .sort((a, b) => xpFrom(b.id, g, H) - xpFrom(a.id, g, H))[0];
    return i ? [{ o, i: i.id, v: tot(ids.map(x => x === o ? i.id : x)) - was, left: room - i.price }] : [];
  }).sort((a, b) => b.v - a.v).filter(x => !used.has(x.i) && used.add(x.i) && (!legal || x.v > 0.05)).slice(0, 8);
  return `<h4 class="mx-h4">${legal ? "Next best swaps" : "Swaps that make it affordable"}</h4>${rows.length ? `<div class="mx-list">${rows.map(x => `<div class="mx-row mx-sw"><div class="mx-who">${esc(P[x.o].name)} → <b>${esc(P[x.i].name)}</b><small>${money(Math.max(0, x.left))} left</small></div><div class="mx-n"><b class="${x.v > 0.05 ? "up" : x.v < -0.05 ? "down" : ""}">${sgn(x.v)}</b><small>${H}-GW xP</small></div><button type="button" class="btn sm" data-mxpair="${x.o}:${x.i}">Swap</button></div>`).join("")}</div>` : `<p class="note" style="margin:0">${legal ? "No single swap adds points." : "No single swap does it. Take two players out."}</p>`}${legal ? "" : `<h4 class="mx-h4">Or take someone out</h4><div class="mx-list">${ids.filter(i => base.has(i)).sort((a, b) => rbSellVal(b, g) - rbSellVal(a, g)).map(i => `<div class="mx-row mx-sw"><div class="mx-who">${esc(P[i].name)} <span class="muted">${P[i].pos}</span><small>${f1(xpFrom(i, g, H))} xP over ${H} GWs</small></div><div class="mx-n"><b>${money(rbSellVal(i, g))}</b><small>sells for</small></div><button type="button" class="btn sm" data-mxout="${i}">Take out</button></div>`).join("")}</div>`}`;
}
// every gap filled: what you changed, and week by week whether it beats the plan you have now
function mxReview(g) {
  const pairs = mxPairs(), nm = i => esc(P[i].name), now = sandboxSummary(), wkIn = RB.slots.map(s => s.id).filter(i => !RB.base.includes(i)), wkOut = RB.base.filter(i => !RB.slots.some(s => s.id === i)), by = {};
  wkOut.forEach(i => (by[P[i].pos] ||= []).push(i));
  const next = scoreMoves([...rbOther(g), ...wkIn.map(i => ({ gw: g, out: by[P[i].pos].shift(), in: i }))]), net = w => w.team.pts - 4 * w.hits;
  const gain = gainVsNone(next, baseScore()) - now.gain, c = x => x > 0.05 ? "up" : x < -0.05 ? "down" : "", legal = rbDiff().valid;
  return `<div class="panel mx-side mx-review"><div class="bar mx-head"><h3>Your changes</h3></div>
    ${legal ? `<p class="mx-gain"><b class="${c(gain)}">${sgn(gain)}</b> <span class="muted">on ${SB.moves.length ? "your plan" : "keeping your team"}, over ${PG.length} GWs, counting hits and banked transfers</span></p>` : ""}
    <div class="moves">${pairs.map(([o, i]) => `<div class="move mx-mv"><span><span class="out">▼ ${nm(o)}</span> <span class="in">▲ ${nm(i)}</span></span></div>`).join("")}</div>
    ${legal ? `<details class="pe-fold" ${mxPhone() ? "" : "open"}><summary>Week by week</summary><table class="mx-tbl"><thead><tr><th>Team xP</th><th class="n">Now</th><th class="n">After</th><th class="n">Diff</th></tr></thead><tbody>${next.weeks.map((w, k) => { const a = net(now.weeks[k]), b = net(w); return `<tr><td>GW${w.gw}</td><td class="n">${f1(a)}</td><td class="n"><b>${f1(b)}</b></td><td class="n ${c(b - a)}">${sgn(b - a)}</td></tr>`; }).join("")}</tbody></table></details>` : ""}
    ${mxSwaps(g, next, legal)}</div>`;
}
function mxPairs() {
  const plan = new Set(RB.plan), cur = new Set(RB.slots.map(s => s.id)), by = {};
  RB.plan.filter(i => !cur.has(i)).forEach(i => (by[P[i].pos] ||= []).push(i));
  return [...cur].filter(i => !plan.has(i)).map(i => [by[P[i].pos].shift(), i]);
}
const _editor = plannerEditor;
plannerEditor = function () {
  if (!RB.active || RB.gw !== SB.gw || RB.key !== rbKey()) startRebuild(SB.gw);
  if (mxDirty() || RB.busy) return mxEditor();
  mxAsk = null;
  return _editor().replace(`<div class="panel" id="candPanel">`, `<div class="panel mx-side mx-sheet" id="candPanel">`);
};

/* ---------- taps ---------- */
document.addEventListener("click", e => {
  const b = e.target.closest("[data-mxout],[data-mxswap],[data-mxclose],[data-mxdrop],[data-mxleave],[data-mxpair],[data-sbgw]"); if (!b) return;
  const d = b.dataset;
  if (d.sbgw) { if (mxDirty() && +d.sbgw !== SB.gw) { e.stopPropagation(); mxAsk = +d.sbgw; render(); } return; }
  e.stopPropagation();
  if (d.mxout) { const i = RB.slots.findIndex(s => s.id === +d.mxout); SB.sel = null; rbRemoveSlot(i); }
  if (d.mxswap) { const i = RB.slots.findIndex(s => s.id === SB.sel), n = RB.history.length; SB.sel = null; RB.q = ""; rbRemoveSlot(i); RB.sel = i; rbAddPlayer(+d.mxswap); RB.history.length = n + 1; if (mxPhone()) RB.sel = null; }
  if (d.mxpair) { const [o, i] = d.mxpair.split(":").map(Number), k = RB.slots.findIndex(s => s.id === o), n = RB.history.length; rbRemoveSlot(k); RB.sel = k; rbAddPlayer(i); RB.history.length = n + 1; }
  if (d.mxclose) RB.sel = null;
  if (d.mxdrop) { startRebuild(SB.gw); SB.sel = null; }
  if (d.mxleave) { const to = mxAsk; mxAsk = null; if (d.mxleave === "save") rbConfirm(); if (d.mxleave !== "stay") { SB.gw = to; startRebuild(to); } }
  render();
}, true);
// phones: keep the player or gap you're working on in sight above the sheet
document.addEventListener("click", () => setTimeout(() => {
  const sh = document.querySelector(".mx-sheet"); document.body.classList.toggle("mx-open", !!sh && mxPhone()); if (!sh || !mxPhone()) return;
  const c = document.querySelector(SB.sel ? `[data-sbp="${SB.sel}"]` : ".rb-empty.on"); if (!c) return;
  const r = c.getBoundingClientRect(), top = sh.getBoundingClientRect().top; if (r.top < 120 || r.bottom > top - 12) scrollBy({ top: r.bottom - top + 24 });
}, 30));
