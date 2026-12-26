// Tap-to-explain terms.
/* ---------- tap-to-explain ---------- */
const GLOSS = {
  xpm: ["xP per £m", "Projected points over the gameweeks counted (Σ xP) divided by the player's price. A value measure: higher means more points for the money. A * means some of those gameweeks have no projection."],
  xp: ["xP (projected points)", "The points the model expects a player to score, averaged over all the ways a match can go. 4–5 is a strong week for most players."],
  xgi: ["xGI", "Expected goal involvement: expected goals (xG) plus expected assists (xA). It measures the quality of chances a player gets or creates, regardless of whether they went in. Per 90 = per full match."],
  eo: ["EO (effective ownership)", "The share of managers who own a player, with captains counted twice. A player at 150% EO gains the field 1.5 points for every point he scores, so if you don't own him, you lose ground when he does well."],
  nailed: ["Nailed", "How sure a player is to start and play most of the game, from 0 to 100. It uses his recent starts, how long he plays and any injury flag. 85+ is nailed on; under 60 is a rotation risk."],
  spread: ["Spread vs field", "How far your score typically lands from the ownership sample named on the screen in a gameweek. ±5 means you'll usually be within about 5 points of them. Lower is safer; higher is riskier, but gives you more chance to climb."],
  swing: ["Swing", "How much a player's projected points move you against the field: your share of his points minus theirs. A negative swing means the field gains on you if he delivers."],
  bps: ["BPS (bonus point system)", "FPL's in-match score for every action: goals, key passes, tackles, saves and more. The top 3 BPS in each match earn 3, 2 and 1 bonus points."],
  bigchance: ["Big chance", "A shot worth 0.3 xG or more: a clear chance a player would usually be expected to score, such as a one-on-one or a close-range header. Opta's own definition is similar."],
  inbox: ["Shots in the box", "Shots taken from inside the penalty area, where most goals come from. More reliable than total shots, which include long-range efforts."],
  created: ["Chances created", "Shots a player set up with a pass (key passes). Big chances created are those worth 0.3 xG or more."],
  ft: ["Free transfers", "You get 1 a week and can bank up to 5. Moves beyond your free transfers cost 4 points each (a hit)."],
  hit: ["Hit", "A transfer beyond your free ones costs 4 points. Worth it only if the new player outscores the old one by more than 4 over the weeks you keep him."],
  dc: ["Defensive contributions (DC)", "2 points for reaching a defensive threshold in a match: 10 clearances, blocks, interceptions and tackles for defenders, or 12 (including recoveries) for midfielders and forwards."],
  xmins: ["xMins", "Expected minutes next gameweek, from recent starts and FPL's chance-of-playing flag."],
  verdict: ["Verdicts", "Strong: a clear gain worth acting on. Marginal: a small edge. Coin flip: the options are too close for the model to call, so go with your judgement. The cut-offs follow the decision: a transfer needs 3+ points over the plan for Strong, a captain or bench swap 2+ points that week (Marginal from 1.5). Tested on two past seasons: one-week calls closer than 1.5 points came off only about half the time. Field's pick (a separate tag, not a verdict): most managers in the named sample captain him."],
  strategy: ["Plan goal", "Maximises your projected points over the plan length (minus hits, plus banked free transfers). Use the 'For your rank' options in the Planner when you want a safe captain, gamble captain or gamble move."],
  strength: ["Team strength %", "From the model's attack and defence ratings. Strength = share of the available points (3 a game) a team would expect against an average side on a neutral ground: 50% is mid-table, 70%+ is title form. Attack = goals scored vs the league average (120% = 20% more). Defence = how few they concede vs average (120% = concede about a sixth less)."],
  gap: ["Gap", "How many total points each manager is ahead of you (+) or behind you (−)."],
  chipsleft: ["Chips left", "Each manager's chips for this half of the season (GW1–19, then a new set from GW20): WC Wildcard, FH Free Hit, BB Bench Boost, TC Triple Captain. Greyed out = already used. A rival with Triple Captain or Bench Boost left can make up a lot of ground in one week."],
  horizon: ["Plan length", "How many gameweeks the planner, suggestions and Optimise look ahead. 3 GWs favours players with good short-term fixtures. 6 GWs favours longer-term value and fewer hits. Moves after the last gameweek are kept but don't count."],
  decision: ["Decision score", "Grades your captain, starting XI and transfers against what the model projected before each deadline, so luck doesn't count. Captain = xP you gave up by not picking the model's top captain from your XI. XI = xP lost by your bench choices. Moves = projected points gained by your transfers over the next 3 GWs, minus hits."],
  luck: ["Luck", "Points you actually scored minus what your team was projected to score. Over a season this should even out near zero; a big positive number means things went your way."],
  outcomes: ["Haul and blank chances", "From simulating each match thousands of times: whether he starts, how many his team scores and concedes, his share of goals and assists, clean sheets, bonus and cards. 10+ is a haul (20+ as captain). 2 or fewer is a blank. The likely range covers 8 of 10 simulated outcomes. Checked against 2025/26 and this season, these chances beat a simple bell curve around xP."],
  liverank: ["Live rank", "An estimate. About 700 managers from across the rankings (the 500 around you plus 10 at each of 20 rank points) are scored live with the same match data as you, then your total is placed among them. How close it lands to FPL's final rank has not been measured yet, so treat it as a rough guide; FPL's own rank updates later in the evening."],
  oop: ["Out of position", "FPL fixes each player's position for the season, but managers move players around. A defender who plays on the wing still scores like a defender: 6 points a goal and 4 for a clean sheet, plus the chances of a winger. Positions here come from Understat: D defender, M midfielder, F forward; two letters means he plays both."],
  rating: ["Squad rating", "How good your 15 are for the next few gameweeks if you make no transfers. 50 is the average top-10k team, 100 is the best squad you could buy for your money, 0 is 30% fewer projected points than the top-10k average. Grades compare each position's best players with the best squad's: A is 95%+ of it, B 85%+, C 75%+."],
  l4: ["L4 / L6", "Over the last 4 or 6 gameweeks. Recent form, which reacts faster to changes in role or team than whole-season numbers."],
};
function term(key, label) { return `<button type="button" class="term" data-term="${key}">${label ?? GLOSS[key]?.[0] ?? key}</button>`; }
function showTerm(btn) {
  const g = btn.dataset.fxtip ? [btn.dataset.fxtip.split(":")[0], btn.dataset.fxtip.slice(btn.dataset.fxtip.indexOf(":") + 1).trim()] : GLOSS[btn.dataset.term]; if (!g) return;
  let tip = $("#tip");
  if (!tip) { tip = document.createElement("div"); tip.id = "tip"; tip.setAttribute("role", "dialog"); }
  (btn.closest("dialog") || document.body).appendChild(tip);   // an open pop-up covers the page, so a tip for something in it goes inside it
  tip.innerHTML = `<b>${esc(g[0])}</b><p>${esc(g[1])}</p>`;
  tip.hidden = false;
  const r = btn.getBoundingClientRect(), w = Math.min(320, innerWidth - 32);
  tip.style.width = w + "px";
  tip.style.left = Math.max(16, Math.min(innerWidth - w - 16, r.left)) + "px";
  const below = r.bottom + 8, h = tip.offsetHeight;
  tip.style.top = (below + h > innerHeight - 12 ? Math.max(12, r.top - h - 8) : below) + "px";
}
// A chart whose marks are too small for a finger ([data-neartip]): a tap anywhere on it picks the nearest mark (FL-378)
function nearTip(e) {
  const box = e.target.closest("[data-neartip]"); if (!box) return null;
  const far = m => { const r = m.getBoundingClientRect(); return Math.hypot(e.clientX - (r.left + r.right) / 2, e.clientY - (r.top + r.bottom) / 2); };
  return [...box.querySelectorAll("[data-fxtip]")].sort((a, b) => far(a) - far(b))[0] || null;
}
document.addEventListener("click", e => {
  const t = e.target.closest(".term, [data-fxtip]") || nearTip(e);
  if (t) { e.preventDefault(); e.stopPropagation(); showTerm(t); return; }
  const tip = $("#tip"); if (tip && !tip.hidden && !e.target.closest("#tip")) tip.hidden = true;
}, true);
// Home's "Details" folds float over the cards on wide screens (views.css): a click elsewhere or Escape closes them
const closeFolds = keep => { if (matchMedia("(min-width: 1101px)").matches) document.querySelectorAll(".hub .dc-fold[open]").forEach(d => { if (d !== keep) d.open = false; }); };
document.addEventListener("click", e => closeFolds(e.target.closest?.(".dc-fold")));
document.addEventListener("keydown", e => { if (e.key === "Escape") closeFolds(); });
document.addEventListener("keydown", e => { if (e.key === "Escape") { const tip = $("#tip"); if (tip) tip.hidden = true; } });
addEventListener("scroll", () => { const tip = $("#tip"); if (tip) tip.hidden = true; }, { passive: true });
