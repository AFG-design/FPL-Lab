// Planner page: three tabs.
//   Plan      one recommendation for this gameweek from the server optimiser, for the strategy picked in its switch
//             (Balanced / Play safe / Chase rank), with the roll next to it, the XI it leaves you and your flagged
//             players, then the full Squad rating (components/rating.js; Home shows it in one line). Picking here only
//             previews; "Make this my active plan" adopts it (pvPlan).
//   Edit      the full editor (views/planner.js): your moves, the pitch, and Suggestions, Captains, Re-plan with my
//             rules and Drafts as folds under it
//   Compare   every path (Hold, the strategies, your saved paths) in one table (views/tpaths.js); the strategy details
//             table (pvCompare: field ownership, haul chance, FTs left) sits under it
// S.pview keeps "plan", "edit" or "compare"; the older "mine" and "suggest" (and a strategy name) open Plan (pvView).
//
// Missing or ambiguous data, and what each tab does about it:
//   - No plans for a strategy (build.py skips Play safe and Chase rank when the field-ownership file is missing):
//     Plan says so and offers the editor. It never shows another strategy's plan in its place (plan.js `mk` falls
//     back to Balanced; these tabs deliberately don't use it). validate.py warns on the Health page.
//   - A plan move naming a player no longer in data.json: the move is dropped and the tab says how many were dropped.
//   - Projections resting on assumptions (no return date, no chance given): the pitch marks them as before
//     (dotted xP, "Assumed — no official data"), and Plan counts them.
//   - No field ownership (crowd data): the Compare "field ownership" row shows "–" rather than 0%.

const PVIEWS = [["plan", "Plan"], ["edit", "Edit"], ["rebuild", "Rebuild"], ["compare", "Compare"]];
const PV_MODES = ["balanced"];
const PV_VARIANTS = ["roll", "one", "two", "three", "best"];
const PV_VAR_LABEL = { roll: "Roll", one: "1 move", two: "2 moves", three: "3 moves", best: "Optimal" };
const PV = { gw: null, variant: {} };   // gameweek on the pitch and the variant picked (this visit only)

// plan keys for Balanced (variants with identical moves, e.g. "2 moves" and "Optimal", are shown once)
function pvKeys(mode = "balanced") {
  const pl = D.plans || {}, seen = new Set();
  return PV_VARIANTS.map(k => mode === "balanced" ? k : `${mode}_${k}`).filter(k => {
    if (!pl[k]) return false;
    const sig = mvKey(planMoves(pl[k]));
    if (seen.has(sig)) return false;
    seen.add(sig); return true;
  });
}
// the variant the tab opens on: the build's recommended plan (D.recommended, FL-108)
function pvKey(mode = "balanced") {
  const keys = pvKeys(mode); if (!keys.length) return null;
  const want = PV.variant[mode];
  if (want && keys.includes(want)) return want;
  const rec = recommendedPlan();
  return rec && keys.includes(rec) ? rec : keys[0];
}
// run fn with no hand-picked captain/bench choices, so these tabs show the optimiser's view rather than your edits
function withMode(mode, fn) {
  const keep = { mode: S.mode, ov: SB.ov };
  S.mode = "balanced"; SB.ov = {};
  try { return fn(); } finally { S.mode = keep.mode; SB.ov = keep.ov; }
}
let _pv = { key: "", res: {} };
function pvCacheKey() { return `${D.meta.built}|${PG.join(",")}|${D.squad.map(s => s.id).join("-")}|${JSON.stringify(PV.variant)}`; }
function pvBase() {
  const key = pvCacheKey();
  if (_pv.key !== key) _pv = { key, res: {} };
  return _pv.res.base || (_pv.res.base = withMode("balanced", () => scoreMoves([])));
}
// The server optimiser's plan: its own XI and captain each week. A week the server plan doesn't cover (the 6-GW view
// of a 5-GW plan) or whose squad no longer matches (a dropped move) gets no transfers and the best XI by projected
// points, and is marked `filled`.
function planScore(pl, moves) {
  const byGw = Object.fromEntries(pl.weeks.map(w => [w.gw, w]));
  let tot = 0;
  const weeks = ftTable(moves).map(r => {
    const sq = squadAt(r.gw, moves), have = new Set(sq), w = byGw[r.gw];
    let team, filled = false;
    if (w && [...w.xi, ...w.bench].every(i => have.has(i)) && w.xi.includes(w.captain)) {
      team = { xi: w.xi, bench: w.bench, cap: w.captain, vice: w.vice, pts: w.xi.reduce((a, i) => a + xpg(i, r.gw), 0) + xpg(w.captain, r.gw) };
    } else { team = withMode("balanced", () => bestXI(sq, r.gw, {})); filled = true; }
    tot += team.pts - 4 * r.hits;
    return { ...r, team, sq, bank: bankAt(r.gw, moves), over: [], filled };
  });
  return { weeks, tot, ftLeft: weeks.length ? weeks[weeks.length - 1].next : 0 };
}
function useModelPlan(key) {
  const plan = D.plans[key], moves = cleanMoves(planMoves(plan));
  activatePlan({ moves, mode: "balanced", solved: solvedFrom(planScore(plan, moves)) }, "plan:" + key);
}
function pvRule() {
  const R = D.plan_rules || {}, n = x => (x ?? 0).toFixed(x % 1 ? 1 : 0);
  const profit = R.min_profit != null ? ` It only suggests a move this week if it beats rolling the transfer by at least ${n(R.min_profit)} point${R.min_profit === 1 ? "" : "s"} over the plan, and only plans moves later if they beat keeping your squad by as much.` : "";
  // FL-300: necessary-hit rule (optimise.strategy_plans); missing setting: not described
  const hits = R.necessary_hits != null ? ` It never takes a hit for points. The only exception is a necessary hit: at most ${R.necessary_hits} this week, when even after your free transfers and bench your best team would start a player with no chance of playing, and only if it still beats not taking it by ${n(R.min_profit ?? 1)} point${R.min_profit === 1 ? "" : "s"}.` : "";
  return `Goes for the most projected points.${profit}${hits}`;
}
// FL-140: say when the solve stopped at its time limit (the best plan found, not proven best)
function pvSolveNote(pl) {
  if (!pl) return "";
  const t = [];
  if (pl.optimal === false) t.push("The optimiser stopped at its time limit: this is the best plan it found, not proven the best.");
  return t.length ? `<p class="note">${t.join(" ")}</p>` : "";
}
// the optimiser's plan, against the My team baseline
function pvStrat(mode = "balanced") {
  pvBase();
  if (_pv.res[mode]) return _pv.res[mode];
  const key = pvKey(mode);
  if (!key) return (_pv.res[mode] = { mode, key: null });
  const pl = D.plans[key];
  const wanted = pl.weeks.filter(w => PG.includes(w.gw)).reduce((a, w) => a + (w.in || []).length, 0);
  const raw = planMoves(pl).filter(m => PG.includes(m.gw) && P[m.in] && P[m.out]);
  const moves = cleanMoves(raw);
  const sc = planScore(pl, moves);
  const base = pvBase();
  const gain = gainVsNone(sc, base);
  const traits = withMode("balanced", () => planTraits(sc));
  const res = { mode, key, moves, sc, gain, conf: verdict(gain, 3, 1), dropped: wanted - moves.length, traits,
    hits: sc.weeks.reduce((a, w) => a + w.hits, 0), filled: sc.weeks.filter(w => w.filled).map(w => w.gw) };
  _pv.res[mode] = res;
  return res;
}
const pvGw = () => (PV.gw && PG.includes(PV.gw) ? PV.gw : PG[0]);
const pvFresh = (moves, g) => new Set(moves.filter(m => m.gw <= g).map(m => m.in));

// the open tab: an older build stored "mine", "suggest" or a strategy name; all of those open Plan now
const pvView = () => (["edit", "rebuild", "compare"].includes(S.pview) ? S.pview : "plan");
function pvTabs() {
  const pv = pvView();
  return `<div class="seg pviews" role="tablist" aria-label="Planner views">${PVIEWS.map(([k, l]) => {
    let tag = "";
    if (k === "plan") { const r = pvStrat("balanced"); tag = r.key ? `<small class="${r.gain > 0.05 ? "up" : r.gain < -0.05 ? "down" : ""}" title="vs no transfers over ${PG.length} GWs, ${GAIN_NOTE()}">${sgn(r.gain)}</small>` : "<small>–</small>"; }
    if (k === "edit" && SB.moves.length) tag = `<small>${SB.moves.length} move${SB.moves.length === 1 ? "" : "s"}</small>`;
    if (k === "rebuild" && typeof RB !== "undefined" && RB.active && RB.gw === SB.gw) { const mc = rbDiff().movesCount; if (mc) tag = `<small>${mc} draft</small>`; }
    // FL-124: tabs say which is selected with aria-selected only (aria-pressed is for toggle buttons), as Home's do
    return `<button type="button" role="tab" id="pvtab-${k}" data-pview="${k}" aria-selected="${pv === k}" aria-controls="pvpanel" tabindex="${pv === k ? 0 : -1}">${l}${tag}</button>`;
  }).join("")}</div>`;
}
function pvGwSel(weeks, g) {
  return `<div class="gwsel" role="group" aria-label="Gameweek">${weeks.map(w => `<button data-pvgw="${w.gw}" aria-pressed="${w.gw === g}">GW${w.gw}<small>${w.n ? `${w.n} move${w.n === 1 ? "" : "s"}${w.hits ? ` · −${4 * w.hits}` : ""} · ` : ""}${f1(w.team.pts)} xP</small></button>`).join("")}</div>`;
}

function pvMissing() {
  return `<p class="verdict" style="margin:0">The optimiser didn't produce any plans in this build. Nothing is shown in its place. Try again after the next refresh, or plan it yourself.</p>
    <div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn" data-pvgo="edit">Plan it yourself</button></div>`;
}
// one plan variant scored the way pvStrat scores the open one (planScore, vs no transfers with banked FTs counted)
function pvKeyScore(key) {
  pvBase();
  const c = "k:" + key; if (_pv.res[c]) return _pv.res[c];
  const pl = D.plans[key], moves = cleanMoves(planMoves(pl).filter(m => PG.includes(m.gw) && P[m.in] && P[m.out]));
  const sc = planScore(pl, moves);
  return (_pv.res[c] = { key, moves, sc, gain: gainVsNone(sc, pvBase()) });
}
const pvIsRoll = k => k.split("_").pop() === "roll";

/* ---------- Plan: one recommendation ---------- */
// FL-307: one plan (Balanced) plus the "For your rank" options in Edit (FL-305).
function pvPlan() {
  const mode = "balanced", r = pvStrat(mode), g0 = PG[0];
  const fh = D.meta.fh_restored ? `<p class="note" style="margin:0">Free Hit active in GW${D.meta.picks_gw}: plans start from the squad and bank FPL gives back for GW${g0} (your GW${D.meta.squad_gw} team).</p>` : "";
  if (!r.key) return `<section class="panel pvrec" aria-labelledby="pvRecH"><h3 id="pvRecH">Your plan</h3>${pvMissing()}</section>${fh}`;
  const g = pvGw(), wk = r.sc.weeks.find(w => w.gw === g), t = wk.team, base = pvBase(), bw = base.weeks.find(w => w.gw === g);
  const w0 = r.sc.weeks[0], now = r.moves.filter(m => m.gw === g0);
  const keys = pvKeys(mode), rec = recommendedPlan();
  const cls = x => x > 0.05 ? "up" : x < -0.05 ? "down" : "";
  const xin = m => xpFrom(m.in, g0, planLeft(g0)) - xpFrom(m.out, g0, planLeft(g0));
  const movesHTML = now.length ? now.map(m => `<div class="sugg">
      <div class="sg-top"><div class="move"><span class="out">▼ ${esc(P[m.out].name)}</span><span class="in">▲ <button data-p="${m.in}" class="linkish">${esc(P[m.in].name)}</button></span><span class="muted mono">${money(P[m.in].price)} · <span class="club-dot" style="--club:${clubCol(P[m.in])}" aria-hidden="true"></span>${T[P[m.in].team].short}</span></div>
        <span class="sg-gain ${xin(m) > 0.05 ? "up" : "down"}" title="Player xP over ${planSpan(g0)}, in minus out">${sgn(xin(m))}</span></div>
      <div class="sg-meta"><span class="fx sgfx">${fxChips(P[m.in], g0, 4)}</span><span class="muted" style="font-size:var(--fs-xs)">player xP over ${planSpan(g0)}, in minus out</span></div>
      <details class="sg-whyd"><summary>Why this move?</summary><div class="sg-why"><b>Out:</b> ${whyOut(m.out, g0)}<br><b>In:</b> ${whyIn(m.in, g0)}</div></details></div>`).join("")
    : `<p class="pv-lead">Roll the free transfer${w0.next > w0.ft ? `: you'll have ${w0.next} next week` : ""}.</p>`;
  const words = ["No", "One", "Two", "Three", "Four", "Five"];
  const cost = now.length ? `<p class="note" style="margin:0">${words[now.length] || now.length} move${now.length === 1 ? "" : "s"} in GW${g0} · ${w0.n} of ${w0.ft} free transfer${w0.ft === 1 ? "" : "s"} used${w0.hits ? ` · <span class="down">${w0.hits} hit (−${4 * w0.hits})</span>` : " · no hit"} · ${money(w0.bank)} in the bank after</p>` : "";
  // the other side of the choice
  const altKey = pvIsRoll(r.key) ? keys.filter(k => !pvIsRoll(k)).pop() : keys.find(pvIsRoll);
  let alt = "";
  if (altKey) {
    const a = pvKeyScore(altKey), a0 = a.sc.weeks[0], an = a.moves.filter(m => m.gw === g0).length;
    const what = pvIsRoll(altKey) ? `Or roll the free transfer${a0.next > a0.ft ? ` (${a0.next} free next week)` : ""}` : `Or the most points: ${an} move${an === 1 ? "" : "s"} in GW${g0}${a0.hits ? `, ${a0.hits} hit` : ""}`;
    alt = `<button class="pvalt" data-pvvar="${mode}:${altKey}"><span>${what}</span><b class="${cls(a.gain)}">${sgn(a.gain)}</b></button>`;
  }
  const drafts = getDrafts();
  const active = sameMoves(SB.moves, r.moves);
  const status = active ? `<span>This is your <b>active plan</b>. This week and Rivals use it.</span>`
    : `<span><span class="lbl">Previewing</span> picking here changes nothing until you make it your plan. Your active plan is <b>${esc(planName())}</b>.</span>`;
  const varSeg = keys.length > 1 ? `<div class="bar" style="margin:0"><span class="lbl">GW${g0} moves</span><div class="seg" role="group" aria-label="Moves this week">${keys.map(k => {
    const v = k.split("_").pop();
    return `<button data-pvvar="${mode}:${k}" aria-pressed="${k === r.key}">${PV_VAR_LABEL[v]}${k === rec ? " ★" : ""}</button>`;
  }).join("")}</div></div><p class="note" style="margin:0">★ the pick: ${D.plan_rules?.recommend_margin != null ? `the fewest moves within ${D.plan_rules.recommend_margin} point${D.plan_rules.recommend_margin === 1 ? "" : "s"} of the best` : "the build’s recommended plan"}. Each option is the best plan with that many moves this week.</p>` : "";
  const timeline = r.sc.weeks.map(w => {
    const mv = r.moves.filter(m => m.gw === w.gw);
    const b = base.weeks.find(x => x.gw === w.gw).team.pts, v = w.team.pts - 4 * w.hits;
    return `<tr><td>GW${w.gw}${w.filled ? "*" : ""}</td><td style="white-space:normal;min-width:150px">${mv.length ? mv.map(m => `${esc(P[m.out].name)} → <b>${esc(P[m.in].name)}</b>`).join("<br>") : `<span class="muted">${w.next > w.ft ? "Roll" : "No transfer"}</span>`}</td><td class="n">${w.ft}</td><td class="n ${w.hits ? "down" : ""}">${w.hits ? "−" + 4 * w.hits : "0"}</td><td class="n">${money(w.bank)}</td><td>${esc(P[w.team.cap]?.name)}</td><td class="n">${f1(w.team.pts)}</td><td class="n ${cls(v - b)}">${sgn(v - b)}</td></tr>`;
  }).join("");
  const asm = D.squad.map(s => s.id).filter(i => isAsm(i, g)).length;
  const flagged = D.squad.map(s => s.id).filter(i => P[i] && P[i].status !== "a");
  const vsMine = t.pts - 4 * wk.hits - bw.team.pts;
  return `
  ${r.dropped > 0 ? `<p class="verdict" style="border-color:var(--warn)">${r.dropped} move${r.dropped === 1 ? "" : "s"} in this plan named a player who is no longer in the data, so ${r.dropped === 1 ? "it was" : "they were"} left out. The numbers above are without ${r.dropped === 1 ? "it" : "them"}.</p>` : ""}
  ${fh}
  ${pvGwSel(r.sc.weeks, g)}
  <div class="grid2 lu-cols">
    <div style="min-width:0;display:grid;gap:10px;align-content:start">
      <div class="bar lu-bar"><h3>GW${g} team after this plan</h3>${lineupToggle()}</div>
      ${pitch(t.xi, t.bench, g, { cap: t.cap, vice: t.vice, fresh: pvFresh(r.moves, g), run: 3 })}
      <p class="note">GW${g}: <b>${f1(t.pts)}</b> xP, ${sgn(vsMine)} vs keeping your team that week (after hits) · captain ${esc(P[t.cap]?.name || "–")} · ${money(wk.bank)} in the bank. A green bar under a shirt marks a player bought in the plan. Tap a player for his details.${asm ? ` ${asm} projection${asm === 1 ? " rests" : "s rest"} on assumptions (dotted number): FPL hasn't given a return date or chance.` : ""}</p>
    </div>
    <div style="display:grid;gap:14px;min-width:0;align-content:start">
      <section class="panel pvrec" aria-labelledby="pvRecH">
        <div class="bar" style="margin:0"><h3 id="pvRecH">GW${g0} · ${PV_VAR_LABEL[r.key.split("_").pop()]}${r.key === rec ? " ★" : ""}</h3>${vPill(r.conf)}</div>
        <div class="pvrec-moves">${movesHTML}</div>
        ${cost}
        <p class="pvrec-g"><b class="pvc-gain ${cls(r.gain)}">${sgn(r.gain)}</b><small>xP vs no transfers over ${PG.length} GWs, ${GAIN_NOTE()}</small></p>
        <p class="note" style="margin:0">${esc(MODE_HELP.balanced)} Need a safe captain, gamble captain or gamble move? Open <b>Edit</b> for the “For your rank” options.</p>
        ${alt}
        <p class="pe-active" role="status">${status}${SB.prev ? `<button class="btn sm" data-undoplan="1">Undo last change</button>` : ""}</p>
        <div class="pv-acts">${active ? `<button class="btn primary" data-pvgo="edit">Change it</button>` : `<button class="btn primary" data-pvuse="${mode}:${r.key}" aria-describedby="pvActNote">Make this my active plan</button><button class="btn" data-pvedit="${mode}:${r.key}">Change it</button>`}</div>
        ${active ? "" : `<p class="note" id="pvActNote" style="margin:0"><b>Make this my active plan</b> replaces your plan with the whole ${PG.length}-GW plan; Undo brings the old one back. <b>Change it</b> does the same, then opens Edit.</p>`}
        <details class="pe-fold pvmore" data-pefold="more" ${PE.more ? "open" : ""}><summary>More options <span class="pe-cur">other move counts, the rule, the full plan</span></summary>
          <div class="pvmore-body">
            ${varSeg}
            <p class="note" style="margin:0">${pvRule()}</p>
            ${r.filled.length ? `<p class="note" style="margin:0">*${r.filled.map(x => "GW" + x).join(", ")} ${r.filled.length === 1 ? "is" : "are"} beyond the optimiser's ${D.plans[r.key].weeks.length}-GW plan: shown with no transfers and the best XI.</p>` : ""}
            ${pvSolveNote(D.plans[r.key])}
            <div class="tablebox"><table><thead><tr><th>GW</th><th>Moves</th><th class="n">FT</th><th class="n">Hits</th><th class="n">Bank</th><th>Captain</th><th class="n">xP</th><th class="n">vs My team</th></tr></thead><tbody>${timeline}</tbody></table></div>
            <div class="pv-acts" style="margin:0"><button class="btn" data-pvdraft="${mode}:${r.key}" ${drafts.length >= 3 ? "disabled title=\"3 drafts saved: delete one in Edit → Drafts\"" : ""}>Save as a draft</button><button class="btn" data-pvgo="compare">Compare every path</button></div>
          </div></details>
      </section>
      ${flagged.length ? `<div class="panel"><h3>Flagged in your squad</h3><div class="moves">${flagged.map(i => `<div class="move"><button data-p="${i}" class="linkish"><b>${esc(P[i].name)}</b></button><span class="muted">${esc(P[i].news || "flagged")}</span><span class="mono">${f1(xpFrom(i, g0, PG.length))} xP / ${PG.length} GWs</span></div>`).join("")}</div></div>`
        : `<div class="panel"><h3>Flagged in your squad</h3><p class="note" style="margin:0">Nobody: FPL has no injury, suspension or doubt flag on any of your 15.</p></div>`}
    </div>
  </div>
  ${typeof squadRatingPanel === "function" ? squadRatingPanel() : ""}`;
}
/* ---------- Compare ---------- */
function pvCompare() {
  const base = pvBase(), sample = fieldSample(), eo = sample?.data.eo;
  const baseTraits = withMode("balanced", () => planTraits(base));
  const cols = [{ name: "My team", view: "plan", sc: base, gain: 0, moves: [], traits: baseTraits, hits: 0 },
    ...PV_MODES.map(m => { const r = pvStrat(m); return r.key ? { name: MODES[m], view: m, ...r } : { name: MODES[m], view: m, missing: true }; })];
  if (SB.moves.length) {
    const sc = scoreMoves(SB.moves);
    cols.push({ name: "Your plan", view: "edit", sc, gain: gainVsNone(sc, base), moves: SB.moves, conf: verdict(gainVsNone(sc, base), 3, 1), traits: planTraits(sc), hits: sc.weeks.reduce((a, w) => a + w.hits, 0) });
  }
  const live = cols.filter(c => !c.missing);
  const best = f => Math.max(...live.map(f));
  const cell = (c, f, fmt, hi = true) => c.missing ? `<td class="n muted">–</td>` : `<td class="n ${hi && live.length > 1 && Math.abs(f(c) - best(f)) < 1e-9 ? "up" : ""}">${fmt(f(c))}</td>`;
  const g0 = PG[0];
  const rows = [
    ["Projected points", c => c.sc.tot, f1],
    ["vs no transfers (banked FTs counted)", c => c.gain, sgn],
    ["Confidence", null, c => c.conf ? vPill(c.conf) : `<span class="muted">baseline</span>`],
    [`GW${g0} xP`, c => c.sc.weeks[0].team.pts, f1],
    [`GW${g0} captain`, null, c => esc(P[c.sc.weeks[0].team.cap]?.name || "–")],
    ["Hits", c => -c.hits, x => x ? "−" + 4 * -x : "0"],
    ["FT left at the end", c => c.sc.ftLeft, x => String(x)],
    [term("eo", "Field ownership of GW" + g0 + " XI"), null, c => eo ? `${Math.round(c.traits.eo * 100)}%` : "–"],
    ["Chance of 10+ hauls", null, c => f1(c.traits.haul)],
  ];
  const body = rows.map(([l, f, fmt]) => `<tr><td>${l}</td>${cols.map(c => f ? cell(c, f, fmt) : c.missing ? `<td class="n muted">–</td>` : `<td class="n">${fmt(c)}</td>`).join("")}</tr>`).join("");
  const tl = PG.map(g => `<tr><td><b>GW${g}</b></td>${cols.map(c => {
    if (c.missing) return `<td class="n muted">No plan</td>`;
    const w = c.sc.weeks.find(x => x.gw === g), mv = c.moves.filter(m => m.gw === g);
    return `<td class="pvcell"><span class="muted mono">${w.n}/${w.ft} FT · ${money(w.bank)}</span>${mv.length ? mv.map(m => `<span><span class="out">${esc(P[m.out].name)}</span> → <span class="in">${esc(P[m.in].name)}</span></span>`).join("") : `<span class="muted">${c.view === "plan" ? "–" : w.next > w.ft ? "Roll" : "No transfer"}</span>`}</td>`;
  }).join("")}</tr>`).join("");
  return `<div class="panel"><div class="bar"><h3>Side by side · ${PG.length} GWs</h3></div>
    <p class="note" style="margin-top:0">Every column is scored the same way: best XI and captain each week, minus 4 per hit. Green marks the best in each row. ${sample ? `Effective ownership uses ${sample.label} in GW${sample.gw}.` : "Ownership sample unavailable: neither managers near your rank nor the top 10k has a usable sample."} "Chance of 10+ hauls" adds up each starter's chance of 10+ points (captain twice) over the plan.</p>
    <div class="tablebox pvcmpbox"><table class="pvcmp"><thead><tr><th></th>${cols.map(c => `<th class="n"><button class="btn" data-pview="${c.view}">${esc(c.name)}</button></th>`).join("")}</tr></thead>
      <tbody>${body}<tr class="pvsep"><td colspan="${cols.length + 1}">Week by week</td></tr>${tl}</tbody></table></div></div>`;
}

/* ---------- page ---------- */
function vPlanner() {
  if (seasonOver()) return `<header class="page-title"><h1>Planner</h1></header>${seasonOverView("plan")}`;
  const pv = pvView();
  const body = pv === "edit" ? plannerEditor() : pv === "rebuild" ? plannerRebuild() : pv === "compare" ? vTpaths() : pvPlan();
  return `
  <header class="page-title"><h1>Planner</h1><p>What to do this gameweek, your own plan, and every path side by side, over the next ${PG.length} gameweeks.</p></header>
  <div class="pvhead">${pvTabs()}</div>
  <div id="pvpanel" role="tabpanel" aria-labelledby="pvtab-${pv}">${body}</div>`;
}
function bindPlannerViews() {
  // keep the open tab in sight when the tab row scrolls sideways (phones)
  const bar = document.querySelector(".pviews"), cur = bar?.querySelector('[aria-selected="true"]');
  if (bar && cur && bar.scrollWidth > bar.clientWidth) bar.scrollLeft = Math.max(0, cur.offsetLeft - (bar.clientWidth - cur.offsetWidth) / 2);
  const on = (sel, fn) => document.querySelectorAll(sel).forEach(el => el.onclick = () => fn(el));
  // data-pview: the tabs (and Compare's column heads); data-pvgo: buttons inside a tab that open another one
  on("[data-pview], [data-pvgo]", b => {
    let v = b.dataset.pview || b.dataset.pvgo;
    if (PV_MODES.includes(v)) { S.pstrat = v; store.set("fpl.pstrat", v); v = "plan"; }
    S.pview = v; store.set("fpl.pview", v); if (v !== "edit") SB.sel = null; render(); window.scrollTo({ top: 0 });
  });
  // arrow keys, Home and End move along the tabs, as on Home (the selected tab is the only one in the Tab order)
  const tabs = [...document.querySelectorAll('.pviews [role="tab"]')];
  tabs.forEach((b, i) => b.onkeydown = e => {
    const n = tabs.length, j = e.key === "ArrowRight" ? (i + 1) % n : e.key === "ArrowLeft" ? (i - 1 + n) % n : e.key === "Home" ? 0 : e.key === "End" ? n - 1 : -1;
    if (j < 0) return;
    e.preventDefault(); tabs[j].click(); document.getElementById(tabs[j].id)?.focus();
  });
  on("[data-pvgw]", b => { PV.gw = +b.dataset.pvgw; render(); });
  on("[data-pvvar]", b => { const [m, k] = b.dataset.pvvar.split(":"); PV.variant[m] = k; render(); });
  // Make this my active plan: stays on Plan, which then says it's the active plan and offers Undo.
  // Change it: the same, then opens Edit on that plan.
  const use = (b, edit) => {
    const [m] = b.split(":"), r = pvStrat(m); if (!r.key) return;
    activatePlan({ moves: r.moves, mode: "balanced", solved: solvedFrom(r.sc) }, "plan:" + r.key);
    if (edit) { S.pview = "edit"; store.set("fpl.pview", "edit"); }
    render(); window.scrollTo({ top: 0 });
    toast(`Your plan is now active: ${sgn(r.gain)} vs no transfers over ${PG.length} GWs. Undo is next to it.`);
  };
  on("[data-pvuse]", b => use(b.dataset.pvuse, false));
  on("[data-pvedit]", b => use(b.dataset.pvedit, true));
  on("[data-pvdraft]", b => {
    const [m] = b.dataset.pvdraft.split(":"), r = pvStrat(m), ds = getDrafts(); if (!r.key || ds.length >= 3) return;
    ds.push(tpStamp({ id: tpId(), name: `Model · ${PV_VAR_LABEL[r.key.split("_").pop()]}`, moves: r.moves.map(x => ({ ...x })), ov: {}, mode: "balanced", solved: solvedFrom(r.sc), saved: Date.now(), from: "Model suggestion" }));
    setDrafts(ds); render(); toast(`Saved as a draft. Compare drafts in Edit → Drafts or in Compare.`);
  });
}
