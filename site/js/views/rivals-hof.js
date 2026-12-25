// FL-254: League History / Hall of Fame sub-tab in Rivals → My league.
//
// Reconstructs multi-season mini-league standings from current members' public FPL past seasons (/entry/{id}/history/,
// pre-loaded on league rows by crowd.py/build.py or fetched in batches via D.school.relay and cached in localStorage).
//
// Missing / late / ambiguous (each stated on the tab, never silently defaulted):
//   - Historical tables are reconstructed from CURRENT league members only; former members who left the league are not
//     in FPL's current standings and are noted in the disclaimer.
//   - Large leagues (>50 members): capped at the top 50 (or the build's tracked members when offline/no relay) with a
//     notice naming the sample size ("Top 50 of N managers" or "N tracked of M managers").
//   - A manager whose history request fails is kept in the current member list, counted in the missing-history notice,
//     and never aborts the rest of the league.
//   - League Started In defaults to the earliest season where at least 50% of members with loaded history were active,
//     so early solo seasons don't award uncontested titles; the user can change the start season freely.
//   - Ghost seasons (>30% below that season's mini-league average points, or overall rank > 5,000,000) are flagged and,
//     when "Exclude ghost seasons" is switched on, omitted from season standings and career averages.

const HOF_CAP = 50;
const HOF_CONCURRENCY = 6;
const HOF_GHOST_RATIO = 0.7;      // >30% below league average -> points < 0.70 * league mean
const HOF_GHOST_OR = 5000000;     // outside Top 5M overall

const HOF = {
  // filter & UI state
  startByLg: {},      // {leagueKey: "2021/22"} user-chosen start season override
  span: "all",        // "all" | "last5" | "last3"
  includeLive: false, // include the current in-progress season
  min2: false,        // require >= 2 seasons played for average-based rankings / table filter
  noGhost: false,     // exclude ghost seasons (>30% below league avg or OR > 5M)
  sort: "titles",     // table sort key
  dir: -1,            // -1 descending (or best-first for ranks), 1 ascending
  spot: null,         // spotlighted manager entry ID on the bump chart
  // custom League ID lookup state
  customId: "",
  customLg: null,     // {id, name, size, rows, capped}
  // async loading & share status
  busyKey: null,
  done: 0,
  total: 0,
  err: "",
  shareMsg: "",
  memPast: {},        // in-memory fallback cache {entry: [[season, pts, rank], ...]}
  failedIds: {},      // {leagueKey: [entry, ...]}
};

function hofSeasonTag() {
  const b = D?.meta?.built;
  if (!b) return "26_27";
  const d = new Date(b), y = d.getUTCFullYear(), m = d.getUTCMonth() + 1;
  const s = m >= 7 ? y : y - 1;
  return `${String(s).slice(-2)}_${String(s + 1).slice(-2)}`;
}
function hofLiveSeasonName() {
  const b = D?.meta?.built;
  if (!b) return "2026/27";
  const d = new Date(b), y = d.getUTCFullYear(), m = d.getUTCMonth() + 1;
  const s = m >= 7 ? y : y - 1;
  return `${s}/${String(s + 1).slice(-2)}`;
}
function hofCacheKey(entry) {
  return `fpl_history_${entry}_${hofSeasonTag()}`;
}
function hofNormalizePast(raw) {
  if (!Array.isArray(raw)) return null;
  const out = [], seen = new Set();
  for (const r of raw) {
    const s = Array.isArray(r) ? r[0] : r?.season_name;
    const pts = Array.isArray(r) ? r[1] : r?.total_points;
    const rk = Array.isArray(r) ? r[2] : r?.rank;
    if (typeof s === "string" && /^\d{4}\/\d{2}$/.test(s) && typeof pts === "number" && Number.isFinite(pts)
        && typeof rk === "number" && Number.isFinite(rk) && rk >= 1 && !seen.has(s)) {
      seen.add(s);
      out.push([s, Math.round(pts), Math.round(rk)]);
    }
  }
  return out.sort((a, b) => a[0].localeCompare(b[0]));
}
function hofGetCachedPast(entry, rowPast) {
  if (Array.isArray(rowPast)) {
    const norm = hofNormalizePast(rowPast);
    if (norm) { HOF.memPast[entry] = norm; return norm; }
  }
  if (HOF.memPast[entry]) return HOF.memPast[entry];
  const saved = store.get(hofCacheKey(entry));
  const norm = hofNormalizePast(saved);
  if (norm) { HOF.memPast[entry] = norm; return norm; }
  return null;
}
function hofSetCachedPast(entry, past) {
  const norm = hofNormalizePast(past) || [];
  HOF.memPast[entry] = norm;
  store.set(hofCacheKey(entry), norm);
  return norm;
}

// Batched concurrency limiter (runs at most `limit` promises at once and calls `onProgress(done, total)`).
async function hofBatchMap(items, limit, worker, onProgress) {
  const total = items.length, results = new Array(total);
  let next = 0, done = 0;
  async function runOne() {
    while (next < total) {
      const idx = next++;
      try { results[idx] = { ok: true, val: await worker(items[idx], idx) }; }
      catch (e) { results[idx] = { ok: false, err: e }; }
      done++;
      if (onProgress) onProgress(done, total);
    }
  }
  const n = Math.max(1, Math.min(limit || HOF_CONCURRENCY, total));
  await Promise.all(Array.from({ length: n }, () => runOne()));
  return results;
}

async function hofRelayGet(path, fetchFn = fetch) {
  const relay = D?.school?.relay;
  if (!relay) throw new Error("The FPL relay isn't configured in fpl_school.json.");
  let r;
  try { r = await fetchFn(relay.replace(/\/$/, "") + path, { cache: "no-store" }); }
  catch (e) { throw new Error("The FPL relay didn't answer."); }
  if (r.status === 404) return null;
  if (!r.ok) throw new Error(`FPL returned ${r.status}.`);
  return r.json();
}

// Ensures every member in `lg` (up to HOF_CAP) has their `past` array loaded, fetching missing ones via the relay.
async function hofEnsureLeague(lg, fetchFn = fetch) {
  if (!lg) return;
  const key = String(lg.id);
  const rows = (lg.rows || []).slice(0, HOF_CAP);
  const missing = rows.filter(r => hofGetCachedPast(r.entry, r.past) === null);
  if (!missing.length || HOF.busyKey === key) return;
  const relay = D?.school?.relay;
  if (!relay) {
    HOF.failedIds[key] = missing.map(r => r.entry);
    return;
  }
  HOF.busyKey = key; HOF.done = 0; HOF.total = missing.length; HOF.err = "";
  render();
  const failed = [];
  await hofBatchMap(missing, HOF_CONCURRENCY, async r => {
    const j = await hofRelayGet(`/entry/${r.entry}/history/`, fetchFn);
    if (!j || !Array.isArray(j.past)) throw new Error("no history");
    r.past = hofSetCachedPast(r.entry, j.past);
    return r.past;
  }, (done, tot) => {
    HOF.done = done; HOF.total = tot;
    if (S.view === "rivals" && S.ltab === "history") render();
  }).then(res => {
    res.forEach((x, idx) => { if (!x.ok) failed.push(missing[idx].entry); });
  });
  HOF.failedIds[key] = failed;
  HOF.busyKey = null;
  if (S.view === "rivals" && S.ltab === "history") render();
}

// Optional "Lookup by League ID" fallback: fetches page 1 (top 50) from `/leagues-classic/{id}/standings/`.
async function hofLookupLeague(id, fetchFn = fetch) {
  const lid = Number(id);
  if (!Number.isInteger(lid) || lid <= 0) { HOF.err = "Enter a valid numeric classic League ID."; render(); return; }
  const known = (D?.crowd?.leagues || []).find(l => l.id === lid);
  if (known) {
    HOF.customLg = null; HOF.customId = ""; HOF.err = "";
    store.set("fpl.league", lid); render();
    return;
  }
  const key = `custom-${lid}`;
  HOF.busyKey = key; HOF.done = 0; HOF.total = 0; HOF.err = ""; render();
  try {
    const j = await hofRelayGet(`/leagues-classic/${lid}/standings/`, fetchFn);
    if (!j || !j.league || !j.standings?.results) throw new Error(`FPL has no classic league ${lid}.`);
    const raw = j.standings.results.slice(0, HOF_CAP);
    const hasMore = !!j.standings.has_next || j.standings.results.length > HOF_CAP;
    const meId = D?.meta?.team_id;
    const rows = raw.map(r => ({
      entry: r.entry, player: r.player_name, team: r.entry_name,
      me: r.entry === meId, rank: r.rank, total: r.total, past: hofGetCachedPast(r.entry, null),
    }));
    HOF.customLg = { id: lid, name: j.league.name || `League ${lid}`, size: hasMore ? Math.max(rows.length + 1, raw.length) : rows.length,
      capped: hasMore, rows };
    HOF.busyKey = null;
    await hofEnsureLeague(HOF.customLg, fetchFn);
  } catch (e) {
    HOF.busyKey = null; HOF.err = e.message || String(e);
  }
  if (S.view === "rivals" && S.ltab === "history") render();
}

/* ---------- Pure Analytics & Reconstruction Engine ---------- */

// True when a manager's season is a "ghost season": >30% below that season's mini-league mean OR outside Top 5M OR.
function hofIsGhost(pts, orRank, leagueMean) {
  if (typeof orRank === "number" && orRank > HOF_GHOST_OR) return true;
  if (typeof leagueMean === "number" && leagueMean > 0 && pts < leagueMean * HOF_GHOST_RATIO) return true;
  return false;
}

// Reconstructs all seasons, applies filters, and computes per-manager metrics, H2H ("vs. You"), and banter badges.
function hofCompute(lg, opts = {}) {
  const {
    startSeason = null,
    span = "all",
    includeLive = false,
    min2 = false,
    noGhost = false,
    liveSeasonName = hofLiveSeasonName(),
    meEntry = D?.meta?.team_id,
  } = opts;

  const allRows = (lg?.rows || []).slice(0, HOF_CAP);
  const capped = (lg?.rows?.length || 0) > HOF_CAP || !!lg?.capped || ((lg?.size || 0) > allRows.length);
  const members = allRows.map(r => {
    const past = hofGetCachedPast(r.entry, r.past);
    return {
      entry: r.entry,
      player: r.player || `Manager ${r.entry}`,
      team: r.team || "",
      me: !!r.me || (meEntry != null && r.entry === meEntry),
      liveTotal: typeof r.total === "number" && Number.isFinite(r.total) ? r.total : null,
      liveRank: typeof r.rank === "number" && Number.isFinite(r.rank) ? r.rank : null,
      past, // null if not loaded yet, [] if rookie
    };
  });
  const loadedMembers = members.filter(m => m.past !== null);
  const missingMembers = members.filter(m => m.past === null);

  // Collect every historical season name present across loaded members
  const rawSeasonMap = new Map(); // season -> [{entry, pts, orRank, live}]
  for (const m of loadedMembers) {
    for (const [s, pts, orRank] of m.past) {
      if (includeLive && s === liveSeasonName) continue; // avoid duplicating if past already had liveSeasonName
      if (!rawSeasonMap.has(s)) rawSeasonMap.set(s, []);
      rawSeasonMap.get(s).push({ entry: m.entry, pts, orRank, live: false });
    }
  }
  if (includeLive) {
    const liveEntries = members.filter(m => m.liveTotal != null).map(m => ({
      entry: m.entry, pts: m.liveTotal, orRank: null, live: true,
    }));
    if (liveEntries.length) rawSeasonMap.set(liveSeasonName, liveEntries);
  }

  const allSeasonNames = [...rawSeasonMap.keys()].sort((a, b) => a.localeCompare(b));

  // Pre-scan each season for ghost detection and active count
  // Note: 50% threshold for default start season is checked against loaded members (or all members if none have past yet).
  const baseMemberCount = Math.max(1, loadedMembers.length || members.length);
  const halfThreshold = Math.ceil(baseMemberCount * 0.5);

  const rawSeasons = allSeasonNames.map(s => {
    const rawList = rawSeasonMap.get(s) || [];
    const rawMean = rawList.length ? rawList.reduce((a, x) => a + x.pts, 0) / rawList.length : 0;
    let ghostCount = 0;
    const tagged = rawList.map(x => {
      const ghost = !x.live && hofIsGhost(x.pts, x.orRank, rawMean);
      if (ghost) ghostCount++;
      return { ...x, ghost };
    });
    const active = noGhost ? tagged.filter(x => !x.ghost) : tagged;
    const mean = active.length ? active.reduce((a, x) => a + x.pts, 0) / active.length : 0;
    // Sort by points descending, then better (lower) overall rank, then entry id
    const sorted = active.slice().sort((a, b) => b.pts - a.pts || ((a.orRank ?? 1e12) - (b.orRank ?? 1e12)) || a.entry - b.entry);
    // Competition ranking (1, 2, 2, 4) for ties on total_points
    const standings = [];
    for (let i = 0; i < sorted.length; i++) {
      const prev = standings[i - 1];
      const rank = prev && prev.pts === sorted[i].pts ? prev.rank : i + 1;
      standings.push({ ...sorted[i], rank, diffFromAvg: sorted[i].pts - mean });
    }
    const maxRank = standings.length ? Math.max(...standings.map(x => x.rank)) : 0;
    const nActive = standings.length;
    for (const st of standings) {
      st.isFirst = st.rank === 1 && nActive >= 1;
      st.isSecond = st.rank === 2 && nActive >= 2;
      st.isThird = st.rank === 3 && nActive >= 3;
      st.isPodium = st.rank <= 3 && nActive >= 1;
      // Wooden spoon: last place (highest rank number) in a season with at least 2 active managers, and not tied for 1st
      st.isLast = nActive >= 2 && st.rank === maxRank && st.rank > 1;
    }
    return {
      season: s,
      live: s === liveSeasonName && includeLive,
      rawCount: rawList.length,
      activeCount: standings.length,
      ghostCount,
      mean,
      standings,
      byEntry: Object.fromEntries(standings.map(x => [x.entry, x])),
      ghostByEntry: Object.fromEntries(tagged.filter(x => x.ghost).map(x => [x.entry, x])),
    };
  });

  // Earliest season where >= 50% of loaded league members were active (before timeframe slice)
  const defaultStart = (rawSeasons.find(s => s.rawCount >= halfThreshold) || rawSeasons[0])?.season || null;
  const effectiveStart = startSeason && allSeasonNames.includes(startSeason) ? startSeason : defaultStart;

  let filteredSeasons = effectiveStart ? rawSeasons.filter(s => s.season >= effectiveStart) : rawSeasons;
  if (span === "last5" && filteredSeasons.length > 5) filteredSeasons = filteredSeasons.slice(-5);
  else if (span === "last3" && filteredSeasons.length > 3) filteredSeasons = filteredSeasons.slice(-3);

  // Only keep seasons that have at least 1 active manager after ghost filtering
  const activeSeasons = filteredSeasons.filter(s => s.activeCount > 0);
  const totalGhostsExcluded = noGhost ? filteredSeasons.reduce((a, s) => a + s.ghostCount, 0) : 0;
  const totalGhostsFlagged = filteredSeasons.reduce((a, s) => a + s.ghostCount, 0);

  const meMember = members.find(m => m.me) || null;

  // Compute per-manager career metrics over `activeSeasons`
  const managerStats = members.map(m => {
    let titles = 0, seconds = 0, thirds = 0, podiums = 0, spoons = 0, seasonsPlayed = 0;
    let finishSum = 0, diffAvgSum = 0, totalPts = 0, ghostSeasons = 0;
    let peakOR = null, peakORSeason = null;
    let h2hW = 0, h2hL = 0, h2hD = 0, h2hDiffSum = 0, h2hShared = 0;
    const bySeason = {};

    for (const s of activeSeasons) {
      const rec = s.byEntry[m.entry];
      const gh = s.ghostByEntry[m.entry];
      if (gh) ghostSeasons++;
      if (!rec) continue;
      bySeason[s.season] = rec;
      seasonsPlayed++;
      finishSum += rec.rank;
      diffAvgSum += rec.diffFromAvg;
      totalPts += rec.pts;
      if (rec.isFirst) titles++;
      if (rec.isSecond) seconds++;
      if (rec.isThird) thirds++;
      if (rec.isPodium) podiums++;
      if (rec.isLast) spoons++;
      if (typeof rec.orRank === "number" && (peakOR === null || rec.orRank < peakOR)) {
        peakOR = rec.orRank;
        peakORSeason = s.season;
      }
      if (meMember && !m.me) {
        const myRec = s.byEntry[meMember.entry];
        if (myRec) {
          h2hShared++;
          // From the rival's perspective ("vs. You"): how many seasons they beat you vs lost to you,
          // and their average point differential against you (or we can store both and format clearly).
          // Wait: let's check Step 3 wording:
          // "Personal H2H ("vs. You"): Highlight the logged-in user's row and show each rival's head-to-head record
          //  against them across shared seasons (e.g., 4W - 2L and average point differential)."
          if (rec.pts > myRec.pts) h2hW++;
          else if (rec.pts < myRec.pts) h2hL++;
          else h2hD++;
          h2hDiffSum += (rec.pts - myRec.pts);
        }
      }
    }

    return {
      entry: m.entry,
      player: m.player,
      team: m.team,
      me: m.me,
      loaded: m.past !== null,
      seasonsPlayed,
      titles,
      seconds,
      thirds,
      podiums,
      spoons,
      avgFinish: seasonsPlayed ? finishSum / seasonsPlayed : null,
      avgPtsVsLg: seasonsPlayed ? diffAvgSum / seasonsPlayed : null,
      totalPts,
      peakOR,
      peakORSeason,
      ghostSeasons,
      h2h: meMember && !m.me && h2hShared > 0 ? {
        w: h2hW, l: h2hL, d: h2hD, shared: h2hShared,
        avgDiff: h2hDiffSum / h2hShared,
      } : null,
      bySeason,
      badges: [],
    };
  });

  // Banter Badges (computed among managers present in the filtered seasons)
  // 1. Trophies: Most 1st-place finishes (must be >= 1)
  // 2. Always the Bridesmaid: Most 2nd-place finishes without a title (titles === 0 && seconds >= 1)
  // 3. Wooden Spoon King: Most last-place finishes (spoons >= 1)
  // 4. Peak OR: Best single-season Overall Rank in the league (lowest peakOR)
  const pool = min2 ? managerStats.filter(m => m.seasonsPlayed >= 2) : managerStats.filter(m => m.seasonsPlayed >= 1);
  const maxTitles = Math.max(0, ...pool.map(m => m.titles));
  const bridesmaids = pool.filter(m => m.titles === 0 && m.seconds > 0);
  const maxBride = Math.max(0, ...bridesmaids.map(m => m.seconds));
  const maxSpoons = Math.max(0, ...pool.map(m => m.spoons));
  const orPool = pool.filter(m => m.peakOR != null);
  const bestOR = orPool.length ? Math.min(...orPool.map(m => m.peakOR)) : null;

  const badgeWinners = { trophies: [], bridesmaid: [], spoon: [], peakOR: [] };
  for (const m of pool) {
    if (maxTitles > 0 && m.titles === maxTitles) {
      m.badges.push({ key: "trophies", label: "Trophies", detail: `${m.titles}× 1st` });
      badgeWinners.trophies.push(m);
    }
    if (maxBride > 0 && m.titles === 0 && m.seconds === maxBride) {
      m.badges.push({ key: "bridesmaid", label: "Always the Bridesmaid", detail: `${m.seconds}× 2nd, 0 titles` });
      badgeWinners.bridesmaid.push(m);
    }
    if (maxSpoons > 0 && m.spoons === maxSpoons) {
      m.badges.push({ key: "spoon", label: "Wooden Spoon King", detail: `${m.spoons}× last` });
      badgeWinners.spoon.push(m);
    }
    if (bestOR != null && m.peakOR === bestOR) {
      m.badges.push({ key: "peakor", label: "Peak OR", detail: `#${rankFmt(m.peakOR)} (${m.peakORSeason})` });
      badgeWinners.peakOR.push(m);
    }
  }

  const visibleManagers = min2 ? managerStats.filter(m => m.seasonsPlayed >= 2) : managerStats.slice();
  const hiddenByMin2 = managerStats.length - visibleManagers.length;

  return {
    allSeasonNames,
    defaultStart,
    effectiveStart,
    seasons: activeSeasons,
    managers: visibleManagers,
    allManagers: managerStats,
    badgeWinners,
    hiddenByMin2,
    totalGhostsExcluded,
    totalGhostsFlagged,
    missingCount: missingMembers.length,
    loadedCount: loadedMembers.length,
    memberCount: members.length,
    leagueSize: lg?.size || members.length,
    capped,
  };
}

function hofSortManagers(list, sortKey, dir) {
  const val = m => {
    switch (sortKey) {
      case "player": return m.player.toLowerCase();
      case "seasons": return m.seasonsPlayed;
      case "titles": return m.titles;
      case "podiums": return m.podiums;
      case "spoons": return m.spoons;
      case "avgFinish": return m.avgFinish;
      case "avgPts": return m.avgPtsVsLg;
      case "peakOR": return m.peakOR;
      case "h2h": return m.h2h ? m.h2h.avgDiff : null;
      default: return m.titles;
    }
  };
  // Tie-break: more titles, better (lower) avgFinish, higher avgPtsVsLg, name
  const tieBreak = (a, b) => (b.titles - a.titles)
    || ((a.avgFinish ?? 999) - (b.avgFinish ?? 999))
    || ((b.avgPtsVsLg ?? -1e9) - (a.avgPtsVsLg ?? -1e9))
    || a.player.localeCompare(b.player);

  return list.slice().sort((a, b) => {
    const va = val(a), vb = val(b);
    if (va == null && vb == null) return tieBreak(a, b);
    if (va == null) return 1;
    if (vb == null) return -1;
    if (typeof va === "string") return dir * va.localeCompare(vb) || tieBreak(a, b);
    if (va !== vb) return dir * (va - vb); // dir === -1: higher first (descending); dir === 1: lower first (ascending)
    return tieBreak(a, b);
  });
}

/* ---------- UI Rendering ---------- */

const HOF_BADGE_CLS = { trophies: "hof-b-gold", bridesmaid: "hof-b-silver", spoon: "hof-b-bad", peakor: "hof-b-good" };
// Distinct accessible stroke colours for bump chart trajectories
const HOF_PALETTE = [
  "#2fa36b", "#6fb3ff", "#f2b33d", "#ff6b5e", "#c084fc",
  "#38bdf8", "#f472b6", "#a3e635", "#fb923c", "#2dd4bf",
  "#818cf8", "#e879f9", "#facc15", "#4ade80", "#f87171",
];

function hofControlsHtml(lg, comp) {
  const key = String(lg.id);
  const opts = comp.allSeasonNames.map(s => `<option value="${esc(s)}"${s === comp.effectiveStart ? " selected" : ""}>${esc(s)}${s === comp.defaultStart ? " (50%+ active)" : ""}</option>`).join("");
  const startSel = comp.allSeasonNames.length
    ? `<label class="hof-ctl"><span>League started in</span><select id="hofStartSel" class="sel" data-hof-lg="${esc(key)}">${opts}</select></label>`
    : "";
  const spanSeg = `<div class="seg hof-seg" role="group" aria-label="Timeframe">${[["all", "All-Time"], ["last5", "Last 5 Seasons"], ["last3", "Last 3 Seasons"]].map(([k, l]) => `<button type="button" data-hof-span="${k}" aria-pressed="${HOF.span === k}">${l}</button>`).join("")}</div>`;
  const toggles = `<div class="hof-toggles" role="group" aria-label="Hall of fame filters">
    <button type="button" class="chipbtn" data-hof-tog="includeLive" aria-pressed="${HOF.includeLive}">Include current season <span class="pill ${HOF.includeLive ? "good" : ""}">Live</span></button>
    <button type="button" class="chipbtn" data-hof-tog="min2" aria-pressed="${HOF.min2}">Min. 2 seasons played</button>
    <button type="button" class="chipbtn" data-hof-tog="noGhost" aria-pressed="${HOF.noGhost}" title="Exclude seasons >30% below the league average or outside Top 5M overall">Exclude ghost seasons${comp.totalGhostsFlagged ? ` (${comp.totalGhostsFlagged})` : ""}</button>
  </div>`;
  return `<div class="hof-bar"><div class="hof-bar-top">${startSel}${spanSeg}</div>${toggles}</div>`;
}

function hofBadgesStripHtml(comp) {
  const bw = comp.badgeWinners;
  const cards = [
    ["trophies", "Trophies", "Most 1st-place finishes", bw.trophies, m => `${m.titles} title${m.titles === 1 ? "" : "s"}`],
    ["bridesmaid", "Always the Bridesmaid", "Most 2nd places without a title", bw.bridesmaid, m => `${m.seconds}× runner-up`],
    ["spoon", "Wooden Spoon King", "Most last-place finishes", bw.spoon, m => `${m.spoons} spoon${m.spoons === 1 ? "" : "s"}`],
    ["peakor", "Peak OR", "Best single-season Overall Rank", bw.peakOR, m => `#${rankFmt(m.peakOR)} (${m.peakORSeason})`],
  ].filter(([, , , list]) => list && list.length);
  if (!cards.length) return "";
  return `<div class="kpis hof-kpis">${cards.map(([k, title, sub, list, fmt]) => `<div class="kpi hof-bcard ${HOF_BADGE_CLS[k]}">
    <span class="lbl">${title}</span>
    <b>${list.map(m => esc(m.player)).join(", ")}</b>
    <span class="delta muted">${esc(fmt(list[0]))} · ${sub}</span>
  </div>`).join("")}</div>`;
}

function hofSummaryTableHtml(comp) {
  const sorted = hofSortManagers(comp.managers, HOF.sort, HOF.dir);
  const cols = [
    ["player", "Manager", ""],
    ["titles", "1st", "n"],
    ["podiums", "Top 3", "n"],
    ["spoons", "Last", "n"],
    ["seasons", "Seasons", "n"],
    ["avgFinish", "Avg finish", "n"],
    ["avgPts", "Pts vs avg", "n"],
    ["peakOR", "Peak OR", "n"],
    ["h2h", "vs. You", "n"],
  ];
  const th = ([k, lbl, cls]) => {
    const on = HOF.sort === k;
    const ar = on ? (HOF.dir === -1 ? " ↓" : " ↑") : "";
    const aria = on ? (HOF.dir === -1 ? ' aria-sort="descending"' : ' aria-sort="ascending"') : "";
    return `<th scope="col" class="${cls ? cls + " " : ""}sortable" data-hof-sort="${k}"${aria}><button type="button" class="th-btn" data-hof-sort="${k}">${lbl}${ar}</button></th>`;
  };
  const rows = sorted.map((m, idx) => {
    const badges = m.badges.map(b => `<span class="pill ${HOF_BADGE_CLS[b.key]}" title="${esc(b.label + ": " + b.detail)}">${esc(b.label)}</span>`).join(" ");
    const diff = m.avgPtsVsLg;
    const diffHtml = diff == null ? "–" : `<span class="${diff > 0.05 ? "up" : diff < -0.05 ? "down" : ""}">${diff > 0 ? "+" : diff < 0 ? "−" : "±"}${Math.abs(Math.round(diff))}</span>`;
    const orHtml = m.peakOR == null ? "–" : `<b>#${rankFmt(m.peakOR)}</b> <small class="muted">(${esc(m.peakORSeason)})</small>`;
    let h2hHtml = '<span class="muted">–</span>';
    if (m.me) h2hHtml = '<span class="pill mut">You</span>';
    else if (m.h2h) {
      const h = m.h2h, d = Math.round(h.avgDiff);
      const rec = `${h.w}W–${h.l}L${h.d ? `–${h.d}D` : ""}`;
      const dTxt = `${d > 0 ? "+" : d < 0 ? "−" : "±"}${Math.abs(d)} pts/yr`;
      h2hHtml = `<span class="hof-h2h"><b>${rec}</b> <small class="${d > 0 ? "down" : d < 0 ? "up" : "muted"}">(${dTxt})</small></span>`;
    }
    const spotOn = HOF.spot === m.entry;
    return `<tr class="${m.me ? "mine" : ""}${spotOn ? " is-rival" : ""}">
      <td class="rv-mgr"><span class="hof-rk muted">${idx + 1}.</span> <button type="button" class="pname linkish" data-hof-spot="${m.entry}" aria-pressed="${spotOn}" title="Highlight ${esc(m.player)} on the bump chart">${esc(m.player)}</button>${m.me ? ' <span class="pill mut">You</span>' : ""}${badges ? ` <span class="hof-badges">${badges}</span>` : ""}<span class="muted lg-team">${esc(m.team)}</span></td>
      <td class="n"><b>${m.titles}</b></td>
      <td class="n">${m.podiums}</td>
      <td class="n">${m.spoons}</td>
      <td class="n">${m.seasonsPlayed}${!HOF.noGhost && m.ghostSeasons ? ` <small class="muted" title="${m.ghostSeasons} ghost season(s) included">(${m.ghostSeasons}g)</small>` : ""}</td>
      <td class="n">${m.avgFinish == null ? "–" : f1(m.avgFinish)}</td>
      <td class="n">${diffHtml}</td>
      <td class="n hof-or">${orHtml}</td>
      <td class="n">${h2hHtml}</td>
    </tr>`;
  }).join("");

  return `<section class="panel hof-panel" aria-labelledby="hof-tbl-h">
    <div class="bar"><h3 id="hof-tbl-h" class="rv-h">Hall of Fame summary</h3>
      <div class="hof-share-acts">
        <button type="button" class="btn sm primary" data-hof-share="download">Download Hall of Fame</button>
        <button type="button" class="btn sm" data-hof-share="copy">Copy image</button>
      </div>
    </div>
    ${HOF.shareMsg ? `<p class="note" role="status">${esc(HOF.shareMsg)}</p>` : ""}
    ${hofBadgesStripHtml(comp)}
    <div class="tablebox league hof-tablebox"><table class="hof-table"><thead><tr>${cols.map(th).join("")}</tr></thead><tbody>${rows || `<tr><td colspan="9" class="muted">No managers match the active filters.</td></tr>`}</tbody></table></div>
    <p class="note"><b>Pts vs avg</b> is a manager's average points above or below the mini-league mean each season. <b>vs. You</b> shows each rival's head-to-head record (wins–losses and average point differential per shared season) against you. Select a column header to sort, or a manager's name to highlight their trajectory below.</p>
  </section>`;
}

function hofBumpChartHtml(comp) {
  const seasons = comp.seasons;
  const mgrs = hofSortManagers(comp.managers.filter(m => m.seasonsPlayed > 0), "avgFinish", 1);
  if (seasons.length < 2 || mgrs.length < 2) {
    return `<section class="panel hof-panel" aria-labelledby="hof-bump-h"><h3 id="hof-bump-h" class="rv-h">Rank trajectory</h3><p class="note">At least 2 active seasons and 2 managers are needed to draw the rank bump chart.</p></section>`;
  }
  const maxRank = Math.max(2, ...seasons.map(s => s.activeCount));
  const padL = 52, padR = 140, padT = 32, padB = 34;
  const colW = Math.max(76, Math.min(120, Math.floor(680 / Math.max(1, seasons.length - 1))));
  const rowH = Math.max(22, Math.min(34, Math.floor(380 / Math.max(1, maxRank - 1))));
  const W = padL + (seasons.length - 1) * colW + padR;
  const H = padT + (maxRank - 1) * rowH + padB;
  const xOf = i => padL + i * colW;
  const yOf = rk => padT + (rk - 1) * rowH;

  // Horizontal rank guide lines and left axis labels (1st at top)
  const guides = [];
  for (let rk = 1; rk <= maxRank; rk++) {
    const y = yOf(rk);
    guides.push(`<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" class="hof-grid-line" />`);
    if (rk === 1 || rk === maxRank || rk <= 5 || rk % 5 === 0) {
      guides.push(`<text x="${padL - 10}" y="${y + 4}" text-anchor="end" class="hof-axis-lbl">${ordn(rk)}</text>`);
    }
  }
  // Top & bottom season labels
  const sLabels = seasons.map((s, i) => {
    const x = xOf(i), short = s.season.replace(/^20/, "") + (s.live ? " ★" : "");
    return `<text x="${x}" y="${padT - 12}" text-anchor="middle" class="hof-axis-lbl">${esc(short)}</text>
      <text x="${x}" y="${H - 8}" text-anchor="middle" class="hof-axis-lbl">${esc(short)}</text>`;
  }).join("");

  const spot = HOF.spot && mgrs.some(m => m.entry === HOF.spot) ? HOF.spot : null;
  // Draw non-spotlighted lines first, then the user's line and spotlighted line on top
  const ordered = mgrs.slice().sort((a, b) => ((a.entry === spot ? 2 : a.me ? 1 : 0) - (b.entry === spot ? 2 : b.me ? 1 : 0)));

  const lines = ordered.map(m => {
    const cIdx = mgrs.indexOf(m);
    const col = m.me ? "var(--hi)" : HOF_PALETTE[cIdx % HOF_PALETTE.length];
    const isSpot = spot === m.entry || (spot === null && m.me);
    const isDim = spot !== null && spot !== m.entry;
    const pts = [];
    seasons.forEach((s, i) => {
      const rec = m.bySeason[s.season];
      if (rec) pts.push({ i, x: xOf(i), y: yOf(rec.rank), rank: rec.rank, pts: rec.pts, season: s.season });
    });
    if (!pts.length) return "";
    // Build path segments (solid for consecutive seasons, dashed when bridging a gap)
    const segs = [];
    for (let k = 1; k < pts.length; k++) {
      const a = pts[k - 1], b = pts[k];
      const cx = (a.x + b.x) / 2;
      const dash = b.i - a.i > 1 ? ' stroke-dasharray="4 4"' : "";
      segs.push(`<path d="M${a.x},${a.y} C${cx},${a.y} ${cx},${b.y} ${b.x},${b.y}" fill="none" stroke="${col}" stroke-width="${isSpot ? 3.5 : 2}"${dash} />`);
    }
    const dots = pts.map(p => `<circle cx="${p.x}" cy="${p.y}" r="${isSpot ? 5 : 3.5}" fill="${col}" stroke="var(--surface)" stroke-width="1.5"><title>${esc(m.player)} · ${esc(p.season)}: ${ordn(p.rank)} (${rankFmt(p.pts)} pts)</title></circle>`).join("");
    const last = pts[pts.length - 1];
    const endLbl = last.i === seasons.length - 1
      ? `<text x="${last.x + 10}" y="${last.y + 4}" class="hof-end-lbl${isSpot ? " is-spot" : ""}" fill="${col}">${esc(m.player.slice(0, 18))}</text>`
      : "";
    return `<g class="hof-line-g${isDim ? " is-dim" : ""}${isSpot ? " is-spot" : ""}" data-hof-spot="${m.entry}">${segs.join("")}${dots}${endLbl}</g>`;
  }).join("");

  const legend = mgrs.map((m, idx) => {
    const col = m.me ? "var(--hi)" : HOF_PALETTE[idx % HOF_PALETTE.length];
    const on = spot === m.entry;
    return `<button type="button" class="chipbtn hof-leg-btn${on ? " is-spot" : ""}${spot && !on ? " is-dim" : ""}" data-hof-spot="${m.entry}" aria-pressed="${on}">
      <span class="hof-swatch" style="background:${col}"></span>${esc(m.player)}${m.me ? " (You)" : ""}
    </button>`;
  }).join("");

  return `<section class="panel hof-panel" aria-labelledby="hof-bump-h">
    <div class="bar"><h3 id="hof-bump-h" class="rv-h">Interactive rank bump chart</h3>
      ${spot ? `<button type="button" class="btn sm ghost" data-hof-spot="0">Show all trajectories</button>` : '<span class="muted">1st at top · tap a manager to spotlight</span>'}
    </div>
    <div class="chiprow hof-legend" role="group" aria-label="Spotlight manager on chart">${legend}</div>
    <div class="tablebox hof-chartbox">
      <svg class="hof-bump-svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="Mini-league finish trajectory by season">
        ${guides.join("")}${sLabels}${lines}
      </svg>
    </div>
  </section>`;
}

function hofMatrixHtml(comp) {
  const seasons = comp.seasons;
  const mgrs = hofSortManagers(comp.managers, HOF.sort, HOF.dir);
  if (!seasons.length) return "";
  const ths = seasons.map(s => `<th scope="col" class="n">${esc(s.season.replace(/^20/, ""))}${s.live ? ' <span class="pill good">Live</span>' : ""}</th>`).join("");
  const rows = mgrs.map(m => {
    const cells = seasons.map(s => {
      const rec = m.bySeason[s.season];
      const gh = s.ghostByEntry[m.entry];
      if (!rec) {
        if (gh && HOF.noGhost) return `<td class="n hof-cell hof-c-ghost" title="Excluded ghost season: ${rankFmt(gh.pts)} pts (OR #${rankFmt(gh.orRank)})"><span class="muted">Ghost</span></td>`;
        return `<td class="n hof-cell"><span class="muted">–</span></td>`;
      }
      const cls = rec.isFirst ? "hof-c-gold" : rec.isSecond ? "hof-c-silver" : rec.isThird ? "hof-c-bronze" : rec.isLast ? "hof-c-last" : "";
      const gBadge = rec.ghost ? ' <sup class="rv-fb" title="Ghost season (>30% below league avg or OR > 5M)">g</sup>' : "";
      return `<td class="n hof-cell ${cls}" title="${esc(m.player)} · ${esc(s.season)}: ${ordn(rec.rank)} of ${s.activeCount} (${rankFmt(rec.pts)} pts${rec.orRank ? ", OR #" + rankFmt(rec.orRank) : ""})">
        <b class="hof-m-rk">${ordn(rec.rank)}</b><small class="hof-m-pts">${rankFmt(rec.pts)}${gBadge}</small>
      </td>`;
    }).join("");
    return `<tr class="${m.me ? "mine" : ""}"><th scope="row" class="rv-mgr">${esc(m.player)}${m.me ? ' <span class="pill mut">You</span>' : ""}</th>${cells}</tr>`;
  }).join("");

  const avgCells = seasons.map(s => `<td class="n hof-cell"><b class="hof-m-rk">${rankFmt(Math.round(s.mean))}</b><small class="hof-m-pts muted">${s.activeCount} mgrs</small></td>`).join("");

  return `<section class="panel hof-panel" aria-labelledby="hof-mat-h">
    <div class="bar"><h3 id="hof-mat-h" class="rv-h">Season-by-season matrix</h3>
      <span class="muted"><span class="medal m-gold">1st</span> <span class="medal m-silver">2nd</span> <span class="medal m-bronze">3rd</span> <span class="hof-tag-last">Last</span></span>
    </div>
    <div class="tablebox league hof-matrixbox">
      <table class="hof-matrix">
        <thead><tr><th scope="col">Manager</th>${ths}</tr></thead>
        <tbody>${rows}</tbody>
        <tfoot><tr class="hof-avg-row"><th scope="row">League average</th>${avgCells}</tr></tfoot>
      </table>
    </div>
  </section>`;
}

/* ---------- Shareable Export Card (1200x675 Canvas PNG) ---------- */

function hofShareCardData(lg, comp) {
  if (!lg || !comp.seasons.length || !comp.managers.length) return null;
  const sorted = hofSortManagers(comp.managers, "titles", -1);
  const firstS = comp.seasons[0].season, lastS = comp.seasons[comp.seasons.length - 1].season;
  const spanTxt = firstS === lastS ? firstS : `${firstS} – ${lastS}`;
  const bw = comp.badgeWinners;
  const badges = [
    bw.trophies.length && ["TROPHIES", bw.trophies.map(m => m.player).join(", "), `${bw.trophies[0].titles}× 1st`],
    bw.bridesmaid.length && ["BRIDESMAID", bw.bridesmaid.map(m => m.player).join(", "), `${bw.bridesmaid[0].seconds}× 2nd`],
    bw.spoon.length && ["WOODEN SPOON", bw.spoon.map(m => m.player).join(", "), `${bw.spoon[0].spoons}× last`],
    bw.peakOR.length && ["PEAK OR", bw.peakOR.map(m => m.player).join(", "), `#${rankFmt(bw.peakOR[0].peakOR)}`],
  ].filter(Boolean);
  return {
    leagueName: lg.name || `League ${lg.id}`,
    spanTxt,
    seasonCount: comp.seasons.length,
    memberCount: comp.memberCount,
    badges,
    rows: sorted.slice(0, 8).map((m, idx) => ({
      pos: idx + 1,
      player: m.player + (m.me ? " (You)" : ""),
      titles: m.titles,
      podiums: m.podiums,
      spoons: m.spoons,
      seasons: m.seasonsPlayed,
      avgFinish: m.avgFinish == null ? "–" : f1(m.avgFinish),
      avgPts: m.avgPtsVsLg == null ? "–" : (m.avgPtsVsLg > 0 ? "+" : m.avgPtsVsLg < 0 ? "−" : "±") + Math.abs(Math.round(m.avgPtsVsLg)),
      peakOR: m.peakOR == null ? "–" : "#" + rankFmt(m.peakOR),
      me: m.me,
    })),
  };
}

function drawHofShareCard(cv, d) {
  const W = 1200, H = 675;
  cv.width = W; cv.height = H;
  const x = cv.getContext("2d"), disp = '"Barlow Condensed", "Arial Narrow", sans-serif', body = 'Inter, system-ui, sans-serif';
  const fit = (txt, max, font) => { x.font = font; let t = String(txt); while (t.length > 1 && x.measureText(t).width > max) t = t.slice(0, -2) + "…"; return t; };
  const rr = (X, Y, w, h, r) => { x.beginPath(); x.moveTo(X + r, Y); x.arcTo(X + w, Y, X + w, Y + h, r); x.arcTo(X + w, Y + h, X, Y + h, r); x.arcTo(X, Y + h, X, Y, r); x.arcTo(X, Y, X + w, Y, r); x.closePath(); };

  // Dark pitch background
  const g = x.createLinearGradient(0, 0, W, H);
  g.addColorStop(0, "#111214"); g.addColorStop(1, "#18191b");
  x.fillStyle = g; x.fillRect(0, 0, W, H);

  // Header
  x.fillStyle = "#5ccf94"; x.font = `700 22px ${disp}`;
  x.fillText("FPL LAB · MINI-LEAGUE HALL OF FAME", 44, 50);
  x.fillStyle = "#ececee";
  x.fillText(fit(d.leagueName.toUpperCase(), 760, `700 46px ${disp}`), 44, 96);
  x.fillStyle = "#a1a2a8"; x.font = `500 18px ${body}`;
  x.fillText(`${d.spanTxt} · ${d.seasonCount} season${d.seasonCount === 1 ? "" : "s"} · ${d.memberCount} current managers`, 44, 126);

  // Badge cards row
  if (d.badges.length) {
    const bw = Math.floor((W - 88 - (d.badges.length - 1) * 14) / d.badges.length);
    d.badges.forEach(([lbl, who, sub], i) => {
      const bx = 44 + i * (bw + 14), by = 146;
      x.fillStyle = "#1b2b24"; rr(bx, by, bw, 76, 10); x.fill();
      x.strokeStyle = "#33493e"; x.lineWidth = 1.5; rr(bx, by, bw, 76, 10); x.stroke();
      x.fillStyle = lbl === "TROPHIES" ? "#f0c46b" : lbl === "WOODEN SPOON" ? "#ff6b5e" : "#5ccf94";
      x.font = `700 15px ${disp}`; x.fillText(lbl, bx + 14, by + 24);
      x.fillStyle = "#ececee"; x.fillText(fit(who, bw - 28, `700 20px ${body}`), bx + 14, by + 50);
      x.fillStyle = "#a1a2a8"; x.font = `500 14px ${body}`; x.fillText(fit(sub, bw - 28, `500 14px ${body}`), bx + 14, by + 68);
    });
  }

  // Table header
  const ty0 = d.badges.length ? 244 : 164;
  const cols = [
    ["#", 64, "left"],
    ["MANAGER", 110, "left"],
    ["1ST", 540, "right"],
    ["TOP 3", 640, "right"],
    ["LAST", 740, "right"],
    ["SEASONS", 850, "right"],
    ["AVG FIN", 960, "right"],
    ["PTS vs AVG", 1070, "right"],
    ["PEAK OR", 1156, "right"],
  ];
  x.fillStyle = "#a1a2a8"; x.font = `700 16px ${disp}`;
  cols.forEach(([lbl, cx, al]) => { x.textAlign = al; x.fillText(lbl, cx, ty0); });
  x.strokeStyle = "#33493e"; x.lineWidth = 1;
  x.beginPath(); x.moveTo(44, ty0 + 10); x.lineTo(W - 44, ty0 + 10); x.stroke();

  const rowH = 44;
  d.rows.forEach((r, idx) => {
    const ry = ty0 + 20 + idx * rowH;
    if (r.me) {
      x.fillStyle = "rgba(47, 163, 107, 0.18)";
      rr(44, ry - 6, W - 88, rowH - 4, 6); x.fill();
    } else if (idx % 2 === 1) {
      x.fillStyle = "rgba(255, 255, 255, 0.03)";
      rr(44, ry - 6, W - 88, rowH - 4, 6); x.fill();
    }
    const ty = ry + 22;
    x.textAlign = "left";
    x.fillStyle = r.pos === 1 ? "#f0c46b" : "#a1a2a8";
    x.font = `700 20px ${disp}`; x.fillText(String(r.pos), 64, ty);
    x.fillStyle = r.me ? "#ffd23f" : "#ececee";
    x.fillText(fit(r.player, 370, `600 19px ${body}`), 110, ty);
    x.textAlign = "right";
    x.fillStyle = r.titles > 0 ? "#f0c46b" : "#ececee"; x.font = `700 21px ${disp}`; x.fillText(String(r.titles), 540, ty);
    x.fillStyle = "#ececee"; x.font = `500 18px ${body}`;
    x.fillText(String(r.podiums), 640, ty);
    x.fillText(String(r.spoons), 740, ty);
    x.fillText(String(r.seasons), 850, ty);
    x.fillText(String(r.avgFinish), 960, ty);
    x.fillStyle = String(r.avgPts).startsWith("+") ? "#4fcf8a" : String(r.avgPts).startsWith("−") ? "#ff6b5e" : "#ececee";
    x.fillText(String(r.avgPts), 1070, ty);
    x.fillStyle = "#a1a2a8";
    x.fillText(String(r.peakOR), 1156, ty);
  });

  x.textAlign = "left"; x.fillStyle = "#7d9286"; x.font = `500 14px ${body}`;
  x.fillText("Reconstructed from current league members' official FPL season histories · FPL LAB", 44, H - 22);
  return cv;
}

async function hofShare(kind, lg) {
  const activeLg = HOF.customLg || lg;
  if (!activeLg) return;
  const comp = hofCompute(activeLg, {
    startSeason: HOF.startByLg[activeLg.id] || null,
    span: HOF.span, includeLive: HOF.includeLive, min2: HOF.min2, noGhost: HOF.noGhost,
  });
  const d = hofShareCardData(activeLg, comp);
  if (!d) return;
  try { await document.fonts?.ready; } catch (e) {}
  const cv = drawHofShareCard(document.createElement("canvas"), d);
  const blob = await new Promise(res => cv.toBlob(res, "image/png"));
  if (!blob) { HOF.shareMsg = "The image couldn't be created in this browser."; render(); return; }
  const name = `fpl-hall-of-fame-${activeLg.id}.png`;
  if (kind === "copy") {
    try {
      if (!navigator.clipboard?.write || typeof ClipboardItem === "undefined") throw new Error("no image clipboard");
      await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
      HOF.shareMsg = "Hall of Fame card copied to clipboard.";
    } catch (e) { HOF.shareMsg = "This browser won't copy images directly; use Download Hall of Fame instead."; }
  } else {
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name;
    document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    HOF.shareMsg = `Saved ${name}.`;
  }
  render();
}

/* ---------- Main Sub-Tab View ---------- */

function vLeagueHistory(C, lg) {
  const activeLg = HOF.customLg || lg;
  if (!activeLg) return stateView({ title: "No mini-leagues yet", body: "Your classic mini-leagues appear here after the next gameweek sample." });
  const key = String(activeLg.id);
  // Kick off background fetch for any member missing `past` if not already tried or busy
  const needsLoad = (activeLg.rows || []).slice(0, HOF_CAP).some(r => hofGetCachedPast(r.entry, r.past) === null);
  if (needsLoad && HOF.busyKey !== key && !HOF.failedIds[key]) {
    setTimeout(() => hofEnsureLeague(activeLg), 0);
  }

  const comp = hofCompute(activeLg, {
    startSeason: HOF.startByLg[activeLg.id] || null,
    span: HOF.span,
    includeLive: HOF.includeLive,
    min2: HOF.min2,
    noGhost: HOF.noGhost,
  });

  const notices = [];
  if (HOF.busyKey === key) {
    notices.push(`<p class="note rv-flag" role="status">Loading manager history: ${HOF.done}/${HOF.total}…</p>`);
  }
  if (HOF.err) {
    notices.push(`<p class="note rv-flag" role="alert">${esc(HOF.err)}</p>`);
  }
  if (comp.capped) {
    const capTxt = (activeLg.rows?.length || 0) > HOF_CAP
      ? `Showing the top ${HOF_CAP} of ${activeLg.size.toLocaleString("en-GB")} managers in ${esc(activeLg.name)} to respect FPL rate limits.`
      : `Showing ${comp.memberCount} tracked managers of ${activeLg.size.toLocaleString("en-GB")} in ${esc(activeLg.name)}.`;
    notices.push(`<p class="note rv-flag">${capTxt}</p>`);
  }
  const failedList = HOF.failedIds[key] || [];
  if (failedList.length && HOF.busyKey !== key) {
    const why = D?.school?.relay
      ? `${failedList.length} manager history request${failedList.length === 1 ? "" : "s"} didn't answer.`
      : `${failedList.length} manager${failedList.length === 1 ? " has" : "s have"} no pre-loaded history in this build and the relay isn't set up.`;
    notices.push(`<p class="note rv-flag">${why} Their past seasons aren't included${D?.school?.relay ? ' · <button type="button" class="linkish" data-hof-retry="1">Try again</button>' : ""}.</p>`);
  }

  const customBanner = HOF.customLg ? `<div class="bar panel" style="padding:10px 14px"><span>Viewing custom league <b>${esc(HOF.customLg.name)}</b> (ID ${HOF.customLg.id})</span><button type="button" class="btn sm" data-hof-clearcustom="1">Back to ${esc(lg.name)}</button></div>` : "";
  const lookupForm = `<details class="rv-more hof-lookup"${HOF.customLg ? " open" : ""}><summary>Lookup another classic league by ID</summary>
    <form class="filters" id="hofLookupForm" style="margin:8px 0">
      <input id="hofLeagueId" inputmode="numeric" pattern="[0-9]*" placeholder="Classic League ID" aria-label="Classic League ID" value="${esc(HOF.customId)}" style="max-width:180px">
      <button class="btn sm" type="submit"${HOF.busyKey ? " disabled" : ""}>Load league</button>
    </form>
    <p class="note">Your classic leagues are already in the selector at the top of Rivals. Use this only to inspect another public classic league (capped at the top ${HOF_CAP} managers).</p>
  </details>`;

  const empty = !comp.seasons.length && HOF.busyKey !== key
    ? `<section class="panel"><h3 class="rv-h">League History</h3><p class="note">No completed past FPL seasons were found for these managers${HOF.includeLive ? "" : ". Switch on 'Include current season' above to view this season"}.</p></section>`
    : `${hofSummaryTableHtml(comp)}${hofBumpChartHtml(comp)}${hofMatrixHtml(comp)}`;

  const disclaimer = `<p class="note hof-disclaimer">Historical tables are reconstructed from <b>current</b> league members' official FPL career histories (<code>/api/entry/{id}/history/</code>) only; former members who left the league are not included.${comp.hiddenByMin2 ? ` ${comp.hiddenByMin2} manager${comp.hiddenByMin2 === 1 ? " is" : "s are"} hidden by the 'Min. 2 seasons played' filter.` : ""}${comp.totalGhostsExcluded ? ` ${comp.totalGhostsExcluded} ghost manager-season${comp.totalGhostsExcluded === 1 ? " was" : "s were"} excluded.` : ""}</p>`;

  return `${customBanner}${hofControlsHtml(activeLg, comp)}${notices.join("")}${empty}${lookupForm}${disclaimer}`;
}

function bindLeagueHistory() {
  if (S.view !== "rivals" || S.ltab !== "history") return;
  const on = (sel, fn) => document.querySelectorAll(sel).forEach(el => el.onclick = () => fn(el));
  const refocus = sel => $(sel)?.focus({ preventScroll: true });
  const activeLg = () => HOF.customLg || rvLeague(D.crowd?.leagues || []).lg;

  const startSel = $("#hofStartSel");
  if (startSel) startSel.onchange = () => {
    const lg = activeLg(); if (!lg) return;
    HOF.startByLg[lg.id] = startSel.value; HOF.shareMsg = "";
    render(); refocus("#hofStartSel");
  };
  on("[data-hof-span]", b => {
    HOF.span = b.dataset.hofSpan; HOF.shareMsg = "";
    render(); refocus(`[data-hof-span="${HOF.span}"]`);
  });
  on("[data-hof-tog]", b => {
    const k = b.dataset.hofTog;
    HOF[k] = !HOF[k]; HOF.shareMsg = "";
    render(); refocus(`[data-hof-tog="${k}"]`);
  });
  on("th[data-hof-sort], button[data-hof-sort]", el => {
    const k = el.dataset.hofSort;
    if (HOF.sort === k) HOF.dir *= -1;
    else {
      HOF.sort = k;
      // For rank-like columns (avgFinish, peakOR, player), default first click to ascending (best/lowest first)
      HOF.dir = ["avgFinish", "peakOR", "player"].includes(k) ? 1 : -1;
    }
    render(); refocus(`button[data-hof-sort="${k}"]`);
  });
  on("[data-hof-spot]", b => {
    const id = +b.dataset.hofSpot;
    HOF.spot = (!id || HOF.spot === id) ? null : id;
    render();
  });
  on("[data-hof-share]", b => {
    const lg = activeLg();
    if (lg) hofShare(b.dataset.hofShare, lg);
  });
  on("[data-hof-retry]", () => {
    const lg = activeLg(); if (!lg) return;
    delete HOF.failedIds[String(lg.id)];
    hofEnsureLeague(lg);
  });
  on("[data-hof-clearcustom]", () => {
    HOF.customLg = null; HOF.customId = ""; HOF.err = "";
    render(); refocus("#leagueSel");
  });
  const lf = $("#hofLookupForm");
  if (lf) lf.onsubmit = e => {
    e.preventDefault();
    const v = ($("#hofLeagueId")?.value || "").trim();
    HOF.customId = v;
    hofLookupLeague(v);
  };
}
