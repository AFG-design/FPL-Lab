# The planner replay compares five seeds and fails only on clear harm

**Scope since 3 Dec 2026 (ADR 0003):** the five-seed rule still judges planner setting changes. For an accuracy change
its result now decides whether a planner re-set follows, not whether the change is adopted.

The accuracy-change route (ADR 0001) first judged the planner replay on one starting squad (seed 0), failing any change
with a cell below −30 points. Measured on 2–3 Dec 2026 (FL-292), that bar was a coin toss: today's model moves 93–202
points per cell between seeds 0–4 on starting-squad luck alone, and V3 passed on 2 of the 5 seeds and failed on the
other 3. Re-running identical settings matched to within 2 points, so the noise is the starting squad, not the solver.
We now compare both sides on the same five seeds, add the four cells for each seed, and fail only when the likely range
(95%, bootstrap over seeds) of their average is wholly below zero. The same replay applies to planner setting changes.

## Considered options

- **Average must be zero or better.** Rejected: with a five-seed average still about ±50 points by luck, it would
  reject about half of all harmless changes.
- **Ten seeds.** Not the default: about twice the time and still blind to small effects. Allowed (`--seeds`) when a
  result needs a closer look.
- **Keep a per-cell bar.** Rejected as a decider: a single cell swings 30–95 points between seeds. Cells averaging
  worse than −50 are shown in bold for the reviewer instead.

## Consequences

- The replay is a safety net that catches a change which clearly upsets the planner (for example −189 for V3 with
  thresholds × 1.056); it can't measure small gains. Accuracy, picks and segments stay the judges of an accuracy change.
- Earlier decisions made on one-seed replays (FL-295) are re-checked on five seeds; none is reverted without clear harm.
- V3 is re-judged on fresh seeds 5–9 (FL-294), not on the seeds that exposed the old bar.
- Known limit: the planner's solver works to a time limit (it stops early 40–50 times per replay), so results depend
  on machine load. On 3 Dec the same settings, run while the test suite was also running, moved cells by up to 74
  points (9 of 12 cells within 5). Five seeds and "no clear harm" absorb this; making the solver stop on a fixed amount
  of work instead of a clock time (FL-296) would make replays exactly repeatable.
