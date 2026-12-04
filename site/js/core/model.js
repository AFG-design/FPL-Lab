// Fixture colouring, projections and the lineup/captain rules (same maths as the optimiser).
/* ---------- helpers ---------- */
function attClass(x) { return x >= 1.9 ? "d1" : x >= 1.5 ? "d2" : x >= 1.15 ? "d3" : x >= 0.85 ? "d4" : "d5"; }
const fxFor = (tid, g) => T[tid].fx[g] || [];
// the forecast period's gameweeks (S.xh, FL-156), cut to the gameweeks the data has
const fcGws = () => GWS.slice(0, Math.min(S.xh, GWS.length));
// "GW11" for one gameweek, "next 5" for more: the label every forecast figure carries
const fcLabel = () => { const g = fcGws(); return g.length === 1 ? `GW${g[0]}` : `next ${g.length}`; };
// one player's projected points over some gameweeks: {sum, n (gameweeks with a number), of}. Missing data is shown, not
// filled in: a gameweek with a fixture but no xP is left out of the sum (n < of, and the figure is marked "*"); a blank
// (no fixture) counts as 0 because he can't score; a double gameweek is one xP figure already, counted once.
function xTotals(p, gws) {
  let sum = 0, n = 0;
  gws.forEach(g => {
    const v = p.xp?.[g];
    if (v != null) { sum += v; n++; } else if (!fxFor(p.team, g).length) n++;
  });
  return { sum, n, of: gws.length };
}
const fcTot = p => xTotals(p, fcGws());
// the period switch, the same on Players and the xP table; 3, 5 and 6 only when the data has that many gameweeks
const fcButtons = (gws = GWS) => [1, 3, 5, 6].filter(h => h === 1 || h <= gws.length)
  .map(h => `<button type="button" data-xh="${h}" aria-pressed="${S.xh === h}">${h === 1 ? "Next GW" : `${h} GWs`}</button>`).join("");
// the figure as shown: the total, with "*" and a tooltip when some gameweeks have no projection
function fcTxt(p, bold = false) {
  const t = fcTot(p), v = bold ? `<b>${f1(t.sum)}</b>` : f1(t.sum);
  return t.n < t.of ? `${v}<span class="muted" title="Covers ${t.n} of ${t.of} gameweeks: no projection for the rest">*</span>` : v;
}
// The model settings the site restates, read from data.json (meta.model, written by build.py from
// fplmodel.DEFAULTS): home = home goal multiplier (away = 1 / home), cs_k = clean-sheet constant.
// Missing input: a data.json built before this field existed (only an offline copy cached before this change;
// data.json and these scripts deploy together) has no meta.model. This is the ONE place that falls back, to the
// values the model had always used up to then (1.05 and 0.9), so such a copy shows what its own build used.
// A meta.model that is present but broken never gets here: validate.py stops the publish.
const MODEL_BEFORE_META = { home: 1.05, cs_k: 0.9 };
function modelSet() { return D?.meta?.model || MODEL_BEFORE_META; }
// Clean-sheet chance for one match from expected goals against, as the model does it: exp(-cs_k x xGA).
// Every clean-sheet % on the site goes through here (Fixtures grid and swings, player sheet, team sheet).
function csChance(xga) { return Math.exp(-modelSet().cs_k * xga); }
const oppTxt = x => x.home ? T[x.opp].short : T[x.opp].short.toLowerCase();
function fxChips(p, from, n = 3) {
  // official FPL difficulty, with the number printed on each chip (see fdrChip)
  return GWS.filter(g => g >= from).slice(0, n).map(g => {
    const fx = fxFor(p.team, g);
    return fx.length ? fx.map(x => fdrChip(x, { gw: g, size: "xs" })).join("") : blankChip(g);
  }).join("");
}
const fxText = (p, g) => fxFor(p.team, g).map(x => `${T[x.opp].short} (${x.home ? "H" : "A"})`).join(" + ") || "Blank";
// Display only: null/missing FPL chance means unknown, never 0%. Keep real zero and other reported percentages.
const fplChance = (chance, missing = "!") => chance == null ? missing : `${chance}%`;
function flag(p) {
  if (p.status === "a") return "";
  return `<span class="flag ${p.status}" title="${esc(p.news)}">${fplChance(p.chance)}</span>`;
}
const xpg = (id, g) => (P[id]?.xp[g]) || 0;
// projections resting on our defaults (unknown return date, no chance given) rather than FPL data
const ASM_TIP = "Assumed — no official data";
const isAsm = (id, g) => !!P[id]?.assumed?.includes(+g);
const xpCell = (id, g) => isAsm(id, g) ? `<span class="asm" title="${ASM_TIP}">${f1(xpg(id, g))}</span>` : f1(xpg(id, g));
const xpFrom = (id, g, n = 99) => GWS.filter(x => x >= g).slice(0, n).reduce((a, x) => a + xpg(id, x), 0);

// strategy-aware values (same maths as the optimiser): Safe leans to what the field owns, Chase away from it
// Lineup and captain choice in the editor. These stay mild on purpose: the strategy plans and Re-plan use the
// optimiser's settings with points budgets (optimise.STRATEGY, data.plan_rules), and Play safe only breaks ties here
// (see adjXI) so it never gives up projected points.
const LAM = { balanced: 0, safe: 0.02, chase: -0.03 };
const STRAT = { balanced: {}, safe: { nailW: 0.5 }, chase: { haulW: 5 } };
// FL-300: FPL says he has no chance of playing this gameweek (optimise.no_chance, validate.no_chance): unavailable, or
// injured / suspended / not available with a 0% chance. A flag with no chance given isn't counted (the model assumes 50%).
const noChance = p => !!p && (p.status === "u" || (["i", "s", "n"].includes(p.status) && p.chance === 0));   // haulW: optimise.STRATEGY
// data.json keeps near/top10k as named samples with counts, captaincy, EO and a gameweek.
// Return the source with its numbers: never infer the label from a separately evaluated fallback.
// Keep the existing near-rank minimum of 100. Missing/empty samples are unavailable, not 0% ownership.
function fieldSample(C = D.crowd) {
  const usable = s => s?.n > 0 && s.eo && s.cap;
  const key = C?.near?.n >= 100 && usable(C.near) ? "near" : usable(C?.top10k) ? "top10k" : null;
  return key ? { data: C[key], key, label: key === "near" ? "managers near your rank" : "the top 10k", gw: C.gw } : null;
}
function fieldEO() { return fieldSample()?.data.eo || null; }
// Strategy extras as the optimiser has them, in every week: Chase rewards the chance of 10+ points (double for the
// captain), Play safe marks down starters who may not play (starters only). pts stays plain projected points.
const haulP = (i, g) => P[i]?.dist?.[g]?.[0] || 0;
// FL-164: what still differs when the captain call is a Coin flip (the projections are too close to call).
// haulChance: the model's chance of 10+ points in GW g (dist[g][0], simulated), a projection. Missing distribution:
// null, shown as "no projection", never 0%.
function haulChance(i, g) { const v = P[i]?.dist?.[g]?.[0]; return Number.isFinite(v) ? v : null; }
// leagueCaptains: how a mini-league's managers captained in the crowd sample's gameweek (actual picks, not a forecast
// of this week). The armband is the pick FPL counts double or triple (multiplier 2 or 3). You are left out. Only the
// managers in this update are counted (for a big league, the top of its table), so callers say "of N".
// Missing: no league, or no manager with picks -> null, and the caller says the sample is unavailable.
function leagueCaptains(lg, ids) {
  const caps = (lg?.rows || []).filter(r => !r.me && Array.isArray(r.picks)).map(r => (r.picks.find(([, m]) => m >= 2) || [null])[0]);
  if (!caps.length) return null;
  const tally = {};
  caps.forEach(c => { if (c != null) tally[c] = (tally[c] || 0) + 1; });
  const top = Object.entries(tally).sort((a, b) => b[1] - a[1])[0];
  return { n: caps.length, of: ids.map(id => ({ id, k: tally[id] || 0 })), top: top ? { id: +top[0], k: top[1] } : null };
}
const pctTxt = v => v == null ? "no projection" : `${Math.round(v * 100)}%`;
function adjXI(i, g) {
  // Play safe: projected points decide, the safety terms only break ties (no points given up)
  if (S.mode === "safe") return xpg(i, g) + 1e-3 * adjXIraw(i, g);
  return adjXIraw(i, g);
}
function adjXIraw(i, g) {
  const lam = LAM[S.mode] || 0, eo = fieldEO(), x = xpg(i, g), st = STRAT[S.mode] || {};
  let v = x;
  if (st.haulW) v += st.haulW * haulP(i, g);
  if (st.nailW) v -= st.nailW * (1 - Math.min(100, P[i]?.nailed ?? 100) / 100) * x;
  if (!lam || !eo || PG.indexOf(g) > 1) return v;
  const k = 1 - 2 * (eo[i] || 0) / 100;
  // Chase only rewards differentials; it never pushes you to drop players the field owns
  return v - lam * variance(P[i].pos, x) * (lam < 0 ? Math.max(0, k) : k);
}
function adjCap(i, g) {  // value of the captain's extra multiplier (no nailed term, as in the optimiser)
  if (S.mode === "safe") return xpg(i, g) + 1e-3 * adjCapRaw(i, g);   // ties only, as in adjXI
  return adjCapRaw(i, g);
}
function adjCapRaw(i, g) {
  const lam = LAM[S.mode] || 0, eo = fieldEO(), x = xpg(i, g), st = STRAT[S.mode] || {};
  const v = x + (st.haulW ? st.haulW * haulP(i, g) : 0);
  if (!lam || !eo || PG.indexOf(g) > 1) return v;
  const k = 3 - 2 * (eo[i] || 0) / 100;
  return v - lam * variance(P[i].pos, x) * (lam < 0 ? Math.max(0, k) : k);  // matches the optimiser's captain term
}
// one captain rule everywhere, the optimiser's: the best value in the XI
function capPick(xi, g) {
  const order = xi.slice().sort((a, b) => adjCap(b, g) - adjCap(a, g));
  return { cap: order[0], vice: order[1] };
}
function bestXI(ids, g, ov = (SB && SB.ov ? SB.ov[g] : null), solved = null) {
  // Re-plan's own lineup and captain for this week, used only for the exact squad it was solved for and only when you
  // haven't set anything yourself that week (your choices always win). Otherwise (another squad, an older plan, no
  // Re-plan) the lineup is picked below as usual.
  const sol = solved?.[g], mineSet = ov && (ov.start?.length || ov.bench?.length || ov.cap || ov.vice);
  const useSol = !!sol && !mineSet && sol.sq.length === ids.length && sol.sq.every(i => ids.includes(i)) && sol.xi.includes(sol.cap);
  const fs = new Set(useSol ? sol.xi : ov?.start || []), fb = new Set(useSol ? [] : ov?.bench || []);
  const ps = ids.filter(i => P[i]).slice().sort((a, b) => adjXI(b, g) - adjXI(a, g));
  const MIN = { GKP: 1, DEF: 3, MID: 2, FWD: 1 }, MAX = { GKP: 1, DEF: 5, MID: 5, FWD: 3 };
  const xi = [], cnt = { GKP: 0, DEF: 0, MID: 0, FWD: 0 };
  const need = () => Object.keys(MIN).reduce((a, k) => a + Math.max(0, MIN[k] - cnt[k]), 0);
  const tryAdd = i => {
    const pos = P[i].pos;
    if (xi.includes(i) || xi.length >= 11 || cnt[pos] >= MAX[pos]) return false;
    cnt[pos]++;
    if (xi.length + 1 + need() > 11) { cnt[pos]--; return false; }  // keep the formation possible
    xi.push(i); return true;
  };
  ps.filter(i => fs.has(i)).forEach(tryAdd);                                  // your forced starters
  for (const pos of Object.keys(MIN)) ps.filter(i => P[i].pos === pos && !fb.has(i)).forEach(i => { if (cnt[pos] < MIN[pos]) tryAdd(i); });
  ps.filter(i => !fb.has(i)).forEach(tryAdd);
  ps.forEach(tryAdd);                                                         // only if benching left too few
  let out = ps.filter(i => !xi.includes(i) && P[i].pos !== "GKP");
  if (ov?.order?.length) { const rk = i => { const k = ov.order.indexOf(i); return k < 0 ? 99 : k; }; out = out.map((i, k) => [i, k]).sort((a, b) => rk(a[0]) - rk(b[0]) || a[1] - b[1]).map(x => x[0]); }  // your bench order
  const bench = useSol && sol.bench && !ov?.order?.length ? sol.bench.slice() : [...ps.filter(i => !xi.includes(i) && P[i].pos === "GKP"), ...out];
  // Captain and vice: your choice wins for each one on its own; whichever you left automatic is the best remaining
  // starter by adjCap. A choice for a player who isn't in this XI (benched, sold) is ignored and that role goes
  // back to automatic. If your vice is the model's own captain pick, the vice stands and the captain moves to the
  // next best starter (you set the vice deliberately; the captain was only the default).
  const capOv = useSol ? sol.cap : ov?.cap && xi.includes(ov.cap) ? ov.cap : null;
  const viceChoice = useSol ? sol.vice : ov?.vice;
  const viceOv = xi.includes(viceChoice) && viceChoice !== capOv ? viceChoice : null;
  const byCap = xi.slice().sort((a, b) => adjCap(b, g) - adjCap(a, g));
  const cap = capOv ?? byCap.find(i => i !== viceOv);
  const c = { cap, vice: viceOv ?? byCap.find(i => i !== cap) }, mine = !!capOv && !useSol;
  const pts = xi.reduce((a, i) => a + xpg(i, g), 0) + (c.cap ? xpg(c.cap, g) : 0);
  return { xi, bench, cap: c.cap, vice: c.vice, pts, capMine: mine, fromPlan: useSol };
}
