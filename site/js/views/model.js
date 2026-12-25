// Model accuracy.
/* FL-154: what a single-GW correlation is worth, measured rather than asserted. The yardstick is FPL's own projected
   points, scored on the same players in the same weeks (accuracy.weeks[].live, saved before each deadline from GW8).
   Weeks with no live snapshot, or where either correlation is missing, are left out. With no such week (early season,
   or the snapshot never saved) the note says only that single-GW points are noisy, and makes no comparison. */
function noiseNote(A) {
  const wk = (A?.weeks || []).filter(w => w.live && w.live.fpl_corr != null && w.live.corr != null);
  if (!wk.length) return "Single-gameweek FPL points are very noisy, so even good projections only loosely match real scores.";
  const avg = k => wk.reduce((a, w) => a + w.live[k], 0) / wk.length;
  const span = wk.length === 1 ? `GW${wk[0].gw}` : `GW${wk[0].gw}–${wk[wk.length - 1].gw}`;
  return `Single-gameweek FPL points are very noisy. For scale, FPL's own projected points had a correlation of ${avg("fpl_corr").toFixed(2)} with real points (live, ${span}, average of ${wk.length} weekly figure${wk.length === 1 ? "" : "s"}), against ${avg("corr").toFixed(2)} for this model's live projections on the same players.`;
}
/* ---------- Model ---------- */
function vModel() {
  const A = D.accuracy;
  const head = `<header class="page-title"><h1>Model</h1><p>How close the projections get to real points.</p></header>`;
  const acc = A ? foldPanel("acc", "How accurate is it?", `Correlation ${A.corr.toFixed(2)}, average miss ${A.mae.toFixed(2)} pts (re-run)`, `<p>Each finished gameweek (GW${A.gws[0]}–${A.gws[A.gws.length - 1]}) was projected again using only the data available before it, then compared with the real points of ${A.n.toLocaleString("en-GB")} player appearances.</p>
    <div class="kpis"><div class="kpi"><span class="lbl">Correlation with real points</span><b>${A.corr.toFixed(2)}</b><span class="delta muted">recent-points average: ${A.base_corr.toFixed(2)}</span></div>
      <div class="kpi"><span class="lbl">Typical miss (RMSE)</span><b>${A.rmse.toFixed(2)}</b><span class="delta muted">recent-points average: ${A.base_rmse.toFixed(2)}</span></div>
      <div class="kpi"><span class="lbl">Average miss</span><b>${A.mae.toFixed(2)}</b><span class="delta muted">points per player per GW</span></div></div>
    <h3 style="margin:16px 0 6px">Calibration</h3><p class="note" style="margin-top:0">When the model says a player will score about X, how many did players actually score on average?</p>
    <div class="tablebox"><table><thead><tr><th>Projected</th><th class="n">Players</th><th class="n">Avg projected</th><th class="n">Avg actual</th></tr></thead><tbody>${A.buckets.map(([b, c, px, pa]) => `<tr><td>${b}–${b + 1} pts</td><td class="n">${rankFmt(c)}</td><td class="n">${px.toFixed(2)}</td><td class="n">${pa.toFixed(2)}</td></tr>`).join("")}</tbody></table></div>
    <p class="note">${noiseNote(A)} The value is in ranking players sensibly and avoiding bad bets, not in calling exact scores.</p>`) + (A.weeks && A.weeks.length ? foldPanel("accweeks", "Accuracy week by week", `${A.weeks.length} gameweek${A.weeks.length === 1 ? "" : "s"}, re-run and live`, `<p class="note" style="margin-top:0"><b>Re-run</b> = the current model projecting each past week from data before it. <b>Live</b> = the projections actually shown before the deadline, saved each week from GW8, next to FPL's own projected points for the same players.</p>
      ${lineChart([{ cls: "s1", vals: A.weeks.map(w => w.corr) }, { cls: "s2", vals: A.weeks.map(w => w.live?.corr ?? null) }, { cls: "s4", vals: A.weeks.map(w => w.live?.fpl_corr ?? null), dash: true }], A.weeks.map(w => "GW" + w.gw), { fit: true, h: 170, yfmt: v => v.toFixed(1) })}
      <div class="legend"><span><i class="s1"></i>Re-run</span><span><i class="s2"></i>Live</span><span><i class="s4"></i>FPL's own (live)</span></div>
      <div class="tablebox" style="margin-top:10px"><table><thead><tr><th>GW</th><th class="n">Players</th><th class="n">Correlation</th><th class="n">Avg miss</th><th class="n">Top 30: projected → actual</th><th class="n">Live corr</th><th class="n">FPL's corr</th><th class="n">Live miss / FPL's</th></tr></thead>
      <tbody>${A.weeks.slice().reverse().map(w => `<tr><td>GW${w.gw}</td><td class="n">${w.n}</td><td class="n"><b>${w.corr.toFixed(2)}</b></td><td class="n">${w.mae.toFixed(2)}</td><td class="n">${w.top_pred.toFixed(1)} → ${w.top_act.toFixed(1)}</td><td class="n">${w.live?.corr != null ? w.live.corr.toFixed(2) : "–"}</td><td class="n">${w.live?.fpl_corr != null ? w.live.fpl_corr.toFixed(2) : "–"}</td><td class="n">${w.live?.mae != null ? `${w.live.mae.toFixed(2)} / ${w.live.fpl_mae.toFixed(2)}` : "–"}</td></tr>`).join("")}</tbody></table></div>
      <p class="note">Live figures start from GW8, the first week the snapshot was saved before the deadline.</p>`) : "") : "";
  return `${head}${h2hPanel()}${trackPanel()}${missesPanel()}${acc}${comparePanel()}${foldPanel("how", "How the projections work", "Team strength, odds, minutes, player output", `<ul>
    <li><b>Team strength.</b> Attack and defence ratings from expected goals for and against in every match (70%) plus real goals (30%). They're adjusted for the opponents each team has faced and for home advantage, and pulled towards average while the sample is small.</li>
    <li><b>Betting markets.</b> Team ratings blend 70% from betting-market odds on every match so far with 30% from xG. When a fixture's own odds are published (usually a few days before), its projected goals come 85% from those odds. Odds are from football-data.co.uk${D.meta.odds ? ` (${D.meta.odds.matches} matches, ${D.meta.odds.upcoming} upcoming)` : ""}. In a one-off backtest on 22 Oct 2026 (this season's GW3–7), adding the odds lifted the correlation with real points from 0.40 to 0.42; that test has not been re-run since.</li>
    <li><b>Fixtures.</b> Projected goals = league average (${D.meta.league_goals}) × attack × opponent defence × home/away. Clean-sheet and goals-conceded chances come from that, calibrated to real clean-sheet rates.</li>
    <li><b>Minutes.</b> How often a player starts or comes off the bench, and how long they play, over the last 5 gameweeks (recent games count more), times FPL's chance-of-playing flag.</li>
    <li><b>Player output.</b> xG and xA per 90 this season (recent games count more), ${D.meta.priors_season ? "blended with each player's last two Premier League seasons before this one (the more recent counts double; just the one if that is all he has, and for a player back after time away they can be some years old)" : "with no past seasons blended in for this build (the past-season file was missing)"}, plus a positional average. First-choice penalty takers get a small boost. Assists are scaled up because FPL awards more assists than xA counts.</li>
    <li><b>Defensive contributions.</b> The chance of reaching the CBIT threshold, from each player's hit rate and their per-90 rate.</li>
    <li><b>Calibration.</b> Since 21 Dec 2026 the projections are shown as the model works them out, with one small correction: a projection between 2 and 3.5 points a match has 0.15 taken off (less just outside that range, nothing below 1.5 or above 4), because in 2024/25 and 2025/26 those players scored less than projected.${A ? ' The calibration table in "How accurate is it?" shows how they compare with real averages.' : ""}</li>
    <li><b>Transfer plans.</b> An optimiser plans the next 5 gameweeks together: transfers, lineups and captains, within budget, squad shape, the 3-per-club rule and free-transfer rules. A saved free transfer is worth ${ftScale() ? `${ftScale().map(v => f1(v)).join(", ")} points (the first saved one counts most)` : "a set number of points"}.</li>
  </ul>
  <p class="note">Selling prices and free transfers are estimated from your public transfer history, because FPL only shows exact values when you're signed in. The model and data are updated hourly, every 30 minutes in the 6 hours before a deadline and every 10 minutes while matches are on.</p>`)}`;
}

/* ---------- the week's biggest misses, and what caused them ---------- */
function missesPanel() {
  const M = D.accuracy?.misses; if (!M || !M.length) return "";
  if (!M.some(m => m.gw === S.missGw)) S.missGw = M[M.length - 1].gw;
  const m = M.find(x => x.gw === S.missGw), mx = Math.max(...Object.values(m.blame), 1);
  const row = r => `<tr><td><button data-p="${r.id}" class="pname linkish">${esc(P[r.id]?.name || r.id)}</button>${squadBadge(r.id)}</td><td class="n">${f1(r.xp)}</td><td class="n"><b>${String(r.pts).replace("-", "−")}</b></td><td class="n ${r.miss > 0 ? "up" : "down"}">${sgn(r.miss)}</td><td>${esc(r.why)}</td></tr>`;
  const tbl = list => `<div class="tablebox"><table><thead><tr><th>Player</th><th class="n">xP</th><th class="n">Pts</th><th class="n">Miss</th><th>Main reason</th></tr></thead><tbody>${list.map(row).join("")}</tbody></table></div>`;
  return foldPanel("misses", "Biggest misses", `GW${m.gw} re-run: average miss ${m.mae.toFixed(2)} pts, ${rankFmt(m.n)} players`, `<div class="bar"><div class="seg" role="group" aria-label="Gameweek">${M.map(x => `<button data-missgw="${x.gw}" aria-pressed="${x.gw === m.gw}">GW${x.gw}</button>`).join("")}</div></div>
    <p class="note" style="margin-top:0">GW${m.gw} re-projected from the data before it, against what happened (the ${rankFmt(m.n)} players who played in the previous 3 gameweeks, average miss ${m.mae.toFixed(2)} pts). The reason is the part of the score that differed most from the projection.</p>
    <span class="lbl">Where the error came from</span>
    <div class="capbars" style="margin:6px 0 14px">${Object.entries(m.blame).map(([k, v]) => `<div class="cb"><span class="pname">${esc(k)}</span><div class="track"><div class="fill" style="width:${v / mx * 100}%"></div></div><span class="val">${v}%</span></div>`).join("")}</div>
    <div class="statgrid"><div><h3 style="margin-bottom:8px">Scored less than projected</h3>${tbl(m.over)}</div><div><h3 style="margin-bottom:8px">Scored more than projected</h3>${tbl(m.under)}</div></div>
    <p class="note">Share of the total miss across all players, by part of the score. Attack misses (goals from low xG) are mostly luck; minutes misses are where better team news would help most.</p>`);
}

/* ---------- accuracy in the same terms other sites publish ---------- */
// FPL Review's Massive Data Model and its Last-5 baseline, one GW ahead, 2024/25 GW32-38 (RMSE), from Groos (2025), the OpenFPL paper
const PUBLISHED_RMSE = { zero: [0.791, 0.689], blank: [1.400, 1.189], ticker: [2.136, 1.594], haul: [5.613, 5.172] };  // [Last 5, FPL Review]
const BAND_NAMES = { zero: "Didn't play", blank: "Played, ≤2 pts", ticker: "3–4 pts", haul: "5+ pts" };
function comparePanel() {
  const C = D.accuracy?.compare; if (!C) return "";
  const m = C.all, b = C.base_all, d = v => v == null ? "–" : v.toFixed(2);
  const pct = g => g == null ? "–" : `${g < 0 ? "−" : "+"}${Math.abs(Math.round(g * 100))}%`;
  const rows = Object.keys(BAND_NAMES).map(k => {
    const x = m.bands[k], y = b.bands[k], [l5, fr] = PUBLISHED_RMSE[k];
    const mine = x.rmse != null && y.rmse ? x.rmse / y.rmse - 1 : null, theirs = fr / l5 - 1;
    const better = mine != null && Math.round(mine * 100) <= Math.round(theirs * 100);
    return `<tr><td>${BAND_NAMES[k]}</td><td class="n"><b>${d(x.rmse)}</b></td><td class="n">${pct(mine)}${better ? ' <span class="up">✓</span>' : ""}</td><td class="n">${pct(theirs)}</td><td class="n">${x.n.toLocaleString("en-GB")}</td></tr>`;
  }).join("");
  return foldPanel("othersites", "Compared with other sites", `Average miss ${d(m.mae)} pts, every player`, `<p class="note" style="margin-top:0">The figures above only count players who played in the previous 3 gameweeks. Other sites usually score every player, including the many who sit out, which makes their average miss look smaller. These are the same re-run projections scored both ways.</p>
    <div class="kpis"><div class="kpi"><span class="lbl">Average miss, every player</span><b>${d(m.mae)}</b><span class="delta muted">recent-points average: ${d(b.mae)} · ${m.n.toLocaleString("en-GB")} player-weeks</span></div>
      <div class="kpi"><span class="lbl">Typical miss (RMSE), every player</span><b>${d(m.rmse)}</b><span class="delta muted">recent-points average: ${d(b.rmse)}</span></div>
      <div class="kpi"><span class="lbl">Average miss, recent players</span><b>${d(C.pool.mae)}</b><span class="delta muted">recent-points average: ${d(C.base_pool.mae)}</span></div></div>
    <h3 style="margin:16px 0 6px">Typical miss by outcome</h3>
    <div class="tablebox"><table><thead><tr><th>Outcome</th><th class="n">RMSE</th><th class="n">Lab gain</th><th class="n">Review gain</th><th class="n">Weeks</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p class="note">Raw misses can't be compared across different seasons and player samples, so each model is shown against its own recent-points baseline: the change in RMSE compared with simply using the player's recent average points (FPL Lab: last four gameweeks; the paper's baseline: last five). "Lab gain" (FPL Lab) and "Review gain" (FPL Review) are that change in RMSE and "Weeks" counts player-weeks; more negative is better. ✓ marks a band where FPL Lab's gain is at least as large as FPL Review's. FPL Review's figures are from an independent test on 2024/25 GW32–38 (Groos, 2025, the OpenFPL paper), so this is a guide, not a head-to-head. The re-run uses no injury flags, which inflates the "Didn't play" and low-score misses compared with the live projections.</p>`) + horizonsPanel();
}

/* ---------- accuracy 1, 2 and 3 gameweeks ahead ---------- */
function horizonsPanel() {
  const H = D.accuracy?.horizons; if (!H) return "";
  const d = v => v == null ? "–" : v.toFixed(2);
  const pct = (x, y) => x == null || !y ? "–" : `${x < y ? "−" : "+"}${Math.abs(Math.round((x / y - 1) * 100))}%`;
  const rows = Object.keys(H).map(h => {
    const m = H[h].model, b = H[h].base;
    return `<tr><td>${h} GW</td><td class="n"><b>${d(m.rmse)}</b></td><td class="n">${pct(m.rmse, b.rmse)}</td><td class="n">${d(m.bands.zero.rmse)}</td><td class="n">${d(m.corr)}</td></tr>`;
  }).join("");
  return foldPanel("horizons", "Accuracy further ahead", "1, 2 and 3 gameweeks out", `<p class="note" style="margin-top:0">The same re-run, but projecting 1, 2 and 3 gameweeks ahead from the data available at the time. Every player is scored. Gain compares the typical miss (RMSE) with using the player's average over the five gameweeks before the projection; "Didn't play" is the RMSE for players who ended up not playing.</p>
    <div class="tablebox"><table><thead><tr><th>Ahead</th><th class="n">RMSE</th><th class="n">Gain</th><th class="n">Didn't play</th><th class="n">Corr</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p class="note">The planner looks up to six weeks ahead. Misses grow mainly for players who end up not playing, because injuries and rotation are harder to see further out.</p>`);
}

/* ---------- head to head: the projections shown before each deadline vs FPL's own ---------- */
/* FL-346: the running score as Model's opening banner, with the season figures beside it. Nothing scored yet (no miss
   saved for either side): it says so instead of showing 0–0. A missing season figure is a dash, never 0.00, and neither
   side is marked better. */
function h2hBanner(W, S, t) {
  const played = t.home + t.away + t.draws, d = v => v == null ? "–" : v.toFixed(2);
  const gws = W.length > 1 ? `GW${W[0].gw}–${W[W.length - 1].gw}` : `GW${W[0].gw}`, wk = n => `${n} gameweek${n === 1 ? "" : "s"}`;
  const line = !played ? "No gameweek could be scored yet: a saved average miss is missing."
    : t.home === t.away ? `Level after ${wk(played)}.`
    : `${t.home > t.away ? "FPL Lab" : "FPL"} was closer to real points in ${Math.max(t.home, t.away)} of ${wk(played)}.`;
  const extra = [played && t.draws && t.home !== t.away ? `${t.draws} level.` : "", t.unscored && played ? `${t.unscored} not scored.` : "", W.length < 4 ? "Too early to judge: give it 4–6 weeks." : ""].filter(Boolean).join(" ");
  const stat = (lbl, k, low) => { const o = S.ours[k], f = S.fpl[k], better = o != null && f != null && (low ? o < f : o > f);
    return `<div><dt>${lbl}</dt><dd><b${better ? ' class="up"' : ""}>${d(o)}</b><span>FPL ${d(f)}</span></dd></div>`; };
  return `<section class="hero mdl-open" aria-labelledby="mdlh">
    <p class="eyebrow">Head to head by average miss, ${gws}</p>
    ${played ? `<p class="mdl-score" role="img" aria-label="FPL Lab ${t.home}, FPL ${t.away}"><span><b>${t.home}</b>FPL Lab</span><i>–</i><span><b>${t.away}</b>FPL</span></p>` : ""}
    <h2 id="mdlh">${line}${extra ? ` <small>${extra}</small>` : ""}</h2>
    <dl class="mdl-stats">${stat("Average miss", "mae", true)}${stat("Typical miss (RMSE)", "rmse", true)}${stat("Correlation", "corr", false)}</dl></section>`;
}
function h2hPanel() {
  const A = D.accuracy; if (!A) return "";
  const H = A.h2h, W = H?.weeks || [], d = v => v == null ? "–" : v.toFixed(2);
  const head = `<h2 style="margin-bottom:10px">FPL Lab vs FPL's own projection</h2>
    <p class="note" style="margin-top:0">Both sets of projections are saved just before each deadline, exactly as shown, then marked against real points once the gameweek is over. Same players, same week, both knowing the injury news at the time.</p>`;
  if (!W.length) return A.h2h_next ? `<div class="panel">${head}${stateView({ kind: "empty", title: `First result after GW${A.h2h_next}`, body: `GW${A.h2h_next}'s projections are saved. The comparison appears here automatically once its last match is played.` })}</div>` : "";
  // Running score: a gameweek goes to whichever average miss is lower (as shown, 2 dp); equal is level. A week with
  // no miss saved for either side isn't scored and is counted as "not scored" under the score, not as a draw.
  const S = H.season, score = tally(W, w => w.ours?.mae, w => w.fpl?.mae, { lower: true });
  const names = { zero: "Didn't play", blank: "Played, ≤2 pts", ticker: "3–4 pts", haul: "5+ pts" };
  const bandRows = Object.keys(names).map(k => {
    const o = S.ours.bands[k], f = S.fpl.bands[k];
    return `<tr><td>${names[k]}</td><td class="n"><b class="${o.rmse != null && o.rmse < f.rmse ? "up" : ""}">${d(o.rmse)}</b></td><td class="n">${d(f.rmse)}</td><td class="n">${o.n.toLocaleString("en-GB")}</td></tr>`;
  }).join("");
  const weekRows = W.slice().reverse().map(w => {
    const t = tally([w], x => x.ours?.mae, x => x.fpl?.mae, { lower: true });   // same rule as the score above
    const res = t.home ? '<span class="pill good">FPL Lab</span>' : t.away ? '<span class="pill warn">FPL</span>' : t.draws ? '<span class="pill mut">Level</span>' : '<span class="pill mut">Not scored</span>';
    return `<tr><td>GW${w.gw}</td><td class="n"><b>${d(w.ours.mae)}</b></td><td class="n">${d(w.fpl.mae)}</td><td>${res}</td><td class="n">${w.ours.corr != null ? w.ours.corr.toFixed(2) : "–"}</td><td class="n">${w.fpl.corr != null ? w.fpl.corr.toFixed(2) : "–"}</td><td class="n">${w.n}</td></tr>`;
  }).join("");
  return `${h2hBanner(W, S, score)}<div class="panel">${head}
    ${W.length > 1 ? `${lineChart([{ cls: "s1", vals: W.map(w => w.ours.corr) }, { cls: "s4", vals: W.map(w => w.fpl.corr), dash: true }], W.map(w => "GW" + w.gw), { fit: true, h: 160, yfmt: v => v.toFixed(1), title: "Correlation with real points each gameweek" })}
      <div class="legend"><span><i class="s1"></i>FPL Lab correlation</span><span><i class="s4"></i>FPL's own</span></div>` : ""}
    <div class="statgrid" style="margin-top:12px"><div><h3 style="margin-bottom:8px">Every gameweek</h3>
      <div class="tablebox"><table><thead><tr><th>GW</th><th class="n">FPL Lab miss</th><th class="n">FPL miss</th><th>Closer</th><th class="n">FPL Lab corr</th><th class="n">FPL corr</th><th class="n">Players</th></tr></thead><tbody>${weekRows}</tbody></table></div></div>
      <div><h3 style="margin-bottom:8px">Typical miss by outcome, season</h3>
      <div class="tablebox"><table><thead><tr><th>Outcome</th><th class="n">FPL Lab</th><th class="n">FPL's own</th><th class="n">Player-weeks</th></tr></thead><tbody>${bandRows}</tbody></table></div></div></div>
    <p class="note">Lower miss is better, higher correlation is better; green marks where FPL Lab is ahead. Players: anyone who played in the previous 3 gameweeks.
      <a href="${H.csv}" target="_blank" rel="noopener">Every player, every week (CSV)</a>: both projections, points, minutes and the injury flag at the deadline. In Google Sheets, <code style="overflow-wrap:anywhere">=IMPORTDATA("${H.csv}")</code> keeps a sheet up to date on its own.</p></div>`;
}

/* FL-145: the model's track record per gameweek, from what was saved before each deadline (build.py model_track):
   start-chance Brier (GW10 on), big misses (GW8 on), the model changes live for each GW, and links to every saved
   file. Each number is labelled: next-GW forecasts (1-GW), scored on actual results. Missing: no model_track (an older
   build or a failure) -> no panel, or a one-line note; a part with no rows -> says from which GW it starts. */
function trackPanel() {
  const T = D.model_track;
  if (!T) return "";
  if (T.error) return `<div class="panel"><h2>Track record</h2><p class="note">The track record couldn't be worked out this update (${esc(T.error)}).</p></div>`;
  const B = Object.fromEntries((T.brier || []).map(r => [r.gw, r])), M = Object.fromEntries((T.misses || []).map(r => [r.gw, r]));
  const V = Object.fromEntries((T.versions || []).map(r => [r.gw, r]));
  const gws = [...new Set([...Object.keys(B), ...Object.keys(M)].map(Number))].sort((a, b) => b - a);
  const rows = gws.map(g => { const b = B[g], m = M[g], v = V[g];
    return `<tr><td>GW${g}</td><td class="n">${b ? b.brier.toFixed(3) : "–"}</td><td class="n">${b ? `${Math.round(b.chance * 100)}% vs ${Math.round(b.started * 100)}%` : "–"}</td><td class="n">${m ? `${m.big} of ${m.n}` : "–"}</td><td class="n">${m ? m.mae.toFixed(2) : "–"}</td><td>${v && v.changes.length ? `${v.changes.length} change${v.changes.length > 1 ? "s" : ""}${v.assumed ? " (assumed)" : ""}` : v ? "none" : "–"}</td></tr>`; }).join("");
  // three changes a week, then "+n more": a busy week (GW11 had 23) would otherwise bury the page. `code` in the log is shown as code
  const vtxt = c => c.map(x => esc(x).replace(/`([^`]+)`/g, "<code>$1</code>")).join("; ");
  const vmore = v => v.changes.length > 3 ? ` <details class="vmore" data-pfold="vc${v.gw}"${FOLDS[`vc${v.gw}`] ? " open" : ""}><summary>+${v.changes.length - 3} more</summary>${vtxt(v.changes.slice(3))}</details>` : "";
  const vlist = (T.versions || []).filter(v => v.changes.length).slice(-3).reverse().map(v => `<li><span><b>GW${v.gw}</b>${v.code ? ` <span class="muted">(code ${esc(v.code)})</span>` : ""}: ${vtxt(v.changes.slice(0, 3))}${v.assumed ? ` <span class="muted">(a change logged on the previous deadline's day is counted here: assumed)</span>` : ""}${vmore(v)}</span></li>`).join("");
  const dl = (T.downloads || []).slice().reverse().map(d => `<a href="${esc(d.proj || d.deadline)}" target="_blank" rel="noopener">GW${d.gw}</a>${d.proj && d.deadline ? ` (<a href="${esc(d.deadline)}" target="_blank" rel="noopener">full</a>)` : ""}`).join(" · ");
  const lm = M[gws[0]];
  return foldPanel("track", "Track record", lm ? `GW${gws[0]}: average miss ${lm.mae.toFixed(2)} pts, ${rankFmt(lm.n)} players` : "Saved forecasts, scored", `<p class="note" style="margin-top:0">Each gameweek's next-GW forecast (1-GW), exactly as it was saved before the deadline, scored on what actually happened. Start chance from GW10, points from GW8: earlier forecasts weren't saved.</p>
    ${rows ? `<div class="tablebox"><table><thead><tr><th>GW</th><th class="n">Start Brier</th><th class="n">Start chance vs started</th><th class="n">Misses of ${T.big}+ pts</th><th class="n">Average miss (pts)</th><th>Model changes</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p class="note">Brier: the average squared gap between the start chance and whether he started (0 = perfect, lower is better). Misses: players projected above 0 or who played. That counts more low scorers than the head to head, so its average miss is smaller.</p>` : `<p class="note">No finished gameweek has a saved forecast yet.</p>`}
    ${vlist ? `<h3 style="margin:14px 0 6px">Model changes behind each gameweek</h3><ul class="alerts">${vlist}</ul>` : ""}
    ${dl ? `<p class="note">Download the saved forecasts (next-GW xP; "full" adds 5-GW xP, minutes and plans): ${dl}</p>` : ""}`);
}
