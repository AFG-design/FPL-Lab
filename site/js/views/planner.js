// Planner, captain planner, drafts and re-plan.
/* ---------- Planner ---------- */
// The optimiser's plans per strategy are shown in the strategy tabs (views/planner-views.js).
const adjTotal = sc => sc.weeks.reduce((a, w) => a + w.team.xi.reduce((b, i) => b + adjXI(i, w.gw), 0) + (w.team.cap ? adjCap(w.team.cap, w.gw) : 0) - 4 * w.hits, 0);
// Score points over the selected horizon, but count hits through every saved move.
// ftTable is also the source for scoreMoves; only costs outside its scoring window need adding.
function suggestionScore(moves, sc, cur, curAdj, before) {
  const after = ftTable(moves, GWS), hitWeeks = [];
  let extra = 0, beyond = 0;
  for (const [i, week] of after.entries()) {
    const delta = week.hits - before[i].hits;
    extra += delta;
    if (i >= sc.weeks.length) beyond += delta;
    if (delta > 0) hitWeeks.push({ gw: week.gw, hits: delta });
  }
  const gain = sc.tot - cur.tot - 4 * beyond;
  // FL-300: the only hit is a necessary hit (optimise.strategy_plans): in the first plan week, at most
  // plan_rules.necessary_hits, only when your XI that week still starts a player with no chance of playing (noChance)
  // and the move starts fewer of them, and it must clear the profit rule after the -4. "Hits: No hits" turns it off.
  if (extra > 0) {
    const R = D.plan_rules || {}, g0 = GWS[0];
    const outIn = s => (s.weeks.find(w => w.gw === g0)?.team.xi || []).filter(i => noChance(P[i])).length;
    const ok = R.necessary_hits != null && SB.rules.maxHits !== 0 && extra <= R.necessary_hits && !beyond
      && hitWeeks.every(w => w.gw === g0) && outIn(sc) < outIn(cur) && gain >= (R.min_profit ?? 1);
    if (!ok) return null;
  }
  return { gain, adj: adjTotal(sc) - curAdj - 4 * beyond, hitWeeks };
}
function hitPills(weeks) {
  return weeks.map(w => ` <span class="pill bad">GW${w.gw} · −${4 * w.hits} hit</span>`).join("");
}
let _sugg = { key: "", list: [], gamble: null };
function transferSuggestions(g) {
  const key = `${mvKey(SB.moves)}|${g}|${S.mode}|${S.horizon}|${JSON.stringify(SB.ov)}|${JSON.stringify(SB.rules)}|${D.meta.built}`;
  if (_sugg.key === key) return _sugg.list;
  const cur = scoreMoves(SB.moves), curAdj = adjTotal(cur), sq = squadAt(g), bank = bankAt(g);
  const before = ftTable(SB.moves, GWS);
  const base = new Set(D.squad.map(s => s.id)), boughtInPlan = new Set(SB.moves.filter(m => m.gw <= g).map(m => m.in));
  const out = [];
  let gamble = null;   // FL-305: the best single move to a player owned by under GAMBLE_MOVE_OWN%, whatever its gain
  sq.forEach(o => {
    const po = P[o]; if (!po || SB.rules.locked.includes(o)) return;
    const budget = bank + (base.has(o) && !boughtInPlan.has(o) ? sellPrice(o) : po.price);
    const cc = clubCounts(sq.filter(i => i !== o));
    const ins = D.players.filter(p => p.pos === po.pos && !sq.includes(p.id) && p.ok !== false && !SB.rules.banned.includes(p.id)
      && p.price <= budget + 1e-9 && (cc[p.team] || 0) < 3).sort((a, b) => xpFrom(b.id, g, planLeft(g)) - xpFrom(a.id, g, planLeft(g))).slice(0, 10);
    const best = [];
    ins.forEach(n => {
      let mv = SB.moves.map(m => ({ ...m }));
      const same = mv.find(m => m.gw === g && m.in === o);
      if (same) same.in = n.id; else { mv = mv.filter(m => !(m.gw >= g && m.out === o)); mv.push({ gw: g, out: o, in: n.id }); }
      mv = cleanMoves(mv);
      const sc = scoreMoves(mv);
      if (sc.weeks.some(w => w.bank < 0 || w.over.length)) return;
      const score = suggestionScore(mv, sc, cur, curAdj, before);
      if (!score) return;
      best.push({ out: o, in: n.id, moves: mv, ...score });
      if (Number.isFinite(n.own) && n.own < GAMBLE_MOVE_OWN && (!gamble || score.gain > gamble.gain)) gamble = { out: o, in: n.id, moves: mv, ...score };
    });
    best.sort((a, b) => b.adj - a.adj);
    out.push(...best.slice(0, 2));
  });
  out.sort((a, b) => b.adj - a.adj);
  const seenIn = new Set(), list = [];
  for (const s2 of out) { if (s2.adj <= 0.05 || seenIn.has(s2.in)) continue; seenIn.add(s2.in); list.push(s2); if (list.length >= 3) break; }
  _sugg = { key, list, gamble };
  return list;
}
function gambleMove(g) { transferSuggestions(g); return _sugg.gamble; }
let _pairs = { key: "", list: [] };
function pairSuggestions(g) {
  const key = `${mvKey(SB.moves)}|${g}|${S.mode}|${S.horizon}|${JSON.stringify(SB.ov)}|${JSON.stringify(SB.rules)}|${D.meta.built}`;
  if (_pairs.key === key) return _pairs.list;
  const cur = scoreMoves(SB.moves), curAdj = adjTotal(cur), sq = squadAt(g), bank = bankAt(g);
  const before = ftTable(SB.moves, GWS);
  const base = new Set(D.squad.map(s => s.id)), bought = new Set(SB.moves.filter(m => m.gw <= g).map(m => m.in));
  const sellOf = o => (base.has(o) && !bought.has(o) ? sellPrice(o) : P[o].price);
  const H = PG.filter(x => x >= g).length;
  const xf = i => xpFrom(i, g, H);
  const outs = sq.filter(o => P[o] && !SB.rules.locked.includes(o));
  const pool = pos => D.players.filter(p => p.pos === pos && !sq.includes(p.id) && p.ok !== false && !SB.rules.banned.includes(p.id));
  // upgrades: best by projection at any price; enablers: best value among cheaper players
  const cand = {};
  outs.forEach(o => {
    const ps = pool(P[o].pos);
    const up = ps.slice().sort((a, b) => xf(b.id) - xf(a.id)).slice(0, 8);
    const down = ps.filter(p => p.price < sellOf(o) - 0.05).sort((a, b) => xf(b.id) - xf(a.id)).slice(0, 5);
    cand[o] = [...new Map([...up, ...down].map(p => [p.id, p])).values()];
  });
  const combos = [];
  for (let a = 0; a < outs.length; a++) for (let b = a + 1; b < outs.length; b++) {
    const o1 = outs[a], o2 = outs[b], money0 = bank + sellOf(o1) + sellOf(o2);
    for (const n1 of cand[o1]) for (const n2 of cand[o2]) {
      if (n1.id === n2.id || n1.price + n2.price > money0 + 1e-9) continue;
      const solo1 = n1.price <= bank + sellOf(o1) + 1e-9, solo2 = n2.price <= bank + sellOf(o2) + 1e-9;
      if (solo1 && solo2) continue;  // each move works alone: singles already cover it
      const est = xf(n1.id) - xf(o1) + xf(n2.id) - xf(o2);
      if (est <= 0.5) continue;
      combos.push({ o1, o2, n1: n1.id, n2: n2.id, est });
    }
  }
  combos.sort((x, y) => y.est - x.est);
  const res = [];
  for (const c of combos.slice(0, 60)) {
    let mv = SB.moves.map(m => ({ ...m }));
    for (const [o, n] of [[c.o1, c.n1], [c.o2, c.n2]]) {
      const same = mv.find(m => m.gw === g && m.in === o);
      if (same) same.in = n; else { mv = mv.filter(m => !(m.gw >= g && m.out === o)); mv.push({ gw: g, out: o, in: n }); }
    }
    mv = cleanMoves(mv);
    const sc = scoreMoves(mv);
    if (sc.weeks.some(w => w.bank < 0 || w.over.length)) continue;
    const score = suggestionScore(mv, sc, cur, curAdj, before);
    if (score) res.push({ ...c, moves: mv, ...score });
  }
  res.sort((x, y) => y.adj - x.adj);
  const bestSingle = Math.max(0, ...transferSuggestions(g).map(x => x.adj));
  const seen = new Set(), list = [];
  for (const r of res) {
    if (r.adj <= bestSingle + 0.5) break;  // only show pairs that beat the best single move clearly
    const k = [r.n1, r.n2].sort().join("-"); if (seen.has(k)) continue; seen.add(k);
    list.push(r); if (list.length >= 3) break;
  }
  _pairs = { key, list };
  return list;
}
function pairsHTML(g) {
  const list = pairSuggestions(g);
  if (!list.length) return `<h3 style="margin-top:14px">Pairs that fund an upgrade</h3><p class="muted">None right now: no pair where one sale funds a bigger upgrade beats your best single move. That's normal when the best upgrades are already affordable. Check again after price changes or injuries, or try a longer plan length.</p>`;
  return `<h3 style="margin-top:14px">Pairs that fund an upgrade</h3>
    <p class="note" style="margin-top:0">Two moves together, where one sale frees the money for a bigger upgrade. Only shown when the pair clearly beats the best single move.</p>
    ${list.map(r => {
      // only necessary hits are listed (FL-300); the gain is after the hit, and the −4 pill says it took one
      const v = { ...verdict(r.gain, 3, 1), tag: r.hitWeeks.length ? "Necessary hit" : null };
      const line = (o, n) => `<div class="move"><span class="out">▼ ${esc(P[o].name)}</span><span class="in">▲ <button data-p="${n}" class="linkish">${esc(P[n].name)}</button></span><span class="muted mono">${money(P[n].price)} · ${T[P[n].team].short}</span></div>`;
      const up = P[r.n1].price - P[r.o1].price > P[r.n2].price - P[r.o2].price ? [r.o1, r.n1, r.o2, r.n2] : [r.o2, r.n2, r.o1, r.n1];
      return `<div class="sugg"><div class="sg-top"><div class="moves" style="margin:0">${line(r.o1, r.n1)}${line(r.o2, r.n2)}</div><span class="sg-gain ${r.gain > 0.05 ? "up" : "down"}">${sgn(r.gain)}</span></div>
        <div class="sg-meta">${vPill(v)}${hitPills(r.hitWeeks)}</div>
        <div class="sg-why">Moving ${esc(P[up[2]].name)} to ${esc(P[up[3]].name)} frees the money for ${esc(P[up[0]].name)} → ${esc(P[up[1]].name)}. In: ${whyIn(up[1], g)}</div>
        <button class="btn primary sg-add" data-pair="${r.o1}:${r.n1}:${r.o2}:${r.n2}">Add both to plan</button></div>`;
    }).join("")}`;
}
function whyOut(o, g) {
  const p = P[o], bits = [];
  // FPL's news note and the model's flag are outside text: escaped, as everywhere else they're shown (the result is
  // inserted as HTML in the suggestion cards)
  if (p.status !== "a") bits.push(esc(p.news || "flagged"));
  if (p.mflag) bits.push(esc(p.mflag.toLowerCase()));
  else if (p.nailed < 60) bits.push(`not nailed (${p.nailed})`);
  if (priceFalling(p.price_proj?.[0]) && fallCostsYou(o)) bits.push(priceMove(p.price_proj[0]));
  bits.push(`${f1(xpFrom(o, g, planLeft(g)))} xP over ${planSpan(g)}`);
  return bits.join(" · ");
}
function whyIn(i, g) {
  const p = P[i], bits = [`${f1(xpFrom(i, g, planLeft(g)))} xP over ${planSpan(g)}`];
  if (["MID", "FWD"].includes(p.pos)) bits.push(`${p.xgi90_4.toFixed(2)} ${term("xgi", "xGI")}/90 L4`);
  if (p.us && ["MID", "FWD"].includes(p.pos) && p.us.bc_4) bits.push(`${p.us.bc_4} ${term("bigchance", "big chances")} L4`);
  if (p.pos === "DEF" && p.dc_rate >= 0.3) bits.push(`${Math.round(p.dc_rate * 100)}% ${term("dc", "DC")} chance`);
  bits.push(`${term("nailed", "nailed")} ${p.nailed}`);
  const sample = fieldSample(), eo = sample?.data.eo; if (eo) { const e = eo[i] || 0; bits.push(e < 10 ? `differential (${e.toFixed(0)}% ${term("eo", "EO")} among ${sample.label})` : `${e.toFixed(0)}% ${term("eo", "EO")} among ${sample.label}`); }
  if (priceRising(p.price_proj?.[0])) bits.push(priceMove(p.price_proj[0]));
  return bits.join(" · ");
}
function suggestionsHTML(g) {
  // Without the starting allowance the app cannot tell whether adding a move costs points.
  if (!Number.isInteger(D.manager.free_transfers)) return '<p class="muted">Transfer suggestions are unavailable until the free-transfer allowance is known.</p>';
  const list = transferSuggestions(g), w = ftTable().find(r => r.gw === g), freeLeft = Math.max(0, w.ft - w.n);
  const rows = list.map(s2 => {
    const v = { ...verdict(s2.gain, 3, 1), tag: s2.hitWeeks.length ? "Necessary hit" : null };   // only necessary hits are listed (FL-300)
    const po = P[s2.out], pi = P[s2.in];
    return `<div class="sugg">
      <div class="sg-top"><div class="move"><span class="out">▼ ${esc(po.name)}</span><span class="in">▲ <button data-p="${pi.id}" class="linkish">${esc(pi.name)}</button></span><span class="muted mono">${money(pi.price)} · <span class="club-dot" style="--club:${clubCol(pi)}" aria-hidden="true"></span>${T[pi.team].short}</span></div>
        <span class="sg-gain ${s2.gain > 0.05 ? "up" : "down"}">${sgn(s2.gain)}</span></div>
      <div class="sg-meta">${vPill(v)}${hitPills(s2.hitWeeks)}<span class="fx sgfx">${fxChips(pi, g, 4)}</span></div>
      <div class="sg-why"><b>Out:</b> ${whyOut(s2.out, g)}<br><b>In:</b> ${whyIn(s2.in, g)}</div>
      <button class="btn primary sg-add" data-sugg="${s2.out}:${s2.in}">Add to plan</button></div>`;
  }).join("");
  const gm = gambleMove(g), gInList = gm && list.some(s2 => s2.in === gm.in);
  const gambleHTML = !gm ? "" : gInList
    ? `<p class="note">For your rank: ${esc(P[gm.in].name)} above is owned by ${P[gm.in].own.toFixed(1)}%, a gamble move already.</p>`
    : `<div class="sugg"><div class="sg-top"><div class="move"><span class="out">▼ ${esc(P[gm.out].name)}</span><span class="in">▲ <button data-p="${gm.in}" class="linkish">${esc(P[gm.in].name)}</button></span><span class="muted mono">${money(P[gm.in].price)} · ${P[gm.in].own.toFixed(1)}% owned</span></div>
        <span class="sg-gain ${gm.gain > 0.05 ? "up" : "down"}">${sgn(gm.gain)}</span></div>
      <div class="sg-meta"><span class="pill mut">Gamble move</span>${hitPills(gm.hitWeeks)}</div>
      <div class="sg-why">Owned by under ${GAMBLE_MOVE_OWN}% of managers: if he hauls, you gain on most of them. ${sgn(gm.gain)} projected points over the plan against your current plan${list.length ? `; the top suggestion is ${sgn(list[0].gain)}` : ""}.</div>
      <button class="btn sg-add" data-sugg="${gm.out}:${gm.in}">Add to plan</button></div>`;
  return `<div class="bar"><h3>Transfer suggestions · GW${g}</h3><span class="tag">${freeLeft} free left</span></div>
    <p class="note" style="margin-top:0">The top 3 single moves on top of your current plan, judged on your whole squad's projected points over the rest of the plan.</p>
    ${rows || `<p class="muted">No single move improves your plan from GW${g}. Try another gameweek, or Optimise.</p>`}
    ${gambleHTML}
    ${pairsHTML(g)}`;
}
/* ---------- rank options (FL-305) ---------- */
// Play safe and Chase rank couldn't be shown to help over a season (FL-300 parts B-D: every lever cost points), because
// risk only pays in a situation the site can't see (well behind late on, or protecting a lead). So the plan stays
// Balanced-style and the manager chooses the risk knowing its cost:
//   Safe captain   the most-owned starter (overall FPL ownership, p.own): if he hauls you keep pace with most managers.
//   Gamble captain the best-projected starter owned by under GAMBLE_CAP_OWN%: if he hauls, you gain on most managers.
//   Gamble move    the best single transfer whose new player is owned by under GAMBLE_MOVE_OWN% (transferSuggestions).
// Costs are plain projected points against the plan's own choice (captain cost doubled in a Triple Captain week).
// Nothing is applied unless the manager taps it. Missing ownership (own not a number): that player is left out and the
// line says so; no starter under the threshold: the line says so.
const GAMBLE_CAP_OWN = 15, GAMBLE_MOVE_OWN = 10;
function capRankOptions(xi, cap, g, mult = 1) {
  const own = i => P[i]?.own, known = xi.filter(i => Number.isFinite(own(i)));
  const missing = xi.length - known.length;
  if (!known.length) return { safe: null, gamble: null, missing };
  const cost = i => (xpg(cap, g) - xpg(i, g)) * mult;
  const safe = known.reduce((a, b) => own(b) > own(a) ? b : a);
  const lows = known.filter(i => own(i) < GAMBLE_CAP_OWN);
  const gamble = lows.length ? lows.reduce((a, b) => xpg(b, g) > xpg(a, g) ? b : a) : null;
  return { safe: { id: safe, own: own(safe), cost: cost(safe), isCap: safe === cap },
           gamble: gamble == null ? null : { id: gamble, own: own(gamble), cost: cost(gamble), isCap: gamble === cap,
                                             capIsLow: Number.isFinite(own(cap)) && own(cap) < GAMBLE_CAP_OWN },
           missing };
}
function capRankHTML(t, g, chip) {
  const o = capRankOptions(t.xi, t.cap, g, chip === "3xc" ? 2 : 1);
  const costTxt = c => c > 0.05 ? `−${f1(c)} xP` : c < -0.05 ? `+${f1(-c)} xP` : "same xP";
  const row = (kind, opt, why) => `<div class="capalt"><span><b>${kind}: ${esc(P[opt.id].name)}</b><span class="muted"> ${opt.own.toFixed(1)}% owned · ${costTxt(opt.cost)} vs your captain. ${why}</span></span><button class="btn" data-setcap="${g}:${opt.id}" aria-label="Make ${esc(P[opt.id].name)} captain in GW${g} only">Make captain</button></div>`;
  const line = txt => `<p class="capwk-m">${txt}</p>`;
  const bits = [];
  if (o.safe) bits.push(o.safe.isCap ? line(`Safe: your captain is your most-owned starter (${o.safe.own.toFixed(1)}% owned).`)
    : row("Safe", o.safe, "If he hauls, you keep pace with most managers."));
  if (o.gamble?.isCap || o.gamble?.capIsLow) bits.push(line(`Gamble: your captain is owned by under ${GAMBLE_CAP_OWN}% already.`));
  else if (o.gamble) bits.push(row("Gamble", o.gamble, "If he hauls and the popular picks don't, you gain on most managers."));
  else if (o.safe) bits.push(line(`Gamble: no starter this week is owned by under ${GAMBLE_CAP_OWN}%.`));
  if (o.missing) bits.push(line(`${o.missing} starter${o.missing === 1 ? " has" : "s have"} no ownership figure and ${o.missing === 1 ? "is" : "are"} left out.`));
  return bits.length ? `<div class="capwk-alts"><span class="lbl">For your rank</span>${bits.join("")}</div>` : "";
}
/* ---------- captain planner ---------- */
// One card a gameweek (every week of the plan length): the captain, who picked him (you, Re-plan or automatic), how
// clear the pick is (the confidence scale on the gap to the next best), his fixtures, xP and field share, then the two
// best alternatives with Make captain, and Back to auto when the week has your own pick. A choice is saved for that
// gameweek only (SB.ov[gw].cap). No captaincy sample: the field share is left out and the note says why.
function captainsHTML() {
  const sc = scoreMoves(SB.moves);
  const sample = fieldSample(), F = sample?.data;
  const tc = D.chips.find(c => c.key === "3xc" && c.available && c.from <= PG[0] && c.to >= PG[0]);
  let bestTc = null;
  const cards = sc.weeks.map(w => {
    const g = w.gw, t = w.team;
    const opts = t.xi.slice().sort((a, b) => adjCap(b, g) - adjCap(a, g)).slice(0, 3);
    if (!opts.includes(t.cap)) opts.unshift(t.cap);
    const capX = xpg(t.cap, g);
    if (tc && g <= tc.to && (!bestTc || capX > bestTc.x)) bestTc = { g, id: t.cap, x: capX };
    const gap = opts.length > 1 ? capX - Math.max(...opts.filter(i => i !== t.cap).map(i => xpg(i, g))) : 0;
    const src = t.capMine ? "Your pick" : t.fromPlan ? "Optimiser's pick" : "Auto pick";
    const conf = { ...verdict(gap, ...CUT_WEEK), tag: F && (F.cap[t.cap] || 0) >= 50 ? "Field's pick" : null };
    const alts = opts.filter(i => i !== t.cap).slice(0, 2).map(i => `<div class="capalt"><span><b>${esc(P[i].name)}</b><span class="muted"> ${fxText(P[i], g)} · ${f1(xpg(i, g))} xP${F ? ` · ${(F.cap[i] || 0).toFixed(0)}% field C` : ""}</span></span><button class="btn" data-setcap="${g}:${i}" aria-label="Make ${esc(P[i].name)} captain in GW${g} only">Make captain</button></div>`).join("");
    return `<section class="capwk${t.capMine ? " mine" : ""}" aria-labelledby="capwk-${g}"><div class="capwk-h"><h4 id="capwk-${g}">GW${g}${w.chip ? ` <span class="tag" title="${CHIP_NAME[w.chip]}">${CHIP_SHORT[w.chip]}</span>` : ""}</h4><span class="pill mut">${src}</span></div>
      <div class="capwk-c"><span>Captain: <b class="pname">${esc(P[t.cap].name)}</b> ${vPill(conf)}</span><b class="mono">${f1(capX)} xP</b></div>
      <p class="capwk-m">${fxText(P[t.cap], g)}${F ? ` · ${(F.cap[t.cap] || 0).toFixed(0)}% field C` : ""} · vice ${esc(P[t.vice]?.name || "–")}</p>
      ${conf.t === "Coin flip" && opts.length > 1 ? `<p class="capwk-m">Too close to call on points. Chance of 10+ (projected): ${opts.slice(0, 3).map(i => `${esc(P[i].name)} ${pctTxt(haulChance(i, g))}`).join(" · ")}</p>` : ""}
      ${alts ? `<div class="capwk-alts"><span class="lbl">Alternatives</span>${alts}</div>` : ""}
      ${capRankHTML(t, g, w.chip)}
      ${t.capMine ? `<button class="btn" data-setcap="${g}:0" aria-label="Back to the automatic captain in GW${g}">Back to auto</button>` : ""}</section>`;
  }).join("");
  return `<div class="bar"><h3>Captain planner</h3><span class="tag">${MODES[S.mode]}</span></div>
    <p class="note" style="margin-top:0">Your captain for each gameweek of the plan, from the team your plan has that week. A choice applies to that gameweek only; This week and Optimise follow it. ${sample ? `"Field C" = share of ${sample.label} who captained him in GW${sample.gw}.` : "Captaincy sample unavailable: neither managers near your rank nor the top 10k has a usable sample."} Confidence is how far the captain is ahead of the next best: Strong at 2+ xP, Marginal at 1.5–2 (one-week gaps smaller than that came off barely more than half the time).</p>
    <p class="note" style="margin-top:0">"For your rank": a safe captain (your most-owned starter) protects your rank if he hauls; a gamble captain (owned by under ${GAMBLE_CAP_OWN}%) can climb it. Each shows what it costs in projected points; ownership is the share of all FPL managers. Over a season neither beats the plan on points, so take one only when your rank calls for it: safe to protect a lead, gamble when you need to catch up.</p>
    <div class="capwks">${cards}</div>
    ${tc ? `<p class="verdict" style="margin-top:12px">${bestTc ? `Best Triple Captain week in view: <b>GW${bestTc.g}</b>, ${esc(P[bestTc.id].name)} (${f1(bestTc.x)} xP, so about +${f1(bestTc.x)} from the chip).` : ""} Your Triple Captain expires after GW${tc.to}. It's worth most in a double gameweek, when the captain plays twice.</p>` : ""}`;
}

/* ---------- saved drafts (up to 3 per gameweek) ---------- */
const draftKey = () => sbKey() + ".drafts";
function getDrafts() { return (store.get(draftKey()) || []).filter(d => Array.isArray(d.moves)); }
function setDrafts(list) { store.set(draftKey(), list); SB.updated = Date.now(); store.set(sbKey(), sbState()); syncPush(); }
function draftSummary(d) {
  // score each draft with the strategy and captain/bench choices it was saved with
  const keep = { ov: SB.ov, mode: S.mode };
  SB.ov = d.ov || {}; S.mode = d.mode || S.mode;
  const moves = cleanMoves((d.moves || []).filter(m => P[m.in] && P[m.out] && GWS.includes(m.gw)));
  const sc = scoreMoves(moves, d.solved || null), w0 = sc.weeks[0], base = scoreMoves([]);   // with its saved lineups, as Transfer paths scores it
  const mult = {}; w0.team.xi.forEach(i => mult[i] = 1); mult[w0.team.cap] = 2;
  const out = { name: d.name, moves, tot: sc.tot, gain: gainVsNone(sc, base), w0: w0.team.pts, cap: w0.team.cap,
    hits: sc.weeks.reduce((a, w) => a + w.hits, 0), ftLeft: sc.ftLeft, spread: spreadVsField(mult, PG[0]), mode: d.mode, bank: w0.bank };
  SB.ov = keep.ov; S.mode = keep.mode;
  return out;
}
// Saved plans (drafts), one card each so they read without sideways scrolling in the tools column (a table there was
// about 580px wide in a 300px column at every width): the active plan first (with Undo), then up to 3 drafts, each
// with the same figures in the same order and the best figure among them in green (and "(best)" for screen readers). A saved plan the active one matches (same moves,
// strategy, captain and bench choices and lineups, tpaths.js samePath) is marked Active. "Make active" replaces the
// active plan with it and switches to the strategy it was saved with (activatePlan); Undo brings the old plan back.
function draftIsActive(d) {
  const saved = completePlan(d);
  saved.moves = cleanMoves(saved.moves.filter(m => P[m.in] && P[m.out] && GWS.includes(m.gw)));
  return samePath(saved, completePlan());
}
function draftsHTML() {
  const ds = getDrafts();
  const cur = draftSummary({ name: "Active plan", moves: SB.moves, ov: SB.ov, mode: S.mode, solved: SB.solved });
  const act = ds.map(draftIsActive);
  const cols = [cur, ...ds.map(draftSummary)];
  const best = (f, dir = 1) => Math.max(...cols.map(c => dir * f(c)));
  const rows = [
    ["Projected points", c => c.tot, f1], ["vs no transfers", c => c.gain, sgn], [`GW${PG[0]} points`, c => c.w0, f1],
    ["Hits", c => c.hits, x => x ? "−" + 4 * x : "0", -1], ["FT left at the end", c => c.ftLeft, x => x],
    [term("spread", "Spread vs field"), c => c.spread ?? 0, x => "±" + f1(x), -1],
  ];
  return `<div class="bar"><h3>Drafts</h3><span class="tag">${ds.length}/3 saved</span></div>
    <p class="note" style="margin-top:0">Save versions of your plan as drafts (say a template one, a differential one and a roll) and compare them over ${PG.length} GWs. <b>Make active</b> makes a draft your active plan; This week and Rivals then follow it, and Undo brings the old plan back. Saving never changes your active plan.</p>
    <div class="filters" style="margin:0 0 10px"><input id="draftName" maxlength="24" placeholder="Name this version, e.g. Differential" aria-label="Draft name" style="flex:1 1 180px;min-width:0">
      <button class="btn primary" data-draftsave="1" ${ds.length >= 3 ? "disabled" : ""}>Save active plan</button></div>
    ${ds.length >= 3 ? '<p class="note">3 drafts saved: delete one to save another.</p>' : ""}
    ${cols.length > 1 ? '<p class="note" style="margin:0 0 8px">Green marks the best figure among your plans.</p>' : ""}
    <div class="drcards">${cols.map((c, k) => {
      const d = k ? ds[k - 1] : null, on = k ? act[k - 1] : true;
      const metrics = rows.map(([l, fn, fmt, dir]) => { const top = new Set(cols.map(fn)).size > 1 && (dir || 1) * fn(c) === best(fn, dir || 1);   // a tie everywhere marks nothing
        return `<div><dt>${l}</dt><dd class="${top ? "up" : ""}">${fmt(fn(c))}${top ? '<span class="sr"> (best)</span>' : ""}</dd></div>`; }).join("");
      return `<section class="drcard${k ? "" : " cur"}${on && k ? " on" : ""}" aria-labelledby="drh-${k}">
        <div class="drcard-h"><h4 id="drh-${k}">${k ? esc(c.name) : `Active plan: ${esc(planName())}`}</h4>${k ? (on ? '<span class="pill mut">Active</span>' : '<span class="pill mut">Saved</span>') : '<span class="pill good">In use</span>'}</div>
        <p class="drcard-s">${d?.from ? `From ${esc(d.from)}` : k ? "Saved draft" : "Rivals and Chips use it"}</p>
        <dl class="drcard-m">${metrics}</dl>
        <p class="drcard-mv"><b>GW${PG[0]} captain</b> ${esc(P[c.cap]?.name || "–")}</p>
        <p class="drcard-mv"><b>Moves</b> ${c.moves.length ? c.moves.map(m => `GW${m.gw} ${esc(P[m.out].name)} → ${esc(P[m.in].name)}`).join(" · ") : "None"}</p>
        ${k ? `<div class="acts"><button class="btn" data-plan-review="${k - 1}">What changed?</button>${on ? '<span class="dr-on">This is your active plan</span>' : `<button class="btn primary" data-draftload="${k - 1}" aria-label="Make ${esc(d.name || "this draft")} your active plan">Make active</button>`}<button class="btn" data-draftdel="${k - 1}" aria-label="Delete ${esc(d.name || "draft")}">Delete</button></div>` : SB.prev ? `<div class="acts"><button class="btn sm" data-undoplan="1">Undo last change</button></div>` : ""}
      </section>`;
    }).join("")}</div>`;
}
// My team tab: Optimise, your moves, the pitch, and the other plans, suggestions, captains and drafts folds. The page shell and the view tabs
// live in vPlanner (views/planner-views.js).
// Order: Optimise with its options folded, the gameweeks, the squad, then your moves with the gain. Every figure is
// sandboxSummary's, the one Home and Compare use.
const PE = { weeks: false, edit: false };   // which folds are open (this visit only)
// The editor's tools (Other plans, Transfer suggestions, Captains, Drafts; Optimise's Options is one too) are folds beside the pitch. A fold is
// open if you opened it this visit (PT), else if a link asked for it (S.ptab, which shortcuts like Home's
// "Compare captains" set). Each tool keeps its own panel; its heading tag moves into the fold's summary (ptFold).
const PT = {};
const PTOOLS = [["others", "Other plans"], ["suggest", "Transfer suggestions"], ["captains", "Captains"], ["drafts", "Drafts"]];

// Editing My team (FL-368; the Build tab until then): the pitch as fpl.team and the official app do it. Take players
// out, pick others or let Fill do it, then one Save. In memory only until saved, so SB.moves, Drafts, This week and
// Rivals stay untouched until then. My team shows the draft while it differs from the plan (rbDirty), and itself otherwise.
const RB = {
  active: false, gw: null, base: [], slots: [], history: [], future: [],
  view: "draft", sel: null, team: "ALL", q: "", sort: "xp", aff: false, busy: false, msg: "", bank0: 0, plan: [], key: "",
  wc: false,    // "Play Wildcard instead" pressed: pinned only when the draft is saved
  ask: null,    // the gameweek you tried to open with unsaved changes
};
// RB.base is the squad and RB.bank0 the bank you start gameweek RB.gw with, BEFORE that week's
// planned transfers; the draft opens on the squad after them. So the transfer count, hits and bank are the whole week's,
// not the draft's own moves on top of the plan's (FL-363: Optimise used to add 4 moves to a week that already had 3).
// RB.plan is the active plan's squad that week, RB.key the team, gameweek and plan it came from: when the plan changes
// elsewhere (Optimise, Undo, Compare, a new gameweek) the draft restarts from it, and says so if you had unsaved changes.
const rbKey = () => `${sbKey()}|${mvKey(SB.moves)}`;
const rbOther = g => SB.moves.filter(m => m.gw !== g);
const rbSnap = () => RB.slots.map(s => ({ ...s }));
const rbIds = () => RB.slots.map(s => s.id).filter(Boolean);
// unsaved changes: a gap, or a player your plan doesn't have that week
const rbDirty = () => RB.active && RB.slots.some(s => !s.id || !RB.plan.includes(s.id));
function rbPush() {
  RB.history.push(rbSnap());
  if (RB.history.length > 40) RB.history.shift();
  RB.future = []; RB.msg = ""; RB.ask = null;
}
function rbSellVal(id, g) {
  const own = RB.base.includes(id) && D.squad.some(s => s.id === id) && !movesFor(g, rbOther(g), SB.chips || {}).some(m => m.in === id);
  return own ? sellPrice(id) : P[id].price;
}
function startRebuild(g) {
  const wk = scoreMoves(SB.moves).weeks.find(w => w.gw === g);
  if (!wk) return;
  RB.active = true;
  RB.gw = g;
  RB.base = squadAt(g, rbOther(g), SB.chips || {});
  RB.bank0 = bankAt(g, rbOther(g), SB.chips || {});
  RB.plan = wk.sq.slice();
  RB.key = rbKey();
  RB.slots = [
    ...wk.team.xi.map(id => ({ pos: P[id].pos, id, bench: false })),
    ...wk.team.bench.map(id => ({ pos: P[id].pos, id, bench: true })),
  ];
  RB.history = [];
  RB.future = [];
  RB.view = "draft";
  RB.sel = null;
  RB.msg = "";
  RB.wc = false;
  RB.ask = null;
}
// Before each drawing of My team: with nothing unsaved the draft is the plan on screen (its lineup may have moved); an
// unsaved one is kept while the plan and gameweek under it are the same, and restarted, saying so, when they aren't or
// when one of its players has left the data.
function rbSync() {
  const g = SB.gw, dirty = rbDirty(), same = RB.active && RB.gw === g && RB.key === rbKey() && rbIds().every(i => P[i]);
  if (same && (dirty || RB.busy)) { if (SB.sel && !rbIds().includes(SB.sel)) SB.sel = null; return; }
  const msg = same ? RB.msg : dirty ? `Your plan or gameweek changed, so your unsaved GW${RB.gw} changes were dropped.` : "";
  startRebuild(g);
  RB.msg = msg;
}
function rbUndo() {
  if (!RB.history.length) return false;
  RB.future.push(rbSnap());
  RB.slots = RB.history.pop();
  RB.sel = null;
  RB.view = "draft";
  RB.msg = "";
  return true;
}
function rbRedo() {
  if (!RB.future.length) return false;
  RB.history.push(rbSnap());
  RB.slots = RB.future.pop();
  RB.sel = null;
  RB.view = "draft";
  RB.msg = "";
  return true;
}
function rbBank() {
  if (!RB.active) return bankAt(SB.gw);
  const g = RB.gw;
  const baseSet = new Set(RB.base);
  const curIds = rbIds();
  const curSet = new Set(curIds);
  let b = RB.bank0;
  RB.base.forEach(id => { if (!curSet.has(id)) b += rbSellVal(id, g); });
  curIds.forEach(id => { if (!baseSet.has(id)) b -= P[id].price; });
  return Math.round(b * 10) / 10;
}
function rbDiff() {
  const baseSet = new Set(RB.base);
  const curIds = rbIds();
  const curSet = new Set(curIds);
  const outs = RB.base.filter(id => !curSet.has(id));
  const ins = curIds.filter(id => !baseSet.has(id));
  const empty = RB.slots.filter(s => !s.id).length;
  const cc = clubCounts(curIds);
  const over = Object.entries(cc).filter(([, n]) => n > 3).map(([tid]) => T[tid].short);
  const bank = rbBank();
  // week: every transfer this gameweek (what FPL counts); movesCount: how far the draft is from your active plan
  const planSet = new Set(RB.plan);
  const movesCount = Math.max(RB.plan.filter(id => !curSet.has(id)).length, curIds.filter(id => !planSet.has(id)).length);
  const valid = empty === 0 && bank >= -0.001 && over.length === 0 && outs.length === ins.length && movesCount > 0;
  return { outs, ins, empty, cc, over, bank, valid, movesCount, week: Math.max(outs.length, ins.length) };
}
// the chips the draft would be saved with: yours, or the Wildcard this week in place of any other chip on it
const rbChips = () => RB.wc ? { ...Object.fromEntries(Object.entries(SB.chips || {}).filter(([, x]) => x !== RB.gw)), wildcard: RB.gw } : SB.chips || {};
// this week as the draft counts it: its chip, whether transfers are free, and the hits
function rbWeek(wk, diff) {
  const chip = chipAt(RB.gw, rbChips()), free = chip === "wildcard" || chip === "freehit";
  return { chip, free, hits: free ? 0 : Math.max(0, diff.week - wk.ft) };
}
function rbXp(slots, g, chip) {
  const filled = slots.map(s => s.id).filter(Boolean);
  if (filled.length === 15) {
    const team = bestXI(filled, g, {});
    const extra = chip === "bboost" ? team.bench.reduce((a, i) => a + xpg(i, g), 0)
      : chip === "3xc" && team.cap ? xpg(team.cap, g) : 0;
    return team.pts + extra;
  }
  const xi = slots.filter(s => !s.bench && s.id).map(s => s.id);
  const cap = xi.slice().sort((a, b) => xpg(b, g) - xpg(a, g))[0];
  let tot = xi.reduce((a, id) => a + xpg(id, g), 0) + (cap ? xpg(cap, g) * (chip === "3xc" ? 2 : 1) : 0);
  if (chip === "bboost") tot += slots.filter(s => s.bench && s.id).reduce((a, s) => a + xpg(s.id, g), 0);
  return tot;
}
// who a slot's gap or signing stands in for: the player you had there, not a signing you tried and took out again
const rbWas = s => (s.was && !RB.base.includes(s.id) ? s.was : s.id);
function rbClearAll() {
  if (!RB.active) startRebuild(SB.gw);
  rbPush();
  RB.slots.forEach(s => { if (s.id) s.was = rbWas(s); s.id = null; });
  RB.sel = 0;
  RB.view = "draft";
}
function rbRemoveSlot(idx) {
  const s = RB.slots[idx];
  if (!s || !s.id) return;
  rbPush();
  s.was = rbWas(s);
  s.id = null;
  RB.sel = idx;
  RB.view = "draft";
}
function rbAddPlayer(pid) {
  const p = P[pid];
  if (!p) return false;
  if (!RB.active || RB.gw !== SB.gw) startRebuild(SB.gw);
  if (RB.slots.some(s => s.id === pid)) return false;
  const idx = (RB.sel != null && RB.slots[RB.sel] && !RB.slots[RB.sel].id && RB.slots[RB.sel].pos === p.pos)
    ? RB.sel
    : RB.slots.findIndex(s => !s.id && s.pos === p.pos);
  if (idx < 0) return false;
  if ((clubCounts(rbIds())[p.team] || 0) >= 3) return false;
  rbPush();
  RB.slots[idx].id = pid;
  const nextEmpty = RB.slots.findIndex(s => !s.id);
  RB.sel = nextEmpty >= 0 ? nextEmpty : null;
  RB.view = "draft";
  return true;
}
// Swap one player for another in one step (one Undo). Money isn't checked: going over budget is shown, with the swaps
// that fix it, and can't be saved. Returns why it can't be done, or "" when it was.
function rbSwap(out, inn) {
  const i = RB.slots.findIndex(s => s.id === out), po = P[out], pi = P[inn];
  if (i < 0 || !pi) return "He isn't in the team you're editing.";
  if (po.pos !== pi.pos) return `${pi.name} is a ${pi.pos}; drop him on a ${pi.pos}.`;
  if (rbIds().includes(inn)) return `${pi.name} is already in your team.`;
  const n = clubCounts(rbIds().filter(x => x !== out))[pi.team] || 0;
  if (n >= 3) return `You'd have ${n + 1} players from ${T[pi.team].name}: FPL allows 3.`;
  rbPush();
  RB.slots[i].was = rbWas(RB.slots[i]);
  RB.slots[i].id = inn;
  RB.sel = null;
  RB.view = "draft";
  return "";
}
function rbAutoFill(push = true) {
  if (!RB.active) return;
  const g = RB.gw, H = planLeft(g);
  const emptyIdxs = RB.slots.map((s, i) => [s, i]).filter(([s]) => !s.id);
  if (!emptyIdxs.length) return;
  if (push) rbPush();
  const minPriceByPos = {};
  ["GKP", "DEF", "MID", "FWD"].forEach(pos => {
    const ps = D.players.filter(p => p.pos === pos && p.ok !== false && !SB.rules.banned.includes(p.id));
    minPriceByPos[pos] = ps.length ? Math.min(...ps.map(p => p.price)) : 4.0;
  });
  const owned = new Set(RB.slots.map(s => s.id).filter(Boolean));
  const cc = clubCounts([...owned]);
  emptyIdxs.forEach(([s], k) => {
    const reserve = emptyIdxs.slice(k + 1).reduce((a, [rem]) => a + (minPriceByPos[rem.pos] || 4.0), 0);
    const maxP = rbBank() - reserve;
    const pool = D.players.filter(p => p.pos === s.pos && !owned.has(p.id) && p.ok !== false
      && !SB.rules.banned.includes(p.id) && (cc[p.team] || 0) < 3);
    const pick = pool.filter(p => p.price <= maxP + 1e-9).sort((a, b) => xpFrom(b.id, g, H) - xpFrom(a.id, g, H))[0]
      || pool.sort((a, b) => a.price - b.price)[0];
    if (pick) {
      s.id = pick.id;
      owned.add(pick.id);
      cc[pick.team] = (cc[pick.team] || 0) + 1;
    }
  });
  RB.sel = null;
  RB.view = "draft";
}
// What the solver is asked for when a draft has open slots (Fill): the players still in the draft are kept and the ones
// you took out aren't bought back. All 15 cleared: nothing is kept or barred, so it's the best team your free transfers
// (or a Wildcard or Free Hit) allow. More changes than free transfers: solved as free moves, because you chose to make
// them; the hits are counted and shown before you save. A Free Hit lasts one week, so only that week is planned.
function rbFillSpec(wk, g) {
  const kept = RB.slots.map(s => s.id).filter(Boolean), base = new Set(RB.base), all = !kept.length;
  const removed = all ? [] : RB.plan.filter(id => !kept.includes(id));   // the plan's signings too; a player the plan sold may come back
  const week = 15 - kept.filter(id => base.has(id)).length;
  const freeChip = wk.chip === "wildcard" || wk.chip === "freehit";
  const free = freeChip || (!all && week > wk.ft);
  const chips = Object.fromEntries(Object.entries(SB.chips || {}).filter(([k, x]) => x !== g || !free));
  if (free) { delete chips.freehit; chips.wildcard = g; }
  return {
    rules: { ...SB.rules, bookings: [], locked: [...new Set([...SB.rules.locked.filter(i => !removed.includes(i)), ...kept])],
      banned: [...new Set([...SB.rules.banned.filter(i => !kept.includes(i)), ...removed])] },
    chips, gws: wk.chip === "freehit" ? [g] : PG.filter(x => x >= g), ft0: wk.ft,
    maxMovesWeek: all ? null : Math.max(D.plan_rules?.max_moves_week ?? 0, week), skipProfitRule: !all, fewest: all, poolExtra: kept,
  };
}
async function rbFill() {
  if (RB.busy || SOLVE.busy) return;
  if (!RB.active || RB.gw !== SB.gw) startRebuild(SB.gw);
  const g = RB.gw, row = scoreMoves(SB.moves).weeks.find(w => w.gw === g), wk = { ...row, chip: chipAt(g, rbChips()) }, gaps = rbDiff().empty;
  if (!gaps) return;
  const sq0 = RB.base.slice(), draft = JSON.stringify(rbSnap()), scope = sbKey();
  RB.busy = SOLVE.busy = true; SOLVE.at = performance.now(); RB.msg = ""; RB.sel = null; SB.sel = null; render(); setTimeout(solveTick, 500);
  const word = `${gaps} open slot${gaps === 1 ? "" : "s"}`;
  try {
    const res = await optimiseMoves("balanced", { ...rbFillSpec(wk, g), squad: sq0, sell: Object.fromEntries(sq0.map(id => [id, rbSellVal(id, g)])), bank: RB.bank0, status: m => { SOLVE.msg = m; } });
    if (scope !== sbKey() || draft !== JSON.stringify(rbSnap())) throw new Error("the draft changed meanwhile");
    const next = sq0.slice();
    res.moves.filter(m => m.gw === g).forEach(m => { const i = next.indexOf(m.out); if (i >= 0) next[i] = m.in; });
    const team = bestXI(next, g, {});
    rbPush();
    RB.slots = [...team.xi.map(id => ({ pos: P[id].pos, id, bench: false })), ...team.bench.map(id => ({ pos: P[id].pos, id, bench: true }))];
    RB.sel = null; RB.view = "draft";
    RB.msg = `Filled ${word} with the best players for the money over ${planSpan(g)}.`;
  } catch (e) {
    if (e.message === "stopped") RB.msg = "Stopped. The draft hasn't changed.";
    else if (/draft changed/.test(e.message)) RB.msg = "You changed the draft while it was working, so nothing was filled. Try again.";
    else {
      // no legal answer from the solver (or it failed): say so, and fill by projected points instead
      rbAutoFill(true);
      RB.msg = `The optimiser couldn't complete this draft (${e.message || e}), so ${word} went to the highest projected players who fit. Check it before you save.`;
    }
    toast(RB.msg);   // on a phone the line above the pitch can be out of sight
  }
  RB.busy = SOLVE.busy = false; SOLVE.msg = ""; render();
}
// The whole plan if the draft held these 15 players: this gameweek's transfers become exactly theirs (none, if you put
// everyone back), later moves stay when they still work and are dropped (`lost`) when they don't. Review and Save both
// use it, so the gain shown is the gain saved. null when they can't be paired up by position.
function rbPlanned(ids = rbIds()) {
  const g = RB.gw, chips = rbChips(), outs = RB.base.filter(i => !ids.includes(i)), by = {};
  outs.forEach(i => { (by[P[i].pos] ||= []).push(i); });
  const pairs = ids.filter(i => !RB.base.includes(i)).map(inn => ({ gw: g, out: by[P[inn].pos]?.shift(), in: inn }));
  if (pairs.some(m => !m.out) || pairs.length !== outs.length) return null;
  const moves = cleanMoves([...rbOther(g), ...pairs], chips), later = mv => mv.filter(m => m.gw > g).length;
  return { pairs, chips, moves, lost: later(SB.moves) - later(moves) };
}
const rbLost = n => `${n} later move${n === 1 ? "" : "s"} no longer fit${n === 1 ? "s" : ""}, so ${n === 1 ? "it" : "they"}`;
// Save the draft. Returns how many transfers the week now has, or false when the draft can't be saved.
function rbConfirm() {
  if (!RB.active || !rbDiff().valid) return false;
  const g = RB.gw, plan = rbPlanned();
  if (!plan) return false;
  const n = plan.pairs.length;
  editPlan(() => { SB.chips = cleanChips(plan.chips); SB.moves = plan.moves; });
  startRebuild(g);
  RB.msg = `Saved: ${n || "no"} transfer${n === 1 ? "" : "s"} in GW${g}.${plan.lost ? ` ${rbLost(plan.lost)} ${plan.lost === 1 ? "was" : "were"} dropped.` : ""}`;
  return n;
}
// "Replace in plan" on a player (his panel, the Players page): opens him in My team, on the plan. Unsaved changes are
// kept: he is picked out in the draft instead, or you're told he isn't in it.
function planReplace(id) {
  S.pview = "edit"; RB.q = ""; RB.team = "ALL"; RB.sel = null;
  if (!rbDirty()) { TEAM.on = false; SB.sel = id; SB.gw = PG[0]; }
  else { SB.gw = RB.gw; SB.sel = rbIds().includes(id) ? id : null; RB.view = "draft"; if (!SB.sel) toast(`${P[id].name} isn't in the team you're editing. Save or cancel those changes first.`); }
  setView("planner");
}
// one column: the pitch is above everything, so the player lists open as a sheet over the page (views.css, same width)
const plPhone = () => typeof innerWidth === "number" && innerWidth <= 1000;
const rbMoney = v => v < -0.001 ? "−" + money(-v) : money(Math.max(0, v));
/* ---------- players to bring in ---------- */
// one tag a player, so the list stays quick to read: his set-piece duty (the first of them; hover for the rest), else
// the first of his other tags. All of them are in his panel
function rbTag(p) {
  const t = spTag(p) || playerTagList(p)[0];
  return t ? `<span class="ptags"><span class="ptag t-${t[0]}" title="${esc(t[2])}">${t[1].split(" · ")[0]}</span></span>` : "";
}
// out: a player still in the team, and each row swaps with him, his sale already in the money. Without it the rows fill
// the gap you tapped, or any gap. Players you can't afford are listed, saying how much you're short.
function rbMarket(g, out) {
  const slots = RB.slots.map(s => s.id === out ? { ...s, id: null } : s), ids = slots.map(s => s.id).filter(Boolean), owned = new Set(ids);
  const bank = Math.round((rbBank() + (out ? rbSellVal(out, g) : 0)) * 10) / 10, cc = clubCounts(ids), H = planLeft(g);
  const gap = !out && RB.sel != null && !RB.slots[RB.sel]?.id ? RB.slots[RB.sel] : null, pos = out ? P[out].pos : gap ? gap.pos : "ALL";
  const q = (RB.q || "").trim().toLowerCase(), open = p => slots.some(s => !s.id && s.pos === p);
  const from = out || gap?.was, base = from ? xpFrom(from, g, H) : null;
  const list = D.players.filter(p => !owned.has(p.id) && p.id !== out && p.ok !== false && (pos === "ALL" ? open(p.pos) : p.pos === pos)
    && (RB.team === "ALL" || String(p.team) === String(RB.team)) && (!RB.aff || p.price <= bank + 1e-9)
    && (!q || `${p.name} ${p.full || ""} ${T[p.team].short} ${T[p.team].name}`.toLowerCase().includes(q)))
    .map(p => ({ p, v: xpFrom(p.id, g, H), x1: xpg(p.id, g) }))
    .sort((a, b) => RB.sort === "price" ? a.p.price - b.p.price || b.v - a.v : RB.sort === "gw" ? b.x1 - a.x1 || b.v - a.v : b.v - a.v).slice(0, 40);
  const clubs = Object.values(T).sort((a, b) => a.short.localeCompare(b.short)), byGw = RB.sort === "gw";
  const opt = (v, l) => `<option value="${v}" ${RB.sort === v ? "selected" : ""}>${l}</option>`;
  return `<div class="filters rb-filt"><input type="search" id="rbq" value="${esc(RB.q)}" placeholder="Search" aria-label="Search players">
      <select id="rbteam" class="sel" aria-label="Club"><option value="ALL">All clubs</option>${clubs.map(c => `<option value="${c.id}" ${String(RB.team) === String(c.id) ? "selected" : ""}>${esc(c.short)}</option>`).join("")}</select>
      <select id="rbsort" class="sel" aria-label="Sort by">${opt("xp", `xP next ${H}`)}${opt("gw", `xP GW${g}`)}${opt("price", "Price")}</select></div>
    <div class="rb-sub"><label class="rb-aff"><input type="checkbox" id="rbaff" ${RB.aff ? "checked" : ""}> Only players I can afford</label><span>${rbMoney(bank)} to spend</span></div>
    <div class="rb-list">${list.map(({ p, v, x1 }) => {
      const full = (cc[p.team] || 0) >= 3, short = p.price - bank;
      return `<div class="rb-row" ${out ? `data-cand="${p.id}"` : ""}><div class="rb-who"><button type="button" class="pname linkish" data-p="${p.id}">${esc(p.name)}</button> <span class="muted">${T[p.team].short}${pos === "ALL" ? " · " + p.pos : ""}</span>${rbTag(p)}<small>${GWS.filter(x => x >= g).slice(0, 3).map(x => fxFor(p.team, x).map(oppTxt).join("+") || "–").join(", ")}</small></div>
        <div class="rb-n"><b>${f1(byGw ? x1 : v)}</b><small>${byGw || base == null ? `${byGw ? `GW${g}` : `${H}-GW`} xP` : `<span class="${v > base ? "up" : "down"}">${sgn(v - base)}</span>`}</small></div>
        <div class="rb-n"><b>${money(p.price)}</b><small class="${short > 0.001 ? "down" : ""}">${short > 0.001 ? `${money(short)} short` : `${money(Math.max(0, -short))} left`}</small></div>
        <button type="button" class="btn sm" ${out ? `data-rbswap="${p.id}"` : `data-rbadd="${p.id}"`} ${full ? "disabled" : ""} aria-label="${full ? `You already have 3 from ${esc(T[p.team].name)}` : out ? `Swap in ${esc(p.name)} for ${esc(P[out].name)}` : `Add ${esc(p.name)}`}">${full ? "3 owned" : out ? "Swap in" : "Add"}</button></div>`;
    }).join("") || `<p class="muted">No players match.</p>`}</div>`;
}
/* ---------- the draft on screen ---------- */
// every gap filled: what you changed and, week by week, whether it beats the plan you have now
function rbReview(g, diff) {
  const nm = i => esc(P[i].name), cur = rbIds(), next = rbPlanned(), now = sandboxSummary(), legal = diff.valid, by = {};
  RB.plan.filter(i => !cur.includes(i)).forEach(i => (by[P[i].pos] ||= []).push(i));
  const pairs = cur.filter(i => !RB.plan.includes(i)).map(i => [by[P[i].pos]?.shift(), i]).filter(([o]) => o);
  const list = `<div class="moves">${pairs.map(([o, i]) => `<div class="move"><span class="out">▼ ${nm(o)}</span><span class="in">▲ ${nm(i)}</span></div>`).join("")}</div>`;
  if (!next) return `<div class="panel rb-side rb-review"><div class="bar"><h3>Your changes</h3></div>${list}</div>`;
  const sc = scoreMoves(next.moves, null, next.chips), net = w => w.team.pts - 4 * w.hits, cls = x => x > 0.05 ? "up" : x < -0.05 ? "down" : "";
  const gain = gainVsNone(sc, baseScore()) - now.gain;
  const later = sc.weeks.filter(w => w.gw > g && (w.bank < 0 || w.over.length)).map(w => `GW${w.gw}: ${w.bank < 0 ? `over budget by ${money(-w.bank)}` : `more than 3 from ${w.over.join(", ")}`}`);
  const table = `<table class="rb-tbl"><thead><tr><th>Team xP</th><th class="n">Now</th><th class="n">After</th><th class="n">Diff</th></tr></thead><tbody>${sc.weeks.map((w, k) => { const a = net(now.weeks[k]), b = net(w); return `<tr><td>GW${w.gw}</td><td class="n">${f1(a)}</td><td class="n"><b>${f1(b)}</b></td><td class="n ${cls(b - a)}">${sgn(b - a)}</td></tr>`; }).join("")}</tbody></table>`;
  return `<div class="panel rb-side rb-review"><div class="bar"><h3>Your changes</h3></div>
    ${legal ? `<p class="rb-gain"><b class="${cls(gain)}">${sgn(gain)}</b> <span class="muted">on ${SB.moves.length ? "your plan" : "keeping your team"} over ${PG.length} GWs, counting hits and banked transfers</span></p>` : ""}
    ${list}
    ${next.lost ? `<p class="rb-warn">${rbLost(next.lost)} will be dropped when you save.</p>` : ""}
    ${legal && later.length ? `<p class="rb-warn">${later.join(". ")}. You can still save and fix that week later.</p>` : ""}
    ${!legal ? "" : plPhone() ? `<details class="pe-fold"><summary>Week by week</summary>${table}</details>` : `<div class="rb-wk">${table}</div>`}
    ${rbSwapsHTML(g, diff, { sc, gain, now: now.gain, legal })}</div>`;
}
// One more swap. For each player in the draft, the best replacement the money allows, scored as the whole plan is (hits
// and banked transfers counted), so tapping Swap moves the gain by the figure shown. A swap that would cost a hit is
// never suggested. Over budget or over 3 from a club: the swaps that put that right, with the gain you'd end up with.
// Putting back a player you just took out isn't suggested: that's Undo.
// Locked and "never pick" players are left alone, and only players with no flag are suggested.
function rbSwapsHTML(g, diff, r) {
  const ids = rbIds(), bank = diff.bank, H = planLeft(g), hits = sc => sc.weeks.find(w => w.gw === g).hits, used = new Set();
  const fixClub = i => !diff.over.length || diff.over.includes(T[P[i].team].short);
  const rows = ids.filter(o => !SB.rules.locked.includes(o) && fixClub(o)).flatMap(o => {
    const room = bank + rbSellVal(o, g), i = D.players.filter(p => p.pos === P[o].pos && !ids.includes(p.id) && !RB.plan.includes(p.id) && p.ok !== false && p.status === "a"
      && !SB.rules.banned.includes(p.id) && p.price <= room + 1e-9 && (diff.cc[p.team] || 0) - (P[o].team === p.team ? 1 : 0) < 3)
      .sort((a, b) => xpFrom(b.id, g, H) - xpFrom(a.id, g, H))[0];
    const plan = i && rbPlanned(ids.map(x => x === o ? i.id : x));
    if (!plan) return [];
    const sc = scoreMoves(plan.moves, null, plan.chips), gain = gainVsNone(sc, baseScore()) - r.now;
    if (r.legal && (hits(sc) > hits(r.sc) || gain - r.gain <= 0.05)) return [];
    return [{ o, i: i.id, v: r.legal ? gain - r.gain : gain, left: room - i.price }];
  }).sort((a, b) => b.v - a.v).filter(x => !used.has(x.i) && used.add(x.i)).slice(0, r.legal ? 5 : 8);
  const row = (who, sub, n, nsub, act) => `<div class="rb-row rb-sw"><div class="rb-who">${who}<small>${sub}</small></div><div class="rb-n">${n}<small>${nsub}</small></div>${act}</div>`;
  const swaps = rows.length ? `<div class="rb-list">${rows.map(x => row(`${esc(P[x.o].name)} → <b>${esc(P[x.i].name)}</b>`, `${money(Math.max(0, x.left))} left`,
    `<b class="${x.v > 0.05 ? "up" : x.v < -0.05 ? "down" : ""}">${sgn(x.v)}</b>`, r.legal ? "more" : "in total", `<button type="button" class="btn sm" data-rbpair="${x.o}:${x.i}" aria-label="Swap ${esc(P[x.o].name)} for ${esc(P[x.i].name)}">Swap</button>`)).join("")}</div>`
    : `<p class="note" style="margin:0">${r.legal ? "No other single swap adds points without a hit." : "No single swap does it. Take two players out."}</p>`;
  if (r.legal) return `<h4 class="rb-h4">Next best swaps</h4>${swaps}`;
  const outs = ids.filter(fixClub).sort((a, b) => rbSellVal(b, g) - rbSellVal(a, g));
  return `<div class="rb-fix"><h4 class="rb-h4">${diff.bank < -0.001 ? "Swaps that make it affordable" : "Swaps that put it right"}</h4>${swaps}
    <h4 class="rb-h4">Or take someone out</h4><div class="rb-list">${outs.map(i => row(`${esc(P[i].name)} <span class="muted">${P[i].pos}</span>`, `${f1(xpFrom(i, g, H))} xP over ${H} GW${H === 1 ? "" : "s"}`,
      `<b>${money(rbSellVal(i, g))}</b>`, "sells for", `<button type="button" class="btn sm" data-rbout="${i}" aria-label="Take out ${esc(P[i].name)}">Take out</button>`)).join("")}</div></div>`;
}
function plannerDraft() {
  const g = SB.gw, wk = sandboxSummary().weeks.find(w => w.gw === g), diff = rbDiff(), busy = SOLVE.busy;
  const { chip, free, hits } = rbWeek(wk, diff), known = Number.isInteger(D.manager.free_transfers);
  const nm = i => esc(P[i].name), real = RB.view === "real";
  // one main button, always the next step: fill the gaps, then save. The phone's bar has the same one in fewer words
  const main = short => busy ? solveBusy()
    : diff.empty ? `<button type="button" class="btn primary opt-go" data-rbfill="1">Fill ${diff.empty === 15 ? "the team" : `${diff.empty} gap${diff.empty === 1 ? "" : "s"}`}${short ? "" : " for me"}</button>`
    : `<button type="button" class="btn primary opt-go" data-rbconfirm="1" ${diff.valid ? "" : "disabled"}>Save${short ? "" : " to my plan"}${hits ? ` (−${4 * hits})` : ""}</button>`;
  const ask = `<span class="rb-ask">${diff.valid ? `<button type="button" class="btn sm" data-rbleave="save">Save</button>` : ""}<button type="button" class="btn sm" data-rbleave="drop">Throw away</button><button type="button" class="btn sm" data-rbleave="stay">Keep editing</button></span>`;
  const why = diff.over.length ? `More than 3 players from ${diff.over.join(", ")}` : diff.bank < -0.001 ? `${money(-diff.bank)} over budget` : "";
  const say = RB.ask ? `<b>GW${g} has unsaved changes.</b> <span class="rb-wideonly">${ask}</span>`
    : busy ? "Finding the best players for the money. Usually 5 to 20 seconds."
    : why ? `<b class="down">${why}.</b> ${RB.msg ? esc(RB.msg) : `Take someone else out, or pick ${diff.over.length ? "from another club" : "a cheaper player"}.`}`
    : RB.msg ? esc(RB.msg)
    : diff.empty ? "<b>Pick a player for each gap</b>, or let it fill them for you."
    : `<b>Not saved yet.</b> ${TEAM.plan && !SB.auto ? "Saving replaces the plan you saved before. Undo brings it back." : "Your plan changes when you press Save."}`;
  const kpi = (l, v, c = "") => `<span class="opt-k"><small>${l}</small><b class="${c}">${v}</b></span>`;
  // no free-transfer count in the data: say so rather than show a hit that may not be there
  const kpis = `<div class="opt-ks">${kpi("Bank", rbMoney(diff.bank), diff.bank < -0.001 ? "down" : "")}${kpi("Transfers", free ? `${diff.week} free` : `${diff.week} of ${known ? wk.ft : "?"}`)}${kpi("Hit", !known && !free ? "?" : hits ? `−${4 * hits}` : "None", hits ? "down" : "")}${kpi(`GW${g} xP`, diff.empty ? "–" : f1(rbXp(RB.slots, g, chip)))}</div>`;
  const wc = RB.wc ? `<button type="button" class="btn sm" data-rbwc="1" aria-pressed="true">Don't play Wildcard</button>`
    : hits && !SB.chips?.wildcard && chipWindow("wildcard", g) ? `<button type="button" class="btn sm" data-rbwc="1" aria-pressed="false">Play Wildcard instead</button>` : "";
  // the phone's bar: what the draft gains sits beside Save, as "Your changes" is below the pitch there
  const plan = diff.valid ? rbPlanned() : null, gain = plan && gainVsNone(scoreMoves(plan.moves, null, plan.chips), baseScore()) - sandboxSummary().gain;
  const barKpis = plan ? kpis.replace(/<\/div>$/, `${kpi(`${PG.length}-GW gain`, sgn(gain), gain > 0.05 ? "up" : gain < -0.05 ? "down" : "")}</div>`) : kpis;
  // the pitch: your draft, or the team you own on FPL with the players the draft sells marked OUT
  const team = real ? bestXI(D.squad.map(s => s.id), g, {}) : null;
  const src = real ? [...team.xi.map(id => ({ pos: P[id].pos, id, bench: false })), ...team.bench.map(id => ({ pos: P[id].pos, id, bench: true }))] : RB.slots;
  const base = new Set(RB.base), ids = new Set(rbIds()), fresh = real ? new Set() : new Set([...ids].filter(i => !base.has(i)));
  const slots = benchSlots(src.filter(s => s.bench).map(s => ({ id: s.id, np: { pos: s.pos } })));
  const slot = ([s, i], k) => {
    if (!s.id) return `<button type="button" class="rb-empty${RB.sel === i ? " on" : ""}" data-rbsel="${i}" aria-pressed="${RB.sel === i}" aria-label="Empty ${s.pos} slot${s.was ? `, ${nm(s.was)} out` : ""}: pick a ${s.pos}"><span class="rb-plus" aria-hidden="true">+</span><span>${s.pos}</span>${s.was ? `<small class="rb-was">${nm(s.was)} out</small>` : ""}</button>`;
    const gone = real && !ids.has(s.id), val = money(rbSellVal(s.id, g));
    return `<span class="rb-slot${gone ? " rb-gone" : ""}">${luCard({ ...projItem(s.id, g, { act: real ? undefined : "sbp", sel: SB.sel, fresh, price: true }), bench: s.bench ? slots[k] : "", cls: s.bench ? "lu-bn" : "" })}${real ? (gone ? `<span class="rb-out">OUT</span>` : "")
      : `<button type="button" class="rb-x" data-rbrem="${i}" aria-label="Take out ${nm(s.id)} (${val} to the bank)" title="Take out: ${val} to the bank"><span aria-hidden="true">✕</span></button>`}</span>`;
  };
  const at = f => src.map((s, i) => [s, i]).filter(([s]) => f(s)), lines = ["GKP", "DEF", "MID", "FWD"].map(pos => at(s => !s.bench && s.pos === pos));
  const most = Math.min(5, Math.max(3, ...lines.map(l => l.length))), gap = RB.sel != null && !RB.slots[RB.sel]?.id ? RB.slots[RB.sel] : null;
  const side = SB.sel ? `<div class="panel rb-side rb-sheet" id="candPanel">${selPanel()}</div>`
    : diff.empty ? `<div class="panel rb-side ${gap ? "rb-sheet" : "rb-wideonly"}" id="rbMarket"><div class="bar"><h3 id="rbMarketH" tabindex="-1">${gap ? `Pick a ${gap.pos}` : "Players to bring in"}</h3>${gap ? `<button type="button" class="btn sm rb-close" data-rbclose="1">Close</button>` : ""}</div>${rbMarket(g)}</div>`
    : rbReview(g, diff);
  return `<section class="panel opt rb-opt" aria-label="Your changes">
    <div class="opt-top"><span class="rb-main">${main()}</span><p class="opt-say" role="status">${say}</p></div>
    <div class="rb-line2">${kpis}<div class="rb-acts">${wc}<button type="button" class="btn sm" data-rbundo="1" ${RB.history.length && !busy ? "" : "disabled"} aria-label="Undo the last change to this draft">Undo</button><button type="button" class="btn sm" data-rbredo="1" ${RB.future.length && !busy ? "" : "disabled"} aria-label="Redo the change to this draft">Redo</button><button type="button" class="btn sm" data-rbdrop="1" ${busy ? "disabled" : ""}>Cancel changes</button></div></div>
  </section>
  <div class="gwsel" role="group" aria-label="Gameweek">${plGwButtons(g, true)}</div>
  <div class="grid2 lu-cols pl-cols">
    <div style="min-width:0;display:grid;gap:10px;align-content:start">
      <div class="bar lu-bar"><div class="seg rb-view-seg" role="group" aria-label="Team shown">
          <button type="button" data-rbview="draft" aria-pressed="${!real}">Draft</button>
          <button type="button" data-rbview="real" aria-pressed="${real}">My FPL team</button></div>${lineupToggle()}</div>
      <div class="pitchwrap lu lu-${S.lineup} lu-r${most} rb-wrap"><div class="pitch" role="group" aria-label="${real ? "Your FPL starting XI" : "Draft starting XI"}">${lines.map(l => `<div class="row">${l.map(slot).join("")}</div>`).join("")}</div>
        <div class="bench lu-bench" role="group" aria-label="${real ? "Your FPL bench" : "Draft bench"}"><span class="lbl">Bench</span>${at(s => s.bench).map(slot).join("")}</div></div>
      ${real ? `<p class="note" style="margin:0">The team you own on FPL today. OUT marks players your draft sells.</p>` : ""}
    </div>
    ${side}
  </div>
  <div class="rb-bar${SB.sel || gap ? " rb-hid" : ""}">${RB.ask ? `<b>GW${g} isn't saved</b>${ask}` : `${barKpis}${why && !diff.empty && !busy ? `<b class="down">${why}</b>` : main(true)}`}</div>`;
}
function ptFold(k, label, html) {
  // the tool's own heading bar (<div class="bar"><h3>…</h3><span class="tag">…</span></div>) is replaced by the
  // fold's summary, its tag shown there; a tool whose markup doesn't start that way is shown whole
  const m = html.match(/^\s*<div class="bar"><h3>[^<]*<\/h3>(?:<span class="tag">([^<]*)<\/span>)?<\/div>/);
  const body = m ? html.slice(m[0].length) : html, cur = m?.[1] || "";
  // Beside your FPL team there are no moves to list, so on a wide screen Other plans is open to fill the column. That
  // isn't you opening it: data-auto stops the first toggle event being remembered (shell/events.js).
  const auto = PT[k] == null && k === "others" && TEAM.on && !S.ptab && typeof innerWidth === "number" && innerWidth > 1000;
  const open = auto || (PT[k] ?? S.ptab === k);
  return `<details class="panel pe-tool" id="pt-${k}" data-ptool="${k}" ${auto ? 'data-auto="1"' : ""} ${open ? "open" : ""}><summary><h3>${label}</h3>${cur ? `<span class="pe-cur">${cur}</span>` : ""}</summary><div class="pt-body">${body}</div></details>`;
}
/* ---------- Optimise: the one button ---------- */
const OPT = { keep: false, res: null };   // keep: build around the moves already in the plan (this visit only)
const optRules = () => [
  SB.rules.locked.length && `${SB.rules.locked.length} kept`, SB.rules.banned.length && `${SB.rules.banned.length} never`,
  (SB.rules.bookings || []).length && `${SB.rules.bookings.length} booked`, OPT.keep && SB.moves.length && "my moves kept",
  ...Object.entries(SB.chips || {}).map(([k, g]) => `${CHIP_SHORT[k]} GW${g}`),
  ...Object.entries(SB.ov).filter(([, o]) => o.cap).map(([g, o]) => `C ${P[o.cap]?.name || "?"} GW${g}`), SB.rules.maxHits === 0 && "no hits"].filter(Boolean);
// The build's recommended plan answers "optimise" straight away when nothing here differs from what the build solved:
// no rules, chips or captains of yours and the same weeks. Anything set, or no plan in the data: null, and it's solved
// in the browser.
function serverBest() {
  const k = recommendedPlan();
  if (!k || optRules().length) return null;
  const w = D.plans[k].weeks.map(x => x.gw);
  return w.length === PG.length && w.every((g, i) => g === PG[i]) ? k : null;
}
// Your own starters and bench order would hide the lineup the optimiser picked, so they're cleared (Undo brings them
// back); captains you set are a rule it works around, so they stay.
function clearLineups() { SB.ov = Object.fromEntries(Object.entries(SB.ov).filter(([, o]) => o.cap || o.vice).map(([g, o]) => [g, { cap: o.cap, vice: o.vice, start: [], bench: [] }])); }
async function optimiseTeam() {
  if (SOLVE.busy) return;
  RB.msg = "";
  const k = serverBest();
  if (!k) return runReplan();
  const plan = D.plans[k], moves = cleanMoves(planMoves(plan).filter(m => P[m.in] && P[m.out]));
  if (moves.length !== planMoves(plan).length) return runReplan();   // a player has left the data: solve again without him
  const was = optBefore();
  setPlan(moves, "plan:" + k, solvedFrom(planScore(plan, moves)));
  optDone(was); render();
}
const optSquads = weeks => JSON.stringify(weeks.map(w => w.sq.slice().sort((a, b) => a - b)));
const optBefore = () => { const { gain, weeks } = sandboxSummary(); return { plan: completePlan(), prev: SB.prev, gain, squads: optSquads(weeks), team: TEAM.on }; };
function optDone(was) {
  clearLineups(); saveSandbox();
  const { gain, weeks } = sandboxSummary();
  // the same squad every week for the same points is the same plan, however the swaps are paired up
  const same = samePath(was.plan, completePlan()) || (Math.abs(gain - was.gain) < 0.05 && optSquads(weeks) === was.squads);
  // nothing changed, so there's nothing new to undo; from your FPL team, Undo still brings back a plan it replaced
  if (same && !was.team) SB.prev = was.prev;
  OPT.res = { key: optResKey(), same, team: was.team, diff: gain - was.gain };
}
const optResKey = () => `${sbKey()}|${JSON.stringify(completePlan())}|${JSON.stringify(SB.rules)}|${PG.join()}`;
// while a solve runs: the elapsed seconds tick without redrawing the page
function solveTick() {
  if (!SOLVE.busy) return;
  document.querySelectorAll(".solve-secs").forEach(el => { el.textContent = `${Math.round((performance.now() - SOLVE.at) / 1000)}s`; });
  setTimeout(solveTick, 500);
}
const solveBusy = () => `<span class="opt-busy" role="status"><span class="opt-spin" aria-hidden="true"></span>Optimising… <span class="solve-secs">${Math.round((performance.now() - (SOLVE.at || performance.now())) / 1000)}s</span></span>${pool.off ? "" : `<button type="button" class="btn sm" data-optstop="1">Stop</button>`}`;
function optSay(gain) {
  if (SOLVE.busy) return "Trying transfers, lineups and captains for every week. Usually 5 to 20 seconds.";
  if (SOLVE.key === optResKey() && /^Re-plan failed/.test(SOLVE.msg)) return `<b>${esc(SOLVE.msg.replace("Re-plan failed", "Couldn't optimise"))}</b>`;
  if (SOLVE.key === optResKey() && SOLVE.msg === "stopped") return "Stopped. Your plan hasn't changed.";
  if (RB.msg) return esc(RB.msg);   // what became of your last edit: saved, or dropped and why
  const r = OPT.res?.key === optResKey() ? OPT.res : null, k = serverBest();
  if (r?.same && r.team) return `<b>Keep your team:</b> no transfer is worth making over these ${PG.length} gameweeks.`;
  if (r?.same) return "<b>Nothing to change:</b> this is already the best plan it can find.";
  if (r?.team) return `<b>Done.</b> ${sgn(r.diff)} on keeping your team as it is. Your FPL team changes only when you make the moves there.`;
  if (r) return `<b>Done.</b> ${Math.abs(r.diff) < 0.05 ? "Worth the same as the plan you had" : `${sgn(r.diff)} on the plan you had`}.`;
  if (k) {
    const best = pvKeyScore(k).gain, gap = best - gain;
    if (sameMoves(SB.moves, planMoves(D.plans[k]))) return "This is the best plan for your team right now.";
    if (gap > 0.05) return `<b>${sgn(gap)}</b> available: one tap finds the best transfers, lineup and captain.`;
  }
  return "One tap finds the best transfers, lineup and captain for every week.";
}
function optBar(gain) {
  const set = optRules();
  return `<section class="panel opt" aria-label="Optimise">
    <div class="opt-top">${SOLVE.busy ? solveBusy() : `<button type="button" class="btn primary opt-go" data-optimise="1">Optimise my team</button>`}
      <p class="opt-say" role="status">${optSay(gain)}</p></div>
    ${ptFold("rules", "Options", `<div class="bar"><h3>Options</h3><span class="tag">${[`${PG.length} GWs`, ...set.map(esc)].join(" · ")}</span></div>${optOptions()}`)}
  </section>`;
}
function optOptions() {
  const R = SB.rules, nm = i => esc(P[i]?.name || "?");
  const chips = (list, kind, none) => list.length ? list.map(i => `<button class="btn sm" data-unrule="${kind}:${i}" aria-label="Remove ${nm(i)}">${nm(i)} ✕</button>`).join(" ") : `<span class="muted">${none}</span>`;
  const caps = Object.entries(SB.ov).filter(([, o]) => o.cap).map(([g, o]) => `GW${g} ${nm(o.cap)}`).join(", ");
  return `<div class="rules">
      <span class="lbl">${term("horizon", "Plan length")}</span><div><div class="seg" role="group" aria-label="Plan length">${[3, 5, 6].filter(h => h <= GWS.length).map(h => `<button data-horizon="${h}" aria-pressed="${S.horizon === h}">${h} GWs</button>`).join("")}</div></div>
      ${SB.moves.length ? `<span class="lbl">My moves</span><div><label class="rb-aff"><input type="checkbox" id="optKeep" ${OPT.keep ? "checked" : ""}> Keep the moves in my plan and work around them</label></div>` : ""}
      <span class="lbl">Keep</span><div>${chips(R.locked, "locked", "Nobody. Tap a player on the pitch, then Lock.")}</div>
      <span class="lbl">Never pick</span><div>${chips(R.banned, "banned", "Nobody. Ban a player from his info panel.")}</div>
      <span class="lbl">Booked transfers</span>${bookedTransfersHTML()}
      <span class="lbl">Captains</span><div>${caps || '<span class="muted">Chosen for you</span>'}</div>
      <span class="lbl">Chips</span><div>${chipPinsHTML()}</div>
      <span class="lbl">Start again</span><div><button type="button" class="btn sm" data-rbclear="1">Clear all 15</button> <span class="muted">Build GW${SB.gw} from an empty pitch. Nothing changes until you save.</span></div>
      <span class="lbl">Hits</span><div><select id="hitsSel" aria-label="Hits allowed" class="sel">${[["", "Only a necessary hit"], ["0", "No hits"]].map(([v, l]) => `<option value="${v}" ${String(R.maxHits ?? "") === v ? "selected" : ""}>${l}</option>`).join("")}</select></div>
    </div><p class="note" style="margin:12px 0 0">${pvRule()}</p>`;
}
/* ---------- My team: the plan on the pitch ---------- */
// draft: the open gameweek has unsaved changes (its figures are still the plan's)
const plGwButtons = (g, draft = false) => sandboxSummary().weeks.map(w => `<button data-sbgw="${w.gw}" aria-pressed="${w.gw === g}">GW${w.gw}${w.chip ? ` <span class="tag">${CHIP_SHORT[w.chip]}</span>` : ""}<small>${f1(w.team.pts)} xP</small><small>${draft && w.gw === g ? "unsaved" : `${w.n} move${w.n === 1 ? "" : "s"}${w.hits ? ` (−${4 * w.hits})` : ""}`}</small></button>`).join("");
// FL-372: Home shows your FPL team until you lock in what's on screen here (core/plan.js lockPlan)
function lockActs(label, main = false) {
  const home = homeTeam(), same = home.locked && sameAsHome(home.plan);
  return `<div class="dc-lock" role="status"><p>${same ? "<b>Locked in.</b> Home shows this team." : home.locked ? "<b>Home shows an earlier version</b> you locked in." : "Home shows your FPL team until you lock this in."}</p><span>${same ? "" : `<button class="btn sm${main ? " primary" : ""}" data-lockin="1">${label}</button>`}${home.locked ? '<button class="btn sm" data-unlock="1">Unlock</button>' : ""}</span></div>`;
}
// Your FPL team is on screen: nothing planned here yet, or a plan you saved earlier one tap away
function teamCard(sum) {
  const w = sum.weeks[0], t = TEAM.plan && !SB.auto ? TEAM.plan : null, n = t ? t.moves.length : 0;
  const gain = t ? gainVsNone(scoreMoves(cleanMoves(t.moves), t.solved, SB.chips), baseScore()) : 0;
  return `<section class="panel pvrec" aria-labelledby="pvRecH">
    <div class="bar"><h3 id="pvRecH">Your moves</h3></div>
    <p class="pv-lead">None yet. Optimise finds the best ones, or tap a player to replace him yourself.</p>
    <p class="note" style="margin:0">GW${w.gw}: ${w.ft} free transfer${w.ft === 1 ? "" : "s"} · ${money(w.bank)} in the bank</p>
    ${lockActs("Lock in with no transfers")}
    ${t ? `<div class="pe-active" role="status"><span><span class="lbl">Saved plan</span> <b>${n} move${n === 1 ? "" : "s"}, ${sgn(gain)}</b></span><button class="btn sm" data-teamview="plan">Show my plan</button></div>
    <p class="note" style="margin:0">Optimising or making a transfer here replaces it. Undo brings it back.</p>` : ""}
    ${SB.prev && !t ? `<div class="pv-acts" style="margin:0"><button class="btn sm" data-undoplan="1">Undo last change</button></div>` : ""}
  </section>`;
}
function planCard(sum) {
  const g0 = PG[0], w0 = sum.weeks[0], cls = x => x > 0.05 ? "up" : x < -0.05 ? "down" : "";
  const nm = i => esc(P[i].name), now = SB.moves.filter(m => m.gw === g0), e = tpEditInfo();
  const rows = SB.moves.map((m, k) => `<div class="move pl-mv" data-mv="${m.gw}:${m.in}"><span class="tag">GW${m.gw}</span><span class="pl-mvn"><span class="out">▼ ${nm(m.out)}</span> <span class="in">▲ ${nm(m.in)}</span></span><span class="muted mono" title="Player xP over ${planSpan(m.gw)}, in minus out">${sgn(xpFrom(m.in, m.gw, planLeft(m.gw)) - xpFrom(m.out, m.gw, planLeft(m.gw)))}</span><button class="pl-del" data-undo="${k}" aria-label="Remove move ${nm(m.out)} to ${nm(m.in)}">✕</button></div>`).join("");
    return `<section class="panel pvrec" aria-labelledby="pvRecH">
    <div class="bar"><h3 id="pvRecH">${SB.moves.length ? "Your moves" : "No transfers"}</h3>${SB.moves.length ? vPill(verdict(sum.gain, ...CUT_PLAN)) : ""}</div>
    <p class="pvrec-g"><b class="pvc-gain ${cls(sum.gain)}">${sgn(sum.gain)}</b><small>vs no transfers over ${PG.length} GWs, ${GAIN_NOTE()}</small></p>
    ${rows ? `<div class="moves">${rows}</div>` : `<p class="pv-lead">${w0.next > w0.ft ? `Roll the free transfer: you'll have ${w0.next} next week.` : `Keep your team. You stay on ${w0.next} free transfers.`}</p>`}
    <p class="note" style="margin:0">GW${g0}: ${now.length} of ${w0.ft} free transfer${w0.ft === 1 ? "" : "s"} used · ${w0.hits ? `<span class="down">${w0.hits} hit (−${4 * w0.hits})</span>` : "no hit"} · ${money(w0.bank)} left</p>
    ${lockActs("Lock in", true)}
    <div class="pv-acts" style="margin:0"><button class="btn" data-howto="${SB.gw}">${howtoLabel(SB.gw)}</button>${SB.moves.length ? `<button class="btn" data-reset="1">Clear all moves</button>` : ""}</div>
    <div class="pe-active" role="status"><span><span class="lbl">Your active plan</span> <b>${esc(planName())}</b>${e ? ` · from saved plan “${esc(e.d.name)}”` : ""}</span>${SB.prev ? `<button class="btn sm" data-undoplan="1">Undo last change</button>` : ""}</div>
    <details class="pe-fold pvmore" data-pefold="weeks" ${PE.weeks ? "open" : ""}><summary>Details <span class="pe-cur">week by week, and why</span></summary><div class="pvmore-body">
      <div class="tablebox"><table><thead><tr><th>GW</th><th class="n">FT</th><th class="n">Moves</th><th class="n">Hits</th><th class="n">Bank</th><th>Captain</th><th class="n">xP</th><th class="n">vs none</th></tr></thead>
        <tbody>${sum.weeks.map(w => `<tr><td>GW${w.gw}${w.chip ? ` <span class="tag" title="${CHIP_NAME[w.chip]}">${CHIP_SHORT[w.chip]}</span>` : ""}</td><td class="n">${w.ft}</td><td class="n">${w.n}</td><td class="n ${w.hits ? "down" : ""}">${w.hits ? "−" + 4 * w.hits : "0"}</td><td class="n ${w.bank < 0 ? "down" : ""}">${w.bank.toFixed(1)}</td><td>${esc(P[w.team.cap]?.name)}</td><td class="n">${f1(w.team.pts)}</td><td class="n ${cls(w.team.pts - 4 * w.hits - w.base)}">${sgn(w.team.pts - 4 * w.hits - w.base)}</td></tr>`).join("")}</tbody></table></div>
      ${now.map(m => `<div class="sg-why"><b>${nm(m.out)} → ${nm(m.in)}</b><br><b>Out:</b> ${whyOut(m.out, g0)}<br><b>In:</b> ${whyIn(m.in, g0)}</div>`).join("")}
      ${pvSolveNote(D.plans?.[SB.source.replace(/^plan:/, "")])}${pvIfFixtures()}
      <p class="note" style="margin:0">Planning only: nothing is sent to FPL. Saved on this device${typeof syncReady === "function" && syncReady() ? " and synced" : ""}. Rivals and Chips use this plan; Home shows it once you lock it in. Free transfers roll over one a week, up to 5; moves beyond them cost 4 points each. Players bought in the plan sell back at their current price.</p></div></details>
  </section>`;
}
function pvIfFixtures() {
  if (!Array.isArray(D.scenarios) || !D.scenarios.length) return "";
  const sc = D.plans?.[SB.from]?.scenarios;
  return `<p class="note" style="margin:0">Fixture scenarios: ${D.scenarios.map((x, i) => `<b>${esc(x.name)}</b> (${Math.round(x.prob * 100)}%${sc?.[i] ? ` · ${f1(sc[i].xp_total)} pts` : ""})`).join(" · ")}. Transfers hold across scenarios; each scenario picks its own XI and captain.</p>`;
}
// the build's best plan for each number of moves this week, one tap to make it yours
function otherPlans() {
  const keys = pvKeys("balanced"), rec = recommendedPlan(), g0 = PG[0];
  if (!keys.length) return `<div class="bar"><h3>Other plans</h3></div>${pvMissing()}`;
  return `<div class="bar"><h3>Other plans</h3><span class="tag">roll, or 1 to 3 moves</span></div>
    <div class="pl-alts">${keys.map(k => {
      const r = pvKeyScore(k), mv = r.moves.filter(m => m.gw === g0), on = !TEAM.plan && sameMoves(SB.moves, r.moves);
      return `<div class="pl-alt"><span><b>${PV_VAR_LABEL[k.split("_").pop()]}${k === rec ? " ★" : ""}</b><small>${mv.length ? mv.map(m => `${esc(P[m.out].name)} → ${esc(P[m.in].name)}`).join(", ") : `No moves in GW${g0}`}</small></span><b class="${r.gain > 0.05 ? "up" : r.gain < -0.05 ? "down" : ""}">${sgn(r.gain)}</b>${on ? `<span class="dr-on">Active</span>` : `<button class="btn sm" data-pvuse="balanced:${k}" aria-label="Make the ${PV_VAR_LABEL[k.split("_").pop()]} plan active">Make active</button>`}</div>`;
    }).join("")}</div>
    <p class="note" style="margin:8px 0 0">Each is the best plan with that many moves in GW${g0}, against no transfers. ★ is what Optimise picks${serverBest() ? "" : ` over ${D.plans[keys[0]].weeks.length} GWs with no options set`}${D.plan_rules?.recommend_margin != null ? `: the fewest moves within ${D.plan_rules.recommend_margin} points of the best` : ""}.</p>`;
}
function plannerEditor() {
  rbSync();
  if (rbDirty() || RB.busy) return plannerDraft();
  const sum = sandboxSummary(), g = SB.gw, wk = sum.weeks.find(w => w.gw === g), t = wk.team;
  const fresh = new Set(SB.moves.filter(m => m.gw <= g).map(m => m.in));
  const problems = sum.weeks.filter(w => w.bank < 0 || w.over.length);
  const mult = {}; t.xi.forEach(i => mult[i] = 1); mult[t.cap] = 2;
  const sp = spreadVsField(mult, g);
  const flagged = D.squad.map(s => s.id).filter(i => P[i] && P[i].status !== "a");
  const toolHTML = { suggest: () => suggestionsHTML(g), others: otherPlans, captains: captainsHTML, drafts: draftsHTML };
  const fh = D.meta.fh_restored ? `<p class="note" style="margin:0">Free Hit active in GW${D.meta.picks_gw}: plans start from the squad and bank FPL gives back for GW${PG[0]} (your GW${D.meta.squad_gw} team).</p>` : "";
  // your FPL team against your plan, once there is a plan of yours to switch to (the build's own isn't until you use it)
  const both = TEAM.plan ? !SB.auto : SB.moves.length > 0;
  const head = both ? `<div class="seg rb-view-seg" role="group" aria-label="Team shown"><button type="button" data-teamview="fpl" aria-pressed="${TEAM.on}">My FPL team</button><button type="button" data-teamview="plan" aria-pressed="${!TEAM.on}">My plan</button></div>`
    : `<h3>${TEAM.on ? "Your FPL team" : `GW${g} team`}</h3>`;
  return `${TEAM.on ? "" : tpEditBar()}${fh}${optBar(sum.gain)}
  <div class="gwsel" role="group" aria-label="Gameweek">${plGwButtons(g)}</div>
  ${problems.length ? `<p class="verdict" style="border-color:var(--bad)">${problems.map(w => `GW${w.gw}: ${w.bank < 0 ? `over budget by ${money(-w.bank)}` : ""}${w.bank < 0 && w.over.length ? "; " : ""}${w.over.length ? `more than 3 players from ${w.over.join(", ")}` : ""}`).join(". ")}. Adjust the plan before you make it on the FPL site.</p>` : ""}
  <div class="grid2 lu-cols pl-cols">
    <div style="min-width:0;display:grid;gap:10px;align-content:start">
      <div class="bar lu-bar">${head}${lineupToggle()}</div>
      ${lineupBehindNote(g, wk.sq)}
      ${pitch(t.xi, t.bench, g, { cap: t.cap, vice: t.vice, act: "sbp", sel: SB.sel, fresh, run: 3, keyFold: true })}
      <p class="pe-cap"><span>Captain: <b>${esc(P[t.cap]?.name || "–")}</b> · Vice: <b>${esc(P[t.vice]?.name || "–")}</b>${t.capMine ? " · your pick" : ""}</span><button class="linkish" data-pecap="1">All captains</button></p>
      <details class="pe-fold" data-pefold="edit" ${PE.edit ? "open" : ""}><summary>Tap a player to change him <span class="pe-cur">how it works</span></summary><p class="note">Make him captain, bench or start him, lock him, take him out, or swap him. Transfers are a draft until you save them. Anything you don't set is picked for the best projected score. You can also drag a starter onto a sub to swap them, a sub onto another sub to change the bench order, or a replacement from the list onto the player he replaces. On a phone, press and hold to drag.</p>${sp != null ? `<p class="note">Your GW${g} team: <b>±${f1(sp)}</b> ${term("spread", "vs " + fieldSample().label)}.</p>` : ""}</details>
    </div>
    <div class="pe-tools">
      ${SB.sel ? `<div class="panel rb-side rb-sheet" id="candPanel">${selPanel()}</div>` : `${TEAM.on ? teamCard(sum) : planCard(sum)}
      ${flagged.length ? `<div class="panel"><h3>Flagged in your squad</h3><div class="moves">${flagged.map(i => `<div class="move"><button data-p="${i}" class="linkish"><b>${esc(P[i].name)}</b></button><span class="muted">${esc(P[i].news || "flagged")}</span><span class="mono">${f1(xpFrom(i, PG[0], PG.length))} xP / ${PG.length} GWs</span></div>`).join("")}</div></div>` : ""}
      ${PTOOLS.map(([k, l]) => ptFold(k, l, toolHTML[k]())).join("")}`}
    </div>
  </div>
  ${typeof squadRatingPanel === "function" ? squadRatingPanel() : ""}`;
}
// a player tapped: what you can do with him, then who could replace him. While you're editing, only Take out and the
// swaps: captain, bench and lock belong to the plan, and the lineup is picked again when you save
function selPanel() {
  const g = SB.gw, id = SB.sel, p = P[id], edit = rbDirty(), t = scoreMoves(SB.moves).weeks.find(w => w.gw === g).team;
  const ov = SB.ov[g] || {}, inXI = t.xi.includes(id), isCap = t.cap === id && t.capMine, isVice = ov.vice === id;
  const locked = SB.rules.locked.includes(id), set = (ov[inXI ? "start" : "bench"] || []).includes(id);
  const act = (k, l, on) => `<button type="button" class="btn sm ${on ? "primary" : ""}" data-act="${k}" ${on == null ? "" : `aria-pressed="${!!on}"`}>${l}${on ? " ✓" : ""}</button>`;
  const lineup = edit ? "" : `${inXI ? act("cap", "Captain", isCap) + act("vice", "Vice", isVice) : ""}${act(inXI ? "bench" : "start", inXI ? "Bench" : "Start")}${act("lock", locked ? "Locked" : "Lock", locked)}${Object.keys(ov).some(k => k !== "start" && k !== "bench" || (ov[k] || []).length) ? act("reset", `Reset GW${g} picks`) : ""}`;
  return `<div class="bar"><h3 id="selHead" tabindex="-1">${esc(p.name)} <span class="muted">${T[p.team].short} · sells for ${money(rbSellVal(id, g))}</span></h3><button type="button" class="btn sm" data-cancel="1">Close</button></div>
    <div class="acts rb-pacts"><button type="button" class="btn sm rb-take" data-rbout="${id}">Take out</button>${lineup}</div>
    ${set ? `<p class="note rb-set">You chose to ${inXI ? "start" : "bench"} him in GW${g}.</p>` : ""}
    <h4 class="rb-h4">Or swap him for</h4>${rbMarket(g, id)}`;
}
// Bookings are squad-scoped rules. Keep out-of-horizon bookings visible so the manager can edit them.
function bookedTransfersHTML() {
  const bookings = SB.rules.bookings || [];
  const name = id => esc(P[id]?.name || `Player ${id}`);
  const rows = bookings.map((m, index) => `<div>GW${m.gw} · ${name(m.out)} → ${name(m.in)}
    <button class="btn sm" type="button" data-book-edit="${index}">Edit</button>
    <button class="btn sm" type="button" data-book-remove="${index}">Remove</button></div>`).join("");
  return `<div class="booked-transfers">${rows}<details id="bookEditor"><summary>Book a transfer</summary>
    <form id="bookForm"><label>Gameweek <select class="sel" name="gw" required></select></label>
    <label>Sell <select class="sel" name="out" required></select></label>
    <label>Buy <select class="sel" name="buy" required></select></label>
    <button class="btn" type="submit">Save booking</button></form></details></div>`;
}

function bindBookedTransfers() {
  const form = $("#bookForm");
  if (!form) return;
  const bookings = SB.rules.bookings || [];
  const { gw, out, buy } = form.elements;
  const players = D.players.slice().sort((a, b) => a.name.localeCompare(b.name));
  const option = p => new Option(`${p.name} · ${T[p.team]?.short || p.pos}`, p.id);
  const fillBuy = () => {
    buy.replaceChildren(new Option("Choose a player", ""), ...players.filter(p =>
      p.id !== +out.value && p.pos === P[+out.value]?.pos && p.ok !== false).map(option));
  };
  function edit(index) {
    const m = bookings[index];
    form.dataset.index = index;
    gw.replaceChildren(...PG.map(g => new Option(`GW${g}`, g)));
    gw.value = m ? m.gw : PG.includes(SB.gw) ? SB.gw : PG[0];
    // Include planned and booked signings so a later sale can be part of a transfer chain.
    const possible = new Set([...D.squad.map(p => p.id), ...SB.moves.map(b => b.in), ...bookings.map(b => b.in), m?.out]);
    out.replaceChildren(new Option("Choose a player", ""), ...players.filter(p => possible.has(p.id)).map(option));
    if (m) out.value = m.out;
    fillBuy();
    if (m) buy.value = m.in;
  }
  const editor = $("#bookEditor");
  editor.ontoggle = () => { if (editor.open && form.dataset.index == null) edit(-1); };
  out.onchange = fillBuy;
  document.querySelectorAll("[data-book-edit]").forEach(b => b.onclick = () => {
    edit(+b.dataset.bookEdit); editor.open = true; gw.focus();
  });
  document.querySelectorAll("[data-book-remove]").forEach(b => b.onclick = () => {
    SB.rules.bookings = bookings.filter((_, i) => i !== +b.dataset.bookRemove);
    saveSandbox(); render();
  });
  form.onsubmit = e => {
    e.preventDefault();
    const m = { gw: +gw.value, out: +out.value, in: +buy.value };
    const next = bookings.slice(), index = Number(form.dataset.index);
    if (index >= 0) next[index] = m; else next.push(m);
    SB.rules.bookings = next;
    saveSandbox(); render();
  };
}

// FL-005: pin a chip to a gameweek. Each chip you can still play in one of the plan's weeks gets a picker of the weeks
// in its window; a chip already used, or with no week of its window in the plan, is listed as not available and why
function chipPinsHTML() {
  const pins = SB.chips || {}, rows = [];
  Object.keys(CHIP_NAME).forEach(k => {
    const weeks = PG.filter(g => chipWindow(k, g));
    if (!weeks.length) {
      const next = (D.chips || []).find(c => c.key === k && c.available && c.from > PG[PG.length - 1]);
      rows.push(`<span class="muted chip-na">${CHIP_NAME[k]}: ${next ? `from GW${next.from}` : "used"}</span>`);
      return;
    }
    const taken = new Set(Object.entries(pins).filter(([c]) => c !== k).map(([, g]) => g));
    rows.push(`<label class="chip-pin"><span>${CHIP_NAME[k]}</span><select class="sel" data-chippin="${k}" aria-label="${CHIP_NAME[k]} gameweek">
      <option value="">Not in this plan</option>${weeks.map(g => `<option value="${g}" ${pins[k] === g ? "selected" : ""} ${taken.has(g) ? "disabled" : ""}>GW${g}${taken.has(g) ? " (another chip)" : ""}</option>`).join("")}</select></label>`);
  });
  return `<div class="chip-pins">${rows.join("")}</div><p class="note" style="margin:4px 0 0">Optimise builds around these; it never adds one itself. Wildcard and Free Hit weeks' moves are free and keep your banked transfers; a Free Hit's moves last that week only.</p>`;
}
function setChipPin(k, g, also = {}) {   // also: more chips to pin in the same step ({key: gw}), so Undo takes them back together
  rememberPlan();
  const c = { ...(SB.chips || {}), ...also };
  if (g) c[k] = +g; else delete c[k];
  SB.chips = cleanChips(c); SB.solved = null; SB.source = SB.moves.length ? "custom" : SB.source;
  sanitize(); saveSandbox();
}
// what the strategy did to the team: upside (haul chance), how template it is, how nailed the starters are
function planTraits(sc) {
  const eo = fieldEO() || {};
  let haul = 0, eoS = 0, nail = 0, n = 0;
  sc.weeks.forEach((w, k) => {
    const p10 = i => P[i]?.dist?.[w.gw]?.[0] || 0;
    w.team.xi.forEach(i => { haul += p10(i); nail += P[i]?.nailed ?? 100; n++; if (k === 0) eoS += (eo[i] || 0) / 100; });
    haul += p10(w.team.cap);
  });
  return { haul, eo: eoS / 11, nailed: nail / Math.max(1, n), hits: sc.weeks.reduce((a, w) => a + w.hits, 0) };
}
const SOLVE = { busy: false, msg: "", highs: null };
function loadScript(src) { return new Promise((res, rej) => { const s = document.createElement("script"); s.src = src; s.onload = res; s.onerror = () => rej(new Error("couldn't load " + src)); document.head.appendChild(s); }); }
async function loadSolver() { if (!window.FPLSolver) await loadScript("plan-solver.js"); }
async function getHighs() {
  if (SOLVE.highs) return SOLVE.highs;
  await loadSolver();
  if (!window.Module) await loadScript("vendor/highs.js");
  SOLVE.highs = await window.Module({ locateFile: f => "vendor/" + f });
  return SOLVE.highs;
}
// FL-363: solves run in background threads (plan-worker.js), up to three at once, so the page stays usable and the
// checks against rolling and against fewer moves cost little extra time. They close 30 seconds after the last solve to
// give the memory back. Missing: no Worker support, or the file can't be loaded: pool.off, and every solve runs on the
// page as it did before (same answer, but the page is busy meanwhile). Stop (stopSolve) closes them all.
const pool = { off: typeof Worker === "undefined", all: [], wait: [], jobs: new Map(), n: 0, timer: null };
function closePool() { pool.all.forEach(w => w.terminate()); pool.all = []; clearTimeout(pool.timer); }
function stopSolve(why = "stopped") {
  const jobs = [...pool.jobs.values(), ...pool.wait];
  pool.jobs.clear(); pool.wait = []; closePool();
  jobs.forEach(j => j.rej(new Error(why)));
}
function pumpPool() {
  const max = Math.max(1, Math.min(3, (navigator.hardwareConcurrency || 2) - 1));
  while (pool.wait.length) {
    let w = pool.all.find(x => !x.busy);
    if (!w) {
      if (pool.all.length >= max) return;
      try { w = new Worker("plan-worker.js"); } catch { return poolFailed(); }
      w.onmessage = e => {
        const j = pool.jobs.get(e.data.id); pool.jobs.delete(e.data.id); w.busy = false;
        if (j) { if (e.data.error) j.rej(new Error(e.data.error)); else j.res(e.data.r); }
        pumpPool();
        if (!pool.jobs.size) { clearTimeout(pool.timer); pool.timer = setTimeout(() => { if (!pool.jobs.size) closePool(); }, 30000); }
      };
      w.onerror = poolFailed;
      pool.all.push(w);
    }
    const j = pool.wait.shift(); w.busy = true; pool.jobs.set(j.id, j);
    w.postMessage({ id: j.id, inp: j.inp });
  }
}
function poolFailed() {
  const jobs = [...pool.jobs.values(), ...pool.wait];
  pool.off = true; pool.jobs.clear(); pool.wait = []; closePool();
  jobs.forEach(j => solveHere(j.inp).then(j.res, j.rej));
}
async function solveHere(inp) {
  const highs = await getHighs();
  return window.FPLSolver.solve(highs, inp, () => { SOLVE.highs = null; return getHighs(); });
}
function solveJob(inp) {
  if (pool.off) return solveHere(inp);
  return new Promise((res, rej) => { pool.wait.push({ id: ++pool.n, inp, res, rej }); pumpPool(); });
}
// The browser optimiser, shared by Optimise (My team), Fill (Build) and Optimise (Transfer paths). Plans moves, lineups and captains
// over PG from your confirmed squad, with the rules given: locks and bans (rules.locked/banned), a stricter hit limit
// (rules.maxHits) and any captains you fixed (ov[gw].cap). Returns { moves, solved, none } or throws with a reason you
// can act on. status(msg) reports progress. fewest: also apply the build's own choice between move counts
// (optimise.recommended, FL-108): the fewest moves this week within plan_rules.recommend_margin of the best, so Optimise
// and the server's recommended plan agree when nothing is set. A margin missing from the data: the best plan is kept.
function bookingConflict(input) {
  const moves = input.bookings.map(m => `GW${m.gw} ${P[m.out]?.name || m.out} → ${P[m.in]?.name || m.in}`).join(", ");
  const first = input.bookings.filter(m => m.gw === input.gws[0]);
  const wildcard = input.chips.wildcard === input.gws[0];
  let why = "check the available budget, club places, free transfers and other rules";
  if (!wildcard && first.length > input.ft0) {
    why = `the first week has ${first.length} booked transfers and only ${input.ft0} free`;
  } else if (!wildcard && first.length && first.length === Math.min(input.ft0, input.maxMovesWeek)) {
    const cost = first.reduce((n, m) => n + P[m.in].price - (input.sell[m.out] ?? P[m.out].price), 0);
    const sold = new Set(first.map(m => m.out));
    const clubs = input.squad.filter(i => !sold.has(i)).concat(first.map(m => m.in)).map(i => P[i].team);
    if (cost > input.bank + 0.001) why = `the booked moves cost £${cost.toFixed(1)}m net with £${input.bank.toFixed(1)}m available`;
    else if (clubs.some(t => clubs.filter(c => c === t).length > 3)) why = "the booked moves leave more than three players from one club";
  }
  return `no legal hit-free plan found for ${moves}: ${why}`;
}
async function optimiseMoves(mode, { ov = {}, rules = SB.rules, poolExtra = [], status = () => {}, chips = {}, week1Moves = null, squad = null, sell = null, bank = null, ft0 = null, gws = null, maxMovesWeek = null, skipProfitRule = false, fewest = false } = {}) {
  await loadSolver();
  status("Planning…");
  await new Promise(r => setTimeout(r, 30));
  const players = {};
  D.players.forEach(p => players[p.id] = { pos: p.pos, team: p.team, price: p.price, xp: p.xp, ok: p.ok !== false,
    p10: Object.fromEntries(Object.entries(p.dist || {}).map(([g, d]) => [g, d[0]])), nailed: p.nailed ?? 100 });
  const captains = {}; Object.entries(ov).forEach(([g, o]) => { if (o.cap) captains[g] = o.cap; });
  // Same rules as the server plans (optimise.strategy_plans): no transfers unless they beat keeping the squad by the
  // profit rule, and no hit but a necessary hit (FL-300). Play safe and Chase rank retired (FL-307).
  // FL-075: every setting comes from the build (data.json plan_rules), the same numbers the server's plans used. A
  // data.json without them (older than FL-075) can't be re-planned the same way, so it says so instead of guessing.
  const R = D.plan_rules;
  const settings = window.FPLSolver.settingsFrom(R);
  const ruleKeys = ["min_profit", "necessary_hits", "out_penalty", "tie"];
  if (!settings || ruleKeys.some(k => R[k] == null)) throw new Error("this data update doesn't carry the planner's settings; try again after the next refresh");
  const useGws = gws || PG;
  const common = { players, squad: squad || D.squad.map(s => s.id), sell: sell || Object.fromEntries(D.squad.map(s => [s.id, s.sell])), bank: bank ?? D.manager.bank,
    ft0: ft0 ?? Math.min(5, D.manager.free_transfers), gws: useGws, locked: rules.locked, banned: rules.banned, captains,
    maxHits: 0, poolExtra, ...settings, ...(maxMovesWeek != null ? { maxMovesWeek } : {}), chips, week1Moves, bookings: rules.bookings || [],
    ...(Array.isArray(D.scenarios) && D.scenarios.length ? { scenarios: D.scenarios } : {}) };
  // FL-005: keeping the squad still plays a pinned Bench Boost or Triple Captain (not transfers); a Wildcard or Free
  // Hit needs moves, so the no-transfers yardstick goes without them, as baseScore does
  const holdChips = Object.fromEntries(Object.entries(chips).filter(([k]) => k === "bboost" || k === "3xc"));
  const solveP = solveJob;
  const tryP = async inp => { try { return await solveP(inp); } catch (e) { if (e.message === "stopped") throw e; return null; } };
  const hitsOf = r => r.weeks.reduce((a, w) => a + w.hits, 0);
  // FL-300, as optimise.strategy_plans: never takes a hit for points. A necessary hit (at most
  // plan_rules.necessary_hits, first week only) is allowed only when NO hit-free plan can field eleven who can play:
  // a probe with every ruled-out player's (noChance) first-week xP set to plan_rules.out_penalty still starts one.
  // The hit plan is solved with the same penalty (then taken back out of its value), kept only if it starts fewer of
  // them than the probe and beats the hit-free plan by min_profit.
  // Your "Hits: No hits" choice (rules.maxHits 0) turns even that off; fixture scenarios carry their own xP, so none.
  const outOf = r => (r?.weeks?.[0]?.xi || []).filter(i => noChance(P[i]));
  const g0 = useGws[0];
  const pen = Object.fromEntries(Object.entries(players).map(([i, p]) => [i, noChance(P[i]) ? { ...p, xp: { ...p.xp, [g0]: R.out_penalty } } : p]));
  const anyOut = rules.maxHits !== 0 && !common.scenarios && common.squad.some(i => noChance(P[i]));
  const probe = anyOut ? await tryP({ ...common, players: pen, week1Moves: null }) : null;
  const outNow = outOf(probe);
  const hitCap = outNow.length ? [R.necessary_hits, ...useGws.slice(1).map(() => 0)] : 0;
  const necessary = async (freeR, inp, ref = null) => {
    if (!outNow.length) return freeR;
    const r = await tryP({ ...inp, players: pen, maxHits: hitCap });
    if (!r || !hitsOf(r)) return freeR;
    const fix = outOf(r).reduce((a, i) => a + ((players[i].xp || {})[g0] || 0) - R.out_penalty, 0);
    const res = { ...r, value: r.value + fix, necessaryHit: true };
    const base = freeR || ref;
    if (outOf(r).length >= outNow.length || (base && res.value - base.value < R.min_profit)) return freeR;
    return res;
  };
  // Your locks and bans can force moves: a ban on a player you own means selling him, a lock on one you don't means
  // buying him. "Keep the squad" is then not an option, so it is scored without them (just the yardstick that every
  // "vs your current team" figure uses) and the profit rule below can't throw the forced moves away.
  const owned = new Set(common.squad);
  const forced = [...common.banned.filter(i => owned.has(i)), ...common.locked.filter(i => !owned.has(i))];
  // Captain overrides belong to the real plan: a planned signing is absent from this baseline squad.
  // With no override, the baseline chooses its best projected captain each week (also when no captain was set).
  // FL-313: no moves at all, so a fixed week-1 move count (a fixed number of moves) is dropped; kept, it made this
  // baseline infeasible and every such Re-plan stopped with "No plan found"
  // The solves that don't wait for each other start together when they run in the background (FL-363); on the page
  // they run one at a time, and only when they are needed.
  const chipNow = chips.wildcard === useGws[0] || chips.freehit === useGws[0];
  const judged = !skipProfitRule && !forced.length && !chipNow;   // held to the roll and fewest-moves rules below
  const pickN = fewest && judged && week1Moves == null && !common.bookings.length && R.recommend_margin != null;
  const early = {}, fixedN = n => { if (!early[n]) { early[n] = tryP({ ...common, week1Moves: n }); early[n].catch(() => {}); } return early[n]; };
  const noneP = solveP({ ...common, bookings: [], locked: [], banned: [], captains: {}, maxMovesWeek: 0, week1Moves: null, chips: holdChips });
  noneP.catch(() => {});
  const balP = pool.off ? null : solveP(common);
  balP?.catch(() => {});
  if (!pool.off && judged && week1Moves !== 0) fixedN(0);
  if (!pool.off && pickN) for (let k = 1; k <= Math.min(3, common.ft0); k++) fixedN(k);
  const none = await noneP;
  let bal = null, balErr = null;
  try { bal = await (balP || solveP(common)); } catch (e) { if (e.message === "stopped") throw e; balErr = e; }
  // FL-312, as optimise.strategy_plans: a fixed move count with no hit-free plan of its own (two moves on one free
  // transfer) judges its hit against the best hit-free plan with week 1 left free, else keeping the squad (always
  // hit-free), so a necessary hit is never kept without the profit rule. Moves forced by your locks and bans are
  // your choice and keep the old rule (judged only if a hit-free plan exists).
  const ref = !bal && outNow.length && week1Moves != null ? (await tryP({ ...common, week1Moves: null })) || none : null;
  bal = await necessary(bal, common, ref);
  if (!bal) {
    const e = balErr || new Error("No plan found");
    // no plan meets your locks and bans: say which ones force it rather than quietly handing back an unchanged squad
    if (common.bookings.length) {
      if (!/^No plan found/.test(e.message)) throw e;
      throw new Error(bookingConflict(common));
    } else {
      if (forced.length) throw new Error(`no plan meets your locks and bans (${forced.map(i => P[i]?.name || i).join(", ")} ${forced.length === 1 ? "forces a move" : "force moves"}). Check you have enough free transfers and money, or lift a lock or ban`);
      bal = { ...none, moves: [] };
    }
  }
  let res = bal;
  // no moves for the sake of it (optimise.strategy_plans, FL-110; forced moves always stay): moves this week must beat
  // rolling this week (the same rules with no moves in the first gameweek) by min_profit, and a plan that only moves
  // later must beat keeping the squad by as much (FL-073). Missing roll plan (the solver found none): measured
  // against keeping the squad, as before.
  // a Wildcard or Free Hit pinned to this week is a choice to move now (chipNow), so there's no rolling it to compare
  // against
  const now = r => r.moves.filter(m => m.gw === useGws[0]).length;
  if (judged && now(res)) {
    status("Checking against rolling the transfer…"); await new Promise(r => setTimeout(r, 30));
    const roll = await fixedN(0);
    if (roll && res.value < roll.value + R.min_profit) res = roll;
    else if (pickN && !res.necessaryHit && now(res) > 1) {
      // as optimise.recommended: roll, 1, 2 and 3 moves are the choices; one that makes moves must beat the roll by
      // min_profit; the fewest within the margin of the best of them wins. A count with no plan is left out.
      status("Checking whether fewer moves do as well…"); await new Promise(r => setTimeout(r, 30));
      const opts = roll ? [roll] : [];
      for (let k = 1; k <= Math.min(3, now(res)); k++) {
        const r = k === now(res) ? res : await fixedN(k);
        if (r && (!roll || r.value >= roll.value + R.min_profit)) opts.push(r);
      }
      const top = Math.max(...opts.map(r => r.value));
      res = opts.find(r => r.value >= top - R.recommend_margin - 1e-9) || res;
    }
  }
  if (!skipProfitRule && !common.bookings.length && !forced.length && res.moves.length && res.value < none.value + R.min_profit) res = { ...none, moves: [] };
  // keep the optimiser's own lineup and captain with its moves, so what's shown (and the gain) is the plan that
  // passed the points budget, not one re-picked by the browser's milder rules
  // a Free Hit week's squad comes back from the solver as that week's squad, not as transfers: turn it into that
  // week's moves (same position out and in), which the plan keeps for that week only (plan.js movesFor)
  const fhg = chips.freehit;
  const fhw = res.weeks?.find(w => w.gw === fhg && w.chip === "freehit");
  if (fhw) {
    const held = squadAt(fhg, res.moves, chips), outs = held.filter(i => !fhw.squad.includes(i));
    fhw.squad.filter(i => !held.includes(i)).forEach(i => {
      const k = outs.findIndex(o => P[o]?.pos === P[i]?.pos);
      if (k >= 0) res.moves = [...res.moves, { gw: fhg, out: outs.splice(k, 1)[0], in: i }];
    });
  }
  const solved = {};
  PG.forEach((g, w) => {
    const sq = squadAt(g, res.moves, chips);
    const wk = res.weeks?.[w];
    if (wk && wk.gw === g && wk.xi?.length === 11) {
      solved[g] = { sq: sq.slice(), xi: wk.xi.slice(), cap: wk.captain };
      // The browser solver supplies XI and captain. Record the resulting vice and bench as shown.
      const team = withMode(mode, () => bestXI(sq, g, {}, solved));
      Object.assign(solved[g], { vice: team.vice, bench: team.bench });
    }
  });
  return { moves: res.moves, solved, none };
}
// Solve in the browser with your options (optimiseTeam calls this when the build's own plan doesn't already answer it).
async function runReplan() {
  if (SOLVE.busy) return;
  SOLVE.busy = true; SOLVE.at = performance.now(); SOLVE.msg = ""; render(); setTimeout(solveTick, 500);
  try {
    const scope = sbKey(), chips = SB.chips || {}, was = optBefore();
    // "Keep my moves": they become booked transfers for this solve (a Free Hit week's moves can't be booked, so they're
    // left to the solver); a move already booked isn't booked twice
    const has = SB.rules.bookings || [], mine = OPT.keep ? SB.moves.filter(m => chips.freehit !== m.gw && PG.includes(m.gw) && !has.some(b => b.gw === m.gw && b.in === m.in && b.out === m.out)) : [];
    const rules = mine.length ? { ...SB.rules, bookings: [...has, ...mine] } : SB.rules;
    const asked = () => JSON.stringify([S.mode, SB.rules, fullPlan(), PG, TEAM.on]), request = asked();
    const res = await optimiseMoves(S.mode, { ov: SB.ov, rules, poolExtra: SB.moves.map(m => m.in), chips, fewest: true, status: m => { SOLVE.msg = m; } });
    if (scope !== sbKey()) throw new Error("Your starting squad changed during Re-plan");
    if (request !== asked()) throw new Error("Your plan settings changed during Re-plan");
    setPlan(res.moves, "replan:" + S.mode, res.solved);
    optDone(was);
    SOLVE.msg = `Done in ${((performance.now() - SOLVE.at) / 1000).toFixed(1)}s`;
  } catch (e) {
    SOLVE.msg = e.message === "stopped" ? "stopped" : "Re-plan failed: " + (e.message || e) + ". Your plan hasn't changed.";
    SOLVE.key = optResKey();   // shown until something changes
  }
  SOLVE.busy = false; render();
}
