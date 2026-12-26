// Style profiles (Tactical Engine Item 3, Stage 2; Beta, information only). Reads site/styles.json (styles.py) on
// demand, like shots.json. Nothing here changes xP or the planner: a test (model log, 20 Nov 2026) found style
// match-ups don't improve points projections, so everything is shown as facts side by side, never as a +/- verdict.
// Wording follows the data exactly: "weak" = the opponent ranks in the top 5 for xG conceded in that channel (most),
// "strong" = bottom 5 (fewest); a player "leans on" a channel when styles.py tagged it (>= 25% of his non-penalty xG
// and >= 1.25x his position's average). Missing file, missing player or low sample: said in words, never blank.
const STYLES = { data: null, loading: null, done: false };
function loadStyles() {
  if (STYLES.done) return Promise.resolve(STYLES.data);
  if (!STYLES.loading) STYLES.loading = fetch("styles.json?t=" + encodeURIComponent(D.meta.built)).then(r => r.ok ? r.json() : null).then(j => { STYLES.done = true; return (STYLES.data = j); }).catch(() => { STYLES.done = true; return null; });
  return STYLES.loading;
}

const STY_CH = {
  box_central: { short: "Central box", long: "central chances in the box" },
  box_wide: { short: "Wide in box", long: "chances from wide in the box" },
  outside_box: { short: "Long range", long: "shots from outside the box" },
  header: { short: "Headers", long: "headed chances" },
  set_piece: { short: "Set pieces", long: "set-piece chances" },
};
const styOrd = n => n + (n % 100 >= 11 && n % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][n % 10] || "th");
const styPct = v => Math.round(v * 100) + "%";
const styDate = iso => iso ? new Date(iso + "T12:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "Europe/London" }) : "an unknown date";

// one fact as a sentence: his share vs his position's, then the opponent's rank out of the clubs ranked
function styFact(f, oppName, nTeams, pos) {
  const ch = STY_CH[f.ch] || { long: f.ch };
  const rank = f.dir === "weak" ? `${styOrd(f.opp_rank)}-most` : `${styOrd(nTeams - f.opp_rank + 1)}-fewest`;
  return `${styPct(f.share)} of his xG comes from ${ch.long} (${pos} average ${styPct(f.prior)}) · ${esc(oppName)} concede the ${rank} xG from ${ch.long} (of ${nTeams} clubs)`;
}

// compact pill: arrow plus words, so the direction never rests on colour alone
function styPill(facts, oppName, nTeams, pos) {
  if (!facts?.length) return "";
  const f = facts[0], up = f.dir === "weak";
  const word = up ? "plays to a weakness" : "into a strength";
  const title = facts.map(x => styFact(x, oppName, nTeams, pos)).join(". ");
  return `<span class="pill sty-pill ${up ? "sty-weak" : "sty-strong"}" title="${esc(title)}"><span aria-hidden="true">${up ? "▲" : "▼"}</span> <span class="sr">Style (Beta), ${word}: </span>${esc(STY_CH[f.ch]?.short || f.ch)}${facts.length > 1 ? ` +${facts.length - 1}` : ""}</span>`;
}

function styTeamCount(d) { return Object.values(d?.teams || {}).filter(t => t.leak).length || 20; }

const ARCH_CATALOG = [
  { id: "shot_stopper", label: "Shot-Stopper", group: "GK" },
  { id: "low_vol_gk", label: "Clean-Sheet Keeper", group: "GK" },
  { id: "set_piece_cb", label: "Set-Piece / Aerial CB", group: "CB" },
  { id: "defcon_cb", label: "Defcon Magnet CB", group: "CB" },
  { id: "ball_playing_cb", label: "Ball-Playing CB", group: "CB" },
  { id: "attacking_wb", label: "Attacking Wing-Back", group: "FB" },
  { id: "playmaking_fb", label: "Playmaking Full-Back", group: "FB" },
  { id: "defcon_fb", label: "Defensive / Defcon FB", group: "FB" },
  { id: "destroyer_dm", label: "Destroyer / Defcon Anchor", group: "DM/CM" },
  { id: "deep_playmaker", label: "Deep-Lying Playmaker", group: "DM/CM" },
  { id: "box_to_box", label: "Box-to-Box #8", group: "DM/CM" },
  { id: "creator_10", label: "Creator / #10", group: "AM/W" },
  { id: "shadow_striker", label: "Shadow Striker", group: "AM/W" },
  { id: "inside_forward", label: "Inside Forward", group: "AM/W" },
  { id: "long_range", label: "Long-Range Shooter", group: "AM/W" },
  { id: "target_man", label: "Target / Aerial Forward", group: "ST" },
  { id: "false_9", label: "Link-Up / False 9", group: "ST" },
  { id: "poacher", label: "Poacher / Box Finisher", group: "ST" },
];
function similarCheaper(d, pid) {
  const p = P[pid], a = d?.archetypes?.[pid];
  if (!p || !a || !a.eligible || !a.id || !Array.isArray(D?.players)) return "";
  const alts = D.players
    .filter(x => x.id !== pid && x.status === "a" && x.price < p.price && d.archetypes?.[x.id]?.id === a.id)
    .sort((x, y) => (y.xp5 ?? 0) - (x.xp5 ?? 0))
    .slice(0, 3);
  if (!alts.length) return "";
  const items = alts.map(x => `<li><button type="button" class="linkish pname" data-p="${x.id}">${esc(x.name)}</button> <span class="muted">${esc(T[x.team]?.short || "")} · £${x.price.toFixed(1)}m · ${(x.xp5 ?? 0).toFixed(1)} xP next 5</span>${typeof MINE !== "undefined" && MINE.has(x.id) ? ' <span class="pill mut">Yours</span>' : ` <button type="button" class="btn ghost sm" data-try="${x.id}">Try in my plan</button>`}</li>`).join("");
  return `<div style="margin:6px 0 10px"><span class="muted" style="font-size:var(--fs-xs);font-weight:650">Cheaper ${esc(a.label)} options</span><ul class="side-list" style="margin-top:4px">${items}</ul></div>`;
}
function archBlock(d, pid) {
  const a = d?.archetypes?.[pid];
  if (!a) return "";
  const minM = d?.meta?.arch_min_mins || 270;
  if (!a.eligible) {
    return `<p class="note" style="margin:0 0 8px"><b>Archetype:</b> below the ${minM}-minute minimum sample (${a.mins}' played).</p>`;
  }
  if (!a.id) {
    return `<p class="note" style="margin:0 0 8px"><b>Archetype (${esc(a.slot || a.group)}):</b> balanced profile — no single standout specialist trait.</p>`;
  }
  return `<p style="margin:0 0 8px"><button type="button" class="pill sty-pill sty-weak arch-link" data-arch-go="${esc(a.id)}" title="Show all ${esc(a.label)} players on Players">${esc(a.label)}</button> <span class="note">${esc(a.slot || a.group)} · ${esc(a.proof)}</span></p>${similarCheaper(d, pid)}`;
}

// player sheet: archetype badge, how he gets his chances, then the style facts for each upcoming fixture
async function fillStyleCard(pid) {
  const el = document.getElementById("stylecard"); if (!el) return;
  const d = await loadStyles();
  if (!document.getElementById("stylecard") || +el.dataset.pid !== pid) return;
  const p = P[pid], isGk = p?.pos === "GKP";
  const head = `<h3>${isGk ? "Player archetype" : "Style & archetype"} <span class="pill mut">Beta</span></h3>`;
  const foot = d ? `<p class="note">${isGk ? "FPL season stats" : `Shots up to ${styDate(d.meta?.shots_to)} (Understat)`}. Information only: not used in xP or the planner.${isGk ? "" : " Our test found style match-ups don't improve points projections, so treat this as context, not a tip."}</p>` : "";
  if (!d) { el.innerHTML = `${head}<p class="note">Style profiles didn't load. They come from the hourly data update.</p>`; return; }
  const arch = archBlock(d, pid);
  if (isGk) { el.innerHTML = `${head}${arch || `<p class="note">No archetype data for ${esc(p.name)}.</p>`}${foot}`; return; }
  const sp = d.players?.[pid];
  if (!sp) { el.innerHTML = `${head}${arch}<p class="note">No Understat shot profile for ${esc(p.name)}: no shots yet, or he isn't matched to Understat.</p>${foot}`; return; }
  const prior = d.priors?.[p.pos] || {};
  const bars = (d.meta?.channels || Object.keys(STY_CH)).map(c => `<li><div class="tm-bhead"><span>${esc(STY_CH[c]?.short || c)}</span><span class="tm-bval"><b>${styPct(sp.share[c])}</b> <span class="muted">${p.pos} avg ${styPct(prior[c] || 0)}</span></span></div>
      <div class="tm-btrack sty-track"><span class="tm-bfill sty-fill" style="width:${Math.min(100, sp.share[c] * 100).toFixed(0)}%"></span><i class="sty-avg" style="left:${Math.min(100, (prior[c] || 0) * 100).toFixed(0)}%" aria-hidden="true"></i></div></li>`).join("");
  const nT = styTeamCount(d);
  const rows = d.fixtures?.[pid] || [];
  const fx = sp.low_sample
    ? `<p class="note">Only ${sp.shots} shot${sp.shots === 1 ? "" : "s"} (${sp.npxg.toFixed(1)} non-penalty xG) so far, so these shares lean on the ${p.pos} average and no match-ups are listed.</p>`
    : rows.length ? `<ul class="sty-fx">${rows.map(r => `<li><b>GW${r.gw} ${esc(T[r.opp]?.name || "?")} ${r.home ? "(H)" : "(A)"}</b>${r.facts.length
        ? `<ul>${r.facts.map(f => `<li><span class="sty-dir ${f.dir === "weak" ? "sty-weak" : "sty-strong"}"><span aria-hidden="true">${f.dir === "weak" ? "▲" : "▼"}</span> ${f.dir === "weak" ? "Plays to a weakness" : "Into a strength"}:</span> ${styFact(f, T[r.opp]?.short || "?", nT, p.pos)}</li>`).join("")}</ul>`
        : ` <span class="muted">No standout style match-up.</span>`}</li>`).join("")}</ul>`
    : `<p class="note">No upcoming fixtures in the next five gameweeks.</p>`;
  el.innerHTML = `${head}${arch}
    <p class="note" style="margin-top:0">Where his non-penalty xG comes from: ${sp.shots} shots, ${sp.npxg.toFixed(1)} xG${sp.pens ? `, plus ${sp.pens} penalt${sp.pens === 1 ? "y" : "ies"} not counted` : ""}. The tick marks the ${p.pos} average.</p>
    <ol class="tm-bars sty-bars" aria-label="Share of his non-penalty xG by type of chance">${bars}</ol>
    <h4 class="sty-h">Next fixtures</h4>${fx}${foot}`;
}

// pills beside upcoming fixtures (player sheet) and next-fixture pills on player rows (Team tab squad table)
async function fillStylePills(root = document) {
  const slots = [...root.querySelectorAll("[data-sty-pid]")];
  if (!slots.length) return;
  const d = await loadStyles(); if (!d) return;
  const nT = styTeamCount(d);
  slots.forEach(el => {
    if (!el.isConnected) return;
    const pid = +el.dataset.styPid, gw = el.dataset.styGw ? +el.dataset.styGw : null;
    const rows = (d.fixtures?.[pid] || []).filter(r => gw == null ? true : r.gw === gw);
    const r = gw == null ? rows[0] : rows.find(x => x.facts.length) || rows[0];
    el.innerHTML = r ? styPill(r.facts, T[r.opp]?.short || "?", nT, P[pid]?.pos || "") : "";
  });
}

// Team tab (FL-378): the league's style map (possession across, pressing up) with each club as its crest, and one strip per
// measure showing where the chosen club sits among all of them.
// The map is placed in real pixels at its box's size, so the crests never scale; it's redrawn when that size changes.
const STYMAP = { pts: null, tid: null, size: "" };
function styMapLayout(pts, tid, W, H) {
  const size = W >= 460 ? 26 : 20, big = size + 10, pad = big / 2 + 6;
  const xs = pts.map(t => t.style.possession), ys = pts.map(t => t.style.press);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const sx = v => pad + (v - x0) / (x1 - x0 || 1) * (W - 2 * pad), sy = v => pad + (v - y0) / (y1 - y0 || 1) * (H - 2 * pad);   // fewer passes allowed = more pressing = higher
  const mean = a => a.reduce((x, y) => x + y, 0) / a.length;
  const m = pts.map(t => { const x = sx(t.style.possession), y = sy(t.style.press); return { t, me: t.id === tid, r: (t.id === tid ? big : size) / 2, x, y, x0: x, y0: y }; });
  // crowded crests are moved apart until none overlap (the chosen club stays put); one moved off its spot keeps a dot there
  for (let k = 0; k < 200; k++) {
    let moved = false;
    for (let i = 0; i < m.length; i++) for (let j = i + 1; j < m.length; j++) {
      const a = m[i], b = m[j], need = a.r + b.r + 2;
      let dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy);
      if (d >= need - 0.1) continue;
      if (d < 0.01) { dx = 1; dy = 0; d = 1; }
      const push = need - Math.min(d, need), ux = dx / d, uy = dy / d, wa = a.me ? 0 : b.me ? 1 : 0.5;
      a.x -= ux * push * wa; a.y -= uy * push * wa; b.x += ux * push * (1 - wa); b.y += uy * push * (1 - wa);
      moved = true;
    }
    m.forEach(p => { p.x = Math.min(W - p.r - 2, Math.max(p.r + 2, p.x)); p.y = Math.min(H - p.r - 2, Math.max(p.r + 2, p.y)); });
    if (!moved) break;
  }
  return { m, size, big, mx: sx(mean(xs)), my: sy(mean(ys)) };
}
function drawStyMap() {
  const el = document.getElementById("styMap"); if (!el || !STYMAP.pts) return;
  const W = el.clientWidth, H = el.clientHeight; if (W < 120 || H < 120) return;
  if (el.childElementCount && STYMAP.size === `${W}x${H}`) return;
  STYMAP.size = `${W}x${H}`;
  const { m, size, big, mx, my } = styMapLayout(STYMAP.pts, STYMAP.tid, W, H), n = v => v.toFixed(1);
  const off = m.filter(p => Math.hypot(p.x - p.x0, p.y - p.y0) > p.r * 0.7);
  el.innerHTML = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" aria-hidden="true">
      <line class="sty-mid" x1="${n(mx)}" x2="${n(mx)}" y1="0" y2="${H}"/><line class="sty-mid" x1="0" x2="${W}" y1="${n(my)}" y2="${n(my)}"/>
      ${off.map(p => `<line class="sty-lead" x1="${n(p.x0)}" y1="${n(p.y0)}" x2="${n(p.x)}" y2="${n(p.y)}"/><circle class="sty-spot" cx="${n(p.x0)}" cy="${n(p.y0)}" r="2.5"/>`).join("")}</svg>
    ${m.slice().sort((a, b) => a.me - b.me).map(({ t, me, x, y }) => {
      const s = t.style, tip = `${T[t.id].name}: ${s.possession}% possession, ${s.press} opponent passes per defensive action${s.low_sample ? `, only ${s.matches} match${s.matches === 1 ? "" : "es"} so far` : ""}`;
      return `<span class="sty-crest${me ? " me" : ""}${s.low_sample ? " low" : ""}" style="left:${n(x)}px;top:${n(y)}px" data-fxtip="${esc(tip)}">${badge(t.id, me ? big - 10 : size)}</span>`;
    }).join("")}`;
}
let styMapFrame = 0;
if (typeof addEventListener === "function") addEventListener("resize", () => { if (!styMapFrame) styMapFrame = requestAnimationFrame(() => { styMapFrame = 0; drawStyMap(); }); });

// one measure as a strip: a dot for every club, lowest to highest left to right, and the chosen club as the yellow mark.
// flip: the raw number runs the other way (fewer passes allowed = more pressing)
function styStrip(label, rows, tid, val, { flip = false, rank = null } = {}) {
  const me = rows.find(r => r.id === tid && r.v != null), all = rows.filter(r => r.v != null).map(r => ({ id: r.id, v: flip ? -r.v : r.v }));
  if (!me || all.length < 2) return `<li><span class="sty-sl">${label}</span><span class="muted">No data</span></li>`;
  const lo = Math.min(...all.map(r => r.v)), hi = Math.max(...all.map(r => r.v)), at = v => ((v - lo) / (hi - lo || 1) * 100).toFixed(1);
  const mine = flip ? -me.v : me.v, rk = rank ?? 1 + all.filter(r => r.v > mine).length;
  return `<li><span class="sty-sl">${label}</span><span class="sty-sv"><b>${rankWord(rk, all.length)}</b> <span class="muted">${val(me.v)}</span></span>
    <span class="sty-strip" aria-hidden="true"><span>${all.filter(r => r.id !== tid).map(r => `<i style="left:${at(r.v)}%" title="${esc(T[r.id].name)}"></i>`).join("")}<b style="left:${at(mine)}%"></b></span></span></li>`;
}

async function fillTeamStyles() {
  const el = document.getElementById("tmStyles"); if (!el) return;
  const tid = +el.dataset.tid;
  const d = await loadStyles();
  if (!document.getElementById("tmStyles") || +el.dataset.tid !== tid || !el.isConnected) return;
  const head = `<div class="bar"><h3>Style of play <span class="pill mut">Beta</span></h3></div>`;
  if (!d) { el.innerHTML = `${head}<p class="note">Style profiles didn't load. They come from the hourly data update.</p>`; return; }
  const pend = d.meta?.espn_pending;
  const clubs = Object.entries(d.teams || {}).map(([id, t]) => ({ id: +id, ...t })).filter(t => T[t.id]);
  const pts = clubs.filter(t => t.style?.press != null && t.style?.possession != null);
  const pendNote = pend ? ` ESPN match stats are still being collected (${pend} club-matches to go), so some clubs rest on few games.` : "";
  const name = esc(T[tid]?.name || ""), me = d.teams?.[tid] || {}, lk = me.leak, st = me.style, ta = me.archetype;
  STYMAP.pts = pts.length >= 4 ? pts : null; STYMAP.tid = tid; STYMAP.size = "";
  const low = pts.some(t => t.style.low_sample);
  const chart = STYMAP.pts ? `<div class="sty-mapwrap"><div class="sty-corners"><span>Less ball, press</span><span>Keep the ball, press</span></div>
      <div class="sty-map" id="styMap" data-neartip role="img" aria-label="Style map: more possession to the right, more pressing towards the top. ${name} is circled. Tap near a crest for its numbers; the table under Details has the same figures."></div>
      <div class="sty-corners"><span>Less ball, sit off</span><span>Keep the ball, sit off</span></div></div>
    <p class="note">Right = more possession, up = more pressing; the lines are the league average. Tap a crest for its numbers.${low ? " Faded crests have under 3 matches of stats." : ""}${pendNote}</p>`
    : `<p class="note">Not enough ESPN match stats yet to draw the map.${pendNote}</p>`;
  const col = k => clubs.map(t => ({ id: t.id, v: t.style?.[k] ?? null }));
  const play = st ? `<ul class="sty-strips">${styStrip("Possession", col("possession"), tid, v => `${v}%`)}${styStrip("Pressing", col("press"), tid, v => `${v} passes allowed`, { flip: true })}${styStrip("Long balls", col("long_per100"), tid, v => `${v} per 100 passes`)}${styStrip("Crosses", col("cross_per100"), tid, v => `${v} per 100 passes`)}</ul>`
    : `<p class="note">No ESPN match stats for this club yet.</p>`;
  const leak = lk ? `<ul class="sty-strips">${(d.meta?.channels || Object.keys(STY_CH)).map(c => styStrip(esc(STY_CH[c]?.short || c), clubs.map(t => ({ id: t.id, v: t.leak?.xga_pm?.[c] ?? null })), tid, v => `${v.toFixed(2)} xG a match`, { rank: lk.rank[c] })).join("")}</ul>`
    : `<p class="note">No Understat shot data for this club.</p>`;
  const arch = ta ? (ta.eligible
    ? `<div class="sty-arch"><div><span>With the ball</span><b>${esc(ta.attack.label)}</b></div><div><span>Without the ball</span><b>${esc(ta.defence.label)}</b></div></div>`
    : `<p class="note" style="margin:0 0 8px">Under 3 matches of ESPN stats (${ta.matches}) — team archetypes need at least 3 matches.</p>`) : "";
  const stats = st ? `<h4 class="sty-h">${name}: every measure</h4><div class="brk sty-stats">${[["Possession", st.possession + "%"], ["Pass accuracy", st.pass_pct != null ? st.pass_pct + "%" : "–"], ["Long balls per 100 passes", st.long_per100 ?? "–"], ["Crosses per 100 passes", st.cross_per100 ?? "–"], ["Opp. passes per def. action", st.press ?? "–"], ...(st.fouls_pm != null ? [["Fouls per match", st.fouls_pm]] : []), ...(st.clear_pm != null ? [["Clearances per match", st.clear_pm]] : []), ...(st.ppda_understat != null ? [["PPDA (Understat)", st.ppda_understat]] : [])].map(([l, v]) => `<div><span>${l}</span><b>${v}</b></div>`).join("")}</div>` : "";
  const table = pts.length ? `<h4 class="sty-h">Every club</h4><div class="tablebox"><table><thead><tr><th scope="col" class="sticky-col">Club</th><th scope="col">In possession</th><th scope="col">Out of possession</th><th class="n" scope="col">Possession</th><th class="n" scope="col">Opp. passes / def. action</th><th class="n" scope="col">Long /100</th><th class="n" scope="col">Crosses /100</th><th class="n" scope="col">Matches</th></tr></thead><tbody>${pts.slice().sort((a, b) => a.style.press - b.style.press).map(t => `<tr class="${t.id === tid ? "mine" : ""}"><td class="sticky-col">${esc(T[t.id].name)}</td><td>${esc(t.archetype?.attack?.label || "–")}</td><td>${esc(t.archetype?.defence?.label || "–")}</td><td class="n">${t.style.possession}%</td><td class="n">${t.style.press}</td><td class="n">${t.style.long_per100 ?? "–"}</td><td class="n">${t.style.cross_per100 ?? "–"}</td><td class="n">${t.style.matches}</td></tr>`).join("")}</tbody></table></div>` : "";
  el.innerHTML = `${head}
    <div class="grid2 sty-grid"><div class="sty-left">${chart}</div>
      <div class="sty-right">${arch}<h4 class="sty-h">How ${name} play</h4>${play}<h4 class="sty-h">Chances they concede</h4>${leak}
        <p class="note sty-key"><i class="sty-kme"></i>${name} <i class="sty-kot"></i>other clubs, fewest on the left to most on the right</p></div></div>
    ${teamFold("tmsty", "Details: every club as a table, how this is measured", `${stats}${table}
      <p class="note" style="margin-top:12px">${st ? `Playing style is from ${st.matches} match${st.matches === 1 ? "" : "es"} of ESPN stats. ` : ""}Pressing is opponent passes per tackle, interception or foul anywhere on the pitch: fewer passes allowed = more pressing.${lk ? ` xG conceded by type of chance is from ${lk.games} matches to ${styDate(d.meta?.shots_to)} (Understat), pulled toward the league average while the sample is small.` : ""} Crowded crests on the map are moved apart; a dot marks the true spot of any moved far.</p>`)}
    <p class="note" style="margin-top:10px">Information only: not used in xP or the planner.</p>`;
  // drawn after render()'s own bind(), so this panel's fold and wide table are wired here
  el.querySelectorAll("[data-pfold]").forEach(f => { f.ontoggle = () => { FOLDS[f.dataset.pfold] = f.open; }; });
  el.querySelectorAll(".tablebox").forEach(b => { b.tabIndex = 0; b.setAttribute("role", "region"); b.setAttribute("aria-label", "Style of play, every club"); });
  drawStyMap();
}

/* ---------- Role-Shift Detector (Tactical Engine Rank 4, Stage 2; Beta, information only) ---------- */
// Reads site/role-shifts.json (role_shifts.py) on demand. Badges and breakdowns test the exact
// `eligible && alert` flag from the data (minimum 3-match rolling sample enforced in role_shifts.py).
const ROLE_SHIFTS = { data: null, loading: null, done: false };
function loadRoleShifts() {
  if (ROLE_SHIFTS.done) return Promise.resolve(ROLE_SHIFTS.data);
  if (!ROLE_SHIFTS.loading) ROLE_SHIFTS.loading = fetch("role-shifts.json?t=" + encodeURIComponent(D.meta.built)).then(r => r.ok ? r.json() : null).then(j => { ROLE_SHIFTS.done = true; return (ROLE_SHIFTS.data = j); }).catch(() => { ROLE_SHIFTS.done = true; return null; });
  return ROLE_SHIFTS.loading;
}

function roleShiftPill(al) {
  if (!al || !al.reasons?.length) return "";
  const arrow = al.dir === "up" ? "▲" : al.dir === "down" ? "▼" : "↔";
  const tone = al.dir === "up" ? "sty-weak" : al.dir === "down" ? "sty-strong" : "rs-side";
  const tip = al.reasons.map(r => r.text).join(". ");
  return `<span class="pill sty-pill ${tone}" title="${esc(tip)}"><span aria-hidden="true">${arrow}</span> <span class="sr">Role shift (Beta): </span>${esc(al.label)}</span>`;
}

async function fillRoleShiftCard(pid) {
  const el = document.getElementById("roleshiftcard"); if (!el) return;
  const d = await loadRoleShifts();
  if (!document.getElementById("roleshiftcard") || +el.dataset.pid !== pid) return;
  const head = `<h3>Role shift <span class="pill mut">Beta</span></h3>`;
  if (!d) { el.innerHTML = `${head}<p class="note">Role-shift data didn't load. It comes from the hourly data update.</p>`; return; }
  const rp = d.players?.[pid];
  const minM = d.meta?.guardrails?.min_matches || 3;
  if (!rp || !rp.eligible) {
    el.innerHTML = `${head}<p class="note">Below the ${minM}-match minimum rolling sample for role-shift checks.</p>`;
    return;
  }
  if (!rp.alert) {
    el.innerHTML = `${head}<p class="note">No standout tactical role shift over the last ${minM} matches.</p>`;
    return;
  }
  const al = rp.alert;
  const items = al.reasons.map(r => `<li>${esc(r.text)}</li>`).join("");
  el.innerHTML = `<div class="bar">${head}${roleShiftPill(al)}</div>
    <ul class="alerts" style="margin-top:6px">${items}</ul>
    <p class="note" style="margin-top:6px">Last ${minM} qualifying matches vs season baseline (min ${minM} matches, ≥30' each). Information only: not used in xP or the planner.</p>`;
}

async function fillRoleShiftPills(root = document) {
  const slots = [...root.querySelectorAll("[data-rs-pid]")], rows = ROLE_SHIFTS.done ? [] : [...root.querySelectorAll("[data-tags-pid]")];
  if (!slots.length && !rows.length) return;
  const d = await loadRoleShifts(); if (!d) return;
  rows.forEach(el => { if (el.isConnected && P[+el.dataset.tagsPid]) el.innerHTML = listTags(P[+el.dataset.tagsPid]); });   // FL-340: drawn before the shifts loaded
  slots.forEach(el => {
    if (!el.isConnected) return;
    const rp = d.players?.[+el.dataset.rsPid];
    el.innerHTML = rp && rp.eligible && rp.alert ? roleShiftPill(rp.alert) : "";
  });
}

// FL-274: populate Home Deadline Radar with Role shifts & next-GW Style edges for the user's squad + watchlist
async function fillDeadlineRadar() {
  const el = document.getElementById("homeRadarTact"); if (!el) return;
  const gw = +el.dataset.gw;
  const sq = (el.dataset.sq || "").split(",").filter(Boolean).map(Number);
  const wl = (el.dataset.wl || "").split(",").filter(Boolean).map(Number);
  const sqSet = new Set(sq);
  const tracked = [...sq, ...wl].filter(id => P[id]);
  const [rs, st] = await Promise.all([loadRoleShifts(), loadStyles()]);
  if (!document.getElementById("homeRadarTact") || +el.dataset.gw !== gw) return;
  const notes = [];
  if (!rs) notes.push("Role-shift data didn't load.");
  if (!st) notes.push("Style match-up data didn't load.");
  // FL-339: one line per finding with every player it applies to, so "Attacking shift" isn't repeated player by player.
  // Each name keeps its own reason in its tooltip; a player only on the watchlist says so.
  const items = [], groups = new Map();
  const who = (id, tip = "") => `<button class="linkish pname" data-p="${id}"${tip ? ` title="${esc(tip)}"` : ""}>${esc(P[id].name)}</button>${sqSet.has(id) ? "" : ' <span class="muted">Watchlist</span>'}`;
  if (rs) {
    tracked.forEach(id => {
      const rp = rs.players?.[id];
      if (!rp || !rp.eligible || !rp.alert) return;
      const k = `${rp.alert.dir}|${rp.alert.label}`;
      if (!groups.has(k)) groups.set(k, { al: rp.alert, names: [], why: [] });
      const g = groups.get(k), why = (rp.alert.reasons || []).map(r => r.text).join(". ");
      g.names.push(who(id, why)); g.why.push({ text: `${P[id].name}: ${why}` });
    });
    groups.forEach(({ al, names, why }) => items.push(`<li><span>${names.join(", ")}</span> ${roleShiftPill({ ...al, reasons: why })}</li>`));
  }
  if (st && gw) {
    const nT = styTeamCount(st);
    tracked.forEach(id => {
      const rows = (st.fixtures?.[id] || []).filter(r => r.gw === gw);
      const hit = rows.find(r => (r.facts || []).some(f => f.dir === "weak"));
      if (hit) {
        const weak = hit.facts.filter(f => f.dir === "weak");
        items.push(`<li>${who(id)} ${styPill(weak, T[hit.opp]?.short || "?", nT, P[id]?.pos || "")}</li>`);
      }
    });
  }
  const hasPrice = el.dataset.hasPrice === "1";
  const listHtml = items.length ? `<ul class="side-list" style="margin-top:${hasPrice ? "6px" : "0"}">${items.slice(0, 6).join("")}</ul>` : "";
  const noteHtml = notes.length ? `<p class="note" style="margin:6px 0 0">${notes.join(" ")}</p>` : "";
  const emptyHtml = !hasPrice && !items.length && !notes.length
    ? `<p class="muted side-empty">All quiet: no price moves close tonight, no role shifts, and no standout GW${gw} style edges across your squad &amp; watchlist.</p>` : "";
  el.innerHTML = `${listHtml}${emptyHtml}${noteHtml}`;
}

function fillStyles() {
  if (document.getElementById("tmStyles")) fillTeamStyles();
  if (document.getElementById("homeRadarTact")) fillDeadlineRadar();
  const app = document.getElementById("app") || document;
  fillStylePills(app);
  fillRoleShiftPills(app);
}
