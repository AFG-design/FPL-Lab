// Planner page: three tabs (FL-363; Plan and Edit were two views of the same team, and are one now).
//   My team   the squad you own on FPL (FL-365, core/plan.js teamFirst), with one Optimise button that finds the best plan
//             and puts it there; a switch goes back to your FPL team, or to a plan saved on an earlier visit
//             (views/planner.js optimiseTeam). Its options, other move counts, suggestions, captains and drafts are folds,
//             and the full Squad rating (components/rating.js; Home shows it in one line) is at the foot.
//   Build     a draft of one gameweek's squad: take players out, pick others, or let the optimiser fill the gaps. Nothing
//             changes in your plan until you save it.
//   Compare   every path (Hold, the build's plan, your saved paths) in one table (views/tpaths.js)
// S.pview keeps "edit" (My team), "rebuild" or "compare"; every older value opens My team (pvView).
//
// Missing or ambiguous data, and what each tab does about it:
//   - No plans from the build: Optimise solves in the browser instead, and Other plans says there are none.
//   - A plan move naming a player no longer in data.json: Optimise solves again without him; the scores here drop it.
//   - Projections resting on assumptions (no return date, no chance given): the pitch marks them as before
//     (dotted xP, "Assumed — no official data").

const PVIEWS = [["edit", "My team"], ["rebuild", "Build"], ["compare", "Compare"]];
const PV_MODES = ["balanced"];
const PV_VARIANTS = ["roll", "one", "two", "three", "best"];
const PV_VAR_LABEL = { roll: "Roll", one: "1 move", two: "2 moves", three: "3 moves", best: "Optimal" };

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
function pvCacheKey() { return `${D.meta.built}|${PG.join(",")}|${D.squad.map(s => s.id).join("-")}`; }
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

// the open tab: older builds stored "plan", "mine", "suggest" or a strategy name; all of those open My team now
const pvView = () => (["rebuild", "compare"].includes(S.pview) ? S.pview : "edit");
function pvTabs() {
  const pv = pvView();
  return `<div class="seg pviews" role="tablist" aria-label="Planner views">${PVIEWS.map(([k, l]) => {
    let tag = "";
    if (k === "edit" && !TEAM.on) { const x = sandboxSummary().gain; tag = `<small class="${x > 0.05 ? "up" : x < -0.05 ? "down" : ""}" title="vs no transfers over ${PG.length} GWs, ${GAIN_NOTE()}">${sgn(x)}</small>`; }
    if (k === "rebuild" && RB.active && RB.gw === SB.gw) { const d = rbDiff(); tag = d.empty ? `<small>${d.empty} open</small>` : d.movesCount ? "<small>unsaved</small>" : ""; }
    // FL-124: tabs say which is selected with aria-selected only (aria-pressed is for toggle buttons), as Home's do
    return `<button type="button" role="tab" id="pvtab-${k}" data-pview="${k}" aria-selected="${pv === k}" aria-controls="pvpanel" tabindex="${pv === k ? 0 : -1}">${l}${tag}</button>`;
  }).join("")}</div>`;
}
function pvMissing() {
  return `<p class="note" style="margin:0">This build has no ready-made plans. Optimise my team still works one out here in your browser.</p>`;
}
// one plan variant scored the way pvStrat scores the open one (planScore, vs no transfers with banked FTs counted)
function pvKeyScore(key) {
  pvBase();
  const c = "k:" + key; if (_pv.res[c]) return _pv.res[c];
  const pl = D.plans[key], moves = cleanMoves(planMoves(pl).filter(m => PG.includes(m.gw) && P[m.in] && P[m.out]));
  const sc = planScore(pl, moves);
  return (_pv.res[c] = { key, moves, sc, gain: gainVsNone(sc, pvBase()) });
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
  const body = pv === "rebuild" ? plannerRebuild() : pv === "compare" ? vTpaths() : plannerEditor();
  return `
  <header class="page-title"><h1>Planner</h1><p>Your moves for the next ${PG.length} gameweeks.</p></header>
  <div class="pvhead">${pvTabs()}</div>
  <div id="pvpanel" role="tabpanel" aria-labelledby="pvtab-${pv}">${body}</div>`;
}
function bindPlannerViews() {
  // keep the open tab in sight when the tab row scrolls sideways (phones)
  const bar = document.querySelector(".pviews"), cur = bar?.querySelector('[aria-selected="true"]');
  if (bar && cur && bar.scrollWidth > bar.clientWidth) bar.scrollLeft = Math.max(0, cur.offsetLeft - (bar.clientWidth - cur.offsetWidth) / 2);
  const on = (sel, fn) => document.querySelectorAll(sel).forEach(el => el.onclick = () => fn(el));
  // data-pview: the tabs (and Compare's column heads)
  on("[data-pview]", b => {
    let v = b.dataset.pview;
    if (PV_MODES.includes(v)) { S.pstrat = v; store.set("fpl.pstrat", v); v = "edit"; }
    S.pview = v; store.set("fpl.pview", v); if (v !== "edit") SB.sel = null; render(); window.scrollTo({ top: 0 });
  });
  // arrow keys, Home and End move along the tabs, as on Home (the selected tab is the only one in the Tab order)
  const tabs = [...document.querySelectorAll('.pviews [role="tab"]')];
  tabs.forEach((b, i) => b.onkeydown = e => {
    const n = tabs.length, j = e.key === "ArrowRight" ? (i + 1) % n : e.key === "ArrowLeft" ? (i - 1 + n) % n : e.key === "Home" ? 0 : e.key === "End" ? n - 1 : -1;
    if (j < 0) return;
    e.preventDefault(); tabs[j].click(); document.getElementById(tabs[j].id)?.focus();
  });
  // Other plans: make one of the build's plans yours. The solve's result line belongs to the plan it made, so it goes.
  on("[data-pvuse]", b => {
    const k = b.dataset.pvuse.split(":")[1], r = pvKeyScore(k);
    activatePlan({ moves: r.moves, mode: "balanced", solved: solvedFrom(r.sc) }, "plan:" + k);
    render(); toast(`${PV_VAR_LABEL[k.split("_").pop()]} is now your plan: ${sgn(r.gain)} vs no transfers over ${PG.length} GWs. Undo is under Your moves.`);
  });
}
