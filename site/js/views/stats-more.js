// Stats: the panel, filters and table every section uses, then Goals & assists, Defence and Points leaders.
// Those three read per-player detail from data-extra.json (us, dcs, ga6, s_pts). When a player's detail is missing
// (the file didn't load, or he isn't in it) he is left out and the panel says how many were left out: never a 0.

/* ---------- shared by every Stats section (FL-384) ----------
   One panel: title and how many players are in it, then the filters in the same order as Players and the xP table
   (period, position, max price), a note of a line or two (the detail is under "What the labels mean"), then the table. */
// max-price filter: "" = no limit; worded as on Players and the xP table
const PRICE_CAPS = ["", 4.5, 5.0, 5.5, 6.0, 7.0, 8.0, 10.0];
function priceSel(key) {
  const v = S[key] ?? "";
  return `<select data-sset="${key}" aria-label="Max price">${PRICE_CAPS.map(c => `<option value="${c}" ${String(v) === String(c) ? "selected" : ""}>${c === "" ? "Max price" : `Up to £${c.toFixed(1)}m`}</option>`).join("")}</select>`;
}
// a row of choices kept in S[key]; the first is on until one is picked
function segCtl(key, label, opts) {
  return `<div class="seg" role="group" aria-label="${label}">${opts.map(([v, l]) => `<button data-posseg="${key}:${v}" aria-pressed="${(S[key] || opts[0][0]) === v}">${l}</button>`).join("")}</div>`;
}
const posSeg = (key, list) => segCtl(key, "Position", list.map(x => [x, x === "ALL" ? "All" : x]));
const periodSeg = () => `<div class="seg" role="group" aria-label="Forecast period">${fcButtons()}</div>`;
// the players a section's position and price filters leave: "st" reads S.stPos and S.stMax, and so on
const statPool = k => D.players.filter(p => ((S[k + "Pos"] || "ALL") === "ALL" || p.pos === S[k + "Pos"]) && (!S[k + "Max"] || p.price <= +S[k + "Max"]));
function statPanel({ title, n = null, limit = Infinity, tools = null, note = "", body }) {
  return `<div class="panel stt-panel"><div class="bar"><h2>${title}</h2>${n == null ? "" : `<span class="muted" aria-live="polite">${n} player${n === 1 ? "" : "s"}${n > limit ? `, top ${limit} shown` : ""}</span>`}</div>
    ${tools ? `<div class="filters pl-tools">${tools.join("")}</div>` : ""}${note ? `<p class="note stt-note">${note}</p>` : ""}${body}</div>`;
}
/* One player table: name, £m, then cols [{ id, label, tip, by, v, cls, left }]. A column with `by` sorts high to low when
   its heading is pressed; the one sorted by is kept in S[key] and its figures are the bold ones. No key: rows stay in the
   order given. A row is a player, or an object with the player in .p. */
function statTable({ key = "", cols, rows, limit = Infinity, rank = false, empty = "No players match these filters." }) {
  const on = key ? cols.find(c => c.by && c.id === S[key]) || cols.find(c => c.by) : null;
  const pl = r => r.p || r;
  const list = (on ? rows.slice().sort((a, b) => (on.by(b) ?? -Infinity) - (on.by(a) ?? -Infinity) || pl(b).pts - pl(a).pts) : rows).slice(0, limit);
  if (!list.length) return `<p class="muted">${empty}</p>`;
  const th = c => `<th class="${c.left ? "" : "n"}${c.by && key ? " sort" : ""}"${c.by && key ? ` data-ssort="${key}:${c.id}"` : ""}${c === on ? ' aria-sort="descending"' : ""}${c.tip ? ` title="${esc(c.tip)}"` : ""}>${c.label}${c === on ? " ↓" : ""}</th>`;
  const td = (c, r) => `<td class="${c.left ? "" : "n"}${c === on ? " on" : ""} ${c.cls ? c.cls(r) : ""}">${(c.v || c.by)(r)}</td>`;
  return `<div class="tablebox stt-table"><table><thead><tr><th class="sticky-col">Player</th><th class="n">£m</th>${cols.map(th).join("")}</tr></thead>
    <tbody>${list.map((r, i) => `<tr class="${MINE.has(pl(r).id) ? "mine" : ""}"><td class="sticky-col">${playerCell(pl(r), rank ? { before: `<span class="stt-rank">${i + 1}</span>`, shirt: true } : {})}</td><td class="n">${pl(r).price.toFixed(1)}</td>${cols.map(c => td(c, r)).join("")}</tr>`).join("")}</tbody></table></div>`;
}
// xP over the forecast period picked on Players or the xP table, so a player's number is the same on all three
const xpCol = (bold = false) => ({ id: "xp", label: `xP ${fcLabel()}`, by: p => fcTot(p).sum, v: p => fcTxt(p, bold) });

// Filter and sort choices are remembered on this device. A saved value that isn't one of the current options (an
// older build, a renamed column) is dropped, so the tab falls back to its normal default rather than a broken view.
const POS5 = ["ALL", "GKP", "DEF", "MID", "FWD"], POS4 = ["ALL", "DEF", "MID", "FWD"], CAPS = PRICE_CAPS.map(String);
const STATS_PREFS = {
  stPos: POS4, stMax: CAPS, stSort: ["xgi90_4", "mins4", "xgi90_6", "xgi90", "delta", "pts4", "dc_rate"],
  shSort: ["sib90_4", "shots90", "sib90", "bc90", "bc_4", "bc_scored", "cc90", "bcc90"],
  spPos: ["DEF", "ALL", "MID", "FWD"], spMax: CAPS, spSort: ["sp_xg90", "sp_shots", "sp_headers", "op_xg90", "pen_xg"],
  boPos: POS5, boMax: CAPS, boSort: ["bps90", "top3", "bonus6", "season"],
  gaWin: ["season", "l6"], gaPos: POS4, gaMetric: ["gi", "g", "a"], gaMax: CAPS,
  gaSort: ["gi", "mins", "g", "xg", "a", "xa", "xgi", "diff", "gi90"],
  dcPos: ["DEF", "MID", "FWD"], dcMax: CAPS, dcSort: ["next", "per90", "rate", "pts", "l6", "mins", "nailed", "xp"],
  ldPos: POS5, ldMax: CAPS, ldSort: ["pts", "starts", "mins", "own", "goals", "assists", "gi", "dd", "bonus"],
};
// the first value of each list is the default (no price limit, "" , for the caps)
{ const saved = store.get("fpl.statsf") || {};
  for (const [k, ok] of Object.entries(STATS_PREFS)) S[k] = saved[k] != null && ok.includes(String(saved[k])) ? String(saved[k]) : ok[0]; }
function saveStatsPrefs() {
  store.set("fpl.statsf", Object.fromEntries(Object.keys(STATS_PREFS).map(k => [k, S[k]])));
}
const leftOut = (n, what) => n ? `<p class="note">${n} player${n === 1 ? "" : "s"} left out: no ${what} in this build.</p>` : "";

/* ---------- Goals & assists ---------- */
// window: whole season (FPL totals, include live matches) or the last 6 gameweeks (ga6, finished matches only)
function gaRows() {
  const l6 = S.gaWin === "l6";
  const pool = statPool("ga").filter(p => p.pos !== "GKP");
  let missing = 0;
  const rows = pool.map(p => {
    if (l6 && !p.ga6) { missing++; return null; }
    const w = l6 ? p.ga6 : { g: p.goals, a: p.assists, xg: p.xg, xa: p.xa, mins: p.mins };
    return { p, ...w, gi: w.g + w.a, xgi: w.xg + w.xa };
  }).filter(Boolean);
  return { rows, missing };
}
function gaWindowText() {
  const cur = D.meta.cur_gw, from = Math.max(1, cur - 5);
  if (S.gaWin !== "l6") return "Season so far";
  return `GW${from}–${cur}${D.meta.cur_finished ? "" : ` (GW${cur}: finished matches only)`}`;
}
function gaBars(rows, metric) {
  const val = { gi: r => r.gi, g: r => r.g, a: r => r.a }[metric];
  const exp = { gi: r => r.xgi, g: r => r.xg, a: r => r.xa }[metric];
  const lab = { gi: ["G+A", "xGI"], g: ["Goals", "xG"], a: ["Assists", "xA"] }[metric];
  const top = rows.filter(r => val(r) > 0).sort((a, b) => val(b) - val(a) || exp(b) - exp(a)).slice(0, 12);
  if (!top.length) return `<p class="muted">Nobody has a ${lab[0].toLowerCase()} with these filters yet.</p>`;
  const mx = Math.max(...top.map(r => Math.max(val(r), exp(r))), 1);
  const pc = v => (100 * v / mx).toFixed(1) + "%";
  return `<div class="legend ga-legend"><span><i class="ga-key-act"></i>${lab[0]} (actual)</span><span><i class="ga-key-exp"></i>${lab[1]} (expected)</span></div>
    <ol class="gabars" aria-label="${lab[0]} leaders, actual against expected">${top.map(r => {
      const d = val(r) - exp(r);
      return `<li class="${MINE.has(r.p.id) ? "mine" : ""}" title="${esc(`${r.p.name}: ${val(r)} ${lab[0]}, ${exp(r).toFixed(1)} ${lab[1]} (${d >= 0 ? "+" : "−"}${Math.abs(d).toFixed(1)})`)}">
        <button data-p="${r.p.id}" class="ga-name linkish">${esc(r.p.name)} <span class="muted">${T[r.p.team].short}${yoursTxt(r.p.id)}</span></button>
        <span class="ga-track"><span class="ga-act" style="width:${pc(val(r))}"></span><span class="ga-exp" style="left:${pc(exp(r))}"></span></span>
        <span class="ga-val"><b>${val(r)}</b> <span class="muted">${exp(r).toFixed(1)}</span></span></li>`;
    }).join("")}</ol>`;
}
function gaHTML() {
  const { rows, missing } = gaRows(), l6 = S.gaWin === "l6", minM = l6 ? 180 : 270;
  const diff = r => r.gi - r.xgi, per90 = r => (r.mins >= minM ? r.gi / r.mins * 90 : -1), num = k => ({ id: k, by: r => r[k] }), dec = k => ({ id: k, by: r => r[k], v: r => r[k].toFixed(1) });
  return statPanel({ title: "Goals and assists",
    tools: [segCtl("gaWin", "Period", [["season", "Season"], ["l6", "Last 6 GWs"]]), posSeg("gaPos", ["ALL", "DEF", "MID", "FWD"]), priceSel("gaMax"),
      segCtl("gaMetric", "Show", [["gi", "G+A"], ["g", "Goals"], ["a", "Assists"]])],
    note: `${gaWindowText()}. The bar is what he got, the tick what his chances were worth. A bar well past its tick rarely lasts.`,
    body: gaBars(rows, S.gaMetric) + leftOut(missing, "last-6 data") })
  + statPanel({ title: "Goals and assists table", n: rows.length, limit: 25, note: `${gaWindowText()}. The filters above apply here too. G+A/90 needs ${minM}+ minutes.`,
    body: statTable({ key: "gaSort", rows, limit: 25, cols: [
      { ...num("mins"), label: "Mins", v: r => rankFmt(r.mins) }, { ...num("g"), label: "Goals" }, { ...dec("xg"), label: "xG" }, { ...num("a"), label: "Assists" }, { ...dec("xa"), label: "xA" },
      { ...num("gi"), label: "G+A" }, { ...dec("xgi"), label: "xGI" },
      { id: "diff", label: "vs xGI", tip: "Goals plus assists, minus xGI", by: diff, v: r => sgn(diff(r)), cls: r => (diff(r) > 1 ? "warn-t" : diff(r) < -1 ? "up" : "") },
      { id: "gi90", label: "G+A/90", by: per90, v: r => (r.mins >= minM ? per90(r).toFixed(2) : `<span class="muted" title="Fewer than ${minM} minutes">–</span>`) }] }) });
}

/* ---------- Defensive contributions (DefCon) ---------- */
function dcHTML() {
  // expected DC points next game: the model's (shrunk) chance of hitting the threshold x how nailed he is
  const next = p => p.dc_rate * Math.min(1, p.nailed / 100);
  const def = S.dcPos === "DEF", pool = statPool("dc"), missing = pool.filter(p => !p.dcs).length;
  const rows = pool.filter(p => p.dcs && p.dcs.apps >= 4), gone = '<span class="muted" title="Not in this build">–</span>';
  return statPanel({ title: "Defensive contributions", n: rows.length, limit: 25, tools: [periodSeg(), posSeg("dcPos", ["DEF", "MID", "FWD"]), priceSel("dcMax")],
    note: `2 points for ${def ? "10+ clearances, blocks, interceptions and tackles" : "12+ clearances, blocks, interceptions, tackles and recoveries"} in a match. Players with 4+ games of 60 minutes.`,
    body: statTable({ key: "dcSort", rows, limit: 25, empty: "No players with 4+ games of 60 minutes match these filters.", cols: [
      { id: "mins", label: "Mins", by: p => p.dcs.mins ?? p.mins, v: p => rankFmt(p.dcs.mins ?? p.mins) },
      { id: "per90", label: "DC/90", tip: `Needs ${def ? 10 : 12} in a match`, by: p => p.dcs.per90, v: p => p.dcs.per90.toFixed(1) },
      { id: "rate", label: "Hit rate", by: p => p.dcs.hits / p.dcs.apps, v: p => `${Math.round(100 * p.dcs.hits / p.dcs.apps)}% <span class="muted">(${p.dcs.hits}/${p.dcs.apps})</span>` },
      { id: "next", label: "Chance next", by: next, v: p => `${Math.round(100 * next(p))}%` },
      { id: "pts", label: "DC points", by: p => p.dcs.pts ?? null, v: p => p.dcs.pts ?? gone },
      { id: "l6", label: "Last 6", by: p => (p.dc6 ? p.dc6.hits / Math.max(1, p.dc6.apps) : null), v: p => (p.dc6 ? `${p.dc6.hits}/${p.dc6.apps}` : "–") },
      { id: "nailed", label: "Nailed", by: p => p.nailed, v: nailedPill }, xpCol()] }) + leftOut(missing, "defensive record") });
}

/* ---------- Points leaders: top 10 for any column ---------- */
// Season totals from FPL (they include matches being played now), apart from 10+ hauls, which count gameweeks of 10+
// points from s_pts (finished matches only, so a live gameweek can still add one). Starts comes from FPL's season
// figure; a build without it shows "–" in that column, never 0. A player with no s_pts shows "–" for hauls and
// sorts last on it.
// [key, header, value]
const LEAD_COLS = [
  ["pts", "Points", p => p.pts], ["goals", "Goals", p => p.goals], ["assists", "Assists", p => p.assists], ["gi", "G+A", p => p.goals + p.assists],
  ["bonus", "Bonus", p => p.bonus], ["dd", "10+ hauls", p => (Array.isArray(p.s_pts) ? p.s_pts.filter(v => v >= 10).length : null)],
  ["mins", "Mins", p => p.mins], ["starts", "Starts", p => p.starts ?? null], ["own", "Own %", p => p.own],
];
function leadersHTML() {
  const pool = statPool("ld"), val = (LEAD_COLS.find(c => c[0] === S.ldSort) || LEAD_COLS[0])[2];
  const rows = pool.slice().sort((a, b) => (val(b) ?? -1) - (val(a) ?? -1) || b.pts - a.pts || b.mins - a.mins).slice(0, 10);
  // the bar under each number: that column against its own best among the ten shown
  const cols = LEAD_COLS.map(([id, label, by]) => {
    const top = Math.max(0, ...rows.map(p => by(p) ?? 0));
    return { id, label, by, v: p => { const x = by(p);
      return x == null ? '<span class="muted" title="Not in this build">–</span>'
        : `<span class="ld-val">${id === "own" ? x.toFixed(1) + "%" : rankFmt(x)}<i style="width:${top > 0 ? Math.round(100 * x / top) : 0}%"></i></span>`; } };
  });
  return statPanel({ title: "Points leaders", n: pool.length, limit: 10, tools: [posSeg("ldPos", ["ALL", "GKP", "DEF", "MID", "FWD"]), priceSel("ldMax")],
    note: `This season. Tap a column to rank by it; bars compare the ten shown.${D.meta.cur_finished ? "" : ` 10+ hauls count finished GW${D.meta.cur_gw} matches only so far.`}`,
    body: statTable({ key: "ldSort", rows, cols, rank: true }) });
}

/* ---------- controls shared by these tabs ---------- */
function bindStatsMore() {
  if (S.view === "stats") saveStatsPrefs();
  document.querySelectorAll("#app [data-ssort]").forEach(th => th.onclick = () => { const [k, v] = th.dataset.ssort.split(":"); S[k] = v; render(); });
  document.querySelectorAll("#app [data-sset]").forEach(el => el.onchange = () => { S[el.dataset.sset] = el.value; render(); });
}
