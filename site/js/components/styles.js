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

// Team tab: the league's style map (possession across, pressing up) and the chosen club's concession profile
async function fillTeamStyles() {
  const el = document.getElementById("tmStyles"); if (!el) return;
  const tid = +el.dataset.tid;
  const d = await loadStyles();
  if (!document.getElementById("tmStyles") || +el.dataset.tid !== tid) return;
  const head = `<div class="bar"><h3>Team styles <span class="pill mut">Beta</span></h3></div>`;
  if (!d) { el.innerHTML = `${head}<p class="note">Style profiles didn't load. They come from the hourly data update.</p>`; return; }
  const pend = d.meta?.espn_pending;
  const clubs = Object.entries(d.teams || {}).map(([id, t]) => ({ id: +id, ...t })).filter(t => T[t.id]);
  const pts = clubs.filter(t => t.style?.press != null && t.style?.possession != null);
  const pendNote = pend ? ` ESPN match stats are still being collected (${pend} club-matches to go), so some clubs rest on few games.` : "";
  let chart = `<p class="note">Not enough ESPN match stats yet to draw the map.${pendNote}</p>`;
  if (pts.length >= 4) {
    const W = 400, H = 330, padX = 30, top = 28, bot = 48;
    const xs = pts.map(t => t.style.possession), ys = pts.map(t => t.style.press);
    const x0 = Math.min(...xs) - 2, x1 = Math.max(...xs) + 2, y0 = Math.min(...ys) - 1, y1 = Math.max(...ys) + 1;
    const sx = v => padX + (v - x0) / (x1 - x0) * (W - 2 * padX), sy = v => top + (v - y0) / (y1 - y0) * (H - top - bot);   // low press value (more pressing) at the top
    const mx = xs.reduce((a, b) => a + b, 0) / xs.length, my = ys.reduce((a, b) => a + b, 0) / ys.length;
    // labels: the chosen club first (always labelled), then each club takes the first spot (above, below, right, left,
    // then the four diagonals of its mark) that doesn't overlap a label or mark already placed. A club with no free spot is left unlabelled
    // rather than overlapping: its mark still names it on hover, and the table below lists every club.
    const placed = [], boxOf = (x, y, w) => [x - w / 2, y - 13, x + w / 2, y + 3];
    const hit = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];
    const order = pts.slice().sort((a, b) => (b.id === tid) - (a.id === tid));
    const lab = {};
    // every mark is registered before any label, so a label never lands on another club's mark (contrast)
    pts.forEach(t => { const cx = sx(t.style.possession), cy = sy(t.style.press), r = (t.id === tid ? 7 : 5) + 1; placed.push([cx - r, cy - r, cx + r, cy + r]); });
    order.forEach(t => {
      const cx = sx(t.style.possession), cy = sy(t.style.press), w = T[t.id].short.length * 9 + 2, r = t.id === tid ? 7 : 5;
      const spots = [[cx, cy - r - 3], [cx, cy + r + 12], [cx + r + 3 + w / 2, cy + 4], [cx - r - 3 - w / 2, cy + 4],
        [cx + r + w / 2, cy - r - 2], [cx - r - w / 2, cy - r - 2], [cx + r + w / 2, cy + r + 12], [cx - r - w / 2, cy + r + 12],
        [cx, cy - r - 15], [cx, cy + r + 24], [cx + r + 12 + w / 2, cy + 4], [cx - r - 12 - w / 2, cy + 4]];
      const ok = spots.find(([x, y]) => { const bx = boxOf(x, y, w); return bx[0] >= 0 && bx[2] <= W && bx[1] >= top - 4 && bx[3] <= H - bot + 4 && !placed.some(p => hit(p, bx)); })
        || (t.id === tid ? spots[0] : null);
      if (ok) placed.push(boxOf(ok[0], ok[1], w));
      lab[t.id] = ok;
    });
    const unlabelled = pts.filter(t => !lab[t.id]).length;
    const dots = pts.slice().sort((a, b) => (a.id === tid) - (b.id === tid)).map(t => {
      const cx = sx(t.style.possession), cy = sy(t.style.press), me = t.id === tid, low = t.style.low_sample, at = lab[t.id];
      return `<g class="sty-pt${me ? " me" : ""}${low ? " low" : ""}"><circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${me ? 7 : 5}"/>${at ? `<text x="${at[0].toFixed(1)}" y="${at[1].toFixed(1)}" text-anchor="middle">${esc(T[t.id].short)}</text>` : ""}<title>${esc(T[t.id].name)}: ${t.style.possession}% possession, ${t.style.press} opponent passes per defensive action${low ? `, only ${t.style.matches} matches so far` : ""}</title></g>`;
    }).join("");
    chart = `<svg class="sty-map" viewBox="0 0 ${W} ${H}" role="img" aria-label="Team styles map: possession across, pressing up. ${esc(T[tid]?.name || "")} is highlighted. The table below has the same figures.">
      <text x="${padX}" y="${top - 10}" class="sty-q">Less ball, press</text><text x="${W - padX}" y="${top - 10}" text-anchor="end" class="sty-q">Keep the ball, press</text>
      <rect x="${padX}" y="${top}" width="${W - 2 * padX}" height="${H - top - bot}" class="sty-frame"/>
      <line x1="${sx(mx).toFixed(1)}" y1="${top}" x2="${sx(mx).toFixed(1)}" y2="${H - bot}" class="sty-mid"/><line x1="${padX}" y1="${sy(my).toFixed(1)}" x2="${W - padX}" y2="${sy(my).toFixed(1)}" class="sty-mid"/>
      ${dots}
      <text x="${padX}" y="${H - bot + 16}" class="sty-q">Less ball, sit off</text><text x="${W - padX}" y="${H - bot + 16}" text-anchor="end" class="sty-q">Keep the ball, sit off</text>
      <text x="${W / 2}" y="${H - 8}" text-anchor="middle" class="sty-ax">More possession →</text>
      <text x="12" y="${(top + H - bot) / 2}" text-anchor="middle" class="sty-ax" transform="rotate(-90 12 ${(top + H - bot) / 2})">More pressing →</text></svg>
    <p class="note">Each club's average this season (ESPN). Pressing here is opponent passes per tackle, interception or foul anywhere on the pitch: fewer passes allowed = more pressing, so higher on the map. Lines mark the league average. Hollow marks have under 3 matches of stats.${unlabelled ? ` ${unlabelled} crowded mark${unlabelled === 1 ? " is" : "s are"} unlabelled — hover or open the table below.` : ""}${pendNote}</p>`;
  }
  const me = d.teams?.[tid] || {}, lk = me.leak, st = me.style, ta = me.archetype, nT = styTeamCount(d);
  const teamArch = ta ? (ta.eligible
    ? `<p style="margin:0 0 6px"><span class="muted">In possession:</span> <span class="pill sty-pill sty-weak">${esc(ta.attack.label)}</span> <span class="note">${esc(ta.attack.proof)}</span></p>
       <p style="margin:0 0 8px"><span class="muted">Out of possession:</span> <span class="pill sty-pill rs-side">${esc(ta.defence.label)}</span> <span class="note">${esc(ta.defence.proof)}</span></p>`
    : `<p class="note" style="margin:0 0 8px">Under 3 matches of ESPN stats (${ta.matches}) — team archetypes need at least 3 matches.</p>`) : "";
  const leakList = lk ? `<ul class="tm-tlist">${(d.meta?.channels || Object.keys(STY_CH)).map(c => `<li><span>${esc(STY_CH[c]?.short || c)}</span><span><b>${lk.rank[c] <= nT / 2 ? `${styOrd(lk.rank[c])}-most` : `${styOrd(nT - lk.rank[c] + 1)}-fewest`}</b> <span class="muted">of ${nT} · ${lk.xga_pm[c].toFixed(2)} xG a match</span></span></li>`).join("")}</ul>
    <p class="note" style="margin:6px 0 0">xG conceded by type of chance, from ${lk.games} matches to ${styDate(d.meta?.shots_to)} (Understat), pulled toward the league average while the sample is small.</p>`
    : `<p class="note">No Understat shot data for this club.</p>`;
  const styleList = st ? `<div class="brk sty-stats" style="margin-top:8px">${[["Possession", st.possession + "%"], ["Pass accuracy", st.pass_pct != null ? st.pass_pct + "%" : "–"], ["Long balls per 100 passes", st.long_per100 ?? "–"], ["Crosses per 100 passes", st.cross_per100 ?? "–"], ["Opp. passes per def. action", st.press ?? "–"], ...(st.fouls_pm != null ? [["Fouls per match", st.fouls_pm]] : []), ...(st.clear_pm != null ? [["Clearances per match", st.clear_pm]] : []), ...(st.ppda_understat != null ? [["PPDA (Understat)", st.ppda_understat]] : [])].map(([l, v]) => `<div><span>${l}</span><b>${v}</b></div>`).join("")}</div><p class="note" style="margin:6px 0 0">From ${st.matches} match${st.matches === 1 ? "" : "es"} of ESPN stats.</p>` : `<p class="note">No ESPN match stats for this club yet.</p>`;
  const table = pts.length ? `<details class="sty-table"><summary>Show every club as a table</summary><div class="tablebox"><table><thead><tr><th scope="col">Club</th><th scope="col">In possession</th><th scope="col">Out of possession</th><th class="n" scope="col">Possession</th><th class="n" scope="col">Opp. passes / def. action</th><th class="n" scope="col">Long /100</th><th class="n" scope="col">Crosses /100</th><th class="n" scope="col">Matches</th></tr></thead><tbody>${pts.slice().sort((a, b) => a.style.press - b.style.press).map(t => `<tr class="${t.id === tid ? "mine" : ""}"><td>${esc(T[t.id].name)}</td><td>${esc(t.archetype?.attack?.label || "–")}</td><td>${esc(t.archetype?.defence?.label || "–")}</td><td class="n">${t.style.possession}%</td><td class="n">${t.style.press}</td><td class="n">${t.style.long_per100 ?? "–"}</td><td class="n">${t.style.cross_per100 ?? "–"}</td><td class="n">${t.style.matches}</td></tr>`).join("")}</tbody></table></div></details>` : "";
  el.innerHTML = `${head}
    <div class="grid2 sty-grid"><div>${chart}${table}</div>
      <div><h4 class="sty-h">How ${esc(T[tid]?.name || "")} play</h4>${teamArch}${styleList}
        <h4 class="sty-h">How they concede</h4>${leakList}</div></div>
    <p class="note" style="margin-top:10px">Information only: not used in xP or the planner.</p>`;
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
