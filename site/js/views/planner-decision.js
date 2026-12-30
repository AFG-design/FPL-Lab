// Planner → My team: the decision (FL-385). One panel answers "should I make a move this gameweek, and which?":
//   the row     Wait, then 1 to 4 moves, each with its projected points against waiting a week. ★ is the model's pick:
//               the fewest moves within plan_rules.recommend_margin of the best (optimise.recommended).
//   the plan    before you optimise, the pick; after, the plan on your pitch, with why, and any flagged player of yours.
//   one button  Optimise my team -> Lock in -> Make these moves on FPL. The rest is behind Details.
// Waiting is a plan too (it makes its moves later), so every figure is a plan's gain minus the waiting plan's gain
// (plan.js gainVsNone for both). It is not the gain over never making a transfer, which Details also gives.
//
// Where the row comes from (planChoices): the build's own plans while nothing of yours changes the question. With a rule,
// a booked move or a chip set, or no plans in the data, the build hasn't answered it, so the row comes from your last
// Optimise and only while those settings, captains and weeks are still the same.
// Missing, late or ambiguous data:
//   - No row for these settings (not solved yet, or no plans in the build): no figures; the panel says so and offers
//     Optimise. A plan of yours still shows, with its gain against making no transfers, labelled as that.
//   - A move count with no legal plan has no button. No waiting plan (your rules force a move, or a Wildcard or Free Hit
//     is played now): the gain is against no transfers instead, and the label says which.
//   - A player with no chance given by FPL (a flag alone): not listed as out or doubtful; the pitch marks him as assumed.
//   - The plan is over budget or has a fourth player from a club: said in red, and Lock in is replaced by Optimise again.
const CHOICE = { key: "", list: [], rec: null };   // the last browser solve's row (this visit only)
const MOVES = { later: null };                               // later gameweeks' moves shown? null: not chosen, so where there's room
const nMoves = n => `${n} move${n === 1 ? "" : "s"}`;
const andList = a => a.length < 2 ? a.join("") : `${a.slice(0, -1).join(", ")} and ${a[a.length - 1]}`;
const gainCls = x => x > 0.05 ? "up" : x < -0.05 ? "down" : "";
const screenW = () => typeof innerWidth === "number" ? innerWidth : 1280;
// a gain against another, from the figures as shown to one decimal, so the row, Details and Compare always add up
const gainDiff = (a, b) => r1(r1(a) - r1(b));
const nowMoves = mv => mv.filter(m => m.gw === PG[0]);

/* ---------- the row ---------- */
const choiceKey = () => JSON.stringify([D.meta.built, sbKey(), PG, SB.rules, SB.chips, OPT.keep, Object.entries(SB.ov).filter(([, o]) => o.cap).map(([g, o]) => [g, o.cap])]);
const asChoice = (k, moves, solved, sc, base) => ({ k, moves, solved, sc, gain: gainVsNone(sc, base), n: nowMoves(moves).length });
// Called once Optimise has put its answer in the plan: keep the best plan for every number of moves beside it. The answer
// itself always has a place, also when it isn't one of the counts asked for (a necessary hit, a Wildcard).
function keepChoices(res) {
  const chips = SB.chips || {}, base = baseScore();
  const one = (k, r) => asChoice(k, r.moves, r.solved, scoreMoves(r.moves, r.solved, chips), base);
  const pick = one("s:pick", res);
  const list = (res.choices || []).map((r, i) => one("s:" + i, r)).filter(x => x.n !== pick.n);
  Object.assign(CHOICE, { key: choiceKey(), rec: pick.k, list: [...list, pick].sort((a, b) => a.n - b.n) });
}
function planChoices() {
  // "Keep my moves" solved around the plan as it was: once you edit it by hand, that row no longer answers for it
  const mine = !OPT.keep || TEAM.on || CHOICE.list.some(x => sameMoves(x.moves, SB.moves));
  if (CHOICE.list.length && CHOICE.key === choiceKey() && mine) return { ...CHOICE, solved: true };
  const rec = optLimits().length ? null : buildPick();
  if (!rec) return null;
  return { rec, list: pvKeys().map(k => { const r = pvKeyScore(k); return asChoice(k, r.moves, solvedFrom(r.sc), r.sc, pvBase()); }) };
}
function useChoice(k) {
  const x = planChoices()?.list.find(c => c.k === k); if (!x) return;
  setPlan(x.moves, k.startsWith("s:") ? "custom" : "plan:" + k, x.solved);
}
// the moves the panel lists: your plan's, or the pick's while your FPL team is on the pitch
function shownMoves() {
  if (!TEAM.on) return SB.moves;
  const c = planChoices(); return c ? c.list.find(x => x.k === c.rec).moves : [];
}
// in a tapped player's panel: what the pick does with him, unless your plan already does it
function pickHint(id) {
  const c = planChoices(), m = c?.list.find(x => x.k === c.rec).moves.find(x => x.out === id);
  return !m || SB.moves.some(x => x.out === id && x.in === m.in) ? "" : `<p class="note pick-hint">The model's pick sells him in GW${m.gw} for <b>${esc(P[m.in].name)}</b>.</p>`;
}

/* ---------- the moves ---------- */
// A sale that loses points is there to pay for something: say what, when the week's other moves can't be paid for
// without it. Otherwise nothing is claimed.
function moveFunds(m, moves) {
  const rest = moves.filter(x => x !== m), short = bankAt(m.gw, rest), freed = bankAt(m.gw, moves) - short;
  if (freed <= 0 || short >= 0) return "";
  const dear = rest.filter(x => x.gw === m.gw).sort((a, b) => P[b.in].price - P[a.in].price)[0];
  return dear ? `Frees ${money(freed)} to pay for ${esc(P[dear.in].name)}` : "";
}
function moveRow(m, moves, edit) {
  const n = i => esc(P[i].name), left = planLeft(m.gw), v = xpFrom(m.in, m.gw, left) - xpFrom(m.out, m.gw, left), why = v < -0.05 ? moveFunds(m, moves) : "";
  return `<div class="mv-row" data-mv="${m.gw}:${m.in}"><span class="mv-n"><span class="out">${n(m.out)}</span> <span class="muted">→</span> <span class="in">${n(m.in)}</span>${why ? `<small>${why}</small>` : ""}</span><b class="${v > 0.05 ? "up" : ""}">${sgn(v)}</b>${edit ? `<button type="button" class="pl-del" data-undo="${SB.moves.indexOf(m)}" aria-label="Remove move ${n(m.out)} to ${n(m.in)}">✕</button>` : ""}</div>`;
}
// This gameweek's moves, then the later ones in a fold. On a phone the later ones go inside Details, so the pitch comes
// up the page (laterInDetails).
const laterMoves = moves => moves.filter(m => m.gw !== PG[0]);
const laterInDetails = moves => { const l = laterMoves(moves); return screenW() <= 640 && l.length > 0 && l.length < moves.length; };
const moveSpan = g => `<small>xP ${planLeft(g) === 1 ? `in GW${g}` : `to GW${PG[PG.length - 1]}`}</small>`;
function movesHTML(moves, edit) {
  const now = nowMoves(moves), later = laterMoves(moves), weeks = [...new Set(later.map(m => m.gw))].sort((a, b) => a - b);
  const rows = l => l.map(m => moveRow(m, moves, edit)).join(""), open = MOVES.later ?? (!now.length || (screenW() > 1000 && !(TEAM.on && TEAM.plan && !SB.auto) && !D.squad.some(s => flagged(P[s.id]))));   // a flag, or the note on your own plan, needs the room beside the pitch
  return `${now.length ? `<div class="mv-wk"><h4><span>GW${PG[0]}</span>${moveSpan(PG[0])}</h4>${rows(now)}</div>` : ""}
    ${later.length && !laterInDetails(moves) ? `<details class="mv-later" ${open ? "open" : ""}><summary>Then ${weeks.map(g => `${nMoves(later.filter(m => m.gw === g).length)} in GW${g}${SB.chips?.freehit === g ? " (Free Hit, xP for that week only)" : ""}`).join(", ")} <small>can still change</small></summary>${rows(later)}</details>` : ""}`;
}

/* ---------- the words ---------- */
// Why now, or why not. Differences are taken between the figures as shown (gainDiff), so they always match the row above.
function decisionWhy(c, pick, wait, cur, total, on) {
  const ask = D.plan_rules?.min_profit, ref = wait ? wait.gain : 0, w0 = pick.sc.weeks[0];
  if (on && cur !== pick) {
    const d = gainDiff(pick.gain, total);
    if (!SB.moves.length) return `No transfers in any of these weeks.${d > 0.05 ? ` The model's pick scores ${f1(d)} more.` : ""}`;   // not the row's Wait, which moves later
    return d > 0.05 ? `The model's pick scores ${f1(d)} more.` : d < -0.05 ? `Scores ${f1(-d)} more than the model's pick, for a different set of moves.` : "Scores the same as the model's pick.";
  }
  if (w0.hits) return `Takes ${w0.hits === 1 ? "one hit" : `${w0.hits} hits`} (−${4 * w0.hits}), already counted. Without it, you can't field eleven players with a chance of playing.`;
  if (!wait) return "";
  if (pick.n) return w0.ft >= 5 ? `You hold ${w0.ft} free transfers, the limit: waiting wastes one.` : `Waiting would give you ${Math.min(5, w0.ft + 1)} free transfers next week, but these moves are worth more.`;
  const best = c.list.filter(x => x.n).sort((a, b) => b.gain - a.gain)[0], d = best ? gainDiff(best.gain, ref) : null;
  // the pick is made on the optimiser's own total, which also counts the bench and weighs later weeks a little less
  const why = d == null ? "No legal move fits your budget and settings." : d <= 0.05 ? "No move now beats waiting."
    : ask != null && d < ask ? `The best move now gains only ${f1(d)}, and we ask for ${f1(ask)}.` : `The best move now gains ${f1(d)} here, but not enough once your bench and less certain later weeks are weighed.`;
  return `${why}${w0.next > w0.ft && PG[1] ? ` Wait and you'll have ${w0.next} free transfers in GW${PG[1]}.` : ""}`;
}
const flagged = p => !!p && (noChance(p) || (p.chance != null && p.chance < 75));
// FL-394: find the highest-xP legal unflagged bench replacement for a flagged starter in week g.
// Missing/ambiguous: no team or no legal fit sub -> returns null (no swap button shown).
function flagBenchSwap(team, g, outId) {
  if (!team?.xi?.includes(outId) || !team.bench?.length) return null;
  const outP = P[outId]; if (!outP) return null;
  const valid = ids => {
    const c = { GKP: 0, DEF: 0, MID: 0, FWD: 0 };
    ids.forEach(i => { if (P[i]) c[P[i].pos]++; });
    return c.GKP === 1 && c.DEF >= 3 && c.MID >= 2 && c.FWD >= 1;
  };
  const cands = team.bench.filter(b => {
    const bp = P[b];
    if (!bp || flagged(bp)) return false;
    if ((outP.pos === "GKP") !== (bp.pos === "GKP")) return false;
    return valid(team.xi.filter(i => i !== outId).concat(b));
  }).sort((a, b) => xpg(b, g) - xpg(a, g));
  if (!cands.length) return null;
  const inId = cands[0], gain = xpg(inId, g) - xpg(outId, g);
  return { outId, inId, gain };
}
// Your own players with a flag that matters this gameweek (noChance, or a chance under 75% from FPL), and what the plan
// does with them (moves null: there's no plan yet, so only the flag). When a flagged player is in the GW0 starting XI
// and isn't being sold now, offer a 1-click bench swap if a legal unflagged sub exists (FL-394).
function decisionFlags(moves, team = null) {
  const g0 = PG[0], ps = D.squad.map(s => P[s.id]).filter(flagged);
  if (!ps.length) return "";
  const names = a => andList(a.map(p => esc(p.name))), when = p => moves?.find(m => m.out === p.id)?.gw;
  const out = ps.filter(noChance), now = ps.filter(p => when(p) === g0), later = ps.filter(p => when(p) > g0), stay = ps.filter(p => !when(p));
  const head = [out.length ? `${names(out)} ${out.length === 1 ? "has" : "have"} no chance of playing in GW${g0}.` : "", ...ps.filter(p => !noChance(p)).map(p => `${esc(p.name)} has a ${p.chance}% chance of playing in GW${g0}.`)].filter(Boolean).join(" ");
  const does = !moves ? "" : ps.length === 1 ? (now.length ? "This plan sells him now." : later.length ? `This plan sells him in GW${when(ps[0])}.` : "This plan keeps him.")
    : `This plan ${andList([now.length && `sells ${names(now)} now`, later.length && `sells ${names(later)} later`, stay.length && `keeps ${names(stay)}`].filter(Boolean))}.`;
  const starter = ps.find(p => when(p) !== g0 && team?.xi?.includes(p.id));
  const swap = starter && !SOLVE.busy ? flagBenchSwap(team, g0, starter.id) : null;
  const swapBtn = swap ? `<button type="button" class="btn sm" data-flagswap="${swap.outId}:${swap.inId}">Start ${esc(P[swap.inId].name)}${swap.gain > 0.05 ? ` (${sgn(swap.gain)} xP)` : ""}</button>` : "";
  return `<p class="dec-flag${out.length ? " bad" : ""}${swapBtn ? " dec-act" : ""}"><span><b>${head}</b> ${ps.length === 1 && ps[0].news ? `${esc(ps[0].news)}. ` : ""}${does}</span>${swapBtn}</p>`;
}

// The Chip Coach says to play a chip this gameweek and your plan doesn't (FL-387): said here too, with the button that adds it.
// It weighs the build's pick, not your changes, so nothing more is claimed. Hold, or no advice: nothing.
function coachLine(g) {
  const r = coachPlay(g);
  if (!r || SB.chips?.[r.key] === g || SOLVE.busy) return "";
  return `<p class="dec-flag dec-coach"><span><b>Chip Coach: play your ${CHIP_NAME[r.key]} in GW${g}.</b> ${r.forced ? `Use it now or lose a chip after GW${r.to}.` : `Projected gain: ${sgn(r.gain)} points.`}</span><button type="button" class="btn sm" data-chipplan="${coachPin(r, g)}">Add it</button></p>`;
}

/* ---------- try a move (FL-386) ---------- */
// Tap a player, try a replacement: the best plan built around that swap, against the model's pick (the ★ in the row).
// The swap is booked (rules.bookings) and the rest is solved again with your own settings, making as many moves this
// week as the pick does (more only when the swap can't be paid for otherwise), so the difference is the swap's and not
// an extra transfer's. Nothing of yours changes until you press Use this plan.
//   - No row for these settings yet (a chip or rule set, no plans in the data): the pick is found first, and kept as the
//     row, so there's always something to compare with. If that fails, or no plan fits the swap, the card says why.
//   - The swap is already in the pick: said so, nothing is solved.
//   - A player your plan signed: the transfer that brought him in is booked too, or replaced if it's the same gameweek.
//   - A player your plan sells that same week: there's nothing to buy, so his row says Swap in and edits by hand.
//   - A Free Hit week, or a team with unsaved changes: there's no Try there (a Free Hit's moves can't be booked), only
//     Swap in. The plan or settings change while it runs, or you leave the player: it's stopped and dropped.
const SWAP = { n: 0, busy: false, key: "" };
const tryKey = () => JSON.stringify([D.meta.built, sbKey(), PG, SB.rules, SB.ov, SB.chips, OPT.keep, TEAM.on, SB.moves]);
const tryOpen = () => SWAP.out != null && SWAP.out === SB.sel && SWAP.gw === SB.gw && SWAP.key === tryKey();
const canTry = (g, inn = null) => !rbDirty() && SB.chips?.freehit !== g && !SB.moves.some(m => m.gw === g && m.out === inn);
function tryStop() { if (!SWAP.busy) return; SWAP.n++; SWAP.busy = false; SWAP.out = null; stopSolve(); }
// the transfers to book for "sell out, buy inn in gw": your plan's earlier ones that he needs, then the swap itself
function tryBookings(gw, out, inn) {
  const before = [], from = (o, g) => SB.moves.filter(m => m.in === o && m.gw <= g).sort((a, b) => b.gw - a.gw)[0];
  let o = out, m = from(o, gw);
  if (m?.gw === gw) { o = m.out; m = from(o, gw - 1); }
  const swap = { gw, out: o, in: inn };
  for (; m; m = from(m.out, m.gw - 1)) before.unshift({ gw: m.gw, out: m.out, in: m.in });
  return [...before, swap];
}
async function tryMove(out, inn) {
  if (SOLVE.busy) return toast("Optimise is still running. Try him when it's done, or stop it first.");
  tryStop();
  const g = SB.gw, g0 = PG[0], id = ++SWAP.n, book = tryBookings(g, out, inn), swap = book[book.length - 1], chips = SB.chips || {};
  Object.assign(SWAP, { busy: true, at: performance.now(), key: tryKey(), gw: g, out, in: inn, swap, err: "", res: null, same: false, first: !planChoices() });
  const live = () => SWAP.n === id && SWAP.busy, done = o => { if (live()) { Object.assign(SWAP, o, { busy: false }); render(); } };
  render(); setTimeout(tryTick, 500);
  try {
    if (SWAP.first) {
      const res = await optimiseMoves(S.mode, optInputs());
      if (!live() || !tryOpen()) return;
      keepChoices(res); SWAP.first = false; render();
    }
    const c = planChoices(), pick = c.list.find(x => x.k === c.rec);
    if (pick.moves.some(m => m.gw === g && m.out === swap.out && m.in === inn)) return done({ same: true, pick: pick.k });
    const base = optInputs().rules, clash = b => book.some(x => x.out === b.out || x.in === b.in);
    const rules = { ...base, bookings: [...(base.bookings || []).filter(b => !clash(b)), ...book] };
    // a captain you set who is being sold can't be kept from then on
    const ov = Object.fromEntries(Object.entries(SB.ov).map(([w, o]) => [w, +w >= g && o.cap === swap.out ? { ...o, cap: null } : o]));
    const free = chips.wildcard === g0 || chips.freehit === g0, booked = rules.bookings.filter(b => b.gw === g0).length;
    const least = Math.max(pick.n, booked), most = Math.max(least, Math.min(5, D.manager.free_transfers));
    let r = null, why = null;
    for (let n = least; !r && n <= (free ? least : most); n++) {
      try { r = await optimiseMoves(S.mode, { ov, rules, poolExtra: book.map(b => b.in), chips, week1Moves: free ? null : n, skipProfitRule: true }); }
      catch (e) { if (e.message === "stopped") throw e; why ||= e; }
      if (!live()) return;
    }
    if (!r) throw why;
    done({ res: asChoice("try", r.moves, r.solved, scoreMoves(r.moves, r.solved, chips), baseScore()), pick: pick.k });
  } catch (e) { done({ err: e.message || String(e) }); }
}
function tryTick() {
  if (!SWAP.busy) return;
  document.querySelectorAll(".try-secs").forEach(el => { el.textContent = `${Math.round((performance.now() - SWAP.at) / 1000)}s`; });
  setTimeout(tryTick, 500);
}
const trySwapText = (m, gw) => `${esc(P[m.out].name)} → ${esc(P[m.in].name)}${gw ? ` in GW${m.gw}` : ""}`;
function tryCard() {
  if (!tryOpen()) return "";
  const s = SWAP.swap, left = planLeft(s.gw), alone = xpFrom(s.in, s.gw, left) - xpFrom(s.out, s.gw, left), last = PG[PG.length - 1];
  const wrap = (top, body, acts) => `<section class="try" id="tryCard" tabindex="-1" aria-label="Trying ${trySwapText(s)}">${top}${body}<div class="acts">${acts}</div></section>`;
  const head = (v, cls, what) => `<p class="try-h"><b class="${cls}">${v}</b><span><strong>${trySwapText(s, s.gw !== PG[0])}</strong><small>${what}</small></span></p>`;
  const onlyHim = `<button type="button" class="btn sm" data-rbswap="${s.in}">Just swap him in</button>`, close = `<button type="button" class="btn sm" data-tryclose="1">Close</button>`;
  if (SWAP.busy) return wrap(head(sgn(alone), gainCls(alone), `his xP against ${esc(P[s.out].name)}'s, ${s.gw === last ? `GW${s.gw}` : `GW${s.gw} to GW${last}`}`),
    `<p class="note" role="status"><span class="opt-spin" aria-hidden="true"></span> ${SWAP.first ? "Finding the model's pick to compare with" : "Building the best plan around him"}… <span class="try-secs">${Math.round((performance.now() - SWAP.at) / 1000)}s</span></p>`,
    `${onlyHim}${pool.off ? "" : `<button type="button" class="btn sm" data-trystop="1">Stop</button>`}`);
  if (SWAP.err) return wrap(`<p class="try-h"><span><strong>${trySwapText(s, s.gw !== PG[0])}: no plan fits</strong></span></p>`, `<p class="note" role="status">${esc(SWAP.err.charAt(0).toUpperCase() + SWAP.err.slice(1))}.</p>`, onlyHim + close);
  const c = planChoices(), pick = c?.list.find(x => x.k === SWAP.pick);
  if (!pick) return "";
  if (SWAP.same) return wrap(`<p class="try-h"><span><strong>${trySwapText(s, s.gw !== PG[0])}</strong></span></p>`, `<p class="note" role="status">The model's pick already makes this move.</p>`, `<button type="button" class="btn sm primary" data-choice="${pick.k}">Use the model's pick</button>${onlyHim}${close}`);
  const x = SWAP.res, d = gainDiff(x.gain, pick.gain), level = Math.abs(d) <= 0.05;
  const rest = x.moves.filter(m => !(m.gw === s.gw && m.in === s.in)), now = nowMoves(rest), later = rest.length - now.length, hits = x.sc.weeks.reduce((a, w) => a + w.hits, 0);
  const extra = x.n > pick.n ? ` It makes ${nMoves(x.n)} in GW${PG[0]}, the pick ${pick.n || "none"}.` : "";
  const also = rest.length ? `With it: ${andList([...now.map(m => trySwapText(m)), later && `${nMoves(later)} later`].filter(Boolean))}.` : "No other moves with it.";
  return wrap(head(level ? "±0.0" : sgn(d), level ? "" : gainCls(d), "projected points against the model's pick, with the best plan around this move"),
    `<p class="note" role="status">${also}${extra}${hits ? ` Takes ${hits === 1 ? "one hit" : `${hits} hits`} (−${4 * hits}), already counted.` : ""}${d > 0.05 ? " The pick also weighs your bench and less certain later weeks, which these points don't show." : ""}</p>`,
    `<button type="button" class="btn sm primary" data-tryuse="1">Use this plan</button>${onlyHim}${close}`);
}
function tryUse() {
  if (!tryOpen() || !SWAP.res) return;
  const { moves, solved } = SWAP.res;
  SWAP.out = null; setPlan(moves, "custom", solved); SB.sel = null;
}

/* ---------- a chip for the gameweek on the pitch (FL-386) ---------- */
// The chips you can still play in gameweek g, beside the pitch. Choosing one, or taking it off, works the plan out again
// with it; Undo takes both back, and so does stopping it or finding no plan, so a chip is never left on a plan that
// wasn't made for it. No chip data: nothing is shown. None open that week: says from when, or that none are left.
function chipControl(g) {
  const all = D.chips || [], have = chipAt(g), open = Object.keys(CHIP_NAME).filter(k => chipWindow(k, g));
  if (!all.length) return "";
  if (SOLVE.busy) return `<span class="note chip-ctl">Optimising… <span class="solve-secs">${Math.round((performance.now() - (SOLVE.at || performance.now())) / 1000)}s</span></span>`;
  if (have) return `<button type="button" class="btn sm chip-ctl" data-chipset="" aria-label="Take ${CHIP_NAME[have]} off GW${g}">${CHIP_NAME[have]} ✕</button>`;
  if (open.length) return `<select class="sel chip-ctl" data-chippick="1" aria-label="Chip in GW${g}"><option value="">Add a chip</option>${open.map(k => `<option value="${k}">${CHIP_NAME[k]}${SB.chips?.[k] ? ` (move from GW${SB.chips[k]})` : ""}</option>`).join("")}</select>`;
  const next = Math.min(...all.filter(c => c.available && c.from > g).map(c => c.from));
  return !Number.isFinite(next) ? `<span class="note chip-ctl">No chips left</span>` : PG.includes(next) ? `<button type="button" class="btn sm chip-ctl" data-sbgw="${next}">Chips from GW${next}</button>` : `<span class="note chip-ctl">Chips from GW${next}</span>`;
}
async function playChip(k, g, also = {}) {   // also: more chips to set with it ({key: gw}), as the Chip Coach pairs a Wildcard with a Bench Boost
  if (SOLVE.busy) return;
  const has = chipAt(g), before = () => JSON.stringify(fullPlan());
  tryStop();
  setChipPin(k || has, k ? g : null, also);
  const back = SB.prev, was = before();
  await optimiseTeam();
  if (SOLVE.busy || !back) return;
  const failed = /^(stopped|Re-plan failed)/.test(SOLVE.msg) && before() === was;
  if (failed) { SB.prev = back; undoPlan(); SOLVE.key = optResKey(); render(); return toast(SOLVE.msg === "stopped" ? "Stopped. Your plan hasn't changed." : `No plan found with ${CHIP_NAME[k || has]}. Your plan hasn't changed.`); }
  SB.prev = back; render();
  toast(k ? `Plan worked out again with ${andList([[k, g], ...Object.entries(also)].map(([x, w]) => `${CHIP_NAME[x]} in GW${w}`))}.` : `Plan worked out again without ${CHIP_NAME[has]}.`);
}

/* ---------- the panel ---------- */
function decisionRow(c, pick, wait, cur) {
  const ref = wait ? wait.gain : 0;
  if (c.list.length < 2) return "";
  return `<div class="dec-row" style="--n:${c.list.length}" role="group" aria-label="Moves in GW${PG[0]}: projected points against ${wait ? "waiting a week" : "no transfers"}">${c.list.map(x => {
    const v = x === wait ? "0" : sgn(gainDiff(x.gain, ref)), name = x.n ? nMoves(x.n) : "Wait";
    return `<button type="button" data-choice="${x.k}" aria-pressed="${x === cur}" ${SOLVE.busy ? "disabled" : ""} class="${x === pick ? "rec" : ""}" aria-label="${name}, ${v}${x === pick ? ", the model's pick" : ""}"><span>${name}</span>${x === pick ? `<i aria-hidden="true">★</i>` : ""}<b>${v}</b></button>`;
  }).join("")}</div>`;
}
function moveDecision(sum) {
  const g0 = PG[0], on = !TEAM.on, c = planChoices(), pick = c?.list.find(x => x.k === c.rec), wait = c?.list.find(x => !x.n);
  const cur = c && on ? c.list.find(x => sameMoves(x.moves, SB.moves)) : null, ref = wait ? wait.gain : 0;
  const moves = on ? SB.moves : pick ? pick.moves : [], n = nowMoves(moves).length, sc = on || !pick ? sum : pick.sc, w0 = sc.weeks[0];
  // the plan on screen; the same moves as a button in the row show that button's figure
  const total = (cur || (on ? sum : pick || sum)).gain, gain = gainDiff(total, ref);
  const home = homeTeam().locked, same = home && sameAsHome(), over = on ? lockProblem() : "", locked = on && same, chip = Object.entries(SB.chips || {}).sort((a, b) => a[1] - b[1]).map(([k, g]) => `${CHIP_NAME[k]} in GW${g}`);
  // your FPL team is on the pitch but you have a plan of your own (the Planner opens this way after a reload): say so, and
  // offer the way back, so the model's pick isn't taken for it. The build's own plan, never used, isn't yours.
  const mine = !on && TEAM.plan && !SB.auto ? TEAM.plan.moves : null, mineLocked = !!mine?.length && home && sameMoves(mine, homeTeam().plan.moves);
  const optimise = l => `<button type="button" class="btn primary opt-go" data-optimise="1">${l}</button>`;
  const main = SOLVE.busy ? solveBusy() : over ? optimise("Optimise again") : mineLocked ? `<button type="button" class="btn primary opt-go" data-teamview="plan">Show my plan</button>` : !on ? optimise("Optimise my team")
    : locked ? `<button type="button" class="btn primary opt-go" data-howto="${g0}">${howtoLabel(g0)}</button>` : `<button type="button" class="btn primary opt-go" data-lockin="1">Lock in</button>`;
  const say = over ? "Finds the best plan at today's prices." : mineLocked ? "Then follow the steps to make its moves on FPL." : !on ? "Shows the plan on the pitch. Nothing changes on FPL." : locked ? "Locked in. Home shows this team." : home ? "Home shows an earlier version you locked in." : "Home shows your FPL team until you lock this in.";
  const what = optSay();
  const title = !on && !pick ? "Find your best moves" : n ? `Make ${nMoves(n)} now` : "Wait this week";
  const label = on ? (cur && cur === pick && !chip.length ? "Your plan, the model's pick" : "Your plan") : pick ? "Model's pick" : `GW${g0}`;
  const why = over ? "" : c ? decisionWhy(c, pick, wait, cur, total, on)
    : optLimits().length ? `Set in Options: ${optLimits().map(esc).join(", ")}. Optimise to compare waiting with making moves on those terms.`
      : `This update has no ready-made plan for these ${PG.length} gameweeks. Optimise works one out here in your browser.`;
  const acts = [mineLocked ? `<button type="button" class="btn sm" data-optimise="1">Optimise my team</button>` : mine?.length ? `<button type="button" class="btn sm" data-teamview="plan">Show my plan</button>` : "",
    on && !over && !locked && c && cur !== pick ? `<button type="button" class="btn sm" ${c.solved ? `data-choice="${pick.k}"` : `data-optimise="1"`}>Use the model's pick</button>` : "",
    on && !over && !c ? `<button type="button" class="btn sm" data-optimise="1">Optimise again</button>` : "",
    home ? `<button type="button" class="btn sm" data-unlock="1">Unlock</button>` : "",
    SB.prev ? `<button type="button" class="btn sm" data-undoplan="1">Undo</button>` : "",
    on && SB.moves.length && !getDrafts().some(draftIsActive) ? `<button type="button" class="btn sm" data-draftsave="1">Save plan</button>` : "",
    on && SB.moves.length ? `<button type="button" class="btn sm" data-reset="1">Clear moves</button>` : ""].join("");
  return `<section class="panel dec" id="planDecision" aria-labelledby="decH">
    <div class="dec-top"><div><p class="dec-lbl">${label}${chip.length ? ` · ${andList(chip)}` : ""}</p><h3 id="decH" tabindex="-1">${title}</h3></div>
      ${(on ? moves.length && (n || !c) : n) && !over ? `<p class="dec-gain"><b class="${gainCls(gain)}">${sgn(gain)}</b><small>projected points<br>vs ${wait ? "waiting a week" : "no transfers"}</small></p>` : ""}</div>
    ${c ? decisionRow(c, pick, wait, cur) : ""}
    ${over ? `<p class="dec-flag bad"><b>${esc(over)}</b> FPL won't accept it until that's fixed.</p>` : why ? `<p class="dec-why">${why}</p>` : ""}
    ${mine?.length ? `<p class="dec-why">Your own plan (${nMoves(mine.length)}) is ${mineLocked ? "locked in" : "still saved"}.</p>` : ""}
    ${coachLine(g0)}
    ${decisionFlags(on || pick ? moves : null, w0.team)}
    ${moves.length ? `<div class="mv-list">${movesHTML(moves, on && !SOLVE.busy)}</div>` : ""}
    ${on || pick ? decisionDetails({ c, pick, wait, on, moves, sc, w0, total, same }) : ""}
    <div class="dec-go">${main}${what ? `<p class="opt-say" role="status">${what}</p>` : `<p class="dec-say">${say}</p>`}</div>
    ${acts && !SOLVE.busy ? `<div class="acts">${acts}</div>` : ""}
  </section>`;
}
// The pick's margin is measured on the optimiser's own total (bench counted, later weeks weighed a little less), not on
// the figures in the row, so a choice with more moves can show more than the margin above it: the text says why.
function decisionDetails({ c, pick, wait, on, moves, sc, w0, total, same }) {
  const margin = D.plan_rules?.recommend_margin, ref = wait ? wait.gain : 0, later = laterMoves(moves), folded = laterInDetails(moves), weeks = [...new Set(later.map(m => m.gw))];
  const more = c?.list.filter(x => x.n > pick.n).sort((a, b) => b.gain - a.gain)[0], d = more ? gainDiff(more.gain, pick.gain) : 0;
  const free = `${w0.chip === "wildcard" || w0.chip === "freehit" ? `${nMoves(w0.n)}, covered by your ${CHIP_NAME[w0.chip]}` : w0.hits ? `${nMoves(w0.n)}, ${w0.ft} free` : `${w0.n} of ${w0.ft} free used`}${w0.hits ? ` · <span class="down">${w0.hits} hit${w0.hits === 1 ? "" : "s"} (−${4 * w0.hits})</span>` : ""} · ${w0.bank < 0 ? `<span class="down">${money(-w0.bank)} over</span>` : `${money(w0.bank)} left`}`;
  return `<details class="dec-det" data-pefold="weeks" ${PE.weeks ? "open" : ""}><summary><span class="note">${free}</span><span class="dec-more">${folded ? `${weeks.length === 1 ? `GW${weeks[0]}` : "Later"} moves, details` : "Details"}</span></summary><div class="dec-body">
    ${folded ? `<div class="mv-wk"><h4><span>${andList(weeks.map(g => `GW${g}`))}</span><small>can still change</small></h4>${later.map(m => moveRow(m, moves, on && !SOLVE.busy)).join("")}</div>` : ""}
    ${c && c.list.length > 1 && margin != null ? `<p class="note">★ is the model's pick: the fewest moves within ${f1(margin)} points of the best.${d <= 0.05 ? "" : ` Making ${more.n} projects ${f1(d)} more${d > margin ? " here, but not once your bench and less certain later weeks are weighed." : ", too little to use another transfer."}`}</p>` : ""}
    ${wait?.moves.length ? `<p class="note">Waiting still makes moves in later weeks, so it already gains ${f1(wait.gain)} on never transferring. This plan gains ${f1(total)}. The difference is what acting now is worth.</p>` : ""}
    <p class="note">Gains cover ${PG.length > 1 ? `GW${PG[0]}–GW${PG[PG.length - 1]}` : `GW${PG[0]}`}, ${GAIN_NOTE()}.</p>
    ${pvSolveNote(pick && !c.solved ? D.plans[pick.k] : null)}${pvIfFixtures()}
    <div class="tablebox"><table><thead><tr><th>GW</th><th class="n">FT</th><th class="n">Moves</th><th class="n">Bank</th><th>Captain</th><th class="n">xP</th></tr></thead><tbody>${sc.weeks.map(w => `<tr><td>GW${w.gw}</td><td class="n">${w.ft}</td><td class="n">${w.n}</td><td class="n">${w.bank.toFixed(1)}</td><td>${esc(P[w.team.cap]?.name || "–")}</td><td class="n">${f1(w.team.pts)}</td></tr>`).join("")}</tbody></table></div>
    ${nowMoves(moves).map(m => `<div class="sg-why"><b>${esc(P[m.out].name)} → ${esc(P[m.in].name)}</b><br><b>Out:</b> ${whyOut(m.out, PG[0])}<br><b>In:</b> ${whyIn(m.in, PG[0])}</div>`).join("")}
    <p class="note">Planning only: nothing is sent to FPL. Saved on this device${typeof syncReady === "function" && syncReady() ? " and synced" : ""}. A move beyond your free transfers costs 4 points. Players bought in the plan sell back at today's price.</p>
    ${on || same ? "" : `<div class="acts"><button type="button" class="btn sm" data-lockin="1">Lock in with no transfers</button></div>`}</div></details>`;
}
function bindDecision() {
  document.querySelectorAll("[data-choice]").forEach(b => { b.onclick = () => { const k = b.dataset.choice, inRow = !!b.closest(".dec-row"); useChoice(k); render(); (inRow && document.querySelector(`.dec-row [data-choice="${k}"]`) || $("#decH"))?.focus({ preventScroll: true }); }; });
  const on = (sel, fn) => document.querySelectorAll(sel).forEach(b => { b.onclick = () => fn(b); });
  if (SWAP.busy && !tryOpen()) tryStop();
  on("[data-try]", b => { tryMove(SB.sel, +b.dataset.try); $("#tryCard")?.focus({ preventScroll: true }); });
  on("[data-trystop]", () => { tryStop(); render(); $("#selHead")?.focus({ preventScroll: true }); });
  on("[data-tryclose]", () => { SWAP.out = null; render(); $("#selHead")?.focus({ preventScroll: true }); });
  on("[data-tryuse]", () => { tryUse(); render(); $("#decH")?.focus(); });
  on("[data-flagswap]", b => {
    const [outId, inId] = b.dataset.flagswap.split(":").map(Number), g0 = PG[0];
    if (!P[outId] || !P[inId]) return;
    rememberPlan();
    if (TEAM.on) { TEAM.on = false; SB.auto = false; }
    setOv(g0, o => {
      o.start = [...new Set([...(o.start || []).filter(i => i !== outId), inId])];
      o.bench = [...new Set([...(o.bench || []).filter(i => i !== inId), outId])];
    });
    render();
    toast(`Benched ${P[outId].name}, started ${P[inId].name} for GW${g0}.`);
  });
  on("[data-chipset]", () => playChip(null, SB.gw));
  document.querySelectorAll("[data-chippick]").forEach(el => { el.onchange = () => { if (el.value) playChip(el.value, SB.gw); }; });
  document.querySelectorAll(".mv-later").forEach(d => { d.ontoggle = () => { MOVES.later = d.open; }; });
}
