// Football Quiz (#quiz): standalone ranked top-5 trivia game.
// Data comes from static site/data/quiz_questions.json (loaded lazily on first visit to #quiz).
// Missing / late / invalid data: a network error, non-200 status, unreadable JSON or empty question list
// sets QUIZ.error and renders an error card with Try again; nothing is silently invented.

const QUIZ_MAX_LIVES = 3;
const QUIZ_DATA_URL = "data/quiz_questions.json";

const QUIZ = {
  loaded: false,
  loading: false,
  error: null,
  questions: [],
  current: null,
  guessed: new Set(),
  lives: QUIZ_MAX_LIVES,
  status: "playing", // "playing" | "won" | "lost"
  feedback: "",
  feedbackTone: "",
  shake: false,
  copyMsg: "",
  draft: "",
};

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

function quizAnswerMatches(answer, normalizedGuess) {
  if (!normalizedGuess) return false;
  const candidates = [answer.name, ...(answer.aliases || [])]
    .map(quizNormalize)
    .filter(Boolean);
  if (candidates.includes(normalizedGuess)) return true;
  if (!normalizedGuess.includes(" ") && normalizedGuess.length >= 2) {
    const surname = quizSurname(answer.name);
    if (surname && surname === normalizedGuess) return true;
  }
  return false;
}

function quizEvaluateGuess(question, guessedRanks, rawGuess) {
  const q = quizNormalize(rawGuess);
  if (!q) return { kind: "empty" };
  const answers = question?.answers || [];
  const unguessedMatches = answers.filter(a => !guessedRanks.has(a.rank) && quizAnswerMatches(a, q));
  if (unguessedMatches.length > 1) {
    return { kind: "ambiguous", message: "Be more specific!" };
  }
  if (unguessedMatches.length === 1) {
    return { kind: "correct", answer: unguessedMatches[0] };
  }
  const guessedMatches = answers.filter(a => guessedRanks.has(a.rank) && quizAnswerMatches(a, q));
  if (guessedMatches.length > 0) {
    return { kind: "duplicate", message: "Already guessed!" };
  }
  return { kind: "wrong" };
}

function quizSortedAnswers(question) {
  return (question?.answers || []).slice().sort((a, b) => a.rank - b.rank);
}

function quizEmojiGrid(question, guessedRanks) {
  return quizSortedAnswers(question)
    .map(a => (guessedRanks.has(a.rank) ? "🟩" : "🟥"))
    .join("");
}

function quizShareText(question, guessedRanks, lives, maxLives = QUIZ_MAX_LIVES) {
  const total = (question?.answers || []).length;
  const grid = quizEmojiGrid(question, guessedRanks);
  const hearts = "❤️".repeat(Math.max(0, lives)) + "🖤".repeat(Math.max(0, maxLives - lives));
  return [
    `FPL LAB Football Quiz — ${question.category}`,
    question.question,
    `${grid} (${guessedRanks.size}/${total})`,
    `${hearts} ${lives}/${maxLives} lives left`,
  ].join("\n");
}

function quizPickRandom(questions, excludeId = null) {
  if (!questions.length) return null;
  const pool = questions.length > 1 && excludeId
    ? questions.filter(q => q.id !== excludeId)
    : questions;
  return pool[Math.floor(Math.random() * pool.length)];
}

function quizStartQuestion(question) {
  QUIZ.current = question;
  QUIZ.guessed = new Set();
  QUIZ.lives = QUIZ_MAX_LIVES;
  QUIZ.status = "playing";
  QUIZ.feedback = "";
  QUIZ.feedbackTone = "";
  QUIZ.shake = false;
  QUIZ.copyMsg = "";
  QUIZ.draft = "";
}

function quizValidateQuestions(raw) {
  if (!Array.isArray(raw)) return [];
  return raw.filter(q =>
    q && typeof q.id === "string" && typeof q.question === "string" &&
    Array.isArray(q.answers) && q.answers.length === 5 &&
    q.answers.every(a => a && typeof a.rank === "number" && typeof a.name === "string")
  );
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
  if (!QUIZ.current) quizStartQuestion(quizPickRandom(valid));
  if (S.view === "quiz") render();
}

function quizLifeIcon(active) {
  return `<span class="qz-life${active ? "" : " lost"}" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M12 21s-7.2-4.6-9.3-8.7C1 8.9 3.1 5 6.8 5c2 0 3.7 1.1 5.2 2.8C13.5 6.1 15.2 5 17.2 5c3.7 0 5.8 3.9 4.1 7.3C19.2 16.4 12 21 12 21z"/></svg></span>`;
}

function vQuiz() {
  if (!QUIZ.loaded && !QUIZ.loading && !QUIZ.error) {
    quizLoadData();
  }
  if (QUIZ.error) {
    return `<div id="quiz">${stateView({
      kind: "error",
      title: "Football Quiz couldn't load",
      body: esc(QUIZ.error),
      action: '<button class="btn primary" type="button" id="quizRetry">Try again</button>',
    })}</div>`;
  }
  if (!QUIZ.loaded || !QUIZ.current) {
    return `<div id="quiz"><div class="panel"><p class="note" role="status">Loading quiz questions…</p></div></div>`;
  }

  const q = QUIZ.current;
  const answers = quizSortedAnswers(q);
  const finished = QUIZ.status !== "playing";

  const livesHtml = `<div class="qz-lives" role="img" aria-label="${QUIZ.lives} of ${QUIZ_MAX_LIVES} lives remaining">
    <span class="qz-lives-lbl">Lives</span>
    ${Array.from({ length: QUIZ_MAX_LIVES }, (_, i) => quizLifeIcon(i < QUIZ.lives)).join("")}
  </div>`;

  const slotsHtml = answers.map(a => {
    const isGuessed = QUIZ.guessed.has(a.rank);
    const isMissed = !isGuessed && QUIZ.status === "lost";
    const cls = isGuessed ? " guessed" : isMissed ? " missed" : "";
    const content = isGuessed || isMissed
      ? `<span class="qz-name">${esc(a.name)}${isMissed ? '<span class="qz-missed-tag">Missed</span>' : ""}</span><span class="qz-stat">${esc(a.stat || "")}</span>`
      : `<span class="qz-hidden">Hidden answer #${a.rank}</span>`;
    return `<li class="qz-slot${cls}">
      <span class="qz-rank" aria-label="Rank ${a.rank}">${a.rank}</span>
      <div class="qz-body">${content}</div>
    </li>`;
  }).join("");

  const endHtml = finished ? `<div class="qz-end ${QUIZ.status === "won" ? "win" : "loss"}" role="status">
    <p class="qz-end-title">${QUIZ.status === "won"
      ? `Clean sweep! 5/5 with ${QUIZ.lives} ${QUIZ.lives === 1 ? "life" : "lives"} left`
      : `Full time — ${QUIZ.guessed.size}/5 guessed`}</p>
    <div class="qz-end-grid" aria-label="Result grid ${quizEmojiGrid(q, QUIZ.guessed)}">${quizEmojiGrid(q, QUIZ.guessed)}</div>
    <div class="qz-actions">
      <button class="btn primary" type="button" id="quizCopy">Copy Result</button>
      <button class="btn" type="button" id="quizNext">Next Random Question</button>
      <span class="qz-copy-msg" aria-live="polite">${esc(QUIZ.copyMsg)}</span>
    </div>
  </div>` : "";

  return `<div id="quiz">
    <div class="panel">
      <div class="qz-head">
        <div>
          <span class="qz-cat">${esc(q.category)}</span>
          <h2 class="qz-title">${esc(q.question)}</h2>
        </div>
        ${livesHtml}
      </div>
    </div>

    <div class="panel">
      <ol class="qz-board" aria-label="Ranked answers 1 to 5">${slotsHtml}</ol>
    </div>

    <div class="panel">
      <form class="qz-form" id="quizForm" novalidate>
        <input
          id="quizInput"
          class="qz-input${QUIZ.shake ? " shake" : ""}"
          type="text"
          autocomplete="off"
          autocorrect="off"
          autocapitalize="off"
          spellcheck="false"
          aria-label="Enter a guess"
          placeholder="${finished ? "Round finished" : "Type a name and press Enter…"}"
          value="${esc(QUIZ.draft)}"
          ${finished ? "disabled" : ""}
        >
        <button class="btn primary qz-submit" type="submit" ${finished ? "disabled" : ""}>Submit</button>
      </form>
      <p class="qz-feedback${QUIZ.feedbackTone ? " " + QUIZ.feedbackTone : ""}" id="quizFeedback" aria-live="polite">${esc(QUIZ.feedback)}</p>
      ${endHtml}
    </div>
  </div>`;
}

function quizHandleSubmit(rawGuess) {
  if (QUIZ.status !== "playing" || !QUIZ.current) return;
  const res = quizEvaluateGuess(QUIZ.current, QUIZ.guessed, rawGuess);
  QUIZ.shake = false;
  if (res.kind === "empty") {
    QUIZ.feedback = "Type an answer first.";
    QUIZ.feedbackTone = "warn";
    return;
  }
  if (res.kind === "correct") {
    QUIZ.guessed.add(res.answer.rank);
    QUIZ.draft = "";
    QUIZ.feedback = `Rank #${res.answer.rank} — ${res.answer.name}!`;
    QUIZ.feedbackTone = "good";
    if (QUIZ.guessed.size === QUIZ.current.answers.length) {
      QUIZ.status = "won";
    }
    return;
  }
  if (res.kind === "duplicate") {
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
  // wrong guess: deduct 1 life and trigger shake
  QUIZ.lives = Math.max(0, QUIZ.lives - 1);
  QUIZ.draft = "";
  QUIZ.shake = true;
  if (QUIZ.lives === 0) {
    QUIZ.status = "lost";
    QUIZ.feedback = "Out of lives! Remaining answers revealed above.";
    QUIZ.feedbackTone = "bad";
  } else {
    QUIZ.feedback = `Not in the top 5 — ${QUIZ.lives} ${QUIZ.lives === 1 ? "life" : "lives"} left.`;
    QUIZ.feedbackTone = "bad";
  }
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
  const form = $("#quizForm");
  const inp = $("#quizInput");
  if (inp) {
    inp.oninput = () => { QUIZ.draft = inp.value; };
    if (QUIZ.shake) {
      inp.addEventListener("animationend", () => inp.classList.remove("shake"), { once: true });
      QUIZ.shake = false;
    }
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
        $("#quizNext")?.focus();
      }
    };
  }
  const copyBtn = $("#quizCopy");
  if (copyBtn && QUIZ.current) {
    copyBtn.onclick = async () => {
      const text = quizShareText(QUIZ.current, QUIZ.guessed, QUIZ.lives);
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
  const nextBtn = $("#quizNext");
  if (nextBtn) {
    nextBtn.onclick = () => {
      quizStartQuestion(quizPickRandom(QUIZ.questions, QUIZ.current?.id));
      render();
      $("#quizInput")?.focus();
    };
  }
}
