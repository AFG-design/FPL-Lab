// App state, constants and small formatting helpers.
const REPO = "AFG-design/FPL-Lab";
const S = { view: "week", plan: null, fxMode: "att", sort: "xp5", dir: -1, pos: "ALL", team: "ALL", maxp: "", q: "", cmp: [],
  stSort: "xgi90_4", stPos: "ATT", trendTeam: null, pitch: "plan", club: null, teamForm: null, teamSlot: null, teamRole: null, teamWin: "last5" };
let D, P, T, GWS, PG, MINE, SB;
const $ = (s, el = document) => el.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const f1 = x => (Math.round((x || 0) * 10) / 10).toFixed(1);
const sgn = x => (x > 0 ? "+" : x < 0 ? "−" : "±") + f1(Math.abs(x));
const money = x => "£" + Number(x).toFixed(1) + "m";
const rankFmt = n => n == null ? "–" : n.toLocaleString("en-GB");
// Club colours: an accent only (thin edges and dots), never a fill. Keyed by team short name.
const CLUB_COL = { ARS: "#db0007", AVL: "#670e36", BOU: "#da291c", BRE: "#e30613", BHA: "#0057b8", CHE: "#034694", COV: "#6cc5ef", CRY: "#1b458f", EVE: "#003399", FUL: "#8c8c8c", HUL: "#f5a12d", IPS: "#3a64a3", LEE: "#ffcd00", LIV: "#c8102e", MCI: "#6cabdd", MUN: "#da291c", NEW: "#8c8c8c", NFO: "#dd0000", SUN: "#eb172b", TOT: "#7a8bb0", WOL: "#fdb913", WHU: "#7a263a", BUR: "#6c1d45" };
const clubCol = p => CLUB_COL[T[p.team]?.short] || "var(--line-strong)";
const store = { get(k) { try { return JSON.parse(localStorage.getItem(k)); } catch (e) { return null; } }, set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} } };
const VIEWS = ["week", "afg", "planner", "rivals", "deadlines", "review", "fixtures", "team", "players", "stats", "xptable", "chips", "model", "health", "vsmodel", "school", "quiz"];
{ const v = store.get("fpl.view"); if (VIEWS.includes(v)) S.view = v; }
S.mode = ["balanced", "safe", "chase"].includes(store.get("fpl.mode")) ? store.get("fpl.mode") : "balanced";
S.ptab = ["suggest", "captains", "rules", "drafts"].includes(store.get("fpl.ptab")) ? store.get("fpl.ptab") : "suggest";
// Planner view tabs: your team as it is, one tab per strategy, side by side, and the editor
{ const v = store.get("fpl.pview");   // an older build stored a strategy name here: open Suggested on it
  S.pview = ["mine", "suggest", "compare", "edit"].includes(v) ? v : ["balanced", "safe", "chase"].includes(v) ? "suggest" : "mine";
  S.pstrat = ["balanced", "safe", "chase"].includes(store.get("fpl.pstrat")) ? store.get("fpl.pstrat") : ["balanced", "safe", "chase"].includes(v) ? v : "balanced"; }
S.stab = ["form", "ga", "leaders", "shots", "sp", "defence", "bonus", "value", "prices", "teams"].includes(store.get("fpl.stab")) ? store.get("fpl.stab") : "form";
S.teamWin = store.get("fpl.teamWin") === "season" ? "season" : "last5";
S.fxMode = ["fdr", "overall", "att", "def"].includes(store.get("fpl.fxMode")) ? store.get("fpl.fxMode") : "fdr";
S.horizon = [3, 5, 6].includes(store.get("fpl.horizon")) ? store.get("fpl.horizon") : 5;
function setHorizon(h) {
  S.horizon = h; store.set("fpl.horizon", h);
  PG = GWS.slice(0, Math.min(h, GWS.length)); _base = null; _sugg = { key: "", list: [] }; _pairs = { key: "", list: [] };
  if (!PG.includes(SB.gw)) SB.gw = PG[0];
}
// FL-156: the forecast period for player analysis (Players, Compare, the xP table, the player sheet): next GW (1), or the
// next 3, 5 or 6 gameweeks. One preference ("fpl.xh", the xP table's, carried forward) and separate from the Planner's
// horizon (S.horizon / PG): changing it never moves the Planner's weeks or the gameweek you're editing there.
S.xh = [1, 3, 5, 6].includes(store.get("fpl.xh")) ? store.get("fpl.xh") : 5;
function setForecast(h) { if ([1, 3, 5, 6].includes(h)) { S.xh = h; store.set("fpl.xh", h); } }
// Rivals: opens on My league → Standings every visit; the league (fpl.league) and pinned rivals (fpl.rivalPins, per
// league) are remembered in views/rivals.js. S.rival is the manager open head-to-head; S.hgw the Weekly honours week.
S.rtab = "league"; S.ltab = "standings"; S.rival = null; S.hgw = null;
if (location.hash && VIEWS.includes(location.hash.slice(1))) S.view = location.hash.slice(1);
