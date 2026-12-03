# How FPL Lab's planner compares with open-source FPL solvers

**Date:** 3 Dec 2026. Research only: no code changed. FPL Lab files are cited as `file:line` at commit `1d2d241`.

**Question:** how do the leading open-source FPL multi-gameweek solvers handle (1) horizon and decay, (2) robustness
re-solves, (3) price changes and (4) chip placement, and how does FPL Lab's planner compare?

**Solvers read (primary sources only):**
- **open-fpl-solver** (OFS): now at `solioanalytics/open-fpl-solver`, branch `main`, latest commit `ec65f5e`
  (15 Sep 2026, "Fix boolean command-line option parsing (#65)"). `github.com/sertalpbilal/open-fpl-solver` returns
  404. `raw.githubusercontent.com/sertalpbilal/FPL-Optimization-Tools/main/...` serves files byte-identical to the
  solioanalytics repo (README, `data/comprehensive_settings.json`, `dev/solver.py`, `run/sensitivity.py` all compared
  with `cmp`), and both READMEs carry the title "FPL Optimization Tools". So they are one codebase today, which fits
  a repository rename or transfer, but I could not see a redirect notice (see "Unverified").
- **AIrsenal** (`alan-turing-institute/AIrsenal`, branch `main`, latest commit `33319d5`, 3 Dec 2026): a second
  open-source multi-gameweek optimiser whose code I read.

## Short answer

| Topic | Leading solvers | FPL Lab | Gap |
|---|---|---|---|
| 1. Horizon and decay | OFS default `horizon: 8` and `decay_base: 0.9`, so GW *w* is weighted 0.9^w. AIrsenal plans `--n-gameweeks 3` by default with a 14/15 per-week discount. | 5-GW plan (`PLAN_GWS = 5`) with `DECAY = 0.9`. Decay was replayed twice in Oct 2026 and kept. | Same decay as OFS, with 3 fewer weeks. Plan length has never been replayed. |
| 2. Robustness | OFS: `randomized` adds noise to xP, scaled by minutes uncertainty. `simulations.py` re-solves many times. `sensitivity.py` ranks moves by how often they appear ("PSB", % of plans). It is a manual decision aid, not part of the solve. | No projection noise and no re-solve. Each plan is one deterministic solve. `MIN_PROFIT` and `HIT_GAIN` act as fixed margins. FL-217 fixture scenarios cover fixture uncertainty only, and inside a single solve. | No "does this move keep winning?" check. |
| 3. Price changes | OFS: no forecast of price moves. Prices are held flat over the horizon. A manual `price_changes` list shifts current prices. Selling price is used for owned players. Money in the bank is valued (`itb_value: 0.08` per £1.0m). AIrsenal prices every move at the root gameweek. | Same flat-price model. FPL selling price is used for owned players. `price_change_projections` is shown in the UI only and never reaches the solver. Bank has no value in the objective. | Neither solver forecasts price changes, so the gap is small. FPL Lab's only missing piece is a bank value. |
| 4. Chip placement | OFS: each chip is a binary variable in the MILP. The solver chooses the week within `chip_limits` and `allowed_chip_gws`, or the user pins it with `use_*`. `run_parallel.py` can also iterate over pinned combinations. AIrsenal: per chip, `-1` (never), `0` (search every week) or a GW number (pinned). | The live plans place no chips at all. The browser Re-plan solves around chips the user pins. The Chips page ranks BB/TC weeks with a heuristic based on the current squad. The chip searches (`--chips solver`, `--chip-plan`) exist only in the replay. | OFS and AIrsenal can search the chip week. FPL Lab can only pin it. |

My working guesses are **confirmed**, with one refinement on chips. Chips are pinned in the live product, but the
replay has heuristic and assignment-based chip search that has never been promoted (details in section 4).

---

## 1. Planning horizon and decay

### open-fpl-solver
- Defaults: `"horizon": 8` and `"decay_base": 0.9` in `data/comprehensive_settings.json` lines 2–3, repeated in
  `data/user_settings.json` lines 5 and 7.
  ([settings](https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/data/comprehensive_settings.json),
  [user settings](https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/data/user_settings.json))
- The docs describe `decay_base` as the "value assigned to decay rate of expected points (discounts future GWs)",
  with the example "0.9 (10% discount per GW)". The example for `horizon` is "plan 4 gameweeks ahead". Source:
  `data/README.md` lines 16–21
  ([docs](https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/data/README.md)).
- Code: `objective_expr = sum_(gw_total[w] * pow(decay_base, w - next_gw) for w in gws)`. With
  `objective == "regular"`, the solve is undiscounted. If no setting is given, the code falls back to
  `horizon` 3 and `decay_base` 0.84. Source: `dev/solver.py` lines 300–302 and 819–822
  ([solver](https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/dev/solver.py)).
- Extras: `report_decay_base: [0.85, 1.0, 1.017]` reports the plan's value under other decays (settings lines 93–97;
  solver lines 825–826). `no_transfer_last_gws: 2` bans transfers in the last 2 horizon weeks, a guard against
  end-of-horizon effects (settings line 22; solver lines 598–601).

### AIrsenal
- `DEFAULT_DISCOUNT = 14 / 15  # weight applied per gameweek into the future`. The weight is
  `discount ** (gameweek - root_gameweek)`. Source: `src/airsenal/optimization/squad_score.py` lines 7 and 20–29
  ([file](https://raw.githubusercontent.com/alan-turing-institute/AIrsenal/main/src/airsenal/optimization/squad_score.py)).
- Horizon: the README runs `airsenal optimize transfers --n-gameweeks 3` and says "Predicting the next 3 gameweeks of
  fixtures is the default" (README lines 206–216,
  [README](https://raw.githubusercontent.com/alan-turing-institute/AIrsenal/main/README.md)).

### FPL Lab
- `DECAY = 0.9` (`optimise.py:45`) is applied as `d = decay ** w` per plan week (`optimise.py:301`). Hits are
  discounted the same way (`optimise.py:340`). The reported `VALUE` is undecayed (`optimise.py:352-358`).
- `HORIZON = 6` sets how many weeks are projected (`build.py:32`, used at `build.py:230`). `PLAN_GWS = 5` sets the
  plan length (`build.py:33`, `gws = proj_gws[:PLAN_GWS]` at `build.py:534`). The replay uses its own `H = 5`
  (`strategy_replay.py:68`, used at `strategy_replay.py:465`).
- Decay is already tested. On 29 Oct, decay 0.75–1.0 was replayed over 4 starting squads × 2 seasons. The spread was
  "within noise". 0.75 had the best mean, but the result was "keep 0.9 (Coin flip)" (`docs/model-log.md:2239-2245`).
  On 31 Oct, an 840-solve re-test gave 0.8 at −13.1 pts/season [−53.6, +22.1] and 0.75 at −39.6 [−95.8, +19.9]:
  "Keep 0.9" (`docs/model-log.md:2203-2204`).

**Gap:** the decay matches OFS exactly. Plan length is 5 against OFS's 8 (AIrsenal uses 3). I found no replay of plan
length in `docs/model-log.md`. FPL Lab has no `no_transfer_last_gws` equivalent: banked FTs are valued with
`FT_SCALE` (`optimise.py:83`, `optimise.py:342-350`), and OFS uses a falling `ft_value_list` for the same purpose.

---

## 2. Robustness and sensitivity analysis

### open-fpl-solver
- Settings: `"randomized": false`, `"randomization_seed": null`, `"randomization_strength": 1.0` (settings lines
  26–28). The docs say "if `true`, add random noise to expected values for varied solutions" (`data/README.md`
  lines 131–137).
- Noise model (`dev/solver.py` lines 207–212): `noise = Pts * (92 - xMins) / 134 * N(0,1)`, then multiplied by
  `randomization_strength`. A player sure of 90 minutes gets almost no noise; a rotation risk gets more.
- Re-solving: `run/simulations.py` runs N solves with `"randomized": True` and a fresh noise draw each time (lines 59
  and 68, in parallel with `ProcessPoolExecutor`). It can also sample fixture "binary files" by weight (lines 41–62;
  `data/binary_fixtures.md`, for example 60/30/10% of runs on three fixture versions)
  ([simulations](https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/run/simulations.py),
  [binary fixtures](https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/data/binary_fixtures.md)).
- Reading the results: `run/sensitivity.py` counts how often each buy, sell or move appears across all saved plans,
  shown as a percentage ("PSB") per gameweek (lines 82–112, 177–200). It weights alternative solutions with
  `ITER_SCORING = {0: 10, 1: 9, 2: 8}` (line 9). For wildcards it lists each player's PSB and lineup share (lines
  279–300) ([sensitivity](https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/run/sensitivity.py)).
  The user reads the table and decides. Nothing feeds back into the solve.
- Related: `num_iterations` with `iteration_criteria` (e.g. `"this_gw_transfer_in_out"`) generates the next-best
  *different* plans by adding cuts (settings lines 89–92; solver lines 1075–1120).

### AIrsenal
I did not find a projection-noise re-solve in the files I read (`optimization/moves.py`, `plan.py`,
`run_transfers.py`, `squad_score.py`). It is listed under "Unverified" because I did not read the whole package.

### FPL Lab
- Confirmed: `optimise.py` has no noise, random draw or re-solve. A search for
  `random|seed|perturb|noise|robust` finds only comments. `solve()` is one deterministic MILP
  (`optimise.py:134-138`).
- Fixture uncertainty (FL-217): `scenarios` is a list of weighted fixture versions. Squad, transfers and bank are
  shared across scenarios, while each scenario picks its own XI and captain, and the objective is
  probability-weighted (`optimise.py:167-170`, `optimise.py:354-358`; `scenarios.py:1-5`). This is a different method
  from OFS's binaries: OFS samples one fixture version per separate solve and counts results afterwards, while FPL
  Lab solves all versions jointly in one model. FL-217 is the stronger method for fixture uncertainty, but it does not
  address projection error.
- Hysteresis stands in for robustness. A move must beat rolling by `MIN_PROFIT = 1.1` (`optimise.py:487`), and a hit
  must beat the hit-free plan by `HIT_GAIN = 2.75` per hit (`optimise.py:488`). These are fixed margins, not
  sensitivity measures.
- The replay's `--seed` does not add projection noise either. Seed 0 is the best start squad; seed N "ban[s] 4 random
  players of it first" (`strategy_replay.py:1239`). The five seeds vary the starting squad.

**Gap:** FPL Lab never asks "how often does this week-1 move win when xP is perturbed?". OFS offers this as a manual
tool. I found no primary source showing that it raises points.

---

## 3. Price-change modelling

### open-fpl-solver
- `"price_changes": []` (settings line 36). The docs say: "list of `[player_ID, price_change]` pairs to simulate price
  changes (in £0.1m increments)" (`data/README.md` lines 126–127). The code adds the change to `now_cost` once,
  before the solve (`dev/solver.py` lines 111–115). It is a manual what-if, not a forecast.
- Prices are flat over the horizon: `buy_price = now_cost / 10` and one `sell_price` per owned player (solver lines
  216–225). A player whose selling price differs from his buy price goes into `price_modified_players`. His first
  sale uses `sell_price` and any later sale uses `buy_price` (the "multiple-sell fix", solver lines 401–410 and
  544–548).
- Bank and team value: `"itb_value": 0.08` adds 0.08 points per £1.0m in the bank to each week's objective (settings
  line 19; solver lines 815–816). `itb_loss_per_transfer` (default 0) charges future transfers some bank (solver line
  469). `transfer_itb_buffer` keeps a minimum in the bank when transferring (`data/README.md` lines 110–111).

### AIrsenal
- `run_transfers.py` lines 70–79: "Every price is read as at the plan's root gameweek". Sales use
  `squad.get_sell_price_for_player(...)` at that gameweek, so prices are flat over the plan
  ([file](https://raw.githubusercontent.com/alan-turing-institute/AIrsenal/main/src/airsenal/optimization/run_transfers.py)).
  The README does not mention price changes.

### FPL Lab
- Selling price uses FPL's half-profit rule (`build.py:278-280`), passed as `sell` (`build.py:529`). The solver sells
  at `sp` and buys at `buy` (`optimise.py:206-207`), and the bank flow is `bk[w] == prev_bank + Σ(sp·out − buy·in)`
  (`optimise.py:279-280`). This is the same flat-price model as OFS. Unlike OFS, there is no multiple-sell fix for a
  squad player sold, re-bought and sold again inside the plan (rare).
- `price_change_projections` is read into `players[*].price_proj` (`build.py:507`) and logged for the price-change
  accuracy check (`build.py:1844-1845`). The planner's player dict (`build.py:531-532`) leaves it out. It is used only
  in UI warnings (for example `site/js/views/week.js:58`, `site/js/views/planner.js:138,149`,
  `site/js/views/home.js:207-210`).
- The objective has no bank or team-value term. `bk[w]` appears only in the budget constraint and in the output
  (`optimise.py:279-280, 413, 423`).
- The replay already uses real weekly prices (`strategy_replay.py:214`) and FPL selling prices
  (`strategy_replay.py:202`, `:1092`). A price-aware planner change would therefore be scored on real money.

**Gap:** confirmed, price changes don't reach the solver. Neither reference solver forecasts them either. The only
concrete difference from OFS is `itb_value`, a small reward for keeping money in the bank.

---

## 4. Chip placement

### open-fpl-solver
- Chips are decision variables inside the MILP: `use_wc`, `use_bb` and `use_fh` are binary per week, and `use_tc` is
  binary per player and week (`dev/solver.py` lines 390–393). Constraints allow at most one chip per week (line 517)
  and no FH or WC straight after the other (lines 518–519).
- Settings (settings lines 47–69): `use_wc/use_bb/use_fh/use_tc: []` pin a chip to listed weeks.
  `chip_limits: {bb: 0, wc: 0, fh: 0, tc: 0}` sets how many of each the solver *may* play, and the default 0 means
  none. `allowed_chip_gws` restricts the chip to listed weeks and sets the limit to 1, so the solver picks the week
  inside the window. `forced_chip_gws` requires exactly one use among the listed weeks. `no_chip_gws` bans chips in
  listed weeks. Code: solver lines 522–541. Docs: `data/README.md` lines 55–63 and 139–147.
- Iterating instead: `run/run_parallel.py` lines 44–51 builds every combination of pinned weeks (for example
  `"use_bb": [None, 1, 2]`, `"use_fh": [None, 2, 3, 4]`), solves each and sorts by score (line 31). Invalid
  duplicates are removed (`utils.py` lines 36–48). `iteration_criteria: "chip_gws"` can also force different chip
  weeks between alternatives (solver lines 1101–1110).
  ([run_parallel](https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/run/run_parallel.py))
- In short: OFS supports all three styles (pinned, searched in-solve within a window, iterated). The default is no
  chips unless the user enables them.

### AIrsenal
- `ChipSchedule.from_gameweeks`: "`chip_gameweeks` maps a chip to -1 (never play it), 0 (consider it in any
  gameweek), or a gameweek number (definitely play it then)". `ChipGameweeks` defaults every chip to `-1`
  (`src/airsenal/optimization/moves.py` lines 125–147 and 179–189,
  [file](https://raw.githubusercontent.com/alan-turing-institute/AIrsenal/main/src/airsenal/optimization/moves.py)).
  The README documents `--wildcard-gameweek`, `--free-hit-gameweek`, `--triple-captain-gameweek` and
  `--bench-boost-gameweek` with "`0` to try every gameweek" (README line 219).

### FPL Lab
- `solve()` accepts *pinned* `wc_week`, `bb_week` and `tc_week` (0-based week indices) and rejects two on one week
  (`optimise.py:137`, `:163-165` docstring, `:177-182`). It has no binary chip variable and no chip search.
  BB and TC weights are applied per week (`optimise.py:301-304`).
- Live plans (`build.py:555-569`): `strategy_plans(...)` is called without `bb_week`, `tc_week` or `wc_week`, so the
  published plans assume no chips.
- Browser Re-plan: `chipWeeks(inp)` reads the weeks the user pinned (`site/plan-solver.js:49-55`, `:136`) and solves
  around them, including the Free Hit squad (`site/plan-solver.js:162-175`).
- Chips page: `chipNowVsBest` picks the "best week" for BB (bench xP) and TC (captain xP) from the Roll plan's weeks,
  which are the current squad with no transfers. A button then pins that week in the Planner
  (`site/js/views/chips.js:33-48`). Free Hit and Wildcard are "Not projected here" (`chips.js:39-41`). Home has a
  similar TC-only heuristic (`site/js/views/week.js:39-42`). So the week is chosen outside the solver, on a squad
  without transfers.
- Replay only: `strategy_replay.py --chips simple|solver` and `--chip-plan horizon|hold|conflict`. `choose_chip`
  compares each chip's gain with thresholds (`strategy_replay.py:816-893`). The FL-157 `horizon` part assigns expiring
  chips to weeks by exact projected gain over all permutations (`strategy_replay.py:725-814`). FL-157 `horizon`
  measured +5.9 pooled with a range of [−133, +102] and is "not promoted to the live planner"
  (`docs/model-log.md:529`). `tools/replay_compare.py` always runs `--chips none` (`tools/replay_compare.py:90`).
- The 22 Nov roadmap ranks chip quality and chip-aware planning as lever #1: "BB (+2.8 to +17.4) and TC (+4.6 to
  +9.0) fell well short of elite +15–30 because transfers weren't planned into chip weeks". It records the fix as
  "Shipped as FL-260, 25 Nov" (`docs/roadmap-status.md:24-26`). In the code, that is pinned `bb_week` and `tc_week` in
  `solve()` (tests in `tests/test_chip_planning.py:1`), not a search.

**Gap:** confirmed with the refinement above. In the live product, chips are pinned by the user or suggested by a
no-transfer heuristic. OFS (`allowed_chip_gws` and `chip_limits`) and AIrsenal (`0`) can search the week as part of
the optimisation, with transfers planned around each candidate week.

---

## Finding about the replay tool (check before testing anything below)

`tools/replay_compare.py --planner` applies overrides with `setattr(optimise, k, v)` (`tools/replay_compare.py:78-79`).
`solve()` binds `decay=DECAY`, `bench_w=BENCH_W`, `gk_bench_w=GK_BENCH_W`, `ft_value=FT_VALUE`, `hit=HIT` and
`max_moves_week=MAX_MOVES_WEEK` as default arguments when the function is defined (`optimise.py:134-136`). Neither
`strategy_plans` nor `strategy_replay.py` passes them explicitly. I checked this:

```
>>> optimise.DECAY = 0.5; optimise.BENCH_W = 0.3
>>> optimise.solve.__kwdefaults__['decay'], optimise.solve.__kwdefaults__['bench_w']
(0.9, 0.1)
```

So `--planner '{"DECAY": 0.8}'` (or `BENCH_W` / `GK_BENCH_W` / `FT_VALUE` / `HIT` / `MAX_MOVES_WEEK`) would replay
the **unchanged** planner and report a verdict without warning. The tool's own docstring names `BENCH_W` as an
example (`tools/replay_compare.py:14`). Overrides read at call time do work: `MIN_PROFIT`, `HIT_GAIN`, `STRATEGY`,
`CHASE_BUDGET`, `SAFE_BUDGET`, and `FT_SCALE` through its `_UNSET` sentinel. The horizon (`H` in
`strategy_replay.py:68`, `PLAN_GWS` in `build.py`) can't be reached through `--planner` at all. Fixing this touches
the check that judges planner changes, so under CLAUDE.md the PR must say why the check was wrong.

## What's worth testing in FPL Lab

CLAUDE.md requires any planner setting change in `optimise.py` to pass the five-seed replay
(`tools/replay_compare.py`, step 5 of `docs/model-changes.md`, "no clear harm"). The replay is a safety net, not a
gain detector (`docs/model-changes.md:75-78`), so a small true gain will usually read as a pass and nothing more.
Ranked by likely value for the cost:

1. **Search the BB and TC week inside the plan (iterate over pinned weeks).** OFS's `run_parallel.py` and AIrsenal's
   `0` work the same way. For each available chip, run `solve()` once per plan week with `bb_week` or `tc_week`
   pinned (up to 5 extra solves per chip), and keep the week with the highest `VALUE` minus a hold threshold. No new
   MILP variables are needed, because FL-260 already supports pinned weeks.
   *Cheap test:* `replay_compare.py` runs `--chips none`, so it can't judge this. Add a `--chip-plan` part (for
   example `search`) to `strategy_replay.py` that does the iteration, then run
   `strategy_replay.py 2024-25 2025-26 --from 1 --chips solver --chip-plan search --seed N` for seeds 0–4 against
   `--chip-plan off`, and compare with the same five-seed bootstrap. Then run `replay_compare.py` on the base planner
   to show non-chip weeks are unchanged.
   *Honest value:* the best-evidenced lever (roadmap 22 Nov, lever 1). Still, the closest test so far (FL-157
   `horizon`) gave +5.9 with a [−133, +102] range, so expect a noisy, modest result. It also costs about 5× solver time
   per chip week, and each live build currently runs about 13 solves.
2. **Plan length 5 → 6 (and 8), tested together with decay.** OFS defaults to 8 weeks at 0.9. Weeks 6–8 carry weights
   0.59, 0.53 and 0.48, so they mostly matter for FT banking and for doubles just beyond week 5.
   *Cheap test:* make `H` (`strategy_replay.py:68`) a command-line option first, because `--planner` can't reach it.
   Run five seeds at H=6 against H=5. Projections must be rebuilt, since the cache is keyed by params, not H. Fix the
   default-argument problem above before also re-testing `DECAY`.
   *Honest value:* low to moderate. Decay alone was a coin flip twice. A longer plan also adds roughly 20% solve time
   per week, and `HORIZON = 6` already projects week 6 in the live build, so 6 is the cheap step.
3. **Robustness re-solve (OFS `randomized` with `sensitivity.py`).** Draw noise per player as
   `N(0, √variance(pos, xP))` from the `VARIANCE` already fitted in `optimise.py:43-44`, or use OFS's minutes-scaled
   formula. Re-solve Balanced K times (K = 10) and play week 1's modal move, falling back to Roll when no move wins at
   least half of the draws.
   *Cheap test:* this needs a new replay flag, not just a constant, and costs about K× replay time (around 6–7 hours on
   4 cores at K = 10). A cheaper first look: on one seed, log how often the live rule's week-1 move matches the modal
   noisy move. If agreement is above about 80%, stop there.
   *Honest value:* uncertain to low. `MIN_PROFIT` and `HIT_GAIN` already filter marginal moves, and OFS uses PSB as a
   human aid with no published evidence of a points gain. A "% of draws this move wins" label could still be worth
   having in the UI even if the rule isn't adopted, but that is a display item, not a planner setting.
4. **Bank value (`itb_value`).** Add `itb_w × bk[last]` to the objective, with OFS's 0.08 per £1.0m.
   *Cheap test:* new `solve()` keyword argument plus an `optimise.py` constant read at call time, then
   `replay_compare.py --planner '{"ITB_VALUE": 0.08}'`. The replay already uses real prices and FPL selling prices.
   *Honest value:* low. At 0.08 per £1m, £2m in the bank is worth 0.16 points, below `MIN_PROFIT`, so it mainly breaks
   ties.
5. **Price-change awareness in the solver.** Neither reference solver does this beyond a manual what-if.
   *Test:* not causally replayable unless past `price_change_projections` were archived. FPL Lab only logs them from
   when the build started doing so (`build.py:1844`). Using realised next-night prices would leak hindsight.
   *Honest value:* very low for points. A £0.1m swing is worth about 0.01 points of `itb_value`. The existing UI
   warnings ("may rise tonight") already cover the practical use.

## Unverified / couldn't find

- Whether `sertalpbilal/open-fpl-solver` ever existed under that name. It returns 404 now. The evidence for one
  codebase is the identical raw files and README title of `sertalpbilal/FPL-Optimization-Tools` and
  `solioanalytics/open-fpl-solver`. The GitHub web page for solioanalytics showed no "forked from" notice. I could not
  see an HTTP redirect, because `curl` to github.com was blocked (403) and the GitHub API is scoped to this repo.
- The OFS commit hash `ec65f5e` comes from the GitHub commits web page, read through a fetch tool, not from git
  itself. Files were read from `main` on 3 Dec 2026.
- AIrsenal: I read only `README.md` and `src/airsenal/optimization/{moves,plan,run_transfers,squad_score}.py`. I did
  not check whether its transfer optimiser uses posterior samples or noise, or how its "0 = try every gameweek" search
  is carried out inside `strategies/` and `transfer_optimizers/`.
- Commercial or hosted solvers (Solio's hosted tool, FPL Review's planner) are not open source and were not
  considered. FPL Review data is also off-limits under CLAUDE.md.
- Whether vaastav's archive or any free source holds past `price_change_projections`. Not checked.
- Any primary evidence that OFS's PSB sensitivity analysis improves real points. Not found.

## Sources

**open-fpl-solver** (`solioanalytics/open-fpl-solver`, `main`, latest commit `ec65f5e`):
- https://github.com/solioanalytics/open-fpl-solver (landing page: no fork notice, top-level listing)
- https://github.com/solioanalytics/open-fpl-solver/commits/main
- https://github.com/solioanalytics/open-fpl-solver/tree/main/data, `/tree/main/run`, `/tree/main/dev` (listings)
- https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/README.md
- https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/data/README.md
- https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/data/comprehensive_settings.json
- https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/data/user_settings.json
- https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/data/binary_fixtures.md
- https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/dev/solver.py
- https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/dev/data_parser.py (downloaded, not cited)
- https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/run/solve.py
- https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/run/simulations.py
- https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/run/sensitivity.py
- https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/run/run_parallel.py
- https://raw.githubusercontent.com/solioanalytics/open-fpl-solver/main/utils.py
- https://raw.githubusercontent.com/sertalpbilal/FPL-Optimization-Tools/main/{README.md, data/comprehensive_settings.json, dev/solver.py, run/sensitivity.py, run/simulations.py, data/user_settings.json} (identical to the above)
- https://github.com/sertalpbilal/open-fpl-solver (404)

**AIrsenal** (`alan-turing-institute/AIrsenal`, `main`, latest commit `33319d5`):
- https://github.com/alan-turing-institute/AIrsenal, `/tree/main/src/airsenal`, `/tree/main/src/airsenal/optimization`, `/commits/main`
- https://raw.githubusercontent.com/alan-turing-institute/AIrsenal/main/README.md
- https://raw.githubusercontent.com/alan-turing-institute/AIrsenal/main/src/airsenal/optimization/squad_score.py
- https://raw.githubusercontent.com/alan-turing-institute/AIrsenal/main/src/airsenal/optimization/moves.py
- https://raw.githubusercontent.com/alan-turing-institute/AIrsenal/main/src/airsenal/optimization/plan.py
- https://raw.githubusercontent.com/alan-turing-institute/AIrsenal/main/src/airsenal/optimization/run_transfers.py

**FPL Lab files read** (commit `1d2d241`): `CLAUDE.md`, `optimise.py`, `build.py`, `scenarios.py`,
`strategy_replay.py`, `tools/replay_compare.py`, `site/plan-solver.js`, `site/js/core/plan.js`,
`site/js/views/chips.js`, `site/js/views/week.js`, `site/js/views/planner.js` (grep), `site/js/views/home.js` (grep),
`tests/test_chip_planning.py`, `docs/roadmap-status.md`, `docs/model-changes.md`, `docs/model-log.md` (decay,
FL-157 and chip entries).
