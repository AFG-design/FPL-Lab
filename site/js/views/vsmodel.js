// You vs the model (F1d): each finished gameweek, your actual points against the model's target, with both teams on
// pitches side by side. The data comes from build.py's vs_model block (fpl_score.py has the rules).
//   Result (FL-109, actual v actual): your actual points after hits v what the model's team actually scored after its
//   hits. Its team is the plan it recommended before the deadline (FL-108: the Balanced recommendation Home showed),
//   scored by FPL's rules with its bench, so auto-subs and the vice apply. Above: win.
//   Both pitches: the XI as picked with each player's actual points (armband included), auto-subs marked. The model's
//   also shows each player's projected points from before the deadline. Players it signed show IN; the moves and hits
//   are listed below the pitch.
// Missing / late / ambiguous:
//   - no vs_model in the data (no saved forecast yet, or the build step failed): an empty state, nothing made up;
//   - the record starts at GW10 (vs_model.from_gw; GW8 and GW9 aren't scored: fpl_score.RECORD_FROM_GW);
//   - a later week with no saved suggestion: target.assumed; the model's side is then its best pick from your own 15
//     (no transfers) and the page says so above the pitches;
//   - the suggested plan's bench wasn't saved (snapshots before FL-109): the build rebuilt it (bench_src "derived") or
//     couldn't ("missing", no auto-subs), and the pitch says which; a build from before FL-109 (no target.pts) shows
//     its projected target, labelled as such;
//   - the gameweek to come: its team is the recommended plan so far (no score yet), which can change with each refresh until the
//     deadline (the page says so); no saved plans yet -> "no target yet";
//   - a player no longer in the data isn't drawn (luCard skips him).
const VM_MODE = { safe: "Safe", chase: "Chase" };
// "chase_two" -> "Chase · 2 moves"; a key with no mode prefix is the Balanced plan
function vmPlan(key) {
  const [m, v] = key.includes("_") ? key.split("_") : ["", key];
  return `${VM_MODE[m] || "Balanced"} · ${PLAN_LABEL[v] || v}`;
}
const vmRes = { W: ["Win", "good"], D: ["Draw", "warn"], L: ["Defeat", "bad"] };
const vmNm = i => P[i] ? esc(P[i].name) : "Unknown player";

// New builds pass the multiplier used by the scorer. Older cached builds lack the field: reconstruct FL-035's
// exact rule from the target basis (suggested plans: ×2; the marked assumed pick from your 15: your chip).
const vmCaptainMultiplier = (side, chip) => side.captain_multiplier ?? (chip === "3xc" ? 3 : 2);

// a scored side (yours, or the model's suggested team from FL-109 on): the XI as picked with actual points; who was
// subbed off or on, and whose points counted. side: {xi, bench, cap, vice, armband, subs, captain_multiplier};
// opt.xpOf: projected points before the deadline, shown under each model player; opt.squad: your 15 (players outside
// it were signed by the model, marked IN)
function vmSideItems(side, chip, ptsOf, opt = {}) {
  const subs = side.subs || [], bb = chip === "bboost";
  const offs = new Set(subs.map(s => s[0])), ons = new Set(subs.map(s => s[1]));
  const mult = vmCaptainMultiplier(side, chip);
  const item = (id, onBench) => {
    const p = P[id]; if (!p) return null;
    const raw = ptsOf(id) ?? 0, m = id === side.armband ? mult : 1, counts = bb || (onBench ? ons.has(id) : !offs.has(id));
    const role = id === side.cap ? "cap" : id === side.vice ? (side.armband === id ? "capvice" : "vice") : "";
    const note = offs.has(id) ? "Subbed off (0 mins)" : ons.has(id) ? "Came on" : onBench && !counts ? "Not counted" : "";
    const fresh = opt.squad ? !opt.squad.has(id) : false;
    const xp = opt.xpOf ? opt.xpOf(id) : null;
    const big = String(counts ? raw * m : raw);
    const sub = note || (xp != null ? `xP ${f1(xp)}` : "");
    const label = `${p.name}, ${raw} actual point${raw === 1 ? "" : "s"}${m > 1 && counts ? `, ×${m} with the armband` : ""}${note ? ", " + note : ""}${xp != null ? `, ${f1(xp)} projected before the deadline` : ""}${fresh ? ", signed by the model" : ""}. Opens player details`;
    const foot = [note && xp != null ? `xP ${f1(xp)}` : ""].filter(Boolean);
    return { id, big, role, label, fresh, cls: !counts ? "lvc-nocount" : raw * m >= 10 ? "haul" : "",
      c: { unit: big === "1" ? "pt" : "pts", x2: m > 1 && counts ? `C ×${m}` : "", sub, foot } };
  };
  return { xi: side.xi.map(i => item(i, false)).filter(Boolean), bench: (side.bench || []).map(i => item(i, true)).filter(Boolean) };
}

// the week to come: projected points (the big number), nothing played yet
function vmModelItems(t, xpOf, squad, mult) {
  const item = (id, onBench) => {
    const p = P[id]; if (!p) return null;
    const xp = xpOf(id), cap = id === t.cap, m = cap && !onBench ? mult : 1, fresh = !squad.has(id);
    const label = `${p.name}, ${f1(xp)} projected point${xp === 1 ? "" : "s"}${m > 1 ? `, ×${m} as captain` : ""}${fresh ? ", signed by the model" : ""}${cap ? ", captain" : id === t.vice ? ", vice-captain" : ""}. Opens player details`;
    return { id, big: f1(xp * m), role: cap ? "cap" : id === t.vice ? "vice" : "", fresh, label,
      c: { unit: "xP", x2: m > 1 ? `C ×${m}` : "", sub: "Projected", foot: [] } };
  };
  return { xi: t.xi.map(i => item(i, false)).filter(Boolean), bench: (t.bench || []).map(i => item(i, true)).filter(Boolean) };
}

const VM_BENCH = { derived: "Bench rebuilt in the optimiser's order (it wasn't saved with this plan).",
  missing: "Its bench couldn't be rebuilt, so no auto-subs were made for it." };

// gw: given only for the week to come, where each suggestion gets a "Why not?" (D5b)
const vmMoves = (t, gw) => t.out?.length
  ? `<ul class="vm-moves">${t.out.map((o, k) => `<li><span class="out">▼ ${vmNm(o)}</span> <span class="in">▲ <button type="button" class="linkish" data-p="${t.in[k]}">${vmNm(t.in[k])}</button></span>${gw ? reasonBtn(gw, o, t.in[k], "whynot") : ""}</li>`).join("")}</ul>
     <p class="note">${t.hits ? `${t.hits} hit${t.hits > 1 ? "s" : ""}: −${t.hits * 4} taken off its projection` : "No hits"}</p>`
  : `<p class="note">No transfers: it kept the 15 you had.</p>`;

function vmScore(you, youSub, par, parSub, res) {
  const [word, tone] = res ? vmRes[res] : ["To play", "mut"];
  return `<div class="vm-score" role="group" aria-label="Score">
    <div class="vm-side"><span class="lbl">You</span><b>${you ?? "–"}</b><span class="note">${youSub}</span></div>
    <span class="pill ${tone} vm-res">${word}</span>
    <div class="vm-side"><span class="lbl">Model's team</span><b>${par ?? "–"}</b><span class="note">${parSub}</span></div></div>`;
}

function vmWeek(w) {
  const t = w.target, squad = new Set(Object.keys(w.xp).map(Number));
  const youP = vmSideItems(w.you, w.chip, i => w.pts[i]);
  const sug = t.basis === "suggested";
  // FL-109: the model's team scored on what happened, bench and auto-subs included. Builds from before FL-109 have no
  // t.pts: the result was then against its projection, and the page says so rather than redrawing it.
  const old = t.pts == null;
  const mt = sug ? { xi: t.xi, bench: t.bench || [], cap: t.captain, vice: t.vice, armband: t.armband ?? t.captain, subs: t.subs || [], captain_multiplier: t.captain_multiplier }
    : w.model;
  const modP = vmSideItems(mt, sug ? null : w.chip, sug ? i => t.xi_pts?.[i] : i => w.pts[i],
    { xpOf: sug ? i => t.xi_xp?.[i] ?? 0 : i => w.xp[i] ?? 0, squad: sug ? squad : null });
  const hitsTxt = w.hits ? `after −${w.hits} in hits` : "no hits";
  const mHits = sug && t.hits ? `after −${t.hits * 4} in hits` : "no hits";
  const subsTxt = mt.subs?.length ? `Auto-subs: ${mt.subs.map(([o, i]) => `${vmNm(o)} → ${vmNm(i)}`).join(", ")}` : "No auto-subs";
  return `<div class="panel vm-head"><h2>GW${w.gw}: you vs the model</h2>
      ${vmScore(w.you_net, `Actual points, ${hitsTxt}`, t.par, old ? `Its projected score before the deadline: ${f1(t.exp)}, rounded` : `Actual points, ${mHits}. Projected ${f1(t.exp)} before the deadline`, w.res)}
      ${t.assumed ? `<p class="vm-assumed"><b>Assumed target.</b> No suggestion was saved before the GW${w.gw} deadline (saving began at GW10), so the model's team is its best pick from your own 15, with no transfers.</p>` : ""}
      ${w.you.pts !== w.fpl_pts ? `<p class="vm-assumed"><b>Check:</b> our rules give your team ${w.you.pts}, FPL gave ${w.fpl_pts}.</p>` : ""}
    </div>
    <div class="grid2 vm-cols">
      <div class="panel"><div class="bar"><h3>Your team</h3><span class="tag">Actual points</span></div>
        ${luPitch(youP.xi, youP.bench, { label: `Your GW${w.gw} XI as submitted`, note: w.you.subs?.length ? `Auto-subs: ${w.you.subs.map(([o, i]) => `${vmNm(o)} → ${vmNm(i)}`).join(", ")}` : "No auto-subs" })}
        <p class="note">${w.you.formation} · ${w.you.pts} points before hits${w.chip ? ` · chip: ${esc(CHIP_NAME[w.chip] || w.chip)}` : ""}</p></div>
      <div class="panel"><div class="bar"><h3>The model</h3><span class="tag">${sug ? esc(vmPlan(t.plan)) : "Best pick from your 15"}</span></div>
        ${luPitch(modP.xi, modP.bench, { label: `The model's GW${w.gw} XI`, note: [subsTxt, sug && VM_BENCH[t.bench_src]].filter(Boolean).join(" · ") })}
        ${sug ? vmMoves(t) : ""}
        <p class="note">Big number: actual points, armband included. Under it: projected points before the deadline (xP). ${old ? "" : `Its team scored <b>${t.pts}</b> before hits${sug ? ", with no chip" : ""}.`}</p></div>
    </div>`;
}

function vmNext(n) {
  const t = n.target;
  if (!t) return `<div class="panel"><h2 style="margin-bottom:8px">GW${n.gw}: the team to beat</h2><p>No model team yet: it appears once the model's plans for GW${n.gw} are saved on the next refresh.</p></div>`;
  const mult = vmCaptainMultiplier(t, null);
  const items = vmModelItems({ xi: t.xi, bench: t.bench || [], cap: t.captain, vice: t.vice }, i => xpg(i, n.gw), new Set(D.squad.map(s => s.id)), mult);
  return `<div class="panel vm-head"><h2>GW${n.gw}: the team to beat</h2>
      ${vmScore(null, "Your actual points, after hits, once GW" + n.gw + " finishes", null, `What this team actually scores, after hits. Projected now: ${f1(t.exp)}`, null)}
      <p class="note">The model's team is fixed at the deadline${n.deadline ? ` (${esc(ukTime(n.deadline))})` : ""}. Until then it follows the model's latest plans and can change with each refresh.</p></div>
    <div class="panel" style="max-width:720px"><div class="bar"><h3>What the model suggests</h3><span class="tag">${esc(vmPlan(t.plan))}</span></div>
      ${luPitch(items.xi, items.bench, { label: `The model's GW${n.gw} XI`, note: t.bench?.length ? "" : "Its bench isn't saved with the plan." })}
      ${vmMoves(t, n.gw)}
      <p class="note">Not making one of these? Tap Why not? to note your reason; it goes in the decision journal.</p>
      <p class="note">Big number: projected points for GW${n.gw} (captain ×${mult} included).</p></div>`;
}

// Decision journal (D5a): your moves and captain next to the model's suggestion for the same week, with what the app
// knew about each player before the deadline (build.py's journal block, decision_journal.py). Shown per gameweek.
// Missing / ambiguous: no entry for a finished week (no deadline snapshot: GW8, GW9) -> says why; the week to come ->
// says when its entry is saved; a player missing from the snapshot -> "not in the forecast", never a made-up 0; start
// chance unknown -> "–"; Free Hit -> the moves were for one week only, and the page says so.
const jPct = x => x == null ? "–" : Math.round(x * 100) + "%";
function jFx(r) { return r.fx?.length ? r.fx.map(([o, h]) => `${esc(T[o]?.short || "?")} (${h ? "H" : "A"})`).join(" + ") : "No match"; }
function jFlag(r) { return r.status && r.status !== "a" ? ` <span class="tag warn" title="FPL flag before the deadline">${fplChance(r.chance)}</span>` : ""; }
// how a move turned out so far (D5c): both players' own points over the finished weeks of its window, next to what
// was projected for the same weeks, and the deadline week's assumptions check
const jGws = gs => gs.length > 1 ? `GW${gs[0]}–${gs[gs.length - 1]}` : `GW${gs[0]}`;
function jCheck(id, c) {
  if (!c) return "";
  const exp = [c.xmin != null ? `expected ${c.xmin}` : "", c.start_chance != null ? `${jPct(c.start_chance)} to start` : ""].filter(Boolean).join(", ");
  return `${vmNm(id)} ${c.started ? "started" : c.mins ? "came off the bench" : "didn't play"}, ${c.mins} min${exp ? ` (${exp})` : ""}`;
}
function jResult(o, i, e) {
  const oc = e.outcome, m = oc?.moves?.[`${o}-${i}`];
  if (!m) return "";
  const full = oc.gws.length === oc.of;
  return `<div class="j-res"><span><b>${full ? "Result" : "So far"}</b> · ${jGws(oc.gws)} (${oc.gws.length} of ${oc.of}): ${vmNm(i)} ${m.in_pts} v ${vmNm(o)} ${m.out_pts} <b class="${m.gain > 0 ? "up" : m.gain < 0 ? "down" : ""}">${m.gain > 0 ? "+" : m.gain < 0 ? "−" : "±"}${Math.abs(m.gain)}</b> <span class="muted">· projected ${sgn(m.proj_gain)} for those weeks</span></span>
    ${m.check.in || m.check.out ? `<span class="muted">GW${e.gw}: ${[jCheck(i, m.check.in), jCheck(o, m.check.out)].filter(Boolean).join(" · ")}</span>` : ""}</div>`;
}
function jRow([o, i], e, kind) {
  const po = e.players[o] || {}, pi = e.players[i] || {};
  const d = (pi.xp5 || 0) - (po.xp5 || 0);
  const side = (id, r) => `<button type="button" class="linkish" data-p="${id}">${vmNm(id)}</button>${jFlag(r)}${r.absent ? ' <span class="muted">(not in the forecast)</span>' : ""}`;
  return `<li class="j-row"><div class="j-move"><span class="out">▼ ${side(o, po)}</span><span class="in">▲ ${side(i, pi)}</span></div>
    <div class="j-facts"><span>xP next 5: ${f1(po.xp5)} → <b>${f1(pi.xp5)}</b> <b class="${d >= 0 ? "up" : "down"}">${sgn(d)}</b></span>
      <span>Start chance: ${jPct(po.start)} → ${jPct(pi.start)}</span><span>GW${e.gw}: ${jFx(pi)}</span></div>
    ${jResult(o, i, e)}<div class="j-why">${reasonBtn(e.gw, o, i, kind)}</div></li>`;
}
function journalPanel(gw, isNext) {
  const J = D.journal, e = J?.weeks?.find(x => x.gw === gw);
  const head = `<div class="bar"><h3>Decision journal · GW${gw}</h3><span class="tag">Saved before the deadline</span></div>`;
  if (!J) return `<div class="panel j-panel">${head}<p class="note">The journal isn't in this data update. It comes back on the next refresh.</p></div>`;
  if (!e) {
    const why = isNext ? `GW${gw}'s entry is saved when the deadline passes${D.vs_model?.next?.deadline ? ` (${esc(ukTime(D.vs_model.next.deadline))})` : ""}: your transfers and captain next to the model's suggestion, with what it knew about each player.`
      : J.no_snapshot?.includes(gw) ? `No entry for GW${gw}: the model's suggestions weren't saved before that deadline (saving began at GW10).`
      : J.skipped?.includes(gw) ? `No entry for GW${gw}: your picks couldn't be fetched this update.` : `No entry for GW${gw}.`;
    return `<div class="panel j-panel">${head}<p class="note">${why}</p></div>`;
  }
  const r = id => e.players[id] || {};
  const grp = (title, list, empty, kind) => `<div class="j-grp"><h4>${title} <span class="muted">${list.length}</span></h4>${list.length ? `<ul>${list.map(m => jRow(m, e, kind)).join("")}</ul>` : `<p class="note">${empty}</p>`}</div>`;
  const yc = e.you.captain, mc = e.model?.captain, oc = e.outcome, cp = oc?.captain;
  return `<div class="panel j-panel">${head}
    ${e.chip === "freehit" ? '<p class="vm-assumed"><b>Free Hit:</b> these moves were for this week only.</p>' : ""}
    ${e.chip === "wildcard" ? '<p class="vm-assumed"><b>Wildcard:</b> these moves were free (no hits), a whole-squad rebuild rather than one-off calls; each is still judged over the five weeks.</p>' : ""}
    <div class="j-cap"><span>Captain</span><span>You: <b>${vmNm(yc)}</b> ${f1(r(yc).xp1)} xP</span>${e.model ? `<span>Model: <b>${vmNm(mc)}</b> ${f1(r(mc).xp1)} xP${mc === yc ? ' <span class="pill good">Same</span>' : ""}</span>` : ""}${cp ? `<span class="j-capres">Scored: you ${cp.you_pts}${e.model && cp.model_pts != null && mc !== yc ? `, model ${cp.model_pts}` : ""} <span class="muted">(before the armband)</span></span>` : ""}</div>
    ${e.model ? `<p class="note">The model's suggestion: ${esc(vmPlan(e.model.plan))}${e.model.hits ? `, ${e.model.hits} hit${e.model.hits > 1 ? "s" : ""}` : ", no hits"}. Your hits: ${e.hits ? "−" + e.hits : "none"}.</p>` : '<p class="note">No saved plan for this week, so there is nothing to compare your moves with.</p>'}
    ${grp("You and the model", e.both, "No move in common.", "why")}
    ${grp("Your calls", e.yours, "None: every move you made was one it suggested.", "why")}
    ${e.model ? grp("Its suggestions you skipped", e.skipped, "None: you made every move it suggested.", "whynot") : ""}
    <p class="note">xP next 5: projected points over the five gameweeks from GW${gw}, as saved before the deadline. Start chance and flags as they stood then. ${oc ? `Results: each player's own points over ${e.chip === "freehit" ? `GW${gw} (Free Hit)` : `GW${gw}–${gw + 4}`} as they're played, whether or not you started him.` : `Results appear here once GW${gw} has been played, and build up over the five weeks.`}</p></div>`;
}

// Season summary of the journal (D5d), worked out in the page from the journal's results (data) and your reasons
// (this browser / plan sync). "+" always means the call paid off for you:
//   - a move you made (both, or your own call): his points minus the player you sold, over the weeks played so far;
//   - a suggestion you skipped: minus what it would have gained (it lost points -> skipping it was right -> +).
// Missing / ambiguous: no results yet -> says when the summary starts; a move with no result yet (its first week not
// played) isn't counted; reasons only on this device when sync is off (the dialog already says so); a move tagged with
// two reasons counts under both, so the reason rows can add up to more than the total, and the page says so.
function jSummary() {
  const W = (D.journal?.weeks || []).filter(e => e.outcome);
  if (!W.length) return `<div class="panel j-sum"><h3>Journal: season so far</h3><p class="note">The summary starts once your first journal week (GW10) has been played: how your own calls, the model's suggestions you skipped and each reason have paid off.</p></div>`;
  const g = { both: { n: 0, net: 0, proj: 0 }, yours: { n: 0, net: 0, proj: 0 }, skipped: { n: 0, net: 0, proj: 0 } };
  const tags = {}, miss = { hi: 0, hiN: 0, lo: 0, loN: 0, minErr: 0, minN: 0 };
  let partial = false;
  W.forEach(e => {
    const oc = e.outcome; if (oc.gws.length < oc.of) partial = true;
    [["both", "why", 1], ["yours", "why", 1], ["skipped", "whynot", -1]].forEach(([grp, kind, sign]) => (e[grp] || []).forEach(([o, i]) => {
      const m = oc.moves[`${o}-${i}`]; if (!m) return;
      g[grp].n++; g[grp].net += m.gain; g[grp].proj += m.proj_gain;
      const r = reasonOf(e.gw, o, i);
      (r?.tags || []).forEach(t => { const k = `${kind}:${t}`; tags[k] = tags[k] || { kind, t, n: 0, net: 0 }; tags[k].n++; tags[k].net += sign * m.gain; });
      [m.check.in, m.check.out].forEach(c => {
        if (!c || c.start_chance == null) return;
        if (c.start_chance >= 0.75) { miss.hiN++; if (!c.started) miss.hi++; }
        if (c.start_chance < 0.5) { miss.loN++; if (c.started) miss.lo++; }
        if (c.xmin != null) { miss.minN++; miss.minErr += c.mins - c.xmin; }
      });
    }));
  });
  const pts = x => { const r = Math.round(x); return `${r > 0 ? "+" : r < 0 ? "−" : "±"}${Math.abs(r)}`; };
  const row = (label, o, sign, note) => `<tr><th scope="row">${label}<small class="muted">${note}</small></th><td class="n">${o.n}</td><td class="n"><b class="${sign * o.net > 0 ? "up" : sign * o.net < 0 ? "down" : ""}">${pts(sign * o.net)}</b></td><td class="n muted">${pts(sign * o.proj)}</td></tr>`;
  const tagRows = Object.values(tags).sort((a, b) => b.net - a.net).map(x => `<tr><th scope="row">${x.kind === "why" ? "Why" : "Why not"}: ${esc(REASON_WORD[x.t])}</th><td class="n">${x.n}</td><td class="n"><b class="${x.net > 0 ? "up" : x.net < 0 ? "down" : ""}">${pts(x.net)}</b></td></tr>`).join("");
  const over = g.yours.net - g.skipped.net;
  const missLines = [
    miss.hiN ? `${miss.hi} of ${miss.hiN} players it gave a 75%+ start chance didn't start` : "",
    miss.loN ? `${miss.lo} of ${miss.loN} it gave under 50% did start` : "",
    miss.minN ? `minutes: ${miss.minErr / miss.minN >= 0 ? "+" : "−"}${Math.abs(Math.round(miss.minErr / miss.minN))} a player on average against expected` : "",
    g.skipped.n + g.both.n ? `its moves gained ${pts(g.skipped.net + g.both.net)} against ${pts(g.skipped.proj + g.both.proj)} projected` : ""].filter(Boolean);
  return `<div class="panel j-sum"><div class="bar"><h3>Journal: season so far</h3><span class="tag">${W.length} week${W.length === 1 ? "" : "s"}${partial ? " · some still being played" : ""}</span></div>
    <p class="vm-sumline"><b>Your calls vs the model's:</b> your own moves gained <b class="${g.yours.net >= 0 ? "up" : "down"}">${pts(g.yours.net)}</b>; the suggestions you skipped would have gained ${pts(g.skipped.net)}. Overriding the model: <b class="${over > 0 ? "up" : over < 0 ? "down" : ""}">${pts(over)}</b> to you.</p>
    <div class="tablebox"><table class="j-tbl"><caption class="sr">Moves by group</caption><thead><tr><th scope="col"></th><th scope="col" class="n">Moves</th><th scope="col" class="n">For you</th><th scope="col" class="n"><abbr title="Projected before the deadline for the same weeks">Proj.</abbr></th></tr></thead><tbody>
      ${row("You and the model", g.both, 1, "Moves you both made")}
      ${row("Your calls", g.yours, 1, "Moves it didn't suggest")}
      ${row("Suggestions you skipped", g.skipped, -1, "+ means skipping was right")}
    </tbody></table></div>
    <h4>By reason</h4>
    ${tagRows ? `<div class="tablebox"><table class="j-tbl"><caption class="sr">Points by reason</caption><thead><tr><th scope="col"></th><th scope="col" class="n">Calls</th><th scope="col" class="n">For you</th></tr></thead><tbody>${tagRows}</tbody></table></div><p class="note">A call with two reasons counts under both.</p>`
      : `<p class="note">No reasons tagged on these weeks yet. Add a Why? or Why not? on the journal rows and they're counted here.</p>`}
    <h4>Where the model missed</h4>
    ${missLines.length ? `<ul class="j-miss">${missLines.map(x => `<li>${x}</li>`).join("")}</ul>` : '<p class="note">Nothing to check yet.</p>'}
    <p class="note">Points are each player's own over the weeks played so far of each move's 5-week window, whether or not you started him. "Projected" is what the forecast saved before the deadline expected for the same weeks.</p></div>`;
}

// The streak card (F1e). Everything comes from fpl_score.streak via build.py: run, best, record, wildcards, milestones
// and trail (one entry per week). The page adds nothing of its own except "wins to go", which is n − run.
// Missing / ambiguous: no trail (an older data file) -> circles without the saved / milestone marks, still correct
// W/D/L; a week whose target was assumed gets a dotted circle and the key explains it; next week's "?" circle only
// when the data has a gameweek to come.
const VM_LET = { W: "W", D: "D", L: "L" };
function vmStreak(V) {
  const run = V.run || 0, trail = V.trail || [], held = V.held || 0, n = V.next;
  const head = run ? `${run} win${run === 1 ? "" : "s"} in a row` : "No winning run";
  const sub = run ? `Best run this season: ${V.best}` : `Best run this season: ${V.best || 0}.${n?.gw ? ` Win GW${n.gw} to start a new one.` : ""}`;
  const dots = V.weeks.map((w, k) => {
    const t = trail[k] || {}, word = vmRes[w.res][0];
    const extra = [t.saved ? "a Streak Wildcard saved the run" : "", t.earned ? `${t.earned} reached: Streak Wildcard earned` : "", t.ended ? "run ended" : "", w.target?.assumed ? "assumed target" : ""].filter(Boolean);
    return `<button type="button" class="vm-dot r${w.res}${w.target?.assumed ? " asm" : ""}${t.saved ? " saved" : ""}" data-vmgw="${w.gw}" aria-label="GW${w.gw}: ${word}, ${w.you_net} vs ${w.target.par}${extra.length ? ", " + extra.join(", ") : ""}">
      <span class="vm-l" aria-hidden="true">${VM_LET[w.res]}</span><span class="vm-g">GW${w.gw}</span>${t.earned ? '<span class="vm-star" aria-hidden="true">★</span>' : ""}</button>`;
  }).join("") + (n?.gw ? `<button type="button" class="vm-dot rN" data-vmgw="n${n.gw}" aria-label="GW${n.gw}: to play${n.target ? `, the model's team projected ${f1(n.target.exp)}` : ""}"><span class="vm-l" aria-hidden="true">?</span><span class="vm-g">GW${n.gw}</span></button>` : "");
  const rec = V.record || { W: 0, D: 0, L: 0 };
  const nextM = (V.milestones || []).find(m => !m.locked && m.n > run);
  const ms = (V.milestones || []).map(m => {
    const state = m.locked ? "locked" : m.reached ? "got" : m.best ? "best" : "";
    const note = m.locked ? "Counts from next season" : m.reached ? "In this run" : m.best ? "Reached earlier" : m === nextM ? `${m.n - run} win${m.n - run === 1 ? "" : "s"} to go` : `${m.n} wins`;
    return `<li class="vm-ms ${state}"><b>${esc(m.name)}</b><span>${m.n === 38 ? "38–0 season" : `${m.n} in a row`}</span><span class="vm-msn">${note}</span></li>`;
  }).join("");
  const slots = Array.from({ length: 2 }, (_, k) => `<span class="vm-wc${k < held ? " on" : ""}" aria-hidden="true"></span>`).join("");
  return `<div class="panel vm-streak">
      <div class="vm-run"><div><span class="lbl">Winning run</span><b>${head}</b><span class="note">${sub}</span></div>
        <div class="vm-rec" aria-label="Record: won ${rec.W}, drawn ${rec.D}, lost ${rec.L}"><span><b>${rec.W}</b>Won</span><span><b>${rec.D}</b>Drawn</span><span><b>${rec.L}</b>Lost</span></div></div>
      <div class="vm-dots" role="group" aria-label="Results week by week, oldest first">${dots}</div>
      <p class="note vm-key">The record starts at GW${V.from_gw ?? 10}, the first week the model's suggestion was saved before the deadline. W win · D draw · L defeat · ? to play · ★ milestone${V.weeks.some(w => w.target?.assumed) ? " · dotted: target assumed (no saved suggestion)" : ""}${V.used ? " · ringed: saved by a wildcard" : ""}</p>
      <div class="vm-cols2">
        <div><h3>Streak Wildcards</h3><div class="vm-wcs" aria-label="Holding ${held} of 2">${slots}<span><b>${held}</b> of 2 held</span></div>
          <p class="note">Earned at each milestone of a run. One saves the run from a defeat; a draw always ends it.${V.used ? ` Used: ${V.used}.` : ""}${V.lost ? ` ${V.lost} missed because you already held 2.` : ""}</p></div>
        <div><h3>Milestones</h3><ul class="vm-mss">${ms}</ul></div>
      </div></div>`;
}

// The model scoreboard (FL-388): the model's own team, which has made every move it suggested since GW10, against you and FPL's
// average over the same finished gameweeks. Data: build.py's follow block (follow_model.py has the rules).
// Missing / ambiguous: no follow block -> a line saying so; weeks left out of the totals (skipped), rebuilt afterwards or
// carried over with nothing saved are named under Details; a chip with no fair points figure (Wildcard) isn't taken off
// your score, and the row says which chips were.
const vmLead = n => `<b class="${n > 0 ? "up" : n < 0 ? "down" : ""}">${n > 0 ? "+" : n < 0 ? "−" : "±"}${Math.abs(n)}</b>`;
function vmScoreboard(F) {
  if (!F) return '<div class="panel vm-board"><h2>Is the model any good?</h2><p class="note">The scoreboard isn\'t in this data update. It comes back on the next refresh.</p></div>';
  const W = F.weeks, n = W.length, t = F.total;
  if (!n) return `<div class="panel vm-board"><h2>Is the model any good?</h2><p class="note">The scoreboard starts once GW${F.from_gw} has finished.</p></div>`;
  const lead = t.model - t.avg, gap = t.model - t.you, pts = x => `${Math.abs(x)} point${Math.abs(x) === 1 ? "" : "s"}`;
  const against = (d, who) => d ? `${pts(d)} ${d > 0 ? "ahead of" : "behind"} ${who}` : `level with ${who}`;
  const chips = W.filter(w => w.chip_pts != null);
  const row = (label, small, total, cls = "") => `<tr${cls}><th scope="row">${label}${small ? `<small class="muted">${small}</small>` : ""}</th><td class="n"><b>${total}</b></td><td class="n">${f1(total / n)}</td><td class="n">${total === t.avg ? "–" : vmLead(total - t.avg)}</td></tr>`;
  const list = gs => gs.length && gs[gs.length - 1] - gs[0] === gs.length - 1 ? jGws(gs) : gs.map(g => `GW${g}`).join(", ");   // "GW10–16" when none is missing
  const gws = src => list(W.filter(w => w.source === src).map(w => w.gw));
  const N = F.next, rebuilt = gws("rebuilt"), carried = gws("carried");
  const team = N ? vmModelItems({ xi: N.xi, bench: N.bench, cap: N.captain, vice: N.vice }, i => xpg(i, N.gw), new Set([...N.xi, ...N.bench].filter(i => !N.in.includes(i))), 2) : null;
  const moves = w => w.out.length ? w.out.map((o, k) => `${vmNm(o)} → ${vmNm(w.in[k])}`).join("<br>") : "None";
  return `<div class="panel vm-board"><div class="bar"><h2>Is the model any good?</h2><span class="tag">GW${W[0].gw}${n > 1 ? `–${W[n - 1].gw}` : ""}</span></div>
      <p class="vm-sumline">A team that has made every move the model suggested is <b>${against(lead, "the average manager")}</b> and <b>${against(gap, "you")}</b>. It beat the average in ${F.beat_avg} of ${n} gameweek${n === 1 ? "" : "s"}.</p>
      <div class="tablebox"><table class="j-tbl"><caption class="sr">Actual points since GW${F.from_gw}</caption><thead><tr><th scope="col">Actual points</th><th scope="col" class="n">Total</th><th scope="col" class="n">Per GW</th><th scope="col" class="n">v average</th></tr></thead><tbody>
        ${row("The model's own team", "No chips", t.model)}
        ${row("You", chips.length ? "Chips included" : "", t.you)}
        ${chips.length ? row("You without chip points", chips.map(w => `${esc(CHIP_NAME[w.chip] || w.chip)} GW${w.gw}: ${w.chip_pts}`).join(", "), t.you - t.chip_pts) : ""}
        ${row("Average manager", "FPL's average", t.avg)}
      </tbody></table></div>
      <details class="vm-more" data-pfold="follow"${FOLDS.follow ? " open" : ""}><summary>Details</summary><div class="vm-more-b"><div class="vm-more-c">
        <div class="tablebox"><table class="j-tbl"><caption class="sr">Week by week</caption><thead><tr><th scope="col">GW</th><th scope="col" class="n">Model</th><th scope="col" class="n">You</th><th scope="col" class="n">Average</th><th scope="col">Its moves</th></tr></thead><tbody>
          ${W.slice().reverse().map(w => `<tr><th scope="row">${w.gw}</th><td class="n"><b>${w.model}</b></td><td class="n">${w.you}</td><td class="n">${w.avg}</td><td>${moves(w)}</td></tr>`).join("")}</tbody></table></div>
        <p class="note">It started with your 15 before GW${F.from_gw}, then went its own way: every move, line-up and captain is the model's, with no chips. The weekly comparison below is different: it starts again from your squad each week.</p>
        ${rebuilt ? `<p class="note">${rebuilt}: worked out afterwards, from the forecasts saved before each deadline and today's planner rules. Later weeks are saved before the deadline.</p>` : ""}
        ${carried ? `<p class="note">${carried}: nothing was saved before the deadline, so it made no moves.</p>` : ""}
        ${F.skipped.length ? `<p class="note">${list(F.skipped)} left out of every total: your points or the average couldn't be fetched this update.</p>` : ""}
      </div>
        ${team ? `<div class="vm-more-c"><h3>Its team for GW${N.gw}</h3>${luPitch(team.xi, team.bench, { label: `The model's own team for GW${N.gw}` })}
          <p class="note">Moves: ${N.out.length ? moves(N).replaceAll("<br>", ", ") : "none"}. Big number: projected points for GW${N.gw}. This is its squad, not advice for yours: that's in My team.</p></div>` : ""}
      </div></details></div>`;
}

function vVsModel() {
  const V = D.vs_model;
  const head = `<header class="page-title"><h1>You vs the model</h1><p>Your actual points after hits against the model's pre-deadline recommendation each gameweek.</p></header>`;
  // FL-070: weeks whose picks (or live scores) couldn't be fetched this update are in V.skipped; say so, never just omit
  const skipTxt = V?.skipped?.length ? `${V.skipped.map(g => "GW" + g).join(", ")} left out: your picks or that week's scores couldn't be fetched this update.` : "";
  if (!V || !V.weeks?.length) return head + stateView({ kind: "empty", title: "You vs the model isn't ready", body: skipTxt || "It needs a finished gameweek with a forecast saved before its deadline. It appears after the next data refresh." });
  const weeks = V.weeks.slice().reverse(), n = V.next;
  const opts = [...(n?.gw ? [[`n${n.gw}`, `GW${n.gw}`]] : []), ...weeks.map(w => [String(w.gw), `GW${w.gw}`])];
  if (!opts.some(([k]) => k === S.vmgw)) S.vmgw = String(weeks[0].gw);
  const w = weeks.find(x => String(x.gw) === S.vmgw);
  return `${head}${vmScoreboard(D.follow)}${vmStreak(V)}<div class="panel vm-intro"><h2 style="margin-bottom:8px">Gameweek comparison</h2>
      <p>Each gameweek your actual points, after hits, against what the model's team actually scored: the plan it recommended before the deadline (Balanced), after its hits, with its bench and FPL's auto-subs. Beat it to win the week.</p>${skipTxt ? `<ul class="alerts"><li class="warn"><span>${skipTxt}</span></li></ul>` : ""}
      <div class="seg vm-gws" role="group" aria-label="Gameweek">${opts.map(([k, l]) => `<button type="button" data-vmgw="${k}" aria-pressed="${k === S.vmgw}">${l}${k[0] === "n" ? " · to play" : ` · ${vmRes[V.weeks.find(x => String(x.gw) === k).res][0]}`}</button>`).join("")}</div></div>
    ${w ? vmWeek(w) : vmNext(n)}
    ${journalPanel(w ? w.gw : n.gw, !w)}
    ${jSummary()}`;
}
