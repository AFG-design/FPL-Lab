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

## Data and cost
- No paid data sources or APIs, and no Claude API in the app. Free sources only (public FPL API, Understat,
  football-data.co.uk odds, ESPN's public Premier League API for formations and pitch-slot minutes in
  `slot_minutes.py`).
- ESPN's API is public but undocumented, so it can change or go away without notice. `slot_minutes.py` keeps
  the last cached matches if a request fails. It feeds the Team tab, role shifts and style profiles, never the
  model or the planner.
- FPL Review is the owner's personal subscription: manual CSV exports for his own use only. Never scrape it,
  commit its data to the repo or publish it on the site.

## Tabs and planner
- AFG suggestion, Model and Data health can be changed, but their tabs stay where they are.
- Planner strategies: Balanced and Play safe never take a hit; only Chase rank may consider a −4. Every
  strategy must always weigh making no moves (rolling the free transfer) and pick it when it's the best option
  that gameweek. No moves for the sake of it, only for a projected net gain.
- Chase rank may give up at most 2 projected points (`CHASE_BUDGET = 2.0` in `optimise.py`) against Balanced's plan
  for the same move option, to back differentials and likely hauls. Points here are value points over the whole plan:
  projected points minus hits, plus banked free transfers. Play safe gives up none (`SAFE_BUDGET = 0.0`).
  `validate.py` checks the limit; change the number in `optimise.py` and here together.

## Missing, late or ambiguous data
- Every change states what it does when its input is missing, late (e.g. odds not out, status log not saved
  before the deadline) or ambiguous (e.g. two Understat ids, a flag with no chance). Say it in the code comment
  and the PR.
- No silent defaults. Either surface the fallback (mark it `assumed`, as `fplmodel.availability_info` does, and
  show it in the UI) or fail loudly (`validate.py` error, or raise in `build.py`).

## Checks
- New data field or join: add a `validate.py` check where it is cheap (range, sums, one-to-one ids, snapshot used).
  Errors stop the publish; warnings go to the Health page.
- Run `python3 validate.py site/data.json` after a local build, `npm test` for site JS/CSS, and `ruff check .` for Python
  (pyflakes rules only; config in `pyproject.toml`).

## Model changes (`fplmodel.py`, params, priors, odds)
This is the only version of the model-change rule (AGENTS.md points here). Model results are logged in
`docs/model-log.md`. Before proposing a model test, search its "Tested, not adopted" index and the log for every
parameter or part the test touches, and quote the earlier result in the proposal. Every model change needs both kinds
of evidence below in its PR.

**1. Backtest.** Run the backtest before and after, both without and with the status log, and compare segments:

```
python3 scripts/fetch_raw.py                             # saves raw/ (build.py doesn't)
python3 backtest.py raw --json base.json                 # on main (no status log: original behaviour)
python3 backtest.py raw --status-log --json base_sl.json # as the live build runs
# ...same on the branch -> new.json, new_sl.json
python3 backtest.py --compare base.json new.json
python3 backtest.py --compare base_sl.json new_sl.json
python3 backtest.py --bucketed --json past_base.json     # 2024/25 and 2025/26; same on the branch -> past_new.json
python3 backtest.py --compare past_base.json past_new.json
```

Also judge a change on the part it targets, not only on total points: the backtest prints minutes accuracy (start and
60+ chance, expected minutes) and each scoring part on its own (raw, before the final calibration, which can hide a
part that is badly off). `bench.py` prints 5-GW totals (what the planner uses) next to the 1-GW scores; quote both.
A change that helps its own part but not the total is still worth recording in the model log.
Keep a change only if it also holds up on past seasons, not just the current one.

`--compare` flags any segment (position, price band, flagged/unflagged, top 30, xP band, GW; on past seasons also
position × xP band) with n ≥ 30 where MAE worsens by more than 0.05 or bias moves by more than 0.2. Segments the
projection picks (top 30, xP bands) are scored on the base run's players in both runs. A change that improves the headline but trips a
segment must be called out in the PR, with the numbers. Put the before/after table in the PR.

**2. Bench.** Run `bench.py` on all three seasons (this season, 2025/26 and 2024/25) and put in the PR description the
paired bootstrap 95% confidence intervals for the difference against main, plus the 5-GW and 1-GW totals for each
season, the pooled 5-GW picks interval, and (for a targeted change) the pooled interval of the part it targets.

**Decision.** "CI" is the paired bootstrap 95% interval from `bench.py` against main, on the deciding metric below;
"segment worse" means `--compare` flagged a segment. Every model PR must say which row it falls into.

- **Deciding metric: 5-GW picks** (what the planner optimises), one paired-bootstrap 95% interval pooled over 2024/25
  and 2025/26 (`bench.py`'s "pooled" line: gameweeks resampled within each season, then pooled). "CI above zero" means
  that pooled interval is above zero. This season is reported but doesn't decide until about GW20.
- **Targeted change:** a change aimed at one scoring part (clean sheets, start chance, goals, assists, bonus, defensive
  contributions, saves) may instead be decided on that part's own score (`bench.py`'s pooled "part scores", raw,
  before calibration; lower loss is better). It qualifies when the part's pooled interval is clear of zero in the right
  direction AND the pooled 5-GW picks interval is not wholly below zero. That is Adopt as Marginal, re-checked at season
  end. Retuning a weight with no named part is a tweak and still needs the deciding metric.
- **Packages:** settings may be tested together only if the PR names the package and the reason they are linked before
  any runs.
- **Guard rails:** at most 3 variants per item, listed in the PR before running, all reported (not just the best). Every
  Adopt as Marginal is re-checked at season end and reverted if its gain has gone. The `--compare` segment checks and
  the no-harm rule are unchanged.
- **No harm:** if any other bench metric (1-GW picks, top-5, captain, correlation) has its CI entirely below zero in
  any season, treat it as a segment that tripped `--compare`.
- **Fixes a known error vs only a tweak:** a change fixes a known error when what was wrong can be stated without the
  backtest score (a rule or fact it broke: a hindsight leak, a double count, a formula that disagrees with FPL's
  scoring rules, a crash, wrong data) and it was recorded in `docs/model-log.md`, an audit or a reproduced bug before
  the fix was written. Otherwise it is a tweak: the only evidence against the old version is that something else
  scores better. Retuning a weight, decay or threshold is a tweak unless the old value broke a rule.

| Result | Decision |
|---|---|
| CI above zero and no segment worse | Adopt. |
| CI includes zero, the change fixes a known error, and no segment worse | Adopt as Marginal: log it in `docs/model-log.md`, re-check at season end and revert if its gain has gone. |
| Targeted change: the targeted part's pooled interval is clear of zero in the right direction, the pooled 5-GW picks interval is not wholly below zero, and no segment worse | Adopt as Marginal: log it in `docs/model-log.md`, re-check at season end and revert if its gain has gone. |
| CI includes zero and the change is only a tweak (and doesn't qualify as a targeted change) | Don't adopt. Log the result in `docs/model-log.md`. |
| Any segment trips `--compare` | Don't adopt until it is fixed or explained. |

## UI wording
- Text that asserts a fact ("out", "tonight", "starts", "injured") must test the same condition the data uses
  (`status`, `news`, `chance`, the price threshold), not a proxy.
- Every number shown is labelled for what it is (xP for next GW vs over N GWs, start chance vs real starts,
  projected vs actual).

## Testing
- Check the page at ~390px and ~1280px wide, in both dark and light mode. `npm run layout` (scripts/layout_check.py) opens every screen at
  390px, 1280px and 1440px (widescreen) and fails on JS errors, error cards, sideways page scroll or missing site files; the Check site
  workflow runs it on every PR and keeps the screenshots as an artifact. `npm run players` (scripts/players_check.py)
  checks the Players table's fixed name column and header at ten widths from 320 to 1920px. `npm run rivals`
  (scripts/rivals_check.py) opens Rivals in each matchday state (final, live, pre-match, failed refresh, wrong-GW live
  data, long names) at seven widths from 320 to 1920px in both themes, and checks league and pinned-rival memory. `scripts/screenshots.py` is for the
  README shots.

## Verification
- Run the verify skill (`.claude/skills/verify/SKILL.md`) before every PR, and put its PASS/FAIL summary in the PR.
- Flaky tests: never skip, retry, sleep or loosen a test to make it pass. Find the root cause, or delete the test and
  record why in the PR.
- Three strikes: after 3 failed fix rounds on the same failure, stop and escalate to the owner with what you tried
  (open the PR as a draft with the write-up).
- A change must not edit the check that judges it (tests, `validate.py`, `.github/workflows/check.yml`) unless the PR
  explains why the check was wrong.

## GitHub
- `gh pr create` fails in these sessions (GraphQL blocked). Open PRs with the REST API:
  `gh api repos/AFG-design/fpl-lab/pulls -f title=... -f head=BRANCH -f base=main -f body=...`
- Never merge without the owner's say-so.
- When the session can push to only one branch, put each item in its own commit, list every FL ID in the PR title,
  and say in the PR body that it bundles items.
