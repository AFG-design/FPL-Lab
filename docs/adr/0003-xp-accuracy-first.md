# xP accuracy comes first: an accuracy change's planner replay triggers a planner re-set instead of blocking it

Under ADR 0001 an accuracy change had to show no harm in the planner replay to be adopted. On 3 Dec 2026 that kept out
V3 (`cal_slope 0.95, cal_int 0.04`, FL-291 / FL-294): its xP is clearly closer to real points (pooled squared miss
−0.0051 [−0.0090, −0.0013]) and its picks are unchanged, but the replay leaned negative (−24 over ten seeds), because
the planner's bars (`MIN_PROFIT`, `HIT_GAIN`, `FT_SCALE`) and fitted weights (`VARIANCE`, `haul_w`) were tuned on the
old numbers. The owner's rule: the xP shown should be as close to real points as possible; if that upsets the planner,
the planner changes. So the model is judged on accuracy alone, and the replay decides what happens to the planner:
average at or above zero, nothing; below zero with no clear harm, adopt and open a planner re-set item; clear harm,
hold the change and ship it with its re-set.

## Considered options

- **Keep the replay as a gate (ADR 0001).** Rejected: it bends the forecasts to suit planner settings that were
  themselves tuned on earlier, less accurate forecasts, and blocks every future accuracy fix the same way.
- **Ship every accuracy change at once, re-set later, even on clear harm.** Rejected by the owner: a clear points loss
  shouldn't go live even briefly. A lean (no clear harm) doesn't wait.
- **Re-set the planner by rescaling every bar in proportion.** Not ruled out, but not the default: V3 with thresholds
  x1.056 did worse than V3 alone on the old one-seed replay (FL-291). A re-set searches a few values on the five-seed
  replay and confirms the winner on fresh seeds.

## Consequences

- `CLAUDE.md` (Model changes) and `docs/model-changes.md` (decision table) carry the rule; `GLOSSARY.md` defines
  **planner re-set**.
- Settings in `optimise.py` tuned on an older model say so in their comments. Re-sets: FL-301 (bars, after V3), FL-300
  (fitted weights, with the strategy redesign).
- A planner re-set is a planner setting change: five-seed replay, no clear harm, against the new model with the old
  settings.
