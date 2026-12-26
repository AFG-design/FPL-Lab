// Event binding after each render.
/* ---------- events ---------- */
// one-off highlight on the move just added in "Your moves" (the flash is CSS and is off for reduced motion)
function flashMove(g, inId) {
  const row = $(`#app .move[data-mv="${g}:${inId}"]`); if (!row) return;
  row.classList.add("flash"); setTimeout(() => row.classList.remove("flash"), 1000);
}
// One column: a player or gap you tapped opens its list as a sheet over the foot of the page (views.css). The page gets
// room to scroll behind it, and what you tapped is brought into sight above it, once per tap.
let rbSheetFor = "";
function rbSheet(sheet) {
  const on = !!sheet && plPhone();
  document.body.classList.toggle("rb-open", on);
  const key = on ? `${SB.sel || ""}:${RB.sel ?? ""}` : "";
  if (key === rbSheetFor) return;
  rbSheetFor = key;
  const r = on && $(SB.sel ? `[data-sbp="${SB.sel}"]` : ".rb-empty.on")?.getBoundingClientRect(); if (!r) return;
  const top = sheet.getBoundingClientRect().top;
  if (r.top < 60 || r.bottom > top - 12) scrollBy({ top: r.bottom - top + 24, behavior: "instant" });
}
function bind() {
  document.querySelectorAll("[data-decision]").forEach(b => b.onclick = () => openDecision(b.dataset.decision, +b.dataset.keep));
  const on = (sel, fn, ev = "onclick") => document.querySelectorAll(sel).forEach(el => el[ev] = () => fn(el));
  on("[data-rivalry-remove]", () => { rivalryPin(null); render(); $("[data-rivalry-league]")?.focus({ preventScroll: true }); toast("Current GW pin removed."); });
  on("[data-p]", b => openPlayer(+b.dataset.p));
  // FL-156: a name in the Players table opens details beside the table on wide screens (the sheet otherwise); the
  // table keeps its scroll position and the row stays selected; closing returns focus to the name
  const keepBox = fn => { const bx = $(".explorer .tablebox"), at = bx ? [bx.scrollTop, bx.scrollLeft] : null, y = scrollY; fn(); const nb = $(".explorer .tablebox"); if (nb && at) { nb.scrollTop = at[0]; nb.scrollLeft = at[1]; } scrollTo(0, y); };
  on("[data-pside]", b => { const id = +b.dataset.pside; if (!sideWide()) { openPlayer(id); return; } keepBox(() => { S.side = S.side === id ? null : id; render(); }); (S.side ? $("#sideTitle") : $(`[data-pside="${id}"]`))?.focus(); });
  const sideClose = () => { const id = S.side; keepBox(() => { S.side = null; render(); }); $(`[data-pside="${id}"]`)?.focus(); };
  on("[data-side-close]", sideClose);
  const ps = $("#plSide"); if (ps) ps.onkeydown = e => { if (e.key === "Escape") sideClose(); };
  on("[data-side-star]", b => { const id = +b.dataset.sideStar; keepBox(() => { toggleStar(id); render(); }); $(`[data-side-star="${id}"]`)?.focus(); });
  on("[data-try]", b => openTry(+b.dataset.try));
  on("[data-plan-replace]", b => { const d = $("#dlg"); if (d?.open) d.close(); S.side = null; planReplace(+b.dataset.planReplace); });
  on("[data-side-cmp]", b => { const id = +b.dataset.sideCmp; if (!S.cmp.includes(id)) { if (S.cmp.length >= 4) S.cmp.shift(); S.cmp.push(id); } render(); $("#cmpPanel")?.scrollIntoView({ behavior: "smooth", block: "start" }); });
  // lineup style (components/pitch.js): a display preference only; keeps the toggle where it was on screen
  on("[data-lineup]", b => {
    const v = b.dataset.lineup; if (v === S.lineup) return;
    const top = b.getBoundingClientRect().top, idx = [...document.querySelectorAll("[data-lineup]")].indexOf(b);
    S.lineup = v; store.set("fpl.lineup", v); render();
    const nb = document.querySelectorAll("[data-lineup]")[idx]; if (!nb) return;
    window.scrollBy(0, nb.getBoundingClientRect().top - top); nb.focus({ preventScroll: true });
  });
  on("[data-livenum]", b => { const v = b.dataset.livenum, y = scrollY; S.liveNum = v; store.set("fpl.livenum", v); render(); scrollTo(0, y); $(`[data-livenum="${v}"]`)?.focus({ preventScroll: true }); });
  on("[data-reason]", b => { const [g, o, i, k] = b.dataset.reason.split(":"); openReason(+g, +o, +i, k); });
  on("[data-vmgw]", b => { S.vmgw = b.dataset.vmgw; render(); });
  on("[data-fx]", b => { S.fxMode = b.dataset.fx; store.set("fpl.fxMode", S.fxMode); render(); });
  on("[data-fxn]", b => { S.fxN = b.dataset.fxn === "all" ? "all" : +b.dataset.fxn; render(); });
  on("[data-fxsort]", b => { S.fxSort = b.dataset.fxsort; render(); });
  on("[data-fxmine]", () => { S.fxMine = !S.fxMine; render(); $("[data-fxmine]")?.focus({ preventScroll: true }); });
  on("[data-club]", b => { teamSelectClub(+b.dataset.club); render(); });
  on("[data-club-sel]", b => { teamSelectClub(+b.value); render(); $("#clubSelect")?.focus(); }, "onchange");
  on("[data-tform]", b => { S.teamForm = b.dataset.tform; S.teamSlot = null; render(); });
  on("[data-twin]", b => { S.teamWin = b.dataset.twin === "season" ? "season" : "last5"; store.set("fpl.teamWin", S.teamWin); render(); $(`[data-twin="${S.teamWin}"]`)?.focus({ preventScroll: true }); });
  on("[data-tslot]", b => { const row = b.matches("[data-tsrow]") ? "[data-tsrow]" : ""; S.teamSlot = b.dataset.tslot; S.teamRole = null; render(); $(`${row}[data-tslot="${CSS.escape(S.teamSlot)}"]`)?.focus({ preventScroll: true }); });   // focus stays where you tapped: the pitch or the list
  on("[data-field]", b => { S.field = b.dataset.field; render(); });
  on("[data-sync]", () => openSync());
  on("[data-bbweek]", b => { BB_COMPARE[b.dataset.bbweek] = +b.value; render(); document.querySelector(`[data-bbweek="${b.dataset.bbweek}"]`)?.focus(); }, "onchange");
  bindBookedTransfers();
  on("[data-optimise]", () => optimiseTeam());
  on("[data-optstop]", () => stopSolve());
  const ok = $("#optKeep"); if (ok) ok.onchange = () => { OPT.keep = ok.checked; render(); $("#optKeep")?.focus({ preventScroll: true }); };
  on("[data-setcap]", b => { const [g, id] = b.dataset.setcap.split(":").map(Number); setOv(g, o => { o.cap = id || null; }); render(); });
  on("[data-horizon]", b => { setHorizon(+b.dataset.horizon); render(); });
  on("[data-pair]", b => {
    const [o1, n1, o2, n2] = b.dataset.pair.split(":").map(Number), g = SB.gw;
    editPlan(() => {
      for (const [o, n] of [[o1, n1], [o2, n2]]) {
        const same = SB.moves.find(m => m.gw === g && m.in === o);
        if (same) same.in = n; else { SB.moves = SB.moves.filter(m => !(m.gw >= g && m.out === o)); SB.moves.push({ gw: g, out: o, in: n }); }
      }
    });
    render();
  });
  on("[data-draftsave]", () => {
    const ds = getDrafts(); if (ds.length >= 3) return;
    const name = ($("#draftName")?.value || "").trim() || `Draft ${ds.length + 1}`;
    ds.push(tpStamp({ id: tpId(), name, ...completePlan(), saved: Date.now(), from: "Your plan" }));
    setDrafts(ds); render();
  });
  on("[data-plan-review]", b => openPlanReview(+b.dataset.planReview));
  on("[data-plan-reviewed]", b => { acknowledgePlanReview(b.dataset.planReviewed); render(); });
  on("[data-draftload]", b => {
    const d = getDrafts()[+b.dataset.draftload]; if (!d) return;
    activatePlan(d, "custom", d.id || "i" + b.dataset.draftload); render(); openPlanReview(+b.dataset.draftload);
    // the toast reads the name as text (textContent), so a saved name can't inject markup
    toast(`“${d.name || "Saved plan"}” is now your active plan. Undo is next to Active plan.`);
  });
  on("[data-draftdel]", b => { const ds = getDrafts(); ds.splice(+b.dataset.draftdel, 1); setDrafts(ds); render(); });
  on("[data-sugg]", b => {
    const [o, n] = b.dataset.sugg.split(":").map(Number), g = SB.gw;
    const gainTxt = (b.closest(".sugg")?.querySelector(".sg-gain")?.textContent || "").trim();
    editPlan(() => {
      const same = SB.moves.find(m => m.gw === g && m.in === o);
      if (same) same.in = n; else { SB.moves = SB.moves.filter(m => !(m.gw >= g && m.out === o)); SB.moves.push({ gw: g, out: o, in: n }); }
    });
    render();
    flashMove(g, n);
    toast(`${P[n].name} is in for ${P[o].name}.${/^\+\d/.test(gainTxt) ? ` ${gainTxt} over ${PG.length} GWs.` : ""}`);
  });
  on("[data-afgmove]", b => {
    const [o, n] = b.dataset.afgmove.split(":").map(Number), g = D.meta.next_gw;
    editPlan(() => {
      const same = SB.moves.find(m => m.gw === g && m.in === o);
      if (same) same.in = n; else { SB.moves = SB.moves.filter(m => !(m.gw >= g && m.out === o)); SB.moves.push({ gw: g, out: o, in: n }); }
    });
    render();
  });
  on("[data-lureset]", b => { resetLineup(+b.dataset.lureset); render(); });   // stale saved lineup -> best XI
  on("[data-unrule]", b => { const [kind, id] = b.dataset.unrule.split(":"); SB.rules[kind] = SB.rules[kind].filter(x => x !== +id); saveSandbox(); render(); });
  const hs = $("#hitsSel"); if (hs) hs.onchange = e => { SB.rules.maxHits = e.target.value === "" ? null : +e.target.value; saveSandbox(); };
  on("[data-act]", b => {
    const g = SB.gw, id = SB.sel, a = b.dataset.act;
    if (a === "lock") { SB.rules.locked = SB.rules.locked.includes(id) ? SB.rules.locked.filter(x => x !== id) : [...SB.rules.locked, id]; SB.rules.banned = SB.rules.banned.filter(x => x !== id); saveSandbox(); }
    else if (a === "reset") { delete SB.ov[g]; saveSandbox(); }
    else setOv(g, o => {
      o.start = o.start || []; o.bench = o.bench || [];
      if (a === "cap") o.cap = o.cap === id ? null : id;
      if (a === "vice") o.vice = o.vice === id ? null : id;
      if (a === "bench") { if (o.start.includes(id)) o.start = o.start.filter(x => x !== id); o.bench = [...new Set([...o.bench, id])]; if (o.cap === id) o.cap = null; }
      if (a === "start") { if (o.bench.includes(id)) o.bench = o.bench.filter(x => x !== id); o.start = [...new Set([...o.start, id])]; }
    });
    render();
  });
  bindRivals();   // Rivals tabs, head-to-head, pins, honours week, refresh (below)
  on("[data-cmpteam]", b => { const v = +b.dataset.cmpteam; S.cmpTeam = S.cmpTeam === v ? null : v; WATCH.msg = ""; render(); });
  on("[data-watchadd]", b => watchEdit(+b.dataset.watchadd, true));
  on("[data-unwatch]", b => { watchEdit(+b.dataset.unwatch, false); S.cmpTeam = null; });
  // FL-156: the forecast period (Players, the xP table); never touches the Planner's horizon
  on("[data-xh]", b => { setForecast(+b.dataset.xh); render(); });
  // FL-147: FPL School review; FL-014: its share card
  on("[data-share]", b => schoolShare(b.dataset.share));
  const scf = $("#schoolForm"); if (scf) scf.onsubmit = e => { e.preventDefault(); const v = $("#schoolId").value.trim(); if (/^\d{1,10}$/.test(v) && !SCHOOL.busy) schoolRun(+v); else if (!SCHOOL.busy) { SCHOOL.err = "A team ID is a number."; SCHOOL.res = null; render(); } };
  const cf = $("#cmpForm"); if (cf) cf.onsubmit = e => { e.preventDefault(); const v = +$("#cmpId").value.trim(); if (v > 0) { S.cmpTeam = v; WATCH.msg = ""; render(); } };
  on("[data-plan]", b => { const k = b.dataset.plan; useModelPlan(k, k.includes("_") ? k.split("_")[0] : "balanced"); render(); });
  on("[data-loadplan]", b => { const k = b.dataset.loadplan; useModelPlan(k, k.includes("_") ? k.split("_")[0] : "balanced"); render(); });
  on("[data-undoplan]", () => { undoPlan(); render(); });
  on("[data-v-go]", b => setView(b.dataset.vGo));
  document.querySelectorAll("[data-chippin]").forEach(el => { el.onchange = e => { setChipPin(el.dataset.chippin, e.target.value); render(); }; });
  on("[data-chipplan]", b => { const [[chip, gw], ...also] = b.dataset.chipplan.split(",").map(x => x.split(":")); setChipPin(chip, +gw, Object.fromEntries(also.map(([k, w]) => [k, +w]))); setView("planner"); runReplan(); });
  on("[data-sbgw]", b => {
    const g = +b.dataset.sbgw;
    SB.sel = null; RB.sel = null;
    if (S.view === "planner" && rbDirty() && g !== SB.gw) { RB.ask = g; render(); [...document.querySelectorAll("[data-rbleave]")].find(x => x.offsetWidth)?.focus({ preventScroll: true }); return; }
    SB.gw = g; render();
  });
  // selecting a player: his actions open in the tools panel. Where that panel is out of sight (one column up to 1000px,
  // or a short landscape screen) it's scrolled into view, and focus moves to its heading so keyboard and screen-reader
  // users land on the actions. Tapping him again closes them and focus returns to his card.
  on("[data-sbp]", b => {
    const id = +b.dataset.sbp; SB.sel = SB.sel === id ? null : id; RB.sel = null; rbFresh(); render();
    if (!SB.sel) { $(`[data-sbp="${id}"]`)?.focus(); return; }
    const head = $("#selHead"), r = head?.getBoundingClientRect();
    if (r && (r.top < 60 || r.bottom > innerHeight - (innerWidth < 900 ? 80 : 0))) $("#candPanel")?.scrollIntoView({ behavior: calm() ? "auto" : "smooth", block: "start" });
    head?.focus({ preventScroll: true });
  });
  on("[data-pecap]", () => { SB.sel = null; S.ptab = "captains"; PT.captains = true; render(); $("#pt-captains")?.scrollIntoView({ block: "start" }); $("#pt-captains summary")?.focus({ preventScroll: true }); });
  // FL-341: folded panels; a chart inside is sized when it's first shown
  document.querySelectorAll("[data-pfold]").forEach(d => { d.ontoggle = () => { FOLDS[d.dataset.pfold] = d.open; if (d.open) fitCharts(); }; });
  on("[data-plmore]", () => { const n = S.plShow || PL_PAGE; S.plShow = n + PL_PAGE; render(); document.querySelectorAll(".explorer tbody .pname")[n]?.focus({ preventScroll: true }); });
  document.querySelectorAll("[data-pefold]").forEach(d => { d.ontoggle = () => { PE[d.dataset.pefold] = d.open; }; });
  // the editor's tool folds: remember which are open this visit, and the last one opened
  document.querySelectorAll("[data-ptool]").forEach(d => { d.ontoggle = () => { const k = d.dataset.ptool; if (d.dataset.auto && d.open) { delete d.dataset.auto; return; } PT[k] = d.open; if (d.open) { S.ptab = k; } }; });
  on("[data-missgw]", b => { S.missGw = +b.dataset.missgw; render(); });
  on("[data-rateplan]", b => { const [o, i] = b.dataset.rateplan.split(":").map(Number); makeTransfer(D.meta.next_gw, o, i); toast(`${P[o].name} → ${P[i].name} added to your GW${D.meta.next_gw} plan.`); render(); });
  on("[data-revgw]", b => { S.revGw = +b.dataset.revgw; render(); });
  on("[data-rotpos]", b => { S.rotPos = b.dataset.rotpos; S.rotCap = null; render(); });
  on("[data-rotcap]", b => { S.rotCap = +b.dataset.rotcap; render(); });
  on("[data-ics]", () => deadlinesICS());
  on("[data-statlabels]", b => openStatLabels(b.dataset.statlabels));
  // "home": the team Home shows (locked in), not a plan you've changed since
  on("[data-howto]", b => { const open = () => openMovesSummary(+b.dataset.howto); if (b.dataset.howtofor === "home") withPlan(homeTeam().plan, open); else open(); });
  // FL-372: Lock in copies the plan on screen into Home's team; Unlock goes back to your FPL team
  on("[data-lockin]", () => { const why = lockPlan(); if (why) return toast(why); render(); $("[data-unlock]")?.focus({ preventScroll: true }); toast("Locked in. Home shows this team until you unlock it."); });
  on("[data-unlock]", () => { unlockPlan(); render(); $("[data-lockin]")?.focus({ preventScroll: true }); toast("Unlocked. Home shows your FPL team."); });
  on("[data-cancel]", () => { const id = SB.sel; SB.sel = null; render(); $(`[data-sbp="${id}"]`)?.focus(); });
  // My team: your FPL team or your plan (FL-365)
  on("[data-teamview]", b => { TEAM.on = b.dataset.teamview === "fpl"; SB.sel = null; render(); $(`[data-teamview="${TEAM.on ? "fpl" : "plan"}"]`)?.focus({ preventScroll: true }); });
  on("[data-undo]", b => { editPlan(() => SB.moves.splice(+b.dataset.undo, 1)); render(); });
  on("[data-reset]", () => { setPlan([], "custom"); render(); });
  // editing My team (planner.js plannerDraft): take out, swap, fill, save, Undo/Redo, Draft | My FPL team, the player list.
  // On a phone the list is a sheet over the page, so taking a player out leaves it closed: you may want to take out more.
  const rbFresh = () => { RB.q = ""; RB.team = "ALL"; };
  const rbTake = i => { if (i < 0) return; SB.sel = null; rbFresh(); rbRemoveSlot(i); if (plPhone()) RB.sel = null; render(); $(`[data-rbsel="${i}"]`)?.focus({ preventScroll: true }); };
  const rbSwapTo = (o, i) => { const why = rbSwap(o, i); if (why) return toast(why); SB.sel = null; rbFresh(); render(); $(`[data-sbp="${i}"]`)?.focus({ preventScroll: true }); };
  const rbSave = () => {
    const g = SB.gw, had = new Set(SB.moves.map(m => `${m.gw}:${m.in}`)), n = rbConfirm();
    if (n !== false) toast(`Saved to your plan: ${n || "no"} transfer${n === 1 ? "" : "s"} in GW${g}. Undo is under Your moves.`);
    return n === false ? [] : SB.moves.filter(m => !had.has(`${m.gw}:${m.in}`));
  };
  on("[data-rbview]", b => { RB.view = b.dataset.rbview === "real" ? "real" : "draft"; SB.sel = null; RB.sel = null; render(); $(`[data-rbview="${RB.view}"]`)?.focus({ preventScroll: true }); });
  on("[data-rbfill]", () => { rbFill(); });
  on("[data-rbundo]", () => { if (rbUndo()) { SB.sel = null; render(); $("[data-rbundo]")?.focus({ preventScroll: true }); } });
  on("[data-rbredo]", () => { if (rbRedo()) { SB.sel = null; render(); $("[data-rbredo]")?.focus({ preventScroll: true }); } });
  on("[data-rbclear]", () => { rbFresh(); rbClearAll(); if (plPhone()) RB.sel = null; render(); $("[data-rbsel=\"0\"]")?.focus(); });
  on("[data-rbdrop]", () => { startRebuild(SB.gw); SB.sel = null; render(); $("[data-optimise]")?.focus({ preventScroll: true }); });
  on("[data-rbwc]", () => { RB.wc = !RB.wc; render(); $("[data-rbwc]")?.focus({ preventScroll: true }); });
  on("[data-rbconfirm]", () => { const added = rbSave(); render(); added.forEach(m => flashMove(m.gw, m.in)); });
  on("[data-rbleave]", b => {
    const to = RB.ask, how = b.dataset.rbleave; RB.ask = null;
    if (how === "save") rbSave();
    if (how !== "stay") { SB.gw = to; startRebuild(to); }
    render(); $(`[data-sbgw="${SB.gw}"]`)?.focus({ preventScroll: true });
  });
  on("[data-rbrem]", b => rbTake(+b.dataset.rbrem));
  on("[data-rbout]", b => rbTake(RB.slots.findIndex(s => s.id === +b.dataset.rbout)));
  on("[data-rbswap]", b => rbSwapTo(SB.sel, +b.dataset.rbswap));
  on("[data-rbpair]", b => rbSwapTo(...b.dataset.rbpair.split(":").map(Number)));
  on("[data-rbsel]", b => {
    const idx = +b.dataset.rbsel;
    RB.sel = RB.sel === idx ? null : idx; SB.sel = null; rbFresh();
    render();
    (RB.sel != null && plPhone() ? $("#rbMarketH") : $(`[data-rbsel="${idx}"]`))?.focus({ preventScroll: true });
  });
  on("[data-rbclose]", () => { const i = RB.sel; RB.sel = null; render(); $(`[data-rbsel="${i}"]`)?.focus({ preventScroll: true }); });
  on("[data-rbadd]", b => {
    const pid = +b.dataset.rbadd;
    if (rbAddPlayer(pid)) { rbFresh(); render(); toast(`${P[pid].name} added. Not saved yet.`); }
  });
  const sheet = $(".rb-sheet"); if (sheet) sheet.onkeydown = e => { if (e.key === "Escape") sheet.querySelector("[data-cancel], [data-rbclose]")?.click(); };
  rbSheet(sheet);
  const rbt = $("#rbteam"); if (rbt) rbt.onchange = () => { RB.team = rbt.value; render(); $("#rbteam")?.focus({ preventScroll: true }); };
  const rbs = $("#rbsort"); if (rbs) rbs.onchange = () => { RB.sort = rbs.value; render(); $("#rbsort")?.focus({ preventScroll: true }); };
  const rba = $("#rbaff"); if (rba) rba.onchange = () => { RB.aff = rba.checked; render(); $("#rbaff")?.focus({ preventScroll: true }); };
  on("th[data-sort]", th => { const k = th.dataset.sort; if (S.sort === k) S.dir *= -1; else { S.sort = k; S.dir = ["name", "team", "pos"].includes(k) ? 1 : -1; } render(); });
  on("[data-stsort]", th => { S.stSort = th.dataset.stsort; render(); });
  on("[data-stab]", b => { S.stab = b.dataset.stab; store.set("fpl.stab", S.stab); render(); });
  on("[data-stab-sel]", s => { S.stab = s.value; store.set("fpl.stab", S.stab); render(); }, "onchange");
  on("[data-posseg]", b => { const [k, v] = b.dataset.posseg.split(":"); S[k] = v; render(); });
  on("[data-shsort]", th => { S.shSort = th.dataset.shsort; render(); });
  on("[data-bosort]", th => { S.boSort = th.dataset.bosort; render(); });
  on("[data-stpos]", b => { S.stPos = b.dataset.stpos; render(); });
  on("[data-cmp]", c => { const id = +c.dataset.cmp; if (c.checked) { if (S.cmp.length >= 4) S.cmp.shift(); S.cmp.push(id); } else S.cmp = S.cmp.filter(x => x !== id); render(); }, "onchange");
  on("[data-uncmp]", b => { S.cmp = S.cmp.filter(x => x !== +b.dataset.uncmp); render(); });
  const tsel = $("#trendTeam"); if (tsel) tsel.onchange = e => { S.trendTeam = +e.target.value; render(); };
  const cq = $("#chartq");
  if (cq) cq.onchange = () => {
    const v = cq.value; const p = D.players.find(p => `${p.name} (${T[p.team].short})` === v);
    if (p && !S.cmp.includes(p.id)) { if (S.cmp.length >= 4) S.cmp.shift(); S.cmp.push(p.id); render(); }
  };
  const live = (id, key, obj) => {
    const el = $(id); if (!el) return;
    el.oninput = () => { obj[key] = el.value; clearTimeout(el._t); el._t = setTimeout(() => { const pos = el.selectionStart; render(); const n = $(id); if (n) { n.focus(); n.setSelectionRange(pos, pos); } }, 200); };
  };
  live("#q", "q", S); live("#rbq", "q", RB);
  // player explorer filters and column toggles
  on("[data-fpos]", b => { S.pos = b.dataset.fpos; render(); });
  on("[data-ftoggle]", b => { const k = b.dataset.ftoggle; S[k] = !S[k]; render(); $(`[data-ftoggle="${k}"]`)?.focus({ preventScroll: true }); });
  [["#fteam", "team"], ["#fmin", "minp"], ["#fmax", "maxp"], ["#fform", "minform"], ["#fown", "own"], ["#fnail", "minnail"], ["#fxmin", "minxmin"], ["#ffx", "fxtop"], ["#farch", "arch"]].forEach(([id, k]) => { const el = $(id); if (el) el.onchange = () => { S[k] = el.value; render(); }; });
  on("[data-fclear]", () => { Object.assign(S, { pos: "ALL", team: "ALL", minp: "", maxp: "", minform: "", own: "any", minnail: "", minxmin: "", fxtop: "", arch: "", mineOnly: false, rshift: false, sedge: false, q: "" }); render(); });
  // FL-156: presets ask first (what they set and clear), then fill in the filter bar
  on("[data-preset]", b => { S.presetAsk = S.presetAsk === b.dataset.preset ? null : b.dataset.preset; render(); $("[data-preset-apply]")?.focus(); });
  const pss = $("#presetSel"); if (pss) pss.onchange = () => { S.presetAsk = pss.value || null; render(); $("[data-preset-apply]")?.focus(); };
  // the Filters panel (players.js): toggle it (closing it drops a preset that wasn't applied), or remove one filter by its chip
  on("[data-filters]", () => { const open = !!S.filtOpen || !!S.presetAsk; S.filtOpen = !open; if (open) S.presetAsk = null; render(); $(".pl-fbtn")?.focus(); });
  on("[data-fdrop]", b => { S[b.dataset.fdrop] = PV_DEFAULT[b.dataset.fdrop]; render(); ($(".pl-chip") || $(".pl-fbtn"))?.focus(); });
  on("[data-preset-apply]", b => { presetApply(b.dataset.presetApply); render(); $(`[data-preset="${b.dataset.presetApply}"]`)?.focus(); });
  on("[data-preset-cancel]", () => { const k = S.presetAsk; S.presetAsk = null; render(); $(`[data-preset="${k}"]`)?.focus(); });
  const keepCols = () => { const d = $(".colpick"); return d && d.open; };
  // FL-156: a column you switch on goes at the end; switching one off keeps the others' order
  on("[data-col]", c => { const k = c.dataset.col, cur = colsOn().filter(x => x !== k); store.set("fpl.cols", c.checked ? [...cur, k] : cur); const open = keepCols(); render(); if (open) { $(".colpick").open = true; $(`[data-col="${k}"]`)?.focus(); } }, "onchange");
  on("[data-colmove]", b => { const [k, d] = b.dataset.colmove.split(":"); colMove(k, +d); render(); $(".colpick").open = true; const n = $(`[data-colmove="${b.dataset.colmove}"]`); (n && !n.disabled ? n : $(`[data-col="${k}"]`))?.focus(); });
  // FL-156: saved views and density on Players
  const pvs = $("#pvSel"); if (pvs) pvs.onchange = () => { pvSelect(pvs.value); render(); $("#pvSel")?.focus(); };
  on("[data-pvact]", b => { const a = b.dataset.pvact;
    if (a === "new" || a === "rename") { S.pvEdit = a; S.pvMsg = ""; render(); $("#pvName")?.focus(); return; }
    if (a === "delete") { S.pvEdit = "delete"; S.pvMsg = ""; render(); $('[data-pvact="cancel"]')?.focus(); return; }
    if (a === "cancel") S.pvEdit = null; else if (a === "update") pvUpdate(); else if (a === "confirm-delete") { pvDelete(); S.pvEdit = null; }
    render(); $("#pvSel")?.focus(); });
  const pvf = $("#pvForm"); if (pvf) pvf.onsubmit = e => { e.preventDefault(); pvSaveAs($("#pvName").value, S.pvEdit); render(); (S.pvEdit ? $("#pvName") : $("#pvSel"))?.focus(); };
  on("[data-dens]", b => { S.pdens = b.dataset.dens === "comfy" ? "comfy" : "compact"; store.set("fpl.pdensity", S.pdens); render(); });
  on("[data-colreset]", () => { store.set("fpl.cols", null); render(); });
  bindHome();   // homepage view switch and shortcuts (views/home.js)
  bindXp();   // xP table controls (views/xptable.js)
  bindTpaths();   // Planner → Transfer paths (views/tpaths.js)
  bindTpEdit();   // "Editing saved path" bar in Your plan
  bindPlannerViews();   // Planner view tabs (views/planner-views.js)
  bindStatsMore();   // Goals & assists, Defence and Points leaders controls (views/stats-more.js)
  // FL-122: strips that scroll sideways show it with a faded edge (components/ui.js), on Fixtures and Stats.
  // Never the Planner's tabs (.pviews, .gwsel, .pvstratseg: FL-090). FL-208's strategy cards left with the old My team tab.
  // The edge is checked on render and on scroll only, so a resize or late font can leave it stale until the next scroll.
  if (["fixtures", "stats", "review", "vsmodel"].includes(S.view)) scrollStrips("#app .seg");
  if (S.view === "fixtures") bindFixtures();
  if (S.view === "quiz") bindQuiz();
}

/* Rivals: tabs (arrow keys move between them, as the Planner's and Home's), the remembered league, head-to-head with a
   manager, pinning (one per league), the Weekly honours week and "Refresh scores". Focus returns to the control used. */
function bindRivals() {
  if (S.view !== "rivals") return;
  const on = (sel, fn) => document.querySelectorAll(sel).forEach(el => el.onclick = () => fn(el));
  const refocus = sel => $(sel)?.focus({ preventScroll: true });
  on("[data-rtab]", b => { S.rtab = b.dataset.rtab; render(); refocus(`[data-rtab="${S.rtab}"]`); });
  on("[data-ltab]", b => { const was = S.ltab; S.ltab = b.dataset.ltab; render(); refocus(`[role="tab"][data-ltab="${S.ltab}"]`); if (was === "h2h") window.scrollTo({ top: 0 }); });
  document.querySelectorAll('.rv-tabs [role="tab"]').forEach(t => t.onkeydown = e => {
    const tabs = [...t.parentElement.querySelectorAll('[role="tab"]')], i = tabs.indexOf(t);
    const j = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
    if (j == null) return;
    e.preventDefault(); tabs[(j + tabs.length) % tabs.length].click();
  });
  const ls = $("#leagueSel"); if (ls) ls.onchange = e => { store.set("fpl.league", +e.target.value); S.rival = null; S.hgw = null; HOF.customLg = null; HOF.spot = null; if (S.ltab === "h2h") S.ltab = "standings"; render(); refocus("#leagueSel"); };
  on("[data-rvh2h]", b => { S.rival = +b.dataset.rvh2h || null; S.ltab = "h2h"; render(); window.scrollTo({ top: 0 }); refocus("#h2h-h"); });
  on("[data-rivalry-league]", b => { rivalryPin("league", +b.dataset.rivalryLeague); render(); refocus("[data-rivalry-remove]"); toast("League pinned to Current GW."); });
  on("[data-rvpin]", b => {
    const lg = rvLeague(D.crowd?.leagues || []).lg; if (!lg) return;
    const pins = rvPins(), v = +b.dataset.rvpin, was = pins[lg.id];
    if (v) pins[lg.id] = v; else delete pins[lg.id];
    store.set("fpl.rivalPins", pins);
    if (v) rivalryPin("rival", lg.id, v);
    else if (store.get(rivalryKey())?.entry === was) rivalryPin(null);
    render(); refocus("[data-rvpin]");
    const nm = id => lg.rows.find(r => r.entry === id)?.player || "that manager";
    toast(v ? `${nm(v)} is your pinned rival in ${lg.name}${was && was !== v ? `, instead of ${nm(was)}` : ""}.` : `${nm(was)} is unpinned. The closest manager on points leads instead.`);
  });
  on("[data-rvrefresh]", () => { const p = checkData(); render(); refocus("[data-rvrefresh]"); p.then(() => refocus("[data-rvrefresh]")); });
  on("[data-hgw]", b => {
    if (!b.dataset.hgw) return;
    const lbl = b.getAttribute("aria-label"); S.hgw = +b.dataset.hgw; render();
    const nb = $(`[data-hgw][aria-label="${lbl}"]`); (nb && !nb.disabled ? nb : $("#hgwSel"))?.focus({ preventScroll: true });
  });
  const hs = $("#hgwSel"); if (hs) hs.onchange = () => { S.hgw = +hs.value; render(); refocus("#hgwSel"); };
  on("[data-awretry]", () => { AW.err = null; loadAwards(); render(); });
  bindLeagueHistory();
}
