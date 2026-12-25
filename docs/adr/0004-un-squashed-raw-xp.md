# Show un-squashed raw xP (`cal_slope = 1.0`, `cal_int = 0.0`)

Under FL-294 (3 Dec 2026) and ADR 0003, FPL Lab applied a final linear squash (`cal_slope = 0.95`, `cal_int = 0.04`)
to pull the top end of raw xP closer to realised average points (`FWD 5+` bias `+0.04`). Comparing GW17 2026/27
projections against public FPL models (Solio Analytics, FPL Copilot, OddAlerts) showed every rival sits `~0.5–1.3`
points higher on top attackers (`Haaland 6.26–6.8` vs our `5.35`; `B.Fernandes 6.2–6.6` vs `5.13`; `Palmer 5.56–6.2`
vs `4.77`).

## Decision

Set `cal_slope = 1.0` and `cal_int = 0.0` in `fplmodel.DEFAULTS` (FL-333) so users see un-squashed raw xP.

- **Pick & captain order:** Unchanged (`bench.py` 2 Dec 2026: pooled 5-GW picks `−0.012 [−0.055, +0.030] ~0`, identical
  top-5 and captain choices; 1-GW correlation slightly higher: `+0.00066` in `2024/25`, `+0.00033` in `2025/26`).
- **Known accuracy trade-off:** Average MAE rises by `+0.025` to `+0.029` pts/player (`1.80 → 1.83`), overall bias moves
  from `+0.02/+0.03` to `+0.11/+0.11`, and `5+ xP` stars sit `~0.38–0.42` above realised average points (matching rival
  models' scale).
- **Headline lift:** Immediately lifts nailed starters by `+0.18` to `+0.24` (e.g. GW17 Haaland `5.35 → 5.59`,
  B.Fernandes `5.13 → 5.36`, Gabriel `5.01 → 5.23`, Palmer `4.77 → 4.98`).

## Considered options

- **Keep `0.95 / 0.04` (status quo).** Minimises squared error by `~0.005`, but leaves top-end numbers visibly lower
  than every established FPL solver, hurting user trust in the numbers.
- **Change underlying parts (e.g. match-sim bonus FL-331 or aggressive breakout shrinkage FL-332).** Rejected: both
  distorted player rankings and hurt real accuracy. Removing the final linear squash is the cleanest lever because it
  preserves exact player ordering.

## Consequences

- `fplmodel.py` (`cal_slope = 1.0`, `cal_int = 0.0`) replaces FL-294's `0.95 / 0.04`.
- All other model parts (goals, assists, minutes, DefCon, saves, bonus) remain governed by `docs/model-changes.md`
  accuracy rules.
- Re-check planner transfer thresholds (`MIN_PROFIT`, `HIT_GAIN`) at season end if transfer volume drifts.
- 25 Dec 2026: re-tested against `0.95 / 0.04` (FL-370) and kept. FL-371 then took 0.15 off projections of 2–3.5 a match
  (`mid_cut`). It doesn't touch players on 4 or more, so the top-end numbers this decision is about stay un-squashed.
