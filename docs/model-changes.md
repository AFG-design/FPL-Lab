# Model changes

The only version of the model-change rule. It applies to any change to `fplmodel.py`, its params, priors or odds, and
its replay test (step 5) also applies to any change to a planner setting in `optimise.py`.
CLAUDE.md, AGENTS.md and REVIEW.md point here. Terms in *italics* are defined in `GLOSSARY.md`; why the accuracy-change
route exists is in `docs/adr/0001-accuracy-change-route.md`, why the replay uses five seeds in
`docs/adr/0002-replay-five-seeds-no-clear-harm.md`, and why an accuracy change's replay triggers a *planner re-set*
instead of blocking it in `docs/adr/0003-xp-accuracy-first.md`. Results go in `docs/model-log.md`.

**xP accuracy comes first.** The model is judged on how close its numbers are to real points. Planner settings are
re-set to fit the model, never the model bent to suit the planner.

## Steps

Do them in order. Each ends when its "Done when" holds.

1. **Check the log.** Search `docs/model-log.md` ("Tested, not adopted" index first, then the whole log) for every
   parameter or scoring part the change touches, and for the idea's own words (for a player track-record nudge:
   "residual", "prior", "track record"), because results sit inside entries with other titles. A "next test" line is
   only a lead: search for whether it was run later.
   *Done when* the proposal lists the search terms used and quotes each earlier result, or says none was found.

2. **Say what kind of change it is and list the variants, before any run.** Pick one kind: *known-error fix*,
   *targeted change* (name the part), *accuracy change*, or *tweak*. A *package* (settings tested together, including
   planner thresholds resized with an accuracy change) is named with the reason they are linked. At most 3 variants.
   *Done when* the PR description lists kind, package and variants, and nothing has been run yet.

3. **Backtest**, before (on main) and after (on the branch), this season with and without the status log, and the
   past seasons:

   ```
   python3 scripts/fetch_raw.py                             # saves raw/ (build.py doesn't)
   python3 backtest.py raw --json base.json                 # no status log: original behaviour
   python3 backtest.py raw --status-log --json base_sl.json # as the live build runs
   python3 backtest.py --bucketed --json past_base.json     # 2024/25 and 2025/26
   # ...same on the branch -> new.json, new_sl.json, past_new.json (or pass --params '{...}' on main)
   python3 backtest.py --compare base.json new.json
   python3 backtest.py --compare base_sl.json new_sl.json
   python3 backtest.py --compare past_base.json past_new.json
   ```

   Read the part the change targets, not only the total: minutes accuracy and each scoring part on its own (raw,
   before the final calibration, which can hide a part that is badly off).
   *Done when* all three `--compare` results are in the PR, with every flagged segment explained.

4. **Bench** all three seasons: `python3 bench.py '{...}'` (one candidate per run).
   *Done when* the PR table below has every bench row filled.

5. **Planner replay** (accuracy changes, any change that resizes planner thresholds, and planner setting changes):

   ```
   python3 tools/replay_compare.py --params '{...}'                     # a model change
   python3 tools/replay_compare.py --planner '{"MIN_PROFIT": 1.2}'      # a planner setting (optimise.py names)
   python3 tools/replay_compare.py --params '{...}' --planner '{...}'   # a package
   python3 tools/replay_compare.py --plan-gws 6                         # plan length (base 5)
   python3 tools/replay_compare.py --chips solver --chip-plan horizon   # a chip change (chips on both sides)
   ```

   Every `--planner` name reaches the functions that use it as a default (`solve`, `ft_bonus`, `recommended`); before
   FL-297, `DECAY`, `BENCH_W`, `GK_BENCH_W`, `WC_BENCH_W`, `FT_VALUE`, `HIT` and `MAX_MOVES_WEEK` were silently ignored.

   It runs both sides on the same *seeds* 0–4 (both past seasons, Balanced and Chase) and prints the table, each
   cell's average, the average of the four cells summed and its likely range, and the verdict. About 100 minutes on
   4 cores (projections are cached). Every replay solve runs to its gap (FL-296), so the same seed gives the same
   answer however busy the machine is. The report's last line counts solves the time cap still stopped: above zero
   it is a warning that those runs may not repeat; raise `--time-cap` and run again before trusting a close verdict.
   A Play safe or Chase rank change is also judged by situation (FL-306): `tools/rank_situations.py` on the replay
   results (Chase: its top 1-in-20 eight-week lead over the field against Balanced's; Play safe: its bottom 1-in-20).
   Each strategy is played the way the site picks its plan (`--pick app`, the default since FL-304). The older
   `--pick best` is twice as fast but plays Balanced's plan whenever a strategy's own plan is dropped (FL-300 part B:
   Chase's own plan in 20 of 68 weeks), so it can't tell the strategies apart; use it only to repeat an older verdict.
   *Done when* its table and verdict are in the PR.

   After the verdict it also prints a risk table (FL-299): for each side and strategy, how much its score swings against
   the field. Information only. A change to Play safe or Chase rank (FL-300) is judged on it as well: add
   `--modes balanced,safe,chase` and check Safe sits below Balanced's risk and Chase above.

6. **Decide.** Find the first row of the decision table below that matches. *Done when* the PR names the row.

7. **Log it.** Add an entry to `docs/model-log.md` in its existing format. Don't adopt: add a line to its "Tested, not
   adopted" index. Adopt as Marginal: add it to the re-check list at its top, with the old value to test against.
   *Done when* the log entry is in the same PR.

## What decides

- **Deciding metric: 5-GW picks**, the average real points of the model's top picks over 5 gameweeks (what the planner
  optimises). One paired bootstrap 95% interval pooled over 2024/25 and 2025/26: `bench.py`'s "pooled" line (gameweeks
  resampled within each season, then pooled). "Above zero" means that pooled interval is above zero.
- **This season** is reported but doesn't decide. From GW20 its own 5-GW picks interval must not be wholly below zero
  (a no-harm check). At season end it becomes a past season.
- **Targeted change:** aimed at one scoring part (clean sheets, start chance, goals, assists, bonus, defensive
  contributions, saves) and decided on that part's pooled score (`bench.py` "part scores", raw, before calibration;
  lower loss is better). Retuning a weight with no named part is a tweak.
- **Accuracy change:** makes projections truer without having to change who the planner picks. Decided on *squared
  miss* (`bench.py` pooled "squared miss" line, 1-GW projections, negative = better). Its planner replay still runs,
  but it decides what happens to the **planner**, not to the model (ADR 0003): average at or above zero, nothing
  more; average below zero with no clear harm, adopt and open a *planner re-set* item; clear harm, hold the change
  until its planner re-set is ready and ship both in one PR.
- **Planner replay: no clear harm.** Fails only when the likely range (95%, over seeds) of the five-seed average of
  the four cells summed is wholly below zero. A cell averaging worse than −50 is shown in bold for the reviewer; it
  doesn't decide. One seed is not enough: the same change passed on 2 of 5 seeds under the old one-seed bar (ADR
  0002). The replay is a safety net against a change that clearly upsets the planner, not a measure of small gains.
- **Planner setting changes** (`optimise.py`) must also pass the planner replay (no clear harm). This doesn't change
  what else a planner PR needs. A *planner re-set* after an accuracy change is a planner setting change, judged
  against the new model with the old settings.
- **Segment checks:** `--compare` flags a segment (position, price band, flagged/unflagged, top 30, xP band, GW; on
  past seasons also position x xP band) with n >= 30 where average miss (MAE) worsens by more than 0.05 or bias moves
  by more than 0.2. Segments the projection picks are scored on the base run's players in both runs.
- **No harm:** any other bench metric (1-GW picks, top-5, captain, correlation) with its interval wholly below zero in
  any season counts as a flagged segment.
- **Known-error fix vs tweak:** a known-error fix corrects something that can be stated without the backtest score (a
  hindsight leak, a double count, a formula that disagrees with FPL's scoring rules, a crash, wrong data) and was
  recorded in the model log, an audit or a reproduced bug before the fix was written. Anything else is a tweak.
  Retuning a weight, decay or threshold is a tweak unless the old value broke a rule.

| Result | Decision |
|---|---|
| Any segment flagged by `--compare` (or a no-harm failure) | Don't adopt until it is fixed or explained. |
| Pooled 5-GW picks interval above zero | Adopt. |
| Known-error fix, picks interval includes zero | Adopt as Marginal. |
| Targeted change: the part's pooled interval clear of zero in the right direction, picks interval not wholly below zero | Adopt as Marginal. |
| Accuracy change: squared-miss interval wholly below zero, picks interval not wholly below zero, replay average at or above zero | Adopt as Marginal. |
| Accuracy change as above, replay average below zero but no clear harm | Adopt as Marginal, and open a *planner re-set* item in the same PR. |
| Accuracy change as above, replay shows clear harm | Hold: ship it in one PR with its *planner re-set*, judged together. |
| Anything else (a tweak whose picks interval includes zero) | Don't adopt. Log the result. |

Adopt as Marginal means: log it, re-check it at season end against the old value, and revert it if its gain has gone.

## Changing these rules

A new numeric bar (a threshold a change must clear) comes with a measured null run in its PR: the same settings run
twice, and the base on several seeds or samples, so the bar sits outside the noise. The one-seed −30 replay bar skipped
this and turned out to be a coin toss (ADR 0002).

## PR table

Copy into the PR and fill every cell ("–" only where a step doesn't apply to this kind of change):

```
Kind: known-error fix / targeted (part: ...) / accuracy / tweak    Package: none / <settings, reason>
Variants (listed before running): V1 ..., V2 ..., V3 ...
Earlier results (step 1): ...

|                                   | V1 | V2 | V3 |
|-----------------------------------|----|----|----|
| Pooled 5-GW picks (deciding)      |    |    |    |
| Pooled part score (targeted)      |    |    |    |
| Pooled squared miss (accuracy)    |    |    |    |
| 5-GW picks 2024/25 · 2025/26 · now|    |    |    |
| 1-GW picks 2024/25 · 2025/26 · now|    |    |    |
| No-harm failures                  |    |    |    |
| --compare flags (now / now+log / past) |  |  |  |
| Replay (tools/replay_compare.py): average total and likely range, verdict |  |  |  |
| Decision row                      |    |    |    |
```
