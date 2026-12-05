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
    <p class="note" style="margin-top:0">The top 3 single moves on top of your current plan, judged on your whole squad's projected points over the rest of the plan${S.mode !== "balanced" ? ` and your ${MODES[S.mode].toLowerCase()} strategy` : ""}.</p>
    ${rows || `<p class="muted">No single move improves your plan from GW${g}. Try another gameweek or Re-plan with my rules.</p>`}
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
    const src = t.capMine ? "Your pick" : t.fromPlan ? "Re-plan's pick" : "Auto pick";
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
    <p class="note" style="margin-top:0">Your captain for each gameweek of the plan, from the team your plan has that week. A choice applies to that gameweek only; This week and Re-plan follow it. ${sample ? `"Field C" = share of ${sample.label} who captained him in GW${sample.gw}.` : "Captaincy sample unavailable: neither managers near your rank nor the top 10k has a usable sample."} Confidence is how far the captain is ahead of the next best: Strong at 2+ xP, Marginal at 1.5–2 (one-week gaps smaller than that came off barely more than half the time).</p>
    <p class="note" style="margin-top:0">"For your rank": a safe captain (your most-owned starter) protects your rank if he hauls; a gamble captain (owned by under ${GAMBLE_CAP_OWN}%) can climb it. Each shows what it costs in projected points; ownership is the share of all FPL managers. Over a season neither beats the plan on points, so take one only when your rank calls for it: safe to protect a lead, gamble when you need to catch up.</p>
    <div class="capwks">${cards}</div>
    ${tc ? `<p class="verdict" style="margin-top:12px">${bestTc ? `Best Triple Captain week in view: <b>GW${bestTc.g}</b>, ${esc(P[bestTc.id].name)} (${f1(bestTc.x)} xP, so about +${f1(bestTc.x)} from the chip).` : ""} Your first-half Triple Captain expires after GW${tc.to}. It's worth most in a double gameweek, when the captain plays twice.</p>` : ""}`;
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
    <p class="note" style="margin-top:0">Save versions of your plan as drafts (say a template one, a differential one and a roll) and compare them over ${PG.length} GWs. Each keeps the strategy it was saved with. <b>Make active</b> makes a draft your active plan and switches to its strategy; This week and Rivals then follow it, and Undo brings the old plan back. Saving never changes your active plan.</p>
    <div class="filters" style="margin:0 0 10px"><input id="draftName" maxlength="24" placeholder="Name this version, e.g. Differential" aria-label="Draft name" style="flex:1 1 180px;min-width:0">
      <button class="btn primary" data-draftsave="1" ${ds.length >= 3 ? "disabled" : ""}>Save active plan</button></div>
    ${ds.length >= 3 ? '<p class="note">3 drafts saved: delete one to save another.</p>' : ""}
    ${cols.length > 1 ? '<p class="note" style="margin:0 0 8px">Green marks the best figure among your plans.</p>' : ""}
    <div class="drcards">${cols.map((c, k) => {
      const d = k ? ds[k - 1] : null, on = k ? act[k - 1] : true;
      const metrics = rows.map(([l, fn, fmt, dir]) => { const top = new Set(cols.map(fn)).size > 1 && (dir || 1) * fn(c) === best(fn, dir || 1);   // a tie everywhere marks nothing
        return `<div><dt>${l}</dt><dd class="${top ? "up" : ""}">${fmt(fn(c))}${top ? '<span class="sr"> (best)</span>' : ""}</dd></div>`; }).join("");
      return `<section class="drcard${k ? "" : " cur"}${on && k ? " on" : ""}" aria-labelledby="drh-${k}">
        <div class="drcard-h"><h4 id="drh-${k}">${k ? esc(c.name) : `Active plan: ${esc(planName())}`}</h4>${k ? (on ? '<span class="pill good">Active</span>' : '<span class="pill mut">Saved</span>') : '<span class="pill good">In use</span>'}</div>
        <p class="drcard-s">${esc(MODES[k ? c.mode : S.mode] || MODES[S.mode])} strategy${d?.from ? ` · from ${esc(d.from)}` : ""}${!k ? " · This week and Rivals use it" : ""}</p>
        <dl class="drcard-m">${metrics}</dl>
        <p class="drcard-mv"><b>GW${PG[0]} captain</b> ${esc(P[c.cap]?.name || "–")}</p>
        <p class="drcard-mv"><b>Moves</b> ${c.moves.length ? c.moves.map(m => `GW${m.gw} ${esc(P[m.out].name)} → ${esc(P[m.in].name)}`).join(" · ") : "None"}</p>
        ${k ? `<div class="acts"><button class="btn" data-plan-review="${k - 1}">What changed?</button>${on ? '<span class="dr-on">This is your active plan</span>' : `<button class="btn primary" data-draftload="${k - 1}" aria-label="Make ${esc(d.name || "this draft")} your active plan (switches to ${esc(MODES[d.mode] || MODES[S.mode])})">Make active</button>`}<button class="btn" data-draftdel="${k - 1}" aria-label="Delete ${esc(d.name || "draft")}">Delete</button></div>` : SB.prev ? `<div class="acts"><button class="btn sm" data-undoplan="1">Undo last change</button></div>` : ""}
      </section>`;
    }).join("")}</div>`;
}
// Edit tab: the full editor (moves, pitch, and the suggestions, captains, Re-plan and drafts folds). The page shell and the view tabs
// live in vPlanner (views/planner-views.js); in this tab the plan length sits with the strategy under Planning settings.
// Phone order: which plan is active, a compact summary of the selected week (xP, bank, free transfers, gain over the
// plan), the settings (collapsed, current choices in their summary), then the gameweek, the squad and its lineup tools.
// The detailed week-by-week forecast is collapsed under the pitch. Nothing is computed differently: every figure is
// the one the old KPI row and table showed (sandboxSummary).
const PE = { set: false, weeks: false, edit: false, more: false };   // which folds are open (this visit only; more is on Plan)
// The editor's tools (Transfer suggestions, Captains, Re-plan with my rules, Drafts) are folds under the pitch. A fold is
// open if you opened it this visit (PT), else if it's the remembered tool (S.ptab, which shortcuts like Home's
// "Compare captains" set). Each tool keeps its own panel; its heading tag moves into the fold's summary (ptFold).
const PT = {};
const PTOOLS = [["suggest", "Transfer suggestions"], ["captains", "Captains"], ["rules", "Re-plan with my rules"], ["drafts", "Drafts"]];

// Dedicated Rebuild tab (fpl.team / official FPL style): empty pitch slots, real selling value credited
// immediately to the live bank, "Clear 15", HiGHS "Optimise", multi-step Undo/Redo, "Draft | My real team"
// comparison toggle, and one atomic Confirm (with Undo in Your moves).
// In-memory only until confirmed, so SB.moves, Drafts, This week and Rivals stay untouched until you confirm.
const RB = {
  active: false, gw: null, base: [], slots: [], history: [], future: [],
  view: "draft", sel: null, pos: "ALL", team: "ALL", q: "", sort: "xp", aff: false, optMode: "allft", busy: false, msg: "",
};
const rbSnap = () => RB.slots.map(s => ({ ...s }));
function rbPush() {
  RB.history.push(rbSnap());
  if (RB.history.length > 40) RB.history.shift();
  RB.future = [];
}
function rbSellVal(id, g) {
  const isOrig = D.squad.some(s => s.id === id) && !movesFor(g, SB.moves, SB.chips).some(m => m.in === id);
  return isOrig ? sellPrice(id) : P[id].price;
}
function startRebuild(g) {
  const wk = scoreMoves(SB.moves).weeks.find(w => w.gw === g);
  if (!wk) return;
  RB.active = true;
  RB.gw = g;
  RB.base = wk.sq.slice();
  RB.slots = [
    ...wk.team.xi.map(id => ({ pos: P[id].pos, id, bench: false })),
    ...wk.team.bench.map(id => ({ pos: P[id].pos, id, bench: true })),
  ];
  RB.history = [];
  RB.future = [];
  RB.view = "draft";
  RB.sel = null;
  RB.msg = "";
}
function rbReset() {
  if (!RB.active) return;
  const wk = scoreMoves(SB.moves).weeks.find(w => w.gw === RB.gw);
  if (!wk) return;
  rbPush();
  RB.slots = [
    ...wk.team.xi.map(id => ({ pos: P[id].pos, id, bench: false })),
    ...wk.team.bench.map(id => ({ pos: P[id].pos, id, bench: true })),
  ];
  RB.sel = null;
  RB.view = "draft";
  RB.msg = "Reset draft to your current planned squad.";
}
function rbUndo() {
  if (!RB.history.length) return false;
  RB.future.push(rbSnap());
  RB.slots = RB.history.pop();
  RB.sel = null;
  RB.view = "draft";
  return true;
}
function rbRedo() {
  if (!RB.future.length) return false;
  RB.history.push(rbSnap());
  RB.slots = RB.future.pop();
  RB.sel = null;
  RB.view = "draft";
  return true;
}
function rbBank() {
  if (!RB.active) return bankAt(SB.gw);
  const g = RB.gw;
  const baseSet = new Set(RB.base);
  const curIds = RB.slots.map(s => s.id).filter(Boolean);
  const curSet = new Set(curIds);
  let b = bankAt(g);
  RB.base.forEach(id => { if (!curSet.has(id)) b += rbSellVal(id, g); });
  curIds.forEach(id => { if (!baseSet.has(id)) b -= P[id].price; });
  return Math.round(b * 10) / 10;
}
function rbDiff() {
  const baseSet = new Set(RB.base);
  const curIds = RB.slots.map(s => s.id).filter(Boolean);
  const curSet = new Set(curIds);
  const outs = RB.base.filter(id => !curSet.has(id));
  const ins = curIds.filter(id => !baseSet.has(id));
  const empty = RB.slots.filter(s => !s.id).length;
  const cc = clubCounts(curIds);
  const over = Object.entries(cc).filter(([, n]) => n > 3).map(([tid]) => T[tid].short);
  const bank = rbBank();
  const valid = empty === 0 && bank >= -0.001 && over.length === 0 && outs.length > 0 && outs.length === ins.length;
  return { outs, ins, empty, cc, over, bank, valid, movesCount: Math.max(outs.length, ins.length) };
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
function rbClearAll() {
  if (!RB.active) startRebuild(SB.gw);
  rbPush();
  RB.slots.forEach(s => { s.id = null; });
  RB.sel = 0;
  RB.pos = RB.slots[0]?.pos || "GKP";
  RB.view = "draft";
  RB.msg = "";
}
function rbRemoveSlot(idx) {
  const s = RB.slots[idx];
  if (!s || !s.id) return;
  rbPush();
  s.id = null;
  RB.sel = idx;
  RB.pos = s.pos;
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
  const cc = clubCounts(RB.slots.map(s => s.id).filter(Boolean));
  if ((cc[p.team] || 0) >= 3) return false;
  rbPush();
  RB.slots[idx].id = pid;
  const nextEmpty = RB.slots.findIndex(s => !s.id);
  RB.sel = nextEmpty >= 0 ? nextEmpty : null;
  if (nextEmpty >= 0) RB.pos = RB.slots[nextEmpty].pos;
  RB.view = "draft";
  return true;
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
function rbOptOptions(wk) {
  const ft = Math.max(0, wk?.ft || 0);
  const freeChip = wk?.chip === "wildcard" || wk?.chip === "freehit";
  if (freeChip) return [["wc15", `${CHIP_NAME[wk.chip]} (best 15)`]];
  const opts = [];
  if (ft > 0) {
    opts.push(["allft", ft === 1 ? "Use 1 FT" : `Use all ${ft} FT`]);
    for (let k = 1; k < ft; k++) opts.push([String(k), `Use ${k} FT`]);
  }
  opts.push(["auto", "Best plan (may roll)"]);
  opts.push(["wc15", "Best 15 (Wildcard)"]);
  return opts;
}
function rbOptSpec(mode, wk, g) {
  const ft = Math.max(0, wk?.ft || 0);
  const freeChip = wk?.chip === "wildcard" || wk?.chip === "freehit";
  if (freeChip || mode === "wc15") {
    return {
      kind: "wc15",
      chips: freeChip ? (SB.chips || {}) : { ...(SB.chips || {}), wildcard: g },
      week1Moves: null,
      maxMovesWeek: null,
      skipProfitRule: true,
      label: freeChip ? CHIP_NAME[wk.chip] : "Best 15 (Wildcard)",
    };
  }
  if (mode === "auto" || ft === 0) {
    return { kind: "auto", chips: SB.chips || {}, week1Moves: null, maxMovesWeek: null, skipProfitRule: false, label: "Best plan (may roll)" };
  }
  const k = mode === "allft" ? ft : Math.max(1, Math.min(ft, +mode || ft));
  return { kind: "ft", k, chips: SB.chips || {}, week1Moves: k, maxMovesWeek: Math.max(3, k), skipProfitRule: true, label: `Use ${k} FT` };
}
async function rbOptimise() {
  if (RB.busy) return;
  if (!RB.active || RB.gw !== SB.gw) startRebuild(SB.gw);
  const g = RB.gw;
  const wk = scoreMoves(SB.moves).weeks.find(w => w.gw === g);
  const diff = rbDiff();
  const partial = diff.empty > 0 && diff.empty < 15;
  const opts = rbOptOptions(wk);
  if (!opts.some(([v]) => v === RB.optMode)) RB.optMode = opts[0][0];
  const spec = rbOptSpec(RB.optMode, wk, g);
  const sq0 = RB.base.slice();
  const sell0 = Object.fromEntries(sq0.map(id => [id, rbSellVal(id, g)]));
  const bank0 = bankAt(g);
  const gws0 = PG.filter(x => x >= g);
  RB.busy = true;
  RB.msg = `Running solver (${partial ? `fill ${diff.empty} open` : spec.label})…`;
  render();
  try {
    const kept = RB.slots.map(s => s.id).filter(Boolean);
    const rules = partial
      ? { ...SB.rules, locked: [...new Set([...(SB.rules.locked || []), ...kept])] }
      : SB.rules;
    const solveOpts = {
      ov: SB.ov, rules, poolExtra: kept,
      squad: sq0, sell: sell0, bank: bank0, ft0: wk?.ft ?? Math.min(5, D.manager.free_transfers), gws: gws0,
      chips: partial ? (SB.chips || {}) : spec.chips,
      week1Moves: partial ? diff.empty : spec.week1Moves,
      maxMovesWeek: partial ? Math.max(3, diff.empty) : spec.maxMovesWeek,
      skipProfitRule: partial ? true : spec.skipProfitRule,
      status: m => { RB.msg = m; render(); },
    };
    const res = await optimiseMoves(S.mode, solveOpts);
    const nextSq = sq0.slice();
    res.moves.filter(m => m.gw === g).forEach(m => {
      const i = nextSq.indexOf(m.out);
      if (i >= 0) nextSq[i] = m.in;
    });
    const team = bestXI(nextSq, g, {});
    rbPush();
    RB.slots = [
      ...team.xi.map(id => ({ pos: P[id].pos, id, bench: false })),
      ...team.bench.map(id => ({ pos: P[id].pos, id, bench: true })),
    ];
    RB.sel = null;
    RB.view = "draft";
    const after = rbDiff();
    RB.msg = after.outs.length
      ? `${partial ? `Filled ${diff.empty} open slot${diff.empty === 1 ? "" : "s"}` : spec.label}: ${after.outs.length} transfer${after.outs.length === 1 ? "" : "s"} in draft for GW${g}. Use Undo/Redo or “My real team” to compare, then Confirm.`
      : `${spec.label}: solver kept your current GW${g} squad.`;
  } catch (e) {
    if (partial) {
      rbAutoFill(true);
      RB.msg = `Filled ${diff.empty} empty slot${diff.empty === 1 ? "" : "s"} by best ${planLeft(g)}-GW xP (solver note: ${e.message || e}). Use Undo anytime.`;
    } else {
      RB.msg = `Optimise stopped: ${e.message || e}.`;
    }
  }
  RB.busy = false;
  render();
}
function rbConfirm() {
  if (!RB.active) return false;
  const diff = rbDiff();
  if (!diff.valid) return false;
  const g = RB.gw;
  const outsByPos = {};
  diff.outs.forEach(id => { (outsByPos[P[id].pos] ||= []).push(id); });
  const pairs = [];
  diff.ins.forEach(inn => {
    const out = outsByPos[P[inn].pos]?.shift();
    if (out) pairs.push([out, inn]);
  });
  if (!pairs.length) return false;
  editPlan(() => {
    pairs.forEach(([out, inn]) => {
      const same = SB.moves.find(m => m.gw === g && m.in === out);
      if (same) {
        same.in = inn;
        if (same.in === same.out) SB.moves = SB.moves.filter(m => m !== same);
      } else {
        SB.moves = SB.moves.filter(m => !(m.gw >= g && m.out === out));
        SB.moves.push({ gw: g, out, in: inn });
      }
    });
  });
  startRebuild(g);
  RB.msg = `Confirmed ${pairs.length} transfer${pairs.length === 1 ? "" : "s"} into your GW${g} active plan.`;
  return pairs.length;
}
function quickChipBar(g) {
  const pins = SB.chips || {};
  const btns = Object.keys(CHIP_NAME).map(k => {
    const onHere = pins[k] === g;
    const availHere = !!chipWindow(k, g);
    const elsewhere = pins[k] && pins[k] !== g ? pins[k] : null;
    const disabled = !availHere && !onHere;
    const title = onHere ? `Remove ${CHIP_NAME[k]} from GW${g}`
      : elsewhere ? `${CHIP_NAME[k]} is pinned to GW${elsewhere} (tap to move to GW${g})`
      : availHere ? `Play ${CHIP_NAME[k]} in GW${g}`
      : `${CHIP_NAME[k]} unavailable in GW${g}`;
    return `<button type="button" data-qchip="${k}" aria-pressed="${onHere}" ${disabled ? "disabled" : ""} title="${esc(title)}">${CHIP_SHORT[k]}${elsewhere ? ` <small>GW${elsewhere}</small>` : ""}</button>`;
  }).join("");
  return `<div class="pe-chips"><span class="lbl">GW${g} chip</span><div class="seg" role="group" aria-label="GW${g} chip">${btns}</div></div>`;
}
function marketHTML(g) {
  const bank = rbBank();
  const owned = new Set(RB.slots.map(s => s.id).filter(Boolean));
  const cc = clubCounts([...owned]);
  const openByPos = { GKP: 0, DEF: 0, MID: 0, FWD: 0 };
  RB.slots.forEach(s => { if (!s.id) openByPos[s.pos]++; });
  const totalOpen = Object.values(openByPos).reduce((a, b) => a + b, 0);
  const H = planLeft(g);
  const q = (RB.q || "").trim().toLowerCase();
  const clubs = Object.values(T).sort((a, b) => a.short.localeCompare(b.short));
  const list = D.players.filter(p => {
    if (owned.has(p.id) || p.ok === false) return false;
    if (RB.pos !== "ALL" && p.pos !== RB.pos) return false;
    if (RB.team !== "ALL" && String(p.team) !== String(RB.team)) return false;
    if (q && !(p.name + " " + (p.full || "") + " " + T[p.team].short + " " + T[p.team].name).toLowerCase().includes(q)) return false;
    if (RB.aff && p.price > bank + 1e-9) return false;
    return true;
  }).map(p => ({ p, v: xpFrom(p.id, g, H), x1: xpg(p.id, g) })).sort((a, b) =>
    RB.sort === "price" ? a.p.price - b.p.price || b.v - a.v
    : RB.sort === "gw" ? b.x1 - a.x1 || b.v - a.v
    : b.v - a.v
  ).slice(0, 40);
  const posBtns = ["ALL", "GKP", "DEF", "MID", "FWD"].map(pos => {
    const n = pos === "ALL" ? totalOpen : openByPos[pos];
    return `<button type="button" data-rbpos="${pos}" aria-pressed="${RB.pos === pos}">${pos === "ALL" ? "All" : pos}${n ? ` (${n})` : ""}</button>`;
  }).join("");
  return `<div class="bar"><h3>Transfer market</h3><span class="tag">${totalOpen ? `${totalOpen} open · ` : ""}${money(bank)}</span></div>
    <div class="seg rb-pos" role="group" aria-label="Filter market by position">${posBtns}</div>
    <div class="filters rb-filt">
      <input type="search" id="rbq" value="${esc(RB.q)}" placeholder="Search player or club…" aria-label="Search transfer market">
      <select id="rbteam" class="sel" aria-label="Filter by club"><option value="ALL">All clubs</option>${clubs.map(c => `<option value="${c.id}" ${String(RB.team) === String(c.id) ? "selected" : ""}>${esc(c.short)}${cc[c.id] ? ` (${cc[c.id]}/3)` : ""}</option>`).join("")}</select>
      <select id="rbsort" class="sel" aria-label="Sort transfer market">
        <option value="xp" ${RB.sort === "xp" ? "selected" : ""}>Sort: ${H}-GW xP</option>
        <option value="gw" ${RB.sort === "gw" ? "selected" : ""}>Sort: GW${g} xP</option>
        <option value="price" ${RB.sort === "price" ? "selected" : ""}>Sort: Price</option>
      </select>
    </div>
    <div class="bar rb-subbar">
      <label class="rb-aff"><input type="checkbox" id="rbaff" ${RB.aff ? "checked" : ""}> Affordable only (≤ ${money(Math.max(0, bank))})</label>
      <span class="muted">${list.length} shown</span>
    </div>
    <div class="candlist rb-list">${list.map(({ p, v, x1 }) => {
      const hasOpen = openByPos[p.pos] > 0;
      const clubFull = (cc[p.team] || 0) >= 3;
      const canAff = p.price <= bank + 1e-9;
      const btn = `<button type="button" class="btn sm ${hasOpen && !clubFull ? "primary" : ""}" data-rbadd="${p.id}" ${hasOpen && !clubFull ? "" : "disabled"}>${!hasOpen ? `No ${p.pos}` : clubFull ? `3/3 ${T[p.team].short}` : "+ Add"}</button>`;
      return `<div class="rb-row-item"><div class="rb-ri-main"><button type="button" class="pname linkish" data-p="${p.id}">${esc(p.name)}</button> <span class="muted">${T[p.team].short} · ${p.pos}</span>${playerTags(p, 1)}<div class="rb-ri-meta">GW${g} <b>${f1(x1)}</b> · ${H} GWs <b>${f1(v)}</b> · ${GWS.filter(x => x >= g).slice(0, 3).map(x => fxFor(p.team, x).map(oppTxt).join("+") || "–").join(", ")}</div></div><div class="rb-ri-act"><span class="mono ${!canAff ? "down" : ""}">${money(p.price)}</span>${btn}</div></div>`;
    }).join("") || `<p class="muted">No players match these filters.</p>`}</div>`;
}
function plannerRebuild() {
  const sum = sandboxSummary();
  const g = SB.gw, wk = sum.weeks.find(w => w.gw === g);
  if (!RB.active || RB.gw !== g) startRebuild(g);
  const diff = rbDiff();
  const freeChip = wk.chip === "wildcard" || wk.chip === "freehit";
  const pendingHits = freeChip ? 0 : Math.max(0, wk.n + diff.movesCount - wk.ft);
  const realIds = D.squad.map(s => s.id);
  const realTeam = bestXI(realIds, g, {});
  const realSlots = [
    ...realTeam.xi.map(id => ({ pos: P[id].pos, id, bench: false })),
    ...realTeam.bench.map(id => ({ pos: P[id].pos, id, bench: true })),
  ];
  const draftXp = rbXp(RB.slots, g, wk.chip);
  const realXp = rbXp(realSlots, g, wk.chip);
  const xpDelta = draftXp - realXp;
  const gwButtons = sum.weeks.map(w => `<button data-sbgw="${w.gw}" aria-pressed="${w.gw === g}">GW${w.gw}${w.chip ? ` <span class="tag">${CHIP_SHORT[w.chip]}</span>` : ""}<small>${w.n} move${w.n === 1 ? "" : "s"}${w.hits ? ` · −${4 * w.hits}` : ""} · ${f1(w.team.pts)}</small></button>`).join("");
  const showingReal = RB.view === "real";
  const srcSlots = showingReal ? realSlots : RB.slots;
  const baseSet = new Set(RB.base);
  const draftIds = new Set(RB.slots.map(s => s.id).filter(Boolean));

  const renderSlot = (s, idx) => {
    if (!s.id) {
      const active = RB.sel === idx;
      return `<button type="button" class="rb-empty${active ? " on" : ""}" data-rbsel="${idx}" aria-pressed="${active}" aria-label="Empty ${s.pos} slot, tap to pick a ${s.pos}">
        <span class="rb-plus" aria-hidden="true">+</span><span class="rb-plbl">Pick ${s.pos}</span></button>`;
    }
    const p = P[s.id];
    const isNew = !showingReal && !baseSet.has(s.id);
    const isOut = showingReal && !draftIds.has(s.id);
    const val = rbSellVal(s.id, g);
    const priceTxt = isNew ? `Buy ${money(p.price)}` : `Sell ${money(val)}`;
    return `<div class="rb-card${isNew ? " newin" : ""}${isOut ? " rb-out" : ""}" style="--club:${clubCol(p)}">
      <div class="rb-top"><span class="rb-nm" title="${esc(p.name)}">${esc(p.name)}</span>
        ${showingReal
          ? (isOut ? `<span class="pill bad rb-tag">OUT</span>` : "")
          : `<button type="button" class="rb-x" data-rbrem="${idx}" aria-label="Remove ${esc(p.name)} (${priceTxt} to bank)" title="Remove ${esc(p.name)} (+${money(val)} to bank)">✕</button>`}</div>
      <div class="rb-mid"><span class="muted">${T[p.team].short}</span><b>${f1(xpg(p.id, g))} xP</b></div>
      <div class="rb-bot">${fxChipsGw(p, g)}<span class="mono">${priceTxt}</span></div>
    </div>`;
  };

  const rows = ["GKP", "DEF", "MID", "FWD"].map(pos => {
    const items = srcSlots.map((s, i) => [s, i]).filter(([s]) => !s.bench && s.pos === pos);
    return `<div class="row rb-row">${items.map(([s, i]) => renderSlot(s, i)).join("")}</div>`;
  }).join("");
  const benchItems = srcSlots.map((s, i) => [s, i]).filter(([s]) => s.bench);

  const warn = [];
  if (RB.msg) warn.push(esc(RB.msg));
  if (diff.empty) warn.push(`<b>${diff.empty} empty slot${diff.empty === 1 ? "" : "s"}</b> — tap a slot, click <b>+ Add</b> on the right, or hit <b>Optimise</b>.`);
  if (diff.bank < -0.001) warn.push(`<b>Over budget by ${money(-diff.bank)}</b> — downgrade a player or clear another slot.`);
  if (diff.over.length) warn.push(`<b>More than 3 players from ${diff.over.join(", ")}</b>.`);
  const confirmLbl = diff.valid
    ? `Confirm (${diff.ins.length})${pendingHits ? ` −${4 * pendingHits}` : ""}`
    : "Confirm";
  const cls = x => x > 0.05 ? "up" : x < -0.05 ? "down" : "";

  const optOpts = rbOptOptions(wk);
  if (!optOpts.some(([v]) => v === RB.optMode)) RB.optMode = optOpts[0][0];
  const optSel = `<select id="rboptmode" class="sel rb-opt-sel" aria-label="Optimise mode" ${RB.busy ? "disabled" : ""}>${optOpts.map(([v, l]) => `<option value="${v}" ${RB.optMode === v ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`;

  return `<div class="gwsel" role="group" aria-label="Gameweek">${gwButtons}</div>
  <div class="panel rb-head">
    ${quickChipBar(g)}
    <dl class="pe-sum rb-kpis">
      <div class="pe-k"><dt>GW${g} xP</dt><dd>${f1(draftXp)}</dd><dd class="pe-s ${cls(xpDelta)}">${sgn(xpDelta)} vs real team</dd></div>
      <div class="pe-k"><dt>Bank</dt><dd class="${diff.bank < -0.001 ? "down" : "up"}">${money(diff.bank)}</dd><dd class="pe-s">${diff.empty ? `${diff.empty} open slot${diff.empty === 1 ? "" : "s"}` : "remaining"}</dd></div>
      <div class="pe-k"><dt>Transfers</dt><dd>${freeChip ? `${diff.movesCount} (Free)` : `${diff.movesCount} / ${wk.ft} FT`}</dd><dd class="pe-s ${pendingHits ? "down" : ""}">${pendingHits ? `${pendingHits} hit (−${4 * pendingHits})` : freeChip ? CHIP_NAME[wk.chip] : "0 hits"}</dd></div>
      <div class="pe-k"><dt>Squad</dt><dd class="${diff.empty || diff.over.length ? "down" : "up"}">${15 - diff.empty} / 15</dd><dd class="pe-s">${diff.over.length ? `>3 ${diff.over.join(", ")}` : diff.empty ? "incomplete" : "complete & valid"}</dd></div>
    </dl>
  </div>
  ${warn.length ? `<p class="verdict rb-warn" role="status" style="margin:0">${warn.join(" ")}</p>` : ""}
  <div class="grid2 lu-cols">
    <div style="min-width:0;display:grid;gap:10px;align-content:start">
      <div class="rb-bar">
        <div class="seg rb-view-seg" role="group" aria-label="Squad view">
          <button type="button" data-rbview="draft" aria-pressed="${!showingReal}">Draft</button>
          <button type="button" data-rbview="real" aria-pressed="${showingReal}">My real team</button>
        </div>
        <div class="rb-acts">
          ${optSel}
          <button type="button" class="btn sm" data-rbopt="1" ${RB.busy ? "disabled" : ""}>${RB.busy ? "Optimising…" : "Optimise"}</button>
          <button type="button" class="btn sm" data-rbundo="1" ${RB.history.length ? "" : "disabled"} aria-label="Undo rebuild step">Undo</button>
          <button type="button" class="btn sm" data-rbredo="1" ${RB.future.length ? "" : "disabled"} aria-label="Redo rebuild step">Redo</button>
          <button type="button" class="btn sm" data-rbclear="1">Clear 15</button>
          ${diff.outs.length || diff.ins.length ? `<button type="button" class="btn sm" data-rbreset="1">Reset</button>` : ""}
          <button type="button" class="btn sm primary" data-rbconfirm="1" ${diff.valid ? "" : "disabled"}>${confirmLbl}</button>
        </div>
      </div>
      <div class="pitchwrap rb-wrap"><div class="pitch" role="group" aria-label="${showingReal ? "Your real FPL starting XI" : "Rebuild draft starting XI"}">${rows}</div>
        <div class="bench rb-bench" role="group" aria-label="${showingReal ? "Your real FPL bench" : "Rebuild draft bench"}"><span class="lbl">Bench</span>${benchItems.map(([s, i]) => renderSlot(s, i)).join("")}</div></div>
      <p class="note" style="margin:0">${showingReal ? "Viewing your untouched real FPL squad — red OUT tags mark players you sold in your draft. Switch back to Draft to keep editing." : "Tap ✕ on any player to sell them into an empty slot (crediting their real selling price to your bank). Nothing changes your active plan until you click Confirm."}</p>
      ${diff.outs.length || diff.ins.length ? `<div class="panel rb-diff"><span class="lbl">Draft changes</span> <span class="out">Out: ${diff.outs.map(id => esc(P[id].name)).join(", ") || "–"}</span> · <span class="in">In: ${diff.ins.map(id => esc(P[id].name)).join(", ") || "–"}</span></div>` : ""}
    </div>
    <div class="panel rb-market-panel" style="min-width:0;align-self:start">
      ${marketHTML(g)}
    </div>
  </div>`;
}
function ptFold(k, label, html) {
  // the tool's own heading bar (<div class="bar"><h3>…</h3><span class="tag">…</span></div>) is replaced by the
  // fold's summary, its tag shown there; a tool whose markup doesn't start that way is shown whole
  const m = html.match(/^\s*<div class="bar"><h3>[^<]*<\/h3>(?:<span class="tag">([^<]*)<\/span>)?<\/div>/);
  const body = m ? html.slice(m[0].length) : html, cur = m?.[1] || "";
  const open = PT[k] ?? S.ptab === k;
  return `<details class="panel pe-tool" id="pt-${k}" data-ptool="${k}" ${open ? "open" : ""}><summary><h3>${label}</h3>${cur ? `<span class="pe-cur">${cur}</span>` : ""}</summary><div class="pt-body">${body}</div></details>`;
}
function activePlanLine() {
  const sc = scoreMoves(SB.moves), e = tpEditInfo();
  return `<div class="pe-active" role="status"><span><span class="lbl">Active plan</span> <b>${esc(planName())}</b>${e ? ` · from saved plan “${esc(e.d.name)}”` : ""} · ${MODES[S.mode]} · ${f1(sc.tot)} pts over ${PG.length} GWs</span>${SB.prev ? `<button class="btn sm" data-undoplan="1">Undo last change</button>` : ""}</div>`;
}
function planSettings(sp, g) {
  return `<details class="pe-set" data-pefold="set" ${PE.set ? "open" : ""}><summary>Planning settings <span class="pe-cur">${MODES[S.mode]} · ${PG.length} GWs</span></summary>
    <div class="pe-set-body">
      <div class="bar" style="margin:0"><span class="lbl">${term("strategy", "Strategy")}</span>
        <div class="seg" role="group" aria-label="Strategy">${Object.entries(MODES).map(([k, l]) => `<button data-mode="${k}" aria-pressed="${S.mode === k}">${l}</button>`).join("")}</div></div>
      <p class="note" style="margin:0">${MODE_HELP[S.mode]} Suggestions, captains and Re-plan follow this strategy.${sp != null ? ` Your GW${g} team: <b>±${f1(sp)}</b> ${term("spread", "vs " + fieldSample().label)}.` : ""}</p>
      <div class="bar" style="margin:0"><span class="lbl">${term("horizon", "Plan length")}</span>
        <div class="seg" role="group" aria-label="Plan length">${[3, 5, 6].filter(h => h <= GWS.length).map(h => `<button data-horizon="${h}" aria-pressed="${S.horizon === h}">${h} GWs</button>`).join("")}</div></div>
    </div></details>`;
}
function plannerEditor() {
  const sum = sandboxSummary();
  const g = SB.gw, wk = sum.weeks.find(w => w.gw === g);
  const t = wk.team;
  const fresh = new Set(SB.moves.filter(m => m.gw <= g).map(m => m.in));
  const problems = sum.weeks.filter(w => w.bank < 0 || w.over.length);
  const gwButtons = sum.weeks.map(w => `<button data-sbgw="${w.gw}" aria-pressed="${w.gw === g}">GW${w.gw}${w.chip ? ` <span class="tag">${CHIP_SHORT[w.chip]}</span>` : ""}<small>${w.n} move${w.n === 1 ? "" : "s"}${w.hits ? ` · −${4 * w.hits}` : ""} · ${f1(w.team.pts)}</small></button>`).join("");
  const movesList = SB.moves.length ? SB.moves.map((m, k) => `<div class="move" data-mv="${m.gw}:${m.in}" style="justify-content:space-between"><span><span class="tag">GW${m.gw}</span> <span class="out">▼ ${esc(P[m.out].name)}</span> <span class="in">▲ ${esc(P[m.in].name)}</span> <span class="muted mono" title="Player xP over ${planSpan(m.gw)}, in minus out">${sgn(xpFrom(m.in, m.gw, planLeft(m.gw)) - xpFrom(m.out, m.gw, planLeft(m.gw)))}</span></span><button class="btn" data-undo="${k}" aria-label="Remove move ${esc(P[m.out].name)} to ${esc(P[m.in].name)}">Remove</button></div>`).join("") : `<p class="muted" style="margin:0">No moves yet. Add a suggestion, tap a player on the pitch, open the <b>Rebuild</b> tab, or load an optimiser plan.</p>`;
  const delta = sum.gain;
  const mult = {}; t.xi.forEach(i => mult[i] = 1); mult[t.cap] = 2;
  const sp = spreadVsField(mult, g);
  const toolHTML = { suggest: () => suggestionsHTML(g), captains: captainsHTML, rules: () => replanPanel(true), drafts: draftsHTML };
  const tools = SB.sel ? `<div class="panel" id="candPanel">${selPanel()}</div>` : PTOOLS.map(([k, l]) => ptFold(k, l, toolHTML[k]())).join("");
  const movesPanel = `<div class="panel"><div class="bar"><h3>Your moves</h3>${SB.prev ? `<button class="btn" data-undoplan="1">Undo last change</button>` : ""}</div>
        <div class="moves">${movesList}</div>
        <div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap"><button class="btn primary" data-howto="${g}">${howtoLabel(g)}</button>${SB.moves.length ? `<button class="btn" data-reset="1">Clear all moves</button>` : ""}</div>
        <p class="note">Planning only: nothing is sent to FPL. Saved on this device${syncReady() ? " and synced" : ""}. This week and Rivals use this plan.</p></div>`;
  const cls = x => x > 0.05 ? "up" : x < -0.05 ? "down" : "";
  return `${tpEditBar()}${activePlanLine()}
  <div class="gwsel" role="group" aria-label="Gameweek">${gwButtons}</div>
  <div class="panel pe-head">
    <dl class="pe-sum">
      <div class="pe-k"><dt>GW${g} xP</dt><dd>${f1(t.pts)}</dd><dd class="pe-s">projected, this week</dd></div>
      <div class="pe-k"><dt>Bank after moves</dt><dd class="${wk.bank < 0 ? "down" : ""}">${money(wk.bank)}</dd><dd class="pe-s">after GW${g} moves</dd></div>
      <div class="pe-k"><dt>${term("ft", "Free transfers")}</dt><dd>${wk.ft}</dd><dd class="pe-s pe-ft">${wk.hits ? `${wk.hits} hit (−${wk.hits * 4})` : `${wk.n} used · next week ${wk.next}`}</dd></div>
      <div class="pe-k pe-gain"><dt>vs no transfers · ${PG.length} GWs</dt><dd class="${cls(delta)}" title="${GAIN_NOTE()}">${sgn(delta)}</dd><dd class="pe-s">${f1(sum.tot)} pts vs ${f1(sum.baseTot)} · banked FTs counted</dd></div>
    </dl>
    ${planSettings(sp, g)}
    ${Array.isArray(D.scenarios) && D.scenarios.length ? (() => {
      const plSc = D.plans?.[SB.from]?.scenarios;
      const bits = D.scenarios.map((sc, idx) => {
        const ps = plSc?.[idx];
        return `<b>${esc(sc.name)}</b> (${Math.round(sc.prob * 100)}%${ps ? ` · ${f1(ps.xp_total)} pts` : ""})`;
      }).join(" · ");
      return `<p class="note" style="margin:6px 0 0">Fixture scenarios: ${bits}. Transfers hold across scenarios; each scenario picks its own XI and captain.</p>`;
    })() : ""}
  </div>
  ${problems.length ? `<p class="verdict" style="border-color:var(--bad)">${problems.map(w => `GW${w.gw}: ${w.bank < 0 ? `over budget by ${money(-w.bank)}` : ""}${w.bank < 0 && w.over.length ? "; " : ""}${w.over.length ? `more than 3 players from ${w.over.join(", ")}` : ""}`).join(". ")}. Adjust the plan before you make it on the FPL site.</p>` : ""}
  <div class="grid2 lu-cols">
    <div style="min-width:0;display:grid;gap:10px;align-content:start">
      <div class="bar lu-bar"><h3>GW${g} team · ${esc(planName())}</h3>${lineupToggle()}</div>
      ${lineupBehindNote(g, wk.sq)}
      ${pitch(t.xi, t.bench, g, { cap: t.cap, vice: t.vice, act: "sbp", sel: SB.sel, fresh, run: 3, price: true })}
      <p class="pe-cap"><span>Captain: <b>${esc(P[t.cap]?.name || "–")}</b> · Vice: <b>${esc(P[t.vice]?.name || "–")}</b>${t.capMine ? " · your pick" : ""}</span><button class="linkish" data-pecap="1">All captains</button></p>
      <p class="note" style="margin:0">Tap a player to make him captain, bench or start him, lock him, or replace him. Anything you don't set is picked automatically for the best projected score.</p>
      ${movesPanel}
      <details class="pe-fold" data-pefold="edit" ${PE.edit ? "open" : ""}><summary>Drag and keyboard</summary><p class="note">Drag a starter onto a sub to swap them, a sub onto another sub to change the bench order, or a replacement from the list onto the player he replaces. On a phone, press and hold to drag. Every drag has a tap or keyboard equivalent: select a player, then use his actions (Bench him, Start him) or choose his replacement from the list.</p></details>
      <details class="panel pe-fold pe-weeks" data-pefold="weeks" ${PE.weeks ? "open" : ""}><summary>Week-by-week forecast <span class="pe-cur">${PG.length} GWs · ${f1(sum.tot)} pts</span></summary><div class="tablebox"><table><thead><tr><th>GW</th><th class="n">FT</th><th class="n">Moves</th><th class="n">Hits</th><th class="n">Bank</th><th>Captain</th><th class="n">xP</th><th class="n">vs none</th></tr></thead>
        <tbody>${sum.weeks.map(w => `<tr><td>GW${w.gw}${w.chip ? ` <span class="tag" title="${CHIP_NAME[w.chip]}">${CHIP_SHORT[w.chip]}</span>` : ""}</td><td class="n">${w.ft}</td><td class="n">${w.n}</td><td class="n ${w.hits ? "down" : ""}">${w.hits ? "−" + 4 * w.hits : "0"}</td><td class="n ${w.bank < 0 ? "down" : ""}">${w.bank.toFixed(1)}</td><td>${esc(P[w.team.cap]?.name)}</td><td class="n">${f1(w.team.pts)}</td><td class="n ${w.team.pts - 4 * w.hits - w.base > 0.05 ? "up" : ""}">${sgn(w.team.pts - 4 * w.hits - w.base)}</td></tr>`).join("")}</tbody></table></div>
        <p class="note">Free transfers roll over one per week up to 5. Moves beyond your free transfers cost 4 points each. Players bought in the plan sell back at their current price.${Object.keys(SB.chips || {}).length ? " Chips: WC Wildcard and FH Free Hit weeks' moves are free and keep your banked transfers (a Free Hit's last that week only); BB Bench Boost adds the bench to xP; TC Triple Captain counts the captain three times." : ""}</p></details>
    </div>
    <div class="pe-tools" style="display:grid;gap:12px;min-width:0;align-content:start">
      ${tools}
    </div>
  </div>`;
}
function selPanel() {
  const g = SB.gw, id = SB.sel, p = P[id], t = scoreMoves(SB.moves).weeks.find(w => w.gw === g).team;
  const ov = SB.ov[g] || {}, inXI = t.xi.includes(id), isCap = t.cap === id && t.capMine;
  const locked = SB.rules.locked.includes(id);
  return `<div class="bar"><h3 id="selHead" tabindex="-1">${esc(p.name)} · GW${g}</h3><button class="btn" data-cancel="1">Done</button></div>
    <div class="acts">
      ${inXI ? `<button class="btn ${isCap ? "primary" : ""}" data-act="cap">${isCap ? "Captain ✓" : "Make captain"}</button>` : ""}
      ${inXI ? `<button class="btn ${(ov.vice === id) ? "primary" : ""}" data-act="vice">${ov.vice === id ? "Vice ✓" : "Make vice"}</button>` : ""}
      <button class="btn ${(ov.bench || []).includes(id) || (ov.start || []).includes(id) ? "primary" : ""}" data-act="${inXI ? "bench" : "start"}">${inXI ? ((ov.start || []).includes(id) ? "Starting ✓ (tap to bench)" : "Bench him") : ((ov.bench || []).includes(id) ? "Benched ✓ (tap to start)" : "Start him")}</button>
      <button class="btn ${locked ? "primary" : ""}" data-act="lock">${locked ? "Locked ✓" : "Lock in plan"}</button>
      ${Object.keys(ov).some(k => k !== "start" && k !== "bench" || (ov[k] || []).length) ? `<button class="btn" data-act="reset">Reset GW${g} picks</button>` : ""}
    </div>
    <p class="note" style="margin:6px 0 10px">Captain, vice and bench choices apply to GW${g} only. A locked player is kept by Re-plan.</p>
    ${candidates()}`;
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

function replanPanel(inner) {
  const R = SB.rules, nm = i => esc(P[i]?.name || "?");
  const chips = (list, kind) => list.length ? list.map(i => `<button class="btn" data-unrule="${kind}:${i}" aria-label="Remove ${nm(i)}">${nm(i)} ✕</button>`).join(" ") : `<span class="muted">none</span>`;
  const caps = Object.entries(SB.ov).filter(([, o]) => o.cap).map(([g, o]) => `GW${g} ${nm(o.cap)}`).join(", ");
  return `${inner ? "" : '<div class="panel">'}<div class="bar"><h3>Re-plan for me</h3><span class="tag">${MODES[S.mode]}</span></div>
    <p class="note" style="margin-top:0">Runs the optimiser here in your browser with your rules, planning transfers, lineups and captains over ${PG.length} GWs.</p>
    <div class="rules">
      <span class="lbl">Keep</span><div>${chips(R.locked, "locked")}</div>
      <span class="lbl">Never pick</span><div>${chips(R.banned, "banned")} <span class="note">Ban a player from his info panel.</span></div>
      <span class="lbl">Booked transfers</span>${bookedTransfersHTML()}
      <span class="lbl">Captains</span><div>${caps || '<span class="muted">chosen by the optimiser</span>'}</div>
      <span class="lbl">Chips</span><div>${chipPinsHTML()}</div>
      <span class="lbl">Hits</span><div><select id="hitsSel" aria-label="Hits allowed" class="sel">${[["", "Only a necessary hit"], ["0", "No hits"]].map(([v, l]) => `<option value="${v}" ${String(R.maxHits ?? "") === v ? "selected" : ""}>${l}</option>`).join("")}</select></div>
    </div>
    <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:10px"><button class="btn primary" data-replan="1" ${SOLVE.busy ? "disabled" : ""}>${SOLVE.busy ? "Planning…" : "Re-plan"}</button><span class="note" id="replanMsg">${esc(SOLVE.msg)}</span></div>
    ${vsCurrentTeam()}${inner ? "" : "</div>"}`;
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
  return `<div class="chip-pins">${rows.join("")}</div><p class="note" style="margin:4px 0 0">Re-plan builds around these. Wildcard and Free Hit weeks' moves are free and keep your banked transfers; a Free Hit's moves last that week only.</p>`;
}
function setChipPin(k, g) {
  rememberPlan();
  const c = { ...(SB.chips || {}) };
  if (g) c[k] = +g; else delete c[k];
  SB.chips = cleanChips(c); SB.solved = null; SB.source = SB.moves.length ? "custom" : SB.source;
  sanitize(); saveSandbox();
}
// how much the plan adds over keeping the team you have, week by week, after hits
function vsCurrentTeam() {
  const base = baseScore(), plan = scoreMoves(SB.moves);
  const rows = plan.weeks.map((w, k) => { const b = base.weeks[k].team.pts, v = w.team.pts - 4 * w.hits;
    return `<tr><td>GW${w.gw}</td><td class="n">${w.n}${w.hits ? ` <span class="down">−${4 * w.hits}</span>` : ""}</td><td class="n">${f1(b)}</td><td class="n">${f1(v)}</td><td class="n ${v - b > 0.05 ? "up" : v - b < -0.05 ? "down" : ""}">${sgn(v - b)}</td></tr>`; }).join("");
  const gain = gainVsNone(plan, base), ftGap = plan.ftLeft - base.ftLeft, ftDelta = ftBonus(plan.ftLeft) - ftBonus(base.ftLeft);
  return `<div class="vscur"><div class="bar" style="margin:14px 0 6px"><h3>${SB.moves.length ? "Your plan" : "No moves yet"} vs no transfers</h3><b class="${gain > 0.05 ? "up" : gain < -0.05 ? "down" : ""}" style="font-size:var(--fs-lg)">${sgn(gain)}</b></div>
    <p class="note" style="margin-top:0">Over ${PG.length} GWs, after hits: ${f1(plan.tot)} projected points vs ${f1(base.tot)} if you keep your squad and just pick the best XI and captain each week.${ftGap ? ` The plan leaves ${plan.ftLeft} free transfer${plan.ftLeft === 1 ? "" : "s"} banked at the end against ${base.ftLeft} if you keep your squad, so the figure above ${ftDelta < 0 ? "takes off" : "adds"} ${f1(Math.abs(ftDelta))} (${ftScale() ? `falling scale ${ftScale().map(f1).join("/")}` : `${f1(ftValue())} a transfer`}); the weekly gains below are points only.` : ""}</p>
    <div class="tablebox"><table><thead><tr><th>GW</th><th class="n">Moves</th><th class="n">Keep team</th><th class="n">Plan</th><th class="n">Gain</th></tr></thead><tbody>${rows}</tbody></table></div></div>`;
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
function leanText() {
  // compare with the Balanced optimiser plan for the same squad, so the message shows what the strategy changed
  const balK = D.plans?.best ? "best" : null;
  const a = balK ? planTraits(scoreMoves(planMoves(D.plans[balK]))) : planTraits(baseScore()), b = planTraits(scoreMoves(SB.moves));
  const vs = balK ? "the Balanced plan" : "your current team", pct = (x, y) => y ? Math.round(100 * (x - y) / y) : 0;
  const hits = b.hits ? ` ${b.hits} hit${b.hits > 1 ? "s" : ""} taken.` : " No hits.";
  const sample = fieldSample();
  const hp = pct(b.haul, a.haul), own = sample ? `effective ownership of your XI among ${sample.label} ${Math.round(b.eo * 100)}% vs ${Math.round(a.eo * 100)}%` : "ownership sample unavailable";
  if (S.mode === "chase") return `Chase rank vs ${vs}: chance of 10+ point hauls ${hp >= 0 ? "+" : "−"}${Math.abs(hp)}%, ${own}.${hits}`;
  if (S.mode === "safe") return `Play safe vs ${vs}: ${own}, starters averaging ${Math.round(b.nailed)} nailed (vs ${Math.round(a.nailed)}).${hits}`;
  return `Balanced: purely the most projected points.${hits}`;
}
const SOLVE = { busy: false, msg: "", highs: null };
function loadScript(src) { return new Promise((res, rej) => { const s = document.createElement("script"); s.src = src; s.onload = res; s.onerror = () => rej(new Error("couldn't load " + src)); document.head.appendChild(s); }); }
async function getHighs() {
  if (SOLVE.highs) return SOLVE.highs;
  if (!window.FPLSolver) await loadScript("plan-solver.js");
  if (!window.Module) await loadScript("vendor/highs.js");
  SOLVE.highs = await window.Module({ locateFile: f => "vendor/" + f });
  return SOLVE.highs;
}
// The browser optimiser, shared by Re-plan (Your plan) and Optimise (Transfer paths). Plans moves, lineups and captains
// over PG for one strategy from your confirmed squad, with the rules given: locks and bans (rules.locked/banned), a
// stricter hit limit (rules.maxHits) and any captains you fixed (ov[gw].cap). Returns { moves, solved, none } or throws
// with a reason you can act on. status(msg) reports progress.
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
async function optimiseMoves(mode, { ov = {}, rules = SB.rules, poolExtra = [], status = () => {}, chips = {}, week1Moves = null, squad = null, sell = null, bank = null, ft0 = null, gws = null, maxMovesWeek = null, skipProfitRule = false } = {}) {
  const highs = await getHighs();
  status("Planning…");
  await new Promise(r => setTimeout(r, 30));
  const players = {};
  D.players.forEach(p => players[p.id] = { pos: p.pos, team: p.team, price: p.price, xp: p.xp, ok: p.ok !== false,
    p10: Object.fromEntries(Object.entries(p.dist || {}).map(([g, d]) => [g, d[0]])), nailed: p.nailed ?? 100 });
  const eo = fieldEO(), eoFrac = eo ? Object.fromEntries(Object.entries(eo).map(([k, v]) => [k, v / 100])) : null;
  const captains = {}; Object.entries(ov).forEach(([g, o]) => { if (o.cap) captains[g] = o.cap; });
  // Same rules as the server plans (optimise.strategy_plans): Balanced first, then Play safe / Chase rank held to their
  // points budget against it, no transfers unless they beat keeping the squad by the profit rule, and no hit but a
  // necessary hit (FL-300).
  // Missing input: no field ownership -> Play safe / Chase rank can't be worked out, so it says so and stops.
  // FL-075: every setting comes from the build (data.json plan_rules), the same numbers the server's plans used. A
  // data.json without them (older than FL-075) can't be re-planned the same way, so it says so instead of guessing.
  const R = D.plan_rules;
  const settings = window.FPLSolver.settingsFrom(R);
  const ruleKeys = ["safe_budget", "chase_budget", "min_profit", "necessary_hits", "out_penalty", "tie", "strategy"];
  if (!settings || ruleKeys.some(k => R[k] == null)) throw new Error("this data update doesn't carry the planner's settings; try again after the next refresh");
  if (mode !== "balanced" && !eoFrac) throw new Error(`${MODES[mode]} needs the field-ownership data, which isn't in this build`);
  const useGws = gws || PG;
  const common = { players, squad: squad || D.squad.map(s => s.id), sell: sell || Object.fromEntries(D.squad.map(s => [s.id, s.sell])), bank: bank ?? D.manager.bank,
    ft0: ft0 ?? Math.min(5, D.manager.free_transfers), gws: useGws, locked: rules.locked, banned: rules.banned, captains,
    maxHits: 0, poolExtra, ...settings, ...(maxMovesWeek != null ? { maxMovesWeek } : {}), chips, week1Moves, bookings: rules.bookings || [],
    ...(Array.isArray(D.scenarios) && D.scenarios.length ? { scenarios: D.scenarios } : {}) };
  // FL-005: keeping the squad still plays a pinned Bench Boost or Triple Captain (not transfers); a Wildcard or Free
  // Hit needs moves, so the no-transfers yardstick goes without them, as baseScore does
  const holdChips = Object.fromEntries(Object.entries(chips).filter(([k]) => k === "bboost" || k === "3xc"));
  const remake = () => { SOLVE.highs = null; return getHighs(); };
  const solveP = inp => window.FPLSolver.solve(SOLVE.highs || highs, inp, remake);
  const tryP = async inp => { try { return await solveP(inp); } catch (e) { return null; } };
  const hitsOf = r => r.weeks.reduce((a, w) => a + w.hits, 0);
  // FL-300, as optimise.strategy_plans: no strategy takes a hit for points. A necessary hit (at most
  // plan_rules.necessary_hits, first week only) is allowed only when NO hit-free plan can field eleven who can play:
  // a probe with every ruled-out player's (noChance) first-week xP set to plan_rules.out_penalty still starts one.
  // The hit plan is solved with the same penalty (then taken back out of its value), kept only if it starts fewer of
  // them than the probe and beats the hit-free plan (the strategy's, or Balanced's when it has none) by min_profit.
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
  const none = await solveP({ ...common, bookings: [], locked: [], banned: [], captains: {}, maxMovesWeek: 0, chips: holdChips });
  let bal = null, balErr = null;
  try { bal = await solveP(common); } catch (e) { balErr = e; }
  const balFree = bal;
  bal = await necessary(bal, common);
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
  let res = bal, stratInp = null;
  if (mode !== "balanced") {
    status(`Planning ${MODES[mode]}…`); await new Promise(r => setTimeout(r, 30));
    const st = R.strategy?.[mode] || {};
    let floor = mode === "safe" ? bal.value - R.safe_budget - R.tie : (bal || none).value - R.chase_budget;
    if (!skipProfitRule && !common.bookings.length && !forced.length && bal.value >= none.value + R.min_profit) floor = Math.max(floor, none.value + R.min_profit);
    const inp = { ...common, eo: eoFrac, floor, lam: st.lam || 0, haulW: st.haul_w || 0, nailW: st.nail_w || 0 };
    res = (await necessary(await tryP(inp), inp, balFree)) || bal;
    stratInp = inp;
  }
  // no moves for the sake of it (optimise.strategy_plans, FL-110; forced moves always stay): moves this week must beat
  // rolling this week (the same rules with no moves in the first gameweek) by min_profit, and a plan that only moves
  // later must beat keeping the squad by as much (FL-073). Missing roll plan (the solver found none): measured
  // against keeping the squad, as before.
  // The roll plan is worked out as the server's is: Balanced with no moves this week, then for Play safe / Chase rank
  // their own terms held to the same budget against Balanced's roll plan (falling back to it).
  // a Wildcard or Free Hit pinned to this week is a choice to move now, so there's no rolling it to compare against
  const chipNow = chips.wildcard === useGws[0] || chips.freehit === useGws[0];
  if (!skipProfitRule && !forced.length && !chipNow && res.moves.some(m => m.gw === useGws[0])) {
    status("Checking against rolling the transfer…"); await new Promise(r => setTimeout(r, 30));
    let roll = null;
    try { roll = await solveP({ ...common, week1Moves: 0 }); } catch (e) { roll = null; }
    if (roll && stratInp) {
      const floor = mode === "safe" ? roll.value - R.safe_budget - R.tie : roll.value - R.chase_budget;
      const ri = { ...stratInp, week1Moves: 0, floor };
      roll = (await tryP(ri)) || roll;   // failed: keep Balanced's roll
    }
    if (roll && res.value < roll.value + R.min_profit) res = roll;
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
async function runReplan() {
  if (SOLVE.busy) return;
  SOLVE.busy = true; SOLVE.msg = "Loading the optimiser…"; render();
  try {
    const t0 = performance.now();
    const scope = sbKey();
    const request = JSON.stringify([S.mode, SB.rules, SB.moves, SB.ov, SB.chips, PG]);
    const res = await optimiseMoves(S.mode, { ov: SB.ov, rules: SB.rules, poolExtra: SB.moves.map(m => m.in), chips: SB.chips || {}, status: m => { SOLVE.msg = m; render(); } });
    if (scope !== sbKey()) throw new Error("Your starting squad changed during Re-plan");
    if (request !== JSON.stringify([S.mode, SB.rules, SB.moves, SB.ov, SB.chips, PG])) throw new Error("Your plan settings changed during Re-plan");
    const before = scoreMoves(SB.moves).tot;
    setPlan(res.moves, "replan:" + S.mode, res.solved);
    const after = scoreMoves(SB.moves).tot, cur = baseScore().tot;
    SOLVE.msg = `Done in ${((performance.now() - t0) / 1000).toFixed(1)}s: ${res.moves.length} move${res.moves.length === 1 ? "" : "s"}, ${sgn(after - cur)} vs your current team (${sgn(after - before)} vs your previous plan). ${leanText()} Undo is in Your moves.`;
  } catch (e) {
    SOLVE.msg = "Re-plan failed: " + (e.message || e) + ". Your plan hasn't changed.";
  }
  SOLVE.busy = false; render();
}
// Replace a player: the eligible-player search (same position, affordable this week, at most 3 a club, not already
// owned). Choosing a candidate opens a preview first; "Add <name> to plan" makes the move (makeTransfer, so Undo works
// as for any edit). Drag-and-drop from the list still adds the move straight away, as before.
// Figures, all over the rest of the plan from the move's week (GW g to the plan's last week, H gameweeks):
//   - player forecast: the incoming player's projected points minus the outgoing player's (xpFrom over H weeks). The
//     list used PG.length weeks from g, which ran past the plan's end for a later week; it now uses H, as the preview.
//   - team change: the active plan's projected total after the move minus before (scoreMoves over the whole plan,
//     after hits, with the plan's chips), so lineups, captains and the bench are re-picked the way they will be.
//   - planning value: the same plus ftValue() for each free transfer banked at the end, the measure "vs no
//     transfers" uses; shown separately because it isn't projected points.
// Missing or ambiguous: a move FPL wouldn't allow (money, club limit) shows the reason and no Add button; a move that
// leaves a later week over budget or over a club limit is allowed (as before) and the preview says which week.
function replaceWith(g, out, inn) {
  let mv = SB.moves.map(m => ({ ...m }));
  const same = mv.find(m => m.gw === g && m.in === out);
  if (same) { same.in = inn; if (same.in === same.out) mv = mv.filter(m => m !== same); }
  else { mv = mv.filter(m => !(m.gw >= g && m.out === out)); mv.push({ gw: g, out, in: inn }); }
  return cleanMoves(mv, SB.chips || {});
}
function replacePreview(g, out, inn) {
  const pi = P[inn], po = P[out], why = canBuy(g, out, inn);
  const H = planLeft(g), span = planSpan(g);
  const head = `<div class="rp-h"><b>${esc(po.name)} → ${esc(pi.name)}</b><span class="muted">from GW${g}</span></div>`;
  if (why) return `<div class="rp" role="region" aria-label="Preview: ${esc(pi.name)} for ${esc(po.name)}">${head}<p class="verdict" style="margin:0">${esc(why)}</p></div>`;
  const before = scoreMoves(SB.moves), mv = replaceWith(g, out, inn), after = scoreMoves(mv, null, SB.chips || {});
  const base = baseScore(), wk = after.weeks.find(w => w.gw === g);
  const ind = xpFrom(inn, g, H) - xpFrom(out, g, H);
  const team = after.tot - before.tot;
  const hitsB = before.weeks.reduce((a, w) => a + w.hits, 0), hitsA = after.weeks.reduce((a, w) => a + w.hits, 0);
  const value = gainVsNone(after, base) - gainVsNone(before, base);
  // a later planned move of the same player is replaced by this one (makeTransfer's rule): say which, as it moves points
  const gone = SB.moves.filter(m => !mv.some(x => x.gw === m.gw && x.out === m.out && x.in === m.in) && !(m.gw === g && m.in === out));
  const later = after.weeks.filter(w => w.bank < 0 || w.over.length).map(w => `GW${w.gw}: ${w.bank < 0 ? `over budget by ${money(-w.bank)}` : `more than 3 from ${w.over.join(", ")}`}`);
  const cls = x => x > 0.05 ? "up" : x < -0.05 ? "down" : "";
  return `<div class="rp" role="region" aria-label="Preview: ${esc(pi.name)} for ${esc(po.name)}">${head}
    <p class="rp-base">Compared with your active plan, ${span} (${H} GW${H === 1 ? "" : "s"}).</p>
    <dl class="rp-g">
      <div><dt>${esc(pi.name)} vs ${esc(po.name)}</dt><dd class="${cls(ind)}">${sgn(ind)}</dd><dd class="pe-s">player xP: ${f1(xpFrom(inn, g, H))} vs ${f1(xpFrom(out, g, H))}</dd></div>
      <div><dt>Team projected points</dt><dd class="${cls(team)}">${sgn(team)}</dd><dd class="pe-s">plan total ${f1(before.tot)} → ${f1(after.tot)}, after hits</dd></div>
      <div><dt>Hit cost</dt><dd class="${hitsA > hitsB ? "down" : ""}">${hitsA > hitsB ? "−" + 4 * (hitsA - hitsB) : "No hit"}</dd><dd class="pe-s">${hitsA > hitsB ? "included in team points" : `${Math.max(0, wk.ft - wk.n)} free transfer${wk.ft - wk.n === 1 ? "" : "s"} left in GW${g}`}</dd></div>
      <div><dt>Bank after GW${g}</dt><dd class="${wk.bank < 0 ? "down" : ""}">${money(wk.bank)}</dd><dd class="pe-s">${wk.next} free transfer${wk.next === 1 ? "" : "s"} next week</dd></div>
    </dl>
    <p class="rp-val">Planning value ${sgn(value)}: ${ftScale() ? `team points plus banked free transfers at the end on a falling scale (${ftScale().map(f1).join("/")}; ${after.ftLeft} vs ${before.ftLeft})` : `team points plus ${f1(ftValue())} for each free transfer banked at the end (${after.ftLeft} vs ${before.ftLeft})`}. Not projected points.${SB.solved ? " The optimiser's own lineups are replaced by automatic picks once you edit, and that is counted in team points." : ""}</p>
    ${Math.abs(ind - team) > 0.05 ? `<p class="rp-val">The team figure differs from the player figure because only starters and the captain score: ${esc(pi.name)} may not start every week, lineups and captains are re-picked${gone.length ? ", and the move it replaces no longer counts" : ""}.</p>` : ""}
    ${gone.length ? `<p class="rp-warn">This replaces your planned ${gone.map(m => `GW${m.gw} move ${esc(P[m.out].name)} → ${esc(P[m.in].name)}`).join(" and ")}, which is counted in the team figure.</p>` : ""}
    ${later.length ? `<p class="rp-warn">${later.join(". ")}. You can still add it and fix that week later.</p>` : ""}
    <div class="acts"><button class="btn primary" data-pickadd="${inn}">Add ${esc(pi.name)} to plan</button><button class="btn" data-pickclose="1">Not now</button></div></div>`;
}
function candidates() {
  const g = SB.gw, out = SB.sel, po = P[out];
  const sq = squadAt(g);
  const budget = bankAt(g) + (D.squad.some(s => s.id === out) && !SB.moves.some(m => m.in === out) ? sellPrice(out) : po.price);
  const cc = clubCounts(sq.filter(i => i !== out));
  const q = (SB.q || "").toLowerCase();
  const H = PG.filter(x => x >= g).length;
  const base = xpFrom(out, g, H);
  const list = D.players.filter(p => p.pos === po.pos && !sq.includes(p.id) && p.ok !== false && p.price <= budget + 1e-9 && (cc[p.team] || 0) < 3 && (!q || (p.name + " " + p.full).toLowerCase().includes(q)))
    .map(p => ({ p, v: xpFrom(p.id, g, H) })).sort((a, b) => b.v - a.v).slice(0, 30);
  return `<div class="bar"><h3>Replace ${esc(po.name)} from GW${g}</h3><button class="btn" data-cancel="1">Cancel</button></div>
    <p class="note" style="margin-top:0">Budget ${money(budget)} · ${esc(po.name)} projects ${f1(base)} over the rest of the plan (${H} GW${H === 1 ? "" : "s"}). Each row: the player's xP over the same weeks and the difference from ${esc(po.name)}. Choose one to preview the move.</p>
    <div class="filters"><input type="search" id="candq" placeholder="Search ${po.pos}s" value="${esc(SB.q)}" aria-label="Search replacements"></div>
    <div class="candlist">${list.map(({ p, v }) => `<button class="cand${SB.pick === p.id ? " on" : ""}" data-pick="${p.id}" aria-expanded="${SB.pick === p.id}"><span class="pname">${esc(p.name)} <span class="muted">${T[p.team].short} · ${money(p.price)}</span>${playerTags(p, 2)}</span><span class="${v > base ? "up" : "down"} mono">${sgn(v - base)}</span><b>${f1(v)}</b><span class="d">${GWS.filter(x => x >= g).slice(0, 4).map(x => `GW${x} ${fxFor(p.team, x).map(oppTxt).join("+") || "–"} ${xpCell(p.id, x)}`).join(" · ")}${p.status !== "a" ? ` · <span class="down">${esc(p.news)}</span>` : ""}</span></button>${SB.pick === p.id ? replacePreview(g, out, p.id) : ""}`).join("") || `<p class="muted">No affordable ${po.pos}s fit the budget and club limits.</p>`}</div>`;
}
