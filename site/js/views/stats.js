// Stats.
/* ---------- Stats ---------- */
/* FL-182: a chart made with { fit: true } is drawn again at its box's real width once it is on the page (fitCharts, after
   each render and on resize), so one SVG unit is one CSS pixel and its tick labels stay at --fs-xs (.chart.fit text) at any
   width instead of scaling with the box. Until then, or with no layout to measure (a hidden panel, a test without a
   browser), it is drawn at the 600-unit default and scaled like every other chart. When the gameweek labels would be
   closer than about one and a half label widths (phones; the last label ends at its point, so it needs the room), every second (or third) one is shown, always keeping the latest. */
const FIT_CHARTS = [];
function lineChart(series, labels, opts = {}) {
  const fit = opts.fit ? FIT_CHARTS.push([series, labels, opts]) - 1 : null;
  return drawChart(series, labels, opts, 600, fit);
}
function drawChart(series, labels, { h = 200, yfmt = x => x, title = "" } = {}, W = 600, fit = null) {
  const pad = { l: 40, r: 12, t: 12, b: 26 };
  const all = series.flatMap(s => s.vals.filter(v => v != null));
  const mx = Math.max(1, ...all), mn = Math.min(0, ...all);
  const nice = mx <= 2 ? 0.5 : mx <= 5 ? 1 : mx <= 12 ? 2 : 5;
  const top = Math.ceil(mx / nice) * nice;
  const x = i => pad.l + (labels.length === 1 ? 0 : i / (labels.length - 1)) * (W - pad.l - pad.r);
  const y = v => pad.t + (1 - (v - mn) / (top - mn)) * (h - pad.t - pad.b);
  const ticks = []; for (let v = 0; v <= top + 1e-9; v += nice) ticks.push(v);
  const gap = labels.length > 1 ? (W - pad.l - pad.r) / (labels.length - 1) : W, every = fit == null ? 1 : Math.max(1, Math.ceil(46 / gap));
  const last = labels.length - 1;
  // the last label ends at its point (text-anchor end) so it isn't cut off by the right edge
  const xlab = (l, i) => (last - i) % every ? "" : `<text x="${x(i)}" y="${h - 8}" text-anchor="${i === last && last > 0 ? "end" : "middle"}">${l}</text>`;
  return `<svg class="chart${fit == null ? "" : " fit"}" viewBox="0 0 ${W} ${h}"${fit == null ? "" : ` data-fit="${fit}" data-w="${W}"`} role="img" aria-label="${esc(title || `Line chart across ${labels.length} gameweeks`)}">
    ${ticks.map(v => `<line class="grid" x1="${pad.l}" x2="${W - pad.r}" y1="${y(v)}" y2="${y(v)}"/><text x="${pad.l - 6}" y="${y(v) + 4}" text-anchor="end">${yfmt(v)}</text>`).join("")}
    ${labels.map(xlab).join("")}
    ${series.map(s => `<polyline class="${s.cls}" fill="none" stroke-width="2.5" stroke-linejoin="round" ${s.dash ? 'stroke-dasharray="5 4"' : ""} points="${s.vals.map((v, i) => v == null ? "" : `${x(i)},${y(v)}`).join(" ")}"/>${s.vals.map((v, i) => v == null ? "" : `<circle cx="${x(i)}" cy="${y(v)}" r="3" class="${s.cls}" fill="var(--surface)" stroke-width="2"/>`).join("")}`).join("")}
  </svg>`;
}
function fitCharts() {
  document.querySelectorAll("svg.chart[data-fit]").forEach(svg => {
    const a = FIT_CHARTS[svg.dataset.fit], w = Math.round(svg.getBoundingClientRect().width);
    if (!a || w < 120 || w === +svg.dataset.w) return;
    svg.outerHTML = drawChart(a[0], a[1], a[2], w, +svg.dataset.fit);
  });
}
const STATS_TABS = [["form", "Form"], ["ga", "Goals & assists"], ["leaders", "Points leaders"], ["shots", "Shots"], ["sp", "Set pieces"], ["defence", "Defence"], ["bonus", "Bonus"], ["value", "Value"], ["prices", "Prices"], ["teams", "Teams"]];
function vStats() {
  const tab = STATS_TABS.some(t => t[0] === S.stab) ? S.stab : "form";
  const nav = `<div class="stats-nav"><select class="sel st-mob-sel" data-stab-sel aria-label="Stats section">${STATS_TABS.map(([k, l]) => `<option value="${k}" ${tab === k ? "selected" : ""}>${l}</option>`).join("")}</select><div class="seg ptabs" role="group" aria-label="Stats sections">${STATS_TABS.map(([k, l]) => `<button data-stab="${k}" aria-pressed="${tab === k}">${l}</button>`).join("")}</div>
    <button class="btn ghost sm" data-statlabels="${tab}" aria-haspopup="dialog">What the labels mean</button></div>`;
  const body = { form: formHTML, ga: gaHTML, leaders: leadersHTML, shots: shotsHTML, sp: () => spThreatHTML() + setPiecesHTML(), defence: dcHTML,
    bonus: bonusHTML, value: valueHTML, prices: pricesHTML, teams: teamsHTML }[tab]();
  return `<header class="page-title"><h1>Stats</h1><p>The numbers behind each player's points.</p></header>${nav}${body}`;
}

/* ---------- Form ---------- */
function formHTML() {
  const rows = statPool("st").filter(p => p.mins4 >= 180), trend = p => p.xgi90_4 - p.xgi90;
  const form = statPanel({ title: "Form by underlying numbers", n: rows.length, limit: 25, tools: [posSeg("stPos", ["ALL", "DEF", "MID", "FWD"]), priceSel("stMax")],
    note: "Last 4 gameweeks, 180+ minutes. Rising xGI/90 is the best early sign of form.",
    body: statTable({ key: "stSort", rows, limit: 25, cols: [
      { id: "mins4", label: "Mins L4", by: p => p.mins4 },
      { id: "xgi90_4", label: "xGI/90 L4", by: p => p.xgi90_4, v: p => p.xgi90_4.toFixed(2) },
      { id: "xgi90_6", label: "xGI/90 L6", by: p => p.xgi90_6, v: p => p.xgi90_6.toFixed(2) },
      { id: "xgi90", label: "xGI/90 model", by: p => p.xgi90, v: p => p.xgi90.toFixed(2) },
      { id: "delta", label: "Trend", tip: "xGI/90 L4 minus the model's long-run rate", by: trend, cls: p => (trend(p) > 0.05 ? "up" : trend(p) < -0.05 ? "down" : ""),
        v: p => `${trend(p) > 0 ? "▲" : trend(p) < 0 ? "▼" : ""} ${Math.abs(trend(p)).toFixed(2)}` },
      { id: "pts4", label: "Points L4", by: p => p.pts4 },
      { id: "dc_rate", label: "DC chance", by: p => p.dc_rate, v: p => `${Math.round(p.dc_rate * 100)}%` }] }) });
  // goals against xG, this season
  const att = D.players.filter(p => (p.pos === "MID" || p.pos === "FWD") && p.xg >= 1.2);
  const ou = (title, note, list, cls) => statPanel({ title, note, body: statTable({ rows: list, cols: [
    { label: "Goals", v: p => p.goals }, { label: "xG", v: p => p.xg.toFixed(1) }, { label: "vs xG", v: p => `<b>${sgn(p.g_xg)}</b>`, cls: () => cls }] }) });
  const cps = S.cmp.map(i => P[i]).filter(Boolean).slice(0, 4), cls = ["s1", "s2", "s3", "s4"];
  const gwl = Array.from({ length: D.meta.cur_gw }, (_, i) => "GW" + (i + 1));
  const add = `<input type="search" id="chartq" list="plist" placeholder="Add a player to the chart" aria-label="Add a player to the chart"><datalist id="plist">${D.players.slice(0, 350).map(p => `<option value="${esc(p.name)} (${T[p.team].short})">`).join("")}</datalist>`;
  const charts = `<div class="panel stt-panel"><div class="bar"><h2>Player charts</h2><span class="muted">${cps.length} of 4 picked</span></div>
      <div class="filters pl-tools stt-chart-add">${add}${cps.map(p => `<button class="btn" data-uncmp="${p.id}" aria-label="Remove ${esc(p.name)} from the chart">✕ ${esc(p.name)}</button>`).join("")}</div>
      ${cps.length ? `<div class="legend">${cps.map((p, i) => `<span><i class="${cls[i]}"></i>${esc(p.name)}</span>`).join("")}</div>
      <span class="lbl">Points per gameweek</span>${lineChart(cps.map((p, i) => ({ cls: cls[i], vals: p.s_pts })), gwl, { h: 180, fit: true, title: "Points per gameweek" })}
      <span class="lbl">Expected goal involvement (xGI) per gameweek</span>${lineChart(cps.map((p, i) => ({ cls: cls[i], vals: p.s_xgi })), gwl, { h: 180, fit: true, title: "Expected goal involvement per gameweek", yfmt: v => v.toFixed(1) })}`
    : '<p class="note">Points and xGI week by week for up to 4 players. Search above, or tick players on the Players page.</p>'}</div>`;
  return `${form}
  <div class="statgrid">
    ${ou("Running hot", "MID and FWD, 1.2+ xG this season. Scoring above their xG, which rarely lasts.", att.slice().sort((a, b) => b.g_xg - a.g_xg).slice(0, 8), "warn-t")}
    ${ou("Due a goal", "MID and FWD, 1.2+ xG this season. Getting the chances but not the goals yet.", att.slice().sort((a, b) => a.g_xg - b.g_xg).slice(0, 8), "up")}
  </div>
  ${charts}`;
}

/* ---------- Teams ---------- */
function teamsHTML() {
  const tt = T[S.trendTeam], tr = tt.trend.filter(x => !x.live);   // FL-378: without a match still being played (see teamGames, views/team.js)
  const chart = lineChart([{ cls: "s1", vals: tr.map(x => x.xgf) }, { cls: "s4", vals: tr.map(x => x.xga) }], tr.map(x => (x.home ? T[x.opp].short : T[x.opp].short.toLowerCase())), { title: `${tt.name}: xG for and against in each match`, fit: true });
  const teamOpts = Object.values(T).sort((a, b) => a.name.localeCompare(b.name)).map(t => `<option value="${t.id}" ${String(S.trendTeam) === String(t.id) ? "selected" : ""}>${t.name}</option>`).join("");
  const nGw = Math.min(6, GWS.length), pc = v => `${Math.round(v)}%`;
  const strength = Object.values(T).map(t => ({ t, s: teamStrength(t), nx: GWS.slice(0, 6).flatMap(g => (t.fx[g] || []).map(x => wdl(x.xgf, x.xga).w)) })).sort((a, b) => b.s.pts - a.s.pts);
  return `<div class="panel stt-panel"><div class="bar"><h2>Team trend</h2><span class="muted">xG in each match this season</span></div>
      <div class="filters pl-tools"><select id="trendTeam" aria-label="Team">${teamOpts}</select>
        <div class="legend"><span><i class="s1"></i>xG for</span><span><i class="s4"></i>xG against</span></div></div>
      ${chart}
      <details class="stt-more"><summary>Match scores</summary><p class="note">${tr.map(x => `${oppTxt(x)} ${x.gf}–${x.ga}`).join(" · ")}</p></details></div>
    <div class="stt-pair">
      ${statPanel({ title: "Team strength", note: "From the model, allowing for the opponents each team has faced. Attack and Defence: 100% is the league average.",
        body: `<div class="tablebox stt-teams"><table><thead><tr><th class="sticky-col">Team</th><th class="n">Strength</th><th class="n">Win vs avg</th><th class="n">Attack</th><th class="n">Defence</th><th class="n">Win %, next ${nGw}</th></tr></thead><tbody>${strength.map(({ t, s: st, nx }) => `<tr><td class="sticky-col"><button data-team="${t.id}" class="pname linkish">${t.name}</button></td><td class="n"><span class="minibar" style="width:${st.pts * 0.5}px"></span> <b>${pc(st.pts)}</b></td><td class="n">${pc(st.win)}</td><td class="n">${pc(st.att)}</td><td class="n">${pc(st.def)}</td><td class="n">${nx.length ? pc(100 * nx.reduce((a, b) => a + b, 0) / nx.length) : "–"}</td></tr>`).join("")}</tbody></table></div>` })}
      ${teamSPHTML()}
    </div>`;
}
// Where the Understat numbers stand, for the notes on the tabs that use them. understat.py keeps its last good file
// when Understat is down, so the note always says how many finished matches are covered and when it last updated,
// and turns into a warning when it's behind by more than 36 hours (the same test as validate.py).
// Missing: no Understat meta -> "unavailable"; data.json from before finished_fixtures existed -> match count only.
function understatNote() {
  const U = D.meta.understat, fin = D.meta.finished_fixtures;
  const src = U?.source === "pitchapi" ? "PitchAPI" : "Understat";
  if (!U || U.matches == null) return `${src} data is unavailable.`;
  const when = U.built ? new Date(U.built).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "Europe/London" }) : null;
  const ageH = U.built ? (new Date(D.meta.built) - new Date(U.built)) / 36e5 : Infinity;
  // FPL marks a match finished only once its bonus is confirmed, so the shot data can be ahead of that count: then "of"
  // would read "167 of 160", so only the matches covered are given
  const cover = fin == null || U.matches > fin ? `${U.matches} matches` : `${U.matches} of ${fin} finished matches`;
  if (fin != null && U.matches < fin && !(ageH <= 36))
    return `<b class="warn-t">${src} hasn't updated since ${when || "an unknown date"}: ${cover}, so the most recent games are missing.</b>`;
  return `Data from ${src} (${cover}${when ? `, last updated ${when}` : ""}).`;
}
function spThreatHTML() {
  const rows = statPool("sp").filter(p => p.us && p.mins >= 270);
  const takes = p => [p.sp?.pen === 1 ? "Pens" : "", p.sp?.cor === 1 ? "Corners" : "", p.sp?.fk === 1 ? "FKs" : ""].filter(Boolean).join(", ");
  return statPanel({ title: "Set-piece threat", n: rows.length, limit: 20, tools: [posSeg("spPos", ["ALL", "DEF", "MID", "FWD"]), priceSel("spMax")],
    note: `xG from corners and free kicks, without penalties. Defenders who threaten here often cost little. ${understatNote()}`,
    body: statTable({ key: "spSort", rows, limit: 20, cols: [
      { id: "sp_xg90", label: "Set-piece xG/90", by: p => p.us.sp_xg90, v: p => p.us.sp_xg90.toFixed(2) },
      { id: "sp_shots", label: "Set-piece shots", by: p => p.us.sp_shots },
      { id: "sp_headers", label: "Set-piece headers", by: p => p.us.sp_headers },
      { id: "op_xg90", label: "Open-play xG/90", by: p => p.us.op_xg90, v: p => p.us.op_xg90.toFixed(2) },
      { id: "pen_xg", label: "Penalty xG", by: p => p.us.pen_xg, v: p => p.us.pen_xg.toFixed(1) },
      { label: "Takes", left: true, v: p => takes(p) || '<span class="muted">–</span>' }] }) });
}
function teamSPHTML() {
  const rows = Object.values(T).filter(t => t.sp).sort((a, b) => b.sp.for - a.sp.for);
  if (!rows.length) return "";
  return statPanel({ title: "Set pieces by team", note: "xG per game. A team that concedes a lot from set pieces suits defenders who threaten from them.",
    body: `<div class="tablebox stt-teams"><table><thead><tr><th class="sticky-col">Team</th><th class="n">Set-piece for</th><th class="n">Set-piece against</th><th class="n">Open-play for</th><th class="n">Open-play against</th></tr></thead>
    <tbody>${rows.map(t => `<tr><td class="sticky-col"><button data-team="${t.id}" class="pname linkish">${t.name}</button></td><td class="n"><span class="minibar" style="width:${t.sp.for * 60}px"></span> <b>${t.sp.for.toFixed(2)}</b></td><td class="n"><span class="minibar neg" style="width:${t.sp.against * 60}px"></span> ${t.sp.against.toFixed(2)}</td><td class="n">${t.sp.op_for.toFixed(2)}</td><td class="n">${t.sp.op_against.toFixed(2)}</td></tr>`).join("")}</tbody></table></div>` });
}
// dcHTML (Defence tab) lives in stats-more.js with the other sortable tables
const regular = p => p.ok !== false && p.nailed >= 70 && p.status === "a";   // starts most weeks and isn't flagged
function valueHTML() {
  const g0 = GWS[0];
  // the same price limits as the "Budget starters" preset on Players (BUDGET_CAP, players.js)
  const blocks = ["GKP", "DEF", "MID", "FWD"].map(pos => {
    const list = D.players.filter(p => p.pos === pos && p.price <= BUDGET_CAP[pos] && regular(p)).sort((a, b) => fcTot(b).sum - fcTot(a).sum).slice(0, 5);
    return `<div><h3>${pos} up to £${BUDGET_CAP[pos].toFixed(1)}m</h3>${statTable({ rows: list, empty: "No regular starters at this price.", cols: [
      { label: "Nailed", v: nailedPill }, xpCol(true), { label: "Next 4 fixtures", left: true, v: p => `<span class="fx sgfx">${fxChips(p, g0, 4)}</span>` }] })}${list.length && list.length < 5 ? `<p class="note">Only ${list.length} regular starter${list.length === 1 ? "" : "s"} at this price.</p>` : ""}</div>`;
  }).join("");
  return statPanel({ title: "Budget starters", tools: [periodSeg()], note: `The best cheap players who start most weeks (Nailed 70+), by xP ${fcLabel()}. Filling these spots well frees money for the stars.`,
    body: `<div class="stt-quad">${blocks}</div>` }) + rotationHTML() + oopHTML();
}
function shotsHTML() {
  const rows = statPool("st").filter(p => p.us && p.mins >= 270), d1 = k => p => p.us[k].toFixed(1), d2 = k => p => p.us[k].toFixed(2), by = k => p => p.us[k] || 0;
  return statPanel({ title: "Shots and big chances", n: rows.length, limit: 25, tools: [posSeg("stPos", ["ALL", "DEF", "MID", "FWD"]), priceSel("stMax")],
    note: `Who gets into scoring positions, often before the goals come. L4 = since GW${D.meta.understat?.last4_from_gw ?? "–"}. ${understatNote()}`,
    body: statTable({ key: "shSort", rows, limit: 25, cols: [
      { id: "shots90", label: "Shots/90", by: by("shots90"), v: d1("shots90") },
      { id: "sib90", label: "In box/90", by: by("sib90"), v: d1("sib90") },
      { id: "sib90_4", label: "In box/90 L4", by: by("sib90_4"), v: d1("sib90_4") },
      { id: "bc90", label: "Big chances/90", by: by("bc90"), v: d2("bc90") },
      { id: "bc_4", label: "Big chances L4", by: by("bc_4"), v: p => p.us.bc_4 },
      { id: "bc_scored", label: "Big chances scored", by: by("bc_scored"), v: p => `${p.us.bc_scored}/${p.us.bc}` },
      { id: "cc90", label: "Created/90", by: by("cc90"), v: d1("cc90") },
      { id: "bcc90", label: "Big created/90", by: by("bcc90"), v: d2("bcc90") }] }) });
}
function bonusHTML() {
  const rows = statPool("bo").filter(p => p.mins4 >= 180);
  return statPanel({ title: "Bonus point form", n: rows.length, limit: 25, tools: [posSeg("boPos", ["ALL", "GKP", "DEF", "MID", "FWD"]), priceSel("boMax")],
    note: "The top 3 BPS scores in each match earn 3, 2 and 1 bonus points. Players with 180+ minutes in the last 4 gameweeks.",
    body: statTable({ key: "boSort", rows, limit: 25, cols: [
      { id: "bps90", label: "BPS/90 L4", by: p => p.bf4.bps90, v: p => p.bf4.bps90.toFixed(1) },
      { id: "top3", label: "Top 3 in match L6", by: p => p.bf6.top3 / Math.max(1, p.bf6.apps), v: p => `${p.bf6.top3} of ${p.bf6.apps}` },
      { id: "bonus6", label: "Bonus L6", by: p => p.bf6.bonus },
      { id: "season", label: "BPS this season", by: p => p.bps_season }] }) });
}
function setPiecesHTML() {
  const SP = D.setpieces; if (!SP) return "";
  const nm = id => id && P[id] ? `<button data-p="${id}" class="linkish${MINE.has(id) ? " pname" : ""}">${esc(P[id].name)}</button><span class="muted">${yoursTxt(id)}</span> ${flagPill(P[id])}` : '<span class="muted">–</span>';
  const second = id => id && P[id] ? `<span class="muted">${esc(P[id].name)}</span>` : "";
  const rows = Object.values(T).sort((a, b) => a.name.localeCompare(b.name)).map(t => { const r = SP.now[t.id] || {}; return `<tr><td class="sticky-col"><b>${t.name}</b></td>${["pen", "cor", "fk"].map(k => `<td>${nm((r[k] || [])[0])}<br>${second((r[k] || [])[1])}</td>`).join("")}</tr>`; }).join("");
  const label = { pen: "penalties", cor: "corners", fk: "direct free kicks" };
  const ch = (SP.changes || []).slice(0, 8);
  // FL-069: the change log (history/setpieces.json) couldn't be used this build; say so rather than imply no changes
  const logNote = SP.status === "seed_failed" ? "Change history unavailable this update: it will be restored on a later one."
    : SP.status === "unreadable" ? "Change history couldn't be read this update: the list below may be out of date." : "";
  // the latest change in view, the rest behind "Earlier changes"
  const chg = c => `<li class="info"><span>${styDate(c.date)}: ${T[c.team]?.name} ${label[c.type]} now ${c.new && P[c.new] ? esc(P[c.new].name) : "unknown"}${c.old && P[c.old] ? ` (was ${esc(P[c.old].name)})` : ""}.</span></li>`;
  return `<div class="panel stt-panel"><div class="bar"><h2>Set-piece takers</h2></div><p class="note stt-note">First choice on top, back-up underneath, from FPL's own data. Penalty takers already get a small boost in the projections.</p>${logNote ? `<ul class="alerts stt-log"><li class="warn"><span>${logNote}</span></li></ul>` : ""}
    ${ch.length ? `<ul class="alerts stt-log">${chg(ch[0])}</ul>${ch.length > 1 ? `<details class="stt-more"><summary>Earlier changes (${ch.length - 1})</summary><ul class="alerts stt-log">${ch.slice(1).map(chg).join("")}</ul></details>` : ""}` : `<p class="note stt-note">Changes to first-choice takers will be listed here as FPL updates them.</p>`}
    <div class="tablebox"><table><thead><tr><th class="sticky-col">Team</th><th>Penalties</th><th>Corners</th><th>Free kicks</th></tr></thead><tbody>${rows}</tbody></table></div></div>`;
}

/* ---------- prices: tonight's likely changes and how reliable FPL's projection has been ---------- */
// our record for this projection band, once there's enough of it; otherwise null
function priceRecord(pr) {
  const B = D.prices?.bands; if (!B || pr == null) return null;
  const dir = pr >= 0 ? "rise" : "fall", a = Math.abs(pr);
  const b = B.filter(x => x.dir === dir).find(x => a >= x.lo); if (!b || b.n < 15) return null;
  return { pct: Math.round(100 * b.hit / b.n), n: b.n, band: b.band };
}
function pricesHTML() {
  const PR = D.prices, g0 = PG[0];
  // time of the next update, the same text as Players and Deadlines (plan.js priceUpdateTxt); left out if FPL lists none
  const whenTxt = priceUpdateTxt(nextPriceUpdate()), when = whenTxt ? ` (${whenTxt})` : "";
  const pr = p => p.price_proj?.[0];
  const recNote = v => { const r = priceRecord(v); return r ? `: ${r.pct}% of players this close changed price that night (${r.n} cases)` : ""; };
  const chance = p => { const r = priceRecord(pr(p)); return r ? `<b>${r.pct}%</b> <span class="muted">(${r.n})</span>` : '<span class="muted">–</span>'; };
  const tbl = list => statTable({ rows: list, empty: "None close.", cols: [
    { label: "FPL projection", left: true, v: priceCell }, { label: "Our record", v: chance }, { label: "Net transfers", v: p => rankFmt(p.tin - p.tout) }] });
  const risers = D.players.filter(p => priceRising(pr(p))).sort((a, b) => pr(b) - pr(a)).slice(0, 12);
  const fallers = D.players.filter(p => priceFalling(pr(p))).sort((a, b) => pr(a) - pr(b)).slice(0, 12);
  // what matters to you: players you own that may fall, players you plan to buy that may rise
  const buys = (SB?.moves || []).filter(m => m.gw === g0).map(m => P[m.in]).filter(Boolean);
  const alerts = [
    ...buys.filter(p => priceRising(pr(p))).map(p => priceTonight(pr(p))
      ? ["warn", `<b>${esc(p.name)}</b> is in your plan and is projected to rise at the next update${when}. Making the transfer before then saves £0.1m.`]
      : ["info", `<b>${esc(p.name)}</b> is in your plan and is ${priceMove(pr(p))}${recNote(pr(p))}.`]),
    // only when the fall would cut your selling price (FPL's half-profit rule often absorbs a £0.1m drop)
    ...D.squad.map(s => P[s.id]).filter(p => p && priceFalling(pr(p)) && fallCostsYou(p.id)).map(p => priceTonight(pr(p))
      ? ["bad", `<b>${esc(p.name)}</b> is projected to fall at the next update${when}, which would cut your selling price to ${money(sellPrice(p.id) - 0.1)}. If you're selling him anyway, sell before then.`]
      : ["info", `<b>${esc(p.name)}</b> is ${priceMove(pr(p))}${recNote(pr(p))}.`]),
  ];
  const last = PR?.last;
  const lastHTML = last && last.rows.length ? `<ul class="alerts stt-last">${last.rows.slice().sort((a, b) => b[2] - a[2]).slice(0, 16).map(([id, p0, ch]) => `<li class="${ch > 0 ? "good" : "bad"}"><span><b>${esc(P[id]?.name || id)}</b> ${ch > 0 ? "▲" : "▼"} £${(Math.abs(ch) / 10).toFixed(1)}m <span class="muted">· FPL had ${rankFmt(Math.round(p0))}%${Math.abs(p0) < 50 ? " (a surprise)" : ""}</span></span></li>`).join("")}</ul>`
    : `<p class="muted">${PR?.nights ? "No price changes at the last update." : "The first night of tracking finishes after the next update."}</p>`;
  const B = PR?.bands || [];
  const lab = ["50–75%", "75–90%", "90–100%", "100%+"], cell = x => x && x.n ? `<b>${Math.round(100 * x.hit / x.n)}%</b> <span class="muted">(${x.hit}/${x.n})</span>` : '<span class="muted">–</span>';
  const rec = [["rise", "Rose"], ["fall", "Fell"]].map(([dir, l]) => `<tr><td class="sticky-col">${l}</td>${lab.map(b => `<td class="n">${cell(B.find(x => x.dir === dir && x.band === b))}</td>`).join("")}</tr>`).join("");
  const missed = PR?.changes ? (PR.unpredicted ? ` ${PR.unpredicted} of ${PR.changes} changes weren't projected above 50%.` : ` All ${PR.changes} changes had been projected above 50%.`) : "";
  return `${alerts.length ? `<div class="panel stt-panel"><div class="bar"><h2>Before the next price update</h2></div><ul class="alerts">${alerts.map(([c, t]) => `<li class="${c}"><span>${t}</span></li>`).join("")}</ul></div>` : ""}
  <div class="stt-pair">
    ${statPanel({ title: "Closest to a rise", note: `FPL's projection for the next update${when}. 100% means the threshold is reached.`, body: tbl(risers) })}
    ${statPanel({ title: "Closest to a fall", note: "The same projection, for falls. Below 100%, a change tonight is unlikely.", body: tbl(fallers) })}
  </div>
  <div class="panel stt-panel"><div class="bar"><h2>Last update</h2></div>${lastHTML}</div>
  ${statPanel({ title: "Track record", note: `How often a player this close to a change really changed price that night, over the last ${PR?.nights || 0} night${PR?.nights === 1 ? "" : "s"}.${missed}`,
    body: `<div class="tablebox"><table><thead><tr><th class="sticky-col">FPL projection</th>${lab.map(b => `<th class="n">${b}</th>`).join("")}</tr></thead><tbody>${rec}</tbody></table></div>` })}`;
}

/* ---------- what the labels mean: each Stats section, Players and the xP table ---------- */
const STAT_LABELS = {
  general: ["On every table", [
    ["L4 / L6", "Over the last 4 or 6 gameweeks. Recent form reacts faster to a change of role or team than whole-season numbers."],
    ["/90", "Per 90 minutes, so players who play less can be compared fairly with regulars."],
    ["£m", "Current FPL price."],
    ["Yellow edge, Yours", "A player in your squad."],
    ["Bold column", "The one the table is sorted by. Tap another heading to change it."],
    ["xG / xA / xGI", "Expected goals, expected assists, and the two added together (expected goal involvement): how good his chances were, whether or not they went in."],
    ["xP", "Projected FPL points from the model (minutes, goals, assists, clean sheets, bonus). A flagged player's already includes his chance of playing."],
    ["xP next N", "xP over the forecast period picked above the table. The same period is used on Players, Stats and the xP table. Blank gameweeks count 0; * means some gameweeks have no projection yet and are left out."],
  ]],
  players: ["Players", [
    ["Form, Pts", "FPL's own form figure (points a match over the last 30 days) and points this season."],
    ["Own %", "Share of FPL managers who own him."],
    ["Top 10k", "Share of a sample of top-10,000 teams that own him."],
    ["Nailed", "How sure he is to start and play most of the game, from 0 to 100. 85+ is nailed on; under 60 is a rotation risk."],
    ["xMins", "Expected minutes next gameweek."],
    ["xP squares", "One per gameweek in the period, shaded by that gameweek's xP."],
    ["Price %", "Progress towards a £0.1m rise or fall at FPL's next update. 100% means the threshold is reached."],
    ["Tags", "Set pieces he takes, a ban he's close to, a recent change of role and so on. Hover or open the player for all of them."],
  ]],
  xptable: ["xP table", [
    ["GW columns", "The fixture, coloured by FPL's difficulty (capitals = home), and his xP for it. DGW: two matches, added together."],
    ["Shading", "Stronger colour is higher, compared across the players on screen."],
    ["Hatched columns", "Outside the forecast period, so not in the total."],
    ["xP/£m", "xP over the period for each £1m of his price."],
    ["Italic xP", "Assumed: FPL gives no return date or chance, so it rests on our defaults."],
    ["Live column", "While a gameweek is on: what was projected before its deadline, and his points so far."],
    ["Star", "Adds him to your watchlist, or takes him off."],
  ]],
  form: ["Form", [
    ["Mins L4", "Minutes played over the last 4 gameweeks (360 is every minute)."],
    ["xGI/90 L4 and L6", "Expected goal involvement per 90 over the last 4 and 6 gameweeks."],
    ["xGI/90 model", "The model's long-run xGI per 90 for him, blending this season with last season. This is what his projections are based on."],
    ["Trend", "xGI/90 over the last 4 minus the model figure. ▲ means he's getting better chances than usual, often a sign he's coming into form before the points arrive."],
    ["Points L4", "FPL points over the last 4 gameweeks."],
    ["DC chance", "The model's chance he reaches the defensive contribution target (worth 2 points) in a game."],
    ["Running hot / Due a goal", "Goals compared with xG this season. vs xG = goals minus xG. Big positive gaps usually shrink, and big negative ones usually close."],
  ]],
  ga: ["Goals & assists", [
    ["Season / Last 6 GWs", "Season uses FPL's totals, which include matches being played now. Last 6 counts finished matches only."],
    ["G+A", "Goals and assists added together."],
    ["xG, xA, xGI", "FPL's own expected goals and assists (from Opta): what his chances and passes were worth, whether or not they went in."],
    ["Bar and tick", "The bar is what he actually got; the tick is what it was expected to be. A bar far past its tick is finishing hot."],
    ["vs xGI", "Goals plus assists minus xGI. Amber: well above his chances, which rarely lasts. Green: well below them, so more may be due."],
    ["G+A/90", "Goals plus assists per 90 minutes, for players with enough minutes in the window (270 for the season, 180 for the last 6)."],
  ]],
  leaders: ["Points leaders", [
    ["Top 10", "The ten best for whichever column you tap: points by default, or goals, assists, bonus and so on."],
    ["Starts", "Matches he started this season, from FPL."],
    ["Own %", "Share of FPL managers who own him."],
    ["Points, Goals, Assists, G+A, Bonus", "Season totals from FPL, including matches being played now."],
    ["10+ hauls", "Gameweeks where he scored 10 or more points. A gameweek in progress counts finished matches only."],
    ["Bars", "Longer = higher, compared within the ten players shown, column by column."],
  ]],
  shots: ["Shots", [
    ["Shots/90", "All shots per 90, including long-range efforts."],
    ["In box/90 (and L4)", "Shots from inside the penalty area per 90, where most goals come from. More reliable than total shots."],
    ["Big chances/90 and L4", "Big chances: shots worth 0.3 xG or more, such as one-on-ones or close-range headers. Per 90, and the count over the last 4 gameweeks."],
    ["Big chances scored", "Big chances scored out of big chances taken."],
    ["Created/90", "Shots he set up with a pass (key passes) per 90."],
    ["Big created/90", "Big chances he set up per 90."],
  ]],
  sp: ["Set pieces", [
    ["Set-piece xG/90", "Expected goals from corners and free kicks per 90 (penalties not included)."],
    ["Set-piece shots / headers", "Shots, and headed shots, from set pieces this season."],
    ["Open-play xG/90", "Expected goals from open play per 90."],
    ["Penalty xG", "Expected goals from penalties taken this season (about 0.76 each)."],
    ["Takes", "The set pieces FPL lists him as first choice for."],
    ["Set-piece for and against", "xG per game: how dangerous a team is from set pieces, and how much it concedes from them."],
    ["Penalties, Corners, Free kicks", "First-choice taker on top, back-up underneath, from FPL's own data."],
  ]],
  defence: ["Defence", [
    ["DC/90", "Defensive contributions per 90: clearances, blocks, interceptions and tackles, plus recoveries for midfielders and forwards. The target for 2 points in a match is 10 for defenders, 12 for others."],
    ["Hit rate", "How often he reached the target in games where he played 60+ minutes."],
    ["Chance next", "The model's chance he reaches it next game, allowing for small samples and how likely he is to start."],
    ["DC points", "Points FPL has given him for defensive contributions this season, including any in games under 60 minutes."],
    ["Mins", "Minutes played this season (finished matches)."],
    ["Last 6", "Games he hit the target out of his games in the last 6 gameweeks."],
    ["Nailed", "How sure he is to start, from 0 to 100. 85+ is nailed on; under 60 is a rotation risk."],
  ]],
  bonus: ["Bonus", [
    ["BPS/90 L4", "Bonus Point System score per 90 over the last 4 gameweeks. The top 3 BPS in each match get 3, 2 and 1 bonus points."],
    ["Top 3 in match L6", "Games in the last 6 where he finished in the top 3 for BPS in his match."],
    ["Bonus L6", "Bonus points over the last 6 gameweeks."],
    ["BPS this season", "Total BPS this season."],
  ]],
  value: ["Value", [
    ["Budget starters", "The best regular starters (Nailed 70+, no flag) at or under each price. The same limits as the Budget starters preset on Players."],
    ["Nailed", "How sure he is to start (85+ nailed on)."],
    ["Rotation planner", "Pick a position and a price limit. Each pair is two regular starters from different clubs: you start whichever has the better fixture each week."],
    ["xP rotating", "What the pair projects over the forecast period, with (+) the gain over just starting the better one every week."],
    ["GW columns", "Who you'd start that week and his projection."],
    ["A partner for your…", "For each of your own players at that position, the best player to rotate him with, and how much that adds."],
    ["Plays as", "Out of position tables: where the shot data records him playing (D, M, F). Two letters means both."],
    ["In box/90", "Shots from inside the penalty area per 90."],
  ]],
  prices: ["Prices", [
    ["FPL projection", "FPL's own estimate of how close a player is to a price change at the next update (around midnight UK). 100% means the threshold is reached; negative means a fall."],
    ["Our record", "How often players at that projection actually changed price, from our nightly log. Appears once there are 15+ cases."],
    ["Net transfers", "Transfers in minus out this gameweek, which is what moves prices."],
    ["Rose / Fell", "In the track record: the share of players at each projection level that actually rose or fell that night."],
  ]],
  teams: ["Teams", [
    ["Strength", "The share of available points (3 a game) a team would expect against an average side on a neutral ground. 50% is mid-table; 70%+ is title form."],
    ["Win vs avg", "Their chance of beating an average team."],
    ["Attack", "Goals they'd expect to score against average, versus the league average (120% = 20% more)."],
    ["Defence", "How few they'd expect to concede versus average (120% = concede about a sixth less)."],
    ["Win %, next N", "Average chance of winning their next fixtures, from the model."],
    ["Team trend", "xG for and against: expected goals created and conceded in each recent match."],
  ]],
};
function openStatLabels(tab) {
  const sec = ([t, rows]) => `<section><h3>${t}</h3><dl class="labels">${rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("")}</dl></section>`;
  $("#dlgBody").innerHTML = `<button class="x" aria-label="Close" id="dlgX">×</button>
    <h2>What the labels mean</h2>
    ${sec(STAT_LABELS[tab] || STAT_LABELS.form)}${sec(STAT_LABELS.general)}
    <p class="note">Tap any dotted-underlined word on the site for a quick explanation too.</p>`;
  const dlg = $("#dlg"); dlg.showModal(); $("#dlgX").onclick = () => dlg.close();
}

/* ---------- rotation planner: two players who share a slot, any position and budget ---------- */
const ROT_CAPS = { GKP: [4.5, 5.0, 5.5], DEF: [4.5, 5.0, 5.5, 6.0], MID: [5.5, 6.5, 7.5], FWD: [6.0, 7.0, 8.0] };
function rotationHTML() {
  const pos = ROT_CAPS[S.rotPos] ? S.rotPos : "GKP", caps = ROT_CAPS[pos], cap = caps.includes(S.rotCap) ? S.rotCap : caps[1];
  const gws = fcGws(), xf = id => xpFrom(id, gws[0], gws.length);
  const both = (a, b) => gws.reduce((t, g) => t + Math.max(xpg(a.id, g), xpg(b.id, g)), 0);
  const ps = D.players.filter(p => p.pos === pos && p.price <= cap && regular(p)).sort((a, b) => xf(b.id) - xf(a.id)).slice(0, 30);
  const pairs = [];
  for (let i = 0; i < ps.length; i++) for (let j = i + 1; j < ps.length; j++) {
    const a = ps[i], b = ps[j]; if (a.team === b.team) continue;
    pairs.push({ a, b, tot: both(a, b), cost: a.price + b.price, best1: Math.max(xf(a.id), xf(b.id)) });
  }
  pairs.sort((x, y) => y.tot - x.tot);
  // a partner for each of your own players at this position
  const mine = D.squad.map(s2 => P[s2.id]).filter(p => p && p.pos === pos);
  const partners = mine.map(m => { const c = ps.filter(p => p.team !== m.team && !MINE.has(p.id)).map(p => ({ p, tot: both(m, p) })).sort((x, y) => y.tot - x.tot)[0];
    return c ? { m, ...c, gain: c.tot - xf(m.id) } : null; }).filter(Boolean).sort((x, y) => y.gain - x.gain);
  const who = (r, g) => (xpg(r.a.id, g) >= xpg(r.b.id, g) ? r.a : r.b);
  const nm = p => `<button data-p="${p.id}" class="pname linkish">${esc(p.name)}</button> <span class="muted">${T[p.team].short}${yoursTxt(p.id)}</span>`;
  const tbl = list => list.length ? `<div class="tablebox"><table><thead><tr><th class="sticky-col">Pair</th><th class="n">£m</th><th class="n">xP rotating</th>${gws.map(g => `<th>GW${g}</th>`).join("")}</tr></thead><tbody>${list.map(r => `<tr class="${MINE.has(r.a.id) || MINE.has(r.b.id) ? "mine" : ""}"><td class="sticky-col"><span class="stt-two"><span>${nm(r.a)}</span><span>${nm(r.b)}</span></span></td><td class="n">${r.cost.toFixed(1)}</td><td class="n"><b>${f1(r.tot)}</b> <span class="muted">(+${f1(r.tot - r.best1)})</span></td>${gws.map(g => { const w = who(r, g); return `<td>${esc(w.name)} <span class="muted">${f1(xpg(w.id, g))}</span></td>`; }).join("")}</tr>`).join("")}</tbody></table></div>` : `<p class="muted">No regular starters at this price.</p>`;
  const what = { GKP: "keepers", DEF: "defenders", MID: "midfielders", FWD: "forwards" }[pos];
  return statPanel({ title: "Rotation planner", tools: [periodSeg(), `<div class="seg" role="group" aria-label="Position">${Object.keys(ROT_CAPS).map(k => `<button data-rotpos="${k}" aria-pressed="${pos === k}">${k}</button>`).join("")}</div>`,
      `<select id="rotCap" aria-label="Max price each">${caps.map(c => `<option value="${c}" ${cap === c ? "selected" : ""}>Up to £${c.toFixed(1)}m each</option>`).join("")}</select>`],
    note: "Two regular starters from different clubs share one slot: start whichever has the better fixture. (+) is the gain over starting the better one every week.",
    body: `${tbl(pairs.slice(0, 6))}
    ${partners.length ? `<h3>A partner for your ${what}</h3>
      <ul class="alerts">${partners.map(r => `<li class="${r.gain >= 1 ? "good" : ""}"><span><b>${esc(r.m.name)}</b> + <button data-p="${r.p.id}" class="linkish">${esc(r.p.name)}</button> <span class="muted">${T[r.p.team].short} · ${money(r.p.price)}</span> · rotating projects <b>${f1(r.tot)}</b>, <span class="${r.gain > 0 ? "up" : ""}">${sgn(r.gain)}</span> vs starting ${esc(r.m.name)} every week</span></li>`).join("")}</ul>` : ""}` });
}

/* ---------- out of position: FPL position vs where they actually play ---------- */
// p.upos is where the shot source records him playing ("D M S"). PitchAPI doesn't give it, so while it is the source every
// player's is empty: that is missing data, and the panel says so instead of listing nobody.
function oopHTML() {
  const play = u => (u || "").replace(/S/g, "").trim(), roles = u => play(u).split(" ").filter(Boolean).join("/");
  const known = D.players.some(p => play(p.upos));
  const xgi = [{ label: "xGI/90", v: p => `<b>${p.xgi90.toFixed(2)}</b>` }, { label: "xGI/90 L4", v: p => p.xgi90_4.toFixed(2) },
    { label: "In box/90", v: p => (p.us ? p.us.sib90.toFixed(1) : "–") }, { label: "Nailed", v: nailedPill }, xpCol()];
  const oop = (pos, re) => statTable({ rows: D.players.filter(p => p.pos === pos && re.test(play(p.upos)) && p.mins > 0).sort((a, b) => fcTot(b).sum - fcTot(a).sum).slice(0, 10),
    empty: "None this season so far.", cols: [{ label: "Plays as", left: true, v: p => roles(p.upos) }, ...xgi] });
  const ds = D.players.filter(p => p.pos === "DEF" && p.mins >= 270), avg = ds.reduce((a, p) => a + p.xgi90, 0) / Math.max(1, ds.length);
  const atk = ds.filter(p => p.nailed >= 60).sort((a, b) => b.xgi90 - a.xgi90).slice(0, 8);
  return statPanel({ title: "Most attacking defenders", note: `Defenders who start most weeks, by xGI/90. The average defender gets ${avg.toFixed(2)}.${known ? "" : " Players who play out of position can't be listed: the current shot data doesn't record where each player lined up."}`,
      body: statTable({ rows: atk, cols: xgi }) })
    + (known ? statPanel({ title: "Out of position", note: "Listed by FPL in one position but playing further forward. A defender in midfield keeps his 4 points for a clean sheet and 6 for a goal.",
      body: `<h3>Defenders who play further forward</h3>${oop("DEF", /[MF]/)}<h3>Midfielders who play up front</h3>${oop("MID", /F/)}` }) : "");
}
