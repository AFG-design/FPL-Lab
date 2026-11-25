// Team view: club formations, minute share by pitch slot, likely XI, fixtures, form, set pieces and squad depth.
// Slot minutes come from slot_minutes.py (ESPN public API) when collected. When unavailable (e.g. not collected
// yet or ESPN unreachable), the page says so plainly instead of faking formation shares, and shows the model's Likely XI labelled
// as start chances rather than slot minutes.

function teamDefaultId() {
  const saved = store.get("fpl.club");
  if (saved && T[saved]) return +saved;
  // Default to the club with the most players in your squad, then alphabetically
  const counts = {};
  (D.squad || []).forEach(s => { const p = P[s.id]; if (p) counts[p.team] = (counts[p.team] || 0) + 1; });
  const ranked = Object.values(T).sort((a, b) => (counts[b.id] || 0) - (counts[a.id] || 0) || a.name.localeCompare(b.name));
  return ranked[0]?.id || 1;
}

function teamSelectClub(tid) {
  if (!T[tid]) return;
  S.club = +tid;
  S.teamForm = null;
  S.teamSlot = null;
  store.set("fpl.club", S.club);
}

function slotTier(pct) {
  if (pct >= 85) return { cls: "nailed", word: "Nailed" };
  if (pct >= 60) return { cls: "regular", word: "Regular" };
  return { cls: "rotated", word: "Rotated" };
}

function slotMinutesHTML(t) {
  const sl = t.slots;
  const smSrc = D.sources?.slot_minutes;
  if (!sl || !sl.formations?.length) {
    const why = smSrc?.ok === false
      ? "The slot-minutes file was unreadable in this build, so formation splits are omitted."
      : smSrc?.error?.message
        ? `Last slot-minutes refresh failed (${esc(smSrc.error.message)}).`
        : "Slot minutes have not been collected yet. Run Refresh to load formations and minute share by pitch slot from ESPN match lineups.";
    const xi = likelyXI(t.id);
    const rows = ["GKP", "DEF", "MID", "FWD"].map(pos => [pos, xi.filter(p => p.pos === pos)]);
    return `<div class="panel">
      <div class="bar"><h3>Formations &amp; minute share by slot</h3><span class="pill mut">Not collected</span></div>
      <p class="verdict" style="margin-top:0">${why}</p>
      <div class="tm-likely">
        <div class="bar" style="margin-top:12px"><h4>Model likely XI</h4><span class="muted" style="font-size:var(--fs-xs)">Start chance from model (not slot minutes)</span></div>
        <dl class="xi-lines">${rows.map(([pos, ps]) => `<dt>${pos}</dt><dd>${ps.map(p => {
          const pct = Math.round((p.p_start ?? 0) * 100);
          return `<button data-p="${p.id}" class="linkish">${esc(p.name)}</button>${squadBadge(p.id)} <span class="muted">${pct}%</span>${p.status !== "a" ? ` <span class="pill ${p.status === "d" ? "warn" : "bad"}">${fplChance(p.chance)}</span>` : ""}`;
        }).join(", ") || '<span class="muted">–</span>'}</dd>`).join("")}</dl>
        <p class="note">From the model's start chances (recent starts, minutes and FPL flags), not press-conference news or positional slot logs.</p>
      </div>
    </div>`;
  }

  const forms = sl.formations;
  const activeForm = forms.find(f => f.name === S.teamForm) || forms[0];
  S.teamForm = activeForm.name;

  // Group slots by grid row (1 = GK at top, max row = FWD at bottom, matching PitchView).
  // Within each row, slot_minutes.py orders columns right-to-left (1 = right flank, N = left flank),
  // so sort col descending to display left flank on the left and right flank on the right.
  const byRow = new Map();
  activeForm.slots.forEach(s => {
    if (!byRow.has(s.row)) byRow.set(s.row, []);
    byRow.get(s.row).push(s);
  });
  const pitchRows = [...byRow.entries()]
    .sort((a, b) => a[0] - b[0])
    .map(([, list]) => list.slice().sort((a, b) => b.col - a.col));

  // Default selected slot: first contested/rotated slot (<85% primary share), or first slot
  let selSlot = activeForm.slots.find(s => s.grid === S.teamSlot);
  if (!selSlot) {
    selSlot = activeForm.slots.slice().sort((a, b) => (a.players[0]?.share_pct ?? 100) - (b.players[0]?.share_pct ?? 100))[0] || activeForm.slots[0];
    if (selSlot) S.teamSlot = selSlot.grid;
  }

  const formCtrl = forms.length > 1
    ? `<div class="seg tm-forms" role="group" aria-label="Starting formations used">${forms.map(f =>
        `<button type="button" data-tform="${esc(f.name)}" aria-pressed="${f.name === activeForm.name}"><span>${esc(f.name)}</span> <small>${Math.round(f.share_pct)}%</small></button>`
      ).join("")}</div>`
    : `<span class="pill mut tm-oneform">${esc(activeForm.name)} · ${activeForm.matches}/${sl.matches} starts</span>`;

  const pitchHTML = `<div class="tm-pitch" role="group" aria-label="${esc(t.name)} ${esc(activeForm.name)} minute share by pitch slot">
    ${pitchRows.map(row => `<div class="tm-prow">${row.map(slot => {
      const top = slot.players[0];
      const pct = top ? top.share_pct : 0;
      const tier = slotTier(pct);
      const extra = slot.players.length - 1;
      const on = selSlot && selSlot.grid === slot.grid;
      const owned = top?.id && MINE.has(top.id);
      return `<button type="button" class="tm-slot ${tier.cls}${on ? " sel" : ""}${owned ? " mine" : ""}" data-tslot="${esc(slot.grid)}" aria-pressed="${on}" aria-label="${esc(`${slot.label}: ${top?.name || "–"}, ${Math.round(pct)}% of slot minutes${extra > 0 ? `, plus ${extra} other${extra === 1 ? "" : "s"}` : ""}`)}">
        <span class="tm-sl-pos">${esc(slot.label)}${extra > 0 ? ` <span class="tm-sl-more">+${extra}</span>` : ""}</span>
        <span class="tm-sl-name">${esc(top?.name || "–")}</span>
        <span class="tm-sl-pct">${Math.round(pct)}%</span>
      </button>`;
    }).join("")}</div>`).join("")}
  </div>
  <div class="pitch-key">
    <span><i class="tm-dot nailed"></i>85%+ nailed</span>
    <span><i class="tm-dot regular"></i>60–84% regular</span>
    <span><i class="tm-dot rotated"></i>&lt;60% rotated</span>
    <span>Tap any slot for its full split</span>
  </div>`;

  const drillHTML = selSlot ? `<div class="tm-drill">
    <div class="bar"><h4>${esc(selSlot.label)} slot</h4><span class="muted" style="font-size:var(--fs-xs)">${selSlot.total_mins}' in ${esc(activeForm.name)}</span></div>
    <ol class="tm-bars" aria-label="${esc(selSlot.label)} minute share breakdown">${selSlot.players.map(pl => {
      const nameEl = pl.id && P[pl.id]
        ? `<button type="button" data-p="${pl.id}" class="linkish">${esc(pl.name)}</button>${squadBadge(pl.id)}`
        : `<span>${esc(pl.name)}</span> <span class="muted" style="font-size:var(--fs-xs)">(not in FPL)</span>`;
      const tier = slotTier(pl.share_pct);
      return `<li class="${pl.id && MINE.has(pl.id) ? "mine" : ""}">
        <div class="tm-bhead"><span>${nameEl}</span><span class="tm-bval"><b>${pl.share_pct.toFixed(1)}%</b> <span class="muted">${pl.mins}'</span></span></div>
        <div class="tm-btrack"><span class="tm-bfill ${tier.cls}" style="width:${Math.min(100, pl.share_pct)}%"></span></div>
      </li>`;
    }).join("")}</ol>
    ${activeForm.tactical_subs?.length ? `<div class="tm-tactical">
      <h4>Tactical subs (out-of-position)</h4>
      <p class="note" style="margin:2px 0 8px">Subs whose natural position differed from the player replaced are kept separate so they do not distort pitch slots.</p>
      <ul class="tm-tlist">${activeForm.tactical_subs.map(ts => {
        const nm = ts.id && P[ts.id] ? `<button type="button" data-p="${ts.id}" class="linkish">${esc(ts.name)}</button>${squadBadge(ts.id)}` : esc(ts.name);
        return `<li><span>${nm} <span class="muted">(${esc(ts.pos)})</span></span><b>${ts.mins}'</b></li>`;
      }).join("")}</ul>
    </div>` : ""}
  </div>` : "";

  return `<div class="panel">
    <div class="bar">
      <div><h3>Formations &amp; minute share by slot</h3><p class="note" style="margin:2px 0 0">${sl.matches} finished match${sl.matches === 1 ? "" : "es"} (${sl.total_mins}' total) · ${esc(activeForm.name)} started ${activeForm.matches} time${activeForm.matches === 1 ? "" : "s"} (${activeForm.share_pct.toFixed(1)}%)</p></div>
      ${formCtrl}
    </div>
    <div class="tm-slot-grid">
      <div class="tm-pitch-col">${pitchHTML}</div>
      ${drillHTML}
    </div>
    <p class="note" style="margin-top:10px">Formations reflect each match's starting XI shape (free feeds do not track mid-match switches). Red cards stop a slot's clock; out-of-position subs are tracked separately.</p>
  </div>`;
}

function vTeam() {
  if (!S.club || !T[S.club]) S.club = teamDefaultId();
  const tid = S.club;
  const t = T[tid];
  if (!t) return stateView({ kind: "empty", title: "No club data", body: "Club data is not available in this build." });

  const clubs = Object.values(T).sort((a, b) => a.name.localeCompare(b.name));
  const ownedByClub = {};
  (D.squad || []).forEach(s => { const p = P[s.id]; if (p) ownedByClub[p.team] = (ownedByClub[p.team] || 0) + 1; });

  const st = teamStrength(t), tr = t.trend || [], last = tr.slice(-6);
  const res = x => x.gf > x.ga ? "W" : x.gf < x.ga ? "L" : "D";
  const rec = tr.reduce((a, x) => { a[res(x)]++; a.gf += x.gf; a.ga += x.ga; a.xgf += x.xgf; a.xga += x.xga; return a; }, { W: 0, D: 0, L: 0, gf: 0, ga: 0, xgf: 0, xga: 0 });
  const nm = p => `<button type="button" data-p="${p.id}" class="linkish">${esc(p.name)}</button>`;
  const mine = (D.squad || []).map(s => P[s.id]).filter(p => p && p.team === tid);

  const sp = D.setpieces?.now?.[tid] || {};
  const taker = k => (sp[k] || []).filter(i => P[i]).map(i => nm(P[i])).join(", ") || '<span class="muted">–</span>';
  const fx = GWS.slice(0, 6).map(g => [g, t.fx[g] || []]);
  const sw = typeof swings === "function" ? swings().filter(r => r.t.id === tid && Math.abs(r.d) > (r.kind === "att" ? 0.12 : 0.04)) : [];

  const squad = D.players
    .filter(p => p.team === tid && p.status !== "u")
    .sort((a, b) => (b.xp5 || 0) - (a.xp5 || 0) || (b.p_start || 0) - (a.p_start || 0) || b.mins - a.mins);
  const ngw = D.meta.next_gw;
  const hLen = Math.min(5, GWS.length);

  return `<header class="page-title">
      <h1>Team</h1>
      <p>Starting formations, minute share by slot, fixtures, set pieces and squad depth.</p>
    </header>

    <div class="tm-picker">
      <div class="tm-pick-mobile">
        <label class="tm-pick-lbl" for="clubSelect">Club</label>
        <select id="clubSelect" class="sel" data-club-sel aria-label="Select Premier League club">
          ${clubs.map(c => `<option value="${c.id}" ${c.id === tid ? "selected" : ""}>${esc(c.name)}${ownedByClub[c.id] ? ` (${ownedByClub[c.id]} in squad)` : ""}</option>`).join("")}
        </select>
      </div>
      <div class="tm-chips" role="group" aria-label="Select Premier League club">
        ${clubs.map(c => `<button type="button" class="tm-chip${c.id === tid ? " on" : ""}${ownedByClub[c.id] ? " has-mine" : ""}" data-club="${c.id}" aria-pressed="${c.id === tid}" title="${esc(c.name)}">${badge(c.id, 18)}<span>${esc(c.short)}</span></button>`).join("")}
      </div>
    </div>

    <div class="panel tm-hero">
      <div class="tm-hero-id">
        ${badge(tid, 40)}
        <div>
          <h2>${esc(t.name)}</h2>
          <p class="muted" style="margin:2px 0 0;font-size:var(--fs-sm)">${mine.length ? `You own ${mine.map(nm).join(", ")}` : "No players in your squad"}</p>
        </div>
      </div>
      <dl class="ph-stats" style="margin-top:12px">
        ${statBadge("Record", `${rec.W}-${rec.D}-${rec.L}`, { sub: `goals ${rec.gf}–${rec.ga} · xG ${rec.xgf.toFixed(1)}–${rec.xga.toFixed(1)}` })}
        ${statBadge("Strength", Math.round(st.pts) + "%", { sub: `win vs average ${Math.round(st.win)}%` })}
        ${statBadge("Attack", Math.round(st.att) + "%", { sub: "goals vs league average" })}
        ${statBadge("Defence", Math.round(st.def) + "%", { sub: "100% = average" })}
      </dl>
    </div>

    ${slotMinutesHTML(t)}

    <div class="grid2" style="margin-top:var(--gap)">
      <div class="panel">
        <h3>Next ${fx.length} fixtures</h3>
        ${fx.length ? `<div class="tablebox"><table><thead><tr><th>GW</th><th>Opponent</th><th class="n">Win</th><th class="n">xG for</th><th class="n">xG ag</th><th class="n">CS</th></tr></thead><tbody>${fx.map(([g, l]) => l.length ? l.map(x => {
          const w = wdl(x.xgf, x.xga);
          return `<tr><td>GW${g}</td><td>${fdrChip(x, { gw: g })} ${esc(T[x.opp].name)}</td><td class="n">${Math.round(w.w * 100)}%</td><td class="n">${x.xgf.toFixed(1)}</td><td class="n">${x.xga.toFixed(1)}</td><td class="n">${Math.round(csChance(x.xga) * 100)}%</td></tr>`;
        }).join("") : `<tr><td>GW${g}</td><td colspan="5" class="muted">No fixture</td></tr>`).join("")}</tbody></table></div>` : '<p class="muted">No upcoming fixtures.</p>'}
        ${sw.length ? `<ul class="alerts" style="margin-top:8px">${sw.map(r => `<li class="${r.d > 0 ? "good" : "bad"}"><span>${r.kind === "att" ? "Attack" : "Defence"} fixtures turn ${r.d > 0 ? "easier" : "harder"} from GW${r.from}.</span></li>`).join("")}</ul>` : ""}
      </div>

      <div class="panel">
        <h3>Recent results &amp; xG trend</h3>
        <div class="tm-res">${last.slice().reverse().map(x => `<div class="r-${res(x)}"><b>${res(x)}</b><span>${x.home ? T[x.opp].short : T[x.opp].short.toLowerCase()} ${x.gf}–${x.ga}</span><small>xG ${x.xgf.toFixed(1)}–${x.xga.toFixed(1)}</small></div>`).join("") || '<p class="muted">No games yet.</p>'}</div>
        ${tr.length >= 3 ? `<div class="legend" style="margin-top:10px"><span><i class="s1"></i>xG for</span><span><i class="s4"></i>xG against</span></div>${lineChart([{ cls: "s1", vals: tr.map(x => x.xgf) }, { cls: "s4", vals: tr.map(x => x.xga) }], tr.map(x => x.home ? T[x.opp].short : T[x.opp].short.toLowerCase()), { h: 150, yfmt: v => v.toFixed(1) })}` : ""}
      </div>
    </div>

    <div class="panel" style="margin-top:var(--gap)">
      <h3>Set pieces</h3>
      <div class="brk">
        <div><span>Penalties</span><b style="font-size:var(--fs-sm)">${taker("pen")}</b></div>
        <div><span>Corners</span><b style="font-size:var(--fs-sm)">${taker("cor")}</b></div>
        <div><span>Free kicks</span><b style="font-size:var(--fs-sm)">${taker("fk")}</b></div>
        ${t.sp ? `<div><span>Set-piece xG for / against</span><b>${t.sp.for.toFixed(2)} / ${t.sp.against.toFixed(2)}</b></div>` : ""}
      </div>
    </div>

    <div class="panel" style="margin-top:var(--gap)">
      <div class="bar"><h3>Squad &amp; FPL picks</h3><span class="muted" style="font-size:var(--fs-xs)">${squad.length} available players · sorted by ${hLen ? `${hLen}-GW xP` : "start chance"}</span></div>
      <div class="tablebox">
        <table>
          <thead><tr><th>Player</th><th>Pos</th><th class="n">£m</th><th class="n">Mins</th><th class="n">Start %</th><th class="n">Nailed</th>${ngw ? `<th class="n">GW${ngw} xP</th>` : ""}${hLen ? `<th class="n">${hLen} GWs xP</th>` : ""}</tr></thead>
          <tbody>${squad.map(p => `<tr class="${MINE.has(p.id) ? "mine" : ""}">
            <td>${nm(p)}${squadBadge(p.id)}${p.status !== "a" ? ` <span class="pill ${p.status === "d" ? "warn" : "bad"}">${fplChance(p.chance)}</span>` : ""}</td>
            <td><span class="pos pos-${p.pos}">${p.pos}</span></td>
            <td class="n">${p.price.toFixed(1)}</td>
            <td class="n">${p.mins}</td>
            <td class="n">${Math.round((p.p_start ?? 0) * 100)}%</td>
            <td class="n">${nailedPill(p)}</td>
            ${ngw ? `<td class="n">${f1(xpg(p.id, ngw))}</td>` : ""}
            ${hLen ? `<td class="n"><b>${f1(p.xp5)}</b></td>` : ""}
          </tr>`).join("")}</tbody>
        </table>
      </div>
    </div>`;
}
