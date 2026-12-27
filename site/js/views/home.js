// Home: two views behind one switch.
//   Next deadline  preparing for the coming deadline: your team, and beside it the three calls the plan suggests.
//   Current GW     the squad you actually submitted for the gameweek under way (or just finished), with its points.
// The two never share a squad: Current GW reads FPL's picks in D.live. Next deadline's team (the band, the pitch, the
// money, the squad rating and "Before the deadline") is the one you have on FPL, unchanged, until you lock a plan in
// (core/plan.js homeTeam, FL-372). Its decisions panel reads the plan: the build's recommendation until you make one.
//
// Missing, late or ambiguous data, and what each part does:
//   - Which view opens: the one you last picked (localStorage "fpl.home"). On a first visit, Current GW while FPL says a
//     gameweek is under way (meta.cur_gw set and meta.cur_finished false: FPL's own flag, not "no live matches"),
//     otherwise Next deadline. That first choice is fixed for the visit, so a data refresh never flips the view.
//   - No live data for the current gameweek (D.live missing, or for another GW): Current GW says so and shows nothing
//     made up. Before GW1's deadline there's no current gameweek and it says that instead.
//   - Points: FPL's own gameweek points once FPL marks the gameweek finished; before that, the live total from
//     liveState (provisional bonus, auto-subs only once a starter's matches are all over), labelled provisional.
//   - Live rank: only liveState's estimate (needs FPL's rank sample), only while matches are on, marked provisional.
//     Without it the card says it's unavailable; after the gameweek it shows FPL's official overall rank.
//   - Expected points for Current GW: the forecast saved before that deadline (history/proj_gwN.json, joined in
//     build.py), never re-worked with later data. No saved forecast: "Unavailable", not zero.
//   - Money: team value is today's market prices (the only prices we have) and says so with the update time; bank is
//     FPL's figure for the gameweek's picks. In a Free Hit week FPL's bank is the restored one, so Current GW shows
//     the bank as unavailable rather than the wrong week's cash. Next deadline's bank is after planned moves, using
//     your real selling prices (plan.js bankAt).
//   - Double gameweeks: a player's state counts all his matches ("1 of 2 played"), so someone who has played can
//     still have points to come.
//   - Rival differences: field ownership (crowd data) for this gameweek only; any other gameweek's file is not used.

let WEEK_INTRO_DONE = false;   // the hero's entrance motion plays on the first draw only
const HOME_VIEWS = [["next", "Next deadline"], ["current", "Current GW"]];
{ const v = store.get("fpl.home"); S.home = HOME_VIEWS.some(([k]) => k === v) ? v : null; }
const gwInProgress = () => D.meta.cur_gw != null && !D.meta.cur_finished;
const homePhase = () => gwInProgress() ? `live:${D.meta.cur_gw}` : `plan:${D.meta.next_gw || D.meta.cur_gw || 0}`;
let HOME_SYNCED_PHASE = null;
function homeView() {
  const ph = homePhase();
  if (HOME_SYNCED_PHASE !== ph) {
    HOME_SYNCED_PHASE = ph;
    const saved = store.get("fpl.home"), savedPh = store.get("fpl.home.phase");
    // A saved choice from a previous phase (e.g. "next" picked before the deadline) expires when a live GW starts
    // or finishes, so Current GW is the default throughout a live GW and Next deadline once it ends.
    // A saved choice with no phase (direct localStorage override in checks) is kept.
    if (HOME_VIEWS.some(([k]) => k === saved) && (!savedPh || savedPh === ph)) S.home = saved;
    else if (!S.home || savedPh) S.home = gwInProgress() || seasonOver() ? "current" : "next";
  }
  if (!S.home) S.home = gwInProgress() || seasonOver() ? "current" : "next";
  return S.home;
}
const hm = iso => new Date(iso).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/London" });
const whenTxt = iso => new Date(iso).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/London" });
const intSgn = n => (n > 0 ? "+" : n < 0 ? "−" : "±") + Math.abs(n);

function vHome() {
  const v = homeView(), cg = D.meta.cur_gw, ng = D.meta.next_gw;
  const tabs = HOME_VIEWS.map(([k, l]) => {
    const gw = k === "next" ? ng : cg, on = k === v;
    const liveDot = k === "current" && gwInProgress() ? '<span class="live-dot" aria-hidden="true"></span>' : "";
    return `<button type="button" role="tab" id="hometab-${k}" data-home="${k}" aria-selected="${on}" aria-controls="homepanel" tabindex="${on ? 0 : -1}">
      ${liveDot}${l}<span class="ht-gw">${gw ? "GW" + gw : "–"}</span></button>`;
  }).join("");
  const hint = v === "next" && gwInProgress() ? `<span class="home-hint"><span class="live-dot" aria-hidden="true"></span>GW${cg} is under way: its points are in Current GW.</span>`
    : v === "current" && ng ? `<span class="home-hint">Plan changes apply to the GW${ng} deadline.</span>` : "";
  let body;
  try { body = v === "current" ? rivalrySummary() + vCurrent() : seasonOver() ? `<header class="page-title"><h1>Next deadline</h1></header>${seasonOverView("plan")}` : vNext(); } catch (e) {
    console.error(e);
    const title = HOME_VIEWS.find(([key]) => key === v)[1];
    const alert = stateView({ kind: "error", title: "This view couldn't be drawn", body: "Something in the latest data didn't match what this page expects. The other view should still work." });
    body = `<header class="page-title"><h1>${title}</h1></header>${alert}`;
  }
  return `<div class="homeswitch"><div class="seg hometabs" role="tablist" aria-label="Homepage view">${tabs}</div>${hint}</div>
    <div id="homepanel" role="tabpanel" aria-labelledby="hometab-${v}" class="home home-${v}">${body}</div>`;
}

/* ---------- shared pieces ---------- */
// team value, bank and expected points, one row above the pitch on both views. A value of null shows "Unavailable"
function moneyRow(items) {
  return `<dl class="mrow">${items.map(x => `<div class="mr"><dt>${x.lbl}</dt><dd class="mr-v${x.cls ? " " + x.cls : ""}">${x.val == null ? '<span class="mr-na">Unavailable</span>' : x.val}</dd><dd class="mr-s">${x.sub}</dd></div>`).join("")}</dl>`;
}
const squadValue = ids => ids.every(i => P[i] && P[i].price != null) ? Math.round(ids.reduce((a, i) => a + P[i].price, 0) * 10) / 10 : null;
function sidePanel(title, body, act = "", extra = "") {
  return `<section class="panel side"><div class="side-h"><h3>${title}</h3>${extra}</div>${body}${act ? `<div class="side-act">${act}</div>` : ""}</section>`;
}
// plan origin: the optimiser's plan untouched, your re-plan, or your own draft (any edit, lineup or captain choice)
function planKind() {
  const ov = Object.values(SB.ov || {}).some(o => o && (o.start?.length || o.bench?.length || o.cap || o.vice || o.order?.length));
  if (SB.source.startsWith("plan:") && !ov) {
    const k = SB.source.slice(5);
    if (D.plans?.[k] && sameMoves(planMoves(D.plans[k]), SB.moves))
      return { kind: "model", label: k === recommendedPlan() ? "Model recommendation" : "Model plan", plan: planLabel(k) };
  }
  if (SB.source.startsWith("replan:") && !ov) return { kind: "replan", label: "Optimiser re-plan" };
  return { kind: "draft", label: "Your active draft" };
}

/* ---------- Next deadline ---------- */
// One line over the decisions: whether these calls are in your team yet, with the button that puts them there or takes
// them out. The calls are the plan's (planKind says whose); the team beside them changes only here or in My team.
function lockStrip(home) {
  const same = sameAsHome(home.plan), who = planKind(), unlock = '<button class="btn sm" data-unlock="1">Unlock</button>';
  const lost = home.lost ? "The plan you locked in no longer fits your squad, so your FPL team is showing. " : "";
  const [txt, acts] = home.locked && same ? ["<b>Locked in.</b> Your team has these changes.", unlock]
    : same ? [`${lost}<b>Nothing to lock in.</b> The plan is the team you set for GW${D.meta.squad_gw}.`, ""]
    : [`${lost}<b>${who.label}${home.locked ? ", changed since you locked in" : ", not in your team yet"}.</b>`, `<button class="btn sm primary" data-lockin="1">Lock ${home.locked ? "these" : "it"} in</button>${home.locked ? unlock : ""}`];
  return `<div class="dc-lock" role="status"><p>${txt}</p>${acts ? `<span>${acts}</span>` : ""}</div>`;
}
function vNext() {
  const c = weekCalls();
  if (!c) return `<header class="page-title"><h1>Next deadline</h1></header>${stateView({ title: "No gameweek to plan", body: "The next deadline appears here once FPL publishes it." })}`;
  const { g, me, w0, moves0 } = c, n = moves0.length;
  // the team Home shows, scored as it stands: tm is weekCalls() for it, and inTeam draws a piece from it
  const home = homeTeam(), inTeam = fn => withPlan(home.plan, fn), tm = inTeam(weekCalls), nT = tm.moves0.length;
  const intro = !WEEK_INTRO_DONE; WEEK_INTRO_DONE = true;   // entrance motion on the first draw only
  // The band across the top (FL-359): captain and shirt, this week's signings, then the week's projected points and the
  // buttons. A wildcard can bring 15 moves, so past three it lists two and counts the rest; no moves is said, not left
  // blank. The captain's shirt is seen from behind, with his name and number (shirtBack); with no number, from the front.
  // A shirt that fails to load is removed. A signing with no projection shows no points figure, never +0.
  const cp = P[tm.me.cap], shown = nT > 3 ? 2 : nT, ft = D.manager.free_transfers;
  const kit = (p, cls, w) => `<img${cls ? ` class="${cls}"` : ""} src="${shirtURL(p)}" srcset="${shirtSet(p)}" sizes="${w}px" alt="" onerror="this.remove()">`;
  const nW = inTeam(() => planLeft(g));   // a Free Hit's players stay one gameweek
  const known = i => P[i]?.xp5 != null;
  const mvs = nT ? tm.moves0.slice(0, shown).map(m => { const d = xpFrom(m.in, g, nW) - xpFrom(m.out, g, nW);
    return `<li>${kit(P[m.in], "", 44)}<span class="hb-t"><span class="o"><span class="sr">Out: </span>${esc(P[m.out].name)} <span aria-hidden="true">→</span></span><b><span class="sr">In: </span>${esc(P[m.in].name)}</b>${known(m.in) && known(m.out) ? `<small class="${d < 0 ? "dn" : ""}">${sgn(d)} xP, ${nW} GW${nW === 1 ? "" : "s"}</small>` : ""}</span></li>`; }).join("")
    + (nT > shown ? `<li class="o"><b>+${nT - shown} more moves</b></li>` : "") : home.locked ? `<li class="hb-none"><b>No transfers</b>${g < 38 ? `<span class="o">You'd start GW${g + 1} with ${tm.w0.next} free transfer${tm.w0.next === 1 ? "" : "s"}</span>` : ""}</li>`
    : `<li class="hb-none"><b>No changes locked in</b>${ft != null ? `<span class="o">${ft} free transfer${ft === 1 ? "" : "s"} for GW${g}</span>` : ""}</li>`;
  const hero = `<section class="hero hband${intro ? " intro" : ""}" aria-label="Your team for GW${g}">
    <div class="hb-cap" style="--fit:${Math.min(1, 10 / cp.name.length).toFixed(2)}">${shirtBack(cp, "hb-kit", 140) || kit(cp, "hb-kit", 140)}<div><p class="eyebrow"><span class="hero-kind">${home.locked ? "Locked in" : "Your FPL team"}${tm.w0.chip ? ` with ${CHIP_NAME[tm.w0.chip]}` : ""}</span> · <em>${timeLeft(D.meta.deadline)}</em></p>
      <h1><span class="cap">${esc(cp.name)}</span> <span>captain</span></h1><p class="hb-sub">${f1(xpg(tm.me.cap, g) * (tm.w0.chip === "3xc" ? 3 : 2))} xP as ${tm.w0.chip === "3xc" ? "triple " : ""}captain, ${fxText(cp, g)}</p></div></div>
    <ul class="hb-mv" aria-label="GW${g} moves">${mvs}</ul>
    <div class="hb-go"><p><b>${f1(tm.w0.team.pts)}</b> xP for GW${g}${tm.w0.hits ? `, before the −${4 * tm.w0.hits} hit` : ""}</p>
      <div class="hero-acts">${home.locked ? `<button class="btn primary" data-howto="${g}" data-howtofor="home">${inTeam(() => howtoLabel(g))}</button><button class="btn" data-plgo="edit">Open planner</button>` : `<button class="btn primary" data-plgo="edit">Open planner</button>`}</div></div>
  </section>`;

  // transfers
  const horizon = `GW${PG[0]}–${PG[PG.length - 1]}`;
  // one-line reason per move (U2): the two players' own xP over the plan length and the money it frees or costs, using
  // your real selling price. It's the player swap alone; the card's totals below include lineup, captain and hits.
  // A player with no projection counts as 0 xP.
  const why1 = m => { const w = planLeft(g), d = xpFrom(m.in, g, w) - xpFrom(m.out, g, w), cash = Math.round((sellPrice(m.out) - P[m.in].price) * 10) / 10;
    return `<span class="sr">${esc(P[m.in].name)} for ${esc(P[m.out].name)}: </span>${sgn(d)} xP over ${w} GW${w === 1 ? "" : "s"}${cash > 0 ? `, frees ${money(cash)}` : cash < 0 ? `, costs ${money(-cash)}` : ", same money"}`; };
  const mvRow = m => `<li><span class="dc-mv"><span class="out"><span class="sr">Out: </span>${esc(P[m.out].name)}</span> <span class="arr" aria-hidden="true">→</span> <span class="in"><span class="sr">In: </span>${esc(P[m.in].name)}</span></span><button class="btn sm dc-keep" data-decision="keep" data-keep="${m.out}" aria-label="What if I keep ${esc(P[m.out].name)}?">Keep him?</button><small class="dc-why">${why1(m)}</small></li>`;
  // past four (a wildcard), the rest fold so the column stays level with the pitch
  const mvUl = l => `<ul class="dc-moves">${l.map(mvRow).join("")}</ul>`, nMv = n > 5 ? 4 : n;
  const mvList = mvUl(moves0.slice(0, nMv)) + (n > nMv ? `<details class="dc-fold" name="dc"><summary>${n - nMv} more moves</summary><div class="dc-more">${mvUl(moves0.slice(nMv))}</div></details>` : "");
  // Compare whole plans over the same horizon. Only the transfer spend is specific to this deadline.
  const gain = Number(f1(c.ptsVsRoll)), freeUsed = n - w0.hits;
  const comparison = gain === 0 ? "projects the same points as rolling" :
    `projects ${f1(Math.abs(gain))} ${gain > 0 ? "more" : "fewer"} points than rolling`;
  const spend = w0.chip === "wildcard" || w0.chip === "freehit" ? `${CHIP_NAME[w0.chip]} covers the moves` :
    `the plan uses ${freeUsed} free transfer${freeUsed === 1 ? "" : "s"}${w0.hits ? ` with a ${4 * w0.hits}-point hit` : ""}`;
  const summary = n ? `This plan ${comparison} over ${PG.length} gameweek${PG.length === 1 ? "" : "s"} after hits. For GW${g}, ${spend}.` :
    `Roll this week to start GW${g + 1} with ${w0.next} free transfer${w0.next === 1 ? "" : "s"}.`;
  // used of held: "3 free transfers" alone read as how many you have. No count from FPL, or none used: just the number used
  const held = D.manager.free_transfers, freeTxt = held == null || !freeUsed ? `${freeUsed || "no"} free transfer${freeUsed === 1 ? "" : "s"}`
    : freeUsed === held ? `using ${held === 1 ? "your free transfer" : `all ${held} free transfers`}` : `using ${freeUsed} of your ${held} free transfers`;
  // The card says the call in a line; the comparison, the sums and the per-move detail sit behind "Details"
  const call = !n ? (g < 38 ? `Save your transfer${D.manager.free_transfers === 1 ? "" : "s"} this week` : "No transfers planned for the final gameweek.")
    : `${n} move${n === 1 ? "" : "s"}, ${w0.chip === "wildcard" || w0.chip === "freehit" ? `covered by your ${CHIP_NAME[w0.chip]}` : `${freeTxt}${w0.hits ? ` and a −${4 * w0.hits} hit` : ""}`}`;
  const tMain = `<p class="dc-do">${call}</p>${n ? mvList : ""}`;
  const tMore = `<p class="dc-sub">${summary}</p>
      <dl class="dc-nums">
        <div><dt>Hits this week</dt><dd>${w0.hits ? `−${4 * w0.hits}` : "None"}</dd></div>
        <div><dt>Projected vs rolling</dt><dd>${sgn(c.ptsVsRoll)} xP</dd></div>
        <div><dt>Banked transfers (assumed)</dt><dd>${sgn(c.ftValue)}</dd></div>
      </dl>
      <p class="dc-sub">The ${horizon} projection includes lineup, captaincy and all transfer hits. ${ftScale() ? `The verdict also values banked free transfers left at the end on a falling scale (${ftScale().map(f1).join("/")} for the 2nd–5th).` : `The verdict also values each extra free transfer left at the end at ${ftValue()} points.`}${c.later.length ? ` ${c.later.length} more move${c.later.length > 1 ? "s come" : " comes"} later in the plan.` : ""}</p>
      ${moves0.map(m => `<p class="dc-sub">${esc(P[m.in].name)} (${money(P[m.in].price)}) ${reasonBtn(m.gw, m.out, m.in, "why")}</p>`).join("")}
      <button class="linkish" data-plgo="edit:suggest">Compare transfers in the Planner →</button>`;
  const tAct = n || decisionAlternative() ? `<button class="btn sm" data-decision="roll">${n ? "Compare with saving" : "Compare with a transfer"}</button>` : '<span class="note">No valid transfer beats saving.</span>';

  // captain: your captain and the best other starter, both as captain (xP × 2, or × 3 with a Triple Captain on)
  const capX = w0.chip === "3xc" ? 3 : 2;
  const capRows = [me.cap, c.alt].filter(i => i != null);
  // the table under it: yours first, then the other starters by xP: three rows,
  // or five when there are no moves to list above
  const capList = [me.cap, ...me.xi.filter(i => i !== me.cap).sort((a, b) => xpg(b, g) - xpg(a, g))].slice(0, n ? 3 : 5);
  const cmax = Math.max(...capList.map(i => xpg(i, g))) || 1;
  // FL-164: a Coin flip gives no steer on points, so the card leads with what does differ between the two options:
  // each one's projected chance of 10+ points, and how the mini-league you follow on Rivals captained last time
  // (actual, GW of the crowd sample). Someone else is named only if more of them captained him than either option. No league sample: said, not left out quietly.
  let cLead = "";
  if (c.cV.t === "Coin flip" && capRows.length > 1) {
    const lg = rvLeague(D.crowd?.leagues || []).lg, lc = leagueCaptains(lg, capRows);
    const hauls = capRows.map(i => `${esc(P[i].name)} ${pctTxt(haulChance(i, g))}`).join(" · ");
    const lTxt = !lc ? "No mini-league sample yet, so rivals' captains aren't shown."
      : `In GW${D.crowd.gw}, of the ${lc.n} other ${esc(lg.name)} managers in this update, ${lc.of.map(o => `${o.k || "none"} captained ${esc(P[o.id].name)}`).join(" and ")}`
        + (lc.top && !capRows.includes(lc.top.id) && P[lc.top.id] && lc.of.every(o => lc.top.k > o.k) ? `; their most popular captain was ${esc(P[lc.top.id].name)} (${lc.top.k})` : "") + " (actual picks).";
    cLead = `<p class="dc-sub">Too close to call on projected points. What differs:</p>
    <ul class="dc-diff"><li>Chance of 10+ points in GW${g} (projected): ${hauls}</li><li>${lTxt}</li></ul>`;
  }
  const cMain = `<div class="dc-caps">${capList.map((i, j) => `<button type="button" class="dcc${j ? "" : " top"}" data-p="${i}">
      <span class="dcc-n">${j ? `<span class="dcc-alt">${j + 1}</span>` : '<span class="badge inline" aria-label="Captain">C</span>'}<span class="dcc-nm">${esc(P[i].name)}</span><span class="muted dcc-fx">${fxText(P[i], g)}</span></span>
      <span class="dcc-bar"><i style="width:${(xpg(i, g) / cmax * 100).toFixed(0)}%"></i></span><b>${f1(xpg(i, g) * capX)}</b></button>`).join("")}</div>
    <p class="dc-sub">${c.capEO != null ? `${c.capEO.toFixed(0)}% of ${c.capSample.label} captained ${esc(P[me.cap].name)} in GW${c.capSample.gw}.` : "Captaincy sample unavailable: neither managers near your rank nor the top 10k has a usable sample."}</p>`;
  const cMore = `${cLead}<p class="dc-sub">The numbers are projected captain points for GW${g} (xP × ${capX}${capX === 3 ? ", your Triple Captain is on" : ""}).${me.capMine ? ` Your choice; the model's pick is ${esc(P[capPick(me.xi, g).cap].name)}.` : ""} Vice: ${esc(P[me.vice].name)}.</p>
    <button class="linkish" data-plgo="edit:captains">Compare captains in the Planner →</button>`;
  const cAct = `<button class="btn sm" data-decision="captain">Compare captains</button>`;

  // lineup
  const lTxt = c.starts.length || c.benches.length
    ? `${c.starts.length ? `Start ${c.starts.map(i => esc(P[i].name)).join(", ")}` : ""}${c.starts.length && c.benches.length ? "; " : ""}${c.benches.length ? `bench ${c.benches.map(i => esc(P[i].name)).join(", ")}` : ""}`
    : "Keep last week's starting XI";
  const lMain = `<p class="dc-do">${lTxt}</p>${lineupBehindNote(g, w0.sq)}`;
  const lMore = `<p class="dc-sub">${c.benchFirst && c.weakest ? `Closest call: ${esc(P[c.weakest].name)} (${f1(xpg(c.weakest, g))} xP) starts over first sub ${esc(P[c.benchFirst].name)} (${f1(xpg(c.benchFirst, g))} xP), a gap of ${f1(c.benchGap)}.` : ""} Bench order: ${me.bench.map(i => esc(P[i].name)).join(", ")}.</p>`;
  const lAct = `<button class="btn sm" data-plgo="edit">Edit lineup →</button>`;
  // The decision board: the three calls as rows of one panel, each with its key number on the right, labelled for what
  // it is (the verdict pill says how sure; the number says by how much). Lineup with no bench outfielder to compare
  // (benchGap 9, see weekCalls) shows no number rather than a made-up gap.
  const key = (v, lbl) => `<span class="dc-key"><b>${v}</b><small>${lbl}</small></span>`;
  const tKey = n ? key(`${sgn(c.ptsVsRoll)}`, "xP vs rolling") : g < 38 ? key(String(w0.next), `free for GW${g + 1}`) : "";
  const cKey = key(f1(xpg(me.cap, g) * capX), capX === 3 ? "triple captain xP" : "captain xP");
  const lKey = c.benchFirst && c.weakest ? key(f1(c.benchGap), "xP closest gap") : "";
  const dcard = (t, v, kv, main, act, more) => `<article class="dcard"><p class="dc-head">${t}<span class="pillwrap">${vPill(v)}</span>${kv}</p><div class="dc-body">${main}</div><div class="dc-acts">${act}<details class="dc-fold" name="dc"><summary>Details</summary><div class="dc-more">${more}</div></details></div></article>`;
  const board = `<section class="panel dboard" aria-label="GW${g} decisions"><h3>GW${g} decisions</h3>${lockStrip(home)}
    ${dcard("Transfers", c.tV, tKey, tMain, tAct, tMore)}${dcard("Captain", c.cV, cKey, cMain, cAct, cMore)}${dcard("Lineup", c.lV, lKey, lMain, lAct, lMore)}</section>`;

  // The pitch: your team for the gameweek (the Planner's My team tab shows the later weeks), under one line of team
  // value and bank (the projected points are in the band above); the pitch key folds behind "Key". A player with no
  // price: value "unavailable".
  const tv = squadValue(tm.w0.sq);
  const mline = moneyRow([
    { lbl: "Team value", val: tv != null ? money(tv) : null, sub: tv != null ? "today's prices" : "a player has no price" },
    { lbl: "In the bank", val: money(tm.w0.bank), sub: nT ? "after your moves" : `since the GW${D.meta.squad_gw} deadline`, cls: tm.w0.bank < 0 ? "down" : "" },
  ]);
  const left = `<div class="home-pitch">
    <div class="bar"><h2>GW${g} team · ${home.locked ? "locked in" : "no changes"}</h2></div>
    ${mline}${pitch(tm.w0.team.xi, tm.w0.team.bench, g, { cap: tm.w0.team.cap, vice: tm.w0.team.vice, tc: tm.w0.chip === "3xc", fresh: new Set(tm.moves0.map(m => m.in)), keyFold: true })}</div>`;

  // FL-280 follow-up: one "Before the deadline" list in place of Needs attention, Deadline radar, Watchlist & changes and
  // the Rotation & bench panel. Order: plan problems and flags (bad, then warn), then the rotation traps, price moves
  // close tonight, news on your squad and watchlist from the last 7 days (each player once: news for someone already
  // named above is left out), then the async role shifts and style edges (styles.js fillDeadlineRadar), then the
  // rotation "clear" line. The count is the plan problems plus the traps, as the two panels counted before.
  // Missing: no price projection -> no price line; role-shift or style data that didn't load says so (fillDeadlineRadar).
  const att = tm.risks.filter(r => r[0] === "bad" || r[0] === "warn").sort((a, b) => (a[0] === "bad" ? 0 : 1) - (b[0] === "bad" ? 0 : 1));
  // the Chip Coach's call goes first, so warnings can't push it behind Show all; gone once your locked-in team plays it
  const chip = c.chipPlay && tm.w0.chip !== c.chipPlay.key ? c.chipPlay : null;
  if (chip) att.unshift(["info", `Chip Coach: play your <b>${CHIP_NAME[chip.key]}</b> in GW${g} (${sgn(chip.gain)} projected). <button class="linkish" data-chipplan="${coachPin(chip, g)}">Open it in the Planner</button>`]);
  const traps = squadTrapsItems(tm.me, tm.w0);
  const stars = Object.keys(STARS.ids).map(Number).filter(i => P[i]);
  const sqSet = new Set(tm.w0.sq), watchOnly = stars.filter(i => !sqSet.has(i)), tracked = [...tm.w0.sq, ...watchOnly];
  const who = i => `<button class="linkish pname" data-p="${i}">${esc(P[i].name)}</button> <span class="muted">${sqSet.has(i) ? "Squad" : "Watchlist"}</span>`;
  const named = new Set();
  // a squad player whose drop tonight costs you is already a plan warning above (weekCalls), so not listed twice
  const warned = p => p.price_proj[0] < 0 && priceFalling(p.price_proj[0]) && priceTonight(p.price_proj[0]) && fallCostsYou(p.id);
  const priceMoves = tracked.map(i => P[i]).filter(p => p && p.price_proj?.[0] != null && Math.abs(p.price_proj[0]) >= 85 && !warned(p))
    .sort((a, b) => Math.abs(b.price_proj[0]) - Math.abs(a.price_proj[0])).slice(0, 4);
  const priceItems = priceMoves.map(p => { named.add(p.id); const v = p.price_proj[0], up = v > 0;
    return [up ? "good" : "warn", `${who(p.id)} · <span class="${up ? "up" : "down"}">${up ? "▲" : "▼"} ${Math.abs(v).toFixed(0)}%</span> towards a price ${up ? "rise" : "drop"} tonight`]; });
  const attText = att.map(r => r[1]).join(" ");
  const newsItems = newsFor(7).filter(([, id]) => P[id] && (sqSet.has(id) || STARS.ids[id]) && !named.has(id) && !attText.includes(P[id].name))
    .slice(0, 3).map(([t, id, , cur]) => [newsCls(cur[0]), `${who(id)}: ${newsLine(cur)} <span class="muted">· ${agoTxt(t)}</span>`]);
  const items = [...att.map(r => [r[0], r[1]]), ...traps.filter(t => t[2]), ...priceItems, ...newsItems];
  const nCheck = att.filter(r => r[0] !== "info").length + (chip ? 1 : 0) + traps.filter(t => t[2]).length;
  const li = ([cls, html], k) => `<li class="${cls}"${k >= 3 ? " hidden" : ""}><span>${html}</span></li>`;
  const clear = traps.filter(t => !t[2]).map(t => `<li class="${t[0]}"><span>${t[1]}</span></li>`).join("");
  const deadline = `<section class="panel side deadline-list" aria-labelledby="dlH"><div class="side-h"><h3 id="dlH">Before the deadline</h3>${nCheck ? `<span class="pill warn">${nCheck} to check</span>` : `<span class="pill good">Nothing to fix</span>`}</div>
    ${items.length ? `<ul class="alerts side-alerts sa-main">${items.map(li).join("")}</ul>` : `<p class="muted side-empty">No injury flags, minutes worries, budget or club-limit problems, price moves or news on your squad and watchlist.</p>`}
    <details class="dl-more"><summary>Role shifts and rotation</summary>
      <div id="homeRadarTact" data-gw="${g}" data-sq="${tm.w0.sq.join(",")}" data-wl="${watchOnly.join(",")}" data-has-price="${items.length ? 1 : 0}"><p class="note" style="margin:4px 0 0">Checking role shifts and GW${g} style edges…</p></div>
      ${clear ? `<ul class="alerts side-alerts">${clear}</ul>` : ""}</details>
    ${items.length > 3 ? `<div class="side-act"><button class="btn sm" data-showall="1" aria-expanded="false">Show all ${items.length}</button></div>` : ""}</section>`;

  return `<div class="hub">${hero}<div class="hub-a">${left}</div><div class="hub-b">${board}${inTeam(squadRatingTile)}</div><div class="hub-c">${deadline}${leagueTile()}${seasonTile()}</div></div>`;
}
/* ---------- tiles both views use (FL-359) ---------- */
const goLink = (v, l) => `<button class="linkish" data-v-go="${v}">${l} →</button>`;
// Your mini-league (the one you follow on Rivals): the leader and the managers around you, up to `max` rows. Totals are
// FPL's official ones for the gameweek of the last crowd update, which the heading names. The table can be a sample of a
// big league, so the places shown can skip; each row carries its real rank. No league, or you aren't in it: said.
function leagueTile(max = 5) {
  const C = D.crowd, { lg } = rvLeague(C?.leagues || []), me = lg?.rows.find(r => r.me && r.rank != null && r.total != null);
  if (!me) return sidePanel("Mini-league", `<p class="muted side-empty">No mini-league table in this update. It's collected after each deadline.</p>`, "", goLink("rivals", "Rivals"));
  const all = lg.rows.filter(r => r.rank != null && r.total != null).sort((a, b) => a.rank - b.rank || (b.me ? 1 : 0) - (a.me ? 1 : 0));
  const i = all.indexOf(me), from = Math.max(0, Math.min(i - 2, all.length - max)), rows = all.slice(from, from + max);
  if (from > 0) rows[0] = all[0];
  const mv = r => !r.last_rank || r.last_rank === r.rank ? "" : r.last_rank > r.rank ? '<i class="up" aria-hidden="true">▲</i><span class="sr">up</span>' : '<i class="down" aria-hidden="true">▼</i><span class="sr">down</span>';
  return `<section class="panel side" aria-label="Mini-league"><div class="side-h"><h3>${esc(lg.name)}</h3>${goLink("rivals", "Rivals")}</div>
    <p class="hub-cap">You're ${ordn(me.rank)} of ${lg.size.toLocaleString("en-GB")} after GW${C.gw}${C.in_play ? ", FPL's totals (may lag live scores)" : ""}</p>
    <div class="hub-hd lgt" aria-hidden="true"><span></span><span>Manager</span><span>Total</span><span>vs you</span></div>
    <ol class="hub-rows">${rows.map(r => `<li class="lgt${r.me ? " me" : ""}"><span class="lg-r">${r.rank}${mv(r)}</span><span class="lg-n">${r.me ? "You" : esc(r.player)}</span><b><span class="sr">total </span>${r.total.toLocaleString("en-GB")}</b><span class="${r.total > me.total ? "down" : r.total < me.total ? "up" : "muted"}"><span class="sr">against you </span>${r.me ? "–" : intSgn(r.total - me.total)}</span></li>`).join("")}</ol></section>`;
}
// Your season: overall rank after each finished gameweek (a log scale, since ranks fall from millions to thousands),
// with the last gameweek's score. Needs two ranked gameweeks for a line; before that it says so.
function seasonTile() {
  const fin = D.meta.cur_finished ? D.meta.cur_gw : (D.meta.cur_gw || 1) - 1;
  const h = (D.history || []).filter(x => x.rank && x.gw <= fin), last = h[h.length - 1];
  const head = `<div class="side-h"><h3>Your season</h3>${goLink("review", "Review")}</div>`;
  if (h.length < 2) return `<section class="panel side" aria-label="Your season">${head}<p class="muted side-empty">Your rank line starts after two finished gameweeks.</p></section>`;
  const y0 = Math.log(Math.min(...h.map(x => x.rank))), y1 = Math.log(Math.max(...h.map(x => x.rank)));
  const pt = h.map((x, i) => [i / (h.length - 1) * 100, y1 === y0 ? 50 : (Math.log(x.rank) - y0) / (y1 - y0) * 100]);
  const line = pt.map(q => q.map(v => v.toFixed(1)).join(",")).join(" ");
  const avg = D.live && D.live.gw === last.gw && D.live.finished && D.live.average ? D.live.average : null;
  return `<section class="panel side" aria-label="Your season">${head}
    <p class="tile-n"><b>${last.pts}</b><span>points in GW${last.gw}${last.hit ? `, before the −${last.hit} hit` : ""}</span>${avg != null ? `<span class="${last.pts >= avg ? "up" : "down"} tile-r">${intSgn(last.pts - avg)} vs average</span>` : ""}</p>
    <div class="ssn"><svg viewBox="0 0 100 100" preserveAspectRatio="none" role="img" aria-label="Overall rank after each gameweek: ${rankFmt(h[0].rank)} after GW${h[0].gw}, ${rankFmt(last.rank)} after GW${last.gw}. Higher is better."><polygon points="0,100 ${line} 100,100"/><polyline points="${line}"/></svg><i style="top:${pt[pt.length - 1][1].toFixed(1)}%" aria-hidden="true"></i></div>
    <p class="ssn-x"><span>GW${h[0].gw} · ${rankShort(h[0].rank)}</span><span>Overall rank</span><span>GW${last.gw} · ${rankFmt(last.rank)}</span></p></section>`;
}

/* ---------- Current GW ---------- */
// a player's matches this gameweek, counting every fixture of a double gameweek
function rowMatch(r, L) {
  const fx = L.fixtures.filter(f => f.h === r.team || f.a === r.team), n = fx.length;
  const done = fx.filter(f => f.done).length, now = fx.some(f => f.started && !f.done);
  if (!n) return { key: "dnp", label: "No match", left: 0 };
  if (now) return { key: "playing", label: n > 1 ? `Playing (game ${done + 1} of ${n})` : "Playing", left: n - done };
  if (done === n) return r.mins > 0 ? { key: "done", label: "Finished", left: 0 } : { key: "dnp", label: "Did not play", left: 0 };
  if (done) return { key: "toplay", label: `${done} of ${n} played`, left: n - done, played: true };
  return { key: "toplay", label: n > 1 ? `To play (${n} games)` : "To play", left: n };
}
function vCurrent() {
  const cg = D.meta.cur_gw, ng = D.meta.next_gw, L = D.live;
  const planBtn = `<button class="btn primary" data-plgo="edit">Continue planning${ng ? ` for GW${ng}` : ""}</button>`;
  if (cg == null) return `<header class="page-title"><h1>Current GW</h1></header>${stateView({ title: "No gameweek has started yet", body: `Your submitted squad and its points appear here after the GW${ng || 1} deadline.`, action: planBtn })}`;
  const s = L && L.gw === cg ? liveState() : null;
  if (!s) return `<header class="page-title"><h1>GW${cg}</h1></header>${stateView({ title: `GW${cg} scores aren't available`, body: `The latest data has no live scores for GW${cg}${L ? ` (it has GW${L.gw})` : ""}. They usually return with the next refresh: hourly, and every 10 minutes during matches.`, action: planBtn })}`;

  const allDone = L.fixtures.length > 0 && L.fixtures.every(f => f.done);
  const phase = D.meta.cur_finished ? "final" : allDone ? "awaiting" : L.fixtures.some(f => f.started) ? "live" : "pre";
  const provisional = phase !== "final";
  const hits = L.hits || 0, chip = L.chip ? CHIP_NAME[L.chip] || L.chip : null, capX = L.chip === "3xc" ? 3 : 2;
  // FPL's own points once the gameweek is finished; until then the live total (before hits, as FPL shows it)
  const gross = !provisional && L.points != null ? L.points : s.gross;
  const counted = s.counted, st = new Map(s.rows.map(r => [r, rowMatch(r, L)]));
  const left = s.xi.filter(r => st.get(r).left > 0);
  const nPlaying = left.filter(r => st.get(r).key === "playing").length, nToPlay = left.length - nPlaying;
  const leftTxt = [nToPlay ? `${nToPlay} still to play` : "", nPlaying ? `${nPlaying} playing` : ""].filter(Boolean).join(", ");
  const myFx = L.fixtures.filter(f => s.xi.some(r => r.team === f.h || r.team === f.a));
  const myFxLeft = myFx.filter(f => !f.done).length;
  const ko1 = L.fixtures.filter(f => !f.started).map(f => f.ko).filter(Boolean).sort()[0];

  const phaseTxt = { final: "Completed", awaiting: "All matches played · provisional", live: "Live", pre: "Deadline passed" }[phase];
  const avg = L.average;
  const scoreContext = [
    avg != null ? `${intSgn(gross - avg)} vs average (${avg})` : "Gameweek average not published yet",
    hits ? `${gross - hits} after the −${hits} hit` : "",
    chip ? `${chip} played` : "",
  ].filter(Boolean).join(" · ");
  const progress = phase === "final" ? "" : phase === "pre" ?
    `Deadline passed.${ko1 ? ` First kick-off ${ukTime(ko1)}.` : ""}` :
    `${phase === "awaiting" ? "All matches played" : leftTxt || "All your players have played"}. Bonus and auto-subs are provisional.`;
  const acts = phase === "final"
    ? `<button class="btn primary" data-v-go="review">Open full review →</button><button class="btn" data-v-go="rivals">Compare with rivals</button>`
    : `<button class="btn primary" data-scrollto="gwScores">View live scores</button><button class="btn" data-v-go="rivals">Compare with rivals</button>`;
  const hero = `<section class="hero hscore" aria-label="GW${cg} so far">
    <p class="eyebrow">GW${cg} · ${phase === "live" ? `<em><span class="live-dot" aria-hidden="true"></span>${phaseTxt}</em>` : phaseTxt}${phase === "final" ? "" : ` · updated ${hm(D.meta.built)}`}</p>
    <h1><span class="gw-score">${gross}</span> ${provisional ? "<small>provisional points</small>" : "points"}</h1>
    <p class="hero-why">${scoreContext}</p>${progress ? `<p class="hero-why">${progress}</p>` : ""}<div class="hero-acts">${acts}</div></section>`;

  const hc = D.history.find(h => h.gw === cg), hp = D.history.find(h => h.gw === cg - 1);
  let rankTile;
  if ((phase === "live" || phase === "awaiting") && s.rank) {
    const b = L.rank_before, mv = b ? b - s.rank.r : 0;
    rankTile = `<p class="dash-lbl">${term("liverank", "Live rank estimate")}</p><div class="dash-big"><b>${s.rank.edge === "above" ? "Top " : s.rank.edge === "below" ? "Below " : "~"}${rankShort(s.rank.r)}</b></div>
      <p class="dash-sub">${b ? `<span class="${mv > 0 ? "up" : mv < 0 ? "down" : ""}">${mv > 0 ? "▲" : mv < 0 ? "▼" : ""} ${rankShort(Math.abs(mv))}</span> from ${rankShort(b)}. ` : ""}From a sample of ${rankFmt(L.sample_n || 0)} managers.</p>`;
  } else if (phase === "final" && hc?.rank) {
    const mv = hp?.rank ? hp.rank - hc.rank : 0;
    rankTile = `<p class="dash-lbl">Overall rank · official</p><div class="dash-big"><b>${rankFmt(hc.rank)}</b></div>
      <p class="dash-sub">${mv ? `<span class="${mv > 0 ? "up" : "down"}">${mv > 0 ? "▲" : "▼"} ${rankFmt(Math.abs(mv))}</span> since GW${cg - 1}` : `Same as GW${cg - 1}`}</p>`;
  } else {
    rankTile = `<p class="dash-lbl">Live rank estimate</p><div class="dash-big"><b class="mr-na">Unavailable</b></div>
      <p class="dash-sub">${phase === "pre" ? "Appears once matches are under way." : "FPL's rank sample isn't in this update, so there's no estimate."}</p>`;
  }
  const capR = s.capOut ? (s.vice && s.vice.mins > 0 ? s.vice : null) : s.cap;
  let capTile;
  if (capR) {
    const m = s.mult(capR), rs = st.get(capR);
    capTile = `<p class="dash-lbl">Captain${s.capOut ? " · vice took over" : ""}</p><div class="dash-big"><b>${esc(P[capR.id]?.name)}</b><span>${rs.key === "toplay" && !rs.played ? "yet to play" : `${capR.live * m} pts`}</span></div>
      <p class="dash-sub">${capR.live} pts × ${m}${L.chip === "3xc" ? " (Triple Captain)" : ""}${provisional ? ", provisional" : ""}${s.capOut ? `. ${esc(P[s.cap.id]?.name)} didn't play.` : ""}</p>`;
  } else {
    capTile = `<p class="dash-lbl">Captain</p><div class="dash-big"><b>${esc(P[s.cap?.id]?.name || "–")}</b></div>
      <p class="dash-sub">${s.capOut ? `Didn't play. The armband passes to ${esc(P[s.vice?.id]?.name || "your vice")} if he plays.` : `${capX === 3 ? "Triple Captain: points ×3" : "Points ×2"} once he plays.`}</p>`;
  }
  // your score against the forecast saved before the deadline (a real estimate from then, never re-worked)
  const fc = s.hasXp ? s.proj : null, net = gross - hits;
  const fcTile = phase === "final" || phase === "awaiting"
    ? `<p class="dash-lbl">Against the forecast</p><div class="dash-big"><b class="${fc == null ? "mr-na" : net >= fc ? "up" : "down"}">${fc == null ? "Unavailable" : sgn(net - fc)}</b>${fc == null ? "" : "<span>pts</span>"}</div>
      <p class="dash-sub">${fc == null ? `No forecast was saved before the GW${cg} deadline.` : `${f1(fc)} xP forecast before the deadline${hits ? ", after hits" : ""}`}</p>`
    : `<p class="dash-lbl">Still to come</p><div class="dash-big"><b>${left.length}</b><span>starter${left.length === 1 ? "" : "s"}</span></div>
      <p class="dash-sub">${myFxLeft} of your ${myFx.length} matches left${fc != null ? `. Forecast: ${f1(fc)} xP${hits ? " after hits" : ""}` : ""}</p>`;
  const tiles = `<div class="dash gwtiles"><div class="dash-tile">${rankTile}</div><div class="dash-tile">${capTile}</div><div class="dash-tile">${fcTile}</div></div>`;

  // team value and bank, above the pitch (the saved forecast is in the tile above)
  const tv = squadValue(s.rows.map(r => r.id));
  const mrow = moneyRow([
    { lbl: "Team value", val: tv != null ? money(tv) : null, sub: tv != null ? "today's prices" : "a player has no price" },
    { lbl: "In the bank", val: D.meta.fh_restored ? null : money(D.manager.bank), sub: D.meta.fh_restored ? "Free Hit week: FPL shows the restored bank" : "at the deadline" },
  ]);

  // pitch: the XI as submitted, actual points with the armband applied; the bench says whether it counts
  const subOff = new Set(s.subs.map(x => x.out)), subOn = new Map(s.subs.map(x => [x.in, x]));
  const item = r => {
    const cnt = counted.includes(r), m = cnt ? s.mult(r) : 1;
    const role = r.cap ? "cap" : r.vice && s.capOut && r.mins > 0 ? "capvice" : r.vice ? "vice" : "";
    const note = subOff.has(r) ? "Auto-subbed off" : subOn.has(r) ? (subOn.get(r).sure ? "Auto-sub: counts" : "Auto-sub if he plays") : r.cap && s.capOut ? "Armband to vice" : "";
    const rs = st.get(r);
    return { r, st: rs, played: rs.played || r.mins > 0 || rs.key === "done", pts: r.live * m, mult: m, counts: cnt, role, note };
  };
  const xi = s.rows.filter(r => r.pos <= 11).map(item), bench = s.rows.filter(r => r.pos > 11).sort((a, b) => a.pos - b.pos).map(item);
  const benchNote = L.chip === "bboost" ? "Bench Boost: your bench points count."
    : s.subs.length ? `Auto-sub${s.subs.length > 1 ? "s" : ""}: ${s.subs.map(x => `${esc(P[x.in.id]?.name)} for ${esc(P[x.out.id]?.name)}${x.sure ? "" : " (if he plays)"}`).join(", ")}. Only confirmed substitutes' points count.`
    : `Your bench points don't count${!provisional && L.bench_pts != null ? ` (${L.bench_pts} left there)` : ""} unless an auto-sub applies.`;
  const key = liveNum() !== "pts" ? `<span>${LIVE_KEY[liveNum()]}</span><span>${provisional ? "Provisional until FPL confirms" : "Final from FPL"}</span>` : `<span>Big number: actual points, ${capX === 3 ? "Triple Captain ×3" : "captain ×2"} already included (never doubled again)</span><span>${provisional ? "Provisional until FPL confirms" : "Final from FPL"}</span><span>Under it: match state until his match has finished; a double gameweek counts both matches</span>`;
  const pitchCol = `<div class="home-pitch">
    <div class="bar"><h2>Your GW${cg} team</h2><span class="lu-head">${liveNumToggle()}</span></div>
    ${mrow}${livePitch(xi, bench, benchNote, key)}</div>`;

  // rival differences: effective ownership around your rank against what you have, this gameweek's file only
  const sample = fieldSample(D.crowd?.gw === cg ? D.crowd : null), F = sample?.data;
  let rv;
  if (F) {
    const all = L.pts_all || {}, mine = {};
    counted.forEach(r => { mine[r.id] = s.mult(r); });
    const ids = new Set([...Object.keys(F.eo).map(Number), ...Object.keys(mine).map(Number)]);
    const rows = [...ids].filter(i => P[i]).map(i => { const eo = (F.eo[i] || 0) / 100, m = mine[i] || 0, pts = all[i] || 0; return { i, eo, m, pts, d: m - eo, imp: (m - eo) * pts }; });
    const started = phase !== "pre";
    const hurt = rows.filter(r => r.d < -0.3).sort((a, b) => started ? a.imp - b.imp : a.d - b.d).slice(0, 2);
    const help = rows.filter(r => r.d > 0.3).sort((a, b) => started ? b.imp - a.imp : b.d - a.d).slice(0, 2);
    const who = sample.label, avg = sample.key === "near" ? s.near : s.top10k;
    const line = r => `<li class="fdt"><button class="linkish pname" data-p="${r.i}">${esc(P[r.i].name)}</button><span><span class="sr">effective ownership </span>${Math.round(r.eo * 100)}%</span>${started ? `<span><span class="sr">points </span>${r.pts}</span><b class="${r.imp < 0 ? "down" : "up"}"><span class="sr">for you </span>${sgn(r.imp)}</b>` : "<span>–</span><span>–</span>"}</li>`;
    const fCap = Object.entries(F.cap || {}).sort((a, b) => b[1] - a[1])[0];
    rv = sidePanel(`Against ${who}`, `<div class="hub-hd fdt" aria-hidden="true"><span>Player</span><span>Owned</span><span>Points</span><span>For you</span></div>
      <ul class="hub-rows">${[...help, ...hurt.reverse()].map(line).join("")}</ul>
      <details><summary>How to read this</summary><p class="dc-sub">"For you" is the points you gained or lost against them. Effective ownership among ${who} includes captaincy, so it can exceed 100%.${started && provisional ? " Points are provisional." : ""}${fCap && P[fCap[0]] ? ` Their most-captained: ${esc(P[fCap[0]].name)} (${Math.round(fCap[1])}%).` : ""}${avg != null ? ` They average about ${f1(avg)} so far.` : ""}</p></details>`, "", goLink("rivals", "Rivals"));
  } else {
    rv = sidePanel("Field comparison", `<p class="muted side-empty">Ownership sample unavailable for GW${cg}: neither managers near your rank nor the top 10k has a usable sample. It's sampled after each deadline.</p>`, `<button class="btn sm" data-v-go="rivals">Open rivals →</button>`);
  }

  // next deadline: the saved plan
  let nd;
  if (ng && D.meta.deadline) {
    const mine = SB.moves.filter(m => m.gw === ng), ft = D.manager.free_transfers;
    nd = sidePanel(`GW${ng} deadline`, `<p class="tile-n nd-big"><b>${countdown(D.meta.deadline)}</b><span>${ukTime(D.meta.deadline)}</span></p>
      <ul class="hub-rows kv"><li><span>Planned moves</span><b>${mine.length || "None"}</b></li><li><span>Free transfers</span><b>${ft}</b></li><li><span>Bank after the moves</span><b>${money(bankAt(ng))}</b></li></ul>`, `<button class="btn primary sm" data-plgo="edit">Continue planning →</button>`);
  } else nd = sidePanel("Next deadline", `<p class="muted side-empty">No further deadline this season.</p>`);

  // The scores sit beside the pitch and carry your players' points; the full live table goes under the board
  const scores = scoresStrip(), live = livePanel({ showTeamScore: false });
  return `<div class="hub"><div class="hub-top">${hero}${tiles}</div><div class="hub-a">${pitchCol}</div>
    <div id="gwScores" tabindex="-1" class="hub-b gwscores">${scores || `<div class="panel side"><h3>GW${cg} scores</h3><p class="note">Match cards for GW${cg} are shown until the GW${ng || ""} deadline.${phase === "final" ? ' Full breakdown in <button class="linkish" data-v-go="review">Review</button>.' : ""}</p></div>`}</div>
    <div class="hub-c">${rv}${leagueTile()}${nd}</div></div>${live}`;
}

/* ---------- events ---------- */
function bindHome() {
  const tabs = [...document.querySelectorAll("[data-home]")];
  const pick = (k, focus) => {
    if (k !== S.home) { S.home = k; store.set("fpl.home", k); store.set("fpl.home.phase", homePhase()); render(); }
    if (focus) $(`#hometab-${k}`)?.focus();
  };
  tabs.forEach(b => {
    b.onclick = () => pick(b.dataset.home, true);
    b.onkeydown = e => {
      const i = tabs.indexOf(b), n = tabs.length;
      const j = e.key === "ArrowRight" ? (i + 1) % n : e.key === "ArrowLeft" ? (i - 1 + n) % n : e.key === "Home" ? 0 : e.key === "End" ? n - 1 : -1;
      if (j >= 0) { e.preventDefault(); pick(tabs[j].dataset.home, true); }
    };
  });
  const on = (sel, fn) => document.querySelectorAll(sel).forEach(el => el.onclick = () => fn(el));
  // planner shortcuts: data-plgo="view[:tool]" opens that Planner tab (and tool) as the Planner remembers them
  on("[data-plgo]", b => {
    const [v, t] = b.dataset.plgo.split(":");
    S.pview = v; store.set("fpl.pview", v);
    if (t) { S.ptab = t; PT[t] = true; TEAM.on = false; }   // a tool opens on the plan this page was showing
    setView("planner");
    const el = t && $(t === "captains" ? "#planCaptain" : `#pt-${t}`); if (el) { el.scrollIntoView({ block: "start" }); (el.querySelector("summary") && t !== "captains" ? el.querySelector("summary") : el).focus({ preventScroll: true }); }
  });
  on("[data-sqrgo]", () => {
    S.pview = "edit"; store.set("fpl.pview", "edit"); PT.rating = true; setView("planner");
    const el = $("#pt-rating"); if (el) { el.scrollIntoView({ block: "start" }); el.querySelector("summary").focus({ preventScroll: true }); }
  });
  on("[data-scrollto]", b => { const el = $("#" + b.dataset.scrollto); if (el) { el.scrollIntoView({ behavior: calm() ? "auto" : "smooth", block: "start" }); el.focus({ preventScroll: true }); } });
  // Current GW's scores: goals and red cards show on request
  on("[data-scorers]", b => { const on_ = b.closest(".scores").classList.toggle("ev"); b.setAttribute("aria-pressed", String(on_)); b.textContent = on_ ? "Hide scorers" : "Show scorers"; SCORE_VIEW.scorers = on_; });
  on("[data-showall]", b => {
    // Before the deadline: the first 3 items show, the rest behind Show all
    const open = b.getAttribute("aria-expanded") === "true", list = b.closest(".side")?.querySelectorAll(".sa-main li") || [];
    list.forEach((li, i) => { if (i >= 3) li.hidden = open; });
    b.setAttribute("aria-expanded", String(!open)); b.textContent = open ? `Show all ${list.length}` : "Show fewer";
  });
}
