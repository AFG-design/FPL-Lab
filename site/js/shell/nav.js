// Header, navigation and the view router.
function countdown(iso) {
  if (!iso) return "–";
  const ms = new Date(iso) - new Date();
  if (ms <= 0) return "Passed";
  const d = Math.floor(ms / 864e5), h = Math.floor(ms % 864e5 / 36e5), m = Math.floor(ms % 36e5 / 6e4);
  return d ? `${d}d ${h}h` : h ? `${h}h ${m}m` : `${m}m`;
}
// the countdown as part of a sentence: "2d 4h left", or "deadline passed" once it has gone (never "Passed left")
function timeLeft(iso) {
  const c = countdown(iso);
  return c === "Passed" ? "deadline passed" : c === "–" ? "no deadline yet" : `${c} left`;
}
const ukTime = iso => new Date(iso).toLocaleString("en-GB", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/London" });


const deadlineSoon = iso => { const ms = iso ? new Date(iso) - new Date() : 0; return ms > 0 && ms < 3 * 36e5; };
let RANK_INTRO_DONE = false;
const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
function header() {
  const m = D.manager, meta = D.meta;
  $("#teamName").textContent = m.team;
  $("#mgr").textContent = `${m.name}, team ${meta.team_id}`;
  const last = D.history[D.history.length - 1], prev = D.history[D.history.length - 2];
  const mv = prev && last ? prev.rank - last.rank : 0;
  const move = mv ? `<span class="${mv > 0 ? "up" : "down"}">${mv > 0 ? "▲" : "▼"} ${rankFmt(Math.abs(mv))}</span>` : `<span class="muted">No change</span>`;
  $("#score").innerHTML =
    statBadge("Overall rank", `<span id="rankNum">${rankFmt(m.rank)}</span>`, { sub: move }) +
    statBadge("Points", rankFmt(m.points), { sub: `GW${meta.picks_gw}: ${m.gw_points ?? "–"}` }) +
    statBadge("Bank", money(m.bank), { sub: `${m.free_transfers} free transfer${m.free_transfers === 1 ? "" : "s"}` });
  // the deadline sits in its own pill beside the team name, so on phones it shares the first row instead of squeezing
  // the three numbers below. No deadline (season over, or FPL hasn't published it): the pill says so, no countdown.
  $("#dlpill").innerHTML = `<button type="button" class="stat deadline${deadlineSoon(meta.deadline) ? " soon" : ""}" data-godl="1" title="Open Deadlines"><span id="cd" class="dl-cd">${countdown(meta.deadline)}</span><span class="dl-txt"><span class="dl-l">${meta.next_gw ? `GW${meta.next_gw} deadline` : "Next deadline"}</span><span class="stat-sub">${meta.deadline ? ukTime(meta.deadline) : meta.season_over ? "Season over" : ""}</span></span></button>`;
  // first load only: the rank arrow nudges up and the rank counts in from last week's figure
  if (!RANK_INTRO_DONE) {
    RANK_INTRO_DONE = true;
    const rn = $("#rankNum");
    if (rn && !calm() && mv && m.rank != null) {
      const arrow = $("#score .stat-sub .up, #score .stat-sub .down"); if (arrow) arrow.classList.add("nudge");
      const from = m.rank + mv, to = m.rank, t0 = performance.now();
      const step = now => { const k = Math.min(1, (now - t0) / 700), e = 1 - Math.pow(1 - k, 3); rn.textContent = rankFmt(Math.round(from + (to - from) * e)); if (k < 1) requestAnimationFrame(step); };
      rn.textContent = rankFmt(from); requestAnimationFrame(step);
    }
  }
  const built = new Date(meta.built);
  const when = built.toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/London" });
  // FL-121: on phones the banner is hidden and the "Updated" link turns into a one-line warning ("Data 5 hours old"),
  // which opens Data health for the reason; the full banner stays on wider screens. One refresh button either way.
  const h = typeof healthInfo === "function" ? healthInfo() : null;
  const rLabel = REFRESH.busy ? ["Refreshing", "Refreshing"] : h ? ["Refresh now", "Refresh"] : ["Refresh data", "Refresh"];
  const sLabel = syncReady() ? ["Sync on", "Sync on"] : ["Sync plan", "Sync"];
  const lbl = ([full, short]) => full === short ? full : `<span class="lbl-full">${full}</span><span class="lbl-short">${short}</span>`;
  const showNote = S.view === "week" || S.view === "planner";
  $("#meta").innerHTML = `${h ? healthBanner(h) : ""}
    <button type="button" class="st-when${h ? ` stale ${h.bad ? "bad" : "warn"}` : ""}" data-gohealth="1" title="Open Data health">${h ? `${icon("alert")}<span class="st-upd">Updated ${when}</span><span class="st-age">${h.short}</span>` : `<span class="live-dot" aria-hidden="true"></span>Updated ${when}`}</button>
    <span class="st-note"${showNote ? "" : " hidden"}>Your GW${meta.picks_gw} squad. Transfers made on the FPL site appear after the deadline.</span>
    <span class="st-acts">
      <button class="btn ${h ? "" : "ghost "}sm" data-refresh="1" aria-label="${rLabel[0]}" ${REFRESH.busy ? "aria-busy=\"true\"" : ""}>${icon("refresh")}${lbl(rLabel)}</button>
      <button class="btn ghost sm" data-sync="1" aria-label="${sLabel[0]}">${icon("sync")}${lbl(sLabel)}</button>
    </span>
    <span class="st-msg" id="refreshMsg">${esc(REFRESH.msg)}</span><span class="st-msg" id="syncMsg">${esc(SYNC.msg || "")}</span>`;
  const hl = $("#meta [data-gohealth]"); if (hl) hl.onclick = () => setView("health");
  const dl = $("#dlpill [data-godl]"); if (dl) dl.onclick = () => setView("deadlines");
  document.querySelectorAll("#meta [data-refresh]").forEach(rb => rb.onclick = () => { if (!REFRESH.busy) startRefresh(); });
  const sb2 = $("#meta [data-sync]"); if (sb2) sb2.onclick = () => openSync();
  updateNavBadges(h);
}
// FL-396: glanceable counts in the desktop sidebar (flagged squad count on This week, free transfers on Planner,
// subtle warning dot on Model when Data health warns or data is stale). Missing data: badge omitted cleanly.
function updateNavBadges(stale) {
  const nav = $("#sidenav"); if (!nav || !D) return;
  const set = (v, html) => {
    const b = nav.querySelector(`[data-v="${v}"]`); if (!b) return;
    b.querySelector(".nav-badge, .nav-dot")?.remove();
    if (html) b.insertAdjacentHTML("beforeend", html);
  };
  const flags = (D.squad || []).filter(s => { const p = P[s.id]; return p && p.status !== "a" && (p.chance == null || p.chance < 75); }).length;
  set("week", flags ? `<span class="nav-badge warn" title="${flags} flagged player${flags === 1 ? "" : "s"} in your squad">${flags}</span>` : "");
  const ft = D.manager?.free_transfers;
  set("planner", ft != null ? `<span class="nav-badge" title="${ft} free transfer${ft === 1 ? "" : "s"}">${ft} FT</span>` : "");
  const healthWarn = !!(stale || D.health?.warnings?.length);
  set("model", healthWarn ? '<span class="nav-dot" title="Data health has a warning" aria-label="Data health warning"></span>' : "");
}

/* ---------- navigation: sidebar on desktop, bottom bar + sheet on phones ---------- */
const NAV = [
  ["Matchday", [["week", "This week"], ["planner", "Planner"], ["rivals", "Rivals"], ["deadlines", "Deadlines"]]],
  ["AFG", [["afg", "AFG suggestion"]]],
  ["Analysis", [["players", "Players"], ["team", "Team"], ["fixtures", "Fixtures"], ["school", "FPL School"]]],
  ["Season", [["chips", "Chips"], ["review", "Review"], ["vsmodel", "You vs the model"], ["model", "Model"]]],
  ["Play", [["quiz", "Football Quiz"]]],
];
const MORE = [["deadlines", "Deadlines", "Deadline countdown, price changes, kick-offs"], ["team", "Team", "Club formations, minute share by slot, fixtures and picks"], ["fixtures", "Fixtures", "Fixture difficulty for every team"], ["chips", "Chips", "When to play each chip"], ["review", "Review", "Your gameweeks and season so far"], ["vsmodel", "You vs the model", "Your points against the model's target each week"], ["model", "Model", "How accurate the projections are, and data health"], ["afg", "AFG suggestion", "A fan's-eye punt on top of the model"], ["school", "FPL School", "Rate any team by its ID, with one suggested move"], ["quiz", "Football Quiz", "Top-5 ranked football trivia"]];
const BOTTOM = [["week", "This week"], ["planner", "Planner"], ["rivals", "Rivals"], ["players", "Players"], ["more", "More"]];
// Pages reached from a sibling's tabs rather than their own nav entry: Stats and the xP table sit with Players, Data health with Model.
const SUBNAV = [[["players", "Players"], ["stats", "Stats"], ["xptable", "xP table"]], [["model", "Model"], ["health", "Data health"]]];
const PARENT = { stats: "players", xptable: "players", health: "model" };
function subNav(v) {
  const grp = SUBNAV.find(g => g.some(([x]) => x === v));
  return grp ? `<div class="seg subnav" role="group" aria-label="Section">${grp.map(([x, l]) => `<button type="button" data-v-go="${x}" aria-pressed="${x === v}">${l}</button>`).join("")}</div>` : "";
}
$("#sidenav").innerHTML = NAV.map(([g, items]) => `<div class="navgroup"><span class="navhead">${g}</span>${items.map(([v, l]) => `<button type="button" data-v="${v}">${icon(v)}<span>${l}</span></button>`).join("")}</div>`).join("");
$("#bottomnav").innerHTML = BOTTOM.map(([v, l]) => `<button type="button" data-v="${v}" ${v === "more" ? 'aria-haspopup="menu" aria-expanded="false" id="moreBottom"' : ""}>${icon(v)}<span>${l}</span></button>`).join("");
function moreItems() { return MORE.map(([v, l, d]) => `<button role="menuitem" data-v="${v}" aria-current="${(PARENT[S.view] || S.view) === v ? "page" : "false"}">${icon(v)}<b>${l}</b><span>${d}</span></button>`).join(""); }
function closeMore() { $("#moreSheet").hidden = true; $("#moreBottom").setAttribute("aria-expanded", "false"); }
function openMore() {
  const sh = $("#moreSheet"); sh.querySelector(".sheetbody").innerHTML = moreItems(); sh.hidden = false;
  $("#moreBottom").setAttribute("aria-expanded", "true"); sh.querySelector("button")?.focus();
}
$("#sidenav").addEventListener("click", e => { const b = e.target.closest("[data-v]"); if (b) setView(b.dataset.v); });
$("#moreSheet").addEventListener("click", e => { const b = e.target.closest("[data-v]"); closeMore(); if (b) setView(b.dataset.v); });
$("#bottomnav").addEventListener("click", e => {
  const b = e.target.closest("[data-v]"); if (!b) return;
  if (b.dataset.v === "more") { $("#moreSheet").hidden ? openMore() : closeMore(); return; }
  closeMore(); setView(b.dataset.v);
});
document.addEventListener("keydown", e => { if (e.key === "Escape" && !$("#moreSheet").hidden) { closeMore(); $("#moreBottom").focus(); } });
function setView(v, { push = true } = {}) {
  S.view = v; store.set("fpl.view", v);
  if (push && location.hash !== "#" + v) history.pushState(null, "", "#" + v);
  render(); window.scrollTo({ top: 0 }); $("#app").focus({ preventScroll: true });
}
// back/forward buttons and links like #fixtures
addEventListener("hashchange", () => { const v = location.hash.slice(1); if (VIEWS.includes(v) && v !== S.view) setView(v, { push: false }); });

const VIEW_FN = () => ({ health: vHealth, deadlines: vDeadlines, week: vWeek, afg: vAfg, planner: vPlanner, rivals: vRivals, review: vReview, fixtures: vFixtures, team: vTeam, players: vPlayers, stats: vStats, xptable: vXpTable, chips: vChips, season: vReview, model: vModel, vsmodel: vVsModel, school: vSchool, quiz: vQuiz });
function render() {
  const navV = PARENT[S.view] || S.view, inMore = MORE.some(m => m[0] === navV);
  document.querySelectorAll("#sidenav [data-v], #bottomnav [data-v]").forEach(b => {
    const on = b.dataset.v === navV || (b.dataset.v === "more" && inMore);
    if (on) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
  });
  const note = $("#meta .st-note");
  if (note) note.hidden = S.view !== "week" && S.view !== "planner";
  if (!D) return;
  if (NEEDS_EXTRA.includes(S.view) && !EXTRA.ready) {
    if (EXTRA.failed) {
      $("#app").innerHTML = stateView({ kind: "error", title: "Player detail didn't load",
        body: `${esc(EXTRA.failed)}, so shots, bonus, defence and history can't be shown. This is usually a brief hiccup while the site updates.`,
        action: '<button class="btn primary" id="retryExtra">Try again</button>' });
      $("#retryExtra").onclick = () => { EXTRA.failed = null; render(); };
      return;
    }
    $("#app").innerHTML = skeleton(); loadExtra(); return;
  }
  teamFirst();   // FL-365: the Planner opens on your FPL team, every other page on the plan
  const fn = VIEW_FN()[S.view] || vWeek;
  let html;
  FIT_CHARTS.length = 0; // FL-182: this render's fit charts (views/stats.js)
  try { html = fn(); } catch (e) {
    console.error(e);
    html = stateView({ kind: "error", title: "This section couldn't be drawn", body: "Something in the latest data didn't match what this page expects. Other sections should still work, and the next data refresh may fix it.", action: `<button class="btn" data-v-go="week">Go to This week</button>` });
  }
  $("#app").innerHTML = `<section class="view view-${S.view}">${subNav(S.view)}${html}</section>`;
  // wide tables scroll sideways: make them reachable by keyboard
  document.querySelectorAll("#app .tablebox").forEach(t => { t.tabIndex = 0; t.setAttribute("role", "region"); t.setAttribute("aria-label", t.closest(".panel")?.querySelector("h2, h3")?.textContent || "Table"); });
  const go = $("#app [data-v-go]"); if (go) go.onclick = () => setView(go.dataset.vGo);
  bind();
  if (typeof fillStyles === "function") fillStyles();   // Beta style profiles (components/styles.js), loaded on demand
  updatePhoneTableHeaders();
  fitCharts();
}

// FL-130: horizontal overflow creates a scroll container even without a height cap,
// so CSS sticky alone cannot follow the page. Move the real, interactive headings;
// no duplicate controls or guessed column widths. Empty/loading tables need no work.
function updatePhoneTableHeaders() {
  const phone = matchMedia("(max-width: 600px)").matches;
  const top = Math.max(0, document.querySelector(".topbar")?.getBoundingClientRect().bottom || 0);
  document.querySelectorAll(".explorer > .tablebox, .xptable > .tablebox, .stt-panel .tablebox").forEach(box => {
    const head = box.querySelector("thead");
    if (!head) return;
    const rect = box.getBoundingClientRect();
    const offset = phone ? Math.max(0, Math.min(top - rect.top - box.clientTop, box.clientHeight - head.offsetHeight)) : 0;
    box.style.setProperty("--phone-head-offset", `${offset}px`);
  });
}
let phoneHeaderFrame = 0;
function schedulePhoneTableHeaders() {
  if (phoneHeaderFrame) return;
  phoneHeaderFrame = requestAnimationFrame(() => { phoneHeaderFrame = 0; updatePhoneTableHeaders(); });
}
addEventListener("scroll", schedulePhoneTableHeaders, { passive: true });
addEventListener("resize", schedulePhoneTableHeaders);
// FL-182: redraw fit charts (views/stats.js) at their new width, once per frame
let fitFrame = 0;
addEventListener("resize", () => { if (!fitFrame) fitFrame = requestAnimationFrame(() => { fitFrame = 0; if (typeof fitCharts === "function") fitCharts(); }); });   // a phone can resize before stats.js has loaded
