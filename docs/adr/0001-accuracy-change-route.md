# Accuracy changes get their own adoption route, judged on squared miss plus the planner replay

**Superseded in part (3 Dec 2026) by ADR 0003:** the planner replay no longer gates an accuracy change; it decides
whether a planner re-set follows. The squared-miss route below stands.

Until 2 Dec 2026 a model change could only be adopted on 5-GW picks, a known-error fix or one scoring part. A change
that makes projections truer without changing who the planner picks (a lighter final squash, for example) could never
pass, although the owner's aim is projections as close to real points as possible. We added a fourth route: an
**accuracy change** is adopted as Marginal when pooled 2024/25 + 2025/26 **squared miss** is clearly better, the
pooled 5-GW picks interval is not wholly below zero, no segment is flagged, and the planner replay (2 seasons x
Balanced, Chase) loses nothing overall with no cell below −30 points. (That replay bar was replaced on 3 Dec 2026:
see ADR 0002.) Planner thresholds may be resized in the same
change if the package is named before testing.

## Considered options

- **Average miss (MAE) as the judge.** Rejected: it rewards forecasting a player's usual score rather than his
  average, so it favours squashed numbers. On Mbeumo's GW3–12 weeks (8, 2, 2, 8, 8, 2, 1, 2, 1, 1), "2 every week"
  beats his true average 3.5 on average miss (2.1 v 2.7) but loses on squared miss (11.1 v 8.85). An xP is an
  average, and squared miss is the score that rewards a correct average.
- **No replay requirement.** Rejected: planner thresholds are in points, so bigger projections make every transfer
  look bigger. Removing the squash entirely once cost Chase rank 83 points in a 2024/25 replay.
- **A different marking rule per player group.** Rejected: one rule for every player, so "better overall" means
  something; results are still broken down by position, price and xP band in `--compare`.

## Consequences

- `bench.py` prints a pooled "squared miss" interval (1-GW projections, negative = better).
- The first candidate to check is V3 (`cal_slope 0.95, cal_int 0.04`, 2 Dec): squared miss −0.0051 [−0.0090, −0.0013],
  pooled 5-GW picks −0.004 [−0.044, +0.037], no segment flagged on any season. It then failed the planner replay,
  alone and with resized thresholds, so it was not adopted (model log, FL-291). Under the five-seed replay of ADR 0002
  it passed on fresh seeds 5–9 and was adopted as Marginal on 3 Dec 2026 (FL-294).
- The rule itself is in `docs/model-changes.md`.
