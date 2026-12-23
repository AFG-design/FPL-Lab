// Football Quiz (#quiz): Daily Mode, Past Questions Archive (practice), 80-point scoring,
// fuzzy typo tolerance, wrong-guess chips & duplicate-miss protection, Give up button,
// archive completion persistence, next-quiz countdown, 1200x675 share image card,
// localStorage persistence, streak & win-% statistics.
// Data comes from static site/data/quiz_questions.json (loaded lazily on first visit to #quiz).
// Missing / late / invalid data: a network error, non-200 status, unreadable JSON or empty question list
// sets QUIZ.error and renders an error card with Try again; nothing is silently invented.
// Corrupted or unavailable localStorage falls back cleanly to default stats / fresh board state.

const QUIZ_MAX_LIVES = 3;
const QUIZ_DATA_URL = "data/quiz_questions.json";
const QUIZ_STATS_KEY = "fpl_lab_quiz_stats";
const QUIZ_DAY_PREFIX = "fpl_lab_quiz_day_";

const QUIZ = {
  loaded: false,
  loading: false,
  error: null,
  questions: [],
  today: null,
  dailyQuestion: null,
  dailyNumber: 1,
  mode: "daily", // "daily" | "archive"
  current: null,
  currentNumber: 1,
  guessed: new Set(),
  misses: [],
  lives: QUIZ_MAX_LIVES,
  status: "in_progress", // "in_progress" | "won" | "lost"
  pointsEarned: 0,
  feedback: "",
  feedbackTone: "",
  shake: false,
  copyMsg: "",
  draft: "",
  statsOpen: false,
  suggest: { items: [], sel: -1 },
  pool: [],
  poolKey: null,
};

function quizLocalDate(now = new Date()) {
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

// "2026-12-23" -> "23 Dec 2026" (FL-349). Built from the text itself, so a time zone can't move the day. Stored keys and
// option values keep the raw date. Anything that isn't a YYYY-MM-DD date is shown as it came, never guessed.
function quizDateText(date) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(date);
  const mon = m && ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][m[2] - 1];
  return mon ? `${+m[3]} ${mon} ${m[1]}` : String(date);
}

function quizNextCountdown(now = new Date()) {
  const nextMidnight = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1, 0, 0, 0, 0);
  const ms = Math.max(0, nextMidnight - now);
  const h = Math.floor(ms / 3600000);
  const m = Math.floor((ms % 3600000) / 60000);
  return h > 0 ? `${h}h ${m}m` : `${Math.max(1, m)}m`;
}

function quizDayDiff(a, b) {
  if (typeof a !== "string" || typeof b !== "string") return NaN;
  const pa = a.split("-").map(Number);
  const pb = b.split("-").map(Number);
  if (pa.length !== 3 || pb.length !== 3) return NaN;
  const ua = Date.UTC(pa[0], pa[1] - 1, pa[2]);
  const ub = Date.UTC(pb[0], pb[1] - 1, pb[2]);
  return Math.round((ub - ua) / 86400000);
}

function quizAnswerLabel(answer) {
  return answer?.display ?? answer?.name ?? "";
}

function quizNormalize(str) {
  return String(str ?? "")
    .trim()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/ø/gi, "o")
    .replace(/ł/gi, "l")
    .replace(/ß/g, "ss")
    .toLowerCase()
    .replace(/\s+/g, " ");
}

function quizSurname(name) {
  const parts = quizNormalize(name).split(" ").filter(Boolean);
  return parts.length ? parts[parts.length - 1] : "";
}

// Damerau-Levenshtein distance (optimal string alignment: insertion, deletion, substitution, adjacent transposition)
function quizEditDistance(a, b) {
  const la = a.length, lb = b.length;
  if (a === b) return 0;
  if (!la) return lb;
  if (!lb) return la;
  const dp = Array.from({ length: la + 1 }, () => new Array(lb + 1).fill(0));
  for (let i = 0; i <= la; i++) dp[i][0] = i;
  for (let j = 0; j <= lb; j++) dp[0][j] = j;
  for (let i = 1; i <= la; i++) {
    for (let j = 1; j <= lb; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      dp[i][j] = Math.min(
        dp[i - 1][j] + 1,
        dp[i][j - 1] + 1,
        dp[i - 1][j - 1] + cost
      );
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) {
        dp[i][j] = Math.min(dp[i][j], dp[i - 2][j - 2] + 1);
      }
    }
  }
  return dp[la][lb];
}

function quizCandidateList(answer) {
  const label = quizAnswerLabel(answer);
  const candidates = [label, ...(answer.aliases || [])]
    .map(quizNormalize)
    .filter(Boolean);
  const surname = quizSurname(label);
  if (surname && surname.length >= 2 && !candidates.includes(surname)) {
    candidates.push(surname);
  }
  return candidates;
}

function quizAnswerMatchesExact(answer, normalizedGuess) {
  if (!normalizedGuess) return false;
  return quizCandidateList(answer).includes(normalizedGuess);
}

function quizAnswerMatchesFuzzy(answer, normalizedGuess) {
  if (!normalizedGuess || normalizedGuess.length < 5) return false;
  for (const cand of quizCandidateList(answer)) {
    if (cand.length < 5) continue;
    const maxEdits = normalizedGuess.length >= 10 && cand.length >= 10 ? 2 : 1;
    if (Math.abs(cand.length - normalizedGuess.length) > maxEdits) continue;
    if (quizEditDistance(cand, normalizedGuess) <= maxEdits) return true;
  }
  return false;
}

function quizEvaluateGuess(question, guessedRanks, rawGuess, prevMisses = []) {
  const q = quizNormalize(rawGuess);
  if (!q) return { kind: "empty" };
  const answers = question?.answers || [];

  // 1. Check exact matches first (unguessed, then already-guessed) so short names never fuzzy-collide
  const unguessedExact = answers.filter(a => !guessedRanks.has(a.rank) && quizAnswerMatchesExact(a, q));
  if (unguessedExact.length > 1) return { kind: "ambiguous", message: "Be more specific!" };
  if (unguessedExact.length === 1) return { kind: "correct", answer: unguessedExact[0], fuzzy: false };

  const guessedExact = answers.filter(a => guessedRanks.has(a.rank) && quizAnswerMatchesExact(a, q));
  if (guessedExact.length > 0) return { kind: "duplicate", message: "Already guessed!" };

  // 2. Fallback to fuzzy typo-tolerant matching
  const unguessedFuzzy = answers.filter(a => !guessedRanks.has(a.rank) && quizAnswerMatchesFuzzy(a, q));
  if (unguessedFuzzy.length > 1) return { kind: "ambiguous", message: "Be more specific!" };
  if (unguessedFuzzy.length === 1) return { kind: "correct", answer: unguessedFuzzy[0], fuzzy: true };

  const guessedFuzzy = answers.filter(a => guessedRanks.has(a.rank) && quizAnswerMatchesFuzzy(a, q));
  if (guessedFuzzy.length > 0) return { kind: "duplicate", message: "Already guessed!" };

  // 3. Check if this wrong guess was already tried in this round
  if (prevMisses.some(m => quizNormalize(m) === q)) {
    return { kind: "already_missed", message: "Already tried that!" };
  }

  return { kind: "wrong" };
}

/* ---------- autocomplete (spoiler-safe) ----------
   Suggestions come from a large pool: every answer name across all scheduled questions plus every FPL player
   (full name) and club in this build's data.json, so the list never narrows to the current question's answers.
   No data.json loaded yet (D missing): the pool is the quiz names only. Suggestions start at 3 characters,
   skip names already guessed or already tried this round, and never submit on their own (picking one only
   fills the box), so a mis-tap can't cost a life. */
function quizStripTransfer(label) {
  return String(label ?? "").replace(/\s+to\s+.+$/i, "").trim();
}

function quizNamePool() {
  const hasD = typeof D !== "undefined" && D;
  const key = `${QUIZ.questions.length}|${hasD && D.meta ? D.meta.built : ""}`;
  if (QUIZ.poolKey === key) return QUIZ.pool;
  const seen = new Map();
  const add = name => {
    const label = String(name ?? "").trim().replace(/\s+/g, " ");
    const n = quizNormalize(label);
    if (n.length < 2 || seen.has(n)) return;
    seen.set(n, label);
  };
  QUIZ.questions.forEach(q => (q.answers || []).forEach(a => add(quizStripTransfer(quizAnswerLabel(a)))));
  if (hasD) {
    (D.players || []).forEach(p => add(p.full || p.name));
    Object.values(D.teams || {}).forEach(t => add(t?.name));
  }
  QUIZ.pool = [...seen.entries()].map(([norm, label]) => ({ norm, label, words: norm.split(" ") }));
  QUIZ.poolKey = key;
  return QUIZ.pool;
}

function quizSuggestions(raw, limit = 6) {
  const q = quizNormalize(raw);
  if (q.length < 3) return [];
  const taken = new Set(QUIZ.misses.map(quizNormalize));
  (QUIZ.current?.answers || []).forEach(a => {
    if (QUIZ.guessed.has(a.rank)) taken.add(quizNormalize(quizStripTransfer(quizAnswerLabel(a))));
  });
  const out = [];
  for (const it of quizNamePool()) {
    if (taken.has(it.norm) || it.norm === q) continue;
    let score = -1;
    if (it.norm.startsWith(q)) score = 0;
    else if (it.words.some(w => w.startsWith(q))) score = 1;
    else if (q.includes(" ") && it.norm.includes(q)) score = 2;
    if (score >= 0) out.push({ label: it.label, score });
  }
  out.sort((a, b) => a.score - b.score || a.label.localeCompare(b.label));
  return out.slice(0, limit).map(x => x.label);
}

function quizRenderSuggest() {
  const list = $("#quizSuggest"), inp = $("#quizInput");
  if (!list || !inp) return;
  const { items, sel } = QUIZ.suggest;
  const open = items.length > 0;
  list.hidden = !open;
  inp.setAttribute("aria-expanded", String(open));
  list.innerHTML = items.map((label, i) =>
    `<li role="option" id="qzs${i}" class="qz-sug${i === sel ? " active" : ""}" aria-selected="${i === sel}" data-qsug="${i}">${esc(label)}</li>`
  ).join("");
  if (open && sel >= 0) inp.setAttribute("aria-activedescendant", `qzs${sel}`);
  else inp.removeAttribute("aria-activedescendant");
}

function quizCloseSuggest() {
  QUIZ.suggest = { items: [], sel: -1 };
  quizRenderSuggest();
}

function quizPickSuggest(i) {
  const label = QUIZ.suggest.items[i];
  const inp = $("#quizInput");
  if (!label || !inp) return;
  inp.value = label;
  QUIZ.draft = label;
  quizCloseSuggest();
  inp.focus();
  inp.setSelectionRange(label.length, label.length);
}

function quizCalcPoints(guessedCount, livesRemaining, status) {
  const base = Math.max(0, guessedCount) * 10;
  const bonus = status === "won" ? Math.max(0, livesRemaining) * 10 : 0;
  return base + bonus;
}

function quizDefaultStats() {
  return {
    played: 0,
    won: 0,
    totalPoints: 0,
    currentStreak: 0,
    maxStreak: 0,
    lastCompletedDate: null,
    lifeDistribution: { "3": 0, "2": 0, "1": 0, "0": 0 },
  };
}

function quizLoadStats() {
  const def = quizDefaultStats();
  try {
    const raw = JSON.parse(localStorage.getItem(QUIZ_STATS_KEY));
    if (!raw || typeof raw !== "object") return def;
    const dist = raw.lifeDistribution && typeof raw.lifeDistribution === "object" ? raw.lifeDistribution : {};
    return {
      played: Number.isFinite(raw.played) ? Math.max(0, raw.played) : 0,
      won: Number.isFinite(raw.won) ? Math.max(0, raw.won) : 0,
      totalPoints: Number.isFinite(raw.totalPoints) ? Math.max(0, raw.totalPoints) : 0,
      currentStreak: Number.isFinite(raw.currentStreak) ? Math.max(0, raw.currentStreak) : 0,
      maxStreak: Number.isFinite(raw.maxStreak) ? Math.max(0, raw.maxStreak) : 0,
      lastCompletedDate: typeof raw.lastCompletedDate === "string" ? raw.lastCompletedDate : null,
      lifeDistribution: {
        "3": Number.isFinite(dist["3"]) ? Math.max(0, dist["3"]) : 0,
        "2": Number.isFinite(dist["2"]) ? Math.max(0, dist["2"]) : 0,
        "1": Number.isFinite(dist["1"]) ? Math.max(0, dist["1"]) : 0,
        "0": Number.isFinite(dist["0"]) ? Math.max(0, dist["0"]) : 0,
      },
    };
  } catch (e) {
    return def;
  }
}

function quizSaveStats(stats) {
  try {
    localStorage.setItem(QUIZ_STATS_KEY, JSON.stringify(stats));
  } catch (e) {}
}

function quizApplyDailyResult(stats, dateStr, won, livesRemaining, pointsEarned) {
  const next = {
    played: stats.played + 1,
    won: stats.won + (won ? 1 : 0),
    totalPoints: stats.totalPoints + pointsEarned,
    currentStreak: stats.currentStreak,
    maxStreak: stats.maxStreak,
    lastCompletedDate: dateStr,
    lifeDistribution: { ...stats.lifeDistribution },
  };
  const lifeKey = String(Math.max(0, Math.min(QUIZ_MAX_LIVES, livesRemaining)));
  next.lifeDistribution[lifeKey] = (next.lifeDistribution[lifeKey] || 0) + 1;

  if (!won) {
    next.currentStreak = 0;
  } else {
    const diff = stats.lastCompletedDate ? quizDayDiff(stats.lastCompletedDate, dateStr) : NaN;
    next.currentStreak = diff === 1 ? stats.currentStreak + 1 : 1;
    next.maxStreak = Math.max(next.maxStreak, next.currentStreak);
  }
  return next;
}

function quizWinPct(stats) {
  return stats.played > 0 ? Math.round((stats.won / stats.played) * 100) : 0;
}

function quizAvgPoints(stats) {
  return stats.played > 0 ? Math.round((stats.totalPoints / stats.played) * 10) / 10 : 0;
}

function quizDayKey(dateStr) {
  return QUIZ_DAY_PREFIX + dateStr;
}

function quizLoadDayState(dateStr) {
  try {
    const raw = JSON.parse(localStorage.getItem(quizDayKey(dateStr)));
    if (!raw || typeof raw !== "object" || !Array.isArray(raw.guessedRanks)) return null;
    const status = ["in_progress", "won", "lost"].includes(raw.status) ? raw.status : "in_progress";
    const livesRemaining = Number.isFinite(raw.livesRemaining)
      ? Math.max(0, Math.min(QUIZ_MAX_LIVES, raw.livesRemaining))
      : QUIZ_MAX_LIVES;
    const guessedRanks = raw.guessedRanks.filter(r => Number.isInteger(r) && r >= 1 && r <= 5);
    const misses = Array.isArray(raw.misses)
      ? raw.misses.filter(m => typeof m === "string" && m.trim().length > 0)
      : [];
    const pointsEarned = Number.isFinite(raw.pointsEarned)
      ? raw.pointsEarned
      : quizCalcPoints(guessedRanks.length, livesRemaining, status);
    return { guessedRanks, misses, livesRemaining, status, pointsEarned };
  } catch (e) {
    return null;
  }
}

function quizSaveDayState(dateStr, state) {
  try {
    localStorage.setItem(quizDayKey(dateStr), JSON.stringify({
      guessedRanks: [...state.guessedRanks],
      misses: [...(state.misses || [])],
      livesRemaining: state.livesRemaining,
      status: state.status,
      pointsEarned: state.pointsEarned,
    }));
  } catch (e) {}
}

function quizArchiveOptionLabel(question, dayNumber) {
  const saved = quizLoadDayState(question.date);
  const base = `#${dayNumber} · ${quizDateText(question.date)} — ${question.category}`;
  if (!saved || saved.status === "in_progress") return base;
  const mark = saved.status === "won" ? "✓" : "✗";
  return `${mark} ${base} (${saved.pointsEarned}/80)`;
}

function quizSortedAnswers(question) {
  return (question?.answers || []).slice().sort((a, b) => a.rank - b.rank);
}

function quizEmojiGrid(question, guessedRanks) {
  return quizSortedAnswers(question)
    .map(a => (guessedRanks.has(a.rank) ? "🟩" : "🟥"))
    .join("");
}

function quizSelectDaily(questions, today) {
  const sorted = questions.slice().sort((a, b) => a.date.localeCompare(b.date));
  const exactIdx = sorted.findIndex(q => q.date === today);
  if (exactIdx !== -1) {
    return { question: sorted[exactIdx], dayNumber: exactIdx + 1, isExact: true };
  }
  // Outside scheduled range: pick the most recent available question <= today; if before schedule, use the first one.
  let recentIdx = -1;
  for (let i = 0; i < sorted.length; i++) {
    if (sorted[i].date <= today) recentIdx = i;
  }
  const idx = recentIdx !== -1 ? recentIdx : 0;
  return { question: sorted[idx], dayNumber: idx + 1, isExact: false };
}

function quizPastQuestions(questions, today) {
  return questions
    .map((q, idx) => ({ q, dayNumber: idx + 1 }))
    .filter(({ q }) => q.date < today)
    .reverse();
}

function quizShareText(question, dayNumber, guessedRanks, lives, pointsEarned, stats, mode = "daily") {
  const grid = quizEmojiGrid(question, guessedRanks);
  const hearts = lives > 0 ? "❤️".repeat(lives) : "💀";
  if (mode === "archive") {
    return [
      `FPL Lab Quiz Practice (#${dayNumber} • ${quizDateText(question.date)})`,
      `${grid} (${pointsEarned}/80 pts)`,
      hearts,
    ].join("\n");
  }
  const streak = stats?.currentStreak ?? 0;
  return [
    `FPL Lab Daily Quiz (#${dayNumber} • ${quizDateText(question.date)})`,
    `${grid} (${pointsEarned}/80 pts)`,
    `${hearts} | 🔥 ${streak}-Day Streak`,
  ].join("\n");
}

/* ---------- 1200x675 share card (spoiler-free rank bars + 80-pt score & streak) ---------- */
const QUIZ_CARD_W = 1200, QUIZ_CARD_H = 675;

function quizShareCardData() {
  const q = QUIZ.current;
  if (!q || QUIZ.status === "in_progress") return null;
  const stats = quizLoadStats();
  const pts = quizCalcPoints(QUIZ.guessed.size, QUIZ.lives, QUIZ.status);
  const answers = quizSortedAnswers(q);
  return {
    mode: QUIZ.mode,
    dayNumber: QUIZ.currentNumber,
    date: q.date,
    category: q.category,
    question: q.question,
    status: QUIZ.status,
    points: pts,
    lives: QUIZ.lives,
    maxLives: QUIZ_MAX_LIVES,
    foundCount: QUIZ.guessed.size,
    totalCount: answers.length,
    ranks: answers.map(a => ({ rank: a.rank, found: QUIZ.guessed.has(a.rank) })),
    streak: stats.currentStreak,
    winPct: quizWinPct(stats),
    played: stats.played,
  };
}

function quizWrapText(ctx, text, maxWidth, maxLines = 2) {
  const words = String(text || "").split(/\s+/).filter(Boolean);
  const lines = [];
  let cur = "";
  for (const w of words) {
    const test = cur ? `${cur} ${w}` : w;
    if (ctx.measureText(test).width <= maxWidth || !cur) {
      cur = test;
    } else {
      lines.push(cur);
      cur = w;
    }
  }
  if (cur) lines.push(cur);
  if (lines.length > maxLines) {
    const kept = lines.slice(0, maxLines);
    let last = kept[maxLines - 1];
    while (last.length > 1 && ctx.measureText(last + "…").width > maxWidth) {
      last = last.slice(0, -1).trimEnd();
    }
    kept[maxLines - 1] = last + "…";
    return kept;
  }
  return lines;
}

function quizDrawShareCard(cv, d) {
  cv.width = QUIZ_CARD_W;
  cv.height = QUIZ_CARD_H;
  const x = cv.getContext("2d");
  const disp = '"Barlow Condensed", "Arial Narrow", sans-serif';
  const body = 'Inter, system-ui, sans-serif';
  const rr = (X, Y, w, h, r) => {
    x.beginPath();
    x.moveTo(X + r, Y);
    x.arcTo(X + w, Y, X + w, Y + h, r);
    x.arcTo(X + w, Y + h, X, Y + h, r);
    x.arcTo(X, Y + h, X, Y, r);
    x.arcTo(X, Y, X + w, Y, r);
    x.closePath();
  };

  // Left pitch area (720px wide) — spoiler-free question & 5 ranked result bars
  const PW = 720;
  const g = x.createLinearGradient(0, 0, 0, QUIZ_CARD_H);
  g.addColorStop(0, "#184f34");
  g.addColorStop(1, "#103724");
  x.fillStyle = g;
  x.fillRect(0, 0, PW, QUIZ_CARD_H);

  // Subtle pitch chalk frame
  x.strokeStyle = "rgba(255,255,255,0.14)";
  x.lineWidth = 2;
  x.strokeRect(24, 24, PW - 48, QUIZ_CARD_H - 48);

  // Category & Day header
  x.fillStyle = "#6fe0a2";
  x.font = `700 22px ${disp}`;
  x.textAlign = "left";
  x.textBaseline = "alphabetic";
  const headerTag = `${d.category.toUpperCase()}  ·  ${d.mode === "archive" ? "PRACTICE" : "DAILY"} #${d.dayNumber} (${quizDateText(d.date)})`;
  x.fillText(headerTag, 48, 70);

  // Question prompt (up to 2 lines)
  x.fillStyle = "#ffffff";
  x.font = `700 32px ${body}`;
  const qLines = quizWrapText(x, d.question, PW - 96, 2);
  qLines.forEach((ln, idx) => {
    x.fillText(ln, 48, 118 + idx * 40);
  });

  // 5 Ranked spoiler-free bars
  const startY = 188;
  const barH = 72;
  const barGap = 14;
  const barW = PW - 96;
  d.ranks.forEach((r, idx) => {
    const by = startY + idx * (barH + barGap);
    x.fillStyle = r.found ? "rgba(47, 163, 107, 0.28)" : "rgba(255, 107, 94, 0.16)";
    rr(48, by, barW, barH, 12);
    x.fill();
    x.strokeStyle = r.found ? "#4fcf8a" : "rgba(255, 107, 94, 0.55)";
    x.lineWidth = 2;
    x.stroke();

    // Rank badge box
    x.fillStyle = r.found ? "#2fa36b" : "rgba(255, 107, 94, 0.28)";
    rr(62, by + 12, 48, 48, 8);
    x.fill();

    x.fillStyle = r.found ? "#04140b" : "#ff9d8f";
    x.font = `700 28px ${disp}`;
    x.textAlign = "center";
    x.fillText(String(r.rank), 86, by + 46);

    // Status label (no spoiler of the answer name)
    x.textAlign = "left";
    x.fillStyle = r.found ? "#ececee" : "rgba(236, 236, 238, 0.65)";
    x.font = `600 22px ${body}`;
    x.fillText(r.found ? `Rank #${r.rank} found` : `Rank #${r.rank} missed`, 128, by + 44);

    // Right status pill
    x.textAlign = "right";
    x.fillStyle = r.found ? "#6fe0a2" : "#ff9a8f";
    x.font = `700 22px ${disp}`;
    x.fillText(r.found ? "✓ +10 PTS" : "✗ 0 PTS", 48 + barW - 20, by + 44);
  });

  // Right dark scorecard panel (480px wide)
  const X0 = PW + 44;
  x.fillStyle = "#111214";
  x.fillRect(PW, 0, QUIZ_CARD_W - PW, QUIZ_CARD_H);

  x.textAlign = "left";
  x.fillStyle = "#5ccf94";
  x.font = `700 22px ${disp}`;
  x.fillText("FPL LAB · FOOTBALL QUIZ", X0, 70);

  x.fillStyle = "#ffffff";
  x.font = `700 44px ${disp}`;
  x.fillText(d.status === "won" ? "CLEAN SWEEP!" : "FULL TIME", X0, 122);

  // Big score /80
  x.fillStyle = "#ffffff";
  x.font = `700 124px ${disp}`;
  const scoreStr = String(d.points);
  x.fillText(scoreStr, X0, 260);
  const sw = x.measureText(scoreStr).width;
  x.fillStyle = "#a1a2a8";
  x.font = `700 38px ${disp}`;
  x.fillText("/80 PTS", X0 + sw + 10, 260);

  // Breakdown lines
  x.fillStyle = "#ececee";
  x.font = `600 22px ${body}`;
  x.fillText(`Answers found: ${d.foundCount}/${d.totalCount} (${d.foundCount * 10} pts)`, X0, 322);
  x.fillText(
    `Lives remaining: ${d.lives}/${d.maxLives} (${d.status === "won" ? `+${d.lives * 10} bonus` : "no win bonus"})`,
    X0,
    358
  );

  // Streak & career box
  x.fillStyle = "#18191b";
  rr(X0, 404, QUIZ_CARD_W - X0 - 44, 150, 14);
  x.fill();
  x.strokeStyle = "#2b2c30";
  x.lineWidth = 2;
  x.stroke();

  x.fillStyle = "#ffd23f";
  x.font = `700 36px ${disp}`;
  x.fillText(`${d.streak}-DAY STREAK`, X0 + 24, 460);

  x.fillStyle = "#a1a2a8";
  x.font = `500 20px ${body}`;
  x.fillText(`Played: ${d.played}  ·  Win rate: ${d.winPct}%`, X0 + 24, 502);
  x.fillText("Spoiler-free share card", X0 + 24, 532);

  x.fillStyle = "#7d9286";
  x.font = `500 15px ${body}`;
  x.fillText("FPL LAB · #quiz", X0, QUIZ_CARD_H - 32);
  return cv;
}

async function quizShareImage(kind) {
  const d = quizShareCardData();
  if (!d) return;
  try { await document.fonts?.ready; } catch (e) {}
  const cv = quizDrawShareCard(document.createElement("canvas"), d);
  const blob = await new Promise(res => cv.toBlob(res, "image/png"));
  if (!blob) {
    QUIZ.copyMsg = "The image couldn't be made in this browser.";
    render();
    return;
  }
  const name = `fpl-lab-quiz-${d.date}.png`;
  if (kind === "copy") {
    try {
      if (!navigator.clipboard?.write || typeof ClipboardItem === "undefined") throw new Error("no image clipboard");
      await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
      QUIZ.copyMsg = "Share image copied to clipboard!";
    } catch (e) {
      QUIZ.copyMsg = "This browser won't copy images; use Download Image instead.";
    }
  } else {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    QUIZ.copyMsg = `Saved ${name}.`;
  }
  render();
}

function quizLoadDailyIntoBoard() {
  const q = QUIZ.dailyQuestion;
  if (!q) return;
  QUIZ.mode = "daily";
  QUIZ.current = q;
  QUIZ.currentNumber = QUIZ.dailyNumber;
  const saved = quizLoadDayState(q.date);
  if (saved) {
    QUIZ.guessed = new Set(saved.guessedRanks);
    QUIZ.misses = [...(saved.misses || [])];
    QUIZ.lives = saved.livesRemaining;
    QUIZ.status = saved.status;
    QUIZ.pointsEarned = saved.pointsEarned;
  } else {
    QUIZ.guessed = new Set();
    QUIZ.misses = [];
    QUIZ.lives = QUIZ_MAX_LIVES;
    QUIZ.status = "in_progress";
    QUIZ.pointsEarned = 0;
  }
  QUIZ.feedback = "";
  QUIZ.feedbackTone = "";
  QUIZ.shake = false;
  QUIZ.copyMsg = "";
  QUIZ.draft = "";
  QUIZ.suggest = { items: [], sel: -1 };
}

function quizStartArchiveQuestion(question, dayNumber) {
  QUIZ.mode = "archive";
  QUIZ.current = question;
  QUIZ.currentNumber = dayNumber;
  QUIZ.guessed = new Set();
  QUIZ.misses = [];
  QUIZ.lives = QUIZ_MAX_LIVES;
  QUIZ.status = "in_progress";
  QUIZ.pointsEarned = 0;
  QUIZ.feedback = "";
  QUIZ.feedbackTone = "";
  QUIZ.shake = false;
  QUIZ.copyMsg = "";
  QUIZ.draft = "";
  QUIZ.suggest = { items: [], sel: -1 };
}

function quizValidateQuestions(raw) {
  if (!Array.isArray(raw)) return [];
  return raw
    .filter(q =>
      q && typeof q.id === "string" && typeof q.date === "string" && /^\d{4}-\d{2}-\d{2}$/.test(q.date) &&
      typeof q.question === "string" &&
      Array.isArray(q.answers) && q.answers.length === 5 &&
      q.answers.every(a => a && typeof a.rank === "number" && typeof quizAnswerLabel(a) === "string" && quizAnswerLabel(a).length > 0)
    )
    .sort((a, b) => a.date.localeCompare(b.date));
}

async function quizLoadData() {
  if (QUIZ.loading) return;
  QUIZ.loading = true;
  QUIZ.error = null;
  let res;
  try {
    res = await fetch(QUIZ_DATA_URL, { cache: "no-cache" });
  } catch (e) {
    QUIZ.loading = false;
    QUIZ.error = "Couldn't reach the quiz questions file. Check your connection and try again.";
    if (S.view === "quiz") render();
    return;
  }
  if (!res.ok) {
    QUIZ.loading = false;
    QUIZ.error = `Quiz questions file returned ${res.status}.`;
    if (S.view === "quiz") render();
    return;
  }
  let data;
  try {
    data = await res.json();
  } catch (e) {
    QUIZ.loading = false;
    QUIZ.error = "Quiz questions file wasn't readable JSON.";
    if (S.view === "quiz") render();
    return;
  }
  const valid = quizValidateQuestions(data);
  QUIZ.loading = false;
  if (!valid.length) {
    QUIZ.error = "No valid quiz questions were found in data/quiz_questions.json.";
    if (S.view === "quiz") render();
    return;
  }
  QUIZ.questions = valid;
  QUIZ.loaded = true;
  QUIZ.today = quizLocalDate();
  const picked = quizSelectDaily(valid, QUIZ.today);
  QUIZ.dailyQuestion = picked.question;
  QUIZ.dailyNumber = picked.dayNumber;
  if (!QUIZ.current) quizLoadDailyIntoBoard();
  if (S.view === "quiz") render();
}

function quizLifeIcon(active) {
  return `<span class="qz-life${active ? "" : " lost"}" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M12 21s-7.2-4.6-9.3-8.7C1 8.9 3.1 5 6.8 5c2 0 3.7 1.1 5.2 2.8C13.5 6.1 15.2 5 17.2 5c3.7 0 5.8 3.9 4.1 7.3C19.2 16.4 12 21 12 21z"/></svg></span>`;
}

function quizStatsHtml(stats) {
  const winPct = quizWinPct(stats);
  const avgPts = quizAvgPoints(stats);
  const rows = [
    ["3", "3 ❤️", "3 lives left"],
    ["2", "2 ❤️", "2 lives left"],
    ["1", "1 ❤️", "1 life left"],
    ["0", "0 💀", "0 lives left (loss)"],
  ];
  const maxVal = Math.max(1, ...rows.map(([k]) => stats.lifeDistribution[k] || 0));
  const distHtml = QUIZ.statsOpen ? `<div class="qz-dist" role="region" aria-label="Lives remaining distribution">
    <p class="qz-dist-title">Lives remaining distribution</p>
    <div class="qz-dist-rows">
      ${rows.map(([k, lbl, aria]) => {
        const count = stats.lifeDistribution[k] || 0;
        const pct = Math.round((count / maxVal) * 100);
        return `<div class="qz-dist-row">
          <span class="qz-dist-lbl" aria-label="${aria}">${lbl}</span>
          <div class="qz-dist-track"><div class="qz-dist-fill${k === "0" ? " loss" : ""}" style="width:${count ? Math.max(8, pct) : 0}%"></div></div>
          <span class="qz-dist-val">${count}</span>
        </div>`;
      }).join("")}
    </div>
  </div>` : "";

  return `<div class="panel qz-stats-panel">
    <div class="qz-stats-bar" aria-label="Daily quiz statistics">
      <div class="qz-stat-item"><span class="qz-stat-val">${stats.played}</span><span class="qz-stat-lbl">Played</span></div>
      <div class="qz-stat-item"><span class="qz-stat-val">${winPct}%</span><span class="qz-stat-lbl">Win %</span></div>
      <div class="qz-stat-item"><span class="qz-stat-val">${stats.currentStreak}${stats.currentStreak ? " 🔥" : ""}</span><span class="qz-stat-lbl">Streak</span></div>
      <div class="qz-stat-item"><span class="qz-stat-val">${stats.maxStreak}</span><span class="qz-stat-lbl">Max</span></div>
      <div class="qz-stat-item"><span class="qz-stat-val">${avgPts}<small>/80</small></span><span class="qz-stat-lbl">Avg pts</span></div>
      <button class="btn ghost sm qz-dist-toggle" type="button" id="quizStatsToggle" aria-expanded="${QUIZ.statsOpen}">${QUIZ.statsOpen ? "Hide breakdown" : "Breakdown"}</button>
    </div>
    ${distHtml}
  </div>`;
}

function vQuiz() {
  const head = `<header class="page-title"><h1>Football Quiz</h1><p>Daily top-5 football trivia with three lives, an 80-point maximum score and a practice archive.</p></header>`;
  if (!QUIZ.loaded && !QUIZ.loading && !QUIZ.error) {
    quizLoadData();
  }
  if (QUIZ.error) {
    return `${head}<div id="quiz">${stateView({
      kind: "error",
      title: "Football Quiz couldn't load",
      body: esc(QUIZ.error),
      action: '<button class="btn primary" type="button" id="quizRetry">Try again</button>',
    })}</div>`;
  }
  if (!QUIZ.loaded || !QUIZ.current) {
    return `${head}<div id="quiz"><div class="panel"><p class="note" role="status">Loading quiz questions…</p></div></div>`;
  }

  const q = QUIZ.current;
  const answers = quizSortedAnswers(q);
  const finished = QUIZ.status !== "in_progress";
  const stats = quizLoadStats();
  const past = quizPastQuestions(QUIZ.questions, QUIZ.today || quizLocalDate());
  const isPractice = QUIZ.mode === "archive";
  const dailySaved = QUIZ.dailyQuestion ? quizLoadDayState(QUIZ.dailyQuestion.date) : null;
  const dailyMark = dailySaved && dailySaved.status !== "in_progress"
    ? `${dailySaved.status === "won" ? "✓ " : "✗ "}`
    : "";

  const archiveHtml = `<div class="qz-archive">
    <label class="qz-archive-lbl" for="quizArchive">Quiz date</label>
    <select id="quizArchive" class="sel qz-archive-sel" aria-label="Past Questions Archive">
      <option value="daily"${!isPractice ? " selected" : ""}>${dailyMark}Today · #${QUIZ.dailyNumber} (${quizDateText(QUIZ.dailyQuestion.date)})</option>
      ${past.length
        ? `<optgroup label="Past Questions Archive (Practice)">${past.map(({ q: pq, dayNumber }) =>
            `<option value="${esc(pq.date)}"${isPractice && q.date === pq.date ? " selected" : ""}>${esc(quizArchiveOptionLabel(pq, dayNumber))}</option>`
          ).join("")}</optgroup>`
        : '<option value="" disabled>No past dates in archive yet</option>'}
    </select>
  </div>`;

  const livesHtml = `<div class="qz-lives" role="img" aria-label="${QUIZ.lives} of ${QUIZ_MAX_LIVES} lives remaining">
    <span class="qz-lives-lbl">Lives</span>
    ${Array.from({ length: QUIZ_MAX_LIVES }, (_, i) => quizLifeIcon(i < QUIZ.lives)).join("")}
  </div>`;

  const slotsHtml = answers.map(a => {
    const label = quizAnswerLabel(a);
    const isGuessed = QUIZ.guessed.has(a.rank);
    const isMissed = !isGuessed && QUIZ.status === "lost";
    const cls = isGuessed ? " guessed" : isMissed ? " missed" : "";
    const content = isGuessed || isMissed
      ? `<span class="qz-name">${esc(label)}${isMissed ? '<span class="qz-missed-tag">Missed</span>' : ""}</span><span class="qz-stat">${esc(a.stat || "")}</span>`
      : `<span class="qz-hidden">Hidden answer #${a.rank}</span>`;
    return `<li class="qz-slot${cls}">
      <span class="qz-rank" aria-label="Rank ${a.rank}">${a.rank}</span>
      <div class="qz-body">${content}</div>
    </li>`;
  }).join("");

  const missesHtml = QUIZ.misses.length
    ? `<div class="qz-misses" aria-label="Wrong guesses">${QUIZ.misses.map(m => `<span class="qz-miss-chip">✗ ${esc(m)}</span>`).join("")}</div>`
    : "";

  const pts = finished ? QUIZ.pointsEarned : quizCalcPoints(QUIZ.guessed.size, QUIZ.lives, QUIZ.status);
  const nextIn = quizNextCountdown();
  const endHtml = finished ? `<div class="qz-end ${QUIZ.status === "won" ? "win" : "loss"}" role="status">
    <div class="qz-end-top">
      <p class="qz-end-title">${QUIZ.status === "won"
        ? `Clean sweep! 5/5 with ${QUIZ.lives} ${QUIZ.lives === 1 ? "life" : "lives"} left`
        : `Full time — ${QUIZ.guessed.size}/5 guessed`}</p>
      <span class="qz-end-pts">${pts}/80 pts</span>
    </div>
    <p class="note">${isPractice
      ? "Practice replay — saved to your archive checklist without changing your official daily streak."
      : `Daily #${QUIZ.currentNumber} (${quizDateText(q.date)}) saved · 🔥 ${stats.currentStreak}-day streak · Next daily quiz in <b class="qz-next-cd">${nextIn}</b>`}</p>
    <div class="qz-end-grid" aria-label="Result grid ${quizEmojiGrid(q, QUIZ.guessed)}">${quizEmojiGrid(q, QUIZ.guessed)}</div>
    <div class="qz-actions">
      <button class="btn primary" type="button" id="quizCopy">Copy Result</button>
      <button class="btn" type="button" data-qshare="copy">Copy Image</button>
      <button class="btn ghost" type="button" data-qshare="download">Download Image</button>
      ${isPractice
        ? '<button class="btn" type="button" id="quizReplay">Play Again</button><button class="btn ghost" type="button" id="quizBackDaily">Today\'s Daily Quiz</button>'
        : (past.length ? '<button class="btn" type="button" id="quizPracticeRandom">Practice Past Question</button>' : "")}
      <span class="qz-copy-msg" aria-live="polite">${esc(QUIZ.copyMsg)}</span>
    </div>
  </div>` : "";

  return `${head}<div id="quiz">
    ${quizStatsHtml(stats)}

    <div class="panel">
      <div class="qz-meta-row">
        <div class="qz-badges">
          <span class="qz-cat">${esc(q.category)}</span>
          <span class="qz-day-badge${isPractice ? " practice" : ""}">${isPractice ? `Practice · #${QUIZ.currentNumber} · ${quizDateText(q.date)}` : `Daily #${QUIZ.currentNumber} · ${quizDateText(q.date)}`}</span>
        </div>
        ${archiveHtml}
      </div>
      <div class="qz-head">
        <h2 class="qz-title">${esc(q.question)}</h2>
        ${livesHtml}
      </div>
    </div>

    <div class="panel">
      <ol class="qz-board" aria-label="Ranked answers 1 to 5">${slotsHtml}</ol>
    </div>

    <div class="panel">
      <form class="qz-form" id="quizForm" novalidate>
        <div class="qz-input-wrap">
          <input
            id="quizInput"
            class="qz-input${QUIZ.shake ? " shake" : ""}"
            type="text"
            role="combobox"
            aria-autocomplete="list"
            aria-expanded="false"
            aria-controls="quizSuggest"
            autocomplete="off"
            autocorrect="off"
            autocapitalize="off"
            spellcheck="false"
            aria-label="Enter a guess"
            placeholder="${finished ? "Round finished" : "Type a name and press Enter…"}"
            value="${esc(QUIZ.draft)}"
            ${finished ? "disabled" : ""}
          >
          <ul id="quizSuggest" class="qz-suggest" role="listbox" aria-label="Name suggestions" hidden></ul>
        </div>
        <button class="btn primary qz-submit" type="submit" ${finished ? "disabled" : ""}>Submit</button>
        ${finished ? "" : '<button class="btn ghost qz-giveup" type="button" id="quizGiveUp">Give up</button>'}
      </form>
      ${missesHtml}
      <p class="qz-feedback${QUIZ.feedbackTone ? " " + QUIZ.feedbackTone : ""}" id="quizFeedback" aria-live="polite">${esc(QUIZ.feedback)}</p>
      ${endHtml}
    </div>
  </div>`;
}

function quizPersistProgress(prevStatus) {
  if (!QUIZ.current) return;
  const pts = quizCalcPoints(QUIZ.guessed.size, QUIZ.lives, QUIZ.status);
  QUIZ.pointsEarned = pts;

  if (QUIZ.mode === "archive") {
    // Save archive completion to the date's checklist slot if finished and not overwriting a better/won record,
    // without ever touching official daily stats (fpl_lab_quiz_stats).
    if (QUIZ.status !== "in_progress") {
      const existing = quizLoadDayState(QUIZ.current.date);
      const shouldSave =
        !existing ||
        existing.status === "in_progress" ||
        (existing.status === "lost" && QUIZ.status === "won") ||
        (existing.status === QUIZ.status && pts > (existing.pointsEarned || 0));
      if (shouldSave) {
        quizSaveDayState(QUIZ.current.date, {
          guessedRanks: [...QUIZ.guessed],
          misses: [...QUIZ.misses],
          livesRemaining: QUIZ.lives,
          status: QUIZ.status,
          pointsEarned: pts,
        });
      }
    }
    return;
  }

  quizSaveDayState(QUIZ.current.date, {
    guessedRanks: [...QUIZ.guessed],
    misses: [...QUIZ.misses],
    livesRemaining: QUIZ.lives,
    status: QUIZ.status,
    pointsEarned: pts,
  });
  if (prevStatus === "in_progress" && QUIZ.status !== "in_progress") {
    const stats = quizLoadStats();
    if (stats.lastCompletedDate !== QUIZ.current.date) {
      const updated = quizApplyDailyResult(
        stats,
        QUIZ.current.date,
        QUIZ.status === "won",
        QUIZ.lives,
        pts
      );
      quizSaveStats(updated);
    }
  }
}

function quizHandleGiveUp() {
  if (QUIZ.status !== "in_progress" || !QUIZ.current) return;
  const prevStatus = QUIZ.status;
  QUIZ.lives = 0;
  QUIZ.status = "lost";
  QUIZ.shake = false;
  QUIZ.draft = "";
  QUIZ.suggest = { items: [], sel: -1 };
  QUIZ.pointsEarned = quizCalcPoints(QUIZ.guessed.size, 0, "lost");
  QUIZ.feedback = "Round ended — remaining answers revealed above.";
  QUIZ.feedbackTone = "bad";
  quizPersistProgress(prevStatus);
}

function quizHandleSubmit(rawGuess) {
  if (QUIZ.status !== "in_progress" || !QUIZ.current) return;
  const prevStatus = QUIZ.status;
  QUIZ.suggest = { items: [], sel: -1 };
  const res = quizEvaluateGuess(QUIZ.current, QUIZ.guessed, rawGuess, QUIZ.misses);
  QUIZ.shake = false;
  if (res.kind === "empty") {
    QUIZ.feedback = "Type an answer first.";
    QUIZ.feedbackTone = "warn";
    return;
  }
  if (res.kind === "correct") {
    QUIZ.guessed.add(res.answer.rank);
    QUIZ.draft = "";
    QUIZ.feedback = `Rank #${res.answer.rank} — ${quizAnswerLabel(res.answer)}!${res.fuzzy ? " (close enough!)" : ""}`;
    QUIZ.feedbackTone = "good";
    if (QUIZ.guessed.size === QUIZ.current.answers.length) {
      QUIZ.status = "won";
      QUIZ.pointsEarned = quizCalcPoints(QUIZ.guessed.size, QUIZ.lives, "won");
    }
    quizPersistProgress(prevStatus);
    return;
  }
  if (res.kind === "duplicate" || res.kind === "already_missed") {
    QUIZ.draft = "";
    QUIZ.feedback = res.message;
    QUIZ.feedbackTone = "warn";
    return;
  }
  if (res.kind === "ambiguous") {
    QUIZ.draft = rawGuess;
    QUIZ.feedback = res.message;
    QUIZ.feedbackTone = "warn";
    return;
  }
  // wrong guess: record miss chip, deduct 1 life and trigger shake
  const cleanMiss = String(rawGuess ?? "").trim().replace(/\s+/g, " ");
  if (cleanMiss) QUIZ.misses.push(cleanMiss);
  QUIZ.lives = Math.max(0, QUIZ.lives - 1);
  QUIZ.draft = "";
  QUIZ.shake = true;
  if (QUIZ.lives === 0) {
    QUIZ.status = "lost";
    QUIZ.pointsEarned = quizCalcPoints(QUIZ.guessed.size, 0, "lost");
    QUIZ.feedback = "Out of lives! Remaining answers revealed above.";
    QUIZ.feedbackTone = "bad";
  } else {
    QUIZ.feedback = `Not in the top 5 — ${QUIZ.lives} ${QUIZ.lives === 1 ? "life" : "lives"} left.`;
    QUIZ.feedbackTone = "bad";
  }
  quizPersistProgress(prevStatus);
}

function bindQuiz() {
  if (S.view !== "quiz") return;
  const retry = $("#quizRetry");
  if (retry) {
    retry.onclick = () => {
      QUIZ.error = null;
      quizLoadData();
      render();
    };
  }
  const statsToggle = $("#quizStatsToggle");
  if (statsToggle) {
    statsToggle.onclick = () => {
      QUIZ.statsOpen = !QUIZ.statsOpen;
      render();
      $("#quizStatsToggle")?.focus();
    };
  }
  const archiveSel = $("#quizArchive");
  if (archiveSel) {
    archiveSel.onchange = () => {
      const val = archiveSel.value;
      if (val === "daily") {
        quizLoadDailyIntoBoard();
      } else {
        const idx = QUIZ.questions.findIndex(x => x.date === val);
        if (idx !== -1) quizStartArchiveQuestion(QUIZ.questions[idx], idx + 1);
      }
      render();
      $("#quizArchive")?.focus();
    };
  }
  const form = $("#quizForm");
  const inp = $("#quizInput");
  const sug = $("#quizSuggest");
  if (inp) {
    inp.oninput = () => {
      QUIZ.draft = inp.value;
      QUIZ.suggest = { items: quizSuggestions(inp.value), sel: -1 };
      quizRenderSuggest();
    };
    inp.onkeydown = e => {
      const n = QUIZ.suggest.items.length;
      if (!n) return;
      if (e.key === "ArrowDown") {
        e.preventDefault();
        QUIZ.suggest.sel = (QUIZ.suggest.sel + 1) % n;
        quizRenderSuggest();
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        QUIZ.suggest.sel = (QUIZ.suggest.sel - 1 + n) % n;
        quizRenderSuggest();
      } else if (e.key === "Enter" && QUIZ.suggest.sel >= 0) {
        e.preventDefault();
        quizPickSuggest(QUIZ.suggest.sel);
      } else if (e.key === "Escape") {
        e.preventDefault();
        quizCloseSuggest();
      }
    };
    inp.onblur = () => {
      setTimeout(() => {
        if (document.activeElement !== inp) quizCloseSuggest();
      }, 120);
    };
    if (QUIZ.shake) {
      inp.addEventListener("animationend", () => inp.classList.remove("shake"), { once: true });
      QUIZ.shake = false;
    }
  }
  if (sug) {
    sug.onmousedown = e => {
      const li = e.target.closest("[data-qsug]");
      if (!li) return;
      e.preventDefault();
      quizPickSuggest(+li.dataset.qsug);
    };
    sug.onclick = e => {
      const li = e.target.closest("[data-qsug]");
      if (li) quizPickSuggest(+li.dataset.qsug);
    };
  }
  if (form && inp) {
    form.onsubmit = e => {
      e.preventDefault();
      quizHandleSubmit(inp.value);
      render();
      const nextInp = $("#quizInput");
      if (nextInp && !nextInp.disabled) {
        nextInp.focus();
        if (QUIZ.draft) nextInp.select();
      } else {
        $("#quizCopy")?.focus();
      }
    };
  }
  const giveUpBtn = $("#quizGiveUp");
  if (giveUpBtn) {
    giveUpBtn.onclick = () => {
      quizHandleGiveUp();
      render();
      $("#quizCopy")?.focus();
    };
  }
  const copyBtn = $("#quizCopy");
  if (copyBtn && QUIZ.current) {
    copyBtn.onclick = async () => {
      const stats = quizLoadStats();
      const pts = quizCalcPoints(QUIZ.guessed.size, QUIZ.lives, QUIZ.status);
      const text = quizShareText(QUIZ.current, QUIZ.currentNumber, QUIZ.guessed, QUIZ.lives, pts, stats, QUIZ.mode);
      try {
        if (!navigator.clipboard?.writeText) throw new Error("clipboard unavailable");
        await navigator.clipboard.writeText(text);
        QUIZ.copyMsg = "Result copied to clipboard!";
      } catch (e) {
        QUIZ.copyMsg = "Clipboard unavailable in this browser.";
      }
      render();
      $("#quizCopy")?.focus();
    };
  }
  document.querySelectorAll("#quiz [data-qshare]").forEach(b => {
    b.onclick = () => quizShareImage(b.dataset.qshare);
  });
  const replayBtn = $("#quizReplay");
  if (replayBtn && QUIZ.current) {
    replayBtn.onclick = () => {
      quizStartArchiveQuestion(QUIZ.current, QUIZ.currentNumber);
      render();
      $("#quizInput")?.focus();
    };
  }
  const backBtn = $("#quizBackDaily");
  if (backBtn) {
    backBtn.onclick = () => {
      quizLoadDailyIntoBoard();
      render();
      $("#quizInput")?.focus();
    };
  }
  const pracBtn = $("#quizPracticeRandom");
  if (pracBtn) {
    pracBtn.onclick = () => {
      const past = quizPastQuestions(QUIZ.questions, QUIZ.today || quizLocalDate());
      if (!past.length) return;
      const pick = past[Math.floor(Math.random() * past.length)];
      quizStartArchiveQuestion(pick.q, pick.dayNumber);
      render();
      $("#quizInput")?.focus();
    };
  }
}
