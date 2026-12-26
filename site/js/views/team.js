// Team view: club formations, minute share by pitch slot, likely XI, fixtures, form, set pieces and squad depth.
// Slot minutes come from slot_minutes.py (ESPN lineups) when collected. When unavailable, the page says so plainly
// instead of faking formation shares, and shows the model's Likely XI labelled as start chances rather than slot minutes.
// Season | Last 5 (S.teamWin, remembered as fpl.teamWin, default Last 5): Last 5 is the club's own last 5 finished
// matches (a blank gameweek isn't counted). When a club's Last 5 couldn't be built (a match with no date, or a summary
// from before windows existed) the toggle shows Season and says why, rather than showing season numbers as "Last 5".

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
  S.teamRole = null;
  store.set("fpl.club", S.club);
}

function slotTier(pct) {
  if (pct >= 85) return { cls: "nailed", word: "Nailed" };
  if (pct >= 60) return { cls: "regular", word: "Regular" };
  return { cls: "rotated", word: "Rotated" };
}

// Below this many minutes a slot's split rests on one or two games (e.g. a formation used once in the last 5)
const SLOT_SMALL = 180;
const SLOT_DATE = iso => new Date(iso + "T12:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "Europe/London" });

// FPL availability for a slot player, from the same status/chance/news fields as the rest of the site. Text follows
// FPL's status code: d = doubtful (its chance, or "Doubt" when FPL gives none), i injured, s suspended,
// u/n unavailable. Players ESPN lists but FPL doesn't (id null) get nothing: there's no flag to show.
function slotFlag(id) {
  const p = id && P[id];
  if (!p || p.status === "a") return null;
  const word = p.status === "d" ? (p.chance != null ? `${p.chance}%` : "Doubt")
    : p.status === "i" ? "Injured" : p.status === "s" ? "Suspended" : "Unavailable";
  // the pitch cards are narrow, so the two longest words are shortened there
  const short = { Suspended: "Banned", Unavailable: "Out" }[word] || word;
  return { word, short, cls: p.status === "d" ? "warn" : "bad", news: p.news || "FPL flag with no news given" };
}

// A match still being played is in the build's trend marked live, with no xG yet: left out of the record, the averages and
// the chart (it would count as a finished win or loss at 0.0 xG), and the page says so. A build from before the mark
// existed has no live key, so its matches all count, as they did.
const teamGames = t => (t.trend || []).filter(x => !x.live);
const teamLiveNote = t => {
  const l = (t.trend || []).filter(x => x.live);
  return l.length ? `<p class="note tm-livenote">GW${l[0].gw} v ${l.map(x => esc(T[x.opp].name)).join(", ")} hasn't finished, so it isn't counted yet.</p>` : "";
};
// a details fold that stays open when the page redraws (FOLDS, components/ui.js)
const teamFold = (id, label, body) => `<details class="tm-more" data-pfold="${id}"${typeof FOLDS !== "undefined" && FOLDS[id] ? " open" : ""}><summary>${label}</summary><div class="tm-moreb">${body}</div></details>`;

/* FL-378: each match as one column: xG created as a bar going up, xG conceded as a bar going down, on one scale, with the
   opponent's crest between them and the score below. Tap or hover a column for its figures (data-fxtip, explain.js).
   Used here and in the club profile (components/team-sheet.js). */
const XGM_SHOW = 10;
function xgMatches(games, show = XGM_SHOW) {
  const g = games.slice(-show);
  if (!g.length) return '<p class="muted">No games yet.</p>';
  const top = Math.max(2, ...g.flatMap(x => [x.xgf, x.xga]));
  const h = v => (v / top * 100).toFixed(1);
  const lines = Array.from({ length: Math.floor(top) }, (_, i) => i + 1).filter(v => top < 4 || v % 2 === 0);
  const res = x => x.gf > x.ga ? "W" : x.gf < x.ga ? "L" : "D", word = { W: "won", D: "drew", L: "lost" };
  const avg = k => (g.reduce((a, x) => a + x[k], 0) / g.length).toFixed(2);
  const zone = (k, cls) => `<div class="xgm-zone ${cls}">${lines.map(v => `<i class="xgm-line" style="--v:${h(v)}%"><small>${v}</small></i>`).join("")}<div class="xgm-row">${g.map(x => `<span><b style="height:${h(x[k])}%"></b></span>`).join("")}</div></div>`;
  const tip = x => `GW${x.gw} ${T[x.opp].name} (${x.home ? "home" : "away"}): ${word[res(x)]} ${x.gf}–${x.ga}, xG ${x.xgf.toFixed(1)}–${x.xga.toFixed(1)}`;
  return `<div class="xgm-head"><span><i class="xgm-key up"></i>xG created <b>${avg("xgf")}</b></span><span><i class="xgm-key dn"></i>xG conceded <b>${avg("xga")}</b></span><small class="muted">a game, last ${g.length} · latest on the right</small></div>
    <div class="xgm" style="--n:${g.length}" data-neartip role="img" aria-label="${esc(`xG created and conceded, match by match. ${g.map(tip).join(". ")}`)}">
      ${zone("xgf", "up")}
      <div class="xgm-row xgm-crests">${g.map(x => `<span>${badge(x.opp, 22)}</span>`).join("")}</div>
      ${zone("xga", "dn")}
      <div class="xgm-row xgm-scores">${g.map(x => `<span><b class="r-${res(x)}">${x.gf}–${x.ga}</b><small>${x.home ? "H" : "A"}</small></span>`).join("")}</div>
      <div class="xgm-row xgm-hits">${g.map(x => `<span data-fxtip="${esc(tip(x))}" title="${esc(tip(x))}"></span>`).join("")}</div>
    </div>`;
}

// att and def are the model's ratings, not goals scored so far: "rated to score 26% more than average", "about average" within 2%
const teamVsAvg = (d, verb) => `rated to ${verb} ${Math.abs(d) < 2 ? "about the average" : `${Math.abs(Math.round(d))}% ${d > 0 ? "more" : "less"} than average`}`;
// a rank out of n, counted from the nearer end: "most", "3rd-most", "2nd-fewest", "fewest"
const teamOrd = k => k + (k % 100 >= 11 && k % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][k % 10] || "th");
function rankWord(rank, n) {
  const low = n - rank + 1;
  return rank <= n / 2 ? (rank === 1 ? "most" : `${teamOrd(rank)}-most`) : (low === 1 ? "fewest" : `${teamOrd(low)}-fewest`);
}

const slotAvg = pl => pl.starts ? Math.round(pl.start_mins / pl.starts) : null;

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
      <div class="bar"><h3>Who plays where</h3><span class="pill mut">Not collected</span></div>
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

  // Window: Last 5 unless the viewer chose Season, or this club has no Last 5 (said so in the panel, not hidden)
  const l5 = sl.last5 || null;
  const wantL5 = S.teamWin !== "season";
  const isL5 = wantL5 && !!l5?.formations?.length;
  const W = isL5 ? l5 : sl;
  const l5Why = l5 ? "" : sl.last5_missing
    ? `Last 5 isn't available for ${esc(t.name)}: ${sl.last5_missing} of its matches ${sl.last5_missing === 1 ? "has" : "have"} no kickoff date yet, so the last 5 can't be picked safely. Showing the season.`
    : `Last 5 hasn't been built yet (it arrives with the next data refresh). Showing the season.`;
  const winSeg = `<div class="seg tm-win" role="group" aria-label="Minutes window">
    <button type="button" data-twin="season" aria-pressed="${!isL5}">Season</button>
    <button type="button" data-twin="last5" aria-pressed="${isL5}"${l5 ? "" : ` disabled title="Last 5 unavailable for this club"`}>Last ${l5?.matches || 5}</button>
  </div>`;
  const winText = isL5
    ? `Last ${W.matches} match${W.matches === 1 ? "" : "es"}${W.gw_from ? `, GW${W.gw_from}${W.gw_to !== W.gw_from ? `–GW${W.gw_to}` : ""}` : ""} (${SLOT_DATE(W.from)} – ${SLOT_DATE(W.to)})`
    : `Season: ${W.matches} finished match${W.matches === 1 ? "" : "es"}`;

  const forms = W.formations;
  const activeForm = forms.find(f => f.name === S.teamForm) || forms[0];
  S.teamForm = activeForm.name;

  // Group slots by grid row (1 = GK at top, max row = FWD at bottom, matching PitchView).
  // Within each row, columns run right-to-left (1 = right flank, 5 = left flank),
  // so sort col descending to display left flank on the left and right flank on the right.
  const byRow = new Map();
  activeForm.slots.forEach(s => {
    if (!byRow.has(s.row)) byRow.set(s.row, []);
    byRow.get(s.row).push(s);
  });
  const pitchRows = [...byRow.entries()]
    .sort((a, b) => a[0] - b[0])
    .map(([, list]) => list.slice().sort((a, b) => b.col - a.col));

  // Selected slot: the same role (e.g. CB-R) when the window or formation changes, else the tapped grid,
  // else the most contested slot (lowest primary share)
  let selSlot = (S.teamRole && activeForm.slots.find(s => s.role === S.teamRole)) || activeForm.slots.find(s => s.grid === S.teamSlot);
  if (!selSlot) selSlot = activeForm.slots.slice().sort((a, b) => (a.players[0]?.share_pct ?? 100) - (b.players[0]?.share_pct ?? 100))[0] || activeForm.slots[0];
  if (selSlot) { S.teamSlot = selSlot.grid; S.teamRole = selSlot.role || null; }

  // T-04 utility players in this window, by FPL id (ESPN-only players have no id and no badge)
  const util = new Map((W.utility || []).filter(u => u.id != null).map(u => [u.id, u]));
  const utilText = u => u.split.map(x => `${x.role} ${Math.round(x.pct)}%`).join(" / ");
  const utilBadge = id => util.has(id)
    ? ` <span class="pill mut tm-util" title="${esc(`Played 2+ roles (${isL5 ? "last " + W.matches : "season"}): ${utilText(util.get(id))}`)}">Utility</span>` : "";

  const formCtrl = forms.length > 1
    ? `<div class="seg tm-forms" role="group" aria-label="Starting formations used">${forms.map(f =>
        `<button type="button" data-tform="${esc(f.name)}" aria-pressed="${f.name === activeForm.name}"><span>${esc(f.name)}</span> <small>${Math.round(f.share_pct)}%</small></button>`
      ).join("")}</div>`
    : `<span class="pill mut tm-oneform">${esc(activeForm.name)} · ${activeForm.matches}/${W.matches} starts</span>`;

  // Count how many slots each player leads in this formation, so multi-slot leaders (e.g. Rice at LDM & RDM) are said in the label
  const leadCount = {};
  activeForm.slots.forEach(s => { const id = s.players[0]?.id; if (id != null) leadCount[id] = (leadCount[id] || 0) + 1; });
  // two or three with the same label (CB, CB, CB) read LCB, CB, RCB: on the pitch and in the list beside it
  const slotName = new Map();
  pitchRows.forEach(row => {
    const n = {}, seen = {};
    row.forEach(s => { n[s.label] = (n[s.label] || 0) + 1; });
    row.forEach(s => {
      const i = (seen[s.label] = (seen[s.label] || 0) + 1);
      slotName.set(s.grid, /^[LR]/.test(s.label) ? s.label : `${{ 2: ["L", "R"], 3: ["L", "", "R"] }[n[s.label]]?.[i - 1] || ""}${s.label}`);
    });
  });

  const pitchHTML = `<div class="tm-pitch" role="group" aria-label="${esc(t.name)} ${esc(activeForm.name)} minute share by pitch slot, ${isL5 ? `last ${W.matches} matches` : "season"}">
    ${pitchRows.map(row => `<div class="tm-prow">${row.map(slot => {
      const top = slot.players[0];
      const pct = top ? top.share_pct : 0;
      const extra = slot.players.length - 1;
      const on = selSlot && selSlot.grid === slot.grid;
      const owned = top?.id && MINE.has(top.id);
      const fl = slotFlag(top?.id);
      const avg = top ? slotAvg(top) : null;
      const pos = slotName.get(slot.grid);
      const multi = top?.id != null && leadCount[top.id] > 1;
      const lbl = `${pos}: ${top?.name || "–"}, ${Math.round(pct)}% of slot minutes${avg != null ? `, averages ${avg} minutes per start` : ", no starts in this slot"}${multi ? ", leads multiple slots in this shape" : ""}${fl ? `, FPL flag ${fl.word}: ${fl.news}` : ""}${top?.id && util.has(top.id) ? ", plays more than one role" : ""}${owned ? ", in your squad" : ""}${extra > 0 ? `, plus ${extra} other${extra === 1 ? "" : "s"}` : ""}`;
      return `<button type="button" class="tm-slot ${slotTier(pct).cls}${on ? " sel" : ""}${owned ? " mine" : ""}" data-tslot="${esc(slot.grid)}" aria-pressed="${on}" aria-label="${esc(lbl)}">
        <span class="tm-sl-pos">${esc(pos)}</span>
        <span class="tm-sl-name">${esc(top?.name || "–")}</span>
        ${fl ? `<span class="tm-sl-flag ${fl.cls}" title="${esc(fl.news)}">${esc(fl.short)}</span>` : ""}
        <span class="tm-sl-pct">${Math.round(pct)}%</span>
        <span class="tm-sl-bar"><i style="width:${Math.min(100, pct)}%"></i></span>
      </button>`;
    }).join("")}</div>`).join("")}
  </div>`;
  const keyHTML = `<div class="pitch-key">
    <span><i class="tm-dot nailed"></i>85%+ nailed</span>
    <span><i class="tm-dot regular"></i>60–84% regular</span>
    <span><i class="tm-dot rotated"></i>&lt;60% rotated</span>
    ${activeForm.slots.some(s => MINE.has(s.players[0]?.id)) ? "<span>White outline = in your squad</span>" : ""}
  </div>`;

  // Every position's split at a glance, keeper first like the pitch; the selected one opens its players underneath.
  // Every part carries its name; one too narrow for it shows no name rather than a cut-off one (.tm-stack in views.css).
  const splitRow = slot => {
    const on = selSlot && selSlot.grid === slot.grid, pos = slotName.get(slot.grid), top = slot.players[0], avg = top ? slotAvg(top) : null;
    const said = slot.players.map(pl => `${pl.name} ${Math.round(pl.share_pct)}%`).join(", ");
    const detail = on ? `<ol class="tm-split" aria-label="${esc(pos)} minute share breakdown">${slot.players.map(pl => {
      const known = pl.id && P[pl.id], fl = slotFlag(pl.id), av = slotAvg(pl), u = known && util.get(pl.id);
      const nameEl = known
        ? `<button type="button" data-p="${pl.id}" class="linkish">${esc(pl.name)}</button>${squadBadge(pl.id)}${utilBadge(pl.id)}`
        : `<span>${esc(pl.name)}</span> <span class="muted" style="font-size:var(--fs-xs)">(not in FPL)</span>`;
      return `<li>
        <div class="tm-bhead"><span>${nameEl}${fl ? ` <span class="pill ${fl.cls} tm-bflag" title="${esc(fl.news)}">${esc(fl.word)}</span>` : ""}</span><span class="tm-bval"><b>${pl.share_pct.toFixed(1)}%</b> <span class="muted">${pl.mins}'</span></span></div>
        <div class="tm-bsub">${pl.starts ? `${pl.starts} start${pl.starts === 1 ? "" : "s"} here · avg ${av}' per start` : "No starts here (minutes off the bench)"}${u ? ` · Utility: ${esc(utilText(u))}` : ""}</div>
        ${fl ? `<div class="tm-bsub tm-bnews">${esc(fl.news)}</div>` : ""}
      </li>`;
    }).join("")}</ol>${slot.total_mins < SLOT_SMALL ? `<p class="tm-bsub"><span class="pill warn tm-bflag">Small sample</span> Only ${rankFmt(slot.total_mins)}' in ${esc(activeForm.name)}</p>` : ""}` : "";
    return `<li class="tm-srow${on ? " on" : ""}">
      <button type="button" data-tslot="${esc(slot.grid)}" data-tsrow aria-expanded="${on}" aria-label="${esc(`${pos}: ${said}${avg != null ? `. ${top.name} averages ${avg} minutes per start` : ""}`)}">
        <span class="tm-spos">${esc(pos)}</span>
        <span class="tm-stack">${slot.players.map((pl, i) => `<i class="k${Math.min(i, 2)}" style="flex-grow:${pl.share_pct}" title="${esc(pl.name)} ${Math.round(pl.share_pct)}%"><span>${esc(pl.name)}</span></i>`).join("")}</span>
        <span class="tm-savg">${avg != null ? `${avg}'/start` : "no starts"}</span>
      </button>${detail}</li>`;
  };
  const splitsHTML = `<div class="tm-splits">
    <div class="tm-shead" aria-hidden="true"><span>Share of minutes in each position</span><span>Top player's average</span></div>
    <ul>${pitchRows.flat().map(splitRow).join("")}</ul>
  </div>`;

  const subsHTML = activeForm.tactical_subs?.length ? `<div class="tm-tactical">
      <h4>Tactical subs (out-of-position)</h4>
      <p class="note" style="margin:2px 0 8px">Subs whose natural position differed from the player replaced are kept separate so they do not distort pitch slots.</p>
      <ul class="tm-tlist">${activeForm.tactical_subs.map(ts => {
        const nm = ts.id && P[ts.id] ? `<button type="button" data-p="${ts.id}" class="linkish">${esc(ts.name)}</button>${squadBadge(ts.id)}` : esc(ts.name);
        return `<li><span>${nm} <span class="muted">(${esc(ts.pos)})</span></span><b>${ts.mins}'</b></li>`;
      }).join("")}</ul>
    </div>` : "";

  const rule = smSrc?.utility_rule || { min_pct: 15, min_mins: 90 };
  const utilHTML = util.size ? `<div class="tm-utility">
    <h4>Utility players <span class="muted" style="font-weight:500;font-size:var(--fs-xs)">${isL5 ? `last ${W.matches} matches` : "season"}</span></h4>
    <ul class="tm-tlist">${[...util.values()].map(u => `<li><span><button type="button" data-p="${u.id}" class="linkish">${esc(u.name)}</button>${squadBadge(u.id)}</span><span class="tm-usplit">${esc(utilText(u))} <span class="muted">of ${rankFmt(u.mins)}'</span></span></li>`).join("")}</ul>
    <p class="note" style="margin:6px 0 0">A second role with at least ${Math.round(rule.min_pct)}% of his slot minutes and at least ${rule.min_mins}', across all formations. Sides of a central pair and DM/CM count as one role; tactical-sub minutes don't count.</p>
  </div>` : "";

  const formRecHTML = forms.length > 1 && forms.some(f => f.rec) ? `<div class="tm-frec">
    <h4>Results by starting formation <span class="muted" style="font-weight:500;font-size:var(--fs-xs)">${isL5 ? `last ${W.matches} matches` : "season"}</span></h4>
    <div class="tablebox"><table>
      <thead><tr><th>Shape</th><th class="n">P</th><th class="n">W-D-L</th><th class="n">Goals</th><th class="n">CS</th><th class="n">xG</th><th class="n">xG/g</th></tr></thead>
      <tbody>${forms.map(f => {
        const r = f.rec;
        const on = f.name === activeForm.name;
        const partial = r && r.n < f.matches ? ` <span class="muted">(${r.n}/${f.matches})</span>` : "";
        return `<tr${on ? ' class="tm-frec-on"' : ""}><td><b>${esc(f.name)}</b>${partial}</td><td class="n">${r ? r.n : "–"}</td><td class="n">${r ? `${r.w}-${r.d}-${r.l}` : "–"}</td><td class="n">${r ? `${r.gf}–${r.ga}` : "–"}</td><td class="n">${r ? r.cs : "–"}</td><td class="n">${r ? `${r.xgf.toFixed(1)}–${r.xga.toFixed(1)}` : "–"}</td><td class="n">${r ? `${(r.xgf / r.n).toFixed(2)}–${(r.xga / r.n).toFixed(2)}` : "–"}</td></tr>`;
      }).join("")}</tbody>
    </table></div>
    <p class="note" style="margin:6px 0 0">Reflects each match's starting shape only. Small samples under 5 matches are noisy.</p>
  </div>` : "";

  const more = [formRecHTML && "results by formation", utilHTML && "utility players", subsHTML && "tactical subs"].filter(Boolean);
  return `<div class="panel">
    <div class="bar tm-sm-head">
      <div><h3>Who plays where</h3><p class="note" style="margin:2px 0 0">${winText} · tap a position to see its players</p></div>
      ${winSeg}
    </div>
    ${wantL5 && !l5 ? `<p class="verdict" style="margin:8px 0 0">${l5Why}</p>` : ""}
    <div class="tm-form-row">${formCtrl}</div>
    <div class="tm-slot-grid">${pitchHTML}${splitsHTML}</div>
    ${keyHTML}
    ${teamFold("tmform", `Details: ${[...more, "how this is counted"].join(", ")}`, `${formRecHTML}<div class="tm-morecols">${utilHTML}${subsHTML}</div>
    <p class="note" style="margin-top:12px">${esc(activeForm.name)} started ${activeForm.matches} of ${W.matches} matches (${activeForm.share_pct.toFixed(1)}%). % = share of the minutes played in that position. Formations reflect each match's starting XI shape (free feeds do not track mid-match switches). Red cards stop a slot's clock; out-of-position subs are tracked separately. Average minutes per start counts starts in that slot only, so an early injury or red card pulls it down.</p>`)}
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

  const st = teamStrength(t), tr = teamGames(t);
  const res = x => x.gf > x.ga ? "W" : x.gf < x.ga ? "L" : "D";
  const rec = tr.reduce((a, x) => { a[res(x)]++; a.gf += x.gf; a.ga += x.ga; a.xgf += x.xgf; a.xga += x.xga; return a; }, { W: 0, D: 0, L: 0, gf: 0, ga: 0, xgf: 0, xga: 0 });
  const nm = p => `<button type="button" data-p="${p.id}" class="linkish">${esc(p.name)}</button>`;
  const mine = (D.squad || []).map(s => P[s.id]).filter(p => p && p.team === tid);

  const sp = D.setpieces?.now?.[tid] || {};
  const taker = k => {
    const l = (sp[k] || []).filter(i => P[i]).map(i => {
      const fl = slotFlag(i);
      return `<li>${nm(P[i])}${fl ? ` <span class="pill ${fl.cls} tm-spflag" title="${esc(fl.news)}">${esc(fl.word)}</span>` : ""}</li>`;
    }).join("");
    return l ? `<ol>${l}</ol>` : '<p class="muted">No taker listed</p>';
  };
  // "2nd of 20": this club's place among every club, best first
  const place = (f, v = f(t)) => { const all = Object.values(T); return `${teamOrd(1 + all.filter(x => f(x) > v).length)}<small> of ${all.length}</small>`; };
  const withSp = Object.values(T).filter(x => x.sp), spN = withSp.length;
  const spRank = k => 1 + withSp.filter(x => x.sp[k] > t.sp[k]).length;
  const fx = GWS.slice(0, 6).map(g => [g, t.fx[g] || []]);
  const sw = typeof swings === "function" ? swings().filter(r => r.t.id === tid && Math.abs(r.d) > (r.kind === "att" ? 0.12 : 0.04)) : [];

  const squad = D.players
    .filter(p => p.team === tid && p.status !== "u")
    .sort((a, b) => (b.xp5 || 0) - (a.xp5 || 0) || (b.p_start || 0) - (a.p_start || 0) || b.mins - a.mins);
  const ngw = D.meta.next_gw;
  const hLen = Math.min(5, GWS.length);

  return `<header class="page-title">
      <h1>Team</h1>
      <p>Fixtures, results, who plays where, set pieces, squad and style of play.</p>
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
      <dl class="ph-stats">
        ${statBadge("Won-drawn-lost", `${rec.W}-${rec.D}-${rec.L}`, { sub: `goals ${rec.gf}–${rec.ga} · xG ${rec.xgf.toFixed(1)}–${rec.xga.toFixed(1)}` })}
        ${statBadge("Overall strength", place(x => teamStrength(x).pts), { sub: `beats an average side ${Math.round(st.win)}% of the time` })}
        ${statBadge("Attack", place(x => x.att), { sub: teamVsAvg(st.att - 100, "score") })}
        ${statBadge("Defence", place(x => -x.def), { sub: teamVsAvg((t.def - 1) * 100, "concede") })}
      </dl>
    </div>

    <div class="grid2 tm-top">
      <div class="panel">
        <h3>Next ${fx.length} fixtures</h3>
        ${fx.length ? `<div class="tablebox"><table class="tm-fx"><thead><tr><th>GW</th><th>Opponent</th><th class="n">Win</th><th class="n">xG for</th><th class="n">xG ag</th><th class="n">CS</th></tr></thead><tbody>${fx.map(([g, l]) => l.length ? l.map(x => {
          const w = wdl(x.xgf, x.xga);
          return `<tr><td>GW${g}</td><td>${fdrChip(x, { gw: g })} <span class="tm-opp">${esc(T[x.opp].name)}</span></td><td class="n">${Math.round(w.w * 100)}%</td><td class="n">${x.xgf.toFixed(1)}</td><td class="n">${x.xga.toFixed(1)}</td><td class="n">${Math.round(csChance(x.xga) * 100)}%</td></tr>`;
        }).join("") : `<tr><td>GW${g}</td><td colspan="5" class="muted">No fixture</td></tr>`).join("")}</tbody></table></div>` : '<p class="muted">No upcoming fixtures.</p>'}
        ${sw.length ? `<ul class="alerts" style="margin-top:8px">${sw.map(r => `<li class="${r.d > 0 ? "good" : "bad"}"><span>${r.kind === "att" ? "Attack" : "Defence"} fixtures turn ${r.d > 0 ? "easier" : "harder"} from GW${r.from}.</span></li>`).join("")}</ul>` : ""}
      </div>

      <div class="panel">
        <h3>Results and xG</h3>
        ${xgMatches(tr)}
        ${teamLiveNote(t)}
        ${tr.length ? teamFold("tmgames", "Every match this season", `<div class="tablebox"><table><thead><tr><th>GW</th><th>Opponent</th><th class="n">Score</th><th class="n">xG for</th><th class="n">xG ag</th></tr></thead><tbody>${tr.slice().reverse().map(x => `<tr><td>GW${x.gw}</td><td>${esc(T[x.opp].name)} (${x.home ? "H" : "A"})</td><td class="n"><b class="tm-r r-${res(x)}">${res(x)}</b> ${x.gf}–${x.ga}</td><td class="n">${x.xgf.toFixed(1)}</td><td class="n">${x.xga.toFixed(1)}</td></tr>`).join("")}</tbody></table></div>`) : ""}
      </div>
    </div>

    ${slotMinutesHTML(t)}

    <div class="panel">
      <h3>Set pieces</h3>
      <div class="brk tm-sp-grid">
        <div><span>Penalties</span>${taker("pen")}</div>
        <div><span>Corners</span>${taker("cor")}</div>
        <div><span>Free kicks</span>${taker("fk")}</div>
        ${t.sp ? `<div><span>Set-piece xG a match</span><dl><div><dt>For</dt><dd><b>${t.sp.for.toFixed(2)}</b> ${rankWord(spRank("for"), spN)}</dd></div><div><dt>Against</dt><dd><b>${t.sp.against.toFixed(2)}</b> ${rankWord(spRank("against"), spN)}</dd></div></dl></div>` : ""}
      </div>
    </div>

    <div class="panel">
      <div class="bar"><h3>Squad &amp; FPL picks</h3><span class="muted" style="font-size:var(--fs-xs)">${squad.length} available players · sorted by ${hLen ? `xP next ${hLen}` : "start chance"}</span></div>
      <div class="tablebox">
        <table class="tm-squad-tbl">
          <thead><tr><th class="sticky-col">Player</th><th class="tm-pos">Pos</th><th class="n">£m</th>${ngw ? `<th class="n">GW${ngw} xP</th>` : ""}${hLen ? `<th class="n">xP next ${hLen}</th>` : ""}<th class="n">Start %</th><th class="n">Nailed</th><th class="n">Mins</th></tr></thead>
          <tbody>${squad.map(p => `<tr class="${MINE.has(p.id) ? "mine" : ""}">
            <td class="sticky-col">${nm(p)}${squadBadge(p.id)}${p.status !== "a" ? ` <span class="pill ${p.status === "d" ? "warn" : "bad"}">${fplChance(p.chance)}</span>` : ""}${p.pos !== "GKP" && ngw ? ` <span data-sty-pid="${p.id}" data-sty-gw="${ngw}"></span>` : ""}${p.pos !== "GKP" ? ` <span data-rs-pid="${p.id}"></span>` : ""}</td>
            <td class="tm-pos"><span class="pos pos-${p.pos}">${p.pos}</span></td>
            <td class="n">${p.price.toFixed(1)}</td>
            ${ngw ? `<td class="n">${f1(xpg(p.id, ngw))}</td>` : ""}
            ${hLen ? `<td class="n"><b>${f1(p.xp5)}</b></td>` : ""}
            <td class="n">${Math.round((p.p_start ?? 0) * 100)}%</td>
            <td class="n">${nailedPill(p)}</td>
            <td class="n">${rankFmt(p.mins)}</td>
          </tr>`).join("")}</tbody>
        </table>
      </div>
    </div>

    <div class="panel" id="tmStyles" data-tid="${tid}"><div class="bar"><h3>Style of play <span class="pill mut">Beta</span></h3></div><p class="note">Loading…</p></div>`;
}
