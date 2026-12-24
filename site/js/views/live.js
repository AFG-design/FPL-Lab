// Live gameweek mode (Home, while matches are on) and the week's deadline tracker.
/* ---------- live points with automatic subs and provisional bonus ---------- */
function liveState() {
  const L = D.live; if (!L || !L.rows || !L.fixtures) return null;
  const fxOf = tid => L.fixtures.filter(f => f.h === tid || f.a === tid);
  const status = tid => { const f = fxOf(tid); if (!f.length) return "blank"; if (f.every(x => x.done)) return "done"; return f.some(x => x.started) ? "playing" : "to play"; };
  const rows = L.rows.map(r => ({ ...r, st: status(r.team), live: r.pts + (r.prov || 0) }));
  const xi = rows.filter(r => r.pos <= 11), bench = rows.filter(r => r.pos > 11).sort((a, b) => a.pos - b.pos);
  const subs = [];
  if (L.chip !== "bboost") {
    // A confirmed non-player reserves the first legal bench option, even if that player's match is still ahead.
    // Only a finished/blank zero-minute bench player is skipped; missing fixture flags stay unconfirmed.
    // Keepers can replace only keepers. A pending option blocks later bench players for this starter.
    const valid = list => { const c = { GKP: 0, DEF: 0, MID: 0, FWD: 0 }; list.forEach(r => c[P[r.id]?.pos]++); return c.GKP === 1 && c.DEF >= 3 && c.MID >= 2 && c.FWD >= 1; };
    let team = xi.slice();
    for (const out of xi.filter(r => r.mins === 0 && (r.st === "done" || r.st === "blank"))) {
      const isGK = P[out.id]?.pos === "GKP";
      const cand = bench.find(b => !subs.some(s => s.in === b) && (isGK ? P[b.id]?.pos === "GKP" : P[b.id]?.pos !== "GKP") && (b.mins > 0 || b.st === "playing" || b.st === "to play") &&
        valid(team.filter(r => r !== out).concat(b)));
      if (cand) { team = team.filter(r => r !== out).concat(cand); subs.push({ out, in: cand, sure: cand.mins > 0 }); }
    }
    xi.splice(0, xi.length, ...team);
  } else xi.push(...bench.splice(0));
  // captain: if he didn't play, the vice gets the armband
  const cap = rows.find(r => r.cap), vice = rows.find(r => r.vice);
  const capOut = cap && cap.mins === 0 && (cap.st === "done" || cap.st === "blank");
  const mult = r => r.cap ? (capOut ? 1 : (L.chip === "3xc" ? 3 : 2)) : r.vice && capOut && r.mins > 0 ? (L.chip === "3xc" ? 3 : 2) : 1;
  // Tentative subs belong in the prospective XI, but contribute no points until they have actually played.
  // All live totals and tables use this same counted set, including provisional bonus and captaincy.
  const counted = xi.filter(r => !subs.some(s => s.in === r && !s.sure));
  const contribution = r => counted.includes(r) ? r.live * mult(r) : 0;
  const total = rows.reduce((a, r) => a + contribution(r), 0) - (L.hits || 0);
  const left = xi.filter(r => r.st === "to play").length, playing = xi.filter(r => r.st === "playing").length;
  // projected before the deadline: the team as picked (captain doubled, bench out), less any hit
  const hasXp = rows.some(r => r.xp != null);
  const proj = hasXp ? rows.reduce((a, r) => a + (r.xp || 0) * r.mult, 0) - (L.hits || 0) : null;
  // field: effective ownership x live points (with provisional bonus)
  const F = D.crowd && D.crowd.gw === L.gw ? D.crowd : null, all = L.pts_all || {};
  const fieldAvg = src => src?.n > 0 && src.eo ? Object.entries(src.eo).reduce((a, [i, e]) => a + e / 100 * (all[i] || 0), 0) : null;
  // live rank: place your live season total on the sampled points-to-rank curve (log-rank interpolation)
  let rank = null;
  const C = L.rank_curve;
  if (C && C.length > 5 && L.total_before != null) {
    const T = L.total_before + total + (L.hits || 0);   // total_before already has the hit taken off
    if (T >= C[0][1]) rank = { r: C[0][0], edge: "above" };
    else if (T <= C[C.length - 1][1]) rank = { r: C[C.length - 1][0], edge: "below" };
    else for (let i = 0; i < C.length - 1; i++) {
      const [r1, p1] = C[i], [r2, p2] = C[i + 1];
      if (T <= p1 && T >= p2) { const f = p1 === p2 ? 0.5 : (p1 - T) / (p1 - p2); rank = { r: Math.round(Math.exp(Math.log(r1) + f * (Math.log(r2) - Math.log(r1)))) }; break; }
    }
  }
  // FL-078: the live points every screen shows, on FPL's basis: before hits (the hit goes in a tooltip). `total` and
  // `proj` stay after hits for the live rank and Home's net line, which say so.
  const hits = L.hits || 0, gross = total + hits, projGross = proj == null ? null : proj + hits;
  return { L, rows, xi, counted, contribution, bench: rows.filter(r => !xi.includes(r)), subs, cap, vice, capOut, mult, total, gross, projGross, hits, left, playing, rank, hasXp, proj,
    top10k: F ? fieldAvg(F.top10k) : null, near: F && F.near?.n >= 100 ? fieldAvg(F.near) : null };
}
/* FL-078: live points are shown before hits everywhere; a hit is named in a tooltip with the total after it.
   No hit (0, missing or not a number): no tooltip. */
function hitTip(hits, gross) {
  return typeof hits === "number" && hits > 0 && typeof gross === "number" ? ` title="Before the −${hits} hit: ${gross - hits} after it"` : "";
}
function livePanel({ showTeamScore = true } = {}) {
  const L = D.live; if (!L || L.finished || !L.in_play) return "";
  const s = liveState(); if (!s) return "";
  const stTxt = { done: "Finished", playing: "Playing", "to play": "Yet to play", blank: "No game" };
  const row = r => `<tr class="${s.xi.includes(r) ? "" : "lv-bench"}"><td><button data-p="${r.id}" class="pname linkish">${esc(P[r.id]?.name || r.id)}</button>${r.cap && !s.capOut ? ' <span class="pill warn">C</span>' : ""}${r.vice && s.capOut && r.mins > 0 ? ' <span class="pill warn">C (vice)</span>' : r.vice ? ' <span class="pill mut">V</span>' : ""}</td>
    <td><span class="lv-st lv-${r.st.replace(" ", "")}">${stTxt[r.st]}</span></td><td class="n">${r.mins}'</td><td class="n">${r.bps}</td><td class="n">${r.prov ? `<b class="up">+${r.prov}</b>` : r.bonus ? r.bonus : "–"}</td>${s.hasXp ? `<td class="n muted">${f1((r.xp || 0) * (s.xi.includes(r) ? s.mult(r) : 1))}</td>` : ""}<td class="n"><b>${s.xi.includes(r) ? r.live * s.mult(r) : r.live}</b></td></tr>`;
  const vs = (lbl, v) => v == null ? "" : `<div class="kpi"><span class="lbl">${lbl}</span><b>${f1(v)}</b><span class="delta ${s.gross >= v ? "up" : "down"}">you're ${f1(Math.abs(s.gross - v))} ${s.gross >= v ? "ahead" : "behind"}</span></div>`;
  const fx = L.fixtures.slice().sort((a, b) => (a.ko || "").localeCompare(b.ko || ""));
  return `<div class="panel live-panel"><div class="bar"><h2><span class="live-dot" aria-hidden="true"></span>GW${L.gw} live</h2><span class="muted">updated ${new Date(D.meta.built).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/London" })}</span></div>
    <div class="kpis" style="margin-bottom:12px">
      ${showTeamScore ? `<div class="kpi"><span class="lbl">Your live points</span><b style="font-size:32px"${hitTip(s.hits, s.gross)}>${s.gross}</b><span class="delta muted">${s.projGross != null ? `of ${f1(s.projGross)} projected · ` : ""}${s.left} yet to play · ${s.playing} playing${L.hits ? ` · −${L.hits} hit` : ""}</span></div>` : ""}
      ${s.rank && showTeamScore ? (() => { const rr = s.rank.r, b = L.rank_before, mv = b ? b - rr : 0;
        const big = n => n >= 1e6 ? (n / 1e6).toFixed(1) + "m" : n >= 1e4 ? Math.round(n / 1e3) + "k" : rankFmt(n);
        return `<div class="kpi"><span class="lbl">${term("liverank", "Live rank")} (estimate)</span><b>${s.rank.edge === "above" ? "Top " : s.rank.edge === "below" ? "Below " : "~"}${big(rr)}</b><span class="delta ${mv > 0 ? "up" : mv < 0 ? "down" : "muted"}">${b ? `${mv > 0 ? "▲" : mv < 0 ? "▼" : ""} ${big(Math.abs(mv))} from ${big(b)}` : ""}</span></div>`; })() : ""}
      ${vs("Top-10k average", s.top10k)}${vs("Managers around you", s.near)}
      ${L.average ? `<div class="kpi"><span class="lbl">Overall average</span><b>${L.average}</b><span class="delta muted">from FPL</span></div>` : ""}
    </div>
    ${s.subs.length ? `<ul class="alerts" style="margin-bottom:10px">${s.subs.map(x => `<li class="good"><span>Auto-sub: <b>${esc(P[x.in.id]?.name)}</b> on for ${esc(P[x.out.id]?.name)}${x.sure ? "" : " (if he plays)"}.</span></li>`).join("")}${s.capOut ? `<li class="warn"><span>${esc(P[s.cap.id]?.name)} didn't play: the armband passes to ${esc(P[s.vice?.id]?.name || "your vice")}.</span></li>` : ""}</ul>` : ""}
    <div class="tablebox"><table><thead><tr><th>Player</th><th>Status</th><th class="n">Mins</th><th class="n">${term("bps", "BPS")}</th><th class="n">Bonus</th>${s.hasXp ? `<th class="n">${term("xp", "xP")}</th>` : ""}<th class="n">Pts</th></tr></thead><tbody>${s.xi.map(row).join("")}${s.bench.map(row).join("")}</tbody></table></div>
    <p class="note">${s.hasXp ? "xP is what we projected for each player before the deadline, doubled for your captain like Pts. " : ""}Bonus in green is provisional: the top 3 BPS in each match as it stands. Auto-subs follow FPL's rules once a starter's game is over. The field averages use their teams from this gameweek. Updates every 10 minutes during matches (GitHub can run a few minutes late). <button class="linkish" data-v-go="rivals">Live mini-league table →</button></p></div>`;
}

/* ---------- Deadlines tab: countdown, this week's timeline, every deadline ahead ---------- */
function weekTimeline() {
  const W = D.week; if (!W) return "";
  const now = Date.now(), byTeam = {};
  (D.squad || []).forEach(s => { const t = P[s.id]?.team; if (t != null) byTeam[t] = (byTeam[t] || 0) + 1; });
  const yoursTag = ts => {
    const n = [...new Set(ts)].reduce((sum, t) => sum + (byTeam[t] || 0), 0);
    return n ? ` <span class="tag">${n} of yours</span>` : "";
  };
  const items = [[W.deadline, "deadline", `<b>GW${W.gw} deadline</b> · ${countdown(W.deadline)} left`]];
  W.price_updates.forEach(d => items.push([d, "price", `Price changes <span class="muted">(${priceUpdateTxt(d, false)})</span>`]));
  W.fixtures.forEach(([ko, h, a]) => items.push([ko, "ko", `<button data-team="${h}" class="linkish">${T[h].name}</button> v <button data-team="${a}" class="linkish">${T[a].name}</button>${yoursTag([h, a])}`]));
  W.europe.forEach(([c, d, ts]) => items.push([d + "T18:00:00Z", "eu", `${c}: ${ts.map(t => T[t]?.short).join(", ")}${yoursTag(ts)}`]));
  items.sort((x, y) => x[0].localeCompare(y[0]));
  const day = iso => new Date(iso).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "short", timeZone: "Europe/London" });
  const time = (iso, k) => k === "eu" ? "Evening" : new Date(iso).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/London" });
  let lastDay = "";
  return `<ul class="week-list">${items.filter(x => new Date(x[0]).getTime() > now - 2 * 36e5).map(([iso, k, t]) => { const d = day(iso), head = d !== lastDay ? `<li class="wk-day">${d}</li>` : ""; lastDay = d;
    return `${head}<li class="wk-${k}"><time>${time(iso, k)}</time><span>${t}</span></li>`; }).join("")}</ul>`;
}
function vDeadlines() {
  const W = D.week;
  const head = `<header class="page-title"><h1>Deadlines</h1><p>The next FPL deadline, nightly price-change times, kick-offs and European fixtures.</p></header>`;
  if (!W) return `${head}${stateView({ title: "No deadline ahead", body: "The season's deadlines will appear here once FPL publishes the next gameweek." })}`;
  const g = W.gw, nx = W.fixtures[0], ahead = (W.deadlines || []).slice(0, 8), now = Date.now();
  // Match countdown()'s floor rounding so e.g. "3d 21h" in the hero never sits above "4 days" in the table.
  // Missing or unparseable deadline date -> "–".
  const inTxt = iso => {
    if (!iso) return "–";
    const ms = new Date(iso) - now;
    if (Number.isNaN(ms)) return "–";
    if (ms < 864e5) return countdown(iso);
    const d = Math.floor(ms / 864e5);
    return `${d} day${d === 1 ? "" : "s"}`;
  };
  return `${head}<div class="grid2">
    <div style="display:grid;gap:20px;align-content:start;min-width:0">
      <div class="panel dl-hero"><span class="lbl">GW${g} deadline</span><b id="dlCount">${countdown(W.deadline)}</b><span>${ukTime(W.deadline)}</span>
        ${nx ? `<span class="muted">First kick-off ${ukTime(nx[0])}: ${T[nx[1]].name} v ${T[nx[2]].name}</span>` : ""}
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:6px"><button class="btn primary" data-howto="${g}">${howtoLabel(g)}</button><button class="btn" data-ics="1">Add all deadlines to calendar</button></div></div>
      <div class="panel"><h3>Coming up</h3><div class="tablebox"><table><thead><tr><th>Gameweek</th><th>Deadline (UK)</th><th class="n">In</th></tr></thead>
        <tbody>${ahead.map(([gw, d]) => `<tr><td>GW${gw}</td><td>${ukTime(d)}</td><td class="n">${inTxt(d)}</td></tr>`).join("")}</tbody></table></div>
        <p class="note">The calendar file adds every remaining deadline, each with reminders 24 hours and 2 hours before. Open it on your phone to import it.</p></div>
    </div>
    <div class="panel"><h3>This week</h3>${weekTimeline()}
      <p class="note">UK times. Price changes happen once a night, at about the time shown. European games are flagged for rotation risk. Tap a team for its profile.</p></div>
  </div>`;
}
// an .ics file with every remaining deadline, each with reminders 24 hours and 2 hours before
function deadlinesICS() {
  const stamp = d => new Date(d).toISOString().replace(/[-:]/g, "").replace(/\.\d+/, "");
  const ev = (D.week?.deadlines || []).map(([gw, d]) => ["BEGIN:VEVENT", `UID:fpl-lab-gw${gw}-${stamp(d)}@afg-design.github.io`, `DTSTAMP:${stamp(Date.now())}`,
    `DTSTART:${stamp(d)}`, `DTEND:${stamp(new Date(d).getTime() + 15 * 6e4)}`, `SUMMARY:FPL GW${gw} deadline`, "DESCRIPTION:https://afg-design.github.io/FPL-Lab/",
    "BEGIN:VALARM", "TRIGGER:-PT24H", "ACTION:DISPLAY", `DESCRIPTION:FPL GW${gw} deadline in 24 hours`, "END:VALARM",
    "BEGIN:VALARM", "TRIGGER:-PT2H", "ACTION:DISPLAY", `DESCRIPTION:FPL GW${gw} deadline in 2 hours`, "END:VALARM", "END:VEVENT"].join("\r\n"));
  const ics = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//FPL LAB//Deadlines//EN", "CALSCALE:GREGORIAN", ...ev, "END:VCALENDAR"].join("\r\n");
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([ics], { type: "text/calendar" })); a.download = "fpl-deadlines.ics";
  document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
}
