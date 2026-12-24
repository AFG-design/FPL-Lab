// Squad rating: your 15 against the best squad for the same money and the average top-10k team.
const RATE = { key: "", res: null };
// The 0-100 scale, shared by Home's Squad rating and FPL School so the two always agree.
// 50 = the top-10k average, 100 = the best 15 for the money. Below 50 the scale has its own floor: 0 = 30% fewer
// projected points than the top-10k average (RATING_FLOOR). It used to fall at the same rate as the 50-100 half,
// which is set by the (often small) gap between the field and the best squad, so a team a couple of points a week
// behind the field could score close to 0.
// Missing inputs: no top-10k figure (crowd file not saved) -> 100 = the best squad, 0 = no points (as before); no best
// squad yet (FPL School still solving) and ahead of the field -> 50 x your points / the field's (as before).
const RATING_FLOOR = 0.7;
function ratingScore(mine, field, best) {
  let s = null;
  if (field != null && field > 0 && mine <= field) s = 50 * (mine - RATING_FLOOR * field) / ((1 - RATING_FLOOR) * field);
  else if (field != null && best != null && best > field) s = 50 + 50 * (mine - field) / (best - field);
  else if (best) s = 100 * mine / best;
  else if (field) s = 50 * mine / field;
  return s == null ? null : Math.max(0, Math.min(100, Math.round(s)));
}
function ratingWord(s) { return s >= 85 ? "Excellent" : s >= 65 ? "Strong" : s >= 50 ? "Above average" : s >= 35 ? "Below average" : "Needs work"; }
function squadRatingData() {
  const R = D.rating; if (!R || !D.squad.length) return null;
  const key = D.meta.built + "|" + S.mode + "|" + mvKey(SB.moves) + "|" + JSON.stringify(SB.chips || {}); if (RATE.key === key) return RATE.res;
  const ids = D.squad.map(s => s.id), gws = R.gws.filter(g => GWS.includes(g));
  const pts = sq => gws.reduce((a, g) => a + bestXI(sq, g, null).pts, 0);
  const mine = pts(ids), best = R.best.weeks.reduce((a, b) => a + b, 0), field = R.field ? R.field.reduce((a, b) => a + b, 0) : null;
  const toScore = v => ratingScore(v, field, best);
  const score = toScore(mine);
  // Uplift (K1): the same squad after Your plan's moves, scored the same way (best XI + captain each week, no lineup
  // choices of yours, so it compares like with like), minus 4 a hit. Hits follow FPL's free-transfer rule from your
  // real free transfers. Moves outside the rating's weeks don't count. No moves: the same number, said as such.
  const mv = SB.moves.filter(m => gws.includes(m.gw));
  // Wildcard and Free Hit weeks: free moves, and a Free Hit's squad lasts that week only (ftTable, squadAt).
  const chips = SB.chips || {}, wks = ftTable(mv, gws, chips), hits = wks.reduce((a, w) => a + w.hits, 0);
  const afterPts = wks.reduce((a, w) => a + bestXI(squadAt(w.gw, mv, chips), w.gw, null).pts - 4 * w.hits, 0);
  const plan = { name: planName(), moves: mv, hits, pts: afterPts, score: toScore(afterPts) };
  const x5 = i => gws.reduce((a, g) => a + xpg(i, g), 0);
  const K = { GKP: 1, DEF: 4, MID: 4, FWD: 2 }, NAME = { GKP: "Goalkeepers", DEF: "Defence", MID: "Midfield", FWD: "Attack" };
  const top = (list, pos) => list.filter(i => P[i]?.pos === pos).map(x5).sort((a, b) => b - a).slice(0, K[pos]).reduce((a, b) => a + b, 0);
  const pos = Object.keys(K).map(k => { const a = top(ids, k), b = top(R.best.squad, k), pct = b ? a / b : 1;
    return { k, name: NAME[k], pct, grade: pct >= 0.95 ? "A" : pct >= 0.85 ? "B" : pct >= 0.75 ? "C" : "D" }; });
  // weakest links: the single transfer that adds most to your squad's best XI + captain over the same weeks
  const bank = D.manager.bank, base = mine;
  const links = ids.map(out => {
    const po = P[out]; if (!po) return null;
    const budget = bank + sellPrice(out), cc = clubCounts(ids.filter(i => i !== out));
    const cands = D.players.filter(p => p.pos === po.pos && !ids.includes(p.id) && p.ok !== false && p.price <= budget + 1e-9 && (cc[p.team] || 0) < 3)
      .sort((a, b) => x5(b.id) - x5(a.id)).slice(0, 12);
    let bestIn = null, gain = 0;
    cands.forEach(p => { const v = pts(ids.map(i => i === out ? p.id : i)) - base; if (v > gain) { gain = v; bestIn = p.id; } });
    return bestIn ? { out, in: bestIn, gain } : null;
  }).filter(Boolean).sort((a, b) => b.gain - a.gain).filter((l, k, arr) => arr.findIndex(x => x.in === l.in) === k).slice(0, 3);
  const own = D.crowd?.top10k?.own, xi0 = bestXI(ids, gws[0], null).xi;
  const tmpl = own ? xi0.reduce((a, i) => a + (own[i] || 0), 0) / xi0.length : null;
  RATE.key = key; RATE.res = { score, mine, best, field, gws, pos, links, tmpl, budget: R.budget, plan };
  return RATE.res;
}
// The panel (FL-357): one score on one 0-100 scale (you, your plan, the top-10k average, the best squad), then the four
// positions, then single transfers. Missing or thin inputs: no top-10k figure -> no 50 mark, and the text compares with
// the best squad only; no moves planned -> no plan line; a transfer worth under RATE_MIN_GAIN points isn't offered (the
// panel says when none is left); one the plan already makes says so instead of offering it again.
const RATE_MIN_GAIN = 1;
function squadRatingPanel() {
  const r = squadRatingData(); if (!r) return "";
  const word = ratingWord(r.score), span = `GW${r.gws[0]}–${r.gws[r.gws.length - 1]}`;
  const n = i => esc(P[i]?.name || "?"), d = r.field != null ? r.mine - r.field : null, short = r.best - r.mine;
  const plan = r.plan.moves.length ? r.plan : null, dp = plan ? plan.pts - r.mine : 0;
  const bought = new Set(r.plan.moves.map(m => m.in)), sold = new Set(r.plan.moves.map(m => m.out));
  const links = r.links.filter(l => l.gain >= RATE_MIN_GAIN);
  const act = l => bought.has(l.in) ? `<span class="muted rl-in">${n(l.in)} is in your plan</span>` : sold.has(l.out) ? `<span class="muted rl-in">Sold in your plan</span>`
    : `<button class="btn sm" data-rateplan="${l.out}:${l.in}">Add to plan</button>`;
  return `<div class="panel rating" id="squad-rating"><div class="bar"><h3>${term("rating", "Squad rating")}</h3><span class="muted">${span}, no transfers</span></div>
    <div class="rate-head"><p class="rate-num"><b>${r.score}</b><span>/100</span></p>
      <div><b class="rate-word">${word}</b><p>${f1(r.mine)} projected points${d != null ? `, <span class="${d >= 0 ? "up" : "down"}">${f1(Math.abs(d))} ${d >= 0 ? "ahead" : "behind"}</span>${d >= 0 ? " of" : ""} the average top-10k team` : ""}${short > 0.05 ? `${d != null ? " and" : ","} ${f1(short)} short of the best squad for ${money(r.budget)}` : ""}.</p></div></div>
    <div class="rate-scale" role="img" aria-label="On a scale of 0 to 100: your squad ${r.score}${plan ? `, with ${esc(plan.name)} ${plan.score}` : ""}${r.field != null ? ", the average top-10k team 50" : ""}, the best squad for ${money(r.budget)} 100">
      <div class="rate-track">${plan && plan.score > r.score ? `<i class="rate-plan" style="width:${plan.score}%"></i>` : ""}<i class="rate-you" style="width:${r.score}%"></i>${r.field != null ? '<i class="rate-mid"></i>' : ""}</div>
      <div class="rate-ends" aria-hidden="true"><span>0</span>${r.field != null ? `<span class="rate-avg"><b>50</b> Top-10k average<span class="rate-p"> · ${f1(r.field)} pts</span></span>` : ""}<span><b>100</b> Best squad<span class="rate-p"> · ${f1(r.best)} pts</span></span></div>
    </div>
    ${plan ? `<p class="rate-uplift"><i class="${plan.score > r.score ? "rate-key" : ""}" aria-hidden="true"></i><b>${r.score} → ${plan.score}</b> with ${esc(plan.name)} <span class="${dp > 0.05 ? "up" : dp < -0.05 ? "down" : "muted"}">${sgn(dp)} pts${plan.hits ? ` after ${plan.hits} hit${plan.hits > 1 ? "s" : ""}` : ""}</span></p>` : ""}
    <div class="rate-cols">
      <section><h4>By position</h4><p class="muted rate-sub">Your best starters' points against the best squad's</p>
        <ul class="rate-pos">${r.pos.map(p => `<li><b>${p.name}</b><span class="rate-bar"><i class="rb-${p.grade}" style="width:${Math.min(100, Math.round(p.pct * 100))}%"></i></span><span class="n">${Math.round(p.pct * 100)}%</span><span class="grade g-${p.grade}">${p.grade}</span></li>`).join("")}</ul></section>
      <section><h4>Best single transfers</h4><p class="muted rate-sub">Extra points over ${span}, from the squad you have now</p>
        ${links.length ? `<ul class="rate-links">${links.map(l => `<li><span class="rl-move"><button data-p="${l.out}" class="linkish">${n(l.out)}</button> <span class="muted">→</span> <button data-p="${l.in}" class="pname linkish">${n(l.in)}</button> <span class="muted">${money(P[l.in].price)}</span></span><span class="rl-gain up">+${f1(l.gain)}</span>${act(l)}</li>`).join("")}</ul>`
          : `<p class="rate-none">No single transfer adds a point or more over these weeks.</p>`}
        ${r.tmpl != null ? `<p class="rate-own"><b>${r.tmpl.toFixed(0)}%</b> average top-10k ownership of your XI${r.tmpl > 55 ? ": quite template" : r.tmpl < 30 ? ": lots of differentials" : ""}</p>` : ""}</section>
    </div>
    <details class="rate-how"><summary>How it's scored</summary><p class="note">50 = the average top-10k team (from their last published teams), 100 = the best 15 you could buy for the same money and hold for these weeks, 0 = 30% fewer projected points than the top-10k average. Best XI and captain each week.${plan ? ` "With ${esc(plan.name)}" scores the squad after its moves the same way, minus 4 a hit.` : ""} Transfers worth under ${RATE_MIN_GAIN} point aren't listed.</p></details></div>`;
}

// Home: the rating as a tile (FL-359); the full panel is on Planner -> Plan. No rating data: no tile.
function squadRatingTile() {
  const r = squadRatingData(); if (!r) return "";
  const plan = r.plan.moves.length ? r.plan : null;
  return `<section class="panel side sqr" aria-label="Squad rating"><div class="side-h"><h3>${term("rating", "Squad rating")}</h3><button class="linkish" data-sqrgo="1">Full rating →</button></div>
    <p class="tile-n"><b>${r.score}</b><span>/100, ${ratingWord(r.score).toLowerCase()}</span>${plan ? `<span class="tile-r${plan.score > r.score ? " up" : ""}">${plan.score} with your moves</span>` : ""}</p>
    <div class="rate-track" aria-hidden="true">${plan && plan.score > r.score ? `<i class="rate-plan" style="width:${plan.score}%"></i>` : ""}<i class="rate-you" style="width:${r.score}%"></i>${r.field != null ? '<i class="rate-mid"></i>' : ""}</div>
    ${r.field != null ? '<p class="hub-cap">The mark is the average top-10k team</p>' : ""}</section>`;
}

// FL-275: Squad Rotation & Bench-Cover Check ("Hidden traps") using ESPN slot_minutes, nailed scores, and next-5 GW FDR.
function playerSlotShare(p) {
  const sl = T[p?.team]?.slots;
  const W = sl?.last5?.formations?.length ? sl.last5 : sl?.formations?.length ? sl : null;
  if (!W || !W.total_mins) return null;
  let mins = 0;
  W.formations.forEach(f => (f.slots || []).forEach(s => (s.players || []).forEach(pl => {
    if (pl.id === p.id) mins += pl.mins || 0;
  })));
  return { pct: Math.round(100 * mins / W.total_mins), matches: W.matches || 0, isL5: W === sl.last5 };
}

function squadTrapsData(me, w0) {
  if (!me || !w0 || !PG?.length) return null;
  const traps = [];
  const rotRisks = [];
  (me.xi || []).forEach(id => {
    const p = P[id];
    if (!p || p.status !== "a") return;
    const sh = playerSlotShare(p);
    if (sh && sh.matches >= 3 && sh.pct < 70) {
      rotRisks.push({ id, name: p.name, detail: `${sh.pct}% of ${T[p.team]?.short || "club"}'s mins (${sh.isL5 ? `last ${sh.matches}` : `${sh.matches} games`})` });
    } else if (!sh && (p.nailed ?? 100) < 70) {
      rotRisks.push({ id, name: p.name, detail: `Nailed ${p.nailed ?? 0} (no ESPN slot minutes)` });
    }
  });
  if (rotRisks.length) {
    traps.push({
      tone: rotRisks.length >= 2 ? "bad" : "warn",
      title: `${rotRisks.length} starter${rotRisks.length === 1 ? "" : "s"} with rotation risk`,
      body: rotRisks.map(r => `<button data-p="${r.id}" class="linkish pname">${esc(r.name)}</button> <span class="muted">(${esc(r.detail)})</span>`).join(" · "),
    });
  }

  const benchOut = (me.bench || []).map(id => P[id]).filter(p => p && p.pos !== "GKP");
  const nailedBench = benchOut.filter(p => p.status === "a" && (p.nailed ?? 0) >= 70);
  if (benchOut.length && nailedBench.length <= 1) {
    traps.push({
      tone: nailedBench.length === 0 ? "bad" : "warn",
      title: `Thin bench cover: ${nailedBench.length} of ${benchOut.length} outfield subs nailed`,
      body: benchOut.map(p => `<button data-p="${p.id}" class="linkish pname">${esc(p.name)}</button> <span class="muted">(Nailed ${p.nailed ?? 0}${p.status !== "a" ? ", flagged" : ""})</span>`).join(" · "),
    });
  }

  const defs = (w0.sq || []).map(id => P[id]).filter(p => p && p.pos === "DEF");
  if (defs.length >= 3) {
    const gws = PG.slice(0, 5);
    let worst = null;
    gws.forEach(gw => {
      const tough = defs.filter(p => {
        const fx = fxFor(p.team, gw);
        return !fx.length || fx.every(f => (f.d ?? 3) >= 4);
      });
      if (tough.length >= 3 && (!worst || tough.length > worst.tough.length)) {
        worst = { gw, tough };
      }
    });
    if (worst) {
      traps.push({
        tone: worst.tough.length >= 4 ? "bad" : "warn",
        title: `GW${worst.gw} defender fixture clash: ${worst.tough.length} of ${defs.length} in tough/blank games`,
        body: worst.tough.map(p => `<button data-p="${p.id}" class="linkish pname">${esc(p.name)}</button> <span class="muted">(${esc(fxText(p, worst.gw))})</span>`).join(" · "),
      });
    }
  }
  return { traps, gws: PG.slice(0, 5) };
}

// Home's "Before the deadline" list: each trap as one item [tone, html, counts], or one "clear" line saying what was
// checked. No data to check (no plan week): no line at all, rather than a "clear" it didn't earn.
function squadTrapsItems(me, w0) {
  const res = squadTrapsData(me, w0);
  if (!res) return [];
  const { traps, gws } = res, span = `GW${gws[0]}–${gws[gws.length - 1]}`;
  const how = `Checks starting-XI minute share (under 70% over the last 5 ESPN games, or Nailed under 70), outfield bench cover (Nailed 70+) and ${span} defender fixture clashes (FDR 4–5 or blank).`;
  if (!traps.length) return [["good", `<b>Rotation &amp; bench check:</b> no hidden traps. Every starter has strong recent minutes, 2+ nailed outfield subs, no ${span} week with 3+ defenders in tough fixtures. <span class="muted" title="${how}">How it's checked</span>`, false]];
  return traps.map(t => [t.tone, `<b>${t.title}:</b> ${t.body}`, true]);
}

