// "Make these moves": the plan for one gameweek written out in the order you'd do it on the FPL site.
function movesForGW(g) {
  const sc = scoreMoves(SB.moves), w = sc.weeks.find(x => x.gw === g) || sc.weeks[0];
  return { w, t: w.team, moves: SB.moves.filter(m => m.gw === w.gw) };
}
function formation(xi) { const c = { DEF: 0, MID: 0, FWD: 0 }; xi.forEach(i => { if (c[P[i].pos] != null) c[P[i].pos]++; }); return `${c.DEF}-${c.MID}-${c.FWD}`; }
// order note for a transfer: "tonight" only at FPL's 100% threshold; a fall only matters if it cuts your selling price
function priceNoteFor(prIn, prOut, out) {
  if (prIn >= 100) return "may rise tonight: do this first";
  if (prOut <= -100 && fallCostsYou(out)) return "may fall tonight: sell first";
  if (priceRising(prIn)) return "rising, not likely tonight";
  if (priceFalling(prOut) && fallCostsYou(out)) return "falling, not likely tonight";
  return "";
}
function movesSummaryData(g) {
  const { w, t, moves } = movesForGW(g), isNext = w.gw === D.meta.next_gw;
  const pr = id => isNext ? P[id].price_proj?.[0] : null;
  // transfers whose price may move at the next update go first
  const urgent = m => Math.max(pr(m.in) ?? 0, -(pr(m.out) ?? 0));
  const tx = moves.slice().sort((a, b) => urgent(b) - urgent(a)).map(m => ({
    out: m.out, in: m.in, sell: D.squad.some(s => s.id === m.out) && !SB.moves.some(x => x.in === m.out && x.gw < w.gw) ? sellPrice(m.out) : P[m.out].price,
    buy: P[m.in].price, note: priceNoteFor(pr(m.in) ?? 0, pr(m.out) ?? 0, m.out) }));
  const lines = ["GKP", "DEF", "MID", "FWD"].map(pos => [pos, t.xi.filter(i => P[i].pos === pos)]);
  return { gw: w.gw, w, t, tx, lines, isNext };
}
// The chip this gameweek's plan plays has to be turned on at FPL too, and nothing there reminds you (FL-387): a Wildcard or
// Free Hit before the transfers are confirmed, or they cost points; a Bench Boost or Triple Captain on the Pick Team page.
// null: no chip that week. cost: the hit FPL would take for these moves without it.
function chipStep(d) {
  const k = d.w.chip, name = CHIP_NAME[k];
  if (!k) return null;
  if (k === "bboost" || k === "3xc") return { name, tx: false, say: `Turn on your ${name} on FPL's Pick Team page, then save your team.` };
  const cost = 4 * Math.max(0, d.tx.length - d.w.ft);
  return { name, tx: true, say: `Turn on your ${name} before you confirm these transfers.${cost ? ` Without it, they cost ${cost} points.` : ""}${k === "freehit" && d.gw < 38 ? ` Your own squad comes back for GW${d.gw + 1}.` : ""}` };
}
const txCost = d => d.w.hits ? `−${4 * d.w.hits} hit` : chipStep(d)?.tx ? `covered by your ${chipStep(d).name}` : "free";
function movesSummaryText(g) {
  const d = movesSummaryData(g), n = i => P[i].name, out = [`FPL LAB plan for GW${d.gw}`];
  out.push(d.tx.length ? `Transfers (${d.tx.length}, ${txCost(d)}):` : "Transfers: none, roll the free transfer.");
  const chip = chipStep(d);
  if (chip?.tx) out.push(chip.say);
  d.tx.forEach((m, k) => out.push(`${k + 1}. Sell ${n(m.out)} (£${m.sell.toFixed(1)}m) → buy ${n(m.in)} (£${m.buy.toFixed(1)}m)${m.note ? ` [${m.note}]` : ""}`));
  if (d.tx.length) out.push(`Bank after: £${d.w.bank.toFixed(1)}m`);
  out.push(`Starting XI (${formation(d.t.xi)}):`);
  d.lines.forEach(([pos, ids]) => out.push(`  ${pos}: ${ids.map(n).join(", ")}`));
  out.push(`Bench order: ${d.t.bench.map((i, k) => `${k === 0 ? "GK" : k}. ${n(i)}`).join(", ")}`);
  out.push(`Captain: ${n(d.t.cap)} · Vice: ${n(d.t.vice)}`);
  if (chip && !chip.tx) out.push(chip.say);
  return out.join("\n");
}
// The button that opens this summary, and its heading, say what it holds: "Make these moves" only when the active plan
// has transfers in that gameweek; otherwise it's the lineup and captain to set ("Set your GW11 team"). Same test as
// the summary's own Transfers step (the plan's moves for that gameweek), not a proxy.
const howtoLabel = g => SB.moves.some(m => m.gw === g) ? "Make these moves on FPL" : `Set your GW${g} team on FPL`;
function openMovesSummary(g) {
  // the text is written now: Home opens this on its own team (withPlan), which is gone again by the time you press Copy
  const d = movesSummaryData(g), n = i => esc(P[i].name), text = movesSummaryText(g), chip = chipStep(d);
  $("#dlgBody").innerHTML = `<button class="x" aria-label="Close" id="dlgX">×</button>
    <h2>${d.tx.length ? "Make these moves" : "Set your team"} · GW${d.gw}</h2>
    <p class="note" style="margin:-8px 0 0">${esc(planName())}. Do them in this order on the FPL site.</p>
    <ol class="howto">
      <li><h3>Transfers ${d.tx.length ? `<span class="muted">${d.tx.length} move${d.tx.length > 1 ? "s" : ""}, ${txCost(d)}</span>` : ""}</h3>
        ${chip?.tx ? `<p class="dec-flag"><b>${chip.say}</b></p>` : ""}
        ${d.tx.length ? `<div class="moves">${d.tx.map(m => `<div class="move"><span class="out">▼ ${n(m.out)} <span class="muted mono">£${m.sell.toFixed(1)}m</span></span><span class="in">▲ ${n(m.in)} <span class="muted mono">£${m.buy.toFixed(1)}m</span></span>${m.note ? `<span class="pill warn">${m.note}</span>` : ""}</div>`).join("")}</div>
        <p class="note">Bank after: ${money(d.w.bank)}.</p>` : `<p class="muted" style="margin:0">None. Roll the free transfer.</p>`}
        ${d.isNext ? `<a class="btn sm" href="https://fantasy.premierleague.com/transfers" target="_blank" rel="noopener">Open FPL transfers ↗</a>` : ""}</li>
      <li><h3>Pick team <span class="muted">${formation(d.t.xi)}</span></h3>
        <dl class="xi-lines">${d.lines.map(([pos, ids]) => `<dt>${pos}</dt><dd>${ids.map(n).join(", ")}</dd>`).join("")}</dl>
        <p style="margin:6px 0 0"><b>Bench order:</b> ${d.t.bench.map((i, k) => `${k === 0 ? "GK" : k}. ${n(i)}`).join(" · ")}</p></li>
      <li><h3>Captain</h3><p style="margin:0"><b>C</b> ${n(d.t.cap)} · <b>V</b> ${n(d.t.vice)}</p>
        ${d.isNext ? `<a class="btn sm" href="https://fantasy.premierleague.com/my-team" target="_blank" rel="noopener" style="margin-top:8px">Open FPL pick team ↗</a>` : ""}</li>
      ${chip && !chip.tx ? `<li><h3>${chip.name}</h3><p class="dec-flag" style="margin:0"><b>${chip.say}</b></p></li>` : ""}
    </ol>
    <div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn primary" id="copyMoves">Copy as text</button><span class="note" id="copyMsg"></span></div>`;
  const dlg = $("#dlg"); dlg.showModal();
  $("#dlgX").onclick = () => dlg.close();
  $("#copyMoves").onclick = async () => {
    try { await navigator.clipboard.writeText(text); $("#copyMsg").textContent = "Copied."; }
    catch (e) { $("#copyMsg").textContent = "Couldn't copy here. Select the text above instead."; }
  };
}
