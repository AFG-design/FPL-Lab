// Chips.
/* ---------- Chips ---------- */
function vChips() {
  const g = D.meta.next_gw;
  const chipCard = c => `<div class="chip ${c.used ? "used" : ""}"><h3>${c.name}</h3><span class="muted">GW${c.from}–${c.to}</span><div style="margin-top:6px">${c.used ? `<span class="pill mut">Used GW${c.used}</span>` : c.available && c.from > g ? `<span class="pill mut">Unlocks GW${c.from}</span>` : c.available ? `<span class="pill good">Available</span>` : `<span class="pill bad">Expired</span>`}</div></div>`;
  // FL-143: first-half and second-half chips apart, with the GW20 renewal between them
  const half1 = D.chips.filter(c => c.to <= 19), half2 = D.chips.filter(c => c.to > 19);
  // FL-346: once every first-half chip is played or expired, that half is one line, so the chips you still hold come first
  const done1 = half1.length > 0 && half2.length > 0 && half1.every(c => c.used || !c.available);
  const doneLine = done1 ? `<dl class="chips-done"><dt>First set</dt>${half1.map(c => `<dd><b>${c.name}</b> ${c.used ? `used GW${c.used}` : `expired GW${c.to}`}</dd>`).join("")}</dl>` : "";
  const chips = (done1 ? "" : half1.map(chipCard).join("")) + (!done1 && half1.length && half2.length ? `<div class="chip-divider" role="separator"><span>Chips renew at GW20</span></div>` : "") + half2.map(chipCard).join("");
  const rows = (D.gw_info || []).map(r => `<tr><td>GW${r.gw}</td><td class="n">${r.squad_playing}/15</td><td class="n">${f1(r.bench_xp)}</td><td>${esc(P[r.tc_player]?.name || "–")}</td><td class="n">${f1(r.tc_xp * 3)}</td></tr>`).join("");
  const dgw = D.season_gws.filter(r => r.gw >= g && (r.doubles.length || r.blanks.length));
  return `<header class="page-title"><h1>Chips</h1><p>When to play each chip, and what yours earned.</p></header>
    ${chipCoach(g)}
    <div class="chips">${chips}</div>
    ${doneLine}
    ${cupBlanks(g)}
    ${benchBoostCompare()}
    ${chipLedger()}
    <div class="panel chips-panel"><h3>If you roll this week: next ${(D.gw_info || []).length} gameweeks</h3><div class="tablebox"><table><thead><tr><th>GW</th><th class="n">Playing</th><th class="n">Bench xP</th><th>Best captain</th><th class="n">TC xP</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p class="note">From the Roll plan: no transfers this week, then the moves it plans later, so a later week can include players you don't own yet.</p>
    <p class="note">${dgw.length ? `Known blanks/doubles: ${dgw.map(r => `GW${r.gw}${r.doubles.length ? " double: " + r.doubles.join(", ") : ""}${r.blanks.length ? " blank: " + r.blanks.join(", ") : ""}`).join("; ")}.` : "No blank or double gameweeks are scheduled yet. This updates automatically when the fixture list changes."}</p></div>`;
}

/* FL-358: chances that a cup weekend moves a league match (cup_blanks.py): a forecast, never the fixture list. Only
   weekends still to come. Your players = your current squad. Missing: not collected, unreadable, a failed update (the
   last forecast is shown with its date) and a weekend that can't be worked out yet are each said. Once FPL moves the
   matches itself, that weekend drops out here and shows under "Known blanks/doubles". */
const CUP_MIN = 0.05;
function cupBlanks(g) {
  const C = D.cup_blanks || {}, M = C.meta || {}, W = (C.weekends || []).filter(w => w.gw >= g && w.matches.some(m => m.p >= CUP_MIN));
  const mine = m => (D.squad || []).map(s => P[s.id]).filter(p => p && (p.team === m.h || p.team === m.a)).map(p => esc(p.name)).join(", ");
  const pct = p => p >= 0.995 ? "Certain" : `${Math.min(99, Math.round(p * 100))}%`;
  const week = w => {
    const rows = w.matches.filter(m => m.p >= CUP_MIN).map(m => `<tr><td class="cup-match">${esc(D.teams[m.h].name)} v ${esc(D.teams[m.a].name)}${mine(m) ? `<br><small class="muted">Your players: ${mine(m)}</small>` : ""}</td><td class="n"><b>${pct(m.p)}</b></td></tr>`).join("");
    return `<h4>GW${w.gw}: ${esc(w.name)}, ${new Date(`${w.date}T12:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long" })}</h4>
      <div class="tablebox"><table><thead><tr><th>League match</th><th class="n">Chance it moves</th></tr></thead><tbody>${rows}</tbody></table></div>`;
  };
  const gone = !C.meta || C.ok == null ? "Not collected yet." : C.ok === false ? "The forecast couldn't be read, so none is shown." : "";
  const notes = [
    ...(M.missing || []).map(m => `Not included: ${esc(m)}.`),
    M.error ? `The last update failed, so this is the forecast from ${M.built ? ukTime(M.built) : "an earlier run"}.` : "",
  ].filter(Boolean).join(" ");
  if (!gone && !W.length && !notes) return "";
  return `<div class="panel chips-panel"><h3>Likely blanks before FPL confirms them (forecast)</h3>
    ${gone ? `<p class="note">${gone}</p>` : W.map(week).join("")}
    ${notes ? `<p class="note">${notes}</p>` : ""}
    ${W.length ? `<p class="note">If a club is in that weekend's cup match, its league match moves: both clubs blank that gameweek and double in another. FPL hasn't said which. In 2024/25 and 2025/26, the matches moved for the FA Cup semi-finals went to the gameweek before. The chances come from club strength and the cup draws so far. FA Cup chances are rough until the quarter-final draw. Projected points and your plan don't use this.</p>` : ""}</div>`;
}

/* FL-364: the Chip Coach (chip_coach.py, D.chip_coach): play or hold each chip in GW g, one chip a week at most. "Gain now"
   is the chip's projected gain this week, "Wait for" the hold value it has to beat (FL-367: or the Wildcard or
   gameweek a Bench Boost goes with); both come from the build and
   start from the recommended plan, not from changes you make in the Planner. Missing: no squad or next gameweek, no plan,
   or no team found for a Wildcard or Free Hit is said, never filled in. */
const COACH_GAIN = { wildcard: "your new squad over the plan, against the plan without it", freehit: "a one-week team, against your team this week",
  bboost: "your bench's projected points", "3xc": "your captain's points once more" };
const COACH_LATER = { big: "4 or more", some: "2 or 3" };
const coachName = r => (D.chips.find(c => c.key === r.key) || {}).name || r.key;
function coachWhy(r, g) {
  const n = r.to - g;
  if (r.state === "locked") return `Unlocks in GW${r.from}.`;
  if (r.state === "early") return `Weighed from GW${r.opens}: a new set of chips gets two weeks before its Wildcard.`;
  if (r.state === "blocked") return "You played a Free Hit last gameweek, and FPL doesn't allow two in a row.";
  if (r.state === "no_team") return "No team could be worked out in this update, so there's no advice.";
  if (r.forced) return r.state === "play" ? `Use it now or lose a chip: they expire after GW${r.to}.` : `Another chip comes first. Expires after GW${r.to}.`;
  if (r.waits) return "Goes with your Wildcard, which builds a bench for it.";
  if (r.best_gw) return r.state === "play" ? "Your bench is at its best this week." : `Your bench looks better in GW${r.best_gw}.`;
  if (r.bb_gw && r.state === "play") return `${r.pair ? "Counted together with" : "Followed by"} your Bench Boost in GW${r.bb_gw}.`;
  if (r.pair) return `Counted with a Bench Boost in GW${r.bb_gw}.`;
  if (r.later) return `${COACH_LATER[r.later]} clubs have a ${r.key === "freehit" ? "blank" : "double"} confirmed later.`;
  return n ? "" : "Last gameweek for this chip.";
}
// the chip's team beside what goes in "lead"; moves are paired by position (a legal 15 always swaps like for like)
function coachTeam(r, g, lead = "") {
  const t = r.team, by = ids => ["GKP", "DEF", "MID", "FWD"].flatMap(p => ids.filter(i => P[i]?.pos === p)), ins = by(t.in), outs = by(t.out);
  const moves = outs.map((o, k) => `<tr><td>${esc(P[o].name)}</td><td><b>${esc(P[ins[k]].name)}</b></td></tr>`).join("");
  return `<div class="coach-cols"><div>${lead}
      <p class="note"><b>${f1(t.xp)} xP</b> in GW${g}, with ${money(t.bank)} left in the bank.${moves ? "" : " It's the squad you already have."}</p>
      ${moves ? `<div class="tablebox"><table class="coach-moves"><thead><tr><th>Out (${outs.length})</th><th>In</th></tr></thead><tbody>${moves}</tbody></table></div>` : ""}</div>
    <div>${pitch(t.xi, t.bench, g, { cap: t.captain, vice: t.vice, fresh: new Set(t.in), keyFold: true })}</div></div>`;
}
function chipCoach(g) {
  const C = D.chip_coach, noWeeks = !(D.gw_info || []).length;
  const panel = (title, body) => `<section class="panel chips-panel coach"><div class="bar"><h2>Chip Coach</h2>${g ? `<span class="tag">GW${g}</span>` : ""}</div><p class="coach-say">${title}</p>${body}</section>`;
  if (!C) return panel("No advice yet", `<p class="note">There's no squad or no next gameweek to work from.</p>`);
  if (C.missing || noWeeks) return panel("No advice this update", `<p class="note">No projection for the best week yet: ${esc(C.missing || "no plan for the next gameweeks")}. It comes back once a plan can be worked out.</p>`);
  const open = C.rows.filter(r => r.state !== "locked"), locked = C.rows.filter(r => r.state === "locked"), play = open.find(r => r.state === "play");
  if (!open.length) return panel("No chip to play this week", `<p class="note">${locked.length ? `Your next ${locked.length} unlock in GW${Math.min(...locked.map(r => r.from))}. From then on, each one is weighed here before every deadline.` : "You've played every chip this season."}</p>`);
  const row = r => `<tr${r === play ? ' class="on"' : ""}><td><b>${coachName(r)}</b> <span class="pill ${r === play ? "good" : "mut"}">${r === play ? "Play" : "Hold"}</span>${coachWhy(r, g) ? `<small class="muted">${coachWhy(r, g)}</small>` : ""}</td><td class="n">${r.gain == null ? "–" : `<b>${sgn(r.gain)}</b>`}</td><td class="n">${r.waits ? "Wildcard" : r.best_gw ? (r.state === "play" ? "–" : `GW${r.best_gw}`) : r.hold == null ? "–" : r.forced ? "Expires" : f1(r.hold)}</td></tr>`;
  const left = Math.min(...open.map(r => r.to)) - g;
  const say = play ? `Play your ${coachName(play)} in GW${g}` : `Hold your chip${open.length === 1 ? "" : "s"} this week`;
  const sub = play ? (play.forced ? `Projected gain: ${sgn(play.gain)} points. ${coachWhy(play, g)}` : play.best_gw ? `Projected gain: ${sgn(play.gain)} points. ${coachWhy(play, g)}` : `Projected gain: ${sgn(play.gain)} points, more than the ${f1(play.hold)} worth waiting for.${play.bb_gw ? ` ${coachWhy(play, g)}` : ""}`) : `None gains enough yet to beat waiting for a better week${left > 0 ? `: ${left} more gameweek${left === 1 ? "" : "s"} to use ${open.length === 1 ? "it" : "them"}` : ""}.`;
  const teams = open.filter(r => r.team && r !== play).map(r => `<details class="coach-team"><summary>Best ${coachName(r)} team if you played it now</summary>${coachTeam(r, g)}</details>`).join("");
  const lead = `<p class="verdict">${sub}</p>
    <div class="tablebox"><table><thead><tr><th>Chip</th><th class="n">Gain now</th><th class="n">Wait for</th></tr></thead><tbody>${open.map(row).join("")}</tbody></table></div>
    ${play ? `<button class="btn primary" data-chipplan="${play.key}:${g}${play.bb_gw ? `,bboost:${play.bb_gw}` : ""}">Open it in the Planner</button>` : ""}`;
  return panel(say, `${play?.team ? coachTeam(play, g, `${lead}<h3 class="coach-h">Your ${coachName(play)} team</h3>`) : lead}
    <details class="coach-more"><summary>Details</summary>${chipBestWeeks(g)}${teams}
      <ul class="note">${open.map(r => `<li>${coachName(r)}: ${COACH_GAIN[r.key]}.</li>`).join("")}</ul>
      <p class="note">All points are projected. "Wait for" is the gain a chip needs before playing it beats keeping it, or for a Bench Boost, the Wildcard or gameweek it goes with. Waiting is worth more while more gameweeks are left, or when FPL has confirmed a big double or blank; the cup forecast below isn't used. Replaying GW20–38 of the last two seasons, chip rules like these added about 69 points a season over playing no chips at all. Playing the Bench Boost soon after the Wildcard, as here, added about 14 more a season, over the last three. It starts from the recommended plan for this team, so changes you make in the Planner don't move it. The Planner works a new team out again and can also plan later moves, so a player or two may differ.</p></details>`);
}

/* FL-143: Bench Boost and Triple Captain, this week v the best week in the plan (xP from the Roll plan's weeks,
   D.gw_info): the bench's xP, or the extra captain xP. Neither open this half, or no plan weeks before it expires: nothing. */
function chipBestWeeks(g) {
  const W = D.gw_info || [];
  const rows = D.chips.filter(c => c.available && c.from <= g && g <= c.to && (c.key === "bboost" || c.key === "3xc")).map(c => {
    const inHalf = W.filter(w => w.gw >= c.from && w.gw <= c.to), val = c.key === "bboost" ? w => w.bench_xp : w => w.tc_xp;
    if (!inHalf.length) return "";
    const now = inHalf.find(w => w.gw === g), best = inHalf.reduce((a, w) => val(w) > val(a) ? w : a);
    const who = w => c.key === "3xc" ? `<br><small class="muted">${esc(P[w.tc_player]?.name || "–")}</small>` : "";
    const planBtn = typeof PG !== "undefined" && PG.includes(best.gw) ? `<br><button class="btn" style="margin-top:4px" data-chipplan="${c.key}:${best.gw}">Plan for GW${best.gw}</button>` : "";
    return `<tr><td>${c.name}</td><td class="n">${now ? `${f1(val(now))}${who(now)}` : "–"}</td><td class="n">${f1(val(best))} in GW${best.gw}${who(best)}${planBtn}</td></tr>`;
  }).join("");
  if (!rows) return "";
  return `<h4>Best week in the plan (projected)</h4><div class="tablebox"><table><thead><tr><th>Chip</th><th class="n">GW${g}</th><th class="n">Best week</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p class="note">From the Roll plan: no transfers this week, then the moves it plans later, over ${W.length} gameweek${W.length === 1 ? "" : "s"}. "Plan for GW…" pins the chip in the Planner and works out your transfers around it.</p>`;
}

/* FL-143: what each chip you've played actually earned (actual points, finished gameweeks; build.py chip_ledger). */
function chipLedger() {
  const L = D.chip_ledger || [];
  if (!L.length) return "";
  // phone width: four short columns; a missing figure is "–" with its reason in the cell's title (the Wildcard's is also
  // in the note below), so Earned never gets pushed off-screen
  const earned = r => r.earned != null ? `<b>${r.earned > 0 ? "+" : ""}${rankFmt(r.earned)}</b>` : r.why === "pending" ? `<span class="muted">Pending: GW${r.gw} not finished</span>` : `<span class="muted" title="${esc(r.why || "")}">–</span>`;
  const how = { bboost: "bench points", "3xc": "captain's 3rd helping", freehit: "vs your squad before it", wildcard: "" };
  const why = r => r.why && r.why !== "pending" && r.key !== "wildcard" ? esc(r.why) : "";
  const row = r => `<tr><td>${r.name}${how[r.key] || why(r) ? `<br><small class="muted">${how[r.key] || ""}${r.key === "freehit" && r.without != null ? ` (${r.without})` : ""}${why(r)}</small>` : ""}</td><td class="n">GW${r.gw}</td><td class="n">${r.pts ?? "–"}</td><td class="n">${earned(r)}</td></tr>`;
  const h1 = L.filter(r => r.half === 1), h2 = L.filter(r => r.half === 2);
  return `<div class="panel"><h3>Chips played: what they earned (actual)</h3><div class="tablebox"><table><thead><tr><th>Chip</th><th class="n">GW</th><th class="n">Points</th><th class="n">Earned</th></tr></thead><tbody>${h1.map(row).join("")}${h1.length && h2.length ? `<tr class="divider"><td colspan="4">Chips renew at GW20</td></tr>` : ""}${h2.map(row).join("")}</tbody></table></div>
    <p class="note">Actual points from finished gameweeks. A Wildcard has no single "earned" figure, because it changes every week after it.</p></div>`;
}

// Forecasts contain expected player points, not joint appearance probabilities. Live autosubs require actual
// minutes and cannot predict future substitutions: this is a bench-total estimate, NOT a marginal chip gain.
const BB_COMPARE = { a: null, b: null };
function benchBoostWeek(g, plan = completePlan()) {
  if (!GWS.includes(g)) return { error: `No player projections for GW${g}; the model currently covers GW${GWS[0]}–${GWS.at(-1)}.` };
  const chips = plan.chips || {}, sq = squadAt(g, plan.moves, chips);
  if (sq.length !== 15 || new Set(sq).size !== 15 || sq.some(i => !P[i] || !T[P[i].team]?.fx)) return { error: "Squad or fixture data is incomplete." };
  if (sq.some(i => P[i].xp?.[g] == null && fxFor(P[i].team, g).length)) return { error: "A player with a fixture has no projection for this week." };
  const weeks = GWS.filter(w => w <= g), ft = ftTable(plan.moves, weeks, chips);
  if (weeks.some(w => bankAt(w, plan.moves, chips) < 0 || Object.values(clubCounts(squadAt(w, plan.moves, chips))).some(n => n > 3))) return { error: "The active plan is over budget or over the club limit before this week. Fix it in the Planner first." };
  const team = withDraft(plan, () => bestXI(sq, g, undefined, plan.solved));
  if (team.bench.length !== 4) return { error: "A legal four-player bench could not be selected." };
  const bench = team.bench.map(id => ({ id, xp: xpg(id, g), fixtures: fxFor(P[id].team, g).length }));
  const conflict = Object.entries(chips).find(([k, w]) => k !== "bboost" && w === g);
  const used = D.chips.find(c => c.key === "bboost" && c.from <= g && c.to >= g);
  const unavailable = !chipWindow("bboost", g) ? used?.used ? `Bench Boost was used in GW${used.used} in this chip window.` : "Bench Boost is unavailable in this chip window." : conflict ? `${CHIP_NAME[conflict[0]]} is already planned in GW${g}; only one chip can be played.` : "";
  return { bench, total: bench.reduce((n, p) => n + p.xp, 0), moves: movesFor(g, plan.moves, chips), unavailable, hits: ft.reduce((n, w) => n + w.hits, 0) };
}
function benchBoostCompare() {
  const g = D.meta.next_gw;
  if (!g) return "";
  const options = Array.from({ length: 39 - g }, (_, i) => g + i);
  if (!options.includes(BB_COMPARE.a)) BB_COMPARE.a = g;
  if (!options.includes(BB_COMPARE.b)) BB_COMPARE.b = Math.min(38, g + 1);
  const values = [BB_COMPARE.a, BB_COMPARE.b], results = values.map(w => benchBoostWeek(w));
  const select = (key, n) => `<label>Week ${n} <select data-bbweek="${key}">${options.map(w => `<option value="${w}" ${BB_COMPARE[key] === w ? "selected" : ""}>GW${w}${GWS.includes(w) ? "" : " (no projection)"}</option>`).join("")}</select></label>`;
  const card = (r, i) => `<section class="panel"><h3>GW${values[i]}</h3>${r.error ? `<p>${esc(r.error)}</p>` : `<p><b>${f1(r.total)} xP projected bench total</b></p>${r.unavailable ? `<p class="note">${esc(r.unavailable)} Bench shown for reference only.</p>` : typeof PG !== "undefined" && PG.includes(values[i]) ? `<p><button class="btn" data-chipplan="bboost:${values[i]}">Plan transfers for BB GW${values[i]}</button></p>` : ""}<ul>${r.bench.map(p => `<li>${esc(P[p.id].name)} · ${f1(p.xp)} xP · ${p.fixtures === 0 ? "Blank" : p.fixtures === 2 ? "Double gameweek" : `${p.fixtures} match${p.fixtures === 1 ? "" : "es"}`}</li>`).join("")}</ul><h4>Planned transfers needed</h4><ul>${r.moves.map(m => `<li>GW${m.gw}: ${esc(P[m.out]?.name)} → ${esc(P[m.in]?.name)}</li>`).join("") || '<li>None: your current squad.</li>'}</ul>${r.hits ? `<p class="note">These moves include −${r.hits * 4} points in hits; these are transfer costs, not deducted from the bench total.</p>` : ""}`}</section>`;
  const [a, b] = results;
  const verdictTxt = a.error || b.error ? "Both weeks need projections for a comparison." : values[0] === values[1] ? "Choose two different weeks." : Math.abs(a.total - b.total) < 0.05 ? "The two benches are level on projected points." : `GW${a.total > b.total ? values[0] : values[1]} has ${f1(Math.abs(a.total - b.total))} more projected bench points.${a.unavailable || b.unavailable ? " Chip availability prevents a like-for-like playable comparison." : ""}`;
  return `<section class="panel chips-panel"><h2 style="margin-bottom:8px">Compare two Bench Boost weeks</h2><div class="filters">${select("a", 1)}${select("b", 2)}</div><p class="verdict">${verdictTxt}</p><p class="note">Read-only, using your active plan and its lineup choices. These are bench-total estimates, not the additional points attributable to Bench Boost: a substitute may score without the chip. The forecast model does not estimate future auto-subs, so that extra gain is unavailable. Double-gameweek projections are already combined.</p><div class="grid2">${results.map(card).join("")}</div></section>`;
}
