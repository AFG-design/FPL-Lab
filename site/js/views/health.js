// Data health: when each source last updated, the recent refresh runs, and anything that failed.
function ageTxt(iso) {
  if (!iso) return "–";
  const m = (Date.now() - new Date(iso)) / 6e4;
  return m < 1 ? "just now" : m < 60 ? `${Math.round(m)} min ago` : m < 48 * 60 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} days ago`;
}
function vHealth() {
  const S_ = D.sources || {}, inPlay = !!(D.live && D.live.in_play && !D.live.finished);
  const ageH = iso => iso ? (Date.now() - new Date(iso)) / 36e5 : 1e9;
  const pill = (ok, warn) => ok ? '<span class="hl-ok"><i aria-hidden="true"></i>OK</span>' : warn ? '<span class="pill warn">Check</span>' : '<span class="pill bad">Problem</span>';
  const po = S_.player_odds, poErr = po?.error && po.error.at && (!po.built || po.error.at > po.built) ? po.error.message : null;
  const fo = S_.fixture_odds, foErr = fo?.error && fo.error.at && (!fo.built || fo.error.at > fo.built) ? fo.error.message : null;
  const sm = S_.slot_minutes, smErr = sm?.error && sm.error.at && (!sm.built || sm.error.at > sm.built) ? sm.error.message : null;
  const rows = [
    ["FPL data", S_.fpl?.built, `GW${S_.fpl?.gw} · ${S_.fpl?.players} players`, ageH(S_.fpl?.built) < (inPlay ? 0.5 : 1.5), ageH(S_.fpl?.built) < 3, inPlay ? "Every 10 minutes during matches, otherwise hourly" : "Hourly; every 30 minutes in the 6 hours before a deadline and every 10 during matches"],
    [S_.understat?.source === "pitchapi" ? "Shot data (PitchAPI)" : "Understat shots", S_.understat?.built, S_.understat ? `${S_.understat.matches} matches · ${S_.understat.players} players matched (${S_.understat.unmatched} not)${S_.understat.quota_remaining != null ? ` · ${rankFmt(S_.understat.quota_remaining)} requests left` : ""}` : "", ageH(S_.understat?.built) < 6, ageH(S_.understat?.built) < 48, "New matches each refresh"],
    ["Slot minutes", sm?.built, sm?.built ? `${sm.matches} matches · ${sm.teams} clubs${sm.unmatched_players ? ` · ${sm.unmatched_players} unmatched` : ""}` : (sm?.skipped ? `Not collected: ${sm.skipped}` : "Not collected"), !!sm?.built && !smErr && ageH(sm.built) < 48, !!sm?.built || sm?.ok === null, "After finished matches (ESPN)"],
    ["Cup forecast", S_.cup_blanks?.built, S_.cup_blanks?.built ? `${S_.cup_blanks.weekends} cup weekend${S_.cup_blanks.weekends === 1 ? "" : "s"} forecast${S_.cup_blanks.error ? " · last update failed" : ""}` : "Not collected", !!S_.cup_blanks?.built && !S_.cup_blanks.error && ageH(S_.cup_blanks.built) < 48, S_.cup_blanks?.ok !== false, "Once a day (ESPN and football-data.co.uk)"],
    ["Match odds", S_.odds?.built, S_.odds ? `${S_.odds.matches} matches, ${S_.odds.upcoming} upcoming${S_.odds.upcoming_api != null ? ` (${S_.odds.upcoming_api} from The Odds API)` : ""}` : "", ageH(S_.odds?.built) < 6, ageH(S_.odds?.built) < 48, "football-data.co.uk, each refresh"],
    ["Upcoming match odds", fo?.built, fo?.built ? `GW${fo.gw} ${fo.label === "early" ? "early" : /^daily/.test(fo.label) ? "daily" : `${fo.label} h`} snapshot · ${fo.fixtures} fixtures · ${fo.credits_left ?? "–"} credits left` : (fo?.skipped ? `Not collected: ${esc(fo.skipped)}` : "Not collected"), !!fo?.built && !foErr && fo.gw >= (D.meta.next_gw || 0), !!fo?.built, "72, 24 and 3 h before each deadline (The Odds API)"],
    ["Player odds", po?.built, po ? `GW${po.gw} · ${po.fixtures} fixtures · ${po.credits_left ?? "–"} credits left${po.unmatched ? ` · ${po.unmatched} names unmatched` : ""}` : "Not collected", !!po && !poErr && po.gw >= (D.meta.cur_gw || 0), !!po, "Before each deadline (The Odds API)"],
    ["Ownership samples", S_.crowd?.built, S_.crowd ? `GW${S_.crowd.gw} · top 10k ${rankFmt(S_.crowd.top10k)} · near you ${rankFmt(S_.crowd.near)} · ladder ${rankFmt(S_.crowd.teams)} · rivals ${rankFmt(S_.crowd.rivals)}` : "", S_.crowd?.gw === D.meta.cur_gw, S_.crowd?.gw === D.meta.cur_gw - 1, "Once per gameweek, after the deadline"],
  ];
  const logs = [
    // FL-120: ok false = the file was unreadable and left untouched, so this build's count starts from nothing
    ["Price changes", S_.prices?.ok === false ? "history/prices.json unreadable: not updated this build" : `${S_.prices?.nights ?? 0} night${S_.prices?.nights === 1 ? "" : "s"} recorded`, "Stats → Prices track record"],
    ["Injury news", S_.news?.ok === false ? "history/news.json unreadable: not updated this build" : `${S_.news?.players ?? 0} players with a news history`, "Player panel → News history"],
    ["Injury status", S_.status?.gws?.length ? `GW${S_.status.gws.join(", GW")}` : "–", "Tells injured from dropped in the model"],
    ["Top-10k template", S_.template?.gws?.length ? `GW${S_.template.gws[0]}–${S_.template.gws[S_.template.gws.length - 1]}` : "–", "Review → Template tracker"],
  ];
  // recent refresh runs (public GitHub API, checked every 10 minutes)
  const runs = (HEALTH.runs || []).slice(0, 15);
  const trig = r => r.event === "schedule" ? "GitHub schedule" : r.event === "workflow_dispatch" ? "cron-job.org / Refresh button" : r.event === "push" ? "Site update" : r.event;
  // no runs to show: still asking, couldn't ask (offline or rate-limited), or GitHub listed none; the same words in all three places
  const noRuns = runs.length ? "not enough runs yet" : HEALTH.failed ? "GitHub not reached" : HEALTH.checked ? "no runs listed" : "checking GitHub…";
  const gaps = runs.slice(0, -1).map((r, k) => (new Date(r.created_at) - new Date(runs[k + 1].created_at)) / 6e4);
  const maxGap = gaps.length ? Math.max(...gaps) : null;
  const runRows = runs.map(r => `<tr><td>${ukTime(r.created_at)}</td><td>${esc(trig(r))}</td><td>${r.status !== "completed" ? '<span class="pill mut">Running</span>' : r.conclusion === "success" ? '<span class="hl-ok"><i aria-hidden="true"></i>Done</span>' : r.conclusion === "skipped" ? '<span class="pill mut">Skipped</span>' : `<span class="pill bad">${esc(r.conclusion || "failed")}</span>`}</td><td class="n">${r.updated_at && r.status === "completed" ? Math.max(1, Math.round((new Date(r.updated_at) - new Date(r.run_started_at || r.created_at)) / 6e4)) + " min" : "–"}</td><td><a href="${r.html_url}" target="_blank" rel="noopener">Log ↗</a></td></tr>`).join("");
  const A = D.accuracy?.absence || [];
  const nBad = rows.filter(([, , , ok, warn]) => !ok && !warn).length;
  const nCheck = rows.filter(([, , , ok]) => !ok).length;
  const srcBadge = nCheck ? `<span class="pill ${nBad ? "bad" : "warn"}">${nCheck} ${nCheck === 1 ? "source needs check" : "sources need check"}</span>` : "";
  // FL-179 / FL-395: Status sits next to Source and Details / How often wrap (.srctable td.wrap). Healthy OK states stay
  // quiet so Check / Problem rows own visual attention; absence check tables use compact headers to fit at 1280px.
  return `<header class="page-title"><h1>Data health</h1><p>How fresh and complete the data is.</p></header>
    <div class="kpis">
      <div class="kpi"><span class="lbl">Site data</span><b>${ageTxt(D.meta.built)}</b><span class="delta muted">${ukTime(D.meta.built)}, took ${D.meta.build_secs ?? "–"}s</span></div>
      <div class="kpi"><span class="lbl">Last refresh run</span><b class="${HEALTH.last && HEALTH.last.conclusion !== "success" ? "down" : ""}">${HEALTH.last ? (HEALTH.last.conclusion === "success" ? "Worked" : esc(HEALTH.last.conclusion || "–")) : "–"}</b><span class="delta muted">${HEALTH.last ? ageTxt(HEALTH.last.updated_at) : noRuns}</span></div>
      <div class="kpi"><span class="lbl">Longest gap between runs</span><b class="${maxGap > 75 ? "down" : ""}">${maxGap == null ? "–" : maxGap < 90 ? Math.round(maxGap) + " min" : (maxGap / 60).toFixed(1) + " h"}</b><span class="delta muted">${maxGap == null ? noRuns : `over the last ${runs.length} runs`}</span></div>
    </div>
    <div class="panel"><div class="bar"><h3>Sources</h3>${srcBadge}</div><div class="tablebox"><table class="srctable"><thead><tr><th>Source</th><th>Status</th><th>Updated</th><th>Details</th><th>How often</th></tr></thead><tbody>
      ${rows.map(([n, at, det, ok, warn, how]) => `<tr class="${ok ? "" : warn ? "hl-warn" : "hl-bad"}"><td><b>${n}</b></td><td>${pill(ok, warn)}</td><td>${ageTxt(at)}</td><td class="muted wrap">${esc(det)}</td><td class="muted wrap">${how}</td></tr>`).join("")}</tbody></table></div>
      ${poErr ? `<p class="verdict" style="border-color:var(--bad);margin-top:10px">Player odds failed at ${ukTime(po.error.at)}: ${esc(poErr.slice(0, 160))}</p>` : ""}
      ${foErr ? `<p class="verdict" style="border-color:var(--bad);margin-top:10px">Upcoming match odds failed at ${ukTime(fo.error.at)}: ${esc(foErr.slice(0, 160))}</p>` : ""}
      ${smErr ? `<p class="verdict" style="border-color:var(--bad);margin-top:10px">Slot minutes failed at ${ukTime(sm.error.at)}: ${esc(smErr.slice(0, 160))}</p>` : ""}</div>
    ${D.health ? `<div class="panel"><div class="bar"><h3>Data checks</h3>${pill(D.health.ok && !D.health.warnings.length, D.health.ok)}</div>
      ${D.health.warnings.length ? `<ul class="alerts">${D.health.warnings.map(w => `<li><span>${esc(w)}</span></li>`).join("")}</ul>` : `<p class="muted" style="margin:0">All checks passed.</p>`}
      <p class="note">Run on every build (validate.py). A failed hard check stops the refresh, so the last good data stays live; warnings are listed here.</p></div>` : ""}
    <div class="grid2">
      ${foldPanel("runs", "Recent refresh runs", runs.length ? `Last ${runs.length}` : noRuns, `${runs.length ? `<div class="tablebox"><table><thead><tr><th>Started (UK)</th><th>Triggered by</th><th>Result</th><th class="n">Took</th><th></th></tr></thead><tbody>${runRows}</tbody></table></div>` : `<p class="muted">${HEALTH.failed ? "Couldn't reach GitHub just now." : HEALTH.checked ? "GitHub listed no runs." : "Checking GitHub now."} It's checked every 10 minutes.</p>`}
        <p class="note">Runs that take about a minute are the 10-minute checks outside match times: they look for live matches and stop without rebuilding.</p>`, { tag: "h3" })}
      ${foldPanel("logs", "Logs being collected", `${logs.length} logs`, `<ul class="alerts">${logs.map(([n, v, w]) => `<li><span><b>${n}:</b> ${esc(v)} <span class="muted">· ${w}</span></span></li>`).join("")}</ul>
        ${A.length ? `<h3 style="margin:14px 0 6px">Injury-absence rule check</h3>${A.slice().reverse().map(a => `<div class="tablebox" style="margin-bottom:8px"><table class="hl-abs"><thead><tr><th>GW${a.gw}${a.done ? "" : " (live)"}</th><th class="n" title="xP with rule">Rule xP</th><th class="n" title="xP without rule">Old xP</th><th class="n" title="Expected minutes with / without rule">Mins</th><th class="n">Played</th><th class="n">Pts</th></tr></thead><tbody>${a.rows.map(r => `<tr><td><button data-p="${r.id}" class="pname linkish">${esc(P[r.id]?.name || r.id)}</button></td><td class="n">${f1(r.xp_fix)}</td><td class="n">${f1(r.xp_old)}</td><td class="n">${r.min_fix}/${r.min_old}</td><td class="n">${r.mins == null ? "–" : r.mins + "'"}</td><td class="n">${r.pts ?? "–"}</td></tr>`).join("")}</tbody></table></div>${a.done && a.err_fix != null ? `<p class="note">Average miss: <b>${a.err_fix}</b> pts with the rule, ${a.err_old} without; minutes off by ${a.min_err_fix} vs ${a.min_err_old}.</p>` : ""}`).join("")}
          <p class="note">Players a regular starter missed with no flag after recent FPL news are treated as coming back from a knock. Scored automatically once each gameweek finishes.</p>` : ""}`, { tag: "h3" })}
    </div>`;
}
