# FL-308 pre-registration: rival-aware captain (written 23 Dec 2026, before any run)

Committed and pushed before the test script was written or run, so the rules below can't be fitted to the results.

## Why the item was reframed
The original item promised "+X expected swing vs rival for −Y xP". That can't exist: your expected lead over a rival is
your xP minus theirs, and nothing you do changes theirs, so every point of expected swing is a point of your own xP.
The move with the best xP is always the move with the best expected swing. What a rival-aware choice can change is the
**chance of finishing above them**, through risk: when behind, a differential (a player they don't start) lets your
score move away from theirs; when ahead, owning their captain means their good week is also yours.

## Question
Does a rival-aware captain choice raise a manager's chance of being ahead of a chosen mini-league rival at the end of a
stretch of gameweeks, compared with simply captaining the highest-xP starter, and at what cost in points?

## Data (2026/27, real managers, nothing simulated)
- **Pairs:** every ordered pair (A, B) of managers in the same classic mini-league among the owner's leagues with at most
  70 members (full membership from the FPL API standings), the owner included. Larger leagues are left out (only a
  sample of their members is known).
- **Picks:** each manager's real picks for GW8–16 (FPL API `entry/{id}/event/{gw}/picks`): XI, bench, captain, chip.
- **xP:** the site's saved pre-deadline projections, `history/proj_gw{8..16}.json` (all built before their deadlines);
  a player missing from a file counts as 0 xP.
- **Points:** real player points per GW from FPL's live data (`raw/live{g}.json`); season totals before GW8 from the FPL
  API `entry/{id}/history`.

## Policies (captain only; squads, transfers, hits, chips and bench as the manager really played them)
A manager's GW score under a policy = their real GW points − their real captain bonus + the policy captain's bonus.
The bonus is the captain's real points (×1 extra, ×2 extra in a Triple Captain week, which is kept as the real chip).
If the policy's captain didn't play, the armband passes to the policy's vice: the highest-xP other XI player who played.
Bench Boost weeks: the bench counts as in real life; the captain must still be in the XI.

- **Base:** captain = the highest-xP player in A's XI (the site's captain rule).
- **Rival-aware R(T)**, with the gap = A's total − B's total before that GW (totals carry the policy's own earlier
  choices within the stretch; B always plays Base):
  - **Behind (gap < 0):** the highest-xP XI player that B doesn't start, if his xP ≥ (A's best xP − T); else Base.
  - **Ahead or level (gap ≥ 0):** B's Base captain if he is in A's XI and his xP ≥ (best − T); else the highest-xP XI
    player B starts with xP ≥ (best − T); else Base.
- **Variants (only these two, fixed now):** T = 0.5 and T = 1.0 xP.

## Measure
- **Primary:** every 4-GW stretch starting GW8–13 (6 stretches). For each pair and stretch, A starts from the real
  season totals before the stretch, and the outcome is whether A is ahead of B (strictly) at its end. Measure:
  P(ahead) under R(T) minus P(ahead) under Base, over all pairs and stretches; also split by starting gap: behind
  (gap < 0) and ahead (gap ≥ 0).
- **Secondary:** the whole GW8–16 stretch, same measure; average points per GW (R(T) − Base) as the cost.
- **Likely range:** 95% bootstrap, resampling managers A (all their pairs and stretches together, because their
  outcomes share the same picks), 2,000 resamples, seed 1.

## Decision (fixed now)
- **Promising:** for either T, the primary P(ahead) difference's likely range is wholly above zero, and the average
  cost is under 1 point per GW. Then it is checked forward on GW17–24 (not yet played) with the same rules, unchanged,
  before any screen is built. Transfers are tested only after that.
- **Not promising:** anything else. FL-308 is parked with the result logged; no UI.
- Splits (behind / ahead) are reported for understanding; they don't decide on their own.

## Missing, late or ambiguous
- A manager whose picks for a GW fail to load, or who joined after GW8 (no picks), is left out of every pair, and the
  count is reported.
- A GW whose projection file is missing is not used (all of GW8–16 exist on 23 Dec).
- Ties at the end of a stretch count as not ahead under both policies.
- Auto-subs: the real GW points already include FPL's auto-subs; only the captain bonus is recomputed.

## Results (23 Dec 2026, run once with the rules above, nothing changed after)
`python3 tools/rival_captain_replay.py --cache DIR` over 5 mini-leagues (15, 13, 49, 20 and 61 members), 147
managers (none left out), 6,714 ordered rival pairs.

| | Pair-stretches | Chance ahead, Base | Change with rival-aware captain (likely range) | Points per GW |
|---|---|---|---|---|
| **T = 0.5, all (primary)** | 40,284 | 49.8% | **+0.0031 (+0.0013 to +0.0049)** | −0.04 |
| T = 0.5, behind | 20,021 | 9.5% | +0.0040 (+0.0018 to +0.0065) | +0.07 |
| T = 0.5, ahead or level | 20,263 | 89.6% | +0.0022 (+0.0003 to +0.0041) | −0.15 |
| **T = 1.0, all (primary)** | 40,284 | 49.8% | **+0.0031 (+0.0009 to +0.0055)** | −0.26 |
| T = 1.0, behind | 20,021 | 9.5% | +0.0050 (+0.0020 to +0.0082) | −0.19 |
| T = 1.0, ahead or level | 20,263 | 89.6% | +0.0012 (−0.0011 to +0.0036) | −0.33 |
| Secondary, GW8–16 whole, T = 0.5 | 6,714 | 49.7% | +0.0015 (−0.0022 to +0.0054) | −0.05 |
| Secondary, GW8–16 whole, T = 1.0 | 6,714 | 49.7% | +0.0021 (−0.0030 to +0.0071) | −0.23 |

**Decision under the pre-registered rule: Promising.** Both T values have a primary likely range wholly above zero at
well under 1 point per GW, so the forward check on GW17–24 goes ahead, unchanged, before any screen.

**How big it is, plainly:** about +0.3 percentage points of chance to be ahead of a rival after 4 weeks, roughly one
extra "finished above them" in every 320 rival-stretches. The outcome changed in 447 of 40,284 pair-stretches (T 0.5).
The whole-stretch (GW8–16) secondary measure isn't clear of zero. Real but small; the forward check decides whether
it is worth a screen at all.

**Caveats:** one season's 9 gameweeks; the bootstrap resamples manager A, but the same rival B appears in many pairs,
so the likely range is probably a little too narrow; per-GW gains swing a lot (the captain change gained 1.06 points
on average in GW12 and lost 2.41 in GW13 with T 0.5), so a few big weeks drive the result.

## Forward check (pre-registered now, same rules and code, unchanged)
After GW24 is played: `python3 tools/rival_captain_replay.py --cache DIR --gws 17-24` (4-GW stretches starting GW17–21).
Worth a screen only if the primary likely range is again wholly above zero for the same T at under 1 point per GW.
Otherwise FL-308 is parked.
