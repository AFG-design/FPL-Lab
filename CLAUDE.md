# Working rules for FPL LAB

This file is the single source of truth for how FPL LAB is built. Any other instructions (claude.ai project,
memory, AGENTS.md, skills) point here; if they disagree, this file wins. When the owner settles a new rule, add it
here in the same PR. Where a rule names a check, the check is what enforces it; keep the two in step.

Static site on GitHub Pages (`site/`). `build.py` rebuilds `site/data.json` hourly,
every 30 minutes in the 6 hours before a deadline and every 10 minutes during matches (Refresh workflow), then
`validate.py` gates the publish. UK spelling, £, metric. Keep the existing design.

## North star
Help the owner and everyone else who uses the app finish as high in overall rank as possible. xP as close to real points
as we can get it is how we get there. Choose and order work by what should gain the most rank (owner, 24 Dec 2026).

## How to work
- The backlog sheet "FPL Lab feature backlog" (Google Drive) says what's next and holds every item's FL ID. Add or
  claim the item's row before starting work, and start the PR title with its FL ID.
- Build on a branch and open a PR for the owner to review. Never merge until the owner says "merge", and don't
  start the next item until the owner says so.
- Only build things that add real value. When asked about a feature, give an honest worth-it verdict first.
- Fill in the PR template (`.github/pull_request_template.md`): what was wrong, what changed, what it's worth, missing
  data, verify. Explain plainly.
- A PR that settles a roadmap decision (what to build or drop, and why) adds a dated line to `docs/roadmap-status.md`.
  Status (what's next, what's done) lives only in the sheet.

## Data and cost
- Free data only, and no Claude API in the app. Nothing that needs a paid plan. A free-tier key is fine if the script
  stops before it spends past the free allowance (as `odds_players.py` stops at 40 credits) and says so when it can't
  run.
- Sources in use (add a new one here in the PR that starts using it): the public FPL API; PitchAPI (free key,
  `PITCHAPI_KEY`, primary shot-level xG, chances created and PPDA collector, `pitchapi.py`); Understat (fallback
  shot/PPDA collector, `understat.py`); football-data.co.uk odds; The Odds API (free key, `ODDS_API_KEY`); ESPN's
  public Premier League API (formations and pitch-slot minutes, `slot_minutes.py`; shirt numbers, `shirt_numbers.py`) and its FA Cup
  and League Cup scoreboards (`cup_blanks.py`); football-data.co.uk results for all four divisions (`cup_blanks.py`); BBC and Guardian RSS
  (`team_news.py`); UEFA and openfootball (European fixtures); vaastav's FPL archive on GitHub (past seasons).
- ESPN's API is public but undocumented, so it can change or go away without notice. `slot_minutes.py` keeps the last
  cached matches, and `cup_blanks.py` the last forecast, if a request fails. `shirt_numbers.py` keeps a club's last numbers.
  It feeds the Team tab, role shifts, style profiles, the Chips page's cup forecast and the captain's shirt on Home, never
  the model or the planner.
- FPL Review is the owner's personal subscription: manual CSV exports for his own use only. Never scrape it, commit
  its data to the repo or publish it on the site.
- `history/` is write-once: never commit it from a local build (the PR rules check flags any change).

## Missing, late or ambiguous data
- Every change states what it does when its input is missing, late (e.g. odds not out, status log not saved before
  the deadline) or ambiguous (e.g. two Understat ids, a flag with no chance), in the code comment and the PR.
- No silent defaults. Either surface the fallback (mark it `assumed`, as `fplmodel.availability_info` does, and show
  it in the UI) or fail loudly (`validate.py` error, or raise in `build.py`).
- New data field or join: add a `validate.py` check where it is cheap (range, sums, one-to-one ids, snapshot used).
  Errors stop the publish; warnings go to the Health page.

## Tabs and planner
- AFG suggestion, Model and Data health can be changed, but their tabs stay where they are.
- One plan: Balanced, maximising value points (projected points minus hits, plus banked free transfers), plus the
  Planner's opt-in "For your rank" choices (safe/gamble captain and gamble move, each with its projected-points cost).
  Play safe and Chase rank were retired on 13 Dec 2026 (FL-307); their settings live only in `strategy_replay.py` so
  replays can still retest them after a big model change.
- Home's team is the owner's real FPL team, lineup and armbands included, until a plan is locked in; suggestions sit beside
  it, never in it (owner, 25 Dec 2026, FL-372). Rivals compares that same team (FL-374). Tested in
  `tests/home-lock.mjs`.
- The planner never takes a hit for points. The only hit is a necessary hit (GLOSSARY): at most one
  (`NECESSARY_HITS`), this gameweek only, when no hit-free plan can field eleven players with a chance of playing,
  and only if it still beats not taking it by the profit rule. It always weighs making no moves (rolling the free
  transfer) and picks it when that's best: no moves for the sake of it, only for a projected net gain. Tested over
  many random squads in `tests/test_planner_rules_properties.py`.
- A change to a planner setting in `optimise.py` must pass the five-seed planner replay
  (`tools/replay_compare.py`; step 5 of `docs/model-changes.md`).

## Model changes (`fplmodel.py`, params, priors, odds)
- Read `docs/model-changes.md` first and follow its steps exactly: it is the only version of the model-change rule.
  Results go in `docs/model-log.md`.
- xP accuracy comes first: the model is judged only on how close its numbers are to real points (squared miss).
  Planner settings are re-set to fit the model, never the model bent to suit the planner. A planner replay that leans
  negative after an accuracy change opens a planner re-set item; it doesn't block the change. Clear harm (the replay's
  whole likely range below zero): the change waits and ships together with its planner re-set. (ADR 0003)

## UI wording
- Text that asserts a fact ("out", "tonight", "starts", "injured") must test the same condition the data uses
  (`status`, `news`, `chance`, the price threshold), not a proxy.
- Every number shown is labelled for what it is (xP for next GW vs over N GWs, start chance vs real starts,
  projected vs actual).
- Look at every changed screen before showing it: rule 6 of Look and feel. The screen checks (`scripts/*_check.py`,
  run by `npm run layout`, `npm run players`, `npm run rivals`, and on every PR with screenshots kept) say in their
  docstrings what they check. `scripts/screenshots.py` is for the README shots.

## Look and feel
The owner's design corrections, 24 Dec 2026 (their words in quotes). They apply to every screen.
1. **Flat colour on cards, pitches and panels, never a blend.** "remove the gradients": flat looks sharper and closer to
   the official FPL app. Hard-edged stripes (`repeating-linear-gradient`) are fine. Checked by stylelint (`npm test`).
2. **Neighbouring cards always have a gap of at least 8px or a dividing line.** "theres no seperation between the
   cards": without one they merge into a block. Separate panels with space and a border, not a colour per panel: "its
   feel like one block", then "i dont luke any of those colurs get rid" (FL-362).
3. **Panels in a row end at the same height, with no blank areas inside.** "I dont want any spaces in the modules on the
   page it doesnt look right".
4. **Each panel shows its answer, one short table and one button; the rest goes behind "Details".** "its looking quite
   information dense there we dont want to overwhelem people".
5. **Shirts and cards grow with the pitch; never enlarge the pitch alone.** "pich looks too big compared to players".
   The pitch takes about 60% of a laptop screen's height, so the whole team fits: "the pitch feels quite huge" (FL-362).
   Size them as a share of the pitch (`--lu-w`, `--kit-w` in `views.css`), not in fixed pixels.
6. **Look at every changed screen at 320, 390, 768, 1280, 1440, 1920 and 2560px, in dark and light, before showing it.**
   "check your own work i cant keep calling it out", "make sure it works at all screen sizes".
7. **No cartoon-style artwork.** "its looks like a cartoon i dont want that": it makes the site look less serious. Shirts are
   our own realistic ones in `site/kits/`, made by `tools/kits/` in this season's colours and patterns, with our own sponsor and
   no club crests, real sponsors or makers' logos (owner, 26 Dec 2026, FL-353). Name and number go on the captain's shirt in
   Home's banner only.
   On the Players tab (Players, Stats, xP table) shirts show on Points leaders only, never in the other tables (owner,
   27 Dec 2026, FL-384). Tested in `tests/players-tab-cohesion.mjs`.
8. **Show every visual change as before and after pictures. Before a redesign, look at the official FPL app and
   competitors:** take ideas, don't copy. "let me see before and after", "we dont need to directly" copy.

## Checks before a PR
- Run the verify skill (`.claude/skills/verify/SKILL.md`; `npm run verify` runs the same steps) and put its PASS/FAIL
  summary in the PR. A PR that only touches Markdown files (`*.md`) and `docs/` skips it and says "docs only, verify
  not run".
- Never skip, retry, sleep or loosen a test to make it pass: find the root cause, or delete the test and say why in
  the PR. A change must not edit the check that judges it unless the PR explains why the check was wrong. The PR rules
  check (`scripts/pr_rules_check.py`) flags both, and `history/` changes, unless the PR has a `## Why the check
  changed` or `## Why history/ changes` section.
- Three strikes: after 3 failed fix rounds on the same failure, stop and escalate to the owner with what you tried
  (open the PR as a draft with the write-up).

## GitHub
- `gh pr create` fails in these sessions (GraphQL blocked). Open PRs with the REST API:
  `gh api repos/AFG-design/fpl-lab/pulls -f title=... -f head=BRANCH -f base=main -f body=...`, starting the body from
  the PR template (the API doesn't apply it).
- Start each item from the remote branch with main merged in (`git checkout -B BRANCH origin/BRANCH && git merge
  origin/main`); after a squash merge the local branch still holds the old commits. Never force-push.
- When the session can push to only one branch, put each item in its own commit, list every FL ID in the PR title,
  and say in the PR body that it bundles items.
