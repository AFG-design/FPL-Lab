// Football Quiz (#quiz): dataset validation, guess matching (normalisation, duplicates,
// ambiguous surnames, wrong guesses), end states (win, loss revealing missed answers) and share summary.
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
    localStorage: { getItem: k => local.get(k) ?? null, setItem: (k, v) => local.set(k, v) },
    document: { querySelectorAll: () => [], querySelector: () => null, addEventListener: () => {}, getElementById: () => null },
    fetch: () => Promise.resolve({ ok: false, status: 500 }),
  });
  for (const f of ["core/state", "components/ui", "views/quiz"]) {
    vm.runInContext(readFileSync(new URL("../site/js/" + f + ".js", import.meta.url), "utf8"), ctx);
  }
  vm.runInContext("render = () => {};", ctx);
  return {
    ctx,
    run: expr => vm.runInContext(expr, ctx),
  };
}

test("site/data/quiz_questions.json contains 5 valid top-5 trivia questions", () => {
  const raw = JSON.parse(readFileSync(new URL("../site/data/quiz_questions.json", import.meta.url), "utf8"));
  assert.ok(Array.isArray(raw));
  assert.equal(raw.length, 5);
  const ids = new Set();
  for (const q of raw) {
    assert.equal(typeof q.id, "string");
    assert.ok(!ids.has(q.id), `duplicate id: ${q.id}`);
    ids.add(q.id);
    assert.equal(typeof q.category, "string");
    assert.equal(typeof q.question, "string");
    assert.ok(Array.isArray(q.answers) && q.answers.length === 5);
    const ranks = q.answers.map(a => a.rank).sort((a, b) => a - b);
    assert.deepEqual(ranks, [1, 2, 3, 4, 5]);
    for (const a of q.answers) {
      assert.equal(typeof a.name, "string");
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
  assert.equal(run('quizNormalize("Barça")'), "barca");
});

test("ambiguous surname warns without deducting a life and resolves once one is guessed", () => {
  const { run } = quizApp();
  run(`
    const q = {
      id: "cole-test",
      category: "Premier League",
      question: "Test ambiguous surnames",
      answers: [
        { rank: 1, name: "Andy Cole", stat: "187 goals", aliases: ["Andy Cole"] },
        { rank: 2, name: "Ashley Cole", stat: "385 apps", aliases: ["Ashley Cole"] },
        { rank: 3, name: "Alan Shearer", stat: "260 goals", aliases: ["Shearer"] },
        { rank: 4, name: "Wayne Rooney", stat: "208 goals", aliases: ["Rooney"] },
        { rank: 5, name: "Harry Kane", stat: "213 goals", aliases: ["Kane"] },
      ],
    };
    QUIZ.loaded = true;
    QUIZ.questions = [q];
    quizStartQuestion(q);
  `);

  run('quizHandleSubmit("Cole")');
  assert.equal(run("QUIZ.lives"), 3, "ambiguous surname must not deduct a life");
  assert.equal(run("QUIZ.feedback"), "Be more specific!");
  assert.equal(run("QUIZ.guessed.size"), 0);

  run('quizHandleSubmit("Andy Cole")');
  assert.equal(run("QUIZ.lives"), 3);
  assert.equal(run("QUIZ.guessed.has(1)"), true);

  // Now only Ashley Cole remains unguessed for "Cole"
  run('quizHandleSubmit("Cole")');
  assert.equal(run("QUIZ.lives"), 3);
  assert.equal(run("QUIZ.guessed.has(2)"), true);

  // Guessing "Cole" again now hits already-guessed without deducting a life
  run('quizHandleSubmit("Cole")');
  assert.equal(run("QUIZ.lives"), 3, "duplicate guess must not deduct a life");
  assert.equal(run("QUIZ.feedback"), "Already guessed!");
});

test("win state, loss state, auto-reveal and emoji share summary", () => {
  const { run } = quizApp();
  const data = JSON.parse(readFileSync(new URL("../site/data/quiz_questions.json", import.meta.url), "utf8"));
  run(`
    QUIZ.loaded = true;
    QUIZ.questions = ${JSON.stringify(data)};
    quizStartQuestion(QUIZ.questions[0]);
  `);

  // Correct diacritic-stripped guess
  run('quizHandleSubmit("Gerd Muller")');
  assert.equal(run("QUIZ.guessed.has(3)"), true);
  assert.equal(run("QUIZ.lives"), 3);

  // Duplicate does not deduct life
  run('quizHandleSubmit("muller")');
  assert.equal(run("QUIZ.lives"), 3);
  assert.equal(run("QUIZ.feedback"), "Already guessed!");

  // 3 wrong guesses trigger loss and reveal unguessed answers
  run('quizHandleSubmit("Not A Player")');
  assert.equal(run("QUIZ.lives"), 2);
  assert.equal(run("QUIZ.shake"), true);
  run('quizHandleSubmit("Another Miss")');
  run('quizHandleSubmit("Third Miss")');
  assert.equal(run("QUIZ.lives"), 0);
  assert.equal(run("QUIZ.status"), "lost");

  const lossHtml = run("vQuiz()");
  assert.match(lossHtml, /id="quiz"/);
  assert.match(lossHtml, /autocomplete="off"/);
  assert.match(lossHtml, /autocorrect="off"/);
  assert.match(lossHtml, /class="qz-slot missed"/);
  assert.match(lossHtml, /Miroslav Klose/);
  assert.match(lossHtml, /id="quizCopy"/);
  assert.match(lossHtml, /id="quizNext"/);

  const share = run("quizShareText(QUIZ.current, QUIZ.guessed, QUIZ.lives)");
  assert.match(share, /🟥🟥🟩🟥🟥 \(1\/5\)/);
  assert.match(share, /0\/3 lives left/);

  // Win state
  run("quizStartQuestion(QUIZ.questions[4])");
  for (const g of ["Brazil", "Germany", "Italy", "Argentina", "France"]) {
    run(`quizHandleSubmit(${JSON.stringify(g)})`);
  }
  assert.equal(run("QUIZ.status"), "won");
  assert.equal(run("QUIZ.lives"), 3);
  const winShare = run("quizShareText(QUIZ.current, QUIZ.guessed, QUIZ.lives)");
  assert.match(winShare, /🟩🟩🟩🟩🟩 \(5\/5\)/);
  assert.match(winShare, /3\/3 lives left/);
});

test("missing or failed quiz data renders an error state with retry button", () => {
  const { run } = quizApp();
  run('QUIZ.error = "Quiz questions file returned 404.";');
  const html = run("vQuiz()");
  assert.match(html, /Football Quiz couldn&#39;t load|Football Quiz couldn't load/);
  assert.match(html, /id="quizRetry"/);
});
