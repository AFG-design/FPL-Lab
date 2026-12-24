// Live scores: every match this gameweek on one results board, with badges, score, minute, scorers and your players.
const SCORE_VIEW = { scorers: false };   // goals and red cards under each match: off until asked for, kept while the page is open
function scoresStrip() {
  const L = D.live; if (!L || !L.fixtures?.length) return "";
  const now = Date.now(), soon = L.fixtures.some(f => !f.done);
  // show while the gameweek is on, and its results until the next deadline
  if (!soon && D.meta.deadline && new Date(D.meta.deadline) < now) return "";
  // Reuse Home's confirmed captaincy, including vice takeover and Triple Captain. Missing player rows:
  // keep the fixture scores, but show no player points and say that the player data is unavailable.
  const s_ = liveState(), mineRows = s_?.rows || [];
  const fx = L.fixtures.slice().sort((a, b) => (a.ko || "").localeCompare(b.ko || ""));
  const day = iso => new Date(iso).toLocaleDateString("en-GB", { weekday: "short", timeZone: "Europe/London" });
  const time = iso => new Date(iso).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/London" });
  const live = fx.filter(f => f.started && !f.done).length;
  // One row per match (FL-350): home on the left, score in the middle, away on the right. Each side holds its own scorers,
  // red cards and your players, so nothing needs a label saying whose it is.
  const row = f => {
    const st = f.done ? "ft" : f.started ? "live" : "pre", hs = f.hs ?? 0, as = f.as ?? 0, ev = f.ev || [];
    const mid = st === "pre" ? `<b class="mc-ko">${time(f.ko)}</b><span class="mc-st">${day(f.ko)}</span>`
      : `<b class="mc-sc">${hs}<i aria-hidden="true">–</i>${as}</b>${st === "live" ? `<span class="mc-st mc-live"><i aria-hidden="true"></i>${f.mins ? f.mins + "'" : "Live"}</span>` : '<span class="mc-st">FT</span>'}`;
    const side = s => {
      const tid = s === "h" ? f.h : f.a, lost = st === "ft" && (s === "h" ? hs < as : as < hs);
      // FPL lists an own goal under the scorer's own club; it is shown under the club it counted for
      const goals = ev.filter(e => (e[0] === "g" && e[1] === s) || (e[0] === "og" && e[1] !== s)).map(e => `${esc(e[2])}${e[3] > 1 ? ` ×${e[3]}` : ""}${e[0] === "og" ? " (og)" : ""}`);
      const reds = ev.filter(e => e[0] === "r" && e[1] === s).map(e => `<span class="mc-red"><i aria-hidden="true"></i><span class="sr">Red card: </span>${esc(e[2])}</span>`);
      const mine = mineRows.filter(r => r.team === tid && r.pos <= 11)
        .map(r => `<button data-p="${r.id}" class="mc-p">${esc(P[r.id]?.name || r.id)}${s_.mult(r) > 1 ? " (C)" : ""}<b>${st === "pre" ? "–" : r.live * s_.mult(r)}</b></button>`);
      return `<div class="mc-side ${s}${lost ? " lost" : ""}"><button data-team="${tid}" class="mc-club">${badge(tid, 28)}<span>${esc(T[tid].name)}</span></button>
        ${goals.length || reds.length ? `<p class="mc-ev">${[...goals.map(g => `<span>${g}</span>`), ...reds].join(" ")}</p>` : ""}
        ${mine.length ? `<div class="mc-mine">${mine.join("")}</div>` : ""}</div>`;
    };
    return `<article class="mcard ${st}" aria-label="${esc(T[f.h].name)} ${st === "pre" ? "v" : `${hs}–${as}`} ${esc(T[f.a].name)}">${side("h")}<div class="mc-mid">${mid}</div>${side("a")}</article>`;
  };
  return `<section class="scores${SCORE_VIEW.scorers ? " ev" : ""}" aria-label="GW${L.gw} scores">
    <div class="bar"><h2>GW${L.gw} scores${live ? ` <span class="pill good">${live} live</span>` : ""}</h2>${fx.some(f => f.ev?.length) ? `<button class="linkish" data-scorers aria-pressed="${!!SCORE_VIEW.scorers}">${SCORE_VIEW.scorers ? "Hide" : "Show"} scorers</button>` : ""}</div>
    ${s_ ? "" : '<p class="note">Player points unavailable: live squad data is missing.</p>'}
    ${s_ ? `<p class="note mc-key">With your starters' points${soon ? ", every 10 minutes" : ""}</p>` : ""}
    <div class="scoreboard">${fx.map(row).join("")}</div></section>`;
}
