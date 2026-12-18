# Working rules for FPL LAB

This file is the single source of truth for how FPL LAB is built. Any other instructions (claude.ai project,
memory) point here; if they disagree, this file wins. When the owner settles a new rule, add it here in the
same PR.

Static site on GitHub Pages (`site/`); `build.py` rebuilds `site/data.json` hourly, every 30 minutes in the 6 hours before a deadline and every 10 minutes
during matches (Refresh workflow),
then `validate.py` gates the publish. UK spelling, £, metric. Keep the existing design.

## How to work
- The backlog sheet "FPL Lab feature backlog" (Google Drive; Board and Cycles tabs) says what's next and holds every
  item's FL ID. Add or claim the item's row before starting work, and start the PR title with its FL ID.
- Build on a branch and open a PR for the owner to review. Never merge until the owner says "merge", and don't
  start the next item until the owner says so.
- Only build things that add real value. When asked about a feature, give an honest worth-it verdict first.
- Explain changes plainly in the PR: what was wrong, what changed, what it's worth.
- A PR that settles a roadmap decision (what to build or drop, and why) adds a dated line to `docs/roadmap-status.md`.
  Status (what's next, what's done) lives only in the sheet.

## Data and cost
- Free data only, and no Claude API in the app. Nothing that needs a paid plan. A free-tier key is fine if the script
  stops before it spends past the free allowance (as `odds_players.py` stops at 40 credits) and says so when it can't
  run. Sources in use: the public FPL API; Understat; football-data.co.uk odds; The Odds API (free key,
  `ODDS_API_KEY`); ESPN's public Premier League API (formations and pitch-slot minutes, `slot_minutes.py`); BBC and
  Guardian RSS (`team_news.py`); UEFA and openfootball (European fixtures); vaastav's FPL archive on GitHub (past
  seasons). Add a new source to this list in the PR that starts using it.
- ESPN's API is public but undocumented, so it can change or go away without notice. `slot_minutes.py` keeps
  the last cached matches if a request fails. It feeds the Team tab, role shifts and style profiles, never the
  model or the planner.
- FPL Review is the owner's personal subscription: manual CSV exports for his own use only. Never scrape it,
  commit its data to the repo or publish it on the site.

## Tabs and planner
- AFG suggestion, Model and Data health can be changed, but their tabs stay where they are.
- Planner rules: one plan (Balanced, maximising value points: projected points minus hits, plus banked free transfers),
  plus the Planner's opt-in "For your rank" choices (safe/gamble captain and gamble move, each with its projected-points
  cost). Play safe and Chase rank were retired on 13 Dec 2026 (FL-307); their settings live only in `strategy_replay.py`
  so replays can still retest them after a big model change.
- Hits and rolling: the planner never takes a hit for points. The only hit is a necessary hit (GLOSSARY): at most one
  (`NECESSARY_HITS`), this gameweek only, when no hit-free plan can field eleven players with a chance of playing, and
  only if it still beats not taking it by the profit rule. The planner must always weigh making no moves (rolling the
  free transfer) and pick it when it's the best option that gameweek. No moves for the sake of it, only for a projected
  net gain.
- A change to a planner setting in `optimise.py` must pass the five-seed planner replay (`tools/replay_compare.py`;
  the rule is step 5 of `docs/model-changes.md`).

## Missing, late or ambiguous data
- Every change states what it does when its input is missing, late (e.g. odds not out, status log not saved
  before the deadline) or ambiguous (e.g. two Understat ids, a flag with no chance). Say it in the code comment
  and the PR.
- No silent defaults. Either surface the fallback (mark it `assumed`, as `fplmodel.availability_info` does, and
  show it in the UI) or fail loudly (`validate.py` error, or raise in `build.py`).

## Checks
- New data field or join: add a `validate.py` check where it is cheap (range, sums, one-to-one ids, snapshot used).
  Errors stop the publish; warnings go to the Health page.
- `npm run verify` runs `validate.py`, `npm test` (site JS/CSS), `ruff check .` (pyflakes rules only; config in
  `pyproject.toml`) and the Python unit tests in one go; each can also be run on its own.

## Model changes (`fplmodel.py`, params, priors, odds)
- Changing any of these? Read `docs/model-changes.md` first and follow its steps exactly: it is the only version of the
  model-change rule (what to run, the decision table, the PR table). Results go in `docs/model-log.md`.
- xP accuracy comes first: the model is judged only on how close its numbers are to real points (squared miss).
  Planner settings are re-set to fit the model, never the model bent to suit the planner. A planner replay that leans
  negative after an accuracy change opens a planner re-set item; it doesn't block the change. Clear harm (the replay's
  whole likely range below zero): the change waits and ships together with its planner re-set. (ADR 0003)

## UI wording
- Text that asserts a fact ("out", "tonight", "starts", "injured") must test the same condition the data uses
  (`status`, `news`, `chance`, the price threshold), not a proxy.
- Every number shown is labelled for what it is (xP for next GW vs over N GWs, start chance vs real starts,
  projected vs actual).

## Testing
- Check the page at ~390px and ~1280px wide, in both dark and light mode.
- Screen checks: `npm run layout` (every screen), `npm run players` (Players table), `npm run rivals` (Rivals in every
  matchday state). The Check site workflow runs them on every PR and keeps the screenshots. What each one checks is in
  its script's docstring (`scripts/*_check.py`). `scripts/screenshots.py` is for the README shots.

## Verification
- Run the verify skill (`.claude/skills/verify/SKILL.md`) before every PR, and put its PASS/FAIL summary in the PR. A
  PR that only touches Markdown files (`*.md`) and `docs/` skips it and says "docs only, verify not run"; any other
  file means it runs.
- Flaky tests: never skip, retry, sleep or loosen a test to make it pass. Find the root cause, or delete the test and
  record why in the PR.
- Three strikes: after 3 failed fix rounds on the same failure, stop and escalate to the owner with what you tried
  (open the PR as a draft with the write-up).
- A change must not edit the check that judges it (tests, `validate.py`, `.github/workflows/check.yml`) unless the PR
  explains why the check was wrong.
- The PR rules workflow (`scripts/pr_rules_check.py`) enforces three of these on every PR: no `history/` edits, no
  skipped, slept or retried tests, and no removed checks, unless the description has a `## Why history/ changes` or
  `## Why the check changed` section saying why.

## GitHub
- `gh pr create` fails in these sessions (GraphQL blocked). Open PRs with the REST API:
  `gh api repos/AFG-design/fpl-lab/pulls -f title=... -f head=BRANCH -f base=main -f body=...`
  The API doesn't apply `.github/pull_request_template.md`, so start the body from it.
- Never merge without the owner's say-so.
- When the session can push to only one branch, put each item in its own commit, list every FL ID in the PR title,
  and say in the PR body that it bundles items.
- Start each item from the remote branch with main merged in (`git checkout -B BRANCH origin/BRANCH && git merge
  origin/main`); after a squash merge the local branch still holds the old commits. Never force-push.
