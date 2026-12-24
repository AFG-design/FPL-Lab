// Football Quiz (#quiz): 50-question daily dataset validation, daily scheduling,
// localStorage board & stats persistence, 80-point scoring, streak/win-% math,
// Past Questions Archive isolation, fuzzy typo tolerance, archive completion marks,
// next-quiz countdown, guess matching and Copy Result formatting.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

function quizApp() {
  const local = new Map();
  const ctx = vm.createContext({
    location: { hash: "#quiz" },
    setTimeout,
    addEventListener: () => {},
    matchMedia: () => ({ matches: false, addEventListener: () => {} }),
    localStorage: {
      getItem: k => local.get(k) ?? null,
      setItem: (k, v) => local.set(k, String(v)),
      removeItem: k => local.delete(k),
    },
    document: { querySelectorAll: () => [], querySelector: () => null, addEventListener: () => {}, getElementById: () => null },
    fetch: () => Promise.resolve({ ok: false, status: 500 }),
  });
  for (const f of ["core/state", "components/ui", "views/quiz"]) {
    vm.runInContext(readFileSync(new URL("../site/js/" + f + ".js", import.meta.url), "utf8"), ctx);
  }
  vm.runInContext("render = () => {};", ctx);
  return {
    local,
    ctx,
    run: expr => vm.runInContext(expr, ctx),
  };
}

test("site/data/quiz_questions.json contains 50 consecutive scheduled top-5 questions", () => {
  const raw = JSON.parse(readFileSync(new URL("../site/data/quiz_questions.json", import.meta.url), "utf8"));
  assert.ok(Array.isArray(raw));
  assert.equal(raw.length, 50);
  assert.equal(raw[0].date, "2026-11-23");
  assert.equal(raw[49].date, "2027-01-11");

  const ids = new Set();
  const dates = new Set();
  for (let i = 0; i < raw.length; i++) {
    const q = raw[i];
    assert.equal(typeof q.id, "string");
    assert.ok(!ids.has(q.id), `duplicate id: ${q.id}`);
    ids.add(q.id);
    assert.match(q.date, /^\d{4}-\d{2}-\d{2}$/);
    assert.ok(!dates.has(q.date), `duplicate date: ${q.date}`);
    dates.add(q.date);
    if (i > 0) {
      const prev = new Date(raw[i - 1].date + "T00:00:00Z");
      const curr = new Date(q.date + "T00:00:00Z");
      assert.equal((curr - prev) / 86400000, 1, `dates must be consecutive at index ${i}`);
    }
    assert.equal(typeof q.category, "string");
    assert.equal(typeof q.question, "string");
    assert.ok(Array.isArray(q.answers) && q.answers.length === 5);
    const ranks = q.answers.map(a => a.rank).sort((a, b) => a - b);
    assert.deepEqual(ranks, [1, 2, 3, 4, 5]);
    for (const a of q.answers) {
      assert.equal(typeof a.display, "string");
      assert.equal(typeof a.stat, "string");
      assert.ok(Array.isArray(a.aliases) && a.aliases.length >= 1);
    }
  }
});

test("quizNormalize lowercases, trims, collapses whitespace and strips diacritics", () => {
  const { run } = quizApp();
  assert.equal(run('quizNormalize("  Gerd   Müller ")'), "gerd muller");
  assert.equal(run('quizNormalize("Cesc Fàbregas")'), "cesc fabregas");
  assert.equal(run('quizNormalize("Petr Čech")'), "petr cech");
  assert.equal(run('quizNormalize("Sergio Agüero")'), "sergio aguero");
  assert.equal(run('quizNormalize("Luka Modrić")'), "luka modric");
  assert.equal(run('quizNormalize("Raúl")'), "raul");
});

test("fuzzy typo tolerance accepts 1-edit and transposed spellings without false positives on short names", () => {
  const { run } = quizApp();
  const data = JSON.parse(readFileSync(new URL("../site/data/quiz_questions.json", import.meta.url), "utf8"));
  run(`
    QUIZ.loaded = true;
    QUIZ.questions = ${JSON.stringify(data)};
    quizStartArchiveQuestion(QUIZ.questions[3], 4); // Clean sheets: Cech, David James, Mark Schwarzer, David de Gea, David Seaman
  `);

  // 1-letter insertion typo: "Schwartzer" -> matches Mark Schwarzer (#3)
  run('quizHandleSubmit("Schwartzer")');
  assert.equal(run("QUIZ.guessed.has(3)"), true);
  assert.equal(run("QUIZ.lives"), 3);
  assert.match(run("QUIZ.feedback"), /close enough!/);

  // Adjacent transposition typo: "Semaan" -> matches David Seaman (#5)
  run('quizHandleSubmit("Semaan")');
  assert.equal(run("QUIZ.guessed.has(5)"), true);
  assert.equal(run("QUIZ.lives"), 3);

  // Fuzzy duplicate of already-guessed Schwarzer does not deduct a life
  run('quizHandleSubmit("Schwartzer")');
  assert.equal(run("QUIZ.feedback"), "Already guessed!");
  assert.equal(run("QUIZ.lives"), 3);

  // Short wrong guess (<5 chars) like "Cechh" (5 chars) vs "Hart" (4 chars)
  run('quizHandleSubmit("Hart")');
  assert.equal(run("QUIZ.lives"), 2, "4-char wrong name must not fuzzy-match");
});

test("daily scheduling selects exact date or falls back cleanly outside range", () => {
  const { run } = quizApp();
  const data = JSON.parse(readFileSync(new URL("../site/data/quiz_questions.json", import.meta.url), "utf8"));
  run(`const qs = ${JSON.stringify(data)};`);

  const exact = run('quizSelectDaily(qs, "2026-12-05")');
  assert.equal(exact.question.date, "2026-12-05");
  assert.equal(exact.dayNumber, 13);
  assert.equal(exact.isExact, true);

  const after = run('quizSelectDaily(qs, "2027-03-01")');
  assert.equal(after.question.date, "2027-01-11");
  assert.equal(after.dayNumber, 50);
  assert.equal(after.isExact, false);

  const before = run('quizSelectDaily(qs, "2026-11-22")');
  assert.equal(before.question.date, "2026-11-23");
  assert.equal(before.dayNumber, 1);
  assert.equal(before.isExact, false);
});

test("80-point scoring, streak calendar-day math, win percentage and life distribution", () => {
  const { run } = quizApp();
  assert.equal(run('quizCalcPoints(5, 3, "won")'), 80);
  assert.equal(run('quizCalcPoints(5, 2, "won")'), 70);
  assert.equal(run('quizCalcPoints(5, 1, "won")'), 60);
  assert.equal(run('quizCalcPoints(3, 0, "lost")'), 30);
  assert.equal(run('quizCalcPoints(0, 0, "lost")'), 0);

  // Default stats -> 0% win rate
  assert.equal(run("quizWinPct(quizDefaultStats())"), 0);

  // Day 1 win with 3 lives -> streak 1, max 1
  run('let st = quizDefaultStats(); st = quizApplyDailyResult(st, "2026-11-23", true, 3, 80);');
  assert.equal(run("st.played"), 1);
  assert.equal(run("st.won"), 1);
  assert.equal(run("st.currentStreak"), 1);
  assert.equal(run("st.maxStreak"), 1);
  assert.equal(run("st.totalPoints"), 80);
  assert.equal(run('st.lifeDistribution["3"]'), 1);

  // Day 2 consecutive win with 2 lives -> streak 2, max 2
  run('st = quizApplyDailyResult(st, "2026-11-24", true, 2, 70);');
  assert.equal(run("st.currentStreak"), 2);
  assert.equal(run("st.maxStreak"), 2);
  assert.equal(run("quizWinPct(st)"), 100);
  assert.equal(run("quizAvgPoints(st)"), 75);

  // Skipped Day 3 -> Day 4 win resets streak to 1, keeps max 2
  run('st = quizApplyDailyResult(st, "2026-11-26", true, 1, 60);');
  assert.equal(run("st.currentStreak"), 1);
  assert.equal(run("st.maxStreak"), 2);

  // Day 5 loss with 3 answers -> streak 0, max still 2, lifeDistribution["0"] = 1
  run('st = quizApplyDailyResult(st, "2026-11-27", false, 0, 30);');
  assert.equal(run("st.played"), 4);
  assert.equal(run("st.won"), 3);
  assert.equal(run("st.currentStreak"), 0);
  assert.equal(run("st.maxStreak"), 2);
  assert.equal(run("quizWinPct(st)"), 75);
  assert.equal(run("quizAvgPoints(st)"), 60);
  assert.equal(run('st.lifeDistribution["0"]'), 1);
});

test("daily persistence restores board on refresh, shows next-quiz countdown & archive completion marks, and archive practice never affects daily stats", () => {
  const { local, run } = quizApp();
  const data = JSON.parse(readFileSync(new URL("../site/data/quiz_questions.json", import.meta.url), "utf8"));
  run(`
    QUIZ.loaded = true;
    QUIZ.questions = ${JSON.stringify(data)};
    QUIZ.today = "2026-11-24";
    const picked = quizSelectDaily(QUIZ.questions, QUIZ.today);
    QUIZ.dailyQuestion = picked.question;
    QUIZ.dailyNumber = picked.dayNumber;
    quizLoadDailyIntoBoard();
  `);

  // Guess all 5 on Day 2 (2026-11-24: PL assists)
  for (const g of ["Giggs", "KDB", "Fabregas", "Rooney", "Lampard"]) {
    run(`quizHandleSubmit(${JSON.stringify(g)})`);
  }
  assert.equal(run("QUIZ.status"), "won");
  assert.equal(run("QUIZ.pointsEarned"), 80);

  // End state includes "Next daily quiz in" countdown
  const wonHtml = run("vQuiz()");
  assert.match(wonHtml, /Next daily quiz in <b class="qz-next-cd">/);

  // Saved under fpl_lab_quiz_day_2026-11-24 and fpl_lab_quiz_stats
  const savedDay = JSON.parse(local.get("fpl_lab_quiz_day_2026-11-24"));
  assert.deepEqual(savedDay.guessedRanks.sort((a, b) => a - b), [1, 2, 3, 4, 5]);
  assert.equal(savedDay.livesRemaining, 3);
  assert.equal(savedDay.status, "won");
  assert.equal(savedDay.pointsEarned, 80);

  const savedStats = JSON.parse(local.get("fpl_lab_quiz_stats"));
  assert.equal(savedStats.played, 1);
  assert.equal(savedStats.won, 1);
  assert.equal(savedStats.currentStreak, 1);
  assert.equal(savedStats.totalPoints, 80);

  // Archive option label shows ✓ and score when a past date was completed
  assert.equal(
    run("quizArchiveOptionLabel(QUIZ.questions[1], 2)"),
    "✓ #2 · 24 Nov 2026 — Premier League (80/80)"
  );
  assert.equal(
    run("quizArchiveOptionLabel(QUIZ.questions[0], 1)"),
    "#1 · 23 Nov 2026 — Premier League"
  );

  // Copy Result format matches spec
  const share = run("quizShareText(QUIZ.current, QUIZ.currentNumber, QUIZ.guessed, QUIZ.lives, QUIZ.pointsEarned, quizLoadStats(), QUIZ.mode)");
  assert.equal(
    share,
    "FPL Lab Daily Quiz (#2 • 24 Nov 2026)\n🟩🟩🟩🟩🟩 (80/80 pts)\n❤️❤️❤️ | 🔥 1-Day Streak"
  );

  // Switch to Past Questions Archive (2026-11-23) and lose -> records checklist mark, never alters daily stats
  run("const past = quizPastQuestions(QUIZ.questions, QUIZ.today); quizStartArchiveQuestion(past[0].q, past[0].dayNumber);");
  assert.equal(run("QUIZ.mode"), "archive");
  assert.equal(run("QUIZ.current.date"), "2026-11-23");
  run('quizHandleSubmit("Wrong 1"); quizHandleSubmit("Wrong 2"); quizHandleSubmit("Wrong 3");');
  assert.equal(run("QUIZ.status"), "lost");
  assert.equal(
    run("quizArchiveOptionLabel(QUIZ.questions[0], 1)"),
    "✗ #1 · 23 Nov 2026 — Premier League (0/80)",
    "archive completion records checklist status"
  );
  assert.deepEqual(JSON.parse(local.get("fpl_lab_quiz_stats")), savedStats, "practice must not alter daily stats");

  // Replaying and winning the archived date upgrades the checklist mark to ✓ (80/80), still without altering daily stats
  run("quizStartArchiveQuestion(QUIZ.questions[0], 1);");
  for (const g of ["Alan Shearer", "Harry Kane", "Wayne Rooney", "Mohamed Salah", "Andy Cole"]) {
    run(`quizHandleSubmit(${JSON.stringify(g)})`);
  }
  assert.equal(run("QUIZ.status"), "won");
  assert.equal(
    run("quizArchiveOptionLabel(QUIZ.questions[0], 1)"),
    "✓ #1 · 23 Nov 2026 — Premier League (80/80)"
  );
  assert.deepEqual(JSON.parse(local.get("fpl_lab_quiz_stats")), savedStats, "practice win must not alter daily stats");

  // Reload daily board -> restores exact won state without double-counting
  run("quizLoadDailyIntoBoard();");
  assert.equal(run("QUIZ.status"), "won");
  assert.equal(run("QUIZ.guessed.size"), 5);
  assert.equal(run("QUIZ.pointsEarned"), 80);
});

test("wrong-guess chips, duplicate-miss protection and Give up button", () => {
  const { run } = quizApp();
  const data = JSON.parse(readFileSync(new URL("../site/data/quiz_questions.json", import.meta.url), "utf8"));
  run(`
    QUIZ.loaded = true;
    QUIZ.questions = ${JSON.stringify(data)};
    QUIZ.dailyQuestion = QUIZ.questions[0];
    quizStartArchiveQuestion(QUIZ.questions[0], 1);
  `);

  run('quizHandleSubmit("Steven Gerrard")');
  assert.equal(run("QUIZ.lives"), 2);
  assert.deepEqual(JSON.parse(JSON.stringify(run("QUIZ.misses"))), ["Steven Gerrard"]);

  // Repeating the same wrong guess must NOT deduct a second life
  run('quizHandleSubmit("  steven gerrard ")');
  assert.equal(run("QUIZ.lives"), 2, "repeating a wrong guess must not deduct another life");
  assert.equal(run("QUIZ.feedback"), "Already tried that!");
  assert.equal(run("QUIZ.misses.length"), 1);

  const midHtml = run("vQuiz()");
  assert.match(midHtml, /class="qz-miss-chip">✗ Steven Gerrard<\/span>/);
  assert.match(midHtml, /id="quizGiveUp"/);

  // Guess 1 correct answer, then Give up -> 10/80 pts, status lost, missed answers revealed
  run('quizHandleSubmit("Shearer")');
  run("quizHandleGiveUp()");
  assert.equal(run("QUIZ.lives"), 0);
  assert.equal(run("QUIZ.status"), "lost");
  assert.equal(run("QUIZ.pointsEarned"), 10);

  const endHtml = run("vQuiz()");
  assert.doesNotMatch(endHtml, /id="quizGiveUp"/);
  assert.match(endHtml, /data-qshare="copy"/);
  assert.match(endHtml, /data-qshare="download"/);
});

test("spoiler-free share card data includes rank outcomes and score without answer names", () => {
  const { run } = quizApp();
  const data = JSON.parse(readFileSync(new URL("../site/data/quiz_questions.json", import.meta.url), "utf8"));
  run(`
    QUIZ.loaded = true;
    QUIZ.questions = ${JSON.stringify(data)};
    quizStartArchiveQuestion(QUIZ.questions[0], 1);
    quizHandleSubmit("Shearer");
    quizHandleGiveUp();
  `);
  const card = JSON.parse(JSON.stringify(run("quizShareCardData()")));
  assert.equal(card.points, 10);
  assert.equal(card.foundCount, 1);
  assert.equal(card.totalCount, 5);
  assert.deepEqual(card.ranks, [
    { rank: 1, found: true },
    { rank: 2, found: false },
    { rank: 3, found: false },
    { rank: 4, found: false },
    { rank: 5, found: false },
  ]);
  assert.equal("name" in card.ranks[0], false);
  assert.equal("display" in card.ranks[0], false);
});

test("spoiler-safe autocomplete pulls from full pool, starts at 3 chars, strips transfer suffixes and skips taken names", () => {
  const { run } = quizApp();
  const data = JSON.parse(readFileSync(new URL("../site/data/quiz_questions.json", import.meta.url), "utf8"));
  run(`
    D = {
      meta: { built: "test-build" },
      players: [{ full: "Bukayo Saka", name: "Saka" }, { full: "Cole Palmer", name: "Palmer" }],
      teams: { 1: { name: "Nottingham Forest" } },
    };
    QUIZ.loaded = true;
    QUIZ.questions = ${JSON.stringify(data)};
    quizStartArchiveQuestion(QUIZ.questions[0], 1);
  `);

  // Under 3 chars -> empty
  assert.deepEqual(JSON.parse(JSON.stringify(run('quizSuggestions("Sa")'))), []);

  // Includes FPL player not in Q1 (spoiler-safe) alongside quiz answers
  const sak = run('quizSuggestions("Sak")');
  assert.ok(sak.includes("Bukayo Saka"), "should include live FPL players in suggestion pool");

  // Strips " to Man City" / " to Chelsea" from Q32 transfer labels
  const enzo = run('quizSuggestions("Enz")');
  assert.ok(enzo.includes("Enzo Fernández"));
  assert.ok(enzo.every(x => !/ to /i.test(x)), "must not spoil transfer club suffixes");

  // Skips names already guessed or missed this round
  run('quizHandleSubmit("Alan Shearer")');
  assert.equal(run('quizSuggestions("Shear").includes("Alan Shearer")'), false);
  run('quizHandleSubmit("Bukayo Saka")');
  assert.equal(run('quizSuggestions("Sak").includes("Bukayo Saka")'), false);
});

test("ambiguous Enzo Fernandez on Q32 warns without deducting a life and resolves with club", () => {
  const { run } = quizApp();
  const data = JSON.parse(readFileSync(new URL("../site/data/quiz_questions.json", import.meta.url), "utf8"));
  run(`
    QUIZ.loaded = true;
    QUIZ.questions = ${JSON.stringify(data)};
    quizStartArchiveQuestion(QUIZ.questions[31], 32);
  `);

  run('quizHandleSubmit("Enzo Fernandez")');
  assert.equal(run("QUIZ.lives"), 3, "ambiguous guess must not deduct a life");
  assert.equal(run("QUIZ.feedback"), "Be more specific!");

  run('quizHandleSubmit("Enzo Fernandez to Man City")');
  assert.equal(run("QUIZ.guessed.has(1)"), true);
  assert.equal(run("QUIZ.lives"), 3);

  // Now only Enzo to Chelsea remains unguessed
  run('quizHandleSubmit("Enzo Fernandez")');
  assert.equal(run("QUIZ.guessed.has(5)"), true);
  assert.equal(run("QUIZ.lives"), 3);

  // Duplicate guess does not deduct a life
  run('quizHandleSubmit("Enzo")');
  assert.equal(run("QUIZ.feedback"), "Already guessed!");
  assert.equal(run("QUIZ.lives"), 3);
});

test("missing or failed quiz data renders an error state with retry button", () => {
  const { run } = quizApp();
  run('QUIZ.error = "Quiz questions file returned 404.";');
  const html = run("vQuiz()");
  assert.match(html, /Football Quiz couldn&#39;t load|Football Quiz couldn't load/);
  assert.match(html, /id="quizRetry"/);
});

test("quiz dates read as day, month, year; anything else is shown as it came", () => {
  const { run } = quizApp();
  assert.equal(run('quizDateText("2026-12-23")'), "23 Dec 2026");
  assert.equal(run('quizDateText("2027-01-04")'), "4 Jan 2027");
  assert.equal(run('quizDateText("2026-13-01")'), "2026-13-01");
  assert.equal(run('quizDateText("soon")'), "soon");
});
