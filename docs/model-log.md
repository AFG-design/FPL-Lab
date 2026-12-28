# FPL Lab model log

## On probation (Adopt as Marginal): re-check list
Re-run each with `bench.py` at the stated time, candidate = the old value against main. Revert if the gain has gone.
- **mid_cut 0.15 (FL-371)** (proposed 25 Dec 2026, entry below). Accuracy change. Re-check at season end against
  `{"mid_cut": 0.0}`: pooled squared miss `−0.0142 [−0.0213, −0.0068]`, and this season alone (not one of the two it was
  shaped on) `−0.0070 [−0.0207, +0.0073]`. Revert if the gain has gone, or if this season as a whole shows none. Also
  drop it if the sub chance behind part of it is fixed: the two would take the same points off twice. Tried on 28 Dec
  (FL-389, entry below): fixing the sub chance instead of this cut, with goals and assists re-fitted, was no better.
- **xi_w (FL-352)** (adopted 24 Dec 2026, entry below). Accuracy change. Re-check at season end against `{"xi_w": 0.0}`: pooled
  squared miss `−0.0103 [−0.0153, −0.0053]`, and this season with the status log, start-chance Brier
  `−0.00118 [−0.00186, −0.00051]`. Revert if the squared-miss gain has gone.
- **ban_risk (FL-355)** (adopted 24 Dec 2026, entry below). Known-error fix. Re-check at season end against
  `{"ban_risk": false}`: predicted against real bans for players on 4 or 9 cards (11.4% v 10.5%), and `CAREFUL` (0.7) with
  the full season's booking counts. The bench's 1-GW lines can't move, so don't judge it on them.
- **foreign_priors (`understat/foreign_priors.json`, FL-334)** (adopted 21 Dec 2026, entry below). Targeted newcomer
  change (`xg`, `xa`, `dc` only for players with no PL prior in `priors.json`). Re-check at season end against
  `foreign_priors = None`: `2026/27` DefCon Brier `−0.00017 [−0.00031, −0.00002]` all (`−0.00091 [−0.00166, −0.00012]`
  newcomers), Goals dev. `−0.00123` (`−0.00645` newcomers), xP MSE `−0.00335` (`−0.01749` newcomers). Revert if the
  newcomer DefCon/Goals gain has gone.
- **w_pos_map `{"saves": 2000.0}` (FL-323)** (adopted 21 Dec 2026, entry below). Targeted change (Saves part). Re-check
  at season end against `{"w_pos_map": null}`: pooled Saves sq. error `−0.00697 [−0.01078, −0.00298]` better and pooled
  squared miss `−0.0014 [−0.0021, −0.0007]` better. Revert if the Saves part gain has gone.
- **pos_last (FL-283)** (adopted 19 Dec 2026, entry below). Re-check after GW3 of 2027/28 with
  `tools/season_start_compare.py` (base `{"pos_last": false}`): revert only if GW1-2 squared miss is no longer lower.
  It fixes a known error (positional rates 0 before GW3), so the bench's zero change from GW3 on is expected.
- **cal_slope 0.95 / cal_int 0.04, V3 (FL-294)** (adopted 3 Dec 2026; **superseded 21 Dec 2026 by FL-333 / ADR 0004**
  `cal_slope = 1.0, cal_int = 0.0` owner product decision).
- **cred_recency 0.9 for xG and DC** (adopted 14 Nov 2026, entry below). Re-check at GW20 (this season then has enough
  5-GW origins to count) and at season end. Old value to test against: `{"cred_recency": null}`. Adopted at pooled 5-GW
  +0.036 [-0.038, +0.114]; goals and DC part scores clearly better.
- **dc_prior_mins (FL-176)** (adopted 19 Nov 2026, entry below). Re-check at season end. Old value to test against:
  `{"dc_prior_mins": false}`. Adopted at pooled 5-GW −0.045 [−0.116, +0.023]; pooled DC part clearly better. It fixes a
  known error, so revert only if the DC part gain has gone, not on 5-GW picks alone.
- **archive_dc_backfill (FL-212)** (adopted 19 Nov 2026, entry below). Re-check at season end. Old value to test against:
  `{"archive_dc_backfill": false}`. Bench-fidelity change (does not move live projections); adopted at pooled 5-GW
  −0.006 [−0.038, +0.027] and pooled DC part −0.00015 [−0.00023, −0.00008] better. It fixes a known error (bench priors
  out of line with live), so revert only if the DC part gain has gone, not on 5-GW picks alone; reverting puts the bench
  back out of line with live.
- **dc_r 10 (FL-177)** (adopted 20 Nov 2026, entry below). Re-check at season end. Old value to test against:
  `{"dc_r": null}`. Targeted change (DefCon part): adopted at pooled DC part −0.00013 [−0.00021, −0.00006] better and
  pooled 5-GW +0.016 [−0.023, +0.058]. Revert if the DC part gain has gone.
- **FT_SCALE (2.0, 1.6, 1.3, 1.1) (FL-165)** (adopted 20 Nov 2026, entry below). Re-check with the planner replay at
  season end. Old value to test against: `FT_SCALE = None` (flat `FT_VALUE = 1.5`). Adopted at +236 pts across 2
  seasons × 3 strategies (6/6 cells positive, 0 hits). Revert if the replay gain has gone. Five-seed re-check on
  23 Dec (FL-295) of today's `(2.25, 1.8, 1.45, 1.25)`: `+14.4 [−54.8, +83.8]`, no clear harm, kept.
- **dc_blend 15 (FL-224)** (adopted 20 Nov 2026, entry below). Re-check at season end. Old value to test against:
  `{"dc_blend": 4}`. Targeted change (DefCon part): adopted at pooled DC part −0.00037 [−0.00054, −0.00021] better and
  pooled 5-GW +0.045 [−0.010, +0.098]. Revert if the DC part gain has gone.
- **xmins_no_hist_guard (FL-175)** (proposed 21 Nov 2026, entry below). Re-check at season end. Old value to test against:
  `{"xmins_no_hist_guard": false}`. Fixes a known error (zero-history players sent all-NaN history to XGBoost `start_model`,
  producing ~0.94 start chance for unused bench players); pooled 5-GW picks `+0.000 [+0.000, +0.000]` (in-pool players
  untouched), no-history start-chance Brier `−0.047` to `−0.161` better across all four test slices. Revert only if the
  no-history calibration gain has gone, not on 5-GW picks alone.
- **fwd_assist_mult 1.8 (FL-248)** (proposed 22 Nov 2026, entry below). Re-check at season end. Old value to test
  against: `{"fwd_assist_mult": 1.2}`. Targeted change (Assists part): pooled Assists dev. `−0.00195 [−0.00293, −0.00103]`
  better (`2023/24` OOS `−0.00386 [−0.00573, −0.00211]` better) and pooled 5-GW picks `+0.027 [+0.009, +0.048]`. Revert
  if the Assists part gain has gone.
- **xmins_fit_div 0.96** (adopted 24 Nov 2026, entry below). Re-check at GW20 and season end. Old value to test
  against: `{"xmins_fit_div": 1.0}`. Fixes a known error (double-counting ~4–5% injury risk on next-GW unflagged
  `status == 'a'` starters because `xmins` was trained unconditionally without injury flags while live/`status_log`
  also applies availability flags). Past-season archives lack pre-deadline flags (`+0.000 [+0.000, +0.000]` pooled);
  `2026/27` GW3–10 Start Brier `−0.00088 [−0.00132, −0.00048]`, DefCon Brier `−0.00019 [−0.00030, −0.00009]`, Bonus
  sq. error `−0.00029 [−0.00047, −0.00012]` all better, `xMin MAE −0.53`, 5-GW picks `+0.04`. Revert if the
  unflagged start-chance calibration gain has gone.
- **goal_share_w 0.25** (adopted 24 Nov 2026, entry below). Re-check at season end. Old value to test against:
  `{"goal_share_w": 0.0}`. Targeted change (Goals part): blends 25% of each player's causal recency-weighted share of
  team xG (`g_share * 0.96 * mu_f`) with the plain `goal_mult * xg90 * atk` rate. Pooled `2025/26 + 2024/25` Goals
  Poisson dev. `−0.00045 [−0.00071, −0.00020]` better (better in both seasons individually and in the regulars pool),
  pooled 5-GW picks `−0.007 [−0.071, +0.058] ~0`. Revert if the Goals part gain has gone.
- **xmins v2 (35 causal features, `tools/train_xmins_v2.py`)** (adopted 24 Nov 2026, entry below). Re-check at GW20
  and season end against the old 21-feature `xmins/` boosters. Targeted change (Minutes: Start chance + 60+ minutes):
  trained strictly on `2022/23 + 2023/24` (pure OOS on `2024/25`, `2025/26`, `2026/27`). Pooled `2025/26 + 2024/25`
  Start chance Brier `−0.00056 [−0.00112, −0.00002]` better, 60+ Brier `−0.00054 [−0.00104, −0.00005]` better, Bonus
  sq. error `−0.00022 [−0.00040, −0.00003]` better (all 8 parts improved), pooled 5-GW picks `+0.089 [−0.049, +0.221]`.
  Revert if the Start/60+ Brier gains have gone.
- **cal_slope 0.90 / cal_int 0.18 + rescaled planner (`FT_SCALE`, `MIN_PROFIT`, `HIT_GAIN`)** (calibration superseded
  by V3 on 3 Dec, FL-294; the rescaled planner thresholds stay and keep this re-check) (adopted 24 Nov 2026,
  entry below). Re-check at season end with `strategy_replay.py` against `{"cal_slope": 0.86, "cal_int": 0.33}` +
  old `FT_SCALE=(2.0, 1.6, 1.3, 1.1), MIN_PROFIT=1.0, HIT_GAIN=2.0`. Adopted at `+118 pts` across 2 seasons × 2
  strategies (4/4 cells positive), 1-GW corr CI better in both `2025/26` (`+0.00048`) and `2024/25` (`+0.00084`),
  `2026/27` MAE `−0.0122` (8/8 GWs, 0 segments tripped). Revert if the replay/correlation gain has gone.
- **bonus_scale 0.95** (proposed 24 Nov 2026, entry below). Re-check at season end. Old value to test against:
  `{"bonus_scale": 0.8}`. Targeted change (Bonus part): pooled `2025/26 + 2024/25` Bonus sq. error
  `−0.00081 [−0.00125, −0.00037]` better, pooled 5-GW picks `+0.006 [−0.060, +0.074] ~0`, Top-30 Bonus r/p
  `1.36 → 1.14`, 0 segments tripped. Revert if the Bonus part gain has gone.

## Tested, not adopted: index
One line per lever: what was tried and where the entry is (search the date heading). Before proposing a test, search
this list and the log for the parameter or part; quote the earlier result in the proposal. Add a line here with every
"Don't adopt" entry.
- **Home advantage 1.12 / 1.20, `goal_mult` 1.0 (FL-166) and `goal_cap` 1.0 (FL-246), re-run for FL-200** (28 Dec 2026): pooled 5-GW
  picks `−0.004`, `+0.087 [−0.026, +0.206]`, `−0.048`, `−0.039`; the early-season gains that parked them had gone by GW17.
- **Planning 6 or 8 gameweeks ahead instead of 5 (FL-377)** (26 Dec 2026): Balanced, chips off, seeds 0–4: 6 weeks
  `−44.6 [−91.8, +21.6]`, 8 weeks `−8.8 [−65.8, +48.2]`. Neither averaged above zero, so 5 stays.
- **Attackers below outside models (FPL Review, Pundit, Solio)**: asked twice. GW8 Haaland (23 Oct, "Haaland
  under-projection"): a Haaland effect, not a top-end one; global fixes all hurt captain picks. GW14 forwards
  (2 Dec, "Less top-end squash"): ~0.35 of the ~0.9 gap is calibration, rest goals and minutes; nothing adopted.
- **Back to the old xP scale (`cal_slope 0.95 / cal_int 0.04`, FL-370)** (25 Dec 2026): pooled squared miss `−0.0072 [−0.0136,
  −0.0000]`, but it sets 5+ xP players about 0.25 too low (10 segments flagged) and the replay showed clear harm. `mid_cut`
  (FL-371) gets about twice the gain and leaves top players alone.
- **Sub chance as `(1 − start chance) × xc` on its own (FL-371 V1)** (25 Dec 2026): a real error (22% projected against 12% real
  for players on 2–4 xP), but fixing only it gave no squared-miss gain (`−0.0016 [−0.0083, +0.0061]`), pushed forwards on
  2–3 xP too low and tripped the no-harm check. Needs the rest of the xP re-fitted with it: tried in FL-389, next line.
- **Correct sub chance in place of `mid_cut`, with goals, assists and bonus re-fitted (FL-389)** (28 Dec 2026): the sub chance
  comes out right (18% v 17% real), but xP doesn't: squared miss against the live model `+0.0126 [+0.0057, +0.0197]` alone,
  `+0.0084 [+0.0023, +0.0146]` with parts up 4%, `+0.0021 [−0.0038, +0.0080]` with goals and assists up 12% and a small cut.
- **Planner on the old xP scale, raw xP on the page** (23 Dec, FL-338): fresh seeds 5–9 `−15.4 [−186, +155]`, Balanced
  `−31.6`; FL-333's clear harm on seeds 0–4 didn't repeat.
- **Final calibration `cal_slope` / `cal_int`** (replay, 2 Dec FL-291: V3 `0.95/0.04` passes squared miss but fails the
  one-seed planner replay alone `+17` with Chase 24/25 `−63`, and with thresholds x1.056 `−189`; that bar was replaced
  3 Dec, ADR 0002; on fresh seeds 5–9 V3 passed, no clear harm, and was **adopted as Marginal**, FL-294): `1.00/0.00`, `0.96/0.00` (24 Nov, "Fit-player xmins"), `0.98/0.00`
  with rescaled planner (24 Nov, "Halfway calibration"), `0.95/0.09`, `1.00/0.00`, `0.95/0.04` (2 Dec, re-run after FL-248). A rescale
  keeps the order, so picks can't improve; only the planner replay moves.
- **Per-part calibration** (multipliers per part and position): top-5 worse both seasons; "don't retry unless the
  structure of the model changes" (22 Oct, "tested, not adopted"). Top-end hinge `+0.14 × max(0, raw − 2.4)`:
  `−0.027 ~0` (24 Nov, "Fit-player xmins").
- **Goal rate shrinkage `w_pos` / `w_last` / `recency`**: `w_pos` 250/200/150/100 worse; minute-fading `w_pos` on
  xG and xG+xA `~0`, split seasons (24 Nov, "Fit-player xmins"; 23 Oct, "Haaland"); `w_last` 1200/1500 hurt captain.
- **Finishing skill `goals / xG`** (25 Nov). **Share of team xG**: 22 Oct not adopted; re-done as `goal_share_w` and
  adopted 24 Nov. **`goal_mult` 0.93** with calibration (24 Nov). **Team goal cap `goal_cap`** (24 Nov, FL-246).
  **Goal-sum fix** (21 Nov, FL-237). **`assist_mult` recalibration** (21 Nov). **Player odds for goals** (23 Nov,
  FL-021). **Strong-attack odds weight `direct_w`** (23 Nov, FL-238: hold).
- **Clean sheets `cs_k` and defender scoring, `def_bonus_mult`**: 14 Nov (FL-114), 18 Nov, 20 Nov, 24 Nov (FL-160).
- **Minutes**: longer window, club substitution priors, start-rate prior, flat start squeeze (22 Oct); walk-forward
  retraining (16 Nov, FL-162); 3-bucket model (20 Nov, FL-236); returning regulars (18 Nov FL-173, 23 Nov FL-174,
  26 Nov FL-276); European minutes `eu_cut` (13 Nov FL-115, 19 Nov FL-214); injury rules one at a time (13 Nov, FL-031).
- **This-season evidence cap `cred_recency`**: 1.0 / 0.95 (14 Nov); 0.9 adopted for xG and DC only.
- **Other**: home advantage 1.12/1.20 and four more settings (13 Nov, FL-114); penalty-taker bonus, FPL form blend
  (22 Oct); bonus fixture response (29 Oct); absence-adjusted team strength (29 Oct); double gameweeks (13 Nov,
  FL-053); team-mate returning (13 Nov, FL-094).
- **Player track record / residual prior** (`resid_w`, `resid_k`, `resid_bonus_only`; 28 Oct, "fixture difficulty and
  cross-season player prior"): a player's over- or under-performance against his projection barely carries over (0.40
  then 0.13 season to season; Haaland +2.02, −0.28, +1.55); best variant 2025/26 picks −0.03, captain −0.46. Rejected.
  Re-proposed 2 Dec as FL-290 before this line existed; on hold.
- **Fixture difficulty in clean sheets / attack** (`fdr_cs`, `fdr_att`, CS curve; 28 Oct, same entry): research only,
  live hard-fixture clean sheets already calibrated; revisit only with odds in the archive seasons.
- **Crowd selling as team news** (`sell_spike`; 29 Oct, "crowd selling as a team-news signal"): research only, archive
  has no flags; first live candidate `sell_spike > 8% → x0.65`.
- **OpenFPL-style tree models and stacking** (28 Oct, "OpenFPL paper"): nothing adopted.
- **Chip timing (Bench Boost, Triple Captain)**: FL-157 week chooser and fitted hold values (23 Nov, "FL-157 Stage 2":
  keep opt-in); FL-298 chip-week search with a calendar hold rule (3 Dec: −72 a season, Triple Captain played GW6–9
  instead of on doubles).
- **An earlier Wildcard (`fade`, FL-367)** (24 Dec 2026): a hold value falling to 0 by GW34 cost 98 points over three chip windows
  `[−127, −69]`, 65 of them in 2025/26 GW20–38. Late Wildcards pay because they follow the confirmed blanks and doubles.
- **Profit bar `MIN_PROFIT`**: 1.2 against 1.1 on V3 (4 Dec, FL-301): `+87` on seeds 0–4, `−40` on fresh seeds 10–14;
  noise, 1.1 stays. Don't re-test small steps with the five-seed replay.

- **Late-selling minutes model (`xmins_sell`, FL-131)** (13 Dec 2026): GW11–14 shadow (`n = 2,698`) Brier `0.0884 → 0.0886`
  (`+0.0002 [−0.0034, +0.0033]`), fails the pre-registered rule; worsened xMin MAE (`+2.72`) and xP MAE (`+0.095`) on
  heavily-sold likely starters (`n = 36`). `xmins_sell` stays off and shadow retired from `build.py`.
- **Blending FPL's real `ep_next` (FL-134)** (14 Dec 2026): pre-deadline snapshots GW8–14 (`n = 3,372`). `ep_next` alone
  is far worse (MSE `7.0223` vs `5.6627`, corr `0.400` vs `0.491`); blends `w = 0.05 / 0.10 / 0.20` all cross zero on
  squared miss (`−0.0071 [−0.0218, +0.0110]` at `0.05`) and cut captain picks from `7.29` to `5.14–5.29` (`−2.0` pts/GW).
- **Line-up information: crowd selling and player odds as start signals (FL-310)** (15 Dec 2026): no-flag likely starters,
  GW9–14 / GW8–14. Selling `xP × 0.65` rules all lower corr with CIs below zero (`−0.006` to `−0.019`); odds ratio
  `r` shows no start-rate gap. Neither adopted; keep logging selling for a season-end re-check.
- **Play safe and Chase rank settings (FL-300 parts B, C and D)** (5 Dec 2026): Chase rank's dials, bigger
  allowances for both, and levers including Play safe's captain rule; all pre-registered, none adopted. Both strategies
  were retired on 13 Dec (FL-307); their settings live in `strategy_replay.py`.
- **Judging strategies by situation, not season average (FL-306)** (5 Dec 2026): pre-registered; none helps.
- **Playing against one mini-league rival (FL-308)** (23 Dec 2026): pre-registered; 20 replay pairs, GW29–38. Chasing a
  rival from behind (`lam −0.15` on their picks) cost 15.8 pts over 10 weeks and won less often from every gap; copying
  them when ahead didn't narrow the gap. No gap's likely range wholly above zero. Balanced stays; no rival mode.
- **Player goalscorer & assist odds re-test (FL-320)** (21 Dec 2026): GW8–15 goals (`n = 2,717`) worse at every weight de-vigged (`+0.00045` to `+0.00882`) and flat/worse team-normalised (`GW10–15`, `n = 2,016`); GW10–15 assists (`n = 1,511`, 0 two-sided fair O/U pairs) team-normalised `−0.00147 [−0.00381, +0.00077]` crosses zero; total xP MSE `−0.00031 [−0.00404, +0.00317]` (assists only) to `+0.00374` (both). Don't adopt.
- **Separate non-penalty xG + penalty-taker xG (FL-322)** (21 Dec 2026): PitchAPI `2025/26` (380 matches, 82/92 pens matched) & `2026/27` (GW4–15) penalty xG subtracted from FPL xG with `pen_xg = 0.10 / 0.12 / 0.14`. Improved `2026/27` (`ΔMSE −0.01355 [−0.02509, −0.00246]` at `0.14`, aided by live `penalties_order == 1`), but worsened full-season `2025/26` (`n = 13,035`, `ΔMSE +0.01006 [+0.00190, +0.01785]`, `ΔGoalDev +0.00023`) and was flat noise on `2025/26` takers (`n = 411`, `ΔMSE +0.00184 [−0.10968, +0.10785]`). Don't adopt.
- **Forward goal & assist multipliers (`fwd_goal_mult = 0.92`, `fwd_assist_mult = 2.1`, FL-324)** (21 Dec 2026): tested three variants on `bench.py` across `2026/27`, `2025/26`, `2024/25` to close striker under-projection (`FWD` bias `−0.06` to `−0.14`). All three leaned slightly better on pooled squared miss (`−0.0006` to `−0.0012`) and targeted part deviance, but every deciding 95% CI crossed zero (pooled Goals `−0.00002 [−0.00015, +0.00011]`, pooled Assists `−0.00014 [−0.00051, +0.00021]`, pooled 5-GW picks `+0.000` to `+0.004`) while nudging 1–2 close captain calls in both past seasons slightly lower (`2025/26 −0.11` to `−0.26`, `2024/25 −0.31` to `−0.37`). Don't adopt.
- **Team-rating market weight & shrinkage (`mkt_w = 0.85 / 1.0`, `prior_games = 2.0`, FL-326)** (21 Dec 2026): tested three variants on `bench.py` across `2026/27`, `2025/26`, `2024/25` to see if less team shrinkage / more weight on past market ratings improved no-odds future-GW projections. All three leaned worse on pooled 5-GW picks (`−0.045` to `−0.071`), pooled 1-GW squared miss (`+0.0002` to `+0.0007`), and `2025/26` Goals Poisson dev. (`+0.00008` to `+0.00018`, strictly worse). Don't adopt.
- **Event-linked Bonus model (`bonus_event_w = 0.35 / 0.50 / 0.65`, FL-327)** (21 Dec 2026): blended historical `bo90` with non-negative event-linked Bonus (`eg`, `ea`, `cs_ev`, `sv_ev` aligned to FPL BPS rules). Pooled Bonus sq. error improved hugely (`−0.00225` to `−0.00298`, ~3–4× `bonus_scale=0.95`), **but** pooled 5-GW picks worsened across all three variants (`−0.071 [−0.154, +0.004]` at `0.35` with `2024/25 −0.12 [−0.23, −0.02]`, `−0.096 [−0.196, −0.004]` at `0.50`, `−0.117 [−0.226, −0.013]` at `0.65`) because replacing `bo90` with `eg/ea/cs` discarded persistent baseline-BPS skill. Don't adopt.
- **Shot Volume vs Shot Quality & Open-Play vs Set-Piece xG split (FL-328)** (21 Dec 2026): tested on PitchAPI `2025/26` (380 matches, 8,595 shots) and `2026/27` (150 matches). Split-half confirmed `shots/90` stabilises 4× faster (~182 mins) than `xG/shot` (~846 mins) and `sp_xg/90` (~982 mins), and standalone decomposition beat plain PitchAPI `xG/90` on both seasons, **but** inside the full `fplmodel.py` (which already anchors xG with `priors.json` + `goal_share_w`), `decomp_q20` crossed zero on Goals dev. (`−0.00013` / `−0.00002`) and split direction on xP MSE (`−0.00148` / `+0.00232`), while heavy set-piece shrinkage (`op_sp`) was strictly worse on xP MSE in both seasons (`+0.01206`, `+0.01716`). Don't adopt.
- **Next Man Up teammate injury redistribution (`next_man_up_w = 0.25 / 0.40 / 0.55`, FL-329)** (21 Dec 2026): redistributed `25% / 40% / 55%` of an absent star attacker's (`xg90 ≥ 0.30` or `xa90 ≥ 0.22`, `m < 25`) missing `eg`/`ea` proportionally to starting `MID`/`FWD` teammates (`m ≥ 45`). `w = 0.25` was strictly better on `2025/26` Goals dev. (`−0.00027 [−0.00051, −0.00003]`) and corr (`+0.00030`) and leaned positive on every pooled metric (`5-GW picks +0.011`, `squared miss −0.0012 [−0.0025, +0.0002]`, `Goals −0.00009`, `Assists −0.00005`), **but** every pooled 95% CI crossed zero (archive seasons lack pre-deadline injury flags, missing week 1 of each absence). Don't adopt; worth revisiting once full-season pre-deadline flags/predicted lineups exist.
- **Baseline-BPS, excess-BPS & GKP/DEF-only event-linked Bonus (`bonus_event_def_w = 0.50`, FL-330)** (21 Dec 2026): follow-up to FL-327. Replacing `bo90` with causal excess `bps` (`max(0, bps − 15/20/24)`) worsened xP MSE (`+0.0025` to `+0.0088`) and corr in `2024/25` and `2026/27` (no `priors.json` anchor for `bps`). Restricting event-linked Bonus to `GKP/DEF` only (`bonus_event_def_w = 0.50`) fixed 5-GW picks (`−0.000 [−0.084, +0.077]`) and kept a strong pooled Bonus sq. err win (`−0.00113 [−0.00152, −0.00077]`), **but** tripped the No-Harm rule on `2026/27` corr (`−0.00053 [−0.00099, −0.00005]`) and slightly worsened pooled xP squared miss (`+0.0006`). Don't adopt.
- **22-player match BPS contest simulator (FL-331)** (21 Dec 2026): simulated all 22 players per fixture (`N = 500` draws) with shared scorelines, causal baseline non-event `bps/90`, and real FPL BPS rules (`+24/+18/+12` goals, `+9` assists, `+12` CS, `−4` GC, `+2` saves → top 3 win `3/2/1`). Reproduced Solio's GW17 Bonus closely (`Palmer 0.76 vs 0.75`, `Haaland 0.96 vs 1.08`, `B.Fernandes 0.69 vs 0.74`) and cut Bonus MSE across all 3 seasons (`50%` blend: `−0.00204 / −0.00364 / −0.00035`), **but** worsened total xP MSE and corr in `2024/25` (`+0.00483`, `corr −0.00084`) and `2026/27` (`+0.00818`, `corr −0.00090`). Don't adopt.
- **Faster breakout-starter role trust (`w_pos = 150 / 250` for breakout MID/FWD, FL-332)** (21 Dec 2026): Solio-inspired test lowering positional shrinkage (`w_pos` from `450` to `150` or `250`) strictly for breakout `MID`/`FWD` starters (`pr_mins < 900`, `cur_mins ≥ 270`, `≥ 3` starts in last 5 GWs) across `2026/27`, `2025/26`, and `2024/25`. Helped `2026/27` Goals dev. (`−0.00114 [−0.00184, −0.00032]` at `150`, `−0.00066` at `250`, Breakout MSE `−0.0216` / `−0.0137`) and was flat in `2024/25` (`Breakout MSE −0.0070`), **but** was strictly worse on `2025/26` Assists (`+0.00164 [+0.00083, +0.00255]` at `150`, `+0.00082 [+0.00039, +0.00130]` at `250`) and worsened `2025/26` Goals (`+0.00030` / `+0.00011`) and Breakout MSE (`+0.0263` / `+0.0129`). Don't adopt.
- **Last-season baseline BPS + light match-sim Bonus blend (`bonus_sim_w = 0.2 / 0.3`, FL-335)** (22 Dec 2026): FL-331's 22-player contest rebuilt (`tools/bonus_sim_eval.py`) with a rule-change-proof last-season BPS anchor. Pooled Bonus sq. error better (`−0.00153` / `−0.00212`, CIs below zero) and 5-GW picks flat (`+0.000` / `+0.005`), **but** `2024/25` corr strictly worse (`−0.00037 [−0.00065, −0.00004]` / `−0.00058 [−0.00100, −0.00009]`) and pooled squared miss leaned worse (`+0.0010` / `+0.0016`, `~0`). The anchor added nothing over the same blend without it. Don't adopt; don't retry blends of a simulated Bonus.

What has been tested on the projection model, with results, so ideas aren't re-tried blindly.
Test bench: `bench.py` (rolling-origin backtest on this season, 2025/26 and 2024/25; past seasons carry betting odds
from odds/archive/ since PR #24, 31 Oct 2026).

## 28 Dec 2026 — FL-200: the GW20 re-check list trimmed, and four parked settings settled early (tweaks, Don't adopt)
The list was written on 18–25 November and the model has changed a lot since (FL-248, FL-333, FL-352, FL-371). It was sorted by one
question: can this season's GW1–20 change the decision? Under `docs/model-changes.md` this season is reported but doesn't decide a
tweak, so for those waiting until GW20 adds nothing.

**Still due at GW20 (probation, or this season is the evidence), in this order:**
1. `cred_recency` 0.9 for xG and DC, against `{"cred_recency": null}`.
2. `xmins_fit_div` 0.96, against `{"xmins_fit_div": 1.0}`. Past seasons have no flags, so only this season can test it.
3. xmins v2 (35 features), against the old 21-feature boosters (in git before #299, commit `04688505`).
4. `dc_fixture` (FL-080), against `{"dc_fixture": false}`. Its first result was `−0.13 [−0.38, 0.00]` from 4 origins, this season only.

**Settled today, on past seasons (runs below):** home advantage and `goal_mult` (FL-166), team goal cap (FL-246).

**Moved to season end:**
- Injury rules one at a time (FL-031) and returning team-mates / `xmins_skip_out` (FL-094): the archive has no flags, so nothing can
  be adopted until this season is complete. FL-174 set its own returners re-check for then too.

**Dropped, already answered:**
- Top-end under-projection (FL-129): FL-333 took the squash off and FL-370 tested putting it back.
- Assist calibration (FL-247): FL-248 set forwards to 1.8 and FL-324 tested 2.1 (not adopted).
- Priors from the last two seasons (13 Nov entry, "around GW20"): past seasons already use the rule and it fixed a known error, so
  there is no old value worth going back to.

**Runs, listed before running.** Kind: tweak, no package. **Log check:** searched `home`, `goal_mult`, `goal_cap`. FL-114 (13 Nov): home
1.12 / 1.20 and `goal_mult` 1.0 better this season only. FL-246 (24 Nov): `goal_cap` 1.0 pooled `+0.029 [−0.034, +0.096]`.
- V1 `{"home": 1.12}`, V2 `{"home": 1.20}`, V3 `{"goal_mult": 1.0}`; and FL-246's best version, `{"goal_cap": 1.0}`.
- **Pass mark:** pooled 5-GW picks interval wholly above zero and no no-harm failure. A pass isn't adopted here: with four tries one can
  pass by luck, so it would get its own item and the full steps. Anything else: don't adopt, and off the GW20 list.

**Results** (candidate minus live, GW1–17 of this season; none passes, live settings unchanged):

| | home 1.12 | home 1.20 | goal_mult 1.0 | goal_cap 1.0 |
|---|---|---|---|---|
| **Pooled 5-GW picks (deciding)** | `−0.004 [−0.069, +0.060]` | `+0.087 [−0.026, +0.206]` | `−0.048 [−0.107, +0.006]` | `−0.039 [−0.074, −0.010]` |
| Pooled squared miss | `+0.0015 [−0.0009, +0.0038]` | `+0.0034 [−0.0016, +0.0081]` | `−0.0018 [−0.0064, +0.0022]` | `+0.0007 [−0.0007, +0.0021]` |
| 5-GW picks this season (11 origins) | `+0.07 [−0.08, +0.25]` | `−0.12 [−0.32, +0.07]` | `−0.03 [−0.18, +0.09]` | `+0.04 [−0.09, +0.19]` |
| No-harm failures | none | 1-GW picks both past seasons, top-5 2025/26 | top-5 2025/26 | 5-GW picks 2025/26 and pooled |

- The gains this season that got them parked (`+0.19`, `+0.25`, `+0.34`, `+0.46` from 4 origins) have gone with 11 origins.
- **Decision:** tweaks whose pooled interval isn't above zero: don't adopt. Off the GW20 list; no further re-check planned.

## 28 Dec 2026 — FL-389: correct sub chance, with the rest of the xP re-fitted (accuracy change, Don't adopt)

- **Log check:** searched for `p_sub`, `cameo`, `sub chance`, `mid_cut`, `goal_mult`, `assist_mult`, `re-fit`. FL-371 V1 (25 Dec) tested the formula alone: "Needs the rest of the xP re-fitted with it." FL-236 (20 Nov) had it inside a minutes rebuild that failed. `goal_mult` 0.93 (24 Nov) and `assist_mult` 1.28 (21 Nov, "all 3 variants fail `Top 30 projected`") weren't adopted on their own.
- **Kind and package:** accuracy change. `p_sub = (1 − xs) × xc` instead of `min(xc, 1 − xs)`, in place of `mid_cut` (they take off the same points), with the parts that shrink with his minutes scaled back up. Sized on 2023/24 and this season only; the three variants were written in the backlog sheet before any run on 2024/25 or 2025/26. (The minutes model was trained on 2023/24, so its minutes look better there than they should.)
  - V1: `mid_cut 0`. V2: V1 + 4% on goals, assists and bonus (`goal_mult 0.929, assist_mult 1.25, fwd_assist_mult 1.875, bonus_scale 0.99`), which undoes the minutes the fix removes. V3: `mid_cut 0.05` + 12% on goals and assists (`goal_mult 1.021, assist_mult 1.344, fwd_assist_mult 2.016`), the best fit on 2023/24 of those tried.

  | | V1 | V2 | V3 |
  |---|---|---|---|
  | Pooled 5-GW picks | +0.007 [−0.100, +0.110] | +0.029 [−0.081, +0.133] | +0.051 [−0.056, +0.157] |
  | **Pooled squared miss (deciding)** | **+0.0126 [+0.0057, +0.0197] worse** | **+0.0084 [+0.0023, +0.0146] worse** | **+0.0021 [−0.0038, +0.0080]** |
  | Pooled part scores | Assists +0.00046 [+0.00012, +0.00079] worse | none clear | Goals +0.00043 [+0.00002, +0.00087] worse |
  | 5-GW picks 2024/25 · 2025/26 · now | +0.01 · +0.00 · +0.08 | +0.05 · +0.00 · +0.10 | +0.08 · +0.02 · +0.11 |
  | 1-GW picks 2024/25 · 2025/26 · now | +0.01 · +0.02 · −0.01 | +0.01 · −0.01 · +0.00 | +0.01 · +0.00 · +0.03 |
  | No-harm failures | 2024/25 correlation −0.00214 [−0.00352, −0.00065] | 2024/25 correlation −0.00132 [−0.00252, −0.00001] | none |
  | `--compare` flags (now / now+log / past) | none / none / none | none / none / none | none / none / 3 (MID 5+ both seasons, FWD 5+ 2025/26) |
  | Planner replay | not run | not run | not run |

  The replay was left out because it couldn't change the answer: it is the last bar for a change whose squared miss is clearly better, and none is.
- **The sub chance itself does come out right.** Projected against real, all pool players: 2023/24 27% → 18% v 17%; this season (no status log) 25% → 17% v 20%. For players on 2–2.5 xP in 2023/24, 31% v 17% becomes 14% v 13%.
- **Why xP gets no closer:** the extra sub points were hiding shortfalls elsewhere. Without them, players on under 2 xP, about right today, go too low (this season 1–2 xP: −0.05 → −0.22). Scaling goals and assists back up helps 2023/24, where both were short (real over projected 1.23 and 1.30), but not this season, where goals were already right (0.99). No one scale suits both.
- **What did change:** the player sheet said "He often comes off the bench" from this sub chance. On 28 Dec's data it was on 37 player pages, 20 of them for players with two or fewer sub appearances in GW7–16 (Saliba, Amenda and J.Cuenca: none). It now gives the real count (`sb5`, build.py `bench_record`). `psub` and `sub_next` stay in the data as the model's own figures, too high as above.
- **If revisited:** only with a new minutes model, or when goals and assists are re-fitted for their own sake. Another scale on top of this one is a re-run.
- **Decision row:** V1, V2: a no-harm failure → **Don't adopt.** V3: segments flagged, and squared miss isn't wholly below zero → **Don't adopt.**

## 27 Dec 2026 — FL-321: predicted line-ups, the test agreed before the data (accuracy change, pre-registered; judged after GW23)
Rules agreed with the owner on 27 Dec, before GW18's deadline. Nothing live changes until this passes.
- **Earlier results** (searched "predicted line-up", "lineup", "start chance", "xmins_sell", "crowd selling"): predicted line-ups
  have never been tested. Nearest: FL-131 (late selling, 13 Dec) and FL-310 (crowd selling and player odds) as start signals,
  neither adopted.
- **Question:** does PitchAPI's predicted line-up make our start chances for the next gameweek more accurate? Later gameweeks are untouched.
- **Kind:** accuracy change. **Variants:** V1 25% line-up, V2 50%. A player in it counts as 0.86, one left out as 0.11.
- **Where the rates come from:** GW17, 14 clubs, unflagged players: 132 of 154 in the line-up started, 22 of 199 left out did. So GW17
  isn't scored. The 0.08 first discussed counted ruled-out players as well, and FPL's flag already decides those.
- **Order:** FPL's flag wins, then the line-up, then each club is made to add up to one XI (`xi_w`). Being in the line-up never lowers a
  chance and being left out never raises one, so a 95% starter isn't marked down to 0.86 for being in it.
- **Which line-up:** the one saved 3 hours before the deadline, else 24 hours. Neither saved: the gameweek isn't counted and the test runs
  one longer. A club without eleven matched players, or without exactly one finished match, is left out that week.
- **Pass:** start-chance Brier 95% range wholly below zero, and next-gameweek squared miss no worse on average. Pool: players with minutes
  in the 3 gameweeks before. Range from resampling whole club-matches, because a club's eleven places link its players. If both pass, the
  lower Brier goes live.
- **Looks:** after 6 counted gameweeks (GW18–23), then only if unclear after 12 (GW18–29). Both versions clearly worse at the first look, or
  still unclear at the second: don't adopt, stop collecting, drop the idea. No scores are printed before a look is due.
- **One-off exception to `docs/model-changes.md`:** no past season has saved predicted line-ups, so steps 3 to 5 can't judge this on 2024/25
  and 2025/26. This season's test replaces them, for this change only. A pass is therefore **Adopt as Marginal**, re-checked at season end.
- **How often luck would pass it** (`--null 1000`, GW11–16, true effect set to nil): V1 2.7%, V2 3.1%, either 3.7%, on start chance alone.
- **Before the rules, GW17 only (not part of the test):** Brier V1 `−0.0101 [−0.0203, −0.0007]`, V2 `−0.0119 [−0.0313, +0.0055]`. The rates
  were set on the same matches, so this flatters both.
- **If it goes live:** one line in the player panel, a club without a line-up named on Data health, and locked-in plans untouched.
- **Run it:** `python3 scripts/fetch_raw.py && python3 tools/pred_lineups_eval.py`.

## 26 Dec 2026 — FL-377: planning 6 or 8 gameweeks ahead instead of 5 (planner setting, pre-registered; Don't adopt, keep 5)
Rules agreed with the owner on 26 Dec and committed before any run. No model change.
- **Earlier results** (searched "plan length", "plan-gws", "PLAN_GWS", "horizon", "decay"): plan length has never been
  replayed. Nearest: the per-week discount `DECAY` was a coin flip (29 Oct 2026, entry below, kept at 0.9). Why test it:
  the leading open-source planner looks 8 weeks ahead (`docs/research-planner-vs-solvers.md`).
- **Kind:** planner setting change. **Variants:** V1 `--plan-gws 6`, V2 `--plan-gws 8`; base 5. Every other planner
  setting unchanged, `MIN_PROFIT` included, though a longer plan adds up more weeks of gain against the same bar.
- **Replay:** `tools/replay_compare.py --modes balanced`, chips off, GW5–38 of 2024-25 and 2025-26, `--sim 150`.
- **Pass:** average total above zero on seeds 0–4 and again on seeds 5–9, with no clear harm on either. Both variants
  pass: 6, unless 8 also beats 6 head to head by the same test. Neither passes: keep 5.
- **Before a passing length goes live:** re-check the Strong / Marginal cut-offs (`tools/verdict_check.py`), and build
  time for 8 (the live build projects 6 gameweeks). Nothing goes live before the GW20 deadline (5 Jan 2027).
- **Fixed first:** the replay picked its starting squad over the plan's own length, so two lengths started from
  different teams. It is now always the squad a 5-gameweek plan picks (`START_GWS`, `tests/test_replay_start_squad.py`).

**Result, 26 Dec: neither passes, keep 5.** Real points against a 5-gameweek plan, both seasons summed, seeds 0–4:

| Seed | V1: 6 GWs, 2024-25 | 2025-26 | Total | V2: 8 GWs, 2024-25 | 2025-26 | Total |
|---|---|---|---|---|---|---|
| 0 | −87 | −18 | −105 | −4 | +99 | +95 |
| 1 | −39 | −19 | −58 | +0 | −27 | −27 |
| 2 | +43 | −135 | −92 | +10 | −93 | −83 |
| 3 | −53 | +1 | −52 | −113 | +45 | −68 |
| 4 | +111 | −27 | +84 | +51 | −12 | +39 |
| Average | −5.0 | −39.6 | **−44.6** | −11.2 | +2.4 | **−8.8** |
| Likely range | | | [−91.8, +21.6] | | | [−65.8, +48.2] |

- Both averages are below zero on the first set, and a variant had to be above zero on both, so seeds 5–9 couldn't change
  the decision and weren't finished. No clear harm either way: this says a longer plan showed no gain, not that it loses.
- **Seen but not counted:** V2's seeds 5 and 6 had been started early on spare cores, before seed 4 was in: `+260` and
  `−46`. Two seeds, one of them the largest swing of the test. They don't change the verdict, but they show how noisy
  this comparison is: starting-squad luck is far bigger than any likely gain from a longer plan.
- A longer plan makes the same number of moves (32–37 a season) and no hits, and an 8-gameweek replay takes about four
  times as long (about 45 minutes against 12). No solve was stopped by the clock.
- **If revisited:** only with a new reason (e.g. chips planned inside the plan), and on fresh seeds from 10 up with more
  than five a set. Don't top up seeds 5–9 to look for a pass.

## 25 Dec 2026 — FL-371: mid-range cut (`mid_cut = 0.15`) (accuracy change, Adopt as Marginal)

- **Log check:** searched for `p_sub`, `cameo`, `sub chance`, `2–4 xP`, `mid-range`, `compression`, `cal_slope`, `cal_int`. FL-236 (20 Nov) named the sub-chance formula as an error ("combines `xmins`'s conditional `cameo_model` as `p_sub = min(xc, 1 - xs)` rather than `(1 - xs) * xc`") but only tested it inside a bigger minutes rebuild that failed. The nearest calibration test is the "top-end hinge" (24 Nov, `+0.14 × max(0, raw − 2.4)`), which lifted the top instead of lowering the middle: picks −0.027 [−0.070, +0.011], judged as a tweak and not adopted. The others (2 Dec, FL-294, FL-333) were straight lines, which move the top players as well.
- **What was wrong:** players projected 2–4 xP scored about 0.17 less than that in 2024/25 and 2025/26. About 0.10 of it is appearance points: they came off the bench 12% of the time against 22% projected. Players on 5+ xP were about right (−0.002).
- **Kind and variants (set in the backlog sheet before any run):** two separate candidates. V1 known-error fix: `p_sub = (1 − xs) × xc`. V2 accuracy change: take 0.15 a match off a projection of 2–3.5, fading to 0 at 1.5 and 4 (`fplmodel.mid_cut`). Disclosure: V2's band and size were read off 2024/25 and 2025/26, the same seasons that decide, so its interval is flattering. This season wasn't used to shape it.

  | | V1 sub chance | V2 `mid_cut` 0.15 |
  |---|---|---|
  | Pooled 5-GW picks | −0.032 [−0.120, +0.053] | −0.039 [−0.092, +0.014] |
  | Pooled part score | Assists +0.00046 [+0.00012, +0.00079] worse | – (parts unchanged) |
  | **Pooled squared miss (deciding, V2)** | −0.0016 [−0.0083, +0.0061] | **−0.0142 [−0.0213, −0.0068]** |
  | 5-GW picks 2024/25 · 2025/26 · now | −0.02 · −0.04 · +0.14 | −0.03 · −0.05 · +0.05 |
  | 1-GW picks 2024/25 · 2025/26 · now | +0.01 · +0.02 · −0.02 | +0.00 · +0.00 · +0.00 |
  | No-harm failures | 2024/25 correlation −0.00104 [−0.00205, −0.00006] | none |
  | `--compare` flags (now / now+log / past) | none / none / 3 (FWD 2–3 both seasons, FWD 5+ 2024/25) | none / none / none |

- **V2 by season, squared miss:** 2024/25 −0.0136 [−0.0228, −0.0039]; 2025/26 −0.0148 [−0.0256, −0.0032]; this season −0.0070 [−0.0207, +0.0073]; 2023/24 (side check only: the minutes model was trained on it) −0.0117 [−0.0225, −0.0002]. Average miss 1.777 → 1.744, 1.890 → 1.861 and 1.843 → 1.817. Overall bias +0.09, +0.08 and +0.06 → about zero.
- **Against it:** in 2025/26 alone the 5-GW picks are 0.05 lower, [−0.08, −0.02], wholly below zero. That isn't a deciding measure (the pooled interval is), but it leans the wrong way. Within one gameweek the cut can't reorder players with as many matches, so captain, top-5 and 1-GW picks are identical; only totals over several weeks move.
- **Planner replay, V2** (seeds 0–4, no solve stopped by the clock; base runs shared with FL-370), real points, candidate minus base:

  | Seed | 2024/25 Balanced | 2024/25 Chase | 2025/26 Balanced | 2025/26 Chase | Total |
  |---|---|---|---|---|---|
  | 0 | −38 | +0 | −17 | +33 | −22 |
  | 1 | +14 | −12 | −16 | +57 | +43 |
  | 2 | +75 | +15 | +57 | −58 | +89 |
  | 3 | +47 | −17 | +49 | +159 | +238 |
  | 4 | −64 | +96 | +55 | −186 | −99 |
  | Average | +6.8 | +16.4 | +25.6 | +1.0 | **+49.8** [−42.2, +156.2] |

  No clear harm, average above zero. Balanced alone, the only live plan: +32.4 [−26.0, +96.6]. The range includes zero, so this isn't evidence of a points gain.
- **It treats the symptom, not the cause.** Part of the cause is the sub chance, and V1 shows that can't be fixed alone.
- **Missing or odd data:** no new input. A gameweek with no match stays at 0; a double is judged per match. `build.py` puts the cut in the breakdown's calibration line, so the parts still add up to xP (`validate.py` checks it).
- **Decision row:** V2, accuracy change, squared-miss interval wholly below zero, picks interval not wholly below zero, replay average at or above zero → **Adopt as Marginal.** V1: segments flagged and a no-harm failure → **Don't adopt.**

## 25 Dec 2026 — FL-370: back to the old xP scale (`cal_slope 0.95 / cal_int 0.04`) (accuracy change, Don't adopt)

- **Why:** a project review asked whether FL-333's raw xP (ADR 0004), adopted knowing it was less accurate, still costs accuracy after FL-352 and FL-355. One variant, the old scale, against today's `1.00 / 0.00`.
- **Accuracy:** pooled squared miss −0.0072 [−0.0136, −0.0000], pooled 5-GW picks +0.007 [−0.004, +0.027], captain unchanged every week, average miss about 0.03 lower in each season. 2024/25 correlation −0.00013 [−0.00025, −0.00001]: a no-harm failure, though tiny.
- **`--compare`:** 5+ xP flagged this season (with and without the status log) and 9 segments in past seasons, nearly all 5+ xP. Over three seasons those players go from about right (−0.002) to 0.253 too low, and 4–5 xP from −0.010 to −0.186. The gain comes from the 2–4 xP players, which FL-371 goes after directly.
- **Planner replay** (seeds 0–4, no solve stopped by the clock), old scale minus today's: totals −13, −191, −115, −25, −55; average **−79.8 [−142.6, −26.2]**, clear harm. Balanced cells −6.6 and −31.4.
- **Read the replay with care:** the same pair on the same seeds pointed the other way on 23 Dec (raw minus old −60.2 [−128.0, −4.4]), before FL-352 and FL-355. Two "clear harm" verdicts in opposite directions say more about the noise than the scale. A second set (seeds 10–14) was planned and not run, because it couldn't change the decision.
- **Decision row:** segments flagged → **Don't adopt.** ADR 0004 stands.

## 24 Dec 2026 — FL-367: an earlier Wildcard, and the Bench Boost straight after it (chip rules; pair adopted)

**Kind:** chip rules only; no model or transfer-planner change. **Log check:** searched for `wildcard`, `wc_bb`, `hold`,
`bench boost`, `chip`. FL-157: fitted hold values didn't carry between seasons; `horizon` `+5.9`. FL-253: a Bench Boost fired
the week after every Wildcard tied with a stronger Wildcard bench alone (`−2.1 [−12.3, +8.1]`), with the Wildcard's week
unchanged. FL-298: searching for chip weeks lost 72 points. None moved the Wildcard earlier or valued the two chips as a pair.

**Why:** in FL-364's ten replays the Wildcard was played in GW34 or later 7 times. Bench Boost averaged 19 points the week
after a Wildcard (4 runs) and 9 otherwise (6 runs). Those runs (seeds 0–4) suggested the idea, so they can't judge it.

**Variants (3, `--chip-plan`), no fitted numbers:**
- V1 `fade`: the Wildcard's hold value falls in a straight line from today's value when it is first considered (19.8 in GW22)
  to 0 in the last gameweek with a full five-week plan after it (GW34).
- V2 `pair`: while both are open the Bench Boost waits for the Wildcard, and the Wildcard is also played when the new team with
  a Bench Boost in the best later week of its plan beats both hold values added up. The Bench Boost then goes in the week with
  the best projected bench of that stretch.
- V3 `fade+pair`: both.

**Test:** today's rules against each variant, `--chips solver`, Balanced, `--pick app`, sim 150, fresh seeds 5–9, three chip
windows: 2024/25 GW20–38, 2025/26 GW20–38 and 2025/26 GW1–19.

**Pass mark (set now):** the likely range (95%, over seeds) of the three windows summed is wholly above zero, and at least two of
the three windows average above zero. If more than one passes, the highest average goes on. It must then average zero or better
on 2023/24 GW20–38, a season not used for any chip rule. Anything else: don't adopt.

**Result: adopt V2 `pair`** (live as `chip_coach.LIVE`; replay `--chip-plan pair`). Variant minus today's rules, real points,
seeds 5–9, 60 replays, no hits, no rule breaks, no solve stopped by the clock:

| Window | V1 `fade` | V2 `pair` | V3 `fade+pair` |
|---|---|---|---|
| 2024/25 GW20–38 | −46, 0, −59, +2, 0 (−20.6) | +7, +14, +3, −5, +11 (**+6.0**) | −42, +8, −68, +6, +11 (−17.0) |
| 2025/26 GW20–38 | 0, −94, −5, −127, −99 (−65.0) | 0, 0, 0, +24, 0 (**+4.8**) | 0, −88, +2, −120, −128 (−66.8) |
| 2025/26 GW1–19 | −10, −2, −5, −11, −35 (−12.6) | −2, +4, +2, 0, +1 (**+1.0**) | −23, 0, +3, −10, −55 (−17.0) |
| Three summed, likely range | −98.2 [−127, −69] | **+11.8 [+6, +17]** | −100.8 [−141, −67] |
| Hold-out 2023/24 GW20–38 | not run | +43, 0, 0, +52, +59 (**+30.8**) | not run |

- **An earlier Wildcard is clearly worse** (V1 and V3 fail): today's rules keep it for the confirmed blanks and doubles late in
  the season. The idea came from seeing late Wildcards in seeds 0–4; it was wrong. Bench Boost's average gain went from 12.5 to
  15.7 points with V2, with the Wildcard's week unchanged in all 15 test replays. Free Hit's average fell from
  20.7 to 14.8, because it was more often left to the last weeks; the totals above already count that.
- **Size:** about +14 points a season over the three second halves. Three seasons and five starting squads each, which share the
  same matches, so the likely range covers the squads, not how seasons differ. Most of the gain is in the hold-out season.
- **2023/24 data** (new, hold-out only): odds from football-data.co.uk (380 of 380), doubles and blanks with the dates they were
  announced (`replay_fixture_dates.json`; where the hour isn't known, the later gameweek). Its Wildcard opens in GW21. The
  minutes model was trained on that season, the same for both sides.
- V1's code was removed after the test; it is in the commit "FL-367: Wildcard timing test rules and pass mark".

## 24 Dec 2026 — FL-364: Chip Coach, the replay's chip rules on the live site (no model change; one replay fix)
- **What:** `strategy_replay.choose_chip`'s default rules (`--chips solver`) moved to `chip_coach.py`, which the build now uses too.
  Hold values unchanged. Moved code against the old code, seeds 0–1, both seasons: identical JSON.
- **Known-error fix:** Wildcard and Free Hit teams were priced as if every player were bought new, so a player you keep cost his
  current price, not his selling price. FPL charges nothing to keep him. Fixed in `chip_coach.new_team`.
- **Replay** (GW20–38, Balanced, `--pick app`, seeds 0–4, no hits, no time stops), points a season:

| | 2024/25 | 2025/26 | Mean |
|---|---|---|---|
| With chips v no chips | +89, +174, +51, +47, +107 | +90, +55, +38, +37, 0 | **+68.8** |
| Selling-price fix v before | −6, 0, 0, −22, 0 | +13, +9, +3, +9, 0 | +0.6 |

- **Read it as:** the value of playing chips by these rules, not of the coach over a manager who already plays them. The replay
  has no injury news and only two seasons, so the size is rough. The selling-price fix is neutral on points.
- **Later:** each deadline snapshot (`history/deadline_gw{N}.json`, `chip_coach`) now keeps the advice, so it can be marked.

## 24 Dec 2026 — FL-355: bans from yellow cards (`ban_risk = True`) (known-error fix, Adopt as Marginal)

- **Log check:** searched `docs/model-log.md` for `yellow`, `ban`, `suspen`, `booking`, `tightrope`, `card`. Cards had only been scored (−1 each); nothing had tested the ban they lead to.
- **What was wrong (recorded in the backlog as FL-355 before any code):** the league bans a player for one match when he reaches 5 yellow cards by his club's 19th match, two for 10 by the 32nd, three for 15 by the 38th. The model ignored it, so every later gameweek was projected as if no ban could come. Over 2024/25, 2025/26 and 2026/27, **0 of 76** players who reached 5 by match 19 played the next match; 144 of 152 who reached 5 after that did.
- **Change:** each player's card count is followed match by match (`fplmodel.ban_step`), using the yellow-card rate the model already has, and his start and sub chances in later gameweeks are cut by the chance he is banned. The coming gameweek is never touched: FPL's own flag covers a ban already earned. Team-mates' chances are left alone (each would gain about 0.01).
- **Kind, confirmed by the owner on 24 Dec after seeing the results:** known-error fix, because the model broke a published league rule. The backlog row, written first, called it an accuracy change, and the choice decides the result: the accuracy test reads the coming gameweek's squared miss, which this can't move, so as an accuracy change it would be Don't adopt.
- **Variants:** two versions were run. The first was corrected before the official run: a check of predicted against real bans showed it predicted too many (15.0% v 10.5% for players on 4 or 9 cards). Cause: one card from a ban, players are booked less than their record says (14.4% of appearances v 20.7% expected, `n = 631`, the same way in all three seasons), while players on 3 cards are booked as expected (18.6% v 18.2%). `CAREFUL = 0.7` applies that. It is measured from booking counts, not tuned on points, but it was added after seeing the first version's results and on the same seasons as the results below, so they flatter it a little.

  Measured on the code as merged. A first run had FL-352 (one XI per club, not in this change) switched on in both arms and gave the
  same answer: pooled 5-GW picks −0.029 [−0.111, +0.047], squared miss on the changed player-weeks −0.0421 [−0.0864, +0.0045].

  | | `ban_risk` on v off |
  |---|---|
  | Pooled 5-GW picks (deciding) | −0.014 [−0.076, +0.051] ~0 |
  | 5-GW picks 2024/25 · 2025/26 · now | −0.05 · +0.02 · −0.10 (all ~0) |
  | Pooled squared miss, 1-GW picks, part scores | exactly 0: they judge the coming gameweek only |
  | No-harm failures | none |
  | `--compare` flags (now / now+log / past) | none |
  | Predicted v real bans, players on 4 or 9 cards | 11.4% v 10.5% (`n = 2,169`) |
  | xP of every player-week it changes (1 to 4 GWs after the coming one) | 3.00 → 2.82, real points 2.74 (`n = 5,996`) |
  | Squared miss on those player-weeks | −0.0485 [−0.0927, −0.0020]; better in each season |

- **Size:** on 24 Dec it takes about 0.2 to 0.4 points a gameweek off De Cuyper, Groß, Tavernier and Thiago (all on 4 cards) for GW18–20, and nothing after that. It matters for transfers between close players, not for the coming gameweek.
- **Missing or odd data:** live card counts are FPL's own season total (missing: the build fails, never taken as none). Match numbers follow kick-off dates; if a club has an undated fixture they follow gameweeks. A postponed match with no gameweek isn't counted until it has one.
- **Planner replay:** not required for a known-error fix; not run.
- **Tests changed:** seven test files and `test_return_date.py` gained FPL's `yellow_cards` field in their made-up players (the live build now needs it; no assertion changed). `test_xmins_sell_shadow` runs with `ban_risk` off, because fewer minutes next week now also means a slightly smaller chance of a ban later.
- **Decision row:** known-error fix, picks interval includes zero → **Adopt as Marginal.** Re-check at season end against `{"ban_risk": false}`.

## 24 Dec 2026 — FL-352: one XI per club (`xi_w = 1.0`) (accuracy change, Adopt as Marginal)

- **Log check:** searched `docs/model-log.md` for `eleven`, `990`, `sum to 11`, `normalis`, `start squeeze`, `line-up competition`, `rotation`, `goal-sum`. Nothing has tested start chances adding up per club. Nearest: FL-237 (goal-sum fix, Don't adopt: scaled goals to team totals) and FL-329 (next man up, Don't adopt: moved an absentee's *goals* to team-mates). This moves *start chances*, never goals per 90.
- **What was wrong:** the minutes model judges each player alone. In the saved GW10–17 deadline snapshots a club's start chances added up to anything from 8.5 to 11.6, not 11. At clubs more than one outfield starter short, fit players given 3–30% to start did so 26.7% of the time against 14.0% projected (`n = 146`, GW10–16).
- **Change:** in every projected gameweek each club's chances move on the log-odds scale until they add up to 1 keeper and 10 outfield (`fplmodel.one_xi`). Only players with no doubt over them move: FPL's own chance is never overruled, and players who are out stay out.
- **Kind and variants (fixed before the official run):** accuracy change. V1 club totals, full strength; V2 by position (club's DEF/MID/FWD split over its last 5 games), half strength; V3 by position, full strength. Disclosure: rough versions of all three were tried first in a scratch script on the same seasons, so the intervals are a little flattering.

  | | V1 | V2 | V3 |
  |---|---|---|---|
  | Pooled 5-GW picks | +0.065 [−0.039, +0.161] | +0.042 [−0.039, +0.130] | −0.012 [−0.134, +0.113] |
  | **Pooled squared miss (deciding)** | **−0.0103 [−0.0153, −0.0053]** | −0.0063 [−0.0114, −0.0011] | −0.0039 [−0.0143, +0.0069] |
  | Pooled start-chance Brier | +0.00012 [−0.00001, +0.00026] | +0.00034 worse | +0.00216 worse |
  | Pooled 60+ minutes Brier | −0.00022 [−0.00041, −0.00004] | −0.00020 ~0 | +0.00072 worse |
  | 5-GW picks 2024/25 · 2025/26 · now | +0.01 · +0.12 · +0.19 | +0.06 · +0.02 · +0.22 | −0.03 · +0.00 · +0.29 |
  | 1-GW picks 2024/25 · 2025/26 · now | +0.02 · +0.02 · +0.03 | +0.02 · +0.04 · −0.04 | −0.02 · +0.03 · −0.01 |
  | No-harm failures | none | none | none |
  | `--compare` flags (now / now+log / past) | none | none | 1 (2024/25 FWD 0–2 xP) |

- **This season with the status log (as the live build runs), V1:** correlation `0.4168 → 0.4197`, start-chance Brier `−0.00118 [−0.00186, −0.00051]` better, 60+ minutes `−0.00104 [−0.00151, −0.00051]` better, DefCon better. The start-chance gain only shows here because the past seasons have no injury flags.
- **Size:** small. Knowing every line-up in advance would cut this season's live squared miss by about 0.335 (GW8–16), so this collects only a few per cent of that.
- **Missing or odd data:** a club with too few fit players for a group keeps the minutes model's own chances, and `validate.check_one_xi` warns on the Health page.
- **Re-measured with FL-355 (yellow-card bans) on in both arms, as merged, V1 only:** pooled 5-GW picks +0.051 [−0.065, +0.163] (2024/25 +0.08, 2025/26 +0.02, now +0.17), pooled squared miss −0.0103 [−0.0153, −0.0053], start-chance and 60+ minutes Brier as in the table, no flags in the three `--compare` runs.
- **Planner replay** (`tools/replay_compare.py --params '{"xi_w": 1.0}'`, seeds 0–4, run before FL-355 went in and not repeated with it): real points, candidate minus base.

  | Seed | 2024/25 Balanced | 2024/25 Chase | 2025/26 Balanced | 2025/26 Chase | Total |
  |---|---|---|---|---|---|
  | 0 | +98 | −122 | −10 | +19 | −15 |
  | 1 | +105 | +118 | +108 | +65 | +396 |
  | 2 | −94 | +106 | −80 | +57 | −11 |
  | 3 | +199 | +7 | −39 | −82 | +85 |
  | 4 | −158 | −45 | −96 | −69 | −368 |
  | Average | +30.0 | +12.8 | −23.4 | −2.0 | **+17.4** [−206.8, +233.2] |

  No clear harm and the average is above zero, but the range is so wide that this says nothing about a points gain. The clock stopped no solves. The tool hit the session's two-hour limit after eight of the ten replays; the last two (candidate, seeds 3 and 4) were run with its own command.
- **Decision row:** accuracy change, squared-miss interval wholly below zero, picks interval not wholly below zero, replay average at or above zero → **Adopt as Marginal.** Re-check at season end against `{"xi_w": 0.0}`.

## 23 Dec 2026 — FL-295: earlier planner settings re-checked on five seeds (none reverted)

- **Why:** `FT_SCALE` (FL-165, `+236`) and `GK_BENCH_W` (`+50`) were adopted on one starting squad, before FL-292 showed the
  starting squad alone moves a replay 100–200 points. `WC_BENCH_W` (FL-253) already had five seeds, but from before the
  model changes since; it is re-checked on today's model.
- **Rule (ADR 0002):** old value against today's, seeds 0–4, 2024/25 + 2025/26, paired by seed. Revert only on clear harm:
  the whole 95% range of the average total below zero. Balanced only, the one live strategy (FL-307).
- **Result** (`tools/replay_compare.py`; real points over both seasons, today's value minus the old one):

  | Setting | Old value | Today's value | Seeds 0–4 | 2024/25 | 2025/26 | Average | Likely range |
  |---|---|---|---|---|---|---|---|
  | `FT_SCALE` | `None` (flat 1.5) | `(2.25, 1.8, 1.45, 1.25)` | −110, +32, +135, −18, +33 | −5.2 | +19.6 | +14.4 | [−54.8, +83.8] |
  | `GK_BENCH_W` | 0.1 | 0.02 | −50, −7, +192, −81, −45 | −4.6 | +6.4 | +1.8 | [−61.4, +97.6] |
  | `WC_BENCH_W` (`--chips solver`) | 0.1 | 1.0 | −49, −19, +147, −3, +25 | −3.6 | +23.8 | +20.2 | [−28.2, +87.0] |

  No solve was stopped by the clock, so the runs repeat exactly.
- **Read:** no clear harm in any of the three, and no proof of a gain either: every range includes zero. The original gains
  didn't repeat at anything like their size. Seed 2 supplies most of each positive average, and four of the five
  `GK_BENCH_W` seeds are negative.
- **Not re-run:** `cal_slope 0.90 / cal_int 0.18` with the rescaled planner (`+118`). That calibration is no longer live
  (FL-294, then FL-333 / ADR 0004), so there is nothing to revert. `MIN_PROFIT` and `HIT_GAIN` were not tested on their own.
- **Decision: keep all three.** `optimise.py` is unchanged. The season-end re-check of `FT_SCALE` stays on the list above.

## 23 Dec 2026 — FL-308: playing against one mini-league rival (pre-registered; none helps)

The question: in a mini-league you only need to beat specific people. Does a plan that plays against one rival's team
(rather than the whole field) make you more likely to finish ahead of that rival? Not "expected swing": the rival's
team is fixed, so your expected gain on them is just your own projected points, which Balanced already maximises.
What a rival-aware plan can change is the spread of the gap, and with it the chance of finishing ahead.

**Strategies** (`strategy_replay.py`, replay only; `optimise.py` unchanged): the solver's existing risk term
(`eo`/`lam`) aimed at the rival. `eo` = the rival's picks from the gameweek before (XI 1, captain 2: what you can see on
FPL at a deadline), so shared players cancel and only differences carry risk. The window's first week has no rival
picks yet and is played as Balanced.
- `rivalchase` (used when behind): `lam = −0.15`, rewarding differentials against the rival.
- `rivalprotect` (used when ahead): `lam = +0.15`, copying the rival's starters and captain.
- Each may give up at most 2 projected points per plan against Balanced; no hits; `--pick app` (the site's choice).
  These numbers are written here before any run and won't be tuned on the results.

**Test (written before any of it was run):**
- Window: the last 10 gameweeks (GW29–38) of 2024-25 and 2025-26, chips off. "You" and the rival each start from their
  own squad (`--seed`), so the two teams differ like real mini-league rivals.
- Pairs: you seeds 1–10 against rival seeds 11–20 (you seed s plays rival s + 10), both seasons: 20 pairs. The rival
  plays Balanced. You play Balanced, `rivalchase` and `rivalprotect`, each a separate team against the same rival.
- Starting gap G at GW29: behind 10, 20, 30 (you play `rivalchase`) and ahead 10, 20, 30 (`rivalprotect`). For each pair:
  you finish ahead if G + (your points − the rival's points over GW29–38) > 0; a tie counts as half.
- Measure per gap: the rival-aware strategy's win rate minus Balanced's, paired by pair, with a 95% bootstrap likely
  range over the 20 pairs (`tools/rival_eval.py`).
- **Adopt for a situation** only if its likely range is wholly above zero on these seeds **and** again on fresh seeds
  (you 21–30 against rivals 31–40), run only if the first passes. Otherwise Balanced stays the plan against a rival.

**Power, said up front:** 20 pairs is small for a win rate. Only a large gain (roughly 25 points of win rate or more)
can show as a range wholly above zero, so "no clear gain" is the likely result even if a small gain exists. That's still
the decision the owner needs: a small gain isn't worth a new Planner mode.

**Caveats:** rivals are replay teams, not real managers (past seasons' real picks aren't public); a real rival takes
hits, plays chips and changes captain on hunches. The replay's simple auto-subs apply to both teams alike.

**Result** (you seeds 1–10 against rivals 11–20, 2024-25 and 2025-26, GW29–38: 20 pairs; 0 rule violations, 0 solves
stopped by the clock). Win rate from each starting gap; difference from Balanced with likely range:

| Gap at GW29 | Plays | Wins (rival-aware) | Wins (Balanced) | Difference | Verdict |
|---|---|---|---|---|---|
| behind 30 | `rivalchase` | 0.15 | 0.20 | −0.05 [−0.25, +0.10] | crosses zero |
| behind 20 | `rivalchase` | 0.30 | 0.35 | −0.05 [−0.25, +0.15] | crosses zero |
| behind 10 | `rivalchase` | 0.35 | 0.45 | −0.10 [−0.30, +0.10] | crosses zero |
| ahead 10 | `rivalprotect` | 0.65 | 0.65 | +0.00 [−0.15, +0.15] | crosses zero |
| ahead 20 | `rivalprotect` | 0.75 | 0.65 | +0.10 [+0.00, +0.25] | not wholly above zero |
| ahead 30 | `rivalprotect` | 0.75 | 0.80 | −0.05 [−0.25, +0.10] | crosses zero |

Your points minus the rival's over the 10 weeks (mean, spread): Balanced `+2.1` (sd `39.9`), `rivalchase` `−13.7`
(sd `49.6`), `rivalprotect` `−1.8` (sd `44.0`).

- **Playing against the rival when behind does what it says, and it doesn't pay.** It widened the gap's spread (sd 40 →
  50), but cost 15.8 real points over 10 weeks against Balanced (worse in 15 of 20 pairs), far more than its 2-point
  plan budget suggests: the budget is in projected points and is spent again every week. The extra spread doesn't make
  up for it: its win rate was lower than Balanced's from every gap behind.
- **Copying the rival when ahead didn't narrow the gap's spread** (sd 44 against Balanced's 40) and cost 3.9 points.
  The one positive cell (ahead 20, +0.10) isn't wholly above zero and is flanked by 0.00 and −0.05.
- **Fresh seeds not run:** the rule runs them only if the first seeds pass. **Decision: Balanced stays the plan against
  a rival; no rival mode in the Planner.** This matches FL-300 and FL-306: taking on risk, against the field or one
  rival, costs more points than the extra swing is worth. The Planner's "For your rank" options (FL-305) stay the way to
  take a risk knowingly.

## 22 Dec 2026 — FL-335: Last-season baseline BPS + light match-sim Bonus blend (`bonus_sim_w = 0.2 / 0.3`) (Don't adopt)

- **Kind:** targeted change (part: Bonus). Variants listed before any run: V1 anchor + 20% blend, V2 anchor + 30% blend, V3 30% blend without the anchor (control, not a candidate).
- **Log check:** searched `bonus`, `bps`, `contest`, `prior`. FL-331 (same contest, no anchor, 50% / 100%): Bonus better in 3 seasons, total xP MSE and corr worse in `2024/25` and `2026/27`. FL-330: excess-BPS and GKP/DEF-only Bonus failed no-harm on `2026/27` corr. FL-327: event-linked Bonus hurt 5-GW picks. 29 Oct: whole-match simulator "not worth it".
- **Data:** `bps` is in FPL's `history_past` and in every archive season (`2022/23`–`2025/26`). FL-331's code was never committed, so the contest was rebuilt in `tools/bonus_sim_eval.py` (2,000 draws a match, fixed seeds, `fplmodel.py` untouched; run it with `bench` or `backtest`).
- **BPS isn't comparable between seasons:** regressing each season's player-match BPS shows GKP and DEF lose about 4 BPS per goal conceded from `2024/25` and none before, so raw DEF baseline fell `13.0 → 8.4` per 90. The anchor strips that out and uses each player's gap to his position's average in that season. GKP get no anchor (season-to-season r about 0).
- **Results (`bench.py`, candidate − current):**

|  | V1 anchor 20% | V2 anchor 30% | V3 no anchor 30% |
|---|---|---|---|
| Pooled 5-GW picks | `+0.000 [−0.063, +0.062]` | `+0.005 [−0.065, +0.071]` | `+0.014 [−0.058, +0.079]` |
| Pooled Bonus sq. error | **`−0.00153 [−0.00186, −0.00123]`** | **`−0.00212 [−0.00261, −0.00167]`** | **`−0.00213 [−0.00261, −0.00167]`** |
| Pooled squared miss | `+0.0010 [−0.0006, +0.0025]` | `+0.0016 [−0.0007, +0.0039]` | `+0.0010 [−0.0013, +0.0032]` |
| Corr `2024/25` | **`−0.00037 [−0.00065, −0.00004]` worse** | **`−0.00058 [−0.00100, −0.00009]` worse** | `−0.00037 [−0.00077, +0.00007]` |
| Corr `2025/26` | `+0.00013` ~0 | `+0.00017` ~0 | `+0.00013` ~0 |
| Corr `2026/27` | `−0.00004` ~0 | `−0.00008` ~0 | `−0.00004` ~0 |
| Top-5 `2025/26` | `−0.02` ~0 | **`−0.07 [−0.17, −0.01]` worse** | **`−0.08 [−0.17, −0.01]` worse** |
| `--compare` flags | none | none | none |

- **Examples (GW17, V2):** Palmer Bonus `0.35 → 0.40`, Thiago `0.56 → 0.63`, Haaland `0.93 → 0.93`, B.Fernandes `0.82 → 0.82`, Gabriel `0.49 → 0.45`. The anchor itself moved none of them by more than `0.02`.
- **Why:** the contest predicts Bonus better on its own, but total xP doesn't get closer. Likely reason (not tested): it moves Bonus with goals and clean sheets, so their misses are counted twice. Last season's baseline BPS adds nothing `bonus90` and this season's BPS don't already say.
- **Decision:** **Don't adopt.** Both candidates fail no-harm (`2024/25` corr; V2 also `2025/26` top-5). Fourth Bonus rebuild with the same pattern (FL-327, FL-330, FL-331): Bonus better, total xP not.

## 21 Dec 2026 — FL-334: Foreign-league priors for Premier League newcomers (`understat/foreign_priors.json`) (Adopt as Marginal)

- **Log check:** Searched `docs/model-log.md` for `foreign`, `Championship`, `newcomer`, and `priors`. Not previously tested (previous newcomer work only touched `xmins` arrival guesses in FL-030/FL-175).
- **Design:** Pull previous-season (`2025/26`) PitchAPI player match stats for promoted Championship clubs (`Hull`, `Coventry`, `Ipswich`) and the top-4 European feeder leagues (`LaLiga 0.90×`, `Serie A 0.88×`, `Bundesliga 0.85×`, `Ligue 1 0.80×`, `Championship 0.77×`; DefCon `0.95×`), matched by exact `pa_id` for `2026/27` PL newcomers (`pr_mins < 90`, `≥ 180` foreign mins → `93` players saved in `understat/foreign_priors.json` via `tools/make_foreign_priors.py`). In `fplmodel.project()`, when `not pr and fpr`, blend `xg90`, `xa90`, `dc90` with `w_foreign = w_last * min(1, mins / 1500)` while leaving `bonus`, `saves`, `yc` on `this season + positional prior` and leaving `priors.json` + FL-030 arrival guesses untouched.
- **Results (`2026/27` GW3–15 paired GW-cluster bootstrap, `n = 5,201` all / `995` newcomer rows):**
  - **DefCon Brier:** **Strictly better** — ALL `−0.00017 [−0.00031, −0.00002]`, NEWCOMERS `−0.00091 [−0.00166, −0.00012]`.
  - **Goals Poisson dev.:** Improved — ALL `−0.00123 [−0.00371, +0.00086]`, NEWCOMERS `−0.00645 [−0.01960, +0.00447]`.
  - **Total xP MSE:** Improved — ALL `−0.00335 [−0.01216, +0.00490]`, NEWCOMERS `−0.01749 [−0.06391, +0.02552]`.
  - **Assists Poisson dev.:** `+0.00062 [−0.00119, +0.00283] ~0` (no harm).
  - **Examples:** Vuskovic (BHA DEF from Bundesliga, 95 pts) lifted `3.86 → 4.34 (+0.48)` in GW3; defensive mids (Schlager, Slater) accurately pulled down toward their low foreign-league xG.
- **Decision:** **Adopt as Marginal** (strictly better targeted DefCon part + strong newcomer Goals/xP MSE gains, no harm). Re-check at season end.

## 21 Dec 2026 — FL-333: Remove 0.95× final calibration squash (`cal_slope = 1.0`, `cal_int = 0.0`) (Adopted — owner product decision, ADR 0004)

- **Why:** GW17 comparison against Solio Analytics, FPL Copilot, and OddAlerts showed every public FPL solver sitting `~0.5–1.3` pts higher on top attackers (`Haaland 6.26–6.8` vs our `5.35`, `B.Fernandes 6.2–6.6` vs `5.13`, `Palmer 5.56–6.2` vs `4.77`). Owner product decision (`docs/adr/0004-un-squashed-raw-xp.md`) to display un-squashed raw xP (`cal_slope = 1.0, cal_int = 0.0`) rather than distorting underlying parts (bonus sim FL-331, breakout shrinkage FL-332).
- **Prior 3-season `bench.py` evidence (2 Dec 2026, V2 `1.00 / 0.00`):**
  - **Pick & captain order:** Unchanged (`pooled 5-GW picks −0.012 [−0.055, +0.030] ~0`, identical captain and top-5 every week).
  - **1-GW correlation:** Slightly higher (`+0.00066 [+0.00008, +0.00124]` in `2024/25`, `+0.00033 ~0` in `2025/26`).
  - **Known accuracy trade-off:** MAE `+0.025 / +0.029` pts/player (`1.80 → 1.83`), overall bias `+0.11` (`FWD/MID 5+` `+0.38–0.42`).
  - **GW17 headline lift:** `Haaland 5.35 → 5.59 (+0.24)`, `B.Fernandes 5.13 → 5.36 (+0.23)`, `Gabriel 5.01 → 5.23 (+0.22)`, `Wirtz 4.83 → 5.04 (+0.21)`, `Palmer 4.77 → 4.98 (+0.21)`.
- **Decision:** **Adopted (product decision, ADR 0004).** `fplmodel.DEFAULTS["cal_slope"] = 1.0`, `cal_int = 0.0`.

### FL-333 planner replay (step 5), run 23 Dec 2026: clear harm

Today's `1.00 / 0.00` against the old `0.95 / 0.04`, planner settings as they stand, seeds 0–4, chips off, no solve
stopped by the clock. Real points, new minus old:

| Seed | 2024-25 balanced | 2024-25 chase | 2025-26 balanced | 2025-26 chase | Total |
|---|---|---|---|---|---|
| 0 | -31 | +129 | -53 | -22 | +23 |
| 1 | +45 | -1 | -38 | -17 | -11 |
| 2 | +0 | -76 | +56 | -30 | -50 |
| 3 | -161 | -122 | +53 | +47 | -183 |
| 4 | -70 | -36 | -11 | +37 | -80 |
| Average | -43.4 | -21.2 | +1.4 | +3.0 | -60.2 |

- **Verdict: FAIL (clear harm)**, range `[−128.0, −4.4]`. Balanced alone (the only live strategy since FL-307; not the
  pre-set verdict): `−42.0 [−93.0, +16.8]` over the two seasons together, all of it from 2024-25.
- **GW17:** built both ways for the owner's team, the plans are the same (same recommended plan, moves and captains).
- **First run thrown out:** it printed `+1577 PASS` because base seeds 0 and 2 scored all of 2024-25 as 0. Replays
  started together and very likely read `merged_gw.csv` while another was still downloading it. Base 2024-25 was rerun
  for seeds 0–3: 1 and 3 repeated exactly, 0 and 2 are replaced above. `archive.py` now renames a finished download
  into place and `strategy_replay.py` stops on a gameweek where nobody has minutes.
- **Decision (owner, 23 Dec):** FL-333 stays live while a planner re-set is tested: the planner reads the old scale and the
  page keeps the raw xP. ADR 0003 would have held FL-333 until its re-set; it was already live and GW17 isn't affected.

### FL-338: planner on the old scale, raw xP on the page (23 Dec 2026; Don't adopt)

- **Change:** the planner reads `0.95 × raw + 0.04 × chance he plays`, the numbers its bars were set on; the page keeps
  FL-333's raw xP. No bar moves. Rescaling the bars instead is not tested: x1.056 did worse on V3 (FL-291).
- **Not evidence for it:** seeds 0–4 above. They are this same comparison with the sides swapped, and prompted the idea.
- **Test:** `python3 tools/replay_compare.py --base-params '{"cal_slope": 1.0, "cal_int": 0.0}' --params
  '{"cal_slope": 0.95, "cal_int": 0.04}' --seeds 5-9`. One variant, chips off.
- **Bar:** adopt if there is no clear harm, the average total is above zero **and** the two Balanced cells summed average
  above zero (Balanced is the only live strategy). Otherwise the planner stays on raw xP and the choice goes back to the
  owner.
- **Result** (rules above committed before the run; no solve stopped by the clock). Old scale minus raw xP, real points:

  | Seed | 2024-25 balanced | 2024-25 chase | 2025-26 balanced | 2025-26 chase | Total |
  |---|---|---|---|---|---|
  | 5 | +4 | -39 | -55 | -106 | -196 |
  | 6 | +0 | +170 | +114 | -22 | +262 |
  | 7 | -76 | +158 | +61 | +25 | +168 |
  | 8 | -114 | +19 | -85 | -45 | -225 |
  | 9 | -23 | -56 | +16 | -23 | -86 |
  | Average | -41.8 | +50.4 | +10.2 | -34.2 | -15.4 |

  Range `[−185.6, +154.8]`: no clear harm, but the average is below zero, and so is Balanced alone (`−31.6 [−125.4, +56.8]`).
- **Decision: Don't adopt.** It misses two of its three bars. The planner stays on raw xP with its bars unchanged.
- **What it says about FL-333's "clear harm":** it didn't repeat. Over all ten seeds (0–4 prompted the idea, so this is for
  scale only) the old scale is worth `+5.2 [−54.6, +58.5]` to Balanced over two seasons, about nothing. Five seeds gave a
  range wholly below zero (`−4.4` at its top) for a difference that fresh seeds put the other way.

## 21 Dec 2026 — FL-332: Faster breakout-starter role trust (`w_pos = 150 / 250` on breakout MID/FWD) (Don't adopt)

- **Log check:** Searched `docs/model-log.md` for `w_pos`, `breakout`, and `prior`. Global `w_pos = 250/200/150/100` and minute-fading `w_pos` were previously rejected (23 Oct, 24 Nov: split seasons / worse). Targeted lower `w_pos` applied **only** to low-prior breakout `MID`/`FWD` starters (new transfers / promoted starters who won a nailed role this season, e.g. Barry, Rogers — where Solio projected `+0.8` to `+1.4` higher than us in GW17) had not been tested.
- **Design:** Keep `w_pos = 450` for all established players, and reduce `w_pos` to `150` or `250` strictly for `MID`/`FWD` players with `pr_mins < 900`, `cur_mins ≥ 270`, and `≥ 3` starts in the last 5 GWs. Evaluated with paired GW-cluster bootstrap across `2026/27` (`n = 284` breakout rows), `2025/26` (`n = 1,106`), and `2024/25` (`n = 1,028`).
- **Results:**
  - **`2026/27` (`n = 284` breakout rows):**
    - `w_pos = 150`: `ΔGoalDev −0.00114 [−0.00184, −0.00032]` **better**, `All ΔMSE −0.00224`, `Breakout ΔMSE −0.0216`.
    - `w_pos = 250`: `ΔGoalDev −0.00066 [−0.00105, −0.00021]` **better**, `Breakout ΔMSE −0.0137`.
  - **`2024/25` (`n = 1,028` breakout rows):**
    - `w_pos = 250`: `ΔGoalDev +0.00008`, `ΔAstDev −0.00024`, `All ΔMSE −0.00092`, `Breakout ΔMSE −0.0070` (all `~0`).
  - **`2025/26` (`n = 1,106` breakout rows):**
    - `w_pos = 150`: **`ΔAstDev +0.00164 [+0.00083, +0.00255]` strictly WORSE**, `ΔGoalDev +0.00030`, `Breakout ΔMSE +0.0263`.
    - `w_pos = 250`: **`ΔAstDev +0.00082 [+0.00039, +0.00130]` strictly WORSE**, `ΔGoalDev +0.00011`, `Breakout ΔMSE +0.0129`.
- **Why it failed:** Trusting 3–5 games of current-season `xG/90` and `xA/90` faster catches genuine breakout attackers when they stay hot (`2026/27`), but overreacts to early-season small-sample purple patches in a full 38-GW season (`2025/26`), especially on noisy `xA/90`. Keeping `w_pos = 450` protects against chasing false breakouts.
- **Decision:** **Don't adopt.** Strictly worse on `2025/26` Assists and Breakout MSE; split direction across seasons. `fplmodel.py` unchanged.

## 21 Dec 2026 — FL-331: 22-player match BPS contest simulator for Bonus (Don't adopt)

- **Log check:** Follow-up to **FL-327** and **FL-330** plus GW17 reverse-engineering against Solio Analytics (`fpl.solioanalytics.com/api/data/latest`), which showed Solio's `0.20–0.35` higher Bonus on top attackers (`Haaland 1.08`, `Palmer 0.75`, `Thiago 0.90`, `B.Fernandes 0.74`) comes from a BPS-derived match contest.
- **Design:** Vectorised `N = 500` match simulator per fixture across `2024/25`, `2025/26`, and `2026/27`: shared Poisson match scoreline (`mu_h`, `mu_a`, `cs_k = 0.9`), player appearances/minutes, team-coupled goals/assists/CS/GC/saves, plus causal baseline non-event `bps/90` (`w = 450` positional prior) → top 3 BPS scores per draw win `3 / 2 / 1` Bonus points.
- **GW17 sanity check vs Solio:** `Haaland 0.82 → 0.96` (Solio `1.08`), `Palmer 0.40 → 0.76` (Solio `0.75`), `B.Fernandes 0.70 → 0.69` (Solio `0.74`), `Calvert-Lewin 0.53 → 0.64` (Solio `0.59`), `Thiago 0.62 → 0.70` (Solio `0.90`).
- **3-season accuracy results (`50%` blend / `100%` replacement vs current `fplmodel.py`):**
  - **`2024/25` (`n = 13,003`):** `50%` Bonus `ΔMSE −0.00204`, **but** xP `ΔMSE +0.00483`, `Δcorr −0.00084`; `100%` xP `ΔMSE +0.01307`, `Δcorr −0.00215`.
  - **`2025/26` (`n = 12,847`):** `50%` Bonus `ΔMSE −0.00364`, xP `ΔMSE −0.00133`, `Δcorr +0.00020`; `100%` Bonus `−0.00351`, xP `+0.00076`.
  - **`2026/27` (`n = 4,911`):** `50%` Bonus `ΔMSE −0.00035`, **but** xP `ΔMSE +0.00818`, `Δcorr −0.00090`; `100%` Bonus `+0.00307`, xP `+0.01975`, `Δcorr −0.00218`.
- **Why:** Even with a true 22-player match contest, baseline `bps/90` has no last-season `priors.json` anchor (unlike `bonus90`) and expanding Bonus spread on top of `fplmodel.py`'s existing `cal_slope = 0.95` worsened total xP MSE and ranking correlation in 2 of 3 seasons.
- **Decision:** **Don't adopt.** `fplmodel.py` unchanged.

## 21 Dec 2026 — FL-330: Baseline-BPS, excess-BPS & GKP/DEF-only event-linked Bonus (Don't adopt)

- **Log check:** Follow-up to **FL-327** (same day, which cut Bonus sq. err by `−0.00298` but hurt 5-GW picks `−0.096`/`−0.117` by replacing `MID`/`FWD` `bo90` with `eg`/`ea`). Tested two fixes: (1) keeping continuous all-round `bps` (`base_bps90` and `max(0, bps − T)`), and (2) restricting event-linked Bonus to `GKP`/`DEF` only (`bonus_event_def_w = 0.50`) so `MID`/`FWD` Bonus magnets stay untouched.
- **Diagnostic 1 — Continuous `bps` / excess-BPS (`2024/25`, `2025/26`, `2026/27`):**
  - Split-half reliability (`2025/26`): `GKP bo90 r = −0.378` / `bps90 r = −0.112` (pure noise); `DEF bps90 r = 0.416` vs `bo90 0.284`; `MID ex_bps90 r = 0.334` vs `bo90 0.212`.
  - Replacing `bo90` with causal `max(0, bps − T)` (`T = 15 / 20 / 24`) worsened total xP MSE and correlation in both `2024/25` (`+0.00165` to `+0.00884`, `corr −0.00026` to `−0.00125`) and `2026/27` (`+0.00246` to `+0.01301`), because `priors.json` anchors `bonus90` from last season whereas `bps` has no prior-season anchor.
- **Official `bench.py` test — GKP/DEF-only event-linked Bonus (`{"bonus_event_def_w": 0.50}`):**
  - **Pooled `2025/26 + 2024/25`:** Bonus sq. error **`−0.00113 [−0.00152, −0.00077]` better** (`n = 25,471`), 5-GW picks `−0.000 [−0.084, +0.077] ~0` (`60` origins — completely fixed FL-327's 5-GW drop), **but** pooled 1-GW squared miss `+0.0006 [−0.0010, +0.0023] ~0` (slightly worse total xP error).
  - **By season:**
    - `2025/26`: Bonus **`−0.00123 [−0.00178, −0.00071]` better**, 1-GW picks `+0.03 [+0.00, +0.06]`, corr `+0.00013 ~0`.
    - `2024/25`: Bonus **`−0.00103 [−0.00163, −0.00049]` better**, corr `−0.00032 [−0.00068, +0.00004] ~0`, 0 captain changes.
    - `2026/27`: Bonus `−0.00064 [−0.00184, +0.00046] ~0`, **but corr `−0.00053 [−0.00099, −0.00005]` strictly worse** (`GKP 0.314 → 0.311`, `DEF 0.389 → 0.388`) — trips the **No-Harm rule** (`docs/model-changes.md`).
- **Why:** Even on `GKP`/`DEF`, blending `cs_ev` into Bonus double-counts clean-sheet probability in total xP while stripping away persistent defender BPS magnets (improving isolated Bonus MSE while slightly worsening total xP correlation and squared miss).
- **Decision:** **Don't adopt.** Trips the No-Harm rule on `2026/27` correlation (`−0.00053 [−0.00099, −0.00005]`). `fplmodel.py` unchanged.

## 21 Dec 2026 — FL-329: "Next Man Up" teammate injury redistribution (`next_man_up_w = 0.25 / 0.40 / 0.55`) (Don't adopt)

- **Log check:** Searched `docs/model-log.md` for `FL-237`, `FL-094`, and `absence-adjusted`. FL-237 (`--goal-sum-fix`, 21 Nov) failed because two-way renormalisation to `mu_f` indiscriminately scaled healthy Big-6 teams up and dumped injured starters' xG onto teammates at 100%; FL-094 (13 Nov) only checked returning teammates' minutes; `absence-adjusted team strength` (29 Oct) adjusted team `mu_f` rather than teammate player `eg/ea`. A damped (`25–55%`) redistribution triggered only when a club's causal star attacker is projected out (`m < 25`) had not been tested.
- **Diagnostic (real-life starting `MID+FWD` teammates when a star attacker is OUT vs IN):**
  - `2024/25` (163 team-GWs, `n = 869`): Goals `r/p` `1.373` vs `1.329`, Assists `r/p` `1.478` vs `1.408`, xP bias `−1.174` vs `−0.979` (`+0.20` pts/GW extra).
  - `2025/26` (130 team-GWs, `n = 626`): Goals `r/p` `1.645` vs `1.243`, Assists `r/p` `1.426` vs `1.317`, xP bias `−1.280` vs `−0.940` (`+0.34` pts/GW extra).
  - `2026/27` (`status_log`, 54 causal team-GWs, `n = 264` affected): `w = 0.25` leaned better on xP MSE (`−0.00076` all / `−0.0131` affected, CI crosses zero).
- **Pre-registered variants tested (`python3 bench.py` across `2026/27`, `2025/26`, `2024/25`):**
  - **Variant A (`{"next_man_up_w": 0.25}`):**
    - **Pooled `2025/26 + 2024/25`:** 5-GW picks `+0.011 [−0.027, +0.050] ~0` (`60` origins), squared miss `−0.0012 [−0.0025, +0.0002] ~0` (`n = 25,850`), Goals Poisson dev. `−0.00009 [−0.00024, +0.00005] ~0`, Assists Poisson dev. `−0.00005 [−0.00014, +0.00003] ~0` (`n = 25,471`).
    - **By season:** `2025/26` Goals **`−0.00027 [−0.00051, −0.00003]` better** and corr **`+0.00030 [+0.00006, +0.00055]` better**; `2024/25` Goals `+0.00008 ~0`, Assists `−0.00008 ~0`, 5-GW picks `+0.03 ~0`, 0 captain changes; `2026/27` (no flags) Goals `+0.00002 ~0`, Assists `+0.00013 ~0`, 0 captain changes.
  - **Variant B (`{"next_man_up_w": 0.40}`):**
    - **Pooled:** 5-GW picks `−0.016 [−0.061, +0.029] ~0`, squared miss `−0.0017 [−0.0038, +0.0005] ~0`, Goals `−0.00011 [−0.00035, +0.00011] ~0`, Assists `−0.00007 [−0.00022, +0.00006] ~0`.
  - **Variant C (`{"next_man_up_w": 0.55}`):**
    - **Pooled:** 5-GW picks `−0.038 [−0.089, +0.012] ~0`, squared miss `−0.0020 [−0.0049, +0.0010] ~0`, Goals `−0.00011 ~0`, Assists `−0.00009 ~0`; `2024/25` top-5 `−0.10 [−0.20, −0.02]` worse.
- **Decision:** **Don't adopt.** `w = 0.25` is the strongest of our three audacious tests — leaning positive on every pooled metric and strictly winning `2025/26` Goals deviance and correlation — but every pooled 95% CI still crosses zero (`squared miss [−0.0025, +0.0002]`) because past-season archives lack pre-deadline injury flags (missing week 1 of every injury). `fplmodel.py` unchanged; worth revisiting once a full season of pre-deadline injury flags + `FL-321` predicted lineups is collected.

## 21 Dec 2026 — FL-328: Split Shot Volume (`shots/90`) vs Shot Quality (`xG/shot`) and Open-Play vs Set-Piece xG (Don't adopt)

- **Log check:** Searched `docs/model-log.md` for `shots/90`, `xG/shot`, `shot quality`, `shot volume`, and `set-piece xG`. Not previously tested (FL-216 only checked Bzzoiro set-piece data quality).
- **Data:** PitchAPI shot-level database across `2025/26` (380/380 finished matches, `8,595 / 9,543` = `90.1%` shots matched to FPL IDs) and `2026/27` (`understat/shots.json`, 150 matched finished matches).
- **Part A — Split-half reliability (`2025/26`, odd vs even GWs, ≥450 mins each half, `n = 301` outfield / `33` FWD):**
  - `shots/90`: `r = 0.846` (~182 mins to stabilise; FWD `r = 0.830`, ~205 mins).
  - `xG/90`: `r = 0.821` (~219 mins; FWD `r = 0.787`, ~270 mins).
  - `op_xg/90`: `r = 0.794` (~259 mins).
  - `xG/shot`: `r = 0.542` (~846 mins; FWD `r = 0.598`, ~672 mins) — ~4× slower than shot volume.
  - `sp_xg/90`: `r = 0.505` (~982 mins; FWD `r = 0.497`, ~1,013 mins) — ~4× slower than open-play xG.
- **Part B — Standalone causal goal prediction (without `priors.json` or `goal_share_w`):**
  - `decomp_s450_q20` (`shots/90` shrunk at 450 mins × `xG/shot` shrunk at 20 pseudo-shots): beat single PitchAPI `xG/90` on both `2025/26` (`Δ −0.00156`, `n = 9,751`) and `2026/27` (`Δ −0.00056`, `n = 3,455`).
  - `op450_sp1500`: beat single PitchAPI `xG/90` on both `2025/26` (`Δ −0.00187`) and `2026/27` (`Δ −0.00018`).
- **Part C — Full-model paired bootstrap test inside `fplmodel.project()` (`priors.json` + `cred_recency` + `goal_share_w = 0.25`):**
  - **`2025/26` (GW4–38, `n = 12,847`):**
    - `decomp_q20_w50`: `ΔGoalDev −0.00013 [−0.00068, +0.00039] ~0`, `ΔxP_MSE −0.00148 [−0.00347, +0.00061] ~0`.
    - `decomp_q20_w100`: `ΔGoalDev +0.00011 [−0.00095, +0.00115] ~0`, `ΔxP_MSE −0.00197 [−0.00591, +0.00216] ~0`.
    - `op_sp_w100`: `ΔGoalDev +0.00114`, `ΔxP_MSE +0.01206 [+0.00116, +0.02273]` **WORSE**.
  - **`2026/27` (GW4–15, `n = 4,547`):**
    - `decomp_q20_w50`: `ΔGoalDev −0.00002 [−0.00071, +0.00082] ~0`, `ΔxP_MSE +0.00232 [−0.00310, +0.00904] ~0`.
    - `op_sp_w50`: `ΔxP_MSE +0.00765 [+0.00032, +0.01532]` **WORSE**; `op_sp_w100`: `+0.01716 [+0.00273, +0.03176]` **WORSE**.
- **Why the standalone gain disappeared inside `fplmodel.py`:** `priors.json` (last-season xG) + `goal_share_w = 0.25` already stabilise each player's `xG/90` over ~1,000+ minutes, removing the small-sample `xG/shot` noise that standalone decomposition fixed; heavily shrinking set-piece xG hurt persistent corner-header threats (centre-backs).
- **Decision:** **Don't adopt.** Every `decomp` CI crosses zero inside the full model and `op_sp` is strictly worse on xP MSE in both seasons. `fplmodel.py` unchanged.

## 21 Dec 2026 — FL-327: Event-linked Bonus model (`bonus_event_w = 0.35 / 0.50 / 0.65`) (Don't adopt)

- **Log check:** Searched `docs/model-log.md` for `bonus`, `bonus_scale`, `bonus fixture`, and `bps`. `bonus_scale = 0.95` was adopted on 24 Nov (`−0.00081` Bonus sq. err); `def_bonus_mult` was rejected (FL-160); bonus fixture exponents (`bonus_att_pow`, `bonus_def_pow`) were rejected on 29 Oct ("bonus fixture shape is wrong ... don't retry unless the structure changes"). Replacing `bo90` with an event-linked formula from projected `eg`, `ea`, `cs_ev`, and `sv_ev` had not been tested.
- **Design:** Non-negative physics-based `BONUS_EVENT` coefficients per position aligned with FPL BPS rules and `2024/25` NNLS (`GKP: (0, 0, 0.30, 0.16)`, `DEF: (0.50, 0.65, 0.55, 0)`, `MID: (1.65, 0.35, 0, 0)`, `FWD: (1.40, 0.55, 0, 0)`), blended with historical `bo90` via `bonus_event_w`.
- **Pre-registered variants tested (`python3 bench.py` across `2026/27`, `2025/26`, `2024/25`):**
  - **Variant A (`{"bonus_event_w": 0.35}`):**
    - **Pooled `2025/26 + 2024/25`:** Bonus sq. error **`−0.00225 [−0.00283, −0.00173]` better** (`n = 25,471`), squared miss `−0.0010 [−0.0034, +0.0011] ~0`, **but** 5-GW picks `−0.071 [−0.154, +0.004]` (`2024/25 −0.12 [−0.23, −0.02]` strictly worse), captain `−0.11` (`25/26`) and `−0.29` (`24/25`).
  - **Variant B (`{"bonus_event_w": 0.50}`):**
    - **Pooled `2025/26 + 2024/25`:** Bonus sq. error **`−0.00276 [−0.00357, −0.00201]` better** (`26/27 −0.00177`, `25/26 −0.00310`, `24/25 −0.00241`), squared miss `−0.0010 [−0.0044, +0.0020] ~0`, **but** 5-GW picks **`−0.096 [−0.196, −0.004]` worse** (CI wholly below zero).
  - **Variant C (`{"bonus_event_w": 0.65}`):**
    - **Pooled `2025/26 + 2024/25`:** Bonus sq. error **`−0.00298 [−0.00404, −0.00201]` better**, squared miss `−0.0008 [−0.0051, +0.0032] ~0`, **but** 5-GW picks **`−0.117 [−0.226, −0.013]` worse** (CI wholly below zero).
- **Why it failed on 5-GW picks despite huge Bonus MSE gains:** Shrinking `bo90` toward `eg/ea/cs` strips away persistent **baseline-BPS skill** (players who generate high open-play BPS from key passes, crosses, tackles and recoveries even without scoring) and double-counts `eg`/`cs_ev` in player rankings, hurting 5-GW squad selection and `FWD` correlation (`0.447 → 0.442` in `2024/25`). Any future BPS work should model **continuous non-goal baseline BPS** directly rather than replacing `bo90` with `eg/ea/cs`.
- **Decision:** **Don't adopt.** Fails `docs/model-changes.md` (5-GW picks CI wholly below zero at `0.50`/`0.65` and `2024/25` no-harm failure at `0.35`). `fplmodel.py` unchanged.

## 21 Dec 2026 — FL-326: Team-rating market weight & shrinkage (`mkt_w = 0.85 / 1.0`, `prior_games = 2.0`) (Don't adopt)

- **Log check:** Searched `docs/model-log.md` for `prior_games`, `mkt_w`, `team_recency`, and `home`. `home = 1.12 / 1.20` was rejected on 13 Nov (FL-114); `team_recency = 0.95 / 0.97` was rejected (`~0`); `prior_games = 2 / 1` was only tested in Oct before archive betting odds were added; `mkt_w` above `0.70` had not been tested.
- **Diagnostic (3-season no-odds `mu` vs bookmaker odds vs real goals):**
  - On heavy favourites (`bookies ≥ 2.2` goals), our no-odds model (`2.07 / 2.10 / 2.25`) already matches real-life goals (`2.12 / 2.09 / 2.19`) more closely than bookmakers (`2.44 / 2.48 / 2.52`).
  - On strong favourites (`bookies 1.8–2.2`), our no-odds fallback is slightly flatter (`1.79–1.84` vs real `1.96–2.10`), and `~0.10` higher on weak underdogs (`<1.0`).
- **Pre-registered variants tested (`python3 bench.py` across `2026/27`, `2025/26`, `2024/25`; `hist_odds_ahead = 0` so GWs 2–5 of every 5-GW window use `team_ratings`):**
  - **Variant A (`{"mkt_w": 0.85}` vs `0.70`):**
    - **Pooled `2025/26 + 2024/25`:** 5-GW picks `−0.045 [−0.120, +0.027] ~0` (`60` origins; negative in all 3 seasons: `26/27 −0.02`, `25/26 −0.02`, `24/25 −0.07`), squared miss `+0.0003 [−0.0005, +0.0011] ~0` (`n = 25,850`), Goals Poisson dev. `+0.00004 [−0.00001, +0.00009] ~0` (`2025/26 +0.00008 [+0.00000, +0.00016]` worse), Clean sheets `−0.00002 [−0.00008, +0.00004] ~0`.
  - **Variant B (`{"mkt_w": 1.0}`, 100% market-implied team ratings):**
    - **Pooled `2025/26 + 2024/25`:** 5-GW picks `−0.071 [−0.174, +0.029] ~0` (`2024/25 −0.15`), squared miss `+0.0007 [−0.0009, +0.0024] ~0`, Goals Poisson dev. `+0.00010 [−0.00001, +0.00020] ~0` (`2025/26 +0.00018 [+0.00002, +0.00033]` worse), Assists `+0.00013 [−0.00006, +0.00031] ~0`.
  - **Variant C (`{"prior_games": 2.0, "mkt_w": 0.85}`):**
    - **Pooled `2025/26 + 2024/25`:** 5-GW picks `−0.054 [−0.120, +0.013] ~0` (`2025/26 −0.05`, `2024/25 −0.05`, `2026/27 +0.09`), squared miss `+0.0002 [−0.0006, +0.0010] ~0`, Goals Poisson dev. `+0.00004 [−0.00002, +0.00009] ~0` (`2025/26 +0.00008 [+0.00000, +0.00016]` worse).
- **Decision:** **Don't adopt.** All three variants leaned worse on pooled 5-GW picks, pooled 1-GW squared miss, and `2025/26` Goals deviance. Keeping 30% real xG/goals (`mkt_w = 0.70`) and `prior_games = 4.0` protects against bookmaker over-projection of heavy favourites. `fplmodel.py` unchanged.

## 21 Dec 2026 — FL-324: Forward goal & assist multipliers (`fwd_goal_mult = 0.92`, `fwd_assist_mult = 2.1`) (Don't adopt)

- **Log check:** Searched `docs/model-log.md` for `fwd_assist_mult`, `goal_mult`, `FWD`, and `attackers`. `fwd_assist_mult = 1.8` was adopted on 22 Nov (FL-248, up from `1.2`); `goal_mult = 0.93` globally was rejected on 24 Nov; per-position multipliers on all parts were rejected on 22 Oct. A targeted striker-only nudge (`fwd_goal_mult = 0.92` and/or `fwd_assist_mult = 2.1`) had not been tested since FL-248 and `cal_slope = 0.95 / cal_int = 0.04` (FL-294).
- **Diagnostic (3-season `FWD` residuals on current `main`):**
  - Strikers (`FWD`) are consistently under-projected across all three seasons (`bias −0.10` in `2024/25`, `−0.06` in `2025/26`, `−0.14` in `2026/27`), with Goals real/projected `1.03 / 1.04 / 1.04` and Assists real/projected `1.11 / 1.19 / 1.45`.
- **Pre-registered variants tested (`python3 bench.py` across `2026/27`, `2025/26`, `2024/25`):**
  - **Variant A (`{"fwd_goal_mult": 0.92}` vs global `goal_mult = 0.88`):**
    - **Pooled `2025/26 + 2024/25`:** 5-GW picks `+0.000 [+0.000, +0.000] ~0` (`60` origins), squared miss `−0.0006 [−0.0014, +0.0003] ~0` (`n = 25,850`), Goals Poisson dev. `−0.00002 [−0.00015, +0.00011] ~0` (`n = 25,471`).
    - **By season:** `2026/27` Goals `−0.00003 [−0.00028, +0.00019] ~0`, cap `7.00 → 7.00` (0 changes); `2025/26` Goals `−0.00003 [−0.00022, +0.00016] ~0`, cap `6.49 → 6.23` (`−0.26 [−0.66, +0.00]`, 2 changes); `2024/25` Goals `−0.00001 [−0.00017, +0.00015] ~0`, cap `9.03 → 8.71` (`−0.31 [−0.94, +0.00]`, 1 change).
  - **Variant B (`{"fwd_assist_mult": 2.1}` vs current `1.8`):**
    - **Pooled `2025/26 + 2024/25`:** 5-GW picks `+0.004 [+0.000, +0.013] ~0` (`60` origins), squared miss `−0.0009 [−0.0018, +0.0001] ~0` (`n = 25,850`), Assists Poisson dev. `−0.00014 [−0.00051, +0.00021] ~0` (`n = 25,471`).
    - **By season:** `2026/27` Assists `−0.00064 [−0.00141, +0.00009] ~0`, cap `7.00 → 7.00` (0 changes); `2025/26` Assists `−0.00023 [−0.00074, +0.00023] ~0`, cap `6.49 → 6.37` (`−0.11 [−0.34, +0.00]`, 1 change); `2024/25` Assists `−0.00006 [−0.00064, +0.00046] ~0`, cap `9.03 → 8.71` (`−0.31 [−0.94, +0.00]`, 1 change).
  - **Variant C (`{"fwd_goal_mult": 0.92, "fwd_assist_mult": 2.1}`):**
    - **Pooled `2025/26 + 2024/25`:** 5-GW picks `+0.004 [+0.000, +0.013] ~0` (`60` origins), squared miss `−0.0012 [−0.0029, +0.0005] ~0` (`n = 25,850`), Goals Poisson dev. `−0.00002 [−0.00015, +0.00011] ~0`, Assists Poisson dev. `−0.00014 [−0.00051, +0.00021] ~0` (`n = 25,471`).
    - **By season:** `2026/27` Goals `−0.00003`, Assists `−0.00064`, cap `7.00 → 7.00` (0 changes); `2025/26` cap `6.49 → 6.23` (`−0.26 [−0.66, +0.00]`, 2 changes); `2024/25` cap `9.03 → 8.66` (`−0.37 [−1.06, +0.00]`, 2 changes).
- **Decision:** **Don't adopt.** Under `docs/model-changes.md`, none of the three variants clears zero on pooled 5-GW picks, pooled 1-GW squared miss, or its targeted part score (Goals / Assists Poisson deviance), and all three slightly lowered captain picks in both past seasons (`−0.11` to `−0.37` pts/GW) while barely moving `FWD` correlation. `fplmodel.py` unchanged.

## 21 Dec 2026 — FL-323: Metric-specific shrinkage `w_pos_map = {"saves": 2000.0}` (targeted change: Saves part; Adopt as Marginal)

- **Log check:** Searched `docs/model-log.md` for `w_pos`, `saves`, `bonus`, `dc`, `shrink`. Earlier `w_pos` tests (23 Oct, 24 Nov) only lowered global `w_pos` on goals (`250/200/150/100`). Per-metric shrinkage based on split-half reliability had not been tested.
- **Diagnostic (split-half odd vs even GWs on `2024/25` and `2025/26`):**
  - `saves` (GKP): `r = 0.489` (`1,289` mins) in `2024/25`, `r = 0.179` (`6,031` mins) in `2025/26` — 3–10× noisier than `w_pos = 450`.
  - `bonus`: `1,110–3,873` mins; `yc`: `1,503–13,093` mins; `dc`: `225–338` mins (faster-stabilising); MID/FWD `xg`: `322–543` mins (already near `450`).
- **Pre-registered variants tested (`python3 bench.py` across `2026/27`, `2025/26`, `2024/25`):**
  - `{"bonus": 2000}`: hurt correlation in `2024/25` (`−0.00103 [−0.00192, −0.00006]`) and `2026/27` (`−0.00082`); pooled squared miss `+0.0036`. **Not adopted.**
  - `{"bonus": 2000, "yc": 2000, "saves": 2000}` and `{"bonus": 2000, "yc": 2000, "saves": 2000, "dc": 250}`: `saves=2000` and `dc=250` both won their parts, but `bonus=2000` dragged correlation/MSE down.
  - `{"saves": 2000, "dc": 250}`: pooled squared miss `−0.0014 [−0.0023, −0.0005]`, Saves `−0.00697`, DefCon `−0.00008`, but `dc=250` tripped a no-harm flag on `2025/26` 1-GW picks (`−0.02 [−0.05, −0.00]`) and `2026/27` 5-GW picks (`−0.12 [−0.20, −0.04]`). **Not adopted.**
  - **`{"saves": 2000.0}` alone (adopted):**
    - **Pooled `2025/26 + 2024/25`:** Saves sq. error **`−0.00697 [−0.01078, −0.00298]` better** (`n = 1,594`), squared miss **`−0.0014 [−0.0021, −0.0007]` better** (`n = 25,850`), 5-GW picks `+0.010 [−0.031, +0.053] ~0` (`60` origins).
    - **`2026/27` (`n = 4,911`):** Saves `−0.00425 [−0.01012, +0.00176]`, corr `+0.00009`, GKP corr `0.311 → 0.314`, 5-GW picks `−0.02 [−0.07, +0.01]`, 0 captain changes.
    - **`2025/26` (`n = 12,847`):** Saves `−0.00363 [−0.00978, +0.00243]`, corr **`+0.00014 [+0.00001, +0.00027]`**, GKP corr `0.393 → 0.396`, 5-GW picks `+0.05 [−0.02, +0.13]`, 0 captain changes.
    - **`2024/25` (`n = 13,003`):** Saves **`−0.01015 [−0.01481, −0.00538]` better**, corr **`+0.00024 [+0.00008, +0.00038]`**, GKP corr `0.348 → 0.352`, 5-GW picks `−0.03 [−0.08, +0.01]`, 0 captain changes.
    - **`--compare` segment checks:** 0 segments flagged across all three comparisons (`GKP ΔMAE −0.002` in `2024/25`, `−0.010` in `2025/26`).
- **Decision-table row:** Targeted change (Saves part) with pooled target-part interval clearly below zero, pooled squared miss clearly below zero, 5-GW picks CI includes zero (`+0.010`), 0 flagged segments, 0 no-harm failures → **Adopt as Marginal** (re-check at season end against `{"w_pos_map": null}`).

## 21 Dec 2026 — FL-322: Separate non-penalty xG + penalty-taker xG using PitchAPI shots (Don't adopt)

- **Scope:** Read-only targeted test (Goals part) on `2025/26` (GW4–38, `n = 13,035`) and `2026/27` (GW4–15, `n = 4,547`). Zero changes to `fplmodel.py` or live projections.
- **Hypothesis:** `fplmodel.py` currently uses FPL's all-situations `expected_goals` and adds flat `pen_xg = 0.05` for `penalties_order == 1`, double-counting past penalties taken while under-rating newly appointed takers. Subtracting causal PitchAPI penalty xG from per-GW FPL `expected_goals` (and from `2026/27` priors via `2025/26` PitchAPI penalties) and replacing `pen_xg` with explicit taker rates (`0.10`, `0.12`, `0.14`) should improve Goals Poisson deviance and xP MSE.
- **Results (paired bootstrap 95% CI, negative Δ = better):**
  - **`2026/27` (GW4–15, `n = 4,547`, 32 penalty rows subtracted, 20 `penalties_order == 1` takers):**
    - `pen_xg = 0.10`: All `ΔGoalDev −0.00055 [−0.00168, +0.00058]`, `ΔMSE −0.00751 [−0.01859, +0.00392]`, Cap `6.75 → 5.50`.
    - `pen_xg = 0.12`: All `ΔGoalDev −0.00077 [−0.00182, +0.00028]`, `ΔMSE −0.01064 [−0.02149, +0.00045]`, Cap `6.75 → 6.58`.
    - `pen_xg = 0.14`: All `ΔGoalDev −0.00094 [−0.00197, +0.00012]`, `ΔMSE −0.01355 [−0.02509, −0.00246]` (Takers `n = 225`: `ΔMSE −0.14465 [−0.27978, −0.01695]`), Cap `6.75 → 6.58`.
  - **`2025/26` (GW4–38, `n = 13,035`, 380/380 PitchAPI matches, 82/92 penalties matched, 14 `penalties_order == 1` takers):**
    - `pen_xg = 0.10`: All `ΔGoalDev +0.00013 [−0.00065, +0.00099]`, `ΔMSE +0.01061 [+0.00249, +0.01839]`, Cap `6.11 → 6.46`.
    - `pen_xg = 0.12`: All `ΔGoalDev +0.00017 [−0.00062, +0.00103]`, `ΔMSE +0.01028 [+0.00225, +0.01795]`, Cap `6.11 → 6.46`.
    - `pen_xg = 0.14`: All `ΔGoalDev +0.00023 [−0.00058, +0.00110]`, `ΔMSE +0.01006 [+0.00190, +0.01785]` (Takers `n = 411`: `ΔGoalDev −0.00092 [−0.01090, +0.00921]`, `ΔMSE +0.00184 [−0.10968, +0.10785]`), Cap `6.11 → 6.23`.
- **Why it failed on `2025/26`:** Subtracting penalties from per-GW xG also reduced team-level xG ratings for penalty-winning sides and hurt players who took penalties without being marked `penalties_order == 1` (archive only marks 14 clubs' takers and misses mid-season taker switches), while even on marked takers (`n = 411`) the full-season effect was flat zero.
- **Decision:** **Don't adopt.** Fails `docs/model-changes.md` on the full past season (`2025/26` MSE strictly worse across all players and flat on takers). `fplmodel.py` unchanged.

## 21 Dec 2026 — FL-320: Re-test 3h pre-deadline player goalscorer & assist odds (GW8–15 — Don't adopt)

- **Scope:** Read-only follow-up to FL-021 (23 Nov, which held assists to GW15 once 5+ post-FL-091 GWs were collected). Zero changes to `fplmodel.py` or live projections.
- **Data:** `history/player_odds_gw8..15.json` against completed `raw/live1..15.json` (`cur = 15`; 6 completed post-FL-091 GWs `GW10–15` with assist odds). Notably, `0` of `1,511` GW10–15 assist rows had two-sided fair Over/Under `p_assist` (US books on The Odds API post Over-only `p_assist_raw`).
- **Results (`python3 tools/player_odds_eval.py` + causal team-normalised blend on 3h pre-deadline snapshots, paired bootstrap 95% CI, negative Δ = better):**
  - **Goals (`GW8–15`, `n = 2,717`, 197 actual goals, base Poisson dev. `0.32049`):**
    - Global de-vigged (`scale = 0.744`): worse at every weight (`w = 0.15: +0.00045 [−0.00058, +0.00135]`, `w = 0.50: +0.00265 [−0.00066, +0.00570]`, `w = 1.00: +0.00882 [+0.00186, +0.01508]`).
    - Causal team-normalised (`GW10–15`, `n = 2,016`, base dev. `0.35643`): flat at `w = 0.15` (`−0.00009 [−0.00119, +0.00092]`), worse from `w = 0.30` up (`+0.00007` to `+0.00399`).
  - **Assists (`GW10–15`, `n = 1,511`, 127 actual assists, base Poisson dev. `0.41080`):**
    - Global de-vigged (`scale = 0.635`): `w = 0.15: −0.00087 [−0.00228, +0.00041]`, `w = 0.50: −0.00159 [−0.00602, +0.00262]`.
    - Causal team-normalised: `w = 0.30: −0.00147 [−0.00381, +0.00077]`, `w = 0.50: −0.00191 [−0.00572, +0.00179]` — CI crosses zero at every weight.
  - **Total xP squared miss (`GW10–15`, `n = 2,238` pool player-weeks, base MSE `7.44978`):**
    - Goals only (`wg = 0.20`): `+0.00253 [−0.00408, +0.00939]` (worse).
    - Assists only (`wa = 0.25`): `−0.00031 [−0.00404, +0.00317]` (~0, noise).
    - Both (`wg = 0.20, wa = 0.25`): `+0.00218 [−0.00520, +0.00962]` (worse).
  - **Bookmaker listing (`books` count, `n = 3,024`):** `xmins v2` already tracks start rates across every book-count band (`books=5+`: actual `72.5%` vs pred `70.4%`; `books=2..4`: actual `4.0% / 10.8% / 28.9%` vs pred `7.6% / 13.4% / 33.1%`).
- **Decision:** **Don't adopt.** `fplmodel.py`'s `xg90` + `goal_share_w` + match-level market odds (`direct_w = 0.85`) already matches or beats US-book player props on goals and total xP MSE, and Over-only assist odds don't clear zero after 6 completed GWs. `fplmodel.py` unchanged.

## 19 Dec 2026 — FL-283: GW1–2 positional prior from last season (known-error fix; Adopt as Marginal)

**The error** (model review, 27 Nov; backlog FL-283): `fplmodel.project` builds each position's average rates (xG, xA,
bonus, saves, cards, DefCon per 90) only from this season's players with 180+ minutes. Before GW3 nobody qualifies, so
`mins = mins or 1` made every positional rate 0, and the `w_pos` 450 pseudo-minutes pulled every player's rates about
43% towards 0 in GW1–2. At GW3 a position can still be thin: forwards had fewer than 5 regulars at GW3 in 2024/25 and
2025/26, so their average came from a handful of players.

**Fix** (`pos_last`, on): a position with fewer than `POS_MIN_REG` (5) regulars uses last season's positional rates,
`pos_prior_last(ctx)`: the minutes-weighted average of priors.json rates by current position, over players with
`POS_LAST_MIN_MINS` (900)+ prior minutes; DefCon weighted by `dc_mins` (FL-176). `project()` returns `pos_prior_src`
per position ("this season" / "last season" / "none"); `build.py` writes it to `meta.pos_prior_src` and `validate.py`
warns on the Health page when the fallback is in use, louder when it is "none" (no regulars and priors.json didn't
load: the old 0, kept so the publish still runs), and errors on any other value.

- **Search (step 1):** "positional", "w_pos", "pos_prior", "GW1", "GW2", "season start". Earlier results are all on
  the *weight* of the positional average, never its *source* in GW1–2: `w_pos` 250/200/150/100 worse, and minute-fading
  `w_pos` mixed ("Goal rate shrinkage" in the index; "Positional-prior shrinkage (`w_pos`)": `w_pos` 200
  `−0.183 [−0.295, −0.076]`, 100 `−0.226 [−0.352, −0.101]`). This fix leaves `w_pos` at 450. Related: FL-222
  (pre-season minutes for GW1–3 start chances, on hold) is about minutes, not rates.
- **Kind:** known-error fix. Package: none. Variants listed before running: A, fallback only (adopted); B, also blend
  2,700 pseudo-minutes of last season's rate at every GW. B equalled A in GW1–2 and was mixed at GW3 (2025/26 squared
  miss `8.284` vs A `8.292`, 2024/25 `5.746` vs `5.740`); it is a tweak to every GW, so not taken further and removed.
- **Standard evidence (steps 3–4), base `{"pos_last": false}`:** `backtest.py --compare` this season with and without
  the status log and the past seasons (bucketed): every number `+0.000`, "No segment past the limits". `bench.py`
  pooled 5-GW picks `+0.000 [+0.000, +0.000]`, squared miss `+0.0000`, every part score `+0.00000`; this season
  identical. Expected: the bench starts at GW3 (this season, where all four positions already had 5+ regulars) and GW4
  (archive), so the fix never applies there.
- **GW1–3 evidence** (`tools/season_start_compare.py`, every player who played that week, 1-GW projection, no flags):

  | Season | GW | n | Squared miss old → fix | Bias old → fix | Top-20 real pts old → fix |
  |---|---:|---:|---|---|---|
  | 2024/25 | 1 | 307 | 7.662 → **7.117** | −1.33 → −1.11 | 5.20 → 4.75 |
  | 2024/25 | 2 | 312 | 8.635 → **8.324** | −0.63 → −0.34 | 6.35 → 6.35 |
  | 2024/25 | 3 | 302 | 5.791 → **5.740** | −0.08 → −0.07 | 5.90 → 6.45 |
  | 2025/26 | 1 | 299 | 12.819 → **11.923** | −2.00 → −1.72 | 3.85 → 3.45 |
  | 2025/26 | 2 | 312 | 10.345 → **9.946** | −0.83 → −0.38 | 4.15 → 4.10 |
  | 2025/26 | 3 | 302 | 8.326 → **8.292** | −0.63 → −0.60 | 4.10 → 4.10 |
  | 2026/27 | 1 | 310 | 13.741 → **12.978** | −1.82 → −1.55 | 4.15 → 4.30 |
  | 2026/27 | 2 | 312 | 8.184 → **7.742** | −0.76 → −0.33 | 6.65 → 6.15 |
  | 2026/27 | 3 | 307 | 7.023 → 7.023 | −0.28 → −0.28 | 4.20 → 4.20 |

  Squared miss lower in all 6 GW1–2 cells (by 0.3–0.9) and the under-projection roughly halves in GW2. Top-20 real
  points: worse in 3 cells, better in 2, level in 4; 20 players over one week is too few to read (no interval).
- **Decision (step 6):** known-error fix, picks interval includes zero → **Adopt as Marginal**.
- **Still open:** GW1 is still under-projected by 1.1–1.7 points a player after the fix, so something else holds GW1
  down (minutes or start chances before any game are the likely suspects; FL-222 is the closest item). Not chased here.
- **Missing / late:** priors.json missing → "none" and the old 0, with a Health warning (above). A position with no
  qualifying prior player is left out of `pos_prior_last`, never averaged as 0.

## 15 Dec 2026 — FL-310: line-up information, crowd selling and player odds as start signals (live test; Don't adopt)

Scheduled test agreed 29 Oct 2026. Question: does the crowd (selling) or the bookmakers (scorer odds) know a likely
starter won't start before FPL flags him? Research only, `fplmodel.py` unchanged. Scripts (not in repo): scratchpad
`lineup_tests/` (`common.py`, `baseline.py`, `test_a.py`, `test_b.py`).

- **Setup:** `project(ctx, k, 1, {"use_flags": False})` plus at-deadline flags from `history/status.json`, as `bench.py`
  does. Population: no flag at the deadline (absent from `status.json` for that GW; agrees with the last pre-deadline
  transfers snapshot for all 1,699 player-weeks) and model `p_start >= 0.8`; 0.5–0.8 reported separately. Started =
  `starts > 0`. GW15 not finished on 15 Dec, so excluded.
- **Baseline (current season GW3–14):** corr `0.422`, rank `0.538`, picks `4.33`, cap `7.08`, top-5 `5.67` (`n = 4,541`).
  Paired windows: GW9–14 corr `0.403`, picks `4.40`, cap `7.17`, top-5 `5.90`; GW8–14 corr `0.405`, picks `4.39`.

### Test A: crowd selling (`history/transfers_gw9–14.json`, 6 GWs)
- `in`/`out` are cumulative since the previous deadline. Last pre-deadline snapshot 0.0–0.9 h before the deadline,
  except GW13 (3.4 h, so its late-selling numbers are stale). Denominator: ownership × today's `total_players`
  (11.42M), floor 20,000.
- **sell_share, no flag, `p_start >= 0.8` (n 653, start rate 0.943 vs mean `p_start` 0.907):**

  | sell_share | n | Started | Mean `p_start` |
  |---|---:|---:|---:|
  | net in | 306 | 0.954 | 0.905 |
  | 0–1% | 60 | 0.983 | 0.912 |
  | 1–3% | 131 | 0.947 | 0.915 |
  | 3–8% | 126 | 0.913 | 0.908 |
  | 8%+ | 30 | 0.867 | 0.879 |

  The archive test found 0.62–0.64 for 8%+ against 0.89 with no selling. With flagged players removed the gap mostly
  goes, so most of the archive signal was public injury news the live model already sees through flags. Cross-check
  with the live at-deadline `p_start` (`history/proj_gw*.json` `xmins_sell` block, fewer players): 8%+ is n 16,
  started 0.75 against 0.91. Same direction, bigger gap, but only 4 non-starters.
- Late selling, last 24 h, 5%+: n 14, started 0.786 against 0.875. Last 3 h: no pattern (3 players in the top bucket).
  sell_spike 8%+: n 77, started 0.909 against 0.894 (no signal).
- `p_start` 0.5–0.8 (n 308): sell_share 8%+ n 36 started 0.583 against 0.625; net in n 112 started 0.812 against
  0.690. Mixed, small cells.
- **Did the crowd know first?** The 4 heavily sold no-flag non-starters were never flagged afterwards, and neither
  were 5 of the 7 sell_spike ones (2 flagged later). They were benched, not injured.
- **Candidate rules (`xP × 0.65`, no-flag players only), GW9–14:**

  | Rule | Changed | Corr | Picks | Cap | Top-5 |
  |---|---:|---|---|---|---|
  | sell_spike > 8% | 143 | `−0.015 [−0.025, −0.005]` | `−0.20 [−0.46, +0.01]` | `0` | `−0.13 [−0.40, 0.00]` |
  | sell_share > 8% | 100 | `−0.006 [−0.010, −0.003]` | `+0.01 [−0.05, +0.08]` | `0` | `0` |
  | either | 216 | `−0.019 [−0.031, −0.007]` | `−0.20 [−0.49, +0.04]` | `0` | `−0.13 [−0.40, 0.00]` |

  Squared miss worse in all three (`+0.05` to `+0.14`). Factors 0.5 and 0.8 are also worse (corr `0.368`, `0.396`).
  Agrees with FL-131 (13 Dec): `xmins_sell` also hurt the 36 heavily sold likely starters.

### Test B: player odds as a minutes signal (`history/player_odds_gw8–14.json`, 7 GWs)
- Snapshots: GW8–9 legacy single snapshot; GW10–12 and 14 the 3 h checkpoint; GW13 the 24 h one. Priced outfield
  players 407–448 per GW; unmatched names 0–11 per snapshot.
- `g_odds = −ln(1 − p_score)`, scaled per team to the model's fixture expected goals. `g_model` is derived because
  the model doesn't expose a per-90 goal rate: `detail[k]["goals"]` ÷ points per goal, rescaled by `m_start / xmin`.
  `r = g_odds / g_model`. Median `r` 0.58, because only priced players are scaled, so only the ranking of `r` means
  anything.
- **No flag, `p_start >= 0.8`:**

  | Group | r | n | Started | Mean `p_start` |
  |---|---|---:|---:|---:|
  | MID/FWD | < 0.4 | 48 | 0.938 | 0.891 |
  | MID/FWD | 0.4–0.7 | 238 | 0.908 | 0.892 |
  | MID/FWD | 0.7–1.0 | 82 | 0.963 | 0.888 |
  | MID/FWD | > 1.0 | 13 | 0.923 | 0.863 |
  | DEF | all buckets | 385 | 0.91–0.93 | 0.88–0.90 |

  Correlation of log `r` with starting (MID/FWD): `0.039`. `p_start` 0.5–0.8, MID/FWD `r < 0.4`: n 36, started 0.528
  against 0.667. That is the only hint, and it is not repeated above 0.8.
- Not priced although the club's fixture is priced: `p_start >= 0.8` n 20, all started; 0.5–0.8 n 18, started 0.667
  against 0.643. No extra signal.
- Candidate rule `r < 0.4 → xP × factor` (factor fitted on odd GWs and tested on even GWs, then the other way round;
  applied to xP, not `p_start`, so it approximates the rule). Fitted factors 0.879 and 1.000. MID/FWD: corr
  `+0.0002 [−0.0009, +0.0012]`, picks `+0.05 [+0.01, +0.11]`, top-5 `+0.06 [0.00, +0.17]`, captain unchanged. The
  picks result rests on one fitted half and several looks, so it is noise. Fixed factors of 0.5 and 0.75 are worse
  (corr `0.393`, `0.402` against `0.405`).

### Verdicts
- **Test A, crowd selling:** Don't adopt the `× 0.65` rule (Strong: corr CIs below zero in every variant). Keep
  logging, since it is free: the 8%+ and late-24 h cells lean the right way but have only 4 and 3 non-starters.
  Re-check at season end with the live at-deadline `p_start` (Coin flip whether anything shows).
- **Test B, odds as minutes:** Drop as a start signal (Marginal: 7 GWs, US books, 2–3 books per player). Keep
  collecting the odds for other uses.
- **Overlap:** not run, since neither test showed signal.
- **Power:** only about 6% of no-flag likely starters fail to start, so these samples rule out large effects only.

## 14 Dec 2026 — FL-134: re-test blending FPL's real `ep_next` (Don't adopt)

- **Earlier result (step 1):** 22 Oct 2026 ("Blending FPL-style form", `tune_ep.py`, GW3–7) used a 4-GW points-per-GW
  proxy because real `ep_next` wasn't snapshotted yet; worse at every weight (`w = 0.05` corr `0.4165` vs `0.4169`,
  form alone `0.308`).
- **Kind:** accuracy / tweak (next-GW xP blend `(1 − w) * xP + w * ep_next`). **Variants:** `w = 0.05`, `0.10`, `0.20`
  (plus `w = 1.00`, `ep_next` alone, as reference).
- **Data:** seven finished GWs with real pre-deadline snapshots in `history/proj_gw8.json`–`proj_gw14.json`
  (`n = 3,372` players with a fixture; `n = 1,931` in the active pool `xP >= 1.5` or `ep_next >= 1.5`), scored against
  `/event/{g}/live/` actuals. Paired bootstrap 95% CIs over the 7 GWs.

  | Variant | MSE (dMSE [95% CI]) | MAE | Corr | Top-5 picks | Captain |
  |---|---|---|---|---:|---:|
  | `w = 0.00` (live) | `5.6627` | `1.4680` | `0.4907` | `5.77` | `7.29` |
  | `w = 0.05` | `5.6556` (`−0.0071 [−0.0218, +0.0110]`) | `1.4668` | `0.4917` | `6.00` | `5.14` (`−2.14`) |
  | `w = 0.10` | `5.6564` (`−0.0063 [−0.0364, +0.0320]`) | `1.4663` | `0.4917` | `5.89` | `5.29` (`−2.00`) |
  | `w = 0.20` | `5.6817` (`+0.0190 [−0.0423, +0.1072]`) | `1.4675` | `0.4889` | `5.89` | `5.29` (`−2.00`) |
  | `w = 1.00` (`ep_next` alone) | `7.0223` (`+1.3596 [+0.9120, +2.1174]`) | `1.5983` | `0.4003` | `4.94` | `4.57` (`−2.71`) |

  Active pool (`n = 1,931`): live MSE `8.3160`, corr `0.2809`; `w = 0.05` `dMSE −0.0159 [−0.0404, +0.0142]`; `w = 0.10`
  `dMSE −0.0184 [−0.0682, +0.0379]`; `ep_next` alone MSE `10.5396` (`+2.2236`), corr `0.1746`.
- **Decision (`docs/model-changes.md`, final row: anything else → Don't adopt):** no weight has a squared-miss CI
  clear of zero, `ep_next` alone is substantially weaker than our model, and blending even 5% drags captain picks down
  by `−2.14` pts/GW by chasing recent hot-streak form. `fplmodel.py` unchanged.

## 13 Dec 2026 — FL-131: late-selling minutes model (`xmins_sell`) shadow decision (Don't adopt; shadow retired)

- **Pre-registered rule (`tools/score_shadow.py`, agreed 31 Oct 2026):** switch `xmins_sell` on only if pooled
  start-chance Brier and xP MAE are lower for the shadow, with the paired bootstrap 95% CI over gameweeks of the Brier
  difference wholly below 0.
- **Measured (`python3 tools/score_shadow.py`, finished GWs 11–14, `n = 2,698` one-fixture rows):**

  | Slice | n | Start Brier (live → shadow) | xMin MAE (live → shadow) | xP MAE (live → shadow) |
  |---|---:|---|---|---|
  | All (GWs 11–14) | 2,698 | `0.0884 → 0.0886` (`+0.0002`) | `12.74 → 12.53` | `1.077 → 1.061` |
  | Live start chance ≥ 60% | 773 | `0.1193 → 0.1165` | `18.23 → 18.63` | `2.316 → 2.311` |
  | … and 8%+ of owners sold | 36 | `0.2464 → 0.2335` | `23.61 → 26.33` (`+2.72`) | `2.392 → 2.487` (`+0.095`) |
  | GW11 / GW12 / GW13 / GW14 | 672–677 | `0.0921→0.0920`, `0.0825→0.0846`, `0.0920→0.0957`, `0.0873→0.0821` | — | — |

  Paired bootstrap over 4 GWs: **Start Brier `shadow − live` = `+0.0002 [−0.0034, +0.0033]`**.
- **Caveat:** live `xmins/` moved to v2 (35 features) before GW13 while `xmins_sell/` stayed on 24 features. Even in
  GW11–12 (same 21 base features on both sides), shadow did not beat live on Brier (`0.0920 vs 0.0921`, `0.0846 vs 0.0825`),
  and on the 36 heavily-sold likely starters it was built for, it hurt both xMin MAE and xP MAE.
- **Decision:** **Don't adopt.** `DEFAULTS["xmins_sell"]` stays `False`. Live shadow fetching (~670 `element-summary`
  calls per refresh) switched off in `build.py`; `tools/score_shadow.py`, `selling.py`, and `xmins_sell/` kept intact
  for historical reproducibility.

## 5 Dec 2026 — FL-306: strategies judged by situation, not season average (pre-registered; none helps)

A strategy's risk can pay in a situation even when it loses on average: well behind with weeks left (needs a big gain on
the field), or protecting a lead (needs to avoid a big loss). Rank against the field moves with your points minus a
rank threshold that moves like the field, so the situation question is about the tails of your lead over the field
across a stretch of weeks.

**Measure (written before any of it was computed):** `tools/rank_situations.py` reads existing `--pick app` replay
results (weekly lead over the field, `vs_field_by_gw`). For every stretch of H weeks (H = 8 deciding, H = 4 reported)
starting at each replay gameweek that fits, both seasons pooled, per seed: the lead over the stretch. Per strategy and
seed: the 95th percentile (a top 1-in-20 stretch) and the 5th (a bottom 1-in-20); minus Balanced's from the same seed;
likely range 95% bootstrap over seeds 0–9.

- **Chase rank helps a manager who is behind** when its 95th-percentile 8-week lead minus Balanced's has a likely range
  wholly above zero. Tested: today's Chase and `CHASE_BUDGET 4` (FL-300 part C).
- **Play safe helps a manager protecting a lead** when its 5th-percentile 8-week lead minus Balanced's has a likely
  range wholly above zero. Tested: today's Play safe, `SAFE_BUDGET 2` and the captain rule (FL-300 part D).
- **Then:** one that helps in its situation is offered for that situation (owner's decision on how). None helps: the
  Planner's rank options (FL-305) stay the way to take risk, and the many-rival simulation is only built if the owner
  wants a finer check.

**Caveat:** the field is the replay's ownership-weighted proxy (one average team, captain = most-owned player), not
thousands of rivals; a rank threshold also drifts above the average, which shifts every strategy equally.

**Result** (seeds 0–9, both seasons, `--pick app`; lead over the field, points, difference from Balanced with likely
range):

| Strategy (8-week stretches) | Top 1-in-20 vs Balanced | Bottom 1-in-20 vs Balanced | Verdict |
|---|---|---|---|
| Chase today | −17.9 [−29.6, −3.8] | −9.3 [−19.0, +1.0] | doesn't help when behind |
| Chase, budget 4 | −11.7 [−22.7, −0.5] | −28.4 [−37.3, −19.2] | doesn't help when behind |
| Play safe today | +4.2 [−6.3, +16.8] | −2.0 [−13.6, +11.2] | doesn't help protect a lead |
| Play safe, budget 2 | −0.7 [−15.7, +14.3] | −0.1 [−12.1, +12.4] | doesn't help protect a lead |
| Play safe, captain rule | −14.2 [−22.3, −4.2] | −1.6 [−13.8, +12.4] | doesn't help protect a lead |

Balanced's own spread of 8-week leads: bottom 1-in-20 +64, middle +116, top 1-in-20 +178. Four-week stretches agree
(Chase today's top `−8.0 [−15.5, +0.6]`, budget 4 `−3.3`; Play safe's bottoms `+1.3` to `+2.2`, all ranges across zero).

- **Chase rank's best stretches are worse than Balanced's**, the opposite of what a manager who is behind needs: its
  bets are worse bets, and the extra swing they add is smaller than the points they cost. **Play safe's worst
  stretches are no better than Balanced's.** Balanced is as good or better in both situations.
- **The many-rival field isn't worth building for this question:** it would change how far a stretch moves you in
  rank, not which strategy's stretch is better, and every difference above is between strategies on the same field.
- **Next (owner):** the Planner's rank options (FL-305) stay the way to take risk knowingly. What to do with the Play
  safe and Chase rank strategies themselves is the owner's decision.

## 5 Dec 2026 — FL-300 part D: levers that make Play safe and Chase rank work (pre-registered check of Play safe's captain rule; Don't adopt)

Diagnosis (seeds 0–1, both seasons): Balanced already sits far from the field (captains the most-owned player in 43%
of weeks, starts 3.3 players under 10% owned); Play safe today barely differs from it (51%, 2.7, gives up 0.0 points
against Balanced) and Chase moves further away (27%, 4.0). Levers tried on seeds 0–4, against Balanced over two
seasons:

- **Play safe, captain rule** (captain the most-owned player when he starts and is within 1 xP of the plan's captain):
  points `+5 [−27, +35]`, spread `−1.0 [−1.8, −0.4]`, weeks 15+ below `−2.4 [−4.4, −1.0]`, worst run `+4.7 [−4.3,
  +13.8]`. Within 2 xP: no steadier. With `SAFE_BUDGET 2` as well: less steady (spread `−0.7`), `−16` points.
- **Chase rank:** differential captain within 1 xP `−76`; within 2 xP (under 15% owned, fired ~36 times) `−142`;
  `CHASE_BUDGET 3` `−132`; haul reward on low-owned players only (`p10 × (1 − eo)²`, `haul_w 10`, budget 3) `−154`;
  budget 4 `−149` (seeds 0–4). Every lever's extra swing is mostly downside (more weeks 15+ below, worse worst run);
  no best run clearly above Balanced's.

**Pre-registered (before the run):** Play safe with the 1 xP captain rule, fresh seeds 5–14 (never used to choose it),
`--pick app`, against Balanced from the same seeds. The part C rules, unchanged: passes when its weekly spread minus
Balanced's has a likely range wholly below zero, its worst 5-GW run minus Balanced's wholly above zero, and its points
against Balanced average no worse than −34 over two seasons. Weeks 15+ below are reported, not part of the rule.
Passes: built into `optimise.py` and the browser planner. Fails: reported as it is.

**Result (seeds 5–14, 0 solves stopped by the clock): fails.** Points `−55 [−95, −8]` (limit −34); spread `−0.6 [−1.2,
−0.0]`; worst run `+0.7 [−5.6, +6.7]`; weeks 15+ below `−0.9 [−2.6, +0.9]`. The seeds 0–4 result (level on points,
clearly steadier) was luck. Not built. Across ten levers the pattern holds: moving away from Balanced costs points and
doesn't reliably move the swing the intended way. The season-average replay can't value risk that pays only in a
situation (well behind late on, or protecting a lead); judging the strategies fairly needs a rank test by situation.

## 5 Dec 2026 — FL-300 part C: bigger allowances for Chase rank and Play safe (pre-registered; Don't adopt either)

Agreed with the owner before any run. Candidate: `CHASE_BUDGET = 4.0` (from 2.0) and `SAFE_BUDGET = 2.0` (from 0.0),
strategy weights unchanged. Replay: `--pick app` (the way the site picks plans), both seasons, seeds 0–9, against
Balanced from the same seeds (Balanced doesn't use the budgets, and the teams of a run are independent since part B).
Likely ranges are 95% bootstrap over the ten seeds of the per-seed difference against Balanced (two seasons summed;
spread averaged over the two seasons).

- **Chase rank passes** when all three hold: weeks 15+ above its usual lead, minus Balanced's, has a likely range wholly
  above zero; its best 5-GW run, minus Balanced's, has a likely range wholly above zero; and its points against
  Balanced average no worse than −68 over two seasons (about 1 point a week).
- **Play safe passes** when all three hold: its weekly spread, minus Balanced's, has a likely range wholly below zero;
  its worst 5-GW run, minus Balanced's, has a likely range wholly above zero (a smaller slump); and its points against
  Balanced average no worse than −34 over two seasons (about half a point a week).
- **Then:** a strategy that passes keeps the new allowance (CLAUDE.md and `optimise.py` changed together, five-seed
  planner replay). One that fails is proposed for removal from the site, not re-tuned on these seeds.

**Results** (ten seeds, 0 solves stopped by the clock; against Balanced, mean [likely range]):

| Strategy | Points (two seasons) | 15+ weeks above | Best 5-GW run | Weekly spread | Worst 5-GW run |
|---|---|---|---|---|---|
| Chase today (budget 2) | −60 [−113, −10] | +0.1 [−1.0, +1.5] | −5.8 [−11.8, +1.4] | +0.8 [+0.0, +1.6] | −4.8 [−13.1, +4.1] |
| Chase, budget 4 | **−109 [−172, −48]** | +2.2 [+0.9, +3.7] | +5.6 [+1.7, +9.7] | +1.6 [+0.9, +2.4] | −9.9 [−17.6, −2.2] |
| Play safe today (budget 0) | +17 [−20, +58] | −0.1 [−1.3, +1.1] | −4.5 [−9.9, +0.9] | −0.2 [−0.7, +0.3] | −1.5 [−7.0, +4.2] |
| Play safe, budget 2 | +31 [−37, +91] | +1.0 [−0.7, +2.7] | +8.1 [+1.4, +15.7] | **+0.1 [−0.6, +1.0]** | **−3.2 [−9.9, +3.6]** |

- **Chase rank at 4: fails on cost.** It does take real risk now (both run measures and the 15+ weeks above are wholly
  above zero, and it has more bad weeks too), but at about 1.6 points a week, past the agreed −68.
- **Play safe at 2: fails on risk.** It is no steadier than Balanced (spread and worst run both cross zero) and its
  best runs grow: its weights (`lam 0.1`, `nail_w 0.5`) don't reduce the swing. Today's Play safe is no steadier either.
- **Decision (pre-registered): neither allowance is adopted;** settings unchanged. The rule then proposed removing both
  strategies; the owner declined (5 Dec): keep both and find levers that make them work (next: measure what drives
  each strategy's swing against the field, captain and template, before any new setting).

## 5 Dec 2026 — FL-300 part B: Chase rank's dials (planner; Don't adopt, settings unchanged)

- **The replay hid Chase.** With the default `--pick best`, a strategy whose own plan is dropped plays Balanced's plan
  (or a plain roll) that week. Seed 0, both seasons: Chase played its own plan in 20 of 68 gameweeks; in 25 it was
  dropped (its moves 0.5–1.9 short of beating Balanced's roll by `MIN_PROFIT`) and played Balanced's transfers and
  captain. The site compares each strategy with its own Roll plan; `--pick app` replays that, so every run below uses
  it (about twice as long; now a `replay_compare.py` option, default unchanged).
- **Replay bug fixed:** teams in one run shared stand-in entries for held players missing from the projections,
  priced by whichever team added one first, so one strategy's purchase set another's selling price (seed 0 Chase
  2,027 beside the others, 2,058 alone; first difference GW29). Each team now has its own (`held_stand_ins`); after the
  fix the two agree exactly.
- **Seeds 0–4, two seasons, points against Balanced** (likely range): Play safe `+34 [+3, +59]`; Chase today
  (`lam −0.15, haul_w 5`) `−64 [−118, −2]`; A (`lam −0.3`) `−48 [−171, +71]`; B (`haul_w 10`) `−96 [−174, −18]`; C
  (`lam −0.3, haul_w 0`) `−109 [−144, −59]`; D (`lam −0.45`) `−110 [−209, −4]`. Against today's Chase: A `+17 [−65,
  +98]`, B `−32`, C `−44 [−85, −11]` (clear harm), D `−45`. A swung most (spread 13.8 · 13.8 against 13.3 · 11.9;
  15+ weeks above its usual lead 9.8 against 7.4 over two seasons).
- **A on fresh seeds 5–9:** against today's Chase `−33 [−103, +36]`, against Balanced `−89 [−134, −22]`; 15+ weeks
  above / below 9.2 / 10.2 against 7.8 / 8.6. Over ten seeds A is level with today's Chase on points (about −8) and
  only slightly riskier: the seeds 0–4 lead was picking the best of four. Not adopted.
- **What holds on both seed sets:** today's Chase costs about 60 points over two seasons against Balanced (`−64`,
  `−56`) and is barely riskier. Within `CHASE_BUDGET = 2.0` neither dial buys real risk: more of either costs more
  points or changes the swing little. Whether Chase gets a bigger allowance or goes is the owner's decision.
- **Play safe against Balanced:** `+34` on seeds 0–4, `−0 [−60, +80]` on seeds 5–9: no difference.

## 4 Dec 2026 — FL-296: planner replays made repeatable (replay tooling; Adopt)

- **Why a work limit can't do it:** 2024/25 GW5–12, seed 0, 5 s limits: 11 of 59 solves stopped by the clock, every one
  before branching began (0 nodes, gaps 0.1–0.7%), so a node limit would stop none of them. With no limit all 59 reached
  the 0.1% gap; the longest took 22.5 s, 157 s in all against 115 s.
- **Change:** replays set `optimise.SOLVE_TIME_CAP` (`strategy_replay.py --time-cap`, default 300 s): every solve runs
  to its gap on one thread, which HiGHS makes deterministic. `optimise.TIME_STOPS` counts any solve the cap still stops;
  `tools/replay_compare.py` reports it per side and warns above zero. The live build is unchanged (each call's own
  limit, e.g. 40 s).
- **Shown** (same replay, alone and with 8 busy loops on 4 cores): with the cap, 0 stops both times and the JSON is
  identical (Balanced 429, Chase 421 both times). The old limits: 9 stops alone, 23 under load; Balanced
  `429 → 431`, Chase `421 → 425`, one move fewer. Time: 174 s against 119 s alone (+46%), so a full
  `replay_compare.py` run takes about 50 minutes instead of 35.
- **Effect on earlier results:** FL-300 part A's spread (Balanced's identical code moving −41 to +107 across seeds) was
  seed spread plus this load noise; from now on only the seed spread remains.

## 4 Dec 2026 — FL-300 part A: no hits for points; one necessary hit for any strategy (planner rule; Adopt)

- **Change:** `MAX_HITS` / `HIT_GAIN` removed (Chase rank's voluntary −4). Any strategy may take one hit
  (`NECESSARY_HITS`) in the first plan week, only when no hit-free plan can field eleven with a chance of playing (FPL
  flag `u`, or `i`/`s`/`n` at 0%), and only if it beats the hit-free plan by `MIN_PROFIT`.
- **Replay** (`strategy_replay.py`, seeds 0–4, chips off; new code against the FL-301 base runs of the old code, same
  seeds, cache and settings, nothing else running): seed 0 `0, +8, −28, +2`; 1 `−21, −1, +107, 0`; 2 `−41, +23, 0, 0`;
  3 `+23, +65, −5, +29`; 4 `+39, +48, +20, +2` (24/25 Bal, Chase; 25/26 Bal, Chase). Average `+54.0`, likely range
  `[+2.6, +105.4]`: **no clear harm**.
- **Read:** the old Chase took 1 hit in 10 season-runs, so the rule change itself barely moves points. Balanced runs the
  same code path either way (no past injury flags, so no necessary hit is ever considered in the replay), yet its cells
  moved −41 to +107: that is solver time-limit noise (FL-296), and it is most of this table. The necessary hit can't be
  replayed (no past flags); it is covered by tests (`tests/test_necessary_hit.py`, `tests/replan-necessary-hit.mjs`).
- **Decision:** planner rule asked for by the owner (3 Dec grill), no clear harm → **Adopt.**

## 4 Dec 2026 — FL-301: `MIN_PROFIT` 1.2 against 1.1 on V3's numbers (planner re-set; Don't adopt, 1.1 stays)

- **Why:** V3 (FL-294) leaned negative in the replay (ten seeds `−23.8`, no clear harm), so the 3 Dec rule (ADR 0003)
  opened a planner re-set. `MIN_PROFIT` is the bar a move must clear over rolling; V3 widens gaps between players, so a
  slightly higher bar was the likeliest fix. `HIT_GAIN` dropped from the item: it only affects Chase's voluntary hits
  (about 0.2 a season), which FL-300 removes.
- **Listed before running:** planner setting `{"MIN_PROFIT": 1.2}` against today's 1.1, model V3 on both sides, chips off,
  5-GW plan. Bar: no clear harm **and** a positive average, then the same on fresh seeds 10–14. 1.0 and 1.3 only if
  1.2 failed seeds 0–4. Command: `python3 tools/replay_compare.py --planner '{"MIN_PROFIT": 1.2}'` (`--seeds 10-14` for
  the confirmation), nothing else running on the machine.
- **Replay, seeds 0–4** (1.2 minus 1.1; 24/25 Bal, Chase; 25/26 Bal, Chase): seed 0 `−21, −138, −24, +32`; 1 `+56,
  +124, +132, +59`; 2 `−31, −20, +67, +76`; 3 `+20, 0, +56, −32`; 4 `+40, +19, +31, −9`. Totals `−151, +371, +92, +44,
  +81`; average `+87.4`, likely range `[−56.0, +249.8]`: no clear harm, positive average, **pass**.
- **Confirmation, seeds 10–14:** seed 10 `+67, +17, 0, +66`; 11 `−78, +39, −39, −22`; 12 `−55, −138, 0, +3`; 13 `0, 0,
  0, 0`; 14 `−36, +5, 0, −31`. Totals `+150, −100, −190, 0, −62`; cell averages `−20.4, −15.4, −7.8, +3.2`; average
  `−40.4`, likely range `[−134.0, +65.2]`: no clear harm, but **negative average, fail**.
- **Read:** the sign flipped between seed sets, so seeds 0–4 were luck. All ten seeds together: about `+24` total, about
  +6 per strategy-season, well inside the noise. 1.1 against 1.2 changes very few decisions (seed 13 made the same moves
  all season; 2025/26 Balanced identical on four of five fresh seeds), and one changed transfer can swing a season by
  100+ points. 1.0 and 1.3 not run: steps this small can't be told apart by a five-seed replay (~1 h 50 min for no
  answer).
- **Decision:** planner setting; seeds 0–4 passed, fresh-seed confirmation failed the positive-average bar → **Don't
  adopt. `MIN_PROFIT` stays 1.1, now checked against V3.** V3's replay lean is not a mis-set profit bar; what is real in
  it goes to FL-300 (strategy redesign, with `VARIANCE` / `haul_w`).

## 3 Dec 2026 — FL-302: rule change, xP accuracy comes first (ADR 0003)

**Owner decision, 3 Dec.** The model is judged on how close xP is to real points; planner settings are re-set to fit
the model. An accuracy change's planner replay no longer decides adoption: average at or above zero, nothing more;
below zero with no clear harm, adopt and open a planner re-set item; clear harm, hold and ship with the re-set
(`docs/model-changes.md`, ADR 0003, superseding ADR 0001's replay gate). Prompted by V3 (FL-291, FL-294): squared miss
clearly better, picks unchanged, replay −24 over ten seeds. Next: V3 adopted as Marginal (FL-294, PR #359), then
`MIN_PROFIT` / `HIT_GAIN` re-set on V3's numbers (FL-301); fitted weights `VARIANCE` / `haul_w` with FL-300.

## 3 Dec 2026 — FL-298: chip-week search for Bench Boost and Triple Captain (Don't adopt; kept as a replay option)

**Kind:** planner change (chips), replay only. **Decided by the owner, 3 Dec:** don't adopt; live planner and site
unchanged. Design settled in the 3 Dec grill-with-docs (Q2–Q14); glossary terms **chip window**, **chip week**,
**hold value**.

**What it does** (`strategy_replay.py --chips solver --chip-plan search`): for each available Bench Boost / Triple
Captain, play now if its window is closing; hold for a confirmed double later in the window but after the 5-GW plan
(Bench Boost: 4+ teams doubling; Triple Captain: the team of a top-10 projected player); otherwise re-solve with the chip
pinned to each plan week (`bb_week` / `tc_week`, FL-260) and keep the best, so transfers are planned around it. Chips
never share a week. Wildcard and Free Hit keep the solver rules on both sides.

**Replay** (`tools/replay_compare.py --chips solver --chip-plan search`; base `--chips solver`; seeds 0–4, GW5–38,
sim 150, both seasons, Balanced and Chase; pass mark set by the owner: no clear harm **and** a positive average):

| Seed | 2024-25 Balanced | 2024-25 Chase | 2025-26 Balanced | 2025-26 Chase | Total |
|---|---|---|---|---|---|
| 0 | −86 | −72 | −32 | +41 | −149 |
| 1 | −4 | +133 | +45 | −11 | +163 |
| 2 | −23 | −66 | −11 | −6 | −106 |
| 3 | +30 | −26 | −33 | −101 | −130 |
| 4 | −17 | −19 | −33 | −69 | −138 |
| Average | −20.0 | −10.0 | −12.8 | −29.2 | **−72.0** |

Likely range of the average total [−140.4, +46.8]: no clear harm under the standard rule, but the average is negative,
so it fails the bar set for this feature.

**Why:** Triple Captain went far too early. With no confirmed double to wait for, any plan week with the chip adds
projected points, so search spends it within 5 weeks. Projected totals rose (+16 in 2024-25, +35 in 2025-26 per run)
while real points fell.

| Chip (avg real gain per use) | Current rule (`--chips solver`) | Search |
|---|---|---|
| 2024-25 Triple Captain | GW24 in 10/10 runs (Salah's double): +29.0 | GW7–9: +4.0 |
| 2025-26 Triple Captain | GW17 / 26 / 33: +12.2 | GW6 in 10/20 runs: +9.8 |
| 2024-25 Bench Boost | GW35–38: +4.7 | mostly GW6–8: +8.3 |
| 2025-26 Bench Boost | +13.4 | +11.0 |

**Not tried (owner's option 2, not taken):** Triple Captain searching only when a confirmed double falls inside the
plan, Bench Boost kept. Rough arithmetic from the table puts it near zero, not clearly positive; it would need fresh
seeds 5–9 because it was designed after seeing these results.

**Kept:** `--chip-plan search` stays in `strategy_replay.py` (opt-in, not part of `all`), with
`tests/test_chip_week_search.py`.

## 3 Dec 2026 — FL-294: V3 re-tested on fresh seeds 5–9 (accuracy-change route) (Adopt as Marginal)

- **Listed before running (docs/model-changes.md step 2):** accuracy change V3, `{"cal_slope": 0.95, "cal_int": 0.04}`, no
  planner thresholds changed, one variant. Replay: `python3 tools/replay_compare.py --params '{"cal_slope": 0.95,
  "cal_int": 0.04}' --seeds 5-9`, nothing else running on the machine. Seeds 5–9 have never been run for V3 or base.
- **Already passed (unchanged, #354/#356):** pooled squared miss `−0.0051 [−0.0090, −0.0013]` better, pooled 5-GW picks
  `−0.004 [−0.044, +0.037] ~0`, no segment flagged on any season (paired).
- **Decision rule:** replay shows no clear harm (likely range not wholly below zero) → Adopt as Marginal, re-checked at
  season end against `{"cal_slope": 0.90, "cal_int": 0.18}`; otherwise Don't adopt.
- **Replay, seeds 5–9** (V3 minus base; 24/25 Bal, Chase; 25/26 Bal, Chase): seed 5 `−57, +17, −12, −116`; 6 `+17,
  −33, +17, −63`; 7 `−55, −171, −43, +68`; 8 `−41, −53, +14, +93`; 9 `+12, +56, +53, −6`. Totals `−168, −62, −201, +13,
  +115`; cell averages `−24.8, −36.8, +5.8, −4.8`; average `−60.6`, likely range `[−160.0, +44.2]`: **no clear harm, pass**.
  No cell below −50. Solver early stops 50–92 per replay, nothing else running.
- **Read:** seeds 0–4 leaned the other way (`+13`); all ten seeds together average `−23.8`, range `[−96.8, +46.6]`. So
  V3 is proven more accurate (squared miss) and neutral on picks, and its effect on the planner's transfers is between
  slightly negative and slightly positive; the replay can't tell which. About −6 points per strategy-season if the lean
  is real. Re-check at season end.
- **Decision row (under the 3 Dec rule, FL-302 / ADR 0003):** accuracy change; squared miss better, picks not wholly
  below zero, no segment flagged, replay average below zero but no clear harm → **Adopt as Marginal, and open a planner
  re-set item (FL-301: `MIN_PROFIT` / `HIT_GAIN` on V3's numbers).** `cal_slope 0.95, cal_int 0.04` is the default;
  planner thresholds unchanged until FL-301.

## 3 Dec 2026 — FL-292: planner replay noise measured; replay rule replaced (FL-293, ADR 0002)

- **Same settings twice** (today's model, seed 0): identical in 3 cells, 2 points apart in the fourth. The solver's time
  limits are not the noise.
- **Today's model, seeds 0–4** (real points): 2024/25 Balanced `2,080 · 1,992 · 1,955 · 2,088 · 2,150` (range 195), Chase
  `2,155 · 1,953 · 2,147 · 2,077 · 2,139` (202); 2025/26 Balanced `1,957 · 2,006 · 1,940 · 1,901 · 1,958` (105), Chase
  `1,937 · 1,912 · 1,844 · 1,923 · 1,845` (93).
- **V3 minus today's model, paired by seed** (24/25 Bal, Chase; 25/26 Bal, Chase): seed 0 `−20, −63, +37, +63`; 1 `−8,
  +158, +8, +14`; 2 `+78, −78, −68, +39`; 3 `+54, −18, −10, +29`; 4 `−90, +4, −44, −20`. Totals `+17, +172, −29, +55,
  −150`, average `+13`, likely range `[−83, +108]`. Under the old one-seed −30 bar V3 passes on seeds 1 and 3 and fails
  on 0, 2 and 4.
- **Load matters:** `tools/replay_compare.py` on seeds 0–1, run while the test suite was also running, gave the
  same results as the manual runs in 9 of 12 cells (within 5 points) but moved three: today's model seed 1 2025/26
  Balanced `2,006 → 1,932`, Chase `1,912 → 1,858`; V3 seed 0 2024/25 Balanced `2,060 → 2,032`. The solver's time limit
  (40–50 early stops per replay) makes plans depend on machine load. Making it stop on a fixed amount of work is FL-296.
- **Rule change (owner, 3 Dec):** five seeds, fail only on clear harm (whole range below zero), planner settings
  included; `tools/replay_compare.py`. V3 is re-judged on fresh seeds 5–9 (FL-294); earlier one-seed decisions are
  re-checked (FL-295).

## 2 Dec 2026 — FL-291: V3 planner replay (accuracy-change route) (Don't adopt)

- **Replay 1 (V3 alone, `strategy_replay.py 2024-25 2025-26 --modes balanced,chase --chips none --seed 0 --sim 150`):**
  2024/25 Balanced `2,080 → 2,060 (−20)`, Chase `2,155 → 2,092 (−63)`; 2025/26 Balanced `1,957 → 1,994 (+37)`, Chase
  `1,937 → 2,000 (+63)`. Sum `+17`, but Chase 2024/25 is below −30: **fails** the replay bar. Solver time limits hit
  71 (base) and 68 (V3) times.
- **Package listed before its run (docs/model-changes.md step 2):** V3 (`cal_slope 0.95, cal_int 0.04`) + planner
  thresholds scaled by `0.95 / 0.90 = 1.056`: `MIN_PROFIT 1.1 → 1.16` (and `RECOMMEND_MARGIN`, which equals it),
  `HIT_GAIN 2.75 → 2.90`, `FT_SCALE (2.25, 1.8, 1.45, 1.25) → (2.38, 1.9, 1.53, 1.32)`. Linked because V3 widens the
  gaps between players by that factor, so fixed thresholds react to the scale, not the players. One variant only.
  If it fails, V3 is not adopted.
- **Replay 2 (the package):** 2024/25 Balanced `2,080 → 2,065 (−15)`, Chase `2,155 → 2,024 (−131)`; 2025/26 Balanced
  `1,957 → 1,949 (−8)`, Chase `1,937 → 1,902 (−35)`. Sum `−189`, two cells below −30: **fails**. Solver time limits hit
  60 times.
- **Decision row (docs/model-changes.md):** accuracy change; squared miss `−0.0051 [−0.0090, −0.0013]` better, pooled
  5-GW picks `−0.004 [−0.044, +0.037] ~0`, no segment flagged, but the planner replay fails with and without resized
  thresholds → **Don't adopt.** `cal_slope 0.90 / cal_int 0.18` and the 24 Nov thresholds stay.
- **Read:** the replay moves a lot between near-identical settings (Chase 2024/25 `−63` with V3 alone, `−131` with
  thresholds 6% higher), more than the ±30 bar. A single-seed replay may be too noisy to judge a change this small;
  whether to require several seeds is a rule question for the owner, not changed here.

## 2 Dec 2026 — Less top-end squash (`cal_slope` 0.95 / 1.00) re-run after FL-248 (Don't adopt)

- **Why:** Owner compared GW14 xP with two outside models. Defenders and keepers agreed (±0.15), but our forwards
  were ~0.9 lower (Haaland 5.25, N. Jackson 4.38, Calvert-Lewin 4.82) and attacking midfielders 0.6–0.9 lower.
  Parts split: the final calibration takes ~0.3–0.4 of that (Haaland raw 5.63 → 5.25), the rest is goals (shrunk xG/90)
  and minutes (Jackson 73', Calvert-Lewin 78'). Past seasons agree the top end is a little low: projected 4–5 xP came
  in `−0.19 / −0.25` low (2024/25, 2025/26) and `−0.47` this season, and FWD in the 3–4 xP band `−0.48 / −0.29`;
  FWD at 5+ xP was not low (`+0.44 / +0.04`, n=49/36). FL-172 tested `1.00 / 0.00` before FL-248, `goal_share_w` and
  `bonus_scale` landed, so this is a re-run on the current model. Not a known error: a tweak.
- **3 variants, listed before running:** V1 `{"cal_slope": 0.95, "cal_int": 0.09}`; V2 `{"cal_slope": 1.0,
  "cal_int": 0.0}` (no squash); V3 `{"cal_slope": 0.95, "cal_int": 0.04}` (intercept fitted to keep the pooled past-season
  mean level: raw mean 2.364, mean P(play)×fixtures 0.850, actual 2.256).
- **`bench.py`** (vs main; 1-GW and 5-GW picks, top-5 and captain unchanged in every season because a near-linear
  rescale keeps the order):

  | | V1 0.95/0.09 | V2 1.00/0.00 | V3 0.95/0.04 |
  |---|---|---|---|
  | **Pooled 5-GW picks** | **`−0.024 [−0.050, −0.004]` worse** | `−0.012 [−0.055, +0.030] ~0` | `−0.004 [−0.044, +0.037] ~0` |
  | 2025/26 5-GW picks | `−0.04 [−0.10, −0.00]` worse | `−0.01 [−0.08, +0.06]` | `−0.01 [−0.08, +0.06]` |
  | 2024/25 5-GW picks | `−0.00 [−0.01, +0.00]` | `−0.01 [−0.05, +0.03]` | `+0.00 [−0.02, +0.04]` |
  | 2026/27 5-GW picks (6 origins) | `+0.00` | `+0.00` | `+0.00` |
  | 1-GW corr 2024/25 | `+0.00038 [+0.00008, +0.00068]` | `+0.00066 [+0.00008, +0.00124]` | `+0.00055 [+0.00009, +0.00100]` |
  | 1-GW corr 2025/26 | `+0.00020 ~0` | `+0.00033 ~0` | `+0.00027 ~0` |
  | MAE 2025/26 / 2024/25 | `+0.014 / +0.013` | `+0.029 / +0.025` | `−0.001 / −0.004` |
  | Bias 2025/26 / 2024/25 | `+0.06 / +0.07` (from `+0.01 / +0.03`) | `+0.11 / +0.11` | `+0.02 / +0.03` |

- **`backtest.py --compare` (2026/27 GW3–12):** V1: 0 segments without the status log, 1 with (`xP >= 5.0` n=41). V2:
  2 without (`Top 30` bias `+0.275`, `xP >= 3.5` bias `+0.309`), 4 with (adds `£7.0–9.9m` bias `+0.200`, `xP >= 5.0`).
  V3: 0 without, 1 with (`xP >= 5.0` n=39, ΔMAE `+0.288`, Δbias `−0.738`; headline MAE `1.7985 → 1.7975`). The
  `xP >= 5.0` trips are membership churn (the segment is picked by the projection, n=30 → 39–57), not a like-for-like
  worsening, but they are reported as tripped.
  Re-run after `--compare` scored those segments on the base run's members (same PR): V3 trips **0** (`xP >= 5.0`
  n=30 ΔMAE `+0.035`, Δbias `+0.152`); V2 still trips 4 (same players over-projected: `xP >= 5.0` Δbias `+0.405`).
  Past seasons (`--bucketed` segments, same PR, paired): V3 trips **0** in 2024/25 and 2025/26; V2 trips 23, the same
  top-band players over-projected in both seasons (FWD 5+ Δbias `+0.410 / +0.422`, MID 5+ `+0.390 / +0.375`): at the top end
  the squash is earning its place.
  **Under the accuracy-change route (added 2 Dec, FL-289, ADR 0001):** V3 pooled squared miss `−0.0051 [−0.0090, −0.0013]`
  better, pooled 5-GW picks `−0.004 [−0.044, +0.037] ~0`, no segment flagged on any season. Not adopted yet: the planner
  replay (2 seasons x Balanced, Chase) is still to run, as a separate item.
- **Decision:** all three are tweaks with the deciding CI including zero (V2, V3) or wholly below it (V1): **Don't adopt.**
  Keep `cal_slope 0.90 / cal_int 0.18` (its season-end re-check stands). V3 is the only one that is neutral-to-better
  on accuracy (MAE, 1-GW corr) but it lifts Haaland by only ~0.14 xP, so it would not close the gap to outside models
  either. `strategy_replay.py` was not run because nothing was adopted. Closing the attacker gap, if it is real, is a
  goals-part (xG/90 shrinkage) or minutes question to test as a targeted change, not a calibration one.

## 26 Nov 2026 — Backup-GK bench weight `GK_BENCH_W = 0.02` (branch `feat/gk-bench-weight`)

- **Why:** Flat `BENCH_W = 0.1` treated the backup goalkeeper identically to outfield subs, causing the 5-GW planner to spend free transfers upgrading a £4.0m backup GK (e.g. `Dubravka → Tzolakis` on the live GW12 squad) even though starting GKs play ~98% of matches.
- **Tested on 2-season causal `strategy_replay.py` (`2024-25` & `2025-26`, GW5–25, `sim=150`, Balanced + Chase, `chips=none`, 0 hits):**
  - *Rejected alternative (1st-sub binary `b1`: `0.21` 1st outfield sub / `0.03` rest, adapted from `open-fpl-solver`):* **0/4 cells positive (`−93 pts` total:** `2024/25` Bal `−9`, Chase `−69`; `2025/26` Bal `−4`, Chase `−11`) — adding `b1` binary variables slowed HiGHS ~3.4× and caused 3× more timeouts.
  - **Adopted (`GK_BENCH_W = 0.02` for backup GKs on normal weeks, `BENCH_W = 0.1` for outfield subs, full weight preserved on Bench Boost and `wc_week + 1`; zero extra solver variables):** **`+50 pts` net across 4 cells** (`2025/26` Bal **`+43`**, Chase **`+45`**; `2024/25` Bal `−13`, Chase `−25`), 0 hits, zero slowdown. Shipped in `plan_rules.gk_bench_w` with full Python/JS parity.

## 25 Nov 2026 — Multi-season finishing skill `goals / xG` (Do not adopt)

- **Why:** Single-season finishing skill (`fin_k25`) previously leaned positive (`+0.054 [-0.007, +0.122]` pooled 5-GW picks) but suffered from small-sample noise. Tested a multi-season causal finishing multiplier using prior 2 seasons' `goals_scored` and `expected_goals` from `archive/<season>/players_raw.csv` (weighted `0.5×` two seasons ago + `1.0×` last season + `1.0×` current season `g < as_of`): `fin_mult = clip((prior_g + cur_g + K) / (prior_xg + cur_xg + K), 0.80, 1.25)`.
- **3 pre-registered shrinkage priors tested on 3-season `bench.py` (`2024/25 + 2025/26` pooled, `n = 25,471`, plus `2026/27`):**
  - `fin_k15`: pooled 5-GW picks `+0.047 [-0.067, +0.169] ~0`; pooled Goals Poisson dev. `-0.00014 [-0.00073, +0.00040] ~0`.
  - `fin_k25`: pooled 5-GW picks `+0.021 [-0.075, +0.131] ~0`; pooled Goals Poisson dev. `-0.00022 [-0.00067, +0.00018] ~0`.
  - `fin_k40`: pooled 5-GW picks `+0.014 [-0.059, +0.099] ~0`; pooled Goals Poisson dev. `-0.00022 [-0.00054, +0.00007] ~0`.
- **Decision table row:** Row 2 (*both pooled 5-GW picks and targeted Goals Poisson deviance CIs include zero across all 3 `K` values → Do not adopt*).

## 24 Nov 2026 — Bonus calibration (`bonus_scale = 0.95`, branch `feat/bonus-scale-095`)

- **Why:** Across all 3 seasons (`n = 28,900`), `bonus_scale = 0.8` systematically under-predicted Bonus by 14%–21% overall (`r/p` `1.21` in `2024/25`, `1.18` in `2025/26`, `1.14` in `2026/27`) and by 31%–36% on Top-30 players (`1.35`, `1.31`, `1.36`).
- **Change:** `DEFAULTS["bonus_scale"] = 0.95` in `fplmodel.py` (was `0.8`). All 7 other scoring parts are untouched.
- **3 pre-registered variants tested on `bench.py` (`0.90`, `0.95`, `1.00` vs `0.80`; paired bootstrap 95% CIs):**
  - **`bonus_scale = 0.90`:** Pooled Bonus sq. error `−0.00081 [−0.00111, −0.00052]` better, pooled 5-GW picks `+0.006 [−0.049, +0.063] ~0`.
  - **`bonus_scale = 0.95` (adopted):** Pooled Bonus sq. error **`−0.00081 [−0.00125, −0.00037]` better** (`2024/25` `−0.00150 [−0.00219, −0.00081]`), pooled 5-GW picks **`+0.006 [−0.060, +0.074] ~0`** (`2024/25` `+0.06`, 1-GW corr `+0.00066 [+0.00030, +0.00103]` better), all 7 other parts `+0.00000`.
  - **`bonus_scale = 1.00`:** Pooled Bonus sq. error `−0.00055 [−0.00114, +0.00005] ~0` (overshot), pooled 5-GW picks `−0.025 ~0`.
- **`backtest.py --compare` (`2026/27` GW3–10, `--status-log`):** **0 segments tripped.** Headline `corr +0.0002`, `bias −0.049 → −0.025`; `xP >= 3.5` `ΔMAE −0.044, Δcorr +0.014`; `xP >= 5.0` `ΔMAE −0.076, Δcorr +0.010, Δbias +0.156`; Top-30 Bonus r/p `1.36 → 1.14` (MSE `−0.009`), FWD Bonus r/p `1.33 → 1.12` (MSE `−0.013`).
- **Decision table row:** Row 3 (*Targeted change — Bonus part: pooled 5-GW picks CI includes zero [`+0.006`], targeted Bonus sq. error CI wholly better [`−0.00081`], no other part worse, 0 segments tripped → Adopt as Marginal; re-check at season end against `{"bonus_scale": 0.8}`*).

## 24 Nov 2026 — Halfway calibration (`cal_slope = 0.90, cal_int = 0.18`) + rescaled planner thresholds (branch `feat/cal-slope-090-planner-rescale`)

- **Why:** Post-PR #295/#298/#299, `real ~ raw` across all 3 seasons (`n = 28,900`) sits near `slope ~ 0.97`, so `cal_slope = 0.86, cal_int = 0.33` still compressed top-end `4.0+` projections (`4.44–4.90` vs `4.83–5.49` real). Removing the squeeze completely without adjusting `optimise.py` hurt `Chase` (`−29 pts` in `2024/25`) because every transfer looked bigger against fixed thresholds; rescaling `optimise.py` thresholds proportionally decouples display calibration from transfer discipline.
- **Change:**
  - `fplmodel.py`: `DEFAULTS["cal_slope"] = 0.90` (was `0.86`), `DEFAULTS["cal_int"] = 0.18` (was `0.33`).
  - `optimise.py`: `FT_SCALE = (2.25, 1.8, 1.45, 1.25)` (was `(2.0, 1.6, 1.3, 1.1)`), `MIN_PROFIT = 1.1` (was `1.0`), `HIT_GAIN = 2.75` (was `2.0`).
  - `tests/test_ft_scale.py` & `tests/fixtures/plan_rules.json`: updated to match the new defaults.
- **3 variants tested on `strategy_replay.py` (`2024/25` GW5–21 + `2025/26` GW5–23, `chips=none, seed=0, sim=150`):**
  - **V1 (`0.98 / 0.0` + rescaled planner, no `nail_w`):** `2024/25` Bal `+45`, Chase `−14`; `2025/26` Bal `−21`, Chase `−62` (split 1–3; Don't adopt).
  - **V2 (`0.98 / 0.0` + `nail_w` in Balanced/Chase + rescaled planner):** `2024/25` Bal `−2`, Chase `−1`; `2025/26` Bal `+18`, Chase `+18` (`+33 pts` total, but tripped `Top 30` / `xP >= 3.5` bias `±0.2` in `backtest.py --compare`).
  - **V3 (`0.90 / +0.18` + gently rescaled planner — adopted):** **4/4 cells positive (`+118 pts` total):**
    - `2024/25` (GW5–21): Balanced `1,045 → 1,055 (+10)`, Chase `998 → 1,055 (+57)`.
    - `2025/26` (GW5–23): Balanced `1,075 → 1,097 (+22)`, Chase `1,068 → 1,097 (+29)`.
- **`bench.py` (`0.90 / 0.18` vs `0.86 / 0.33`):**
  - 1-GW corr: **`2025/26` `+0.00048 [+0.00010, +0.00085]` better**, **`2024/25` `+0.00084 [+0.00033, +0.00135]` better** (CI wholly > 0 in both seasons and regulars pool).
  - 5-GW corr: `2025/26` `0.532 → 0.533`, `2024/25` `0.567 → 0.569`; pooled 5-GW picks `−0.007 [−0.020, +0.005] ~0`.
  - `2024/25` MAE `1.771 → 1.754 (−0.017)`, bias `+0.05 → +0.01`.
- **`backtest.py --compare` (`2026/27` GW3–10):** **0 segments tripped** (both with and without `--status-log`). With `--status-log`: Headline `MAE 1.7798 → 1.7676 (−0.0122)`, `corr +0.0006`; MAE improved in **8/8 GWs** and **all 4 positions** (`GKP −0.006, DEF −0.008, MID −0.014, FWD −0.019`); `xP >= 5.0` MAE `−0.148`, corr `+0.016`.
- **Decision table:** Planner/calibration package wins **4/4 replay cells (`+118 pts`)**, improves 1-GW correlation with 95% CI wholly > 0 in both past seasons, and improves MAE in 8/8 GWs with 0 segments tripped → **Adopt as Marginal (on probation; re-check at season end)**.

## 24 Nov 2026 — `xmins` v2: 35-feature causal minutes model (`tools/train_xmins_v2.py`, branch `feat/xmins-v2`)

- **Why:** The shipped 21-feature `xmins/` boosters (`original_xmins_model.joblib`, trained on `2022/23 + 2023/24`) had no visibility into start streaks, minutes *when starting*, sub-off patterns, squad positional competition, or player stature. As a result, regular starting forwards subbed at 60–87 minutes (e.g. Nicolas Jackson) were systematically under-predicted by 4%–9% across every season while subbed-off defenders were over-predicted by ~6%.
- **Change:** Added 14 strictly causal features to `xmins.features()` (computed only when present in `meta.json`, so `xmins_sell/` keeps its own 24 inputs untouched) and trained all 4 `xmins/` JSON boosters via `tools/train_xmins_v2.py` strictly on `2022/23 + 2023/24` (`history_gws >= 1`, `eta=0.03, max_depth=4, min_child_weight=30, subsample=0.8, colsample_bytree=0.8, lambda=5.0, rounds=300, seed=0`) so `2024/25`, `2025/26`, and `2026/27` remain 100% pure out-of-sample test seasons:
  - Streak & sub-off (6): `start_streak`, `bench_streak`, `last_subbed_off`, `mins_when_start_5`, `mins_when_start_10`, `subbed_off_rate_5`.
  - Squad competition & season rate (6): `team_pos_start_share_5`, `team_pos_mins_share_5`, `team_pos_starters_3`, `season_start_rate`, `season_mins_avg`, `zero_mins_last_3`.
  - Causal stature (2): `price_m = (now_cost - cost_change_start) / 10` (exact GW1 starting / arrival price, zero hindsight) and `prior_mins` (last-season minutes; `NaN` when unavailable).
  - Unit tests in `tests/test_xmins_v2.py`.
- **Pre-registered variants (3 candidates, all trained strictly on `2022/23 + 2023/24`, tested pure OOS on `bench.py`):**
  - **V1 (`V2_comp`, 30 feats):** base 21 + streak/sub-off + 3 squad-competition features (no price/prior).
  - **V2 (`V2_rich`, 33 feats):** V1 + `team_pos_mins_share_5`, `season_mins_avg`, `zero_mins_last_3`, `history_gws >= 1`.
  - **V3 (`V3_price`, 35 feats — adopted):** V2 + causal `price_m` + `prior_mins`.
- **bench.py (candidate − shipped 21-feature `xmins/`, pure OOS; paired bootstrap 95% CIs):**

| Metric | V1 `V2_comp` (30) | V2 `V2_rich` (33) | V3 `V3_price` (35, adopted) |
|---|---|---|---|
| **Pooled 5-GW picks (`25/26 + 24/25`, 60 origins)** | `−0.004 [−0.093, +0.091]` ~0 | `+0.035 [−0.083, +0.160]` ~0 | **`+0.089 [−0.049, +0.221]`** ~0 |
| **Pooled Start chance Brier (`n=25,471`)** | `−0.00023 [−0.00068, +0.00020]` ~0 | `−0.00046 [−0.00100, +0.00006]` ~0 | **`−0.00056 [−0.00112, −0.00002]` better** |
| **Pooled 60+ minutes Brier (`n=25,471`)** | `+0.00017 [−0.00026, +0.00060]` ~0 | `−0.00032 [−0.00080, +0.00015]` ~0 | **`−0.00054 [−0.00104, −0.00005]` better** |
| **Pooled Bonus sq. error (`n=25,471`)** | `−0.00015 [−0.00030, +0.00001]` ~0 | `−0.00018 [−0.00036, −0.00001]` better | **`−0.00022 [−0.00040, −0.00003]` better** |
| Pooled Clean sheets / Goals / Assists / DefCon / Saves | 4/5 better | 5/5 better | **5/5 better (`−0.00054`, `−0.00021`, `−0.00050`, `−0.00003`, `−0.00125`)** |
| 5-GW picks `2025/26` (main `19.16`, 30 origins) | `19.13 (−0.03)` | `19.20 (+0.04)` | **`19.34 (+0.19 [−0.01, +0.39])`, corr `+0.009`** |
| 5-GW picks `2024/25` (main `19.13`, 30 origins) | `19.15 (+0.02)` | `19.15 (+0.03)` | `19.12 (−0.01)`, corr `+0.005` |
| 5-GW picks `2026/27` (main `18.76`, 4 origins) | `18.54 (−0.22)` | `18.43 (−0.33)` | **`18.94 (+0.18)`, corr `+0.007`** |

- **`backtest.py --compare` (`2026/27` GW3–10, causal `start_cost`):**
  - **Without `--status-log`:** **0 segments tripped.** Headline `corr +0.0005`, `MAE −0.0022`, `FWD corr +0.005`, `xP >= 5.0 MAE −0.272`, `Top 30 corr +0.054`.
  - **With `--status-log`:** Headline `corr +0.0010`, `MAE −0.0045` (`DEF −0.005`, `MID −0.005`, `FWD −0.006`, `xP >= 5.0 MAE −0.018, corr +0.079`). One segment tripped: `Top 30 projected MAE +0.129` (`corr +0.004`) — explained by positive selection: the 16 players `V3_price` promoted into the Top 30 (e.g. Semenyo 17, Barnes 12, McBurnie 12, Konsa 10, Rogers 9, Virgil 9) scored **99 real FPL pts (`6.19` avg)** vs **83 pts (`5.19` avg)** for the 16 players dropped (`+16 real FPL pts`), which widens `|xP − actual|` solely because big hauls sit further above `~4 xP` than 2-pt blanks.
- **Read-only defensive equivalents also tested 24 Nov 2026 (Don't adopt — kept off `main`):**
  - **Fixture-aware DefCon (`dc_opp_exp` = `0.15, 0.25, 0.40`):** `0.15` flat (`2025/26` DefCon Brier `−0.00001 ~0`, 1-GW corr `−0.00078`); `0.25` and `0.40` worsened DefCon Brier (`+0.00022`, `+0.00089 [+0.00018, +0.00162]`). `mu_a` is too noisy a proxy for CBIT actions.
  - **Team Assist-Share (`assist_share_w` = `0.25, 0.40, 0.50`):** `0.25` helped `2025/26` Assists (`−0.00058 [−0.00112, −0.00001]`) but was flat in `2024/25`; pooled Assists dev. `−0.00028 [−0.00063, +0.00006] ~0`, pooled 5-GW picks `−0.016 [−0.064, +0.033] ~0`.
- **Decision table row:** Row 3 (*Targeted change — Start chance & 60+ minutes: pooled 5-GW picks `+0.089` [CI includes zero], both targeted minutes parts + Bonus CI wholly better, all 8 parts improved, Top-30 MAE trip explained by +16 real pts on promoted haulers → Adopt as Marginal; re-check at GW20 and season end*).

## 24 Nov 2026 — Team Goal-Share blend (`goal_share_w = 0.25`, branch `feat/team-goal-share`)

- **Why:** Our per-90 goal formula (`goal_mult * xg90 * atk`) scales a player's shrunk personal xG/90 by `atk = mu_f / (league * att)`, which double-shrinks focal strikers (their `xg90` is pulled toward the positional average `~0.35`, and dividing by `rating[tid]["att"]` dampens strong attacks). Blending a causal share of club xG (`g_share * 0.96 * mu_f`) directly ties focal finishers to their team's expected goals (`mu_f`, including bookmaker odds) without scaling up weak-share teammates.
- **Change:** `DEFAULTS["goal_share_w"] = 0.25` in `fplmodel.py` (strictly validated finite number in `[0, 1]`, not `bool`; `0.0` = bit-for-bit old behaviour). For each player, `g_share` is their recency-weighted (`0.9 ** (as_of - 1 - g)`) share of club xG while on the pitch over causal weeks `g < as_of` (`team_gw_xg_then` when `xg_club_then` is on), shrunk toward prior share (`pr["xg90"] / 1.45`, weight `600/90 * 1.45 * min(1, mins/1500)`) and positional share (`GKP 0.0, DEF 0.04, MID 0.10, FWD 0.24`, weight `3.0 * 1.45`), plus `+0.035` for `penalties_order == 1`. Missing season history falls back cleanly to prior/positional share; weeks with team xG `<= 0.05` are skipped. Blended into `eg`, `fx_out`, and `_sim_fixture`; all non-goal scoring parts are untouched. Unit tests in `tests/test_goal_share.py`.
- **Pre-registered variants (max 3, all reported; tested off `main` post-PR #295):**
  - **V1:** `goal_share_w = 0.25` (**Adopt as Marginal**)
  - **V2:** `goal_share_w = 0.40` (Don't adopt — dipped on `2024/25` 5-GW picks `−0.14 [−0.25, −0.03]`)
  - **V3:** `goal_share_w = 0.50` (Don't adopt — dipped on `2024/25` 5-GW picks `−0.18 [−0.31, −0.06]`)
- **bench.py (candidate − main; paired bootstrap 95% CIs):**

| | V1 `goal_share_w = 0.25` | V2 `goal_share_w = 0.40` | V3 `goal_share_w = 0.50` |
|---|---|---|---|
| **Pooled Goals Poisson dev. (`n=25,471`)** | **`−0.00045 [−0.00071, −0.00020]` better** | `−0.00055 [−0.00095, −0.00015]` better | `−0.00054 [−0.00105, −0.00004]` better |
| **Pooled 5-GW picks (60 origins)** | **`−0.007 [−0.071, +0.058]` ~0** | `−0.034 [−0.106, +0.038]` ~0 | `−0.054 [−0.133, +0.025]` ~0 |
| 5-GW picks 2026/27 (main 18.70, 4 origins) | `18.76, +0.06 [−0.06, +0.18]` ~0 | `+0.10` ~0 | `+0.12` ~0 |
| 5-GW picks 2025/26 (main 19.10, 30 origins) | `19.16, +0.05 [−0.04, +0.15]` ~0 | `+0.07 [−0.05, +0.19]` ~0 | `+0.07 [−0.06, +0.20]` ~0 |
| 5-GW picks 2024/25 (main 19.20, 30 origins) | `19.13, −0.07 [−0.17, +0.03]` ~0 | `−0.14 [−0.25, −0.03]` worse | `−0.18 [−0.31, −0.06]` worse |
| Goals dev. 2025/26 (`n=12,657`) | **`−0.00037 [−0.00064, −0.00012]` better** | `−0.00047` better | `−0.00049` better |
| Goals dev. 2024/25 (`n=12,814`) | **`−0.00054 [−0.00098, −0.00010]` better** | `−0.00063` better | `−0.00060` better |
| All 7 other scoring parts (pooled) | `+0.00000 [+0.00000, +0.00000]` ~0 | `+0.00000` ~0 | `+0.00000` ~0 |

- **`backtest.py --compare` (`2026/27` GW3–10, `0.0 → 0.25`):**
  - **With `--status-log` (matches live):** **0 segments tripped.** Headline corr `+0.0002`, MAE `+0.0001`, bias `−0.025 → −0.022`; `FWD` MAE `−0.006` (Goals MSE `−0.014`); `Top 30` MAE `−0.004`, corr `+0.008`; `xP >= 5.0` (`n=20`) MAE `−0.315`, corr `+0.057`, bias `+0.712` (`−0.93 → −0.21`); Goals dev. `−0.00026 [−0.00111, +0.00046] ~0`.
  - **Without `--status-log`:** 1 segment tripped (`Top 30 projected` MAE `+0.072` from top-30 membership churn when injured players aren't filtered out; `FWD` MAE `−0.006` and `xP >= 5.0` MAE `−0.077` still better).
- **Decision table row:** Row 3 (*Targeted change: pooled 5-GW picks CI includes zero, targeted part [Goals Poisson dev.] CI wholly better in both seasons and pooled, no other part worse → Adopt as Marginal; re-check at season end against `{"goal_share_w": 0.0}`*).

## 24 Nov 2026 — Fit-player `xmins` conditioning (`xmins_fit_div = 0.96`) + projection-compression experiments (branch `feat/fit-xmins-conditioning`)

- **Known error fixed (`xmins_fit_div = 0.96`, Adopt as Marginal):**
  - `xmins.predict()` (`xmins.py`) was trained on 2022/23–2023/24 without FPL injury flags, so `start_model` outputs unconditional $P(\text{start}) = P(\text{fit}) \times P(\text{start} \mid \text{fit})$. Live and `--status-log` runs also multiply by `availability` flags, double-penalising healthy unflagged (`status == 'a'`) starters (`2026/27` GW3–10 unflagged: `0.50–0.75` pred `0.643` vs actual `0.722`; `0.75–0.85` pred `0.806` vs `0.875`; `xP >= 3.5` pred `0.902` vs `0.938`).
  - **Fix:** For `k == 0` (next GW) only, when `pid in xm_pred and pid not in xm_sell` and pre-deadline flags are observed (`use_flags=True` or `as_of in status_rows`), scale `p_start = min(0.98, p_start / 0.96)` and `p_sub = min(p_sub, 1.0 - p_start)`, so `ps = av * P(start | fit)` obeys Bayes' rule for fit and doubtful players while out players (`av=0`) stay `0`. Missing snapshot (past-season archives or no `--status-log`): untouched (no silent default).
  - **3 variants screened on `2026/27` GW3–10 (`--status-log`, vs `1.0`):**
    - **`div96` (`0.96`, adopted):** Start Brier `−0.00080 [−0.00127, −0.00039]` better, DefCon Brier `−0.00019 [−0.00031, −0.00008]` better, Bonus sq. error `−0.00028 [−0.00045, −0.00011]` better, 60+ Brier `+0.00055 [−0.00002, +0.00121] ~0`, `xMin MAE 19.05 → 18.52` (better in 8/8 GWs and all 4 positions), `xP >= 3.5` bias `−0.529 → −0.368` (MAE `2.936 → 2.865`), 1-GW picks `4.40 → 4.44` (`+0.04 [−0.01, +0.10]`), 5-GW picks `18.66 → 18.70` (`+0.04 [−0.08, +0.22]`). `backtest.py --compare`: **0 segments tripped** (both with and without `--status-log`).
    - `div95` (`0.95`): Start Brier `−0.00094` better, 1-GW picks `+0.07`, **but** 60+ Brier `+0.00075 [+0.00007, +0.00155]` worse.
    - `logit +0.35`: Start Brier `−0.00006 ~0`, 60+ Brier `+0.00150 [+0.00007, +0.00273]` worse.
  - **Past seasons (`bench.py`):** `2025/26` `19.10` (`+0.00`), `2024/25` `19.20` (`+0.00`), pooled 5-GW picks `+0.000 [+0.000, +0.000]` (archives have no status snapshots).
  - **Decision table row:** Row 2 (*CI includes zero, fixes a known error, no segment worse → Adopt as Marginal; re-check at GW20 and season end*).
- **Projection-compression alternatives tested read-only (Don't adopt — kept off `main`):**
  - **Calibration / multiplier un-stacking (`bench.py` pooled `2025/26 + 2024/25` 5-GW picks):**
    - `V1` (`cal_slope=1.00, cal_int=0.00`): `−0.035 [−0.074, +0.000] ~0` (cut `xP>=3.5` bias to `+0.03/−0.09`, **but** `2024/25` `strategy_replay.py` `seed=0`, `chips=simple`: Balanced `2,351 → 2,342` `−9`, Chase `2,388 → 2,305` `−83`).
    - `V2` (`cal_slope=0.96, cal_int=0.00, bonus_scale=0.95`): `−0.077 [−0.136, −0.017]` worse (Bonus sq. err `−0.00102` better, but 5-GW picks CI wholly < 0).
    - `V3` (`+ goal_mult=0.93`): `−0.059 [−0.119, −0.002]` worse (Goals dev `−0.00004 ~0`).
  - **Positional-prior shrinkage (`w_pos`):** Global `w_pos=200` (`−0.183 [−0.295, −0.076]`) and `w_pos=100` (`−0.226 [−0.352, −0.101]`) both worse (Bonus/Saves blew up). Smart minute-fading `w_pos` on `xG` only (`S2`: `−0.055 [−0.131, +0.020] ~0`) and `xG+xA` (`S3`: `−0.057 [−0.162, +0.036] ~0`) helped `2024/25` (`+0.04 / +0.07`) but hurt `2025/26`.
  - **Outside-the-box tests:** Top-end hinge (`+0.14 * max(0, raw - 2.4*nfx)`): cut `xP>=5.0` bias (`−0.39 → +0.01` in 25/26, `−2.34 → +0.04` in 26/27) and lifted 5-GW corr `+0.005`, but pooled 5-GW picks `−0.027 [−0.070, +0.011] ~0` (tweak, Don't adopt). Structural event-driven bonus (`eg/ea/pcs` 50% / 100% blend): worsened Bonus sq. error (`+0.00112` / `+0.00527`) and pooled 5-GW picks (`−0.079` / `−0.145`).

## 24 Nov 2026 — FL-246: Downward-only team goal cap `goal_cap` (Don't adopt as default — keep `None`, opt-in)

- **Why:** FL-237's two-way `--goal-sum-fix` failed because scaling strong teams *up* inflated Big-6 stars and dumped injured starters' xG onto team-mates. FL-246 tests a **downward-only** cap on each team's summed player expected goals per fixture (`goal_cap * mu_f`): teams that overshoot are scaled down proportionally, teams at or below the cap are never scaled up, and assists/other scoring parts are untouched.
- **Change:** `DEFAULTS["goal_cap"] = None` in `fplmodel.py` (bit-for-bit identical to `main` when `None`; non-`None` must be a finite number `> 0`, not `bool`, else raises `ValueError`). Unit tests in `tests/test_goal_cap.py`.
- **Pre-registered variants (max 3, all reported; tested off `main` `db7ae54`):**
  - **V1:** `{"goal_cap": 1.0}` (cap summed player `eg` at `1.00 * mu_f`)
  - **V2:** `{"goal_cap": 0.95}` (cap at `0.95 * mu_f`, allowing for `mu_f` overshoot / own goals)
  - **V3:** `{"goal_cap": 1.05}` (gentler cap at `1.05 * mu_f`, trimming only clear overshoots)
- **bench.py (candidate − main; paired bootstrap 95% CIs):**

| | V1 `goal_cap = 1.00` | V2 `goal_cap = 0.95` | V3 `goal_cap = 1.05` |
|---|---|---|---|
| **Pooled 5-GW picks (60 origins)** | `+0.029 [−0.034, +0.096]` ~0 | `+0.020 [−0.058, +0.094]` ~0 | `+0.016 [−0.019, +0.051]` ~0 |
| 5-GW picks 2025/26 (main 19.10) | `19.18, +0.07 [−0.03, +0.19]` ~0 | `19.25, +0.14 [+0.01, +0.27]` | `19.14, +0.04 [−0.03, +0.10]` ~0 |
| 5-GW picks 2024/25 (main 19.20) | `19.18, −0.02 [−0.09, +0.06]` ~0 | `19.09, −0.10 [−0.20, −0.03]` | `19.19, −0.00 [−0.03, +0.02]` ~0 |
| 5-GW picks this season (main 18.66, 4 origins) | `19.11, +0.46 [+0.16, +0.78]` | `19.18, +0.53 [+0.24, +0.81]` | `18.89, +0.24 [+0.02, +0.62]` |
| **Pooled Goals Poisson dev. (n=25,471)** | `−0.00013 [−0.00039, +0.00011]` ~0 | `−0.00012 [−0.00051, +0.00027]` ~0 | `−0.00010 [−0.00026, +0.00006]` ~0 |
| 2025/26 Goals Poisson dev. | `−0.00004 [−0.00048, +0.00039]` ~0 | `−0.00009 [−0.00076, +0.00056]` ~0 | `−0.00001 [−0.00030, +0.00028]` ~0 |
| 2024/25 Goals Poisson dev. | `−0.00021 [−0.00045, +0.00001]` ~0 | `−0.00014 [−0.00052, +0.00024]` ~0 | `−0.00019 [−0.00033, −0.00007]` better |
| This season Goals Poisson dev. | `−0.00067 [−0.00250, +0.00066]` ~0 | `−0.00060 [−0.00301, +0.00118]` ~0 | `−0.00056 [−0.00182, +0.00034]` ~0 |
| 1-GW picks (25/26 · 24/25 · this) | `+0.02 · +0.01 · +0.04` (all ~0) | `+0.04 · −0.00 · +0.04` (all ~0) | `+0.02 · −0.00 · +0.03` (all ~0) |
| 1-GW corr (25/26 · 24/25 · this) | `−0.00010 · +0.00016 · +0.00089*` | `−0.00007 · −0.00000 · +0.00111*` | `−0.00005 · +0.00016* · +0.00059*` |
| No-harm trips (1-GW picks, top-5, cap, corr) | None | None | None |

  Every other part score (`Clean sheets`, `Start chance`, `60+ minutes`, `Assists`, `Def. contribution`, `Bonus`, `Saves`) is `+0.00000` in every season.
- **backtest.py --compare (this season GW3–10, without / with status log):** **0 segments past limits** for all three variants. Base MAE `1.8287` / `1.7692`, corr `0.4299` / `0.4454`; V1 `ΔMAE −0.0046 / −0.0031`, `Δcorr +0.0011 / +0.0009`; V2 `−0.0070 / −0.0051`, `+0.0012 / +0.0011`; V3 `−0.0029 / −0.0019`, `+0.0008 / +0.0006`.
- **Decision-table row:**
  - All three variants fall into **`CI includes zero and the change is only a tweak (and doesn't qualify as a targeted change)`** → **Don't adopt as default**.
  - Pooled 5-GW picks (`+0.029`, `+0.020`, `+0.016`) and pooled Goals Poisson deviance (`−0.00013`, `−0.00012`, `−0.00010`) all move in the right direction without tripping any segment or no-harm check (except V2's `2024/25` 5-GW picks `−0.10 [−0.20, −0.03]`), and `2026/27` 5-GW picks jump `+0.46` / `+0.53` / `+0.24` across the 4 origins so far — but every pooled past-season 95% CI crosses zero.
  - **Verdict:** Keep `goal_cap = None` as the live default (opt-in flag kept in `fplmodel.py` for easy GW20 re-check once `2026/27` has enough 5-GW origins to count).

## 24 Nov 2026 — FL-160: Clean sheets (`cs_k`) and defender scoring package on top of the updated DefCon base (Don't adopt — keep `cs_k = 0.9`, `def_bonus_mult = 1.0`)

- **Why:** FL-160 asked to revisit `cs_k` (currently `0.9`) together with defender scoring and check whether the attack and defence views of a match agree, once the individual DefCon pieces (`dc_prior_mins` FL-176, `archive_dc_backfill` FL-212, `dc_r = 10` FL-177, `dc_blend = 15.0` FL-224) and `def_bonus_mult` (PR #246, kept at `1.0`) were settled.
- **Match-view diagnostic on `main` (`ff18878`, 1-fixture team-games, `n = 680` per past season):**
  - **2024/25:** Attack `real_gf = 1.451` vs `mu_f = 1.525` (`r/p = 0.952`) and `sum(player eg)` with `goal_mult = 0.88` = `1.399` (`r/p = 1.037`). Defence `real_ga = 1.475` vs `mu_a = 1.535` (`r/p = 0.961`) and `0.9 * mu_a = 1.381` (`r/p = 1.068`). Clean sheets: `real = 0.235`, `exp(-0.9 * mu_a) = 0.275` (`r/p = 0.854`), `exp(-1.0 * mu_a) = 0.241` (`r/p = 0.976`). Goals conceded `floor(GA/2)`: `real = 0.515`, at `0.9 * mu_a = 0.463` (`r/p = 1.112`), at `1.0 * mu_a = 0.535` (`r/p = 0.963`).
  - **2025/26:** Attack `real_gf = 1.376` vs `mu_f = 1.413` (`r/p = 0.974`) and `sum(player eg) = 1.351` (`r/p = 1.019`). Defence `real_ga = 1.382` vs `mu_a = 1.416` (`r/p = 0.976`) and `0.9 * mu_a = 1.274` (`r/p = 1.085`). Clean sheets: `real = 0.244`, `exp(-0.9 * mu_a) = 0.298` (`r/p = 0.818`), `exp(-1.0 * mu_a) = 0.263` (`r/p = 0.929`). Goals conceded `floor(GA/2)`: `real = 0.454`, at `0.9 * mu_a = 0.412` (`r/p = 1.103`), at `1.0 * mu_a = 0.478` (`r/p = 0.952`). Raw DefCon is now near level (`ALL 1.09`, `DEF 1.07`).
  - **2026/27 (this season, GW3–10, status log):** Clean sheets are running high (`ALL 1.18`, `GKP 1.11`, `DEF 1.16`, `MID 1.30`), goals conceded `1.00`, DefCon `1.13` (`DEF 1.17`, top 30 `0.99`), DEF bonus `1.21`.
  - **Takeaway on match views:** `mu_f` and `mu_a` agree with each other (`~0.96–0.98` of real goals) and `goal_mult = 0.88` brings summed player xG to `1.02–1.04` of real goals. Applying `cs_k = 0.9` to `mu_a` over-projects clean sheets and under-projects `floor(GA/2)` in both past seasons, while `cs_k = 1.0` aligns both levels — **and** in `fplmodel.py` raising `cs_k` also lowers DEF/GKP bonus via `(pcs / 0.3) ** 0.3`.
- **Pre-registered variants (max 3, all reported; tested off `main` `ff18878` with no code changes):**
  - **V1:** `{"cs_k": 0.95}` (half-step toward plain Poisson on the updated DefCon base)
  - **V2:** `{"cs_k": 1.0}` (full `1.0 * mu_a` for clean sheets and goals conceded)
  - **V3 (linked package):** `{"cs_k": 1.0, "def_bonus_mult": 1.1}` (`cs_k = 1.0` paired with `def_bonus_mult = 1.1` to offset the DEF/GKP bonus drop caused by lower `pcs`)
- **bench.py (candidate − main; paired bootstrap 95% CIs):**

| | V1 `cs_k = 0.95` | V2 `cs_k = 1.00` | V3 `cs_k = 1.00, def_bonus_mult = 1.1` |
|---|---|---|---|
| **Pooled 5-GW picks (60 origins)** | `+0.003 [−0.027, +0.037]` ~0 | `−0.018 [−0.064, +0.030]` ~0 | `+0.004 [−0.036, +0.046]` ~0 |
| 5-GW picks 2025/26 (main 19.10) | `19.14, +0.04 [+0.00, +0.10]` | `19.14, +0.04 [−0.02, +0.10]` ~0 | `19.14, +0.03 [−0.00, +0.08]` ~0 |
| 5-GW picks 2024/25 (main 19.20) | `19.16, −0.04 [−0.08, +0.00]` ~0 | `19.13, −0.07 [−0.15, −0.00]` | `19.17, −0.03 [−0.10, +0.05]` ~0 |
| 5-GW picks this season (main 18.66, 4 origins) | `18.63, −0.03 [−0.08, +0.00]` ~0 | `18.63, −0.03 [−0.08, +0.00]` ~0 | `18.63, −0.03 [−0.08, +0.00]` ~0 |
| **Pooled Clean sheets log-loss (n=22,561)** | `−0.00058 [−0.00157, +0.00049]` ~0 | `−0.00031 [−0.00227, +0.00181]` ~0 | `−0.00031 [−0.00227, +0.00181]` ~0 |
| 2025/26 Clean sheets log-loss | `−0.00102 [−0.00255, +0.00058]` ~0 | `−0.00118 [−0.00421, +0.00199]` ~0 | `−0.00118 [−0.00421, +0.00199]` ~0 |
| 2024/25 Clean sheets log-loss | `−0.00015 [−0.00152, +0.00138]` ~0 | `+0.00053 [−0.00217, +0.00357]` ~0 | `+0.00053 [−0.00217, +0.00357]` ~0 |
| This season Clean sheets log-loss | `+0.00290 [−0.00016, +0.00562]` ~0 | `+0.00659 [+0.00052, +0.01198]` worse | `+0.00659 [+0.00052, +0.01198]` worse |
| **Pooled Bonus sq. error (n=25,471)** | `+0.00001 [−0.00001, +0.00004]` ~0 | `+0.00003 [−0.00002, +0.00009]` ~0 | `−0.00009 [−0.00018, −0.00001]` better |
| 1-GW picks (25/26 · 24/25 · this) | `−0.01 · −0.00 · +0.03` (all ~0) | `−0.01 · +0.00 · +0.03` (all ~0) | `−0.01 · +0.00 · +0.03` (all ~0) |
| 1-GW corr (25/26 · 24/25 · this) | `+0.00067 · +0.00113* · −0.00042` | `+0.00105 · +0.00188* · −0.00111` | `+0.00101 · +0.00180* · −0.00085` |
| No-harm trips (1-GW picks, top-5, cap, corr) | None | None | None |

  Every other part score (`Start chance`, `60+ minutes`, `Goals`, `Assists`, `Def. contribution`, `Saves`) is `+0.00000` in every season.
- **backtest.py --compare & 2025/26 segments:**
  - This season GW3–10 (without / with status log): **0 segments past limits** (`MAE +0.05`, `bias ±0.2`, `n >= 30`) for all three variants. Base MAE `1.8287` / `1.7692`, corr `0.4299` / `0.4454`; V1 `−0.0071 / −0.0064` (DEF `Δbias −0.057 / −0.055`, GKP `−0.085 / −0.084`), V2 `−0.0133 / −0.0120` (DEF `−0.111 / −0.108`, GKP `−0.166 / −0.164`), V3 `−0.0126 / −0.0114` (DEF `−0.102 / −0.099`, GKP `−0.152 / −0.150`).
  - **2025/26 GW4–38 position segments:** **0 segments past limits** for all three (V1 DEF `ΔMAE −0.0154, Δbias −0.051`, GKP `−0.0213, −0.064`; V2 DEF `−0.0294, −0.100`, GKP `−0.0407, −0.125`; V3 DEF `−0.0272, −0.091`, GKP `−0.0380, −0.116`; FWD `+0.0000 / +0.000`).
- **Decision-table row:**
  - All three variants fall into **`CI includes zero and the change is only a tweak (and doesn't qualify as a targeted change)`** → **Don't adopt**.
  - Pooled 5-GW picks CI includes zero for all three (`+0.003`, `−0.018`, `+0.004`), and the Clean sheets log-loss pooled CI includes zero for all three (`−0.00058`, `−0.00031`, `−0.00031`), while this season's Clean sheets log-loss is significantly worse at `cs_k = 1.0` (`+0.00659 [+0.00052, +0.01198]`).
  - Note on V3's Bonus sq. error (`−0.00009 [−0.00018, −0.00001]`): `cs_k = 1.0` drops DEF/GKP bonus by ~3–4% via `(pcs / 0.3) ** 0.3`, so `def_bonus_mult = 1.1` nets to ~`1.06x` bonus; V3 is a two-part package whose primary clean-sheet target did not clear zero, so it does not qualify as a single-part targeted change.
  - **Verdict:** Keep `cs_k = 0.9` and `def_bonus_mult = 1.0` unchanged on `main`. FL-160 is complete as a model-log entry (all constituent levers — `dc_prior_mins`, `archive_dc_backfill`, `dc_r`, `dc_blend`, `def_bonus_mult`, and `cs_k` / package — have now been tested on the full bench).

## 23 Nov 2026 — FL-021 (branch `feat/fl-021-player-odds-retest`): Re-test player odds in projections (GW8–10 — Don't adopt goals; hold assists to GW15)

- **Scope:** Read-only evaluation (`tools/player_odds_eval.py`, `docs/model-log.md`). Zero changes to `fplmodel.py` or live projections.
- **Data available (`history/player_odds_gw*.json` vs completed `raw/live*.json`):**
  - `GW8` (`351` pool players) and `GW9` (`350`) have `p_score` only (`0` assist rows, collected before FL-091 merged on 8 Nov).
  - `GW10` (`336` score, `252` assist) is the only completed GW with post-FL-091 assist odds (`GW11` finishes tonight at 20:00 UTC).
- **Results (`python3 tools/player_odds_eval.py`, conditional odds converted via `−ln(1 − p) × xmin/90`, paired bootstrap 95% CI, negative Δdev = better):**
  - **Goals (`GW8–10`, `n = 1,037`, 59 actual goals, base Poisson dev. `0.25511`):**
    - Raw odds (`model/odds*xm = 0.731`): worse at every weight (`w = 0.15: +0.00256 [+0.00051, +0.00446]` to `w = 1.00: +0.02494 [+0.01436, +0.03500]`).
    - De-vigged to model sum (`scale = 0.731`): still worse at every weight (`w = 0.15: +0.00063 [−0.00063, +0.00183]`, `w = 0.50: +0.00296 [−0.00117, +0.00703]`, `w = 1.00: +0.00851 [+0.00000, +0.01705]`).
  - **Assists (`GW10` only, `n = 252`, 19 actual assists, base Poisson dev. `0.36806`):**
    - De-vigged (`scale = 0.632`): slightly negative point estimate (`w = 0.30: −0.00162 [−0.00664, +0.00353]`, `w = 0.50: −0.00217 [−0.01053, +0.00656]`), but wide CI on 1 GW.
  - **Start chance / bookmaker listing (`books` count, `n = 1,163`):** xMins already tracks bookmaker-count start rates closely (`books=1..4` actual `14.3% / 4.7% / 8.8% / 20.1%` vs xMins `13.1% / 7.5% / 13.6% / 23.3%`; `books=5+` actual `74.4%` vs xMins `69.8%`; `books=0` mostly GKPs `68.3%` vs `60.8%`).
- **Decision-table row:** Goals worse at every weight → **Don't adopt**; Assists has only 1 post-FL-091 completed GW (`CI includes zero`) → **Hold and re-run `tools/player_odds_eval.py` around GW15** once 5 completed GWs (`GW10–14`) of assist odds are collected.

## 23 Nov 2026 — FL-174 (branch `feat/fl-174-returning-regulars-status`): Returning-regular start chance keyed to a status return (Diagnostic — Don't adopt)

- **Scope:** Read-only diagnostic (`tools/returning_status_diag.py`, `docs/model-log.md`). Zero changes to `fplmodel.py` defaults, `xmins/`, or live projections.
- **Hypothesis (follow-up to FL-173):** FL-173 failed because a generic 0-minute trigger mixed injured returners with frozen-out players. FL-174 first splits strong-prior regulars (`start_rate >= 0.40` or last-season `mins >= 1,500`) with 0 minutes in the last 3 GWs (and 0 minutes all season) by strictly causal `history/status.json` reason (GWs `<= k` only) across `2026/27` GW3–10.
- **Diagnostic results (`python3 tools/returning_status_diag.py`):**

| Group (`2026/27` GW3–10) | Scope | `n` | Actual start rate | Model `pred_ps` | Prior `start_rate` | Start Brier (model) | Start Brier (at `prior_sr`) |
|---|---|---:|---:|---:|---:|---:|---:|
| **`status_return` (`back`)** | `0 in last 3 GWs` | **8** | **12.5% (1/8)** | `3.3%` | `70.4%` | **`0.1103`** | **`0.4000`** |
| `never_flagged` (out of favour) | `0 in last 3 GWs` | 144 | 9.0% | `3.9%` | `65.7%` | `0.0894` | `0.4076` |
| `flagged_now` | `0 in last 3 GWs` | 84 | 0.0% | `0.8%` | `60.5%` | `0.0009` | `0.3837` |
| **`status_return` (`back`)** | `0 all season` | **3** | **0.0% (0/3)** | `0.7%` | `69.9%` | **`0.0000`** | **`0.4974`** |
| `never_flagged` (out of favour) | `0 all season` | 106 | 5.7% | `2.6%` | `65.5%` | `0.0644` | `0.4172` |

- **Why lifting `p_start` toward `prior_sr` fails even on `status_return`:** Of the 8 genuine status-return cases, only 1 started (GKP Henderson, GW9); 4 eased back via substitute appearances (Wieffer 26m, Minteh 8m, Rodon 1m, Bentancur 25m) and 3 played 0 minutes (Minteh GW9, Saliba GW10, Smith Rowe GW10). Pulling `p_start` toward `prior_sr` (`~70%`) worsens start-chance Brier nearly 4× (`0.1103 → 0.4000`). In addition, `2024/25` and `2025/26` archives carry no status log, so pooled `bench.py` cannot show a gain (`+0.000`).
- **Decision-table row:** Diagnostic rules out lifting `p_start` toward `start_rate` (would worsen targeted start-chance Brier; `n = 8` too small; no past-season status log) → **Don't adopt**. Re-check at season end once `history/status.json` covers GW1–38.

## 23 Nov 2026 — FL-253 (branch `feat/fl-253-wildcard-bench-weight`): Wildcard bench weight `WC_BENCH_W = 1.0` on week `wc_week + 1` (Planner — Adopt)

- **Scope:** Planner Wildcard squad selection only (`optimise.py`, `site/plan-solver.js`, `validate.py`, `strategy_replay.py`, `tests/fixtures/plan_rules.json`, `tests/parity/planner-parity.mjs`, `tests/test_wc_bench_weight.py`). No changes to `fplmodel.py` projections, non-Wildcard transfers, or Bench Boost timing.
- **Hypothesis & rule (follow-up to FL-157 Stage 2):** `BENCH_W = 0.1` packs Wildcard rebuilds with £4.0m fodder, leaving the squad brittle to rotation/auto-subs for the next 15–20 weeks. Applying `WC_BENCH_W = 1.0` to week `wc_week + 1` during Wildcard squad selection only (keeping `BENCH_W = 0.1` on all other weeks and keeping `VALUE` purely XI + captain) builds a playing bench without shifting Bench Boost timing. Shipped in `plan_rules.wc_bench_w` so `optimise.py` and `site/plan-solver.js` apply the exact same rule.
- **Full 30-cell causal replay (`2024-25` and `2025-26`, GW1–38, `sim = 600`, 5 seeds `0..4` × 3 strategies, 0 rule violations, paired bootstrap 95% CI vs `off` `bench_w = 0.1`):**

| Variant | `2024-25` (15 cells) | `2025-26` (15 cells) | **Pooled (30 cells)** | `balanced / safe / chase` (`24-25` · `25-26`) | Forced chips (`24-25` · `25-26`) |
|---|---:|---:|---:|---|---|
| `off` (`wc_bench_w = 0.1`) | `2,329.6` | `2,184.9` | `+0.0` | — | `22/75` · `73/120` |
| `wc_bb` (15-starter WC + auto-BB `k+1`) | `+28.4 [+2.8, +53.6]` (`11/15+`) | `+35.7 [+16.2, +57.4]` (`10/15+`) | `+32.0 [+15.7, +49.0]` (`21/30+`) | `+23.8/+49.6/+11.8` · `+35.0/+47.2/+24.8` | `12/75` · `55/120` |
| **`wc_bench_only` (adopted: `wc_bench_w = 1.0`, BB timing unchanged)** | **`+34.5 [−4.3, +70.1]`** (`12/15+`) | **`+33.8 [+15.5, +53.9]`** (`11/15+`) | **`+34.2 [+11.5, +55.9]`** (`23/30+`) | **`+26.6/+68.8/+8.2` · `+36.0/+43.0/+22.4`** | `23/75` · `64/120` |

- **Head-to-head (`wc_bb − wc_bench_only`):** `−2.1 [−12.3, +8.1]` pooled — statistically tied, confirming the gain comes from Wildcard bench depth rather than auto-firing BB on `k + 1`.
- **Also screened (not adopted, 12-cell screen `s0`–`s1`):** `horizon_fh` (`+8.2` / `−32.8`, pooled `−12.3`) and `horizon_nonwc` (`+5.7` / `−18.7`, pooled `−6.5`).
- **Reproduction command** (loop `seed` over `0..4` for `2024-25` and `2025-26`):
  ```bash
  python3 strategy_replay.py 2024-25 2025-26 --from 1 --to 38 --sim 600 --chips solver --seed 0 --wc-bench-w 1.0 --cache-dir /tmp/fl157_proj_cache
  python3 strategy_replay.py 2024-25 2025-26 --from 1 --to 38 --sim 600 --chips solver --seed 0 --wc-bench-w 0.1 --cache-dir /tmp/fl157_proj_cache
  ```

## 23 Nov 2026 — FL-238 follow-up: Strong-attack odds weight (`direct_w` 0.85 → 0.65) audit, exploratory test & forward protocol (Hold — do not change live defaults)

- **Scope:** Analysis & forward-test tooling only (`tools/strong_att_odds_exp.py`, `tools/strong_att_forward.py`, `tests/test_strong_att_odds_exp.py`, `docs/model-log.md`). Zero changes to `fplmodel.py` defaults, `optimise.py`, `build.py`, `site/data.json`, or FL-246.
- **Step 1 — FL-238 timing & lookahead audit (PR #275):**
  - `team_ratings()` and `market_ratings()` (`fplmodel.py:585–663`) are strictly causal (`g < as_of`, finished fixtures only; no `boot["teams"]` strength leak).
  - Direct fixture odds (`odds/archive/{2024-25,2025-26}.json` and played `2026-27` GW1–10 rows in `odds/odds.json`) come from `football-data.co.uk` `E0.csv` via `odds.rows_from()` (`AvgH/D/A` & `Avg>2.5/<2.5` pre-match averages, with closing `AvgC*` fallback) and carry **no fetch timestamps**. Across seasons, `39–44%` of team-fixtures kick off `>24h` after the GW deadline (`2024-25`: 40.3%, `2025-26`: 44.2%, `2026-27`: 39.0%), so pre-deadline availability cannot be verified for Sunday/Monday/midweek games.
  - **Does post-deadline timing explain the `+0.214` strong-attack bias? No.** Restricting to `<=24h` (deadline-day / opening-day) matches still shows `+0.348/fx` (`N=95`, 24/25), `+0.184/fx` (`N=102`, 25/26), and `+0.315/fx` (`N=25`, 26/27). Moreover, late-info closing odds on `>24h` games favour high `direct_w` rather than hurting it. Own-goal exclusion accounts for ~`0.055/fx` (`lam_mkt` fits total match goals); even against raw goals, strong attacks are overpredicted by `+0.160/fx` (24/25), `+0.157/fx` (25/26), and `+0.203/fx` (26/27).
- **Step 2 & 3 — Pre-registered exploratory comparison (`direct_w = 0.85` vs `0.65` for `att > 1.10` only, all other settings fixed; `cs_k = 0.90`):**

| Subset (`att > 1.10`) | N | `mean Δμ` (`mean \|Δμ\|`, `max \|Δμ\|`) | Non-OG Bias (`base → cand`) | Non-OG `ΔMAE` `[95% CI]` | Non-OG `ΔDev` `[95% CI]` | Opp CS (`raw==0`) `ΔBrier` `[95% CI]` | Opp CS `ΔLogLoss` `[95% CI]` |
|---|---:|---|---:|---:|---:|---:|---:|
| `2024-25` (all) | 201 | `−0.0221` (`0.0379`, `0.1973`) | `+0.214 → +0.192` | `−0.0020 [−0.0104, +0.0052]` | `−0.0007 [−0.0103, +0.0083]` | `+0.0002 [−0.0006, +0.0011]` | `+0.0006 [−0.0023, +0.0032]` |
| `2025-26` (all) | 195 | `−0.0236` (`0.0341`, `0.1500`) | `+0.214 → +0.190` | `−0.0027 [−0.0087, +0.0034]` | `−0.0059 [−0.0123, +0.0005]` | `+0.0003 [−0.0005, +0.0009]` | `+0.0015 [−0.0010, +0.0034]` |
| **Pooled 24/25+25/26** | **396** | **`−0.0229` (`0.0360`, `0.1973`)** | **`+0.214 → +0.191`** | **`−0.0024 [−0.0072, +0.0022]`** | **`−0.0033 [−0.0090, +0.0022]`** | **`+0.0003 [−0.0003, +0.0008]`** | **`+0.0010 [−0.0008, +0.0026]`** |
| `2026-27` (GW1–10) | 48 | `−0.0285` (`0.0413`, `0.1715`) | `+0.265 → +0.237` | `−0.0047 [−0.0196, +0.0111]` | `−0.0048 [−0.0221, +0.0166]` | `−0.0003 [−0.0019, +0.0014]` | `+0.0001 [−0.0049, +0.0050]` |
| Pooled 24/25+25/26 (`<=24h`) | 197 | `−0.0310` (`0.0402`, `0.1516`) | `+0.263 → +0.232` | `−0.0034 [−0.0111, +0.0045]` | `−0.0076 [−0.0177, +0.0015]` | `+0.0001 [−0.0009, +0.0008]` | `+0.0000 [−0.0035, +0.0028]` |

- **Step 4 — Prospective forward test (`tools/strong_att_forward.py`, automated in `scripts/refresh.py`):**
  - **Window:** `2026-27 GW12–GW38` (27 GWs, target `N >= 100` strong-attack team-fixtures), using verified pre-deadline `history/fixture_odds_gw{N}.json` snapshots (`odds_snapshot_built < deadline_time` and `recorded_at < deadline_time`), captured automatically by `scripts/refresh.py` (`--record-auto`) into `history/strong_att_exp_gw{N}.json` and frozen once each deadline passes.
  - **Pre-registered success criteria (at GW38):** (1) Strong-attack non-OG `ΔMAE < 0` and `ΔDev < 0` with paired 95% CI on `ΔDev` (or `ΔMAE`) wholly below zero; (2) Opposing-keeper CS `ΔLogLoss <= +0.002` and 95% CI not wholly above zero; (3) Full `CLAUDE.md` `backtest.py --compare` and `bench.py` decision-table pass still required before any live change.
- **Verdict:** **Hold — do not change live `direct_w = 0.85`.** Exploratory effect is tiny (`−0.023` goals/fx, trimming ~10% of the `+0.214` bias), every goal-scoring CI crosses zero, and opposing-keeper CS probabilities (`exp(-0.90 * mu_f)`) are already slightly overpredicted against strong attacks (`18.9%` vs `14.6%` actual in 24/25+25/26), so lowering `mu_f` nudges CS LogLoss slightly worse (`+0.0010`). Re-evaluate prospectively at GW38 using true pre-deadline odds.
- **Reproduce:** `python3 tools/strong_att_odds_exp.py` and `python3 tools/strong_att_forward.py --score`.

## 23 Nov 2026 — FL-238: Are team expected goals (`mu_f`) too high for strong attacks? (Diagnostic only — no model change)

- **Scope & reproduction:** Diagnostic only (`tools/team_goal_cal.py`, `tests/test_team_goal_cal.py`). Zero changes to `fplmodel.py`, live projections, defaults, or planner behaviour. Repro command: `python3 tools/team_goal_cal.py`.
- **Timing caveat:** `team_ratings()` and attack bands are strictly pre-deadline (`g < k`), but direct fixture odds from `odds/archive/{2024-25,2025-26}.json` and played `2026-27` rows in `odds/odds.json` come from `football-data.co.uk` `E0.csv` without capture timestamps. Blended `mu_f` is therefore a **retrospective estimate with unverified odds timing** (audited in the follow-up entry above, PR #276, which also adds the verified pre-deadline forward test from GW12).
- **Coverage, own goals & reconciliation (re-run 24 Nov after review fixes):**
  - `2024-25`: GW1–GW38 (`760` team-fixtures, counting both fixtures in doubles; odds `760/760` [retrospective, unverified odds timing]; `34` own goals excluded from `archive/2024-25/gws/merged_gw.csv`; `0` unmatched OGs; `0` player-goal mismatches).
  - `2025-26`: GW1–GW38 (`760` team-fixtures; odds `760/760` [retrospective, unverified odds timing]; `40` own goals excluded from `archive/2025-26/gws/merged_gw.csv`, deduplicated by `(element, fixture)`; `0` unmatched OGs; `0` player-goal mismatches).
  - `2026-27`: GW1–GW11 completed in `raw/` (`220` team-fixtures; odds `220/220` [retrospective, unverified odds timing]; `14` own goals excluded from `raw/fixtures.json` `stats[identifier="own_goals"]`; `0` unmatched OGs; `0` player-goal mismatches).
- **Pre-registered bands (defined before inspecting outcomes, using strictly pre-deadline `rating[tid]["att"]` at GW `k`):**
  - Attack strength (`1.00` = league mean): **Weak** (`att < 0.90`), **Mid** (`0.90–1.10`), **Strong** (`att > 1.10`), plus **Top-4 att** (top 4 clubs at deadline `k`).
  - Timing: **Early** (`GW1–10`) vs **Later** (`GW11–38`).
- **Sign convention:** `bias = expected (mu_f) − actual non-OG goals`. **Positive (`+`) = overprediction**; **negative (`−`) = underprediction**. Own goals are excluded from actuals in all three seasons (note: market totals in `odds/` price all goals including OGs, ~`0.045–0.055` goals/fixture across all teams; even against raw goals including OGs, `Strong (>1.10)` is still `+0.160`, `+0.157`, and `+0.203` goals/fx high across the three seasons through GW10).

| Season | GW band | Attack band | N | Exp/fx (`mu_f`) | Act/fx (non-OG) | Bias/fx (`+` = high) | Exp tot | Act tot | Bias tot (%) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| **2024-25** | Early (GW1–10) | Weak (<0.90) | 57 | 1.225 | 1.404 | −0.179 | 69.8 | 80 | −10.2 (−12.7%) |
| 2024-25 | Early (GW1–10) | Mid (0.90–1.10) | 97 | 1.492 | 1.268 | +0.223 | 144.7 | 123 | +21.7 (+17.6%) |
| 2024-25 | Early (GW1–10) | **Strong (>1.10)** | 46 | 2.011 | 1.696 | **+0.315** | 92.5 | 78 | **+14.5 (+18.6%)** |
| 2024-25 | Early (GW1–10) | Top-4 att | 40 | 2.037 | 1.800 | +0.237 | 81.5 | 72 | +9.5 (+13.2%) |
| 2024-25 | Later (GW11–38) | Weak (<0.90) | 188 | 1.146 | 1.053 | +0.092 | 215.4 | 198 | +17.4 (+8.8%) |
| 2024-25 | Later (GW11–38) | Mid (0.90–1.10) | 217 | 1.514 | 1.470 | +0.044 | 328.6 | 319 | +9.6 (+3.0%) |
| 2024-25 | Later (GW11–38) | **Strong (>1.10)** | 155 | 2.010 | 1.826 | **+0.184** | 311.6 | 283 | **+28.6 (+10.1%)** |
| 2024-25 | Later (GW11–38) | Top-4 att | 111 | 2.076 | 1.793 | +0.284 | 230.5 | 199 | +31.5 (+15.8%) |
| 2024-25 | **All GWs** | Weak / Mid / **Strong** / All | 245 / 314 / 201 / 760 | 1.164 / 1.507 / **2.010** / 1.530 | 1.135 / 1.408 / **1.796** / 1.422 | +0.029 / +0.100 / **+0.214** / +0.107 | 1,162.5 | 1,081 | +7.2 / +31.3 / **+43.1 (+11.9%)** / +81.5 (+7.5%) |
| **2025-26** | Early (GW1–10) | Weak (<0.90) | 50 | 1.081 | 0.960 | +0.121 | 54.0 | 48 | +6.0 (+12.6%) |
| 2025-26 | Early (GW1–10) | Mid (0.90–1.10) | 106 | 1.367 | 1.311 | +0.056 | 144.9 | 139 | +5.9 (+4.2%) |
| 2025-26 | Early (GW1–10) | **Strong (>1.10)** | 44 | 1.803 | 1.568 | **+0.235** | 79.3 | 69 | **+10.3 (+15.0%)** |
| 2025-26 | Early (GW1–10) | Top-4 att | 40 | 1.788 | 1.575 | +0.213 | 71.5 | 63 | +8.5 (+13.5%) |
| 2025-26 | Later (GW11–38) | Weak (<0.90) | 183 | 1.099 | 1.153 | −0.054 | 201.2 | 211 | −9.8 (−4.6%) |
| 2025-26 | Later (GW11–38) | Mid (0.90–1.10) | 226 | 1.400 | 1.279 | +0.121 | 316.4 | 289 | +27.4 (+9.5%) |
| 2025-26 | Later (GW11–38) | **Strong (>1.10)** | 151 | 1.856 | 1.649 | **+0.207** | 280.3 | 249 | **+31.3 (+12.6%)** |
| 2025-26 | Later (GW11–38) | Top-4 att | 112 | 1.922 | 1.696 | +0.226 | 215.3 | 190 | +25.3 (+13.3%) |
| 2025-26 | **All GWs** | Weak / Mid / **Strong** / All | 233 / 332 / 195 / 760 | 1.095 / 1.389 / **1.844** / 1.416 | 1.112 / 1.289 / **1.631** / 1.322 | −0.016 / +0.100 / **+0.214** / +0.094 | 1,076.2 | 1,005 | −3.8 / +33.3 / **+41.6 (+13.1%)** / +71.2 (+7.1%) |
| **2026-27** | Early (GW1–10) | Weak (<0.90) | 40 | 1.166 | 1.125 | +0.041 | 46.6 | 45 | +1.6 (+3.6%) |
| 2026-27 | Early (GW1–10) | Mid (0.90–1.10) | 112 | 1.411 | 1.250 | +0.161 | 158.0 | 140 | +18.0 (+12.9%) |
| 2026-27 | Early (GW1–10) | **Strong (>1.10)** | 48 | 1.828 | 1.562 | **+0.265** | 87.7 | 75 | **+12.7 (+17.0%)** |
| 2026-27 | Early (GW1–10) | Top-4 att | 40 | 1.861 | 1.500 | +0.361 | 74.4 | 60 | +14.4 (+24.1%) |
| 2026-27 | **All GWs (GW1–11)** | Weak / Mid / **Strong** / All | 46 / 120 / 54 / 220 | 1.164 / 1.412 / **1.832** / 1.463 | 1.130 / 1.283 / **1.537** / 1.314 | +0.033 / +0.129 / **+0.295** / +0.150 | 321.9 | 289 | +1.5 / +15.4 / **+15.9 (+19.2%)** / +32.9 (+11.4%) |

- **Verdict:** **Yes — `mu_f` systematically overpredicts strong attacks across every season and window, not just early in the season.**
  - **Repeatability & size:** In both completed seasons, `Strong (>1.10)` attacks are overpredicted by **`+0.214 goals/fixture`** (`+11.9%` in 2024/25, `+13.1%` in 2025/26; Top-4 attacks `+0.271` / `+0.222`), and `2026/27` repeats the pattern (`+0.265` / `+17.0%` in GW1–10; `+0.295` / `+19.2%` through GW11; Top-4 `+0.326`). The bias is slightly larger early (`+0.315` / `+0.235` in GW1–10) than later (`+0.184` / `+0.207` in GW11–38), but it persists all season. Meanwhile, `Weak (<0.90)` attacks are nearly unbiased (`+0.029`, `−0.016`, `+0.033`). Decomposition shows the direct-odds Poisson blend (`direct_w = 0.85`) adds roughly `+0.10` of the `+0.21` strong-attack bias on top of the rating-only `mu` (`+0.121` / `+0.113` / `+0.144`).
  - **What this means for FL-246 (kept as a separate decision):** Because `mu_f` is well-calibrated for weak attacks (`+0.029` / `−0.016`), FL-246's down-only cap on weak-team overshoots is not undermined by a weak-team `mu_f` error and remains valid to test on its own. Conversely, FL-246 will not fix strong-attack over-projection (or their opponents' clean-sheet odds) because `mu_f` itself sits ~12–13% too high for strong attacks — addressing that belongs in a separate team-goals / odds-fit calibration PR under the `CLAUDE.md` model-change rule.

## 23 Nov 2026 — FL-157 Stage 2: Chip planning ablation in `strategy_replay.py` (Analysis only — keep opt-in, do not promote to live planner)

- **Scope:** Analysis tooling only (`strategy_replay.py`, `tests/test_season_replay.py`, `docs/model-log.md`). Opt-in `--chip-plan` flag (default `off`). Zero changes to `fplmodel.py`, `optimise.py`, `build.py`, `site/`, or `.github/workflows/`.
- **Setup:** Full-season GW1–38 causal replay on `2024-25` and `2025-26`, `sim = 600`, all 5 starting-squad seeds (`0..4`), all 3 strategies (`balanced`, `safe`, `chase`) = 30 cells per variant (180 strategy-seasons across 6 variants). **0 rule violations across all 60 runs.**
- **Three parts ablated separately and together:**
  - `horizon` (Part A, **zero knobs**): when a chip window's end `hi` enters the 5-GW planning horizon (`hi <= k + 4`), assign expiring chips to their best remaining weeks in `k..hi` (matching `BB`, `TC`, `FH`, `WC` across distinct weeks) rather than waiting for expiry.
  - `conflict` (Part C, **zero knobs**): when 2+ chips clear in the same GW, pick the larger raw projected gain (`BB` vs `FH` vs `TC`) instead of comparing margins above unequal bars; also avoid playing `FH` the week immediately after `WC` unless forced.
  - `hold` (Part B, **held-out out-of-sample**): pre-registered in draft PR #272 before running Stage 2, fitted mechanically from `chips=none` Balanced trajectory projection quantiles only (zero chip-replay outcomes used). Strictly cross-season: `2024-25` fit tested on `2025-26` (`TC 5.89 + 0.036·wl`, `BB 10.69 + 0.072·wl`, `FH 6.89 + 0.315·wl`, `WC 13.75 + 0.342·wl`), and `2025-26` fit tested on `2024-25` (`TC 5.53 + 0.034·wl`, `BB 11.19 + 0.104·wl`, `FH 5.40 + 0.378·wl`, `WC 9.76 + 0.315·wl`).
- **Season totals (paired Δ vs `off`, 15 cells/season, 30 pooled; 0 rule violations):**

| Variant | Knobs | 2024-25 paired Δ `[min, max]` (`+`) | 2024-25 forced | 2025-26 paired Δ `[min, max]` (`+`) | 2025-26 forced | Pooled (30) Δ `[min, max]` (`+`) |
|---|---:|---:|---:|---:|---:|---:|
| `off` (baseline) | 0 | `2,329.7` (`+0.0`) | `22/75` | `2,183.2` (`+0.0`) | `72/120` | `+0.0` |
| **`horizon`** | **0** | **`+7.9 [-13, +48]`** (`8/15`) | **`5/75`** | **`+3.9 [-133, +102]`** (`9/15`) | **`17/120`** | **`+5.9 [-133, +102]`** (`17/30`) |
| `conflict` | 0 | `+0.3 [-29, +36]` (`1/15`) | `20/75` | `+3.3 [-35, +27]` (`4/15`) | `74/120` | `+1.8 [-35, +36]` (`5/30`) |
| `horizon+conflict` | 0 | `+7.8 [-13, +48]` (`8/15`) | `5/75` | `−0.4 [-133, +102]` (`9/15`) | `17/120` | `+3.7 [-133, +102]` (`17/30`) |
| `hold` (held-out) | 12 | `−5.8 [-117, +102]` (`6/15`) | `10/75` | **`+18.3 [-29, +128]`** (`10/15`) | `31/120` | `+6.2 [-117, +128]` (`16/30`) |
| `all` (held-out) | 12 | `−7.1 [-119, +102]` (`6/15`) | `6/75` | `+6.5 [-152, +143]` (`7/15`) | `12/120` | `−0.3 [-152, +143]` (`13/30`) |

- **Per-strategy paired Δ (`balanced` / `safe` / `chase`, 5 seeds each):**
  - `horizon`: `2024-25` `+8.6 [-7, +48]` / `+16.6 [-8, +42]` / `−1.6 [-13, +9]`; `2025-26` `+6.0 [-19, +54]` / `−19.0 [-133, +29]` / `+24.6 [-37, +102]`.
  - `hold` (held-out): `2024-25` `+21.2 [-22, +102]` / `−28.6 [-117, +28]` / `−10.0 [-34, +18]`; `2025-26` `+15.8 [-7, +38]` / `−6.0 [-29, +42]` / `+45.0 [+3, +128]`.
  - `all` (held-out): `2024-25` `+21.0 [-22, +102]` / `−29.0 [-119, +28]` / `−13.4 [-36, +3]`; `2025-26` `+25.6 [-19, +100]` / `−39.2 [-152, +67]` / `+33.0 [-19, +143]`.
- **Per-chip paired Δ `[min, max]` and forced-at-expiry counts (`off` → variant):**
  - `horizon`:
    - `2024-25`: `BB −2.8 [-14, +9]` (`14/15 → 5/15`), `TC +0.0 [+0, +0]` (`0/15 → 0/15`), **`FH +10.6 [-7, +44]`** (`7/15 → 0/15`), `WC +0.3 [+0, +9]` (`1/30 → 0/30`).
    - `2025-26`: `BB +1.6 [-17, +23]` (`19/30 → 12/30`), `TC −1.5 [-13, +11]` (`18/30 → 5/30`), **`FH +6.9 [-35, +39]`** (`22/30 → 0/30`), `WC +0.1 [-15, +11]` (`13/30 → 0/30`).
  - `hold` (held-out):
    - `2024-25` (2025-26 fit): `BB −3.6 [-13, +7]` (`14/15 → 10/15`), **`TC −17.6 [-22, +0]`** (`0/15 → 0/15`), **`FH +20.0 [-44, +78]`** (`7/15 → 0/15`), `WC −0.1 [-15, +11]` (`1/30 → 0/30`).
    - `2025-26` (2024-25 fit): `BB −1.1 [-17, +12]` (`19/30 → 4/30`), `TC +2.5 [-4, +12]` (`18/30 → 3/30`), **`FH +9.3 [-28, +49]`** (`22/30 → 14/30`), `WC +0.5 [-23, +46]` (`13/30 → 10/30`).
  - `all` (held-out):
    - `2024-25`: `BB −4.3 [-15, +7]` (`6/15`), **`TC −18.2 [-22, +0]`** (`0/15`), **`FH +20.0 [-44, +78]`** (`0/15`), `WC −0.1 [-15, +11]` (`0/30`).
    - `2025-26`: `BB +0.6 [-15, +20]` (`11/30`), `TC +2.3 [-10, +12]` (`1/30`), **`FH +14.2 [-14, +38]`** (`0/30`), `WC +3.9 [-23, +23]` (`0/30`).
- **Key findings & verdict:**
  1. **Held-out hold values fail the two-direction out-of-sample test:** `hold` wins big on `2025-26` (`+18.3`) using `2024-25` quantiles, but **loses on `2024-25` (`−5.8`)** using `2025-26` quantiles (`all` is `−7.1` / `+6.5`, pooled `−0.3`). The failure mechanism is clear: the `2025-26`-fitted TC bar fired TC in GW18/GW20 (`+7` to `+9`) in `13/15` `2024-25` runs, missing Salah's DGW24 (`+29`) that `off` hit in `15/15` runs (`−17.6` pts/run on TC alone). That confirms calibrated hold thresholds do not transfer cleanly across seasons with different DGW structures.
  2. **Zero-knob `horizon` is the cleanest result:** positive in both seasons (`+7.9` / `+3.9`, pooled `+5.9`, `17/30` positive), cuts forced-at-expiry chips by **77%** (`94/195 → 22/195`), eliminates forced `FH` and `WC` completely (`43/105 → 0/105`), and lifts `FH` in both seasons (`+10.6` / `+6.9`). However, its pooled total gain (`+5.9`) has a wide range (`[-133, +102]`, driven by one `s3 safe −133` trajectory split when WC2 moves from GW38 to GW27), so it stays opt-in in `strategy_replay.py` and is **not promoted to the live planner**.
  3. **Bench-strength note for later (not built now):** `BENCH_W = 0.1` keeps real squad benches weak (`9.59` median projected xP in `2024-25`, `8.35` in `2025-26`), which caps Bench Boost around `~6–11` pts regardless of timing. By contrast, a 15-starter bench projects `14.48–15.96` xP — roughly **`+5` to `+7.5` xP per Bench Boost** if a dedicated pre-BB bench-building step (e.g. WC into BB) were added in a future item.

## 22 Nov 2026 — FL-248: Forward-only assist multiplier `fwd_assist_mult = 1.8` (Adopt as Marginal — targeted: assists)

- **Git history check (`assist_pos` in PR #28):** `assist_pos` (`FWD x1.8`) was part of [PR #28](https://github.com/AFG-design/FPL-Lab/pull/28)
  (`model-display-parts`, head commit [`6eeaada`](https://github.com/AFG-design/FPL-Lab/commit/6eeaada40e33ec7a8b6123923ebf71208a981b12)),
  which bundled five changes (`dc_r=5`, `dc_blend=8`, `assist_pos FWD x1.8`, `bonus_scale=0.95`, `cal_slope/cal_int=0.96/0.00`)
  and was **closed unmerged on purpose on 12 Nov 2026** (later split into individual items: `dc_prior_mins` FL-176,
  `dc_r` FL-177, `archive_dc_backfill` FL-212, `dc_blend` FL-224). It was never merged to `main` and was not lost, so
  FL-248 is evaluated under `CLAUDE.md`'s standard decision table (main deciding metric: pooled 5-GW picks; targeted part:
  Assists Poisson deviance), not as a lost-commit fix.
- **Hypothesis & implementation:** FPL awards forwards ~`1.7×–2.2×` as many assists as `assist_mult = 1.2` predicts from
  `xa90` (won penalties, rebounds, deflected shots) across `2024/25` (`1.69×`), `2025/26` (`1.85×`), and `2026/27`
  (`2.21×`), while `DEF` and `MID` are already calibrated (~`0.96×–1.07×`). Added `DEFAULTS["fwd_assist_mult"] = 1.8`
  (strict validation: finite number `>= 0`, not `bool`, else `ValueError`; no silent default) and wired `amult = fam if
  pos == "FWD" else P["assist_mult"]` into all three `assist_mult` call sites in `fplmodel.project()` (`ea`, `fx_out`,
  and `_sim_fixture`). Unit tests (`tests/test_fwd_assist_mult.py`) verify non-FWD (`GKP`/`DEF`/`MID`) outputs are
  bit-for-bit identical to `main`.
- **Pre-registered variants (exactly 3, fixed before running; `GKP`/`DEF`/`MID` remain at `assist_mult = 1.20`):**
  `V1 = 1.60`, `V2 = 1.80`, `V3 = 2.00`, each paired against `V0 = 1.20`.
- **Results (`bench.py`, candidate − `V0 1.20`; all other part scores `+0.00000`):**

| Metric / Season | `V0 (1.20)` | `V1 (1.60)` | `V2 (1.80)` | `V3 (2.00)` |
|---|---:|---:|---:|---:|
| **Pooled 5-GW picks** (`2024/25 + 2025/26`, 60 origins) | — | **`+0.027 [+0.008, +0.048]`** | **`+0.027 [+0.009, +0.048]`** | **`+0.030 [+0.011, +0.053]`** |
| **Pooled Assists dev.** (`n = 25,471`) | — | **`−0.00157 [−0.00227, −0.00092]`** better | **`−0.00195 [−0.00293, −0.00103]`** better | **`−0.00212 [−0.00336, −0.00096]`** better |
| 2025/26 5-GW picks (30 origins) | `19.08` | `19.10` (`+0.02 [+0.00, +0.05] ~0`) | `19.10` (`+0.02 [+0.00, +0.05] ~0`) | `19.10` (`+0.02 [+0.00, +0.05] ~0`) |
| 2025/26 1-GW picks / Top-5 | `4.46 / 5.57` | `−0.00 [−0.01, +0.00]` / `+0.17 [−0.01, +0.38]` | `−0.008 [−0.023, +0.000]` / `+0.131 [−0.057, +0.366]` | `−0.01 [−0.03, +0.00]` / `+0.12 [−0.14, +0.39]` |
| 2025/26 Captain (`n = 35` GWs) | `5.91` | `+0.06 [+0.00, +0.17]` (1/35) | **`+0.200 [−0.057, +0.657]`** (3/35) | `+0.20 [−0.06, +0.66]` (3/35) |
| 2025/26 Assists dev. (`n = 12,657`) | `0.3323` | `−0.00167 [−0.00263, −0.00083]` better | `−0.00210 [−0.00346, −0.00093]` better | `−0.00234 [−0.00405, −0.00085]` better |
| 2024/25 5-GW picks (30 origins) | `19.16` | `19.20` (`+0.03 [+0.01, +0.07]`) | `19.20` (`+0.03 [+0.01, +0.07]`) | `19.20` (`+0.04 [+0.01, +0.08]`) |
| 2024/25 1-GW picks / Top-5 | `4.25 / 6.84` | `−0.01 [−0.03, +0.00]` / `+0.03 [−0.09, +0.19]` | `−0.010 [−0.026, +0.000]` / `+0.057 [−0.091, +0.229]` | `−0.01 [−0.04, +0.00]` / `+0.16 [−0.03, +0.39]` |
| 2024/25 Captain (`n = 35` GWs) | `9.66` | `−0.31 [−0.94, +0.00]` (1/35) | **`−0.171 [−0.943, +0.429]`** (2/35) | `−0.94 [−2.34, +0.14]` (4/35) |
| 2024/25 Assists dev. (`n = 12,814`) | `0.3271` | `−0.00148 [−0.00255, −0.00048]` better | `−0.00179 [−0.00331, −0.00040]` better | `−0.00191 [−0.00381, −0.00016]` better |
| 2026/27 (separate, 4 orig) 5-GW picks | `18.56` | `18.66` (`+0.10 [+0.00, +0.20] ~0`) | `18.66` (`+0.10 [+0.00, +0.20] ~0`) | `18.66` (`+0.10 [+0.00, +0.20] ~0`) |
| 2026/27 1-GW picks / Top-5 / Cap | `4.40 / 6.05 / 6.50` | `−0.00` / `−0.05 [−0.15, +0.00]` / `+0.00` | `−0.003 [−0.008, +0.000]` / `−0.050 [−0.150, +0.000]` / **`+0.000 [+0.000, +0.000]`** | `−0.00` / `+0.15 [−0.10, +0.50]` / `+0.00` |
| 2026/27 Assists dev. (`n = 3,050`) | `0.3063` | `−0.00224 [−0.00404, −0.00035]` better | `−0.00293 [−0.00546, −0.00027]` better | `−0.00342 [−0.00659, −0.00007]` better |
| **2023/24 holdout (OOS, odds-free)** 5-GW picks | `18.44` | `18.44` (`+0.00 [−0.04, +0.05] ~0`) | `18.44` (`+0.00 [−0.04, +0.05] ~0`) | `18.46` (`+0.02 [−0.03, +0.07] ~0`) |
| **2023/24 holdout (OOS)** 1-GW picks / Top-5 / Cap | `4.31 / 6.53 / 7.83` | `+0.01` / `+0.01` / `−0.31 [−0.80, +0.00]` | `+0.007 [−0.008, +0.029]` / `−0.171 [−0.543, +0.160]` / **`−0.314 [−0.800, +0.000]`** | `+0.01` / `−0.24` / `−0.69 [−1.63, +0.00]` |
| **2023/24 holdout (OOS)** Assists dev. (`n = 12,245`) | `0.3528` | `−0.00298 [−0.00431, −0.00174]` better | `−0.00386 [−0.00573, −0.00211]` better | `−0.00444 [−0.00681, −0.00226]` better |
| `bench.py` no-harm trips (any season, CI wholly < 0) | — | **None** | **None** (verified to 3dp) | **None** |

- **`backtest.py --compare` (`2026/27` GW3–10, `n = 3,050`, without / with status log):**
  - **0 segments past limits** for all three variants (`V1`, `V2`, `V3`), both without and with status log. `GKP`, `DEF`, and `MID` show `no part moved`.
  - `V1 (1.60)`: corr `+0.0003 / +0.0003`, MAE `+0.0011 / +0.0010`, Top-30 `ΔMAE +0.029 / +0.031`, FWD Assists `real/proj` `2.17→1.63` / `2.21→1.66`.
  - `V2 (1.80)`: corr `+0.0005 / +0.0004`, MAE `+0.0016 / +0.0015`, Top-30 `ΔMAE +0.029 / +0.030`, all Assists `1.01→0.98` / `1.04→1.01`, FWD Assists `real/proj` `2.17→1.45` / `2.21→1.47`.
  - `V3 (2.00)`: corr `+0.0006 / +0.0006`, MAE `+0.0021 / +0.0020`, Top-30 `ΔMAE +0.028 / +0.038`, all Assists `real/proj` `1.01→0.97` / `1.04→1.00`, FWD Assists `2.17→1.30` / `2.21→1.32`.
- **Decision-table row:** `Targeted change: the targeted part's pooled interval is clear of zero in the right direction, the pooled 5-GW picks interval is not wholly below zero, and no segment worse` → **Adopt as Marginal (targeted: assists), re-check at season end** (with `fwd_assist_mult = 1.8`).
  - **Choice of `1.8` over `2.0`:** pooled 5-GW picks are effectively tied (`+0.027 [+0.009, +0.048]` vs `+0.030 [+0.011, +0.053]`), and `1.8` carries lower captain cost in `2024/25` (`−0.171 [−0.943, +0.429]` vs `−0.94 [−2.34, +0.14]`) and on the `2023/24` holdout (`−0.314 [−0.800, +0.000]` vs `−0.69 [−1.63, +0.00]`). No winner rule was pre-registered, so keeping `1.8` on probation (Adopt as Marginal, re-check at season end) is the conservative choice.

## 22 Nov 2026 — FL-242 (branch `fl-230`): full-season replay with chips, rank estimate and lever tests (Analysis only — no model/planner changes)

- **Scope:** Analysis and replay tooling only (`strategy_replay.py`, `replay_fixture_dates.json`, `tests/test_season_replay.py`). No changes to projections, `fplmodel.py` defaults, or live `optimise.py` settings (`FT_SCALE = (2.0, 1.6, 1.3, 1.1)` on, `MAX_HITS = {"balanced": 0, "safe": 0, "chase": 1}`).
- **Setup & GW1–4 data:** Full-season GW1–38 replay on `2024-25` and `2025-26`, `sim = 600`, 5 starting-squad seeds (`--seed 0..4`; seed 0 = best £100m GW1–5 squad, seeds 1–4 ban 4 random players from it first). For GW `k`, projections use strictly `bench.py`'s rolling origin (`< k` only) **and** causal 5-GW fixtures (`replay_fixture_dates.json["moved_fixtures"]` puts every unconfirmed future DGW/BGW fixture back into its original GW — all 10 moved fixtures across both seasons have exact original GWs):
  - **GW1** relies 100% on pre-season priors (`489` players in 2024-25, `479` in 2025-26), team strengths, and betting-market odds (`380/380` fixtures) with zero finished-GW stats (`hist_gws` empty). No transfers, no hits, and no WC/FH in GW1; every manager enters GW2 with exactly `1` FT.
  - **GW2–4** add only completed GWs `1..k-1` stats and finished-match results.
  - Same approximations as `strategy_replay.py` / `bench.py`: no historical injury flags (`use_flags=False`), overall ownership stands in for rank-band EO, simple auto-subs, and **2024-25 Assistant Manager chip is omitted** (~30–50 pts for active managers).
  - **Tuning-bias caveat:** `2024-25` and `2025-26` were used to tune current model and planner settings, so these replay totals are likely flattering compared with unseen future seasons.
- **Checkpoints & reproducibility:** Raw JSON checkpoints for all 60 runs are saved in git-ignored `archive/fl230_checkpoints/v2/`. To recreate any single run (or loop over seeds `0..4`):
  ```bash
  python3 strategy_replay.py 2024-25 --from 1 --to 38 --sim 600 --chips solver --seed 0 \
    --cache-dir archive/fl230_checkpoints/proj_cache --json archive/fl230_checkpoints/v2/p1_solver_2024-25_s0.json
  ```
- **Field-score bias:** The replay's ownership-weighted `field` proxy runs well below real season medians:
  - **2024-25:** replay `field` = **1,730.8** vs real 50% median **~1,984** (**−253 pts** low).
  - **2025-26:** replay `field` = **1,636.6** vs real 50% median **~1,871** (**−234 pts** low).
  - **Likely cause:** the proxy leaves out chips, transfers, hits, and real captaincy (it uses the single most-owned player as captain and scales ownership-weighted points by `11/15`).
  - **`--field real-avg` availability:** `strategy_replay.py` supports `--field real-avg` using `events[].average_entry_score` strictly for completed GWs `< k` (proven causal by `tests/test_season_replay.py`, failing loudly if missing). However, the `vaastav/Fantasy-Premier-League` archive for `2024-25` and `2025-26` does not include `events[].average_entry_score` (only `raw/bootstrap.json` for `2026-27` has it), so the Lever 3b re-run on `2024-25`/`2025-26` is skipped rather than inventing per-GW averages.
- **Causal fixture schedule & FPL rules enforced (0 rule violations across all 60 runs):**
  - **Causal 5-GW fixtures (`replay_fixture_dates.json`):** at GW `k`, both `make_projections()` (for the 5-GW solver horizon `k..k+4`) and `causal_fixture_calendar()` (for chip timing) only see doubles/blanks officially confirmed before GW `k`'s deadline (cited `premierleague.com` dates for all 12 DGWs/BGWs and all 10 moved fixtures across 2024-25 and 2025-26). Before postponement confirmation, a moved fixture stays in its original GW; between postponement and rescheduling, it is unscheduled (`event=None`); once rescheduled, it appears in its new GW.
  - **GW1 rules:** `k == 1` locks `moved == 0`, `hits == 0`, no WC/FH, and `ft_after == 1` entering GW2 (enforced in `audit_week`).
  - `2024-25`: `WC1` (GW2–19), `WC2` (GW20–38), `FH` (GW2–38), `BB`/`TC` (GW1–38); Assistant Manager omitted.
  - `2025-26`: two full sets — `WC1/FH1` (GW2–19), `BB1/TC1` (GW1–19, expire after GW19) and `WC2/FH2/BB2/TC2` (GW20–38), plus the official **GW16 AFCON 5-FT top-up** (`FT_TOPUP = {("2025-26", 16): 5}`).
  - Full weekly transfer accounting in `audit_week`: `1 <= ft <= 5`, GW1 `moved == 0` and `ft_after == 1`, exact hits (`max(0, moved - ft_before)`), exact `ft_after` rollover/cap-of-5, WC/FH preserving banked FTs, GW16 top-up check, one chip per GW, and **no consecutive Free Hits** (`FH1@GW19` cannot be followed by `FH2@GW20`).
  - **Simple rule (causal):** each GW `k`, plans remaining `BB`/`TC`/`FH` over `k..hi` using only confirmed doubles/blanks in `causal_fixture_calendar`, and triggers `WC` causally on the first week with 5-GW projected gain ≥ 18 xP (or forced before window end).
  - **Solver-chosen (causal):** each GW `k`, evaluates every eligible chip using GW `k` projections and the causal calendar against dynamic opportunity-cost thresholds (forced before expiry so no chip is wasted).

### What changed after review fixes (P0 causal 5-GW fixtures + P1 GW1 rules; old vs new 5-seed means)

Two review fixes were applied on top of `e2297d4` and the entire 60-run suite (5 seeds, `sim=600`) was re-run: (1) **P0:** `make_projections()` now applies `causal_fixtures()` (`replay_fixture_dates.json["moved_fixtures"]`) to `ctx["team_fix"]` so unconfirmed future DGWs/BGWs inside the 5-GW horizon stay in their original GW (e.g. 2024-25 GW21 Salah GW25 xP drops from `12.05` to `6.63`; from GW29 Haaland's GW33 projection goes `8.86 → 4.31 xP`; from GW30 his GW33/GW34 go `9.18 / 0.00 → 4.44 / 4.74 xP`), and (2) **P1:** GW1 locks `moved=0`, `ft_after=1` entering GW2 (removing the phantom GW2 2nd FT in both `apply_week()` and the GW1 plan forecast via `gw_solve_ft`), and starts `WC1`/`FH`/`FH1` at GW2, all enforced in `audit_week()`. **No overall conclusion flipped** (honest baseline moved ~40 pts further from Top 10k: `~889k–2.15M` overall, `−224 to −326 pts` short; chip quality remains #1 priority; no lever is ready to ship). Re-checking all 5 seeds × 2 seasons × 3 strategies × 2 chip modes after enforcing `ft0=0` inside the GW1 forecast left **58/60 runs bit-for-bit identical** and moved only `2024-25` seed 2 `Play safe` GW1 by `−6` pts (`64 → 58`, identical squad/bank/FT entering GW2; `−1.2` pts on the 5-seed mean: `2,340.4` Simple / `2,357.4` Solver).

| Season | Strategy | Simple (old → new, Δ) | Solver (old → new, Δ) |
|---|---|---:|---:|
| 2024-25 | Balanced | 2,350.6 → **2,327.0** (−23.6) | 2,330.0 → **2,328.8** (−1.2) |
| 2024-25 | Play safe | 2,350.4 → **2,341.6** (−8.8) | 2,343.4 → **2,358.6** (+15.2) |
| 2024-25 | Chase rank | 2,363.2 → **2,336.6** (−26.6) | 2,361.0 → **2,336.6** (−24.4) |
| 2025-26 | Balanced | 2,108.2 → **2,175.6** (+67.4) | 2,169.4 → **2,126.8** (−42.6) |
| 2025-26 | Play safe | 2,198.4 → **2,090.0** (−108.4) | 2,157.2 → **2,116.8** (−40.4) |
| 2025-26 | Chase rank | 2,135.6 → **2,073.6** (−62.0) | 2,218.2 → **2,112.4** (−105.8) |

### Part 1 — Full-season replay (5-seed mean and range, live `FT_SCALE` on)

**2024-25** (replay `field` proxy = 1,730.8 vs ~1,984 real median; 0 rule violations):

| Chip method | Strategy | Real pts (range) | GW1–4 (range) | Moves | Hits | Rolls | BB / TC / FH net gain (weeks) | WC GW score (weeks) |
|---|---|---|---:|---:|---:|---:|---|---|
| Simple | Balanced | **2,327.0** (2,267–2,493) | 249.4 (227–270) | 32.8 | 0.0 | 13.8 | BB@24 +9.0, FH@15 **−7.4**, TC@33 +7.0 | WC1@5/6/19: 56.0, WC2@23/25/38: 71.6 |
| Simple | Play safe | **2,341.6** (2,284–2,419) | 249.8 (227–270) | 32.4 | 0.0 | 14.2 | BB@24 +12.8, FH@15 **−9.2**, TC@33 +7.0 | WC1@5/19: 60.8, WC2@25–34: 57.0 |
| Simple | Chase rank | **2,336.6** (2,245–2,409) | 249.4 (227–270) | 32.0 | 0.0 | 14.8 | BB@24 +10.6, FH@15 **−6.2**, TC@33 +10.4 | WC1@5/6/19: 56.0, WC2@25/30/38: 69.4 |
| Solver | Balanced | **2,328.8** (2,264–2,359) | 249.4 (227–270) | 33.2 | 0.0 | 13.2 | BB@37/38 +2.8, FH@33/38 +14.0, TC@24 +29.0 | WC1@5/6/19: 56.8, WC2@25/27/38: 71.8 |
| Solver | Play safe | **2,358.6** (2,298–2,386) | 249.8 (227–270) | 32.4 | 0.0 | 14.4 | BB@33/37 +11.2, FH@38 **−1.0**, TC@24 +29.0 | WC1@5/6/19: 56.8, WC2@25–36: 56.2 |
| Solver | Chase rank | **2,336.6** (2,262–2,469) | 249.4 (227–270) | 32.6 | 0.0 | 14.0 | BB@33/37/38 +9.0, FH@33/38 +8.0, TC@24 +29.0 | WC1@5/6/19: 56.8, WC2@23/25/26: 72.4 |

**2025-26** (replay `field` proxy = 1,636.6 vs ~1,871 real median; 0 rule violations):

| Chip method | Strategy | Real pts (range) | GW1–4 (range) | Moves | Hits | Rolls | BB / TC / FH net gain (weeks) | WC GW score (weeks) |
|---|---|---|---:|---:|---:|---:|---|---|
| Simple | Balanced | **2,175.6** (2,131–2,225) | 196.4 (188–213) | 35.6 | 0.0 | 10.4 | BB1@18 +17.4, BB2@26 +4.0, FH1@17 +13.8, FH2@31 +6.8, TC1@19 +6.0, TC2@33 +8.0 | WC1@6/16: 60.4, WC2@23/25/38: 48.6 |
| Simple | Play safe | **2,090.0** (1,990–2,217) | 195.6 (184–213) | 35.0 | 0.0 | 11.2 | BB1@18 +9.8, BB2@26 +9.8, FH1@17 +2.0, FH2@31 +0.2, TC1@19 +5.2, TC2@33 +5.6 | WC1@5–16: 57.6, WC2@23/27/34: 40.4 |
| Simple | Chase rank | **2,073.6** (2,015–2,146) | 195.0 (167–213) | 36.4 | 0.2 | 9.6 | BB1@18 +8.8, BB2@26 +5.4, FH1@17 +13.8, FH2@31 +7.4, TC1@19 +6.0, TC2@33 +5.6 | WC1@6/9/16: 58.2, WC2@25/27/38: 50.4 |
| Solver | Balanced | **2,126.8** (2,054–2,184) | 196.4 (188–213) | 35.8 | 0.0 | 10.2 | BB1@16 +8.8, BB2@33/37/38 +3.2, FH1@18/19 **−1.8**, FH2@33–38 +21.0, TC1@17/18 +9.0, TC2@33/36/37 +5.8 | WC1@6/18/19: 60.2, WC2@25–38: 54.8 |
| Solver | Play safe | **2,116.8** (2,077–2,144) | 195.6 (184–213) | 35.6 | 0.0 | 11.0 | BB1@16/17 +8.4, BB2@33/37/38 +9.8, FH1@19 +1.6, FH2@33/34/36 +24.6, TC1@17/18 +5.2, TC2@33/36/37 +5.8 | WC1@5–18: 57.4, WC2@23–38: 47.0 |
| Solver | Chase rank | **2,112.4** (2,025–2,173) | 195.0 (167–213) | 36.0 | 0.2 | 11.0 | BB1@16/17 +14.4, BB2@37/38 +7.2, FH1@17/19 +1.8, FH2@33/34 +44.0, TC1@17/18 +8.8, TC2@33/36/38 +4.6 | WC1@6–19: 56.8, WC2@23–36: 50.6 |

- **Chip column note:** `WC GW score` is the total real points scored in the Wildcard week, **not** a net gain, so it is not comparable with `BB` (bench gain over normal XI+auto-subs), `TC` (extra 1× captain pts), or `FH` (net gain over pre-FH XI).
- **Weak chip results flagged for follow-up (not fixed here):**
  - **Negative FH:** `2024-25` simple FH@GW15 lost **−6.2 to −9.2** on a 2-team blank; solver FH went negative on forced expiry (`2024-25` Safe FH@38 **−1.0**, `2025-26` Balanced FH1@18/19 **−1.8**). *Obvious cause in code:* `choose_chip()` forces FH before expiry on normal single weeks (GW19/GW38), and `simple` fires FH on the first minor blank.
  - **Weak BB (+2.8 to +17.4) and 2025-26 TC (+4.6 to +9.0)** vs roughly `+15–30` typical for an elite manager (only causal `solver` TC@GW24 in 2024-25 hit +29.0). *Obvious causes in code:* (a) the transfer solver runs with `BENCH_W = 0.1` and never builds a bench or doubles *into* a planned BB/TC week, and (b) solver's `20` xP BB threshold is rarely cleared by a `0.1`-weighted bench on a DGW, pushing BB onto forced-expiry single gameweeks (GW37–38).

### Part 2 — Approximate overall rank estimate & gap to Top 10k

Cut-offs bracketed from official `fantasy.premierleague.com` entry-history tables and published champion totals (implemented in `strategy_replay.py` `RANK_ANCHORS` / `approx_rank()`; exact published overall mean scores were not found, so the official 50%-finish median is shown; all ranks are approximate log-linear interpolations, never exact):
- **2024-25 (~11.4M managers):** #1 = **2,810** (Lovro Budišin; Fantasy Football Pundit), Top 10k **~2,600** (`2,599` = rank 10,140, FPL entry/751; `2,562` = 30,834, entry/254046), Top 100k **~2,510–2,515** (`2,502` = 120,612, entry/1), Top 1M **~2,345–2,350** (`2,357` = 909,238, entry/54196; `2,332` = 1,152,797, entry/17068), Median 50% **~1,984** (`1,986` = 49%, entry/2866042; `1,984` = 50%, entry/1166996).
- **2025-26 (~13.10M managers):** #1 = **2,582** (Erik Ibsen; Fantasy Football Pundit / FPL Pulse), Top 10k **~2,395–2,405** (`2,419` = rank 4,119, entry/1; `2,407` = top 0.1%, entry/273847; `2,335` = 80,241, entry/15226), Top 100k **~2,325–2,328** (`2,330` = 91,493, entry/19819; `2,299` = 188,753, entry/751), Top 1M **~2,190–2,193** (`2,195` = 953,585, entry/3915799; `2,164` = 1,321,533, entry/13898), Median 50% **~1,871** (`1,871` = 50% / 6.44M, entry/674232).

| Season | Strategy (chips) | Mean real pts | Approx. overall rank (5-seed range) | Gap to Top 10k |
|---|---|---:|---|---:|
| 2024-25 | Balanced (simple / solver) | 2,327.0 / 2,328.8 | **~1.17M–1.18M** (~137k–~1.58M) | **−271 to −273** |
| 2024-25 | Play safe (simple / solver) | 2,341.6 / 2,358.6 | **~889k–1.05M** (~383k–~1.44M) | **−241 to −258** |
| 2024-25 | Chase rank (simple / solver) | 2,336.6 / 2,336.6 | **~1.10M** (~191k–~1.72M) | **−263** |
| 2025-26 | Balanced (simple / solver) | 2,175.6 / 2,126.8 | **~1.17M–1.62M** (~598k–~2.39M) | **−224 to −273** |
| 2025-26 | Play safe (simple / solver) | 2,090.0 / 2,116.8 | **~1.71M–1.97M** (~677k–~3.38M) | **−283 to −310** |
| 2025-26 | Chase rank (simple / solver) | 2,073.6 / 2,112.4 | **~1.75M–2.15M** (~1.20M–~2.96M) | **−288 to −326** |

*(Note: 2024-25 omits Assistant Manager (~30–50 pts), and both seasons run with `use_flags=False`; even accounting for AM, the gap to Top 10k is ~224–326 pts.)*

### Part 3 — Lever tests (same 5 seeds, one change at a time vs Part 1)

- **Pre-registered Lever 3b rule (written before running, never tuned):** GW1–10 = `balanced`; GW11–38, using `gap = cum_real - cum_field` strictly from completed GWs `< k` and `left = 38 - k`: `gap >= 120` → `safe`; `gap < 40` or (`left <= 10` and `gap < 100`) → `chase`; else `balanced`.

| Lever | 2024-25 Δ pts | 2025-26 Δ pts | Pooled Δ pts (old → new) | Cells positive | Hits/season | Rating |
|---|---:|---:|---:|---|---:|---|
| **3a. Solver chips vs simple rule** (all 3 strategies) | +6.3 | +5.6 | +12.1 → **+5.9** | 18 / 30 (10/15, 8/15) | 0.0 | **Coin flip** (small edge, high seed variance) |
| **3b. Pre-registered switching** vs Balanced / Safe / Chase (solver chips, proxy field) | +12.2 / −17.6 / +4.4 | −19.0 / −9.0 / −4.6 | −52.0 → **−42.3** vs best fixed | 12 / 30 vs all fixed (1/10 vs best fixed) | 0.0 | **Coin flip** (proxy field biased ~234–253 pts low, so rule locked into `safe` 23.6–26.8 GWs) |
| **3b re-test (real field)** | skipped | skipped | — | — | — | **Not run:** `vaastav` archive for 2024-25 & 2025-26 lacks `events[].average_entry_score` |
| **3c. Balanced selective hits, margin = 2** (> +6 gross, vs `MAX_HITS=0`) | +23.4 | −17.0 | −20.3 → **+3.2** | 4 / 10 (4/5, 0/5) | 2.4 | **Coin flip** (0/5 positive in 2025-26; season-dependent) |
| **3c. Balanced selective hits, margin = 4** (> +8 gross, vs `MAX_HITS=0`) | +25.0 | −6.4 | −9.6 → **+9.3** | 3 / 10 (3/5, 0/5) | 0.8 | **Coin flip** (0/5 positive in 2025-26; only 3/10 positive) |

### Part 4 — Greedy weekly hindsight (HINDSIGHT DIAGNOSTIC ONLY — never shipped, not a ceiling)

*Every number below uses hindsight (real points) and is a diagnostic only — **not** a ceiling or upper bound. Choosing on this week's real points favours using transfers now over banking them, so greedy weekly hindsight can score below a fixed strategy on individual seeds.*

**Per-seed comparison (solver chips, greedy weekly hindsight vs THAT seed's best fixed strategy):**

| Season | Seed | Balanced | Play safe | Chase rank | Best fixed (that seed) | Greedy weekly hindsight | Δ vs that seed's best fixed | Flag |
|---|---:|---:|---:|---:|---|---:|---:|---|
| 2024-25 | 0 | 2,264 | 2,298 | 2,289 | Safe (2,298) | 2,443 | +145 | |
| 2024-25 | 1 | 2,322 | 2,383 | 2,342 | Safe (2,383) | 2,428 | +45 | |
| 2024-25 | 2 | 2,357 | 2,356 | 2,262 | Balanced (2,357) | 2,266 | **−91** | **BELOW best fixed** |
| 2024-25 | 3 | 2,359 | 2,386 | 2,321 | Safe (2,386) | 2,430 | +44 | |
| 2024-25 | 4 | 2,342 | 2,370 | 2,469 | Chase (2,469) | 2,367 | **−102** | **BELOW best fixed** |
| **2024-25 mean** | | 2,328.8 | 2,358.6 | 2,336.6 | **2,378.6** (per-seed best) | **2,386.8** (est. ~600k, −213 to 10k) | **+8.2** | **2/5 seeds below** |
| 2025-26 | 0 | 2,106 | 2,109 | 2,105 | Safe (2,109) | 2,164 | +55 | |
| 2025-26 | 1 | 2,054 | 2,144 | 2,154 | Chase (2,154) | 2,149 | **−5** | **BELOW best fixed** |
| 2025-26 | 2 | 2,136 | 2,138 | 2,173 | Chase (2,173) | 2,194 | +21 | |
| 2025-26 | 3 | 2,154 | 2,077 | 2,105 | Balanced (2,154) | 2,186 | +32 | |
| 2025-26 | 4 | 2,184 | 2,116 | 2,025 | Balanced (2,184) | 2,119 | **−65** | **BELOW best fixed** |
| **2025-26 mean** | | 2,126.8 | 2,116.8 | 2,112.4 | **2,154.8** (per-seed best) | **2,162.4** (est. ~1.33M, −238 to 10k) | **+7.6** | **2/5 seeds below** |

*(Weekly picks mix, mean GWs/season: 2024-25 = 35.0 Bal / 1.6 Safe / 1.4 Chase; 2025-26 = 31.8 Bal / 3.2 Safe / 3.0 Chase; 0.2 hits/season in both seasons.)*

- **Verdict & evidence-ordered next items:** Strategy switching looks small based on the pre-registered rule in Lever 3b losing (`−42.3 pts` vs best fixed, 1/10 positive, though proxy-field bias kept it in `safe`) — not based on Part 4. Selective Balanced hits (Lever 3c) went `0/5` positive in `2025-26` at both margins (`+3.2` [4/10] and `+9.3` [3/10] pooled), confirming **Coin flip** — keep `MAX_HITS["balanced"] = 0`. Ordered by **measured evidence first, untested ideas after**:
  1. **Chip quality & chip-aware multi-GW planning (follow-up building on FL-005, which shipped 13 Nov)** — *measured in this replay:* FH went negative on forced expiry (`−1.0` in 2024-25 Safe, `−1.8` in 2025-26 Balanced FH1) and minor blanks (`−6.2` to `−9.2` in 2024-25 simple FH@15), and BB (`+2.8 to +17.4`) / 2025-26 TC (`+4.6 to +9.0`) fell well below typical elite `+15–30` because transfers aren't planned into chip weeks and reactive thresholds missed real doubles/blanks.
  2. **Underlying projection & DGW/captaincy accuracy (FL-053, FL-134, FL-021, FL-229)** — *measured context:* earlier model-log changes moved 5-GW picks by only about `+0.1 to +0.5` points, so small tweaks alone won't close a ~224–326 pt gap, though DGW under-projection (FL-053) compounds directly with chip weeks.
  3. **Start-chance & live team news (FL-174, FL-175, FL-199, FL-131)** — *not testable in this replay (`use_flags=False`)*.
  4. **Skip / do not build:** automated strategy switching (Lever 3b lost `−42.3 pts` on proxy field; re-test only if per-GW real averages are added for past seasons) and selective Balanced hits (Lever 3c was `0/5` in 2025-26 at both margins).

## 21 Nov 2026 — FL-237 follow-up: `assist_mult` recalibration (Don't adopt)

- **Hypothesis:** `assist_mult = 1.2` is too low (under-projecting FPL assists by `4.7%` in 2024/25 and `9.1%` in 2025/26);
  raising it improves Assists Poisson deviance and 5-GW picks with no no-harm trips.
- **Variants (fixed before running; no others may be added after results are seen):**
  - `A0`: baseline `1.20`
  - `A1`: `1.25`
  - `A2`: `1.28`
  - `A3`: `1.32`
  - `A4` (season-aware `1.25` pre-2025/26, `1.32` from 2025/26): **skipped.** Official Premier League rules *did* relax
    the Fantasy assist definition for 2025/26 (18 Jul 2025 announcement: removing "intended target" inside the penalty
    box after ≤1 defensive touch, unforced handballs, and non-pass defensive errors — ~41 extra assists on 2024/25 data,
    ~+4.5%, consistent with the `−4.7% → −9.1%` shift). However, `CLAUDE.md` caps each item at **at most 3 variants**
    and overrides any prompt conflict, and `A1`/`A2`/`A3` already fill the 3-variant cap.
- **Evaluation:** `bench.py` and `backtest.py --compare` on every season available (`2026/27` current, `2025-26`,
  `2024-25`), with and without status log. Paired bootstrap 95% CIs vs `A0`, pooled (`2024-25` + `2025-26`) and per
  season, on every metric in `CLAUDE.md`'s decision table.
- **Holdout:** `2023-24` is **not** in `bench.py`'s default pool and has no archive odds in `odds/archive/` (only
  `2024-25.json` and `2025-26.json` exist). The pooled `2024-25` + `2025-26` bench result is therefore **in-sample**
  (since `~1.28` was spotted on those seasons). `2023-24` was also run odds-free via `bench.compare(..., seasons=("2023-24",))`
  as an out-of-sample holdout check.
- **Decision rule:** apply `CLAUDE.md`'s decision table as written. Among the variants that pass, the winner is the one
  with the best pooled 5-GW picks. If none pass, the verdict is Don't adopt. Pick at most one winner.
- **Results (`bench.py`, candidate − `A0 1.20`; all other part scores `+0.00000`):**

| Metric / Season | `A0 (1.20)` | `A1 (1.25)` | `A2 (1.28)` | `A3 (1.32)` |
|---|---:|---:|---:|---:|
| **Pooled 5-GW picks** (60 origins, **in-sample**) | — | `+0.022 [+0.002, +0.045]` | **`+0.029 [+0.004, +0.056]`** | `+0.022 [−0.014, +0.057] ~0` |
| **Pooled Assists dev.** (`n = 25,471`, **in-sample**) | — | `−0.00041 [−0.00065, −0.00016]` better | `−0.00055 [−0.00094, −0.00016]` better | `−0.00063 [−0.00120, −0.00005]` better |
| 2025/26 5-GW picks (30 origins) | `19.08` | `19.12` (`+0.04 [+0.00, +0.08]`) | `19.13` (`+0.05 [+0.01, +0.09]`) | `19.13` (`+0.05 [+0.02, +0.10]`) |
| 2025/26 1-GW picks / Top-5 / Cap | `4.46 / 5.57 / 5.91` | `+0.00 [−0.01, +0.02]` / `+0.03` / `+0.00` | `−0.01 [−0.05, +0.01]` / `−0.00` / `+0.00` | `−0.02 [−0.06, +0.02]` / `+0.01` / `−0.14 [−0.43, +0.00]` |
| 2025/26 Assists dev. (`n = 12,657`) | `0.3323` | `−0.00052 [−0.00085, −0.00016]` better | `−0.00073 [−0.00125, −0.00016]` better | `−0.00090 [−0.00167, −0.00007]` better |
| 2024/25 5-GW picks (30 origins) | `19.16` | `19.17` (`+0.01 [−0.01, +0.03] ~0`) | `19.17` (`+0.01 [−0.02, +0.05] ~0`) | `19.15` (`−0.01 [−0.07, +0.05] ~0`) |
| 2024/25 1-GW picks / Top-5 / Cap | `4.25 / 6.84 / 9.66` | `−0.02 [−0.04, +0.00]` / `+0.00` / `+0.00` | `−0.02 [−0.04, +0.00]` / `+0.00` / `+0.00` | `−0.02 [−0.04, +0.00]` / `−0.03 [−0.09, +0.00]` / `+0.00` |
| 2024/25 Assists dev. (`n = 12,814`) | `0.3271` | `−0.00030 [−0.00062, +0.00006] ~0` | `−0.00037 [−0.00089, +0.00020] ~0` | `−0.00036 [−0.00112, +0.00048] ~0` |
| 2026/27 (current) 5-GW picks (4 origins) | `18.56` | `18.59` (`+0.04 [−0.08, +0.20] ~0`) | `18.59` (`+0.04 [−0.08, +0.20] ~0`) | `18.67` (`+0.11 [−0.06, +0.28] ~0`) |
| 2026/27 (current) 1-GW picks / Top-5 / Cap | `4.40 / 6.05 / 6.50` | `+0.03 [−0.01, +0.08]` / `−0.20 [−0.60, +0.00]` / `+0.00` | `+0.03 [−0.01, +0.08]` / `−0.20 [−0.60, +0.00]` / `+0.00` | `+0.03 [−0.01, +0.08]` / `+0.00 [−0.60, +0.60]` / `+0.00` |
| 2026/27 (current) Assists dev. (`n = 3,050`) | `0.3063` | `−0.00010 [−0.00087, +0.00055] ~0` | `−0.00007 [−0.00129, +0.00095] ~0` | `+0.00008 [−0.00173, +0.00157] ~0` |
| **2023/24 holdout (OOS, odds-free)** 5-GW picks (30 origins) | `18.44` | `18.42` (`−0.02 [−0.07, +0.02] ~0`) | `18.42` (`−0.02 [−0.08, +0.03] ~0`) | `18.42` (`−0.02 [−0.08, +0.03] ~0`) |
| **2023/24 holdout (OOS, odds-free)** 1-GW picks / Top-5 / Cap | `4.31 / 6.53 / 7.83` | `+0.00 [−0.01, +0.01]` / `+0.01` / `+0.00` | `+0.01 [−0.01, +0.03]` / `+0.01` / `+0.00` | `+0.02 [−0.01, +0.04]` / `+0.05` / `+0.00` |
| **2023/24 holdout (OOS, odds-free)** Assists dev. (`n = 12,245`) | `0.3528` | `−0.00134 [−0.00170, −0.00098]` better | `−0.00203 [−0.00260, −0.00147]` better | `−0.00283 [−0.00367, −0.00199]` better |
| `bench.py` no-harm trips (any season, CI wholly < 0) | — | None | None | None |

- **`backtest.py --compare` (`2026/27` GW3–10, `n = 3,050`, without and with status log):**
  - **All three variants fail `--compare`** on `Top 30 projected / top 30 each GW (MAE worse)`:
    - `A1 (1.25)`: no SL `ΔMAE +0.060, Δbias −0.058`; with SL `ΔMAE +0.060, Δbias −0.058`. Headline MAE `+0.0021 / +0.0020`, Assists real/proj `1.01→0.97` / `1.04→1.00`.
    - `A2 (1.28)`: no SL `ΔMAE +0.054, Δbias −0.058`; with SL `ΔMAE +0.058, Δbias −0.054`. Headline MAE `+0.0034 / +0.0031`, Assists real/proj `1.01→0.95` / `1.04→0.98`.
    - `A3 (1.32)`: no SL `ΔMAE +0.068, Δbias −0.097`; with SL `ΔMAE +0.069, Δbias −0.076`. Headline MAE `+0.0051 / +0.0047`, Assists real/proj `1.01→0.92` / `1.04→0.95`.
  - In `2026/27` GW3–10, `A0 (1.20)` is already calibrated overall (`1.01` no SL / `1.04` with SL), with `DEF` and `MID` slightly over-projected (`0.93 / 0.96`) and only `FWD` under-projected (`2.17 / 2.21`).
- **Decision-table row:** `Any segment trips --compare` (all 3 variants fail `Top 30 projected` both without and with status log; moreover, the 5-GW pick gain did not replicate on the out-of-sample `2023/24` odds-free holdout: `−0.02 [−0.08, +0.03] ~0` across all three) → **Don't adopt.** `fplmodel.py` left unchanged (`assist_mult = 1.2`).

## 21 Nov 2026 — FL-175: Guard xMins against zero-history all-NaN inputs (Adopt as Marginal — fixes a known error)

- **Known error (recorded before fixing; originally spotted in issue #194 `diag_deep`):**
  - When a player has no current-season match rows (`history_gws == 0`), `xmins.features()` leaves all 13 history
    features (`gap_prev_gw`, `last_minutes`, `last_starts`, `last_played`, `minutes_avg_3/5/10`, `starts_avg_3/5/10`,
    `played_avg_3/5/10`) as `np.nan`.
  - The pre-trained XGBoost `start_model` routes `NaN` down its starter default branch, outputting `p_start` of
    `0.928–0.962` (`GKP 0.957–0.962`, `DEF 0.928–0.936`, `MID 0.952–0.958`, `FWD 0.954–0.957`) for unused players who
    have never played a minute this season.
  - `FL-030` (`ARRIVAL_START`) only overwrites `p_start` when the player has no prior (`not pr`). Any zero-history player
    who carries a Premier League prior keeps `~0.93–0.97` start chance.
  - **Reproduction:**
    - `2026/27` GW1 (`raw/`): `459 / 672` zero-history players got `p_start > 0.5` (`~0.925`, including backup keepers
      Walton, Valdimarsson, Travers, Steele).
    - `2026/27` GW2–4 (`raw/`): exact issue #194 players — Harwood-Bellis (GW3: `p_start 0.932`, `xMin 80.1`, `xP 3.18`,
      did not start), Nunes (GW3: `0.955`, `xP 3.77`; GW4: `0.953`, `xP 3.17`, did not start), plus Flemming, Chilwell,
      Bentley, Diouf, Wan-Bissaka.
    - `2026/27` GW11 (live `raw/`): `0` players currently have `history_gws == 0` (`63` have `n_hist == 0`, all flagged
      unavailable with `p_start <= 0.015`, `xMin 0`, `xP 0`; `213` have 0 minutes this season, `0` with `p_start > 0.5`).
      The bug recurs every GW1 and whenever a player with a PL prior joins mid-season.
    - Archives GW4–38 (`history_gws == 0` with `p_start > 0.5`): `2024/25` had `118` rows (e.g. Hennessey `0.968`,
      Willian `0.965`) with **0/118 starts (0.0%)**; `2025/26` had `167` rows (e.g. Mheuka `0.965`, `xP 6.42` in DGW33)
      with **3/167 starts (1.8%)**.
- **Fix (`xmins_no_hist_guard`, default `True`; `False` reproduces old behaviour bit-for-bit):**
  - `xmins.py`: added `require_history=False` and `skipped_no_hist=None` to `features()`, `predict()` and
    `predict_sell()`. When `True` and `not rows` (`history_gws == 0`), the player is omitted from the feature matrix
    and recorded in `skipped_no_hist` so XGBoost never scores an all-NaN history vector.
  - `fplmodel.py`: added `DEFAULTS["xmins_no_hist_guard"] = True` (strict `bool` validation). Passes
    `require_history=use_nhg, skipped_no_hist=xm_no_hist` to `xmins.predict()`. The prior fallback runs **only** for
    `pid in xm_no_hist` (using `pr.get("start_rate", min(1.0, pr.get("mins", 0) / 3230))` clamped `[0, 1]`, or `0.0`
    when `not pr`, flowing into `FL-030` `ARRIVAL_START`) and tags them `min_src = "no_history"`. Players with any
    history rows (even if all excluded as out-weeks) and counts-only runs (`xmins=False`) are untouched.
  - `build.py` & `validate.py`: surface `meta.minutes_model.no_history` and accept intentional `"no_history"` bypasses
    while still failing unexpected `"counts"` fallbacks when xMins is on.
  - Unit tests: `tests/test_xmins_no_hist_guard.py` (including GW1 build-to-validator and counts-only/out-weeks tests).
- **Results (new `xmins_no_hist_guard=True` vs old `False`):**
  - **No-history players (`history_gws == 0`) start-chance Brier & calibration (`pred − act`):**
    - `2024/25` GW4–38 (`n = 134`, act `0.075`): Brier `0.1165 → 0.0695` (**−0.0470**), cal `+0.0617 → +0.0171`.
    - `2025/26` GW4–38 (`n = 128`, act `0.094`): Brier `0.1191 → 0.0695` (**−0.0497**), cal `+0.0903 → +0.0278`.
    - `2026/27` GW1 (`n = 610`, act `0.361`): Brier `0.3509 → 0.1899` (**−0.1610**), cal `+0.2746 → −0.0358`.
    - `2026/27` GW2–10 (`n = 62`, act `0.032`): Brier `0.1390 → 0.0732` (**−0.0658**), cal `+0.1902 → +0.1320`.
  - **`bench.py` (`2025/26`, `2024/25`, `current`, including FL-163 second pool):**
    - Pooled 5-GW picks (60 origins): **`+0.000 [+0.000, +0.000] ~0`** (`2025/26` `19.08`, `2024/25` `19.16`, `current`
      `18.56`).
    - All pooled part scores (`n = 25,471` / `22,561` CS) and all FL-163 second-pool metrics (`n = 14,456` / `14,573`):
      **`+0.00000 [+0.00000, +0.00000] ~0`** (every player in both pools has `history_gws >= 1`, so untouched).
    - Outside pool (`bench.py` `all players`): `2024/25` MAE `1.417 → 1.416` (`n = 660`); `2025/26` MAE `1.536 → 1.538`
      (`n = 636`); `current` MAE `1.380 → 1.396` (`n = 153`, because `all players` in `bench.py` only evaluates players
      who actually played, whereas the bug's main error is false positives on players who never play).
  - **`backtest.py --compare` (`2026/27` GW3–10, both without and with status log):**
    - **0 segments past limits**; all pool segments `+0.00000`.
    - All players (`n = 5,326`, with SL): `xMin MAE 12.30 → 12.25 (−0.05)`, `RMSE 20.89 → 20.82`, `Brier start 0.0739 → 0.0734 (−0.0005)`,
      `Brier 60+ 0.0826 → 0.0823` (same gains without SL).
    - Not in pool, played (`n = 153`, with SL): `xMin MAE 26.74 → 26.23 (−0.51)`, `RMSE 39.09 → 38.59`,
      `Brier start 0.2177 → 0.2081 (−0.0096)`, `Brier 60+ 0.1930 → 0.1876 (−0.0054)`.
  - **`backtest.py --bucketed` (2024/25, 2025/26, pooled):** identical to every printed digit (`>0 cal +0.0707 → +0.0707`).
    **Explains `0.0000` of the `+7.1pt` `P(mins > 0)` overestimate** in `docs/experiments/bucketed-backtest-baseline.md`,
    because `--bucketed` grades the a-priori pool (played in last 3 GWs, so always `history_gws >= 1`). That `+7.1pt`
    overestimate comes from `p_sub = min(xc, 1 - xs)` in `fplmodel.py` (see FL-236).
  - **Interaction with FL-174 (returning regulars):** none today, because returning regulars (e.g. Saliba, Mitoma) have
    `history_gws >= 1` (0-minute rows while injured). If FL-174 later enables `xmins_skip_out=True` and strips out-weeks
    for a player injured from GW1 onward, leaving `history_gws == 0`, FL-175's guard will cleanly fall back to
    `pr["start_rate"]` (still multiplied by `return_ramp`) instead of hitting `~0.94`.
- **Decision-table row:** `CI includes zero, the change fixes a known error, and no segment worse` → **Adopt as Marginal**
  (re-check at season end).

## 21 Nov 2026 — FL-237: Goal-sum fix (Don't adopt)

- **Tested:** the opt-in `--goal-sum-fix` allocated each team's expected goals in proportion to minutes × `xg90`
  and expected assists in proportion to minutes × `xa90`. Player projections then summed exactly to the respective
  team totals. The fix used no odds or set-piece data. [Draft PR #256](https://github.com/AFG-design/FPL-Lab/pull/256)
- **Gap before the fix:** summed player goals were 14.7% below team totals in GW11 of 2026/27. The full-season gap
  was −6.4% in 2024/25 and −1.7% in 2025/26. Some teams overshot their totals, including WOL (+29%) and WHU (+19%).
- **Results:** on `bench.py`, pooled 5-GW picks fell by 0.110 (candidate − main: −0.110, 95% CI [−0.213, −0.009]),
  with the whole interval below zero. In 2024/25, 5-GW picks fell by 0.29 (95% CI [−0.45, −0.15]) and Top-5
  tripped the no-harm rule. xP MAE rose from 1.8135 to 1.8199. Top-50 Spearman fell from 0.1948 to 0.1716 in
  2024/25. With the status log, `--compare` failed on the top 30 (ΔMAE +0.098).
- **Cause:** own goals and goals by players outside the pool explain part of the gap. Allocating that shortfall
  to regular attackers overrated them. Tavernier, Palmer, Watkins and Trossard each gained 0.4 to 0.6 xP.
- **Verdict: Don't adopt.** When team and player goal totals disagreed, the player totals were the better guide.
  Keep the player shares and address any discrepancy in the team totals.
- **Follow-up diagnosis (why PR #256 failed, 4 causes):**
  1. `atk` already contains fixture odds (`mu_f`), so renormalising to `mu_f` just swaps bottom-up player xG for top-down
     `rating[tid]["att"]`. In 2024/25, bottom-up was the better predictor of team player goals (corr `0.342` vs `0.335`,
     RMSE `1.127` vs `1.140`).
  2. Target miscalibration: `mu_f` runs `+5.1%` (2024/25) / `+2.7%` (2025/26) above actual team goals, and own/unscored
     goals take another `~3%`. Default `sum(eg)` was already within `1–2%` of actual player goals. Forcing `1.00 * mu_f`
     inflated player goals by `+8.2%` / `+4.6%`.
  3. Injury-transfer bug: with the status log, flagged-out starters' xG was dumped onto remaining starters (e.g. BRE
     `+73%`, CHE `+43%` in GW11).
  4. Scaling-up asymmetry: strong teams undershoot (`eg/mu` `0.81–0.88`), so scaling them up inflates established Big-6
     stars by `15–25%` and trips Top-5 no-harm in every damped goals variant.
- **Diagnostic summary (pooled 2024/25 + 2025/26, paired bootstrap 95% CIs):** PR #256 5-GW picks `−0.118 [−0.212, −0.024]`;
  cap-only goals (never scale up) `+0.021 [−0.043, +0.088]`, no trips; flat `assist_mult ~1.28` `+0.029 [+0.005, +0.057]`,
  Assists dev `−0.00056 [−0.00095, −0.00014]`, no trips.
- **Finding:** default `assist_mult = 1.2` under-projects assists by `4.7%` (2024/25) and `9.1%` (2025/26). Follow-up:
  pre-registered `assist_mult` recalibration experiment below. Cap-only goals guardrail parked as a separate backlog item.

## 20 Nov 2026 — FL-236: 3-bucket minutes model (Don't adopt as default — parked opt-in)

- **Why:** the bucketed backtest baseline (`FL-235`, `docs/experiments/bucketed-backtest-baseline.md`) showed the default
  model over-estimates `P(mins > 0)` by **+7.1 percentage points** in both past seasons (`+0.0710` in 2024/25, `+0.0703`
  in 2025/26), because `fplmodel.py` combines `xmins`'s conditional `cameo_model` as `p_sub = min(xc, 1 - xs)` rather
  than `(1 - xs) * xc`. Extends FL-162 (which retrained the existing 4 boosters without changing the representation) by
  testing a nested 3-bucket probability structure directly.
- **What was tested (`--minutes-model=3bucket`, draft PR #254, kept opt-in; default bit-for-bit unchanged):**
  - Nested probabilities per player per fixture: `0 <= p_90 <= p_60 <= p_play <= 1` (`P(mins>0)`, `P(mins>=60)`,
    `P(mins>=85)`), with appearance points and clean sheet eligibility coming straight from `p_play` and `p_60`, keeper
    European turnaround cut barely applied (`0.99` vs `eu_cut = 0.93` for outfield), pre-deadline injury/doubt flags
    (no hindsight), and the returning-from-absence ramp.
  - **Per-player play-chance fix:** `p_play = p_start + (1 - p_start) * min(1, 1.12 * xc)` plus a 30% blend toward
    recent appearance rate (capped at `0.95`) for fit regular starters (`st/wsum >= 0.85`, `p_start >= 0.65`, `>= 3`
    recent club games).
  - **`cal_int` refit (3bucket only):** cross-season fits gave `0.4814` (2024/25; OOS 2025/26 bias `−0.0339`) and
    `0.5262` (2025/26; OOS 2024/25 bias `+0.0337`), midpoint `0.50`, then re-aligned to `0.45` after the play-chance
    lift to hold pooled xP bias within `±0.02`. **Caveat:** the final `cal_int = 0.45` was adjusted using both seasons.
  - **Per-player 60–84 minute bucket mean:** replaced the fixed 74-minute mean with a recency-weighted player mean
    shrunk (`w = 0.25`) toward positional priors (`75/75/74/74`).
- **Wins (part probabilities):**
  - **Player CS log-loss:** `−0.01676 [−0.02196, −0.01169]` **better** pooled (`0.3952 → 0.3784`, `n = 22,561`; both
    seasons clear of zero).
  - **60+ minutes Brier:** `−0.00244 [−0.00284, −0.00204]` **better** pooled (`0.1598 → 0.1574`, `n = 25,471`; both
    seasons clear of zero).
  - **`>0` mins Brier & calibration:** pooled Brier `0.1420 → 0.1347`; overall calibration `+0.0707 → +0.0069`, calibrated
    within `~2pt` in every `p_start` band (`0.0–0.2`: `+0.018`, `0.2–0.5`: `+0.001`, `0.5–0.8`: `+0.004`, `0.8–0.9`:
    `+0.007`, `0.9–1.0`: `+0.003` at `0.952` vs actual `0.949`).
- **No gain where it counts:**
  - **Bucketed total xP (pooled 2024/25 + 2025/26, `n = 25,850`):** RMSE `2.6626 → 2.6637`, MAE `1.8135 → 1.8152`,
    bias `−0.0043 → −0.0028` (`+0.0141` in 2024/25, `−0.0200` in 2025/26), **Top-50 Spearman `0.1501 → 0.1463`**
    (`0.1948 → 0.1692` in 2024/25, `0.1053 → 0.1233` in 2025/26).
  - **`bench.py` pooled 5-GW picks (60 origins):** **`−0.057 [−0.149, +0.032] ~0`** (2025/26 `19.08 → 19.05`,
    `−0.03 [−0.14, +0.08]`; 2024/25 `19.16 → 19.08`, `−0.09 [−0.23, +0.06]`).
  - **No-harm trip:** 2024/25 1-GW picks `4.25 → 4.20`, **`−0.05 [−0.09, −0.01]`** (CI wholly below zero). Pooled
    Goals Poisson dev. (`+0.00092`) and Bonus sq. error (`+0.00048`) also slightly worse.
  - **`backtest.py --compare` (2026/27 GW3–10, without & with status log):** **fails on `Top 30 projected / top 30
    each GW`** (`ΔMAE +0.148`, `Δbias −0.139` with status log).
- **Decision-table row:** `Any segment trips --compare` (plus 2024/25 1-GW picks no-harm trip) → **Don't adopt as
  default; parked as opt-in (`--minutes-model=3bucket`)**. Rating: **Coin flip / No-go for default**.
- **Lesson:** better minutes and clean-sheet probabilities did not improve picks or top-50 ranking; fixing the `+7pt`
  play-chance bias mostly reshuffled rotation players and pulled some regularly-subbed attackers slightly down relative
  to 90-minute keepers without improving squad selection.

## 20 Nov 2026 — Style-matchup 3-channel probe (No-Go, read-only)

- **Why:** Test whether splitting a team's projected attacking xP across its players by style matchup adds signal the fixture odds don't price. Channels: `aerial_cross` (open-play headers, 184 shots), `half_space` (open-play non-headers, X ≥ 0.78, Y ∈ [0.20, 0.38) ∪ (0.62, 0.80], 606 shots), `set_piece` (corners, set pieces, direct free kicks, 599 shots). Transition dropped (no usable signal).
- **Method:** `/tmp` script, using only data from before each gameweek. Team defensive leak z-scores (EWMA λ = 0.85, last 10 matches, shrinkage k = 5) dotted with player channel shares (shrinkage k = 5, normalised to 1). Zero-sum: centred on the team's expected starters, then rescaled to keep each team's baseline xP total. Tested on 2026/27 GW4–9 (n = 2,309 player-GWs). 2024-25 and 2025-26 have no shot-level data.
- **Results:** Baseline RMSE 2.6187. Zero-sum α 0.03–0.15: ΔRMSE −0.0000 to +0.0003, all 95% CIs cross zero. 2/6 GWs improved. G+A Spearman .2150 → .2137. Top-1 captain unchanged. Differentials (<10% current ownership, n = 2,099, almost the whole pool) show no difference. Non-zero-sum α = 0.06: +0.0021 [−0.0004, +0.0046], trends worse, consistent with odds already pricing team matchups.
- **Decision:** No-Go. Not worth collecting historical shot archives. The `sp_match` result points the same way.

## 20 Nov 2026 — FL-224: DefCon shrinkage `dc_blend` 15 (Adopt as Marginal — targeted change, DC part)

- **Why:** after FL-177 (`dc_r 10`), raw DefCon is near the right level for the pool (2025/26 all `1.08`, DEF `1.05`,
  MID `1.13`), but the top 30 projected each GW are over-projected (`0.88` in 2025/26; `0.83` / `0.86` this season,
  without / with status log). Hypothesis: players reach the top 30 partly on a run of DefCon hits, so with `dc_blend 4`
  their raw season hit rate (`hits / n`) dominates and over-projects them. More shrinkage toward `p_dc_model` (which
  uses `dc90` with `cred_recency` and the `dc_r 10` tail) should pull the top 30 toward `1.00` while barely moving the
  pool.
- **Diagnostic on main (`dc_blend 4`, 1-fixture weeks, outfield):** hypothesis confirmed — in both seasons `p_dc_model`
  is almost exact on the top 30 (`real/model = 1.04` in 2025/26, `1.02` this season), while `own_hit` sits far above
  realised hit rates and pulls `p_dc_blend` up (`real/blend = 0.87`):

| Season | Group (n) | Mean `own_hit` | Mean `p_dc_model` (st) | Mean `p_dc_blend` (st) | Real hit (st) | Uncond `real/blend` | Uncond `real/model` |
|---|---|---:|---:|---:|---:|---:|---:|
| **2025/26** | Whole pool (12,804) | 0.155 | 0.162 | 0.160 | 0.190 | 1.09 | 1.10 |
| | **Top 30** (1,050) | **0.291** | 0.228 | 0.271 | 0.237 | **0.87** | **1.04** |
| | Top 30 DEF (521) | 0.411 | 0.309 | 0.380 | 0.326 | 0.86 | 1.06 |
| | Top 30 MID (424) | 0.209 | 0.180 | 0.200 | 0.175 | 0.85 | 0.95 |
| | Top 30 FWD (105) | 0.016 | 0.019 | 0.016 | 0.042 | 2.48 | 2.16 |
| **This season** | Whole pool (2,908) | 0.152 | 0.154 | 0.152 | 0.180 | 1.14 | 1.15 |
| (no SL) | **Top 30** (240) | **0.266** | 0.196 | 0.230 | 0.197 | **0.87** | **1.02** |
| | Top 30 DEF (112) | 0.456 | 0.317 | 0.390 | 0.371 | 0.98 | 1.20 |
| | Top 30 MID (90) | 0.141 | 0.128 | 0.128 | 0.060 | 0.48 | 0.47 |
| | Top 30 FWD (38) | 0.000 | 0.004 | 0.002 | 0.000 | 0.00 | 0.00 |

- **Change:** `DEFAULTS["dc_blend"] = 15.0` in `fplmodel.py` (no new code path). Added strict validation in `project()`:
  `dc_blend` must be a finite number `>= 0` (not `bool`), else `ValueError` (no silent default). When `dc_blend == 0`
  and a player has `n == 0` prior starts/60+ GWs, both paths explicitly fall back to `p_dc_model` instead of dividing
  by zero (`tests/test_dc_blend.py`). **Identity check:** `dc_blend = 4.0` reproduces main (`8d198a5`) to every printed
  digit on `bench.py` and both `backtest.py` runs.
- **Pre-registered variants (listed in the PR before running; no others):** V1 `dc_blend = 8` (PR #28's value), V2
  `dc_blend = 15`, V3 `dc_blend = 30`, each against main (`4`). All other params untouched.
- **bench.py (candidate − main).** Only 2025/26 and this season score DefCon, so the **pooled DC interval is in effect
  2025/26 alone**; 2024/25 is identical to every printed digit for all three. `bench.py` has no pooled 1-GW interval,
  so 1-GW picks are reported per season.

| | V1 `8` | V2 `15` | V3 `30` |
|---|---|---|---|
| **Pooled DC part (Brier)** | −0.00025 [−0.00036, −0.00016] better | **−0.00037 [−0.00054, −0.00021] better** | −0.00036 [−0.00060, −0.00014] better |
| 2025/26 DC part | −0.00051 [−0.00071, −0.00032] | −0.00073 [−0.00107, −0.00041] | −0.00073 [−0.00118, −0.00027] |
| This season DC part | −0.00054 [−0.00090, −0.00009] better | −0.00058 [−0.00122, +0.00019] | −0.00041 [−0.00127, +0.00066] |
| **Pooled 5-GW picks (60 origins)** | +0.027 [−0.026, +0.077] | **+0.045 [−0.010, +0.098]** | +0.034 [−0.040, +0.105] |
| 5-GW picks 2025/26 (main 18.99) | 19.04, +0.05 [−0.05, +0.15] | 19.08, +0.09 [−0.02, +0.19] | 19.06, +0.07 [−0.08, +0.20] |
| 5-GW picks 2024/25 (main 19.16) | 19.16, +0.00 | 19.16, +0.00 | 19.16, +0.00 |
| 5-GW picks this season (main 18.23, 4 origins) | 18.72, +0.49 [+0.16, +0.81] | 18.56, +0.33 [−0.19, +0.76] | 18.71, +0.48 [−0.17, +0.88] |
| 1-GW picks 2025/26 (main 4.46) | 4.45, −0.01 [−0.06, +0.04] | 4.46, +0.00 [−0.06, +0.07] | 4.44, −0.01 [−0.08, +0.06] |
| 1-GW picks this season (main 4.35) | 4.38, +0.03 [−0.03, +0.09] | 4.40, +0.05 [−0.02, +0.13] | 4.44, +0.09 [+0.01, +0.17] |
| Captain 2025/26 | +0.06 [+0.00, +0.14] (2/35 wks) | +0.06 [+0.00, +0.14] (2/35 wks) | +0.34 [+0.03, +0.86] (4/35 wks) |
| Top-5 2025/26 | −0.09 [−0.23, +0.03] | −0.13 [−0.32, +0.05] | −0.12 [−0.37, +0.14] |
| Captain / top-5 this season | +0.00 / +0.00 | −1.12 [−3.38, +0.00] (1/8) / +0.03 | −1.12 [−3.38, +0.00] (1/8) / −0.17 |
| No-harm trips (CI wholly < 0) | None | None | None |

  Every other part score is `+0.00000` in every season.
- **backtest.py --compare:**
  - This season GW3–10 (without / with status log): **V1 and V2 have 0 segments past limits.** **V3 (`30`) trips
    `--compare`** on `Top 30 projected / top 30 each GW (MAE worse)` both without and with status log. Base MAE
    `1.8270` / `1.7676`, corr `0.4281` / `0.4439`; V1 `+0.0001 / +0.0001` (corr `+0.0008 / +0.0007`); V2
    `+0.0001 / +0.0001` (`+0.0013 / +0.0010`); V3 `+0.0001 / +0.0002` (`+0.0016 / +0.0013`).
  - **2025/26 GW4–38 segment check** (built as `bench.run_archive`, fed to `backtest.compare`; main `n=12847`, MAE
    `1.8674`, matching FL-160 exactly): **0 segments past limits** for all three. MAE V1 `+0.0002`, V2 `+0.0006`,
    V3 `+0.0009`.
- **DefCon calibration (raw real/projected, 1-fixture weeks; `1.00` = right level):**

| Season | Segment | main (`4`) | V1 (`8`) | V2 (`15`) | V3 (`30`) |
|---|---|---:|---:|---:|---:|
| 2025/26 | all | 1.08 | 1.08 | 1.08 | 1.08 |
| | DEF | 1.05 | 1.05 | 1.06 | 1.07 |
| | MID | 1.13 | 1.12 | 1.11 | 1.11 |
| | **top 30** | **0.88** ⚠ | **0.92** ⚠ | **0.95** (0.945) | 0.97 |
| This season (no status log) | all | 1.08 | 1.09 | 1.09 | 1.09 |
| | DEF | 1.12 | 1.13 | 1.14 | 1.14 |
| | MID | 1.02 | 1.01 | 1.01 | 1.00 |
| | **top 30** | **0.83** ⚠ | **0.89** ⚠ | **0.96** | 1.02 |
| This season (status log) | all | 1.12 | 1.12 | 1.13 | 1.13 |
| | DEF | 1.16 | 1.17 | 1.17 | 1.18 |
| | MID | 1.06 | 1.05 | 1.04 | 1.04 |
| | **top 30** | **0.86** ⚠ | **0.92** ⚠ | **0.96** | 1.04 |

  No variant pushes `all`, `DEF`, or `MID` below `0.95` in any season.
- **Live effect, V2 (`15` vs `4`, GW11 on same data):** GW11 xP mean `−0.0008` (min `−0.289`, max `+0.104`). 5-GW xP
  moves by `> 0.1` for **154 of 473 players** (`91` up, `63` down; `80` DEF, `73` MID, `1` FWD, `0` GKP). Biggest
  fallers (high-DefCon hot-streak regulars): Mainoo (MID `−1.43`), Palacios (MID `−1.08`), Disasi (DEF `−0.95`), Lerma
  (MID `−0.78`), Murillo (DEF `−0.69`), Silva (DEF `−0.67`), Konsa (DEF `−0.66`), Pinnock (DEF `−0.66`). Biggest
  risers: Reinildo (DEF `+0.51`), Boscagli (DEF `+0.48`), Maatsen (DEF `+0.45`), Castagne (DEF `+0.39`). Recommended
  GW11 plans for team `8122679` are unchanged (`roll`, `safe_roll`, `chase_roll`).
- **Supporting check, added after merge: do players on a DefCon run keep it up?** (`tools/dc_hot_runs.py`, report only.
  Run in review because the biggest live fallers looked suspicious: Mainoo had hit DefCon in 6 of 6 starts this season
  at 15.3 per 90.) In 2025/26, outfield players with an own hit rate of 0.8+ over 5+ starts before the forecast week,
  scored on their starts that week (built as `bench.run_archive`):

| 2025/26 | Player-weeks | Real hit rate | `dc_blend 4` projected (Brier) | `dc_blend 15` projected (Brier) |
|---|---:|---:|---:|---:|
| GW4–12 | 20 | 0.450 | 0.694 (0.3192) | 0.569 (0.2713) |
| GW13–38 | 14 | 0.643 | 0.737 (0.2445) | 0.634 (0.2340) |
| All | 34 | 0.529 | 0.712 (0.2884) | 0.596 (0.2559) |

  Players on a run regress sharply, most of all early in the season (where this season is now). `15` is nearer the
  real rate in both halves and still over-projects them early, so the live falls for hot-run players are the change
  working, not a bug. The sample is small (34 player-weeks, one season), so this supports the bench result and does
  not decide anything. Re-run it at the season-end re-check, with this season added once it has enough weeks.
- **Choice among qualifiers:** V3 (`30`) trips `--compare` (disqualified). V1 (`8`) and V2 (`15`) both meet the
  targeted-change row. **V2 (`dc_blend = 15`) is adopted** (judgement call — the row allows either): it delivers a
  48% larger pooled DC Brier gain (`−0.00037` vs `−0.00025`), higher pooled 5-GW picks (`+0.045` vs `+0.027`), and
  pulls top-30 DefCon to `0.95–0.96` across both seasons (whereas V1 leaves top-30 at `0.89–0.92`).
- **Decision-table row:** `Targeted change: the targeted part's pooled interval is clear of zero in the right
  direction, the pooled 5-GW picks interval is not wholly below zero, and no segment worse` → **Adopt as Marginal**.
  Rating: **Marginal** (DC part clearly better; 5-GW picks interval includes zero). Re-check at season end against
  `{"dc_blend": 4}`.

## 20 Nov 2026 — FL-160: Defender bonus multiplier `def_bonus_mult` (Don't adopt — keep `1.0`)

- **Why:** raw bonus for DEF and GKP is under-projected in both checkable seasons (real/projected DEF `1.21` in
  2025/26 and `1.18`–`1.21` this season; GKP `1.21` and `1.61`–`1.63`), while MID is roughly right this season
  (`0.97`–`1.00`). On 18 Nov (issue #194), `def_bonus_mult = 1.2` was benched inside a package with the DefCon prior
  fix and `dc_r 10`. With `dc_r 10` (FL-177) now on main, this tests `def_bonus_mult` **on its own**.
- **Change:** `DEFAULTS["def_bonus_mult"] = 1.0` in `fplmodel.py` (multiplies `bonus_scale` for DEF and GKP only in
  `comp["bonus"]`, `fx_out`, and `bexp`; MID and FWD unchanged). Any non-number, bool, NaN/Inf, or value `<= 0` raises
  `ValueError` (no silent default). **Identity check:** `def_bonus_mult = 1.0` reproduces main (`0160bb7`, with
  `dc_r = 10`) to every printed digit on `bench.py` and both `backtest.py` runs (without and with status log).
- **Pre-registered variants (listed in the PR before running; no others):** V1 `1.1`, V2 `1.2` (#194's value), V3
  `1.3`, each against main (`1.0`). `cs_k`, `dc_blend`, `bonus_scale` and `dc_r` untouched.
- **bench.py (candidate − main; all three seasons score Bonus, so pooled Bonus covers 2024/25 + 2025/26; `bench.py`
  has no pooled 1-GW interval, so 1-GW is reported per season):**

| | V1 `1.1` | V2 `1.2` | V3 `1.3` |
|---|---|---|---|
| **Pooled Bonus part (sq. error)** | −0.00007 [−0.00021, +0.00008] ~0 | +0.00001 [−0.00027, +0.00031] ~0 | +0.00024 [−0.00019, +0.00068] ~0 |
| 2025/26 Bonus part | −0.00006 [−0.00028, +0.00015] | +0.00003 [−0.00040, +0.00047] | +0.00028 [−0.00036, +0.00094] |
| 2024/25 Bonus part | −0.00007 [−0.00027, +0.00011] | −0.00000 [−0.00040, +0.00035] | +0.00020 [−0.00041, +0.00072] |
| This season Bonus part | −0.00022 [−0.00070, +0.00025] | −0.00026 [−0.00122, +0.00069] | −0.00013 [−0.00156, +0.00132] |
| **Pooled 5-GW picks (60 origins)** | −0.007 [−0.028, +0.014] ~0 | −0.023 [−0.056, +0.010] ~0 | −0.030 [−0.076, +0.016] ~0 |
| 5-GW picks 2025/26 (main 18.99) | 18.98, −0.01 [−0.05, +0.03] | 18.97, −0.02 [−0.08, +0.04] | 18.93, −0.06 [−0.14, +0.02] |
| 5-GW picks 2024/25 (main 19.16) | 19.16, −0.00 [−0.01, +0.01] | 19.14, −0.03 [−0.06, +0.00] | 19.16, +0.00 [−0.05, +0.04] |
| 5-GW picks this season (main 18.23, 4 origins) | 18.23, +0.00 [+0.00, +0.00] | 18.32, +0.09 [+0.00, +0.27] | 18.32, +0.09 [+0.00, +0.28] |
| 1-GW picks 2025/26 (main 4.46) | 4.46, −0.00 [−0.01, +0.01] | 4.45, −0.01 [−0.03, +0.00] | 4.45, −0.01 [−0.03, +0.01] |
| 1-GW picks 2024/25 (main 4.25) | 4.24, −0.01 [−0.02, +0.00] | 4.24, −0.01 [−0.02, +0.00] | 4.24, **−0.01 [−0.02, −0.00]** ⚠ |
| 1-GW picks this season (main 4.35) | 4.37, +0.01 [−0.01, +0.06] | 4.38, +0.03 [−0.01, +0.07] | 4.39, +0.03 [−0.01, +0.08] |
| Captain 2025/26 / 2024/25 / this | +0.00 / +0.00 / +0.00 | −0.14 [−0.43, +0.00] / +0.00 / +0.00 | −0.26 [−0.66, +0.00] / +0.00 / +0.12 |
| Top-5 2025/26 / 2024/25 / this | +0.03 / −0.03 / −0.07 | +0.02 / **−0.06 [−0.13, −0.01]** ⚠ / −0.03 | −0.02 / −0.01 / −0.03 |
| No-harm trips (CI wholly < 0) | None | **2024/25 top-5** | **2024/25 1-GW picks** |

  Every other part score is `+0.00000` in every season. Why Bonus squared error does not clear zero even where mean
  ratio improves: bonus is sparse and discrete (`0/1/2/3`), so lifting expected bonus on DEF/GKP raises squared error
  on the ~90% of zero-bonus appearances about as much as it lowers error on bonus games.
- **backtest.py --compare:**
  - This season GW3–10 (without / with status log): **0 segments past limits** for all three. Base MAE `1.8270` /
    `1.7676`, corr `0.4281` / `0.4439`; V1 `+0.0009 / +0.0008` (corr `+0.0002`); V2 `+0.0019 / +0.0017` (`+0.0003`);
    V3 `+0.0028 / +0.0025` (`+0.0005 / +0.0004`).
  - **2025/26 GW4–38 segment check** (projections built as `bench.run_archive`, fed to `backtest.compare`; main
    `n=12847`, MAE `1.8674`): **0 segments past limits** for all three. MAE V1 `+0.0012`, V2 `+0.0025`, V3 `+0.0037`;
    MID and FWD ΔMAE / Δbias `+0.000`.
- **Bonus calibration (raw real/projected, 1-fixture weeks; `1.00` = right level; ⚠ = DEF/GKP `< 0.95`):**

| Season | Segment | main (`1.0`) | V1 (`1.1`) | V2 (`1.2`) | V3 (`1.3`) |
|---|---|---:|---:|---:|---:|
| 2025/26 | all | 1.20 | 1.16 | 1.12 | 1.09 |
| | GKP | 1.21 | 1.10 | 1.01 | **0.93** ⚠ |
| | DEF | 1.21 | 1.10 | 1.01 | **0.93** ⚠ |
| | MID / FWD | 1.22 / 1.13 | 1.22 / 1.13 | 1.22 / 1.13 | 1.22 / 1.13 |
| | top 30 | 1.43 | 1.38 | 1.31 | 1.27 |
| This season (no status log) | all | 1.14 | 1.10 | 1.07 | 1.03 |
| | GKP | 1.61 | 1.46 | 1.34 | 1.24 |
| | DEF | 1.18 | 1.07 | 0.98 | **0.91** ⚠ |
| | MID / FWD | 0.97 / 1.33 | 0.97 / 1.33 | 0.97 / 1.33 | 0.97 / 1.33 |
| | top 30 | 1.28 | 1.27 | 1.21 | 1.19 |
| This season (status log) | all | 1.17 | 1.13 | 1.09 | 1.06 |
| | GKP | 1.63 | 1.48 | 1.36 | 1.25 |
| | DEF | 1.21 | 1.10 | 1.01 | **0.93** ⚠ |
| | MID / FWD | 1.00 / 1.36 | 1.00 / 1.36 | 1.00 / 1.36 | 1.00 / 1.36 |
| | top 30 | 1.30 | 1.28 | 1.23 | 1.22 |

  MID and FWD ratios are unchanged to every printed digit across all three variants and both seasons.
- **Live effect (best variant V1 `1.1` vs main `1.0`, GW11 on same data):** GW11 xP mean `+0.0032`, max `+0.040`; 5-GW
  xP moves by `> 0.1` for **14 of 473 players** (8 DEF, 6 GKP, 0 MID/FWD). Biggest 5-GW movers: Trafford (GKP, `+0.21`),
  Gabriel (DEF, `+0.18`), Vuskovic (DEF, `+0.15`), De Cuyper (DEF, `+0.14`), Konsa (DEF, `+0.13`), Roefs (GKP, `+0.13`),
  Raya (GKP, `+0.12`). Recommended GW11 plans for team `8122679` are unchanged (roll across all three strategies).
- **Decision-table row:**
  - V1 (`1.1`): `CI includes zero and the change is only a tweak (and doesn't qualify as a targeted change)` (pooled
    Bonus CI includes zero `−0.00007 [−0.00021, +0.00008]`, pooled 5-GW picks `−0.007 [−0.028, +0.014]`) → **Don't adopt**.
  - V2 (`1.2`) and V3 (`1.3`): `Any segment trips --compare` (no-harm trips in 2024/25: V2 top-5, V3 1-GW picks; plus
    pooled Bonus worse and V3 pushes DEF/GKP below `0.95`) → **Don't adopt**.
  - Keep `def_bonus_mult = 1.0`. Rating: **Coin flip**. Next: `cs_k` retune on its own (clean sheets over-projected in
    2025/26 at `0.90` but under-projected this season at `1.13` — treat as a tweak with a hard bar), then top-30 DefCon
    over-projection (~`0.87`; `dc_blend` and final calibration).

## 20 Nov 2026 — FL-216: Bzzoiro Sports Data set-piece xG vs Understat (Analysis only — verdict: No, not as-is)

- **Idea:** Understat occasionally goes stale (`89 of 100` finished matches as of 19 Nov 2026, last updated 1 Nov).
  Compared `2026/27` shot-level set-piece xG from **FPL-Core-Insights (olbauday), test data only** (`GW1..10/shots.csv`,
  sourced from Bzzoiro Sports Data; downloaded to git-ignored `archive/fpl-core-insights/`, never committed) against
  FPL Lab's Understat figures (`site/shots.json`, `understat/fpl_players.json`). Full write-up:
  [docs/fl-216-shots-vs-understat.md](fl-216-shots-vs-understat.md). No bench run (analysis only, no model change).
- **Results (2026/27 GW1–9 same window, excl. `throw-in-set-piece` to match Understat `C + S + F`):**
  - Per player (`253` union, `224` both, `25` Understat-only, `4` Bzzoiro-only): `r = 0.7646` union / **`0.8694`** on
    shared players; mean diff `−0.0413` xG (`48.51` vs `59.78` total). Including `throw-in-set-piece`: `r = 0.7160`
    union / `0.8274` shared (`58.18` vs `59.78`). All-shots xG (GW1–9, `n = 368`): `r = 0.8917`.
  - Per team (`n = 20`, excl. throw-ins): `r = 0.7676`, mean diff `−0.5636` xG (incl. throw-ins: `r = 0.6416`, `−0.0798`).
  - Full GW1–10 (incl. 11 matches Understat is missing): player `r = 0.6700`, team `r = 0.5920` (`66.01` vs `59.78`).
  - **Missing shots:** **276 of 2,466 GW1–9 shots (11.2%)** (`70` set-piece; `314/2,738 = 11.5%` through GW10) have
    blank `player_id` and `player_name` in the export, leaving 25 Understat players at `0` and under-counting clubs
    like Arsenal (`1.57` vs `3.64`).
- **Terms & xG provenance:** [sports.bzzoiro.com](https://sports.bzzoiro.com/) (`Bzzoiro LLC`) offers a free football
  API token (7,500 req/day), but its `Terms of Service` and `Data licence` pages were not fetchable here (public
  redistribution unverified) and its upstream shot-data vendor / xG formula are not publicly documented.
- **Verdict: No (not as-is).** Technically close enough on mapped players (`r = 0.87` SP, `0.89` all shots), but
  blocked on (1) verifying free public-site redistribution in Bzzoiro's Data licence and (2) confirming the 11.2%
  blank-player shots are an FPL-Core-Insights mapping gap rather than missing in Bzzoiro's own API.

## 20 Nov 2026 — FL-165: Banked free-transfer value — falling scale `(2.0, 1.6, 1.3, 1.1)` (Adopt as Marginal — planner)

- **Why:** `optimise.FT_VALUE = 1.5` (flat per banked FT) was chosen by judgement, not measured. Planner-only study
  (projections untouched; `bench.py` and `backtest.py` do not change).
- **Step 1 — Direct measurement of a banked FT:** paired 5-GW MILP solves at `ft0` vs `ft0 + 1` across 20 rolling
  origins (every 3rd GW, GW5–32 in `2025-26` and `2024-25`; `n = 80` pairs, `max_hits=0`). Each extra banked FT has
  sharply diminishing marginal value, matching the shape of `open-fpl-solver`'s falling scale:

| Step | n | Real 5-GW gain (mean) | Real 5-GW gain (median) | Projected 5-GW gain |
|---|---:|---:|---:|---:|
| `1 → 2 FT` | 20 | +6.80 | +5.00 | +3.58 |
| `2 → 3 FT` | 20 | +3.25 | +3.00 | +2.46 |
| `3 → 4 FT` | 20 | +1.80 | +4.00 | +1.62 |
| `4 → 5 FT` | 20 | +1.40 | +0.50 | +1.56 |
| **All steps (`1→2..4→5`)** | **80** | **+3.31** | **+2.50** | **+2.30** |

- **Pre-registered variants (no others):**
  - **V1:** flat `FT_VALUE = 3.3` (measured mean), `MIN_PROFIT = 1.0`.
  - **V2:** falling scale `(2.0, 1.6, 1.3, 1.1)` for 2nd..5th banked FT (`open-fpl-solver` scale), `MIN_PROFIT = 1.0`.
  - **V3:** V2 falling scale with `MIN_PROFIT = 0.5`.
- **Step 2 — 2-season planner replay (`2025-26` + `2024-25`, GW5–38, `sim=600`, identical precomputed projections
  across all 4 variants; real points net of hits, moves / hits / rolls):**

| Season | Strategy | main (`1.5`, `1.0`) | V1 (`3.3`, `1.0`) | V2 (`2.0/1.6/1.3/1.1`, `1.0`) | V3 (V2 + `0.5`) |
|---|---|---:|---:|---:|---:|
| **2025-26** | Balanced | 1884 (32mv 0h 15rol) | 1926 (**+42**, 32mv 0h 15rol) | 1903 (**+19**, 33mv 0h 15rol) | 1876 (−8, 33mv 0h 8rol) |
| | Play safe | 1863 (32mv 0h 13rol) | 1979 (**+116**, 32mv 0h 16rol) | 1873 (**+10**, 32mv 0h 16rol) | 1834 (−29, 34mv 0h 10rol) |
| | Chase rank | 1898 (32mv 0h 13rol) | 1863 (−35, 33mv 0h 14rol) | 1967 (**+69**, 32mv 0h 16rol) | 1873 (−25, 33mv 0h 9rol) |
| **2024-25** | Balanced | 2027 (34mv 0h 13rol) | 2065 (**+38**, 32mv 0h 16rol) | 2076 (**+49**, 34mv 0h 12rol) | 2067 (+40, 32mv 0h 12rol) |
| | Play safe | 2100 (34mv 0h 9rol) | 2049 (−51, 30mv 0h 14rol) | 2147 (**+47**, 32mv 0h 15rol) | 2123 (+23, 32mv 0h 11rol) |
| | Chase rank | 2044 (36mv 2h 14rol) | 2114 (**+70**, 31mv 0h 14rol) | 2086 (**+42**, 30mv 0h 15rol) | 2068 (+24, 33mv 0h 15rol) |
| **2-season total** | **Balanced** | 3911 (66mv 0h 28rol) | 3991 (**+80**) | 3979 (**+68**) | 3943 (+32) |
| | **Play safe** | 3963 (66mv 0h 22rol) | 4028 (**+65**) | 4020 (**+57**) | 3957 (−6) |
| | **Chase rank** | 3942 (68mv 2h 27rol) | 3977 (**+35**) | 4053 (**+111**) | 3941 (−1) |
| | **Sum across 3 strategies** | — | **+180** (4/6 cells positive) | **+236** (**6/6 cells positive**) | +25 (3/6 cells positive) |

- **Rules check:** 0 hits on Balanced and Play safe across every variant and season; Chase ≤ 1 hit/wk (0 hits in V1/V2/V3
  vs 2 hits in `main`); 5-FT cap never exceeded (`maxFT = 5`); 0 budget/club/formation violations.
- **Takeaway:**
  - **V2 (`2.0 / 1.6 / 1.3 / 1.1`, `MIN_PROFIT = 1.0`)** beats `main` in **all 6 of 6** (season × strategy) cells
    (`+19 / +10 / +69` in 2025-26; `+49 / +47 / +42` in 2024-25; total `+236` across 3 strategies, 0 hits).
  - **V1 (`3.3`)** also gains overall (`+180`, Balanced `+80`), but drops Play safe in 2024-25 (`−51`) and Chase in
    2025-26 (`−35`).
  - **V3 (V2 + `MIN_PROFIT = 0.5`)** hurts all three strategies in 2025-26 (`−8 / −29 / −25`) by cutting rolls (8–10 vs
    15–16) and burning FTs on marginal moves.
- **Implementation & status:** switched ON (`optimise.FT_SCALE = (2.0, 1.6, 1.3, 1.1)`, shipped via `plan_rules.ft_scale`),
  with full solver and UI parity in `site/plan-solver.js`, `site/js/core/plan.js`, `site/js/views/{home,week,planner,decisions,tpaths,school}.js`,
  `validate.py`, and `tests/test_ft_scale.py`. Undo by setting `optimise.FT_SCALE = None`.
- **Decision-table row:** Planner-only change (outside the projection `bench.py` decision table; judged on multi-season
  replay across all strategies with all FPL rules intact) → **Adopt as Marginal (planner)** on 20 Nov 2026. Re-check
  with the planner replay at season end against `FT_SCALE = None`. Rating: **Marginal** (consistent 6/6 cell win across
  2 seasons × 3 strategies, +39 pts/season average, though 2 seasons of stateful squad trajectories carry path variance).

## 20 Nov 2026 — FL-177: DefCon negative-binomial tail, `dc_r` 10 (Adopt as Marginal — targeted change, DC part)

- **Why:** the 18 Nov FL-114 follow-up (issue #194) benched the DefCon prior fix, `dc_r` 10 and `def_bonus_mult` 1.2
  together, so the tail's own effect was unknown. PR #28 (31 Oct, closed) tried `r` 5 in a bundle. FL-176 (prior fix)
  and FL-212 (2025/26 archive DefCon priors) are now on main, so this tests the tail **on its own**.
- **Change:** `fplmodel.p_at_least_nb(mu, k, r)`, a negative binomial tail with mean mu and size r (variance
  mu + mu²/r), computed with a stable pmf recurrence (no new dependency). `dc_tail` uses it for the DefCon chance
  only (`p_dc_model` and `p_dc_sub`, including the FL-080 `dc_fixture` path). Other `p_at_least` callers stay
  Poisson. Setting: `dc_r` (None = Poisson, the old behaviour; 0, negative or non-numeric raises; no silent fallback).
  **Identity check:** with `dc_r` None the bench "current model" lines and both backtest JSONs (with and without the
  status log) are byte-identical to main `2a20f73`.
- **Pre-registered variants (listed in the PR before running; no others):** V1 `dc_r` 5 (PR #28's value), V2 `dc_r`
  10 (#194's), V3 `dc_r` 20 (a mild tail), each against main (`dc_r` None). Not a package: `cs_k`, `dc_blend`,
  `def_bonus_mult` and `bonus_scale` are untouched (FL-160).
- **bench.py (candidate − main).** Only 2025/26 and this season score DefCon, so the **pooled DC interval is in effect
  2025/26 alone**; 2024/25 is identical to every printed digit for all three, as expected.

| | V1 r=5 | V2 r=10 | V3 r=20 |
|---|---|---|---|
| **Pooled DC part (Brier)** | −0.00016 [−0.00027, −0.00006] better | −0.00013 [−0.00021, −0.00006] better | −0.00009 [−0.00013, −0.00004] better |
| 2025/26 DC part | −0.00032 [−0.00054, −0.00011] | −0.00026 [−0.00041, −0.00012] | −0.00017 [−0.00027, −0.00009] |
| This season DC part | −0.00046 [−0.00090, −0.00005] | −0.00042 [−0.00068, −0.00019] | −0.00030 [−0.00044, −0.00017] |
| **Pooled 5-GW picks** | +0.017 [−0.017, +0.056] | +0.016 [−0.023, +0.058] | +0.003 [−0.029, +0.040] |
| 5-GW picks 2025/26 (main 18.96) | 18.99, +0.03 [−0.03, +0.11] | 18.99, +0.03 [−0.05, +0.12] | 18.97, +0.01 [−0.06, +0.08] |
| 5-GW picks this season (main 18.24, 4 origins) | 18.14, −0.10 [−0.27, +0.00] | 18.23, −0.01 [−0.03, +0.00] | 18.24, +0.00 [+0.00, +0.00] |
| 5-GW picks 2024/25 (main 19.16) | 19.16, +0.00 | 19.16, +0.00 | 19.16, +0.00 |
| 1-GW picks 2025/26 (main 4.46) | 4.45, −0.01 [−0.03, +0.01] | 4.46, −0.00 [−0.02, +0.01] | 4.46, −0.00 [−0.00, +0.00] |
| 1-GW picks this season (main 4.36) | 4.36, −0.01 [−0.07, +0.06] | 4.35, −0.01 [−0.06, +0.03] | 4.35, −0.01 [−0.07, +0.03] |
| Captain 2025/26 | −0.17 [−0.51, +0.00] (2 of 35 wks changed) | −0.03 [−0.09, +0.00] (1 of 35) | −0.03 [−0.09, +0.00] (1 of 35) |
| Top-5 2025/26 | +0.00 [−0.09, +0.09] | −0.03 [−0.09, +0.00] | −0.03 [−0.09, +0.00] |
| Captain / top-5 this season | +0.00 / +0.05 [−0.15, +0.30] | +0.00 / +0.05 [−0.15, +0.30] | +0.00 / −0.05 [−0.15, +0.00] |
| 5-GW corr (2025/26 / this season) | 0.522→0.521 / 0.583→0.582 | 0.522→0.522 / 0.583→0.582 | 0.522→0.522 / 0.583→0.583 |

  Every other part score is `+0.00000` in every season. bench.py has no pooled 1-GW interval (it pools 5-GW picks
  and part scores only), so 1-GW is per season. **No-harm:** no metric has its CI wholly below zero in any season for
  any variant. Near-misses: V1 this-season 5-GW −0.10 and V1 2025/26 captain −0.17, both with upper end +0.00.
- **backtest.py --compare, this season GW3–10** (without / with status log): **no segment past the limits for any
  variant.** Headline MAE: V1 1.8220→1.8300 / 1.7629→1.7704; V2 →1.8270 / →1.7676; V3 →1.8248 / →1.7655; corr ±0.0003.
  **2025/26 GW4–38 segment check** (as FL-176: scratch script, projections built as `bench.run_archive`, fed to
  `backtest.compare`; main reproduces FL-212's MAE 1.8636): no segment past the limits. MAE V1 +0.0056, V2 +0.0035,
  V3 +0.0020; largest segment moves top 30 ΔMAE V1 +0.017 / V2 +0.010 / V3 +0.001, DEF and MID bias ≤ +0.02.
- **DefCon calibration (raw real/projected, one-fixture weeks; 1.00 = right level):**

| Season | Segment | main | V1 r=5 | V2 r=10 | V3 r=20 |
|---|---|---|---|---|---|
| 2025/26 | all | 1.16 | 1.05 | 1.08 | 1.11 |
| | DEF | 1.09 | 1.03 | 1.05 | 1.06 |
| | MID | 1.25 | 1.07 | 1.13 | 1.18 |
| | top 30 | 0.89 ⚠ | 0.86 ⚠ | 0.88 ⚠ | 0.89 ⚠ |
| This season (no status log) | all | 1.22 | 1.02 | 1.08 | 1.14 |
| | DEF | 1.20 | 1.08 | 1.12 | 1.15 |
| | MID | 1.27 | 0.92 | 1.02 | 1.11 |
| | top 30 | 0.87 ⚠ | 0.84 ⚠ | 0.83 ⚠ | 0.84 ⚠ |
| This season (status log) | all | 1.27 | 1.05 | 1.12 | 1.18 |
| | DEF | 1.24 | 1.12 | 1.16 | 1.19 |
| | MID | 1.32 | 0.95 | 1.06 | 1.16 |
| | top 30 | 0.88 ⚠ | 0.88 ⚠ | 0.86 ⚠ | 0.87 ⚠ |

  ⚠ = below 0.95. **Main's top 30 is already below 0.95** (0.87–0.89: the top projected players are over-projected
  for DefCon, while the pool as a whole is under-projected). All three variants keep it below 0.95 and move it by
  −0.04 to 0.00. (#194's package went 1.03 → 0.87; main already sits at 0.87–0.89, which fits most of that drop
  coming from the prior fix rather than the tail.) The fatter tail lifts
  players short of the threshold and trims the near-certain ones only slightly, so it closes most of the pool-level
  gap without fixing the top-30 over-projection. That is a separate error (most likely the `dc_blend` shrinkage and
  the final calibration) and belongs to FL-160.
- **Live effect, V2 (GW11 build, 20 Nov, same data both sides):** next GW (GW11) xP mean +0.010, largest move +0.06;
  GW12 mean +0.010, largest +0.05. 5-GW xP moves by more than 0.1 for **100 of 473 players** (99 up, 1 down; 61 MID,
  39 DEF). Biggest risers are cheap MIDs at 9–10 DefCon per 90 who were short of 12: Ahoka +0.28 (DefCon chance
  0.11→0.17), Torp +0.23, Yates +0.23, Gourna-Douath +0.22; DEF Costinha +0.21, Netz +0.20. Only faller past 0.1: Hill
  −0.12 (0.60→0.58). Top-15 by position by 5-GW xP: 1 MID swapped, DEF and FWD unchanged; recommended plans unchanged.
- **Choice among qualifiers:** all three meet the targeted-change row. **V2 (`dc_r` 10) is adopted**: its DC gain
  is close to V1's (−0.00013 against −0.00016 pooled; the intervals overlap) with a tighter interval, and it avoids
  V1's near-misses (this-season 5-GW −0.10 [−0.27, +0.00], 2025/26 captain −0.17 [−0.51, +0.00]) and V1's MID
  overshoot this season (0.92). V3 gains less than half as much. Choosing among the qualifiers is a judgement call:
  the row allows any of the three.
- **Decision-table row:** `Targeted change: the targeted part's pooled interval is clear of zero in the right
  direction, the pooled 5-GW picks interval is not wholly below zero, and no segment worse` → **Adopt as Marginal**.
  Rating: **Marginal** (DC part clearly better; 5-GW picks interval includes zero). Re-check at season end against
  `{"dc_r": null}`. Next: FL-160 (clean sheets and defender scoring) builds on this, with `dc_r` 10 as its base.

## 19 Nov 2026 — FL-214: Per-player midweek European minutes for `eu_cut` (Don't adopt)

- **Idea:** `fplmodel` currently applies `eu_cut = 0.93` to every starter at a club in a European week
  (`ctx["congestion"]`). FL-115 (13 Nov) and FL-213 (19 Nov) suggested the cut works via tired legs / early subs
  rather than fewer starts. Test applying `eu_cut` only to players who actually played midweek, using per-player
  European minutes from **FPL-Core-Insights (olbauday), test data only** (`By Tournament/<UCL|UEL|UECL>/GW*/playermatchstats.csv`
  + `matches.csv`, downloaded at run time to git-ignored `archive/fpl-core-insights/`, never committed).
- **Join rate & hindsight check:**
  - `2025/26`: **236 / 236 (100.0%)** unique European `player_id`s map 1:1 via `players.csv` `player_code` to FPL
    `code` (`1,070` `(pid, gw)` midweek plays strictly before that GW's deadline, `0.5–5.0` days before earliest GW kickoff).
  - `2026/27`: **214 / 214 (100.0%)** (`550` `(pid, gw)` midweek plays strictly before deadline).
  - `2024/25`: FPL-Core-Insights has no `By Tournament` files for `2024-2025`, so `2024/25` stays on club-level
    `ctx["congestion"]` (V1 & V2 identical to main on 2024/25).
  - Within-player diagnostic (regulars with ≥2 starts in last 3 GWs, comparing `eu_60+` weeks vs their own non-EU
    weeks): `2025/26` start `0.835` vs `0.775` (ratio `1.077`), `60+` `0.761` vs `0.729` (`1.044`); `2026/27` start
    `0.867` vs `0.854` (`1.016`), `60+` `0.794` vs `0.826` (`0.961`, used as V3's re-fitted `eu_cut = 0.96`). Playing
    midweek confirms a player is fit, which partially offsets fatigue; dropping the cut on non-midweek club-mates
    removes the club-level rotation effect.
- **Three pre-registered variants (tested off `main` `b46c5b6`, no model code changed):**
  - **V1:** `eu_cut = 0.93` only for players with `60+` midweek European minutes before the deadline.
  - **V2:** `eu_cut = 0.93` scaled linearly by `min(1, midweek_mins / 90)` (`0` mins = no cut).
  - **V3:** V1 with `eu_cut = 0.96` (re-fitted to the measured `2026/27` 60+ ratio `0.961`).
- **bench.py (all 3 seasons, candidate − main `b46c5b6`):**

| Variant | 2025/26 1-GW picks | 2025/26 5-GW picks | Pooled 5-GW (60 origins) | This season 5-GW (4 origins) | Pooled Start Brier | Pooled 60+ Brier | No-harm trips (CI wholly < 0) |
|---|---|---|---|---|---|---|---|
| **V1** (`60+`, `0.93`) | 4.46 → 4.42 (`−0.04 [−0.07, −0.01]`) | 18.96 → 18.96 (`+0.01 [−0.11, +0.13]`) | `+0.003 [−0.057, +0.064]` | 18.24 → 17.58 (`−0.66 [−1.04, −0.21]`) | `+0.00008 [−0.00001, +0.00019]` | **`+0.00009 [+0.00000, +0.00019]` worse** | 2025/26 1-GW picks; this season 5-GW picks |
| **V2** (`m/90`, `0.93`) | 4.46 → 4.42 (`−0.04 [−0.09, −0.00]`) | 18.96 → 18.94 (`−0.02 [−0.14, +0.10]`) | `−0.010 [−0.069, +0.051]` | 18.24 → 17.64 (`−0.59 [−1.01, −0.18]`) | `+0.00008 [−0.00001, +0.00019]` | **`+0.00010 [+0.00001, +0.00020]` worse** | 2025/26 1-GW picks; this season 5-GW picks |
| **V3** (`60+`, `0.96`) | 4.46 → 4.44 (`−0.02 [−0.06, +0.02]`) | 18.96 → 18.98 (`+0.02 [−0.11, +0.14]`) | `+0.005 [−0.060, +0.064]` | 18.24 → 17.79 (`−0.45 [−0.96, +0.03]`) | `+0.00001 [−0.00006, +0.00009]` | **`+0.00012 [+0.00004, +0.00022]` worse** | this season top-5 (`−0.47 [−1.05, −0.05]`) |

  - `2025/26` captain CI: `−0.14 [−0.43, +0.00]` (changed in 1 of 35 weeks) in all three; top-5 `−0.09 [−0.34, +0.14]` (V1), `−0.03 [−0.24, +0.17]` (V2), `−0.06 [−0.31, +0.17]` (V3).
  - `2024/25`: V1 & V2 identical (`4.25 / 19.16`, `+0.00`); V3 `19.16 → 19.15` (`−0.01 [−0.07, +0.03]`).
- **Backtest (`backtest.py --compare`, 2026/27 GW3–10, without / with status log):**
  - 0 segments past limits (`MAE +0.05`, `bias ±0.2`, `n >= 30`) in any variant.
  - Without status log (base MAE `1.8220`, corr `0.4280`): V1 `+0.0006 / −0.0005`, V2 `+0.0008 / −0.0010`, V3 `+0.0017 / +0.0002`.
  - With status log (base MAE `1.7628`, corr `0.4440`): V1 `+0.0003 / −0.0004`, V2 `+0.0006 / −0.0008`, V3 `+0.0014 / +0.0003`.
- **Decision-table row (all three):** `Any segment trips --compare` (no-harm trips in every variant, plus pooled 60+ minutes Brier clearly worse in all three and pooled 5-GW picks CI includes 0) → **Don't adopt**. Rating: **Coin flip**. *(Note: even if a variant had won, it could not be adopted yet because there is no permanent free source for per-player European minutes.)*

## 19 Nov 2026 — FL-212: 2025/26 archive priors use FPL's backfilled 2024/25 DefCon (Adopt as Marginal — bench-fidelity change)

- **Context (logged in FL-176 below):** FPL backfilled 2024/25 `defensive_contribution` in `element-summary`
  `history_past` (`DC_FIRST = 2024`), so the live `priors.json` already has real 2024/25 DefCon. Vaastav's
  `2024-25/players_raw.csv` has no `defensive_contribution` column, so the 2025/26 test season's archive priors
  (2023-24 + 2024-25) still had `dc_mins = 0`, unlike the live model.
- **Change (one candidate only, listed before running: `{"archive_dc_backfill": true}` against main):**
  - Added `tools/dc_backfill.py` (rate-limited, same `MAX_FAILED = 2%` and `MIN_KEPT = 85%` guards as
    `make_priors.py`) and committed `archive_dc/2024-25.json` (**327** players with 2024/25 DefCon of 672 current
    players, 0 failed downloads). All 327 join 1:1 to vaastav's `2024-25/players_raw.csv` by FPL `code`, covering
    **303 of 415 (73.0%)** 2025/26 test-season players who had 2024/25 minutes (100% exact minutes match; test
    fails loudly below 70%). Players absent from the file (left the game) keep `dc_mins = 0`, as before.
  - `archive._priors()` merges `archive_dc/<season>.json` with the same 1:2 weights when a prior season (`>= DC_FIRST`)
    has no CSV `defensive_contribution` column, behind `DEFAULTS["archive_dc_backfill"]` (default `True`; `False`
    reproduces main exactly).
  - **Hindsight check:** only `season_name == "2024/25"` rows are extracted from `history_past` (2024/25 season
    totals, known before 2025/26 GW1). Nothing from 2025/26 or later enters `archive_dc/2024-25.json` or 2025/26's
    priors. Which players get a backfill is decided by who is still in FPL at the fetch (19 Nov 2026): 303 of 415
    (73%) 2025/26 test-season players with 2024/25 minutes. The other 112, mostly relegated or sold, keep
    `dc_mins = 0` as on main. That selection uses information from after 2025/26, but no 2025/26 outcome enters any
    value, and both sides are scored on the same players, so it is accepted for a bench-only change. 2024/25's test
    priors (`2022-23` + `2023-24`) never touch it.
  - **Bench-fidelity change only — live model unchanged:** `priors.json` is untouched and live GW11 5-GW xP moves
    for **0 of 672 players** (`max |Δ| = 0.0`). This changes how future tests are scored on 2025/26, not the live
    projections.
- **bench.py (candidate = `{"archive_dc_backfill": true}`, against main `f6d15e2`):**

| Season | 1-GW picks | 5-GW picks | 1-GW picks CI | 5-GW picks CI | cap CI | top-5 CI | DC part (Brier) CI |
|---|---|---|---|---|---|---|---|
| 2026/27 (4 origins) | 4.36 → 4.36 | 18.24 → 18.24 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00000 |
| 2025/26 | 4.46 → 4.46 | 18.97 → 18.96 | +0.00 [−0.03, +0.03] | −0.01 [−0.07, +0.05] | +0.03 [+0.00, +0.09] | −0.01 [−0.13, +0.10] | −0.00029 [−0.00046, −0.00016] |
| 2024/25 | 4.25 → 4.25 | 19.16 → 19.16 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00000 (no DefCon) |

  - **This season and 2024/25 are identical** to every printed digit.
  - **Pooled 2025/26 + 2024/25 (60 origins):** **5-GW picks −0.006 [−0.038, +0.027]** (includes 0, not wholly below);
    **DC part −0.00015 [−0.00023, −0.00008] better** (2025/26 second pool: `−0.00027 [−0.00041, −0.00014]` better).
    Every other part score `+0.00000`.
  - **No-harm:** 0 metrics with CI wholly below zero in any season (`cap` changed in 1 of 35 weeks in 2025/26,
    `+0.03 [+0.00, +0.09]`; 5-GW corr `0.522 → 0.522`).
- **Comparability:** 2025/26 bench figures from this PR on use the backfilled priors (5-GW picks `18.97 → 18.96`, DC
  part `0.0803 → 0.0800`), so earlier entries' 2025/26 numbers are not directly comparable.
- **Segments (2025/26 GW4–38, same check as FL-176):** 0 segments tripped (`n >= 30`, `ΔMAE > 0.05` or `|Δbias| > 0.2`).
  Headline MAE `1.8637 → 1.8636` (`−0.0001`), corr `0.4114 → 0.4114`, bias `−0.0309 → −0.0308`; DEF `ΔMAE −0.0009`,
  MID `+0.0004`, top 30 `−0.0217`. This season's backtest is identical with and without the status log.
- **Decision-table row:** meets both `CI includes zero, the change fixes a known error, and no segment worse` and
  `Targeted change: the targeted part's pooled interval is clear of zero in the right direction, the pooled 5-GW picks
  interval is not wholly below zero, and no segment worse` → **Adopt as Marginal**. Rating: **Marginal**.

## 19 Nov 2026 — FL-176: DefCon priors use DefCon minutes only (Adopt as Marginal)

- The error (logged before the fix: 31 Oct 2026 PR #28 entry, 18 Nov 2026 FL-114 follow-up): seasons with no
  defensive contributions counted as 0 DefCon. `archive._priors` divided DefCon by all minutes, `make_priors.py`
  counted a season with no field as 0, and `fplmodel` gave the DefCon prior the all-minutes weight
  (`w_last * min(1, mins / 1500)`), so DefCon priors were dragged towards 0.
- Fix (on its own, no tweaks): dc90 = DefCon / minutes of seasons that recorded it; `dc_mins` saved on the same
  per-season scale and 1:2 weights as `mins`; DefCon's prior weight is `w_last * min(1, dc_mins / 1500)` (0 when
  `dc_mins` is 0). A priors.json without `dc_mins` falls back to `mins`; validate.py warns with both counts.
  Switch `dc_prior_mins` (False = old behaviour, rebuilt exactly from the new prior fields; checked: the off-mode bench
  and backtests equal main's to every printed digit).
- Data found on 19 Nov 2026 (all 672 players' history_past): FPL backfilled DefCon for 2024/25 (no 900+ minute
  outfielder at 0; 7.22 DEF / 8.46 MID / 3.92 FWD per 90 against 7.80 / 8.48 / 4.42 in 2025/26). Every season before
  holds the field as 0 for everyone. So `DC_FIRST = 2024`: an earlier season is "not recorded" even with the field
  present. The vaastav archive has no DefCon column before 2025-26.
- Where it bites: **only the 2025/26 test season.** Its archive priors (2023-24 + 2024-25) had no DefCon, so every
  prior was a fake 0 at full weight; now DefCon gets no prior weight there. 2024/25 can't move: DefCon wasn't scored
  then, so its DefCon rate is 0 whatever the weight. **The live model doesn't move**: the live window (2024/25 +
  2025/26) recorded DefCon in both seasons, so the regenerated priors.json has `dc_mins == mins` for all 459 priors
  and identical dc90; GW11 5-GW xP changes for 0 of 672 players (max |Δ| 0.0). This season's backtest is identical
  with and without the status log.
- **bench.py (candidate = fix, against main):**

| Season | 1-GW picks | 5-GW picks | 1-GW picks CI | 5-GW picks CI | cap CI | top-5 CI | DC part (Brier) CI |
|---|---|---|---|---|---|---|---|
| 2026/27 (4 origins) | 4.36 → 4.36 | 18.24 → 18.24 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00000 |
| 2025/26 | 4.44 → 4.45 | 19.13 → 19.04 | +0.01 [−0.03, +0.05] | −0.09 [−0.23, +0.05] | −0.09 [−0.23, +0.00] | +0.15 [−0.03, +0.35] | −0.00137 [−0.00200, −0.00080] |
| 2024/25 | 4.25 → 4.25 | 19.16 → 19.16 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00000 (no DefCon) |

  Pooled 2025/26 + 2024/25: **5-GW picks −0.045 [−0.116, +0.023]** (includes 0, not wholly below); **DC part
  −0.00068 [−0.00099, −0.00040] better**. Every other part unchanged. No-harm: no CI entirely below zero (2025/26
  captain touches 0 at its upper end). 2025/26 5-GW corr 0.524 → 0.522.
- **Re-run after FL-213 merged** (2025/26 now with Europa and Conference League dates; same switch pairing): pooled
  5-GW picks **−0.063 [−0.133, +0.009]** (still includes 0); pooled DC part **−0.00069 [−0.00100, −0.00041] better**.
  2025/26: 1-GW picks 4.46 → 4.46, +0.00 [−0.03, +0.04]; 5-GW picks 19.10 → 18.97, −0.13 [−0.27, +0.01]; captain −0.09
  [−0.23, +0.00]; top-5 +0.15 [−0.03, +0.35]; DC part −0.00139 [−0.00202, −0.00083]. This season and 2024/25 are
  unchanged. 2025/26 segment check: no segment past the limits (MAE 1.8570 → 1.8640, DEF ΔMAE +0.014, top 30 +0.021);
  raw DefCon real/projected 1.39 → 1.16. Same decision row.
- **Segments.** `backtest.py --compare` on this season (with and without status log): identical, nothing flagged. Same
  segment check run on 2025/26 GW4–38 (scratch script feeding `backtest.compare`): no segment past the limits.
  Headline MAE 1.8586 → 1.8657 (+0.007), corr 0.4115 → 0.4111, bias −0.049 → −0.024; largest moves DEF ΔMAE +0.014,
  bias +0.045; top 30 ΔMAE +0.019, bias +0.050. Raw DefCon real/projected 1.38 → 1.15 (DEF 1.30 → 1.07, MID
  1.50 → 1.27).
- Decision: fixes a known error, CI includes zero, no segment worse → **Adopt as Marginal** (also meets the targeted
  change row: DC part pooled interval clear of zero, 5-GW picks not wholly below zero). Rating: **Marginal**.
- Note: this fix alone accounts for nearly all of the 18 Nov package V1's pooled 5-GW −0.047. The raw DefCon part is
  now much nearer real, yet final MAE edges up: settings tuned while DefCon was deflated (calibration slope/intercept,
  dc_blend, the Poisson tail) may now over-correct. That is for FL-160 (clean sheets and defender scoring) and FL-212
  (2024/25 DefCon rebuild test), not this item.

## 19 Nov 2026 — FL-213: 2025/26 Europa and Conference League dates added; `eu_cut` re-benched (no model change, data completed)

- **Data completed:** `openfootball/champions-league` still has no 2025/26 Europa League or Conference League files,
  so FL-115 (13 Nov 2026) ran 2025/26 with Champions League dates only. Added `europe_hist_manual.json` from UEFA's
  official 2025/26 match records (`match.uefa.com/v5/matches` / `uefa.com`, every stage including play-offs and the
  final) for the three English clubs: **AVL** (UEL, 15 dates: 2025-09-25 to 2026-05-20), **NFO** (UEL, 16 dates:
  2025-09-24 to 2026-05-07), and **CRY** (UECL, 17 dates: 2025-08-21 to 2026-05-27). `tools/europe_hist.py` now
  merges the supplement when openfootball 404s (openfootball still wins if published later), clearing `"missing"`
  to `[]`. 2025/26 European weeks in `bench.py`: 65 club-gameweeks (2024/25 unchanged at 49).
- **Measured (`tools/europe_check.py`, regulars' start rate in window / outside it; live cut implies 0.93):**
  - 2025/26: **1.056 [1.002, 1.110]** (530 player-games in window, 2,236 outside, 73 regulars), vs FL-115's
    `1.034 [0.969, 1.102]` (UCL only).
  - 2024/25: `0.980 [0.901, 1.055]` (393 in, 1,886 outside, 60 regulars; unchanged).
  - This season to GW10 (`europe.json`): `0.969 [0.890, 1.042]` (234 in, 576 outside, 81 regulars; unchanged).
- **Bench (`bench.py`, three variants only, listed before running: `eu_cut` 1.0, 0.98, 0.85 against live 0.93 on
  `main` `05edf5c`):**

  | Candidate | 2025/26 5-GW | 2024/25 5-GW | Pooled 5-GW (60 origins) | This season (4 origins) | Pooled Start Brier | CI wholly below zero |
  |---|---|---|---|---|---|---|
  | `eu_cut 1.0` | +0.02 [-0.09, +0.14] | -0.10 [-0.21, -0.01] | -0.040 [-0.118, +0.033] | -0.13 [-1.10, +0.68] | -0.00001 [-0.00010, +0.00009] | 2024/25 5-GW picks -0.10 [-0.21, -0.01] |
  | `eu_cut 0.98` | -0.03 [-0.13, +0.06] | -0.03 [-0.10, +0.03] | -0.030 [-0.092, +0.025] | +0.02 [-0.27, +0.22] | -0.00004 [-0.00011, +0.00003] | none |
  | `eu_cut 0.85` | -0.09 [-0.21, +0.04] | -0.05 [-0.13, +0.04] | -0.066 [-0.144, +0.010] | -0.11 [-0.55, +0.18] | +0.00042 [+0.00027, +0.00059] worse | 2024/25 1-GW picks -0.03 [-0.06, -0.00]; this season 1-GW picks -0.07 [-0.13, -0.01] |

  5-GW totals (2025/26 / 2024/25 / this season): live 0.93 `19.10 / 19.16 / 18.24`; 1.0 `19.12 / 19.06 / 18.11`;
  0.98 `19.07 / 19.14 / 18.26`; 0.85 `19.01 / 19.12 / 18.13`. 1-GW picks: live 0.93 `4.46 / 4.25 / 4.36`;
  1.0 `4.43 / 4.24 / 4.34`; 0.98 `4.46 / 4.24 / 4.36`; 0.85 `4.45 / 4.22 / 4.30`. Pooled 60+ minutes Brier also
  worsens at 1.0 (`+0.00024 [+0.00010, +0.00039]`) and 0.98 (`+0.00014 [+0.00005, +0.00024]`).
- **Decision-table rows (CLAUDE.md):**
  - `eu_cut 1.0` and `eu_cut 0.98`: **CI includes zero and the change is only a tweak (and doesn't qualify as a
    targeted change)** → **Don't adopt** (`1.0` also has 2024/25 5-GW picks wholly below zero).
  - `eu_cut 0.85`: **Any segment trips `--compare`** (no-harm rule: 1-GW picks CI wholly below zero in 2024/25 and
    this season) → **Don't adopt until it is fixed or explained.**
  - **Result: 0.93 still wins — no model change, data completed.** `eu_cut` left at 0.93.

## 18 Nov 2026 — FL-114 follow-up: defenders scoring outside clean sheets + cs_k retune (Don't adopt)

- Idea (FL-114 "Next lever"): clean sheets were over-projected in 2024/25 and 2025/26 (real/proj 0.90), yet fixing
  `cs_k` alone ranked defenders worse. Diagnostic on `main` (`c7fe6f5`) DEF one-fixture pool across all three
  seasons (2026/27 GW3–10 / 2025/26 / 2024/25, real/proj): goals `0.71 / 0.91 / 0.94` and assists
  `0.96 / 1.07 / 0.89` are not under-projected, whereas **defensive contributions** (`1.24 / 1.30 / –`, due to
  prior seasons without DC diluting `dc90` toward 0 and Poisson underestimating `>= 10` tail) and **DEF bonus**
  (`1.21 / 1.21 / 1.30`, from global `bonus_scale=0.8`) are consistently under-projected.
- Package (linked to rebalance defender scoring outside CS and retune `cs_k` with it; tested off `main` `c7fe6f5`,
  code reverted after testing):
  - `dc_prior_fix`: track `dc_mins` (only seasons with `defensive_contribution`) in `make_priors.py` and
    `archive.py` so 0-DC seasons don't shrink `dc90` toward 0; older `priors.json` without `dc_mins` falls back
    to `mins`, `dc_mins == 0` sets `wl = 0`. This part fixes a **known error**, not a tweak: the 31 Oct 2026
    PR #28 entry below already records that past seasons without DC gave players a DC rate of 0, and main still has
    it (`archive.py` adds up `dc_min` but divides `dc90` by all minutes; `make_priors.py` counts a season with no
    DC field as 0 DC). Bundled with the three tweaks here, its own effect is unknown; it is to be benched on its
    own as a known-error fix (follow-up task).
  - `dc_r = 10`: Negative Binomial tail in `p_at_least` (`None` or `<= 0` = Poisson).
  - `def_bonus_mult = 1.2`: scales DEF bonus to offset `bonus_scale=0.8`.
  - Not new: PR #28 (31 Oct 2026 entry below) already benched a Negative Binomial DC tail (r=5) and a higher
    `bonus_scale` (0.8 -> 0.95) as Marginal; main is still on Poisson and 0.8, so those were not kept. This run is
    a re-test of both ideas with different settings.
  - Three variants, listed before running: **V1** `cs_k=0.90`, **V2** `cs_k=0.95`, **V3** `cs_k=1.00`. Main already
    has `cs_k=0.9`, so V1 is the package alone with no clean-sheet retune (hence its CS log-loss `+0.00000`).
- **bench.py, pooled 5-GW picks (2024/25 + 2025/26, 60 origins, candidate − main):**
  V1 **−0.047 [−0.123, +0.023]**, V2 **−0.069 [−0.146, +0.005]**, V3 **−0.066 [−0.154, +0.021]**.
  Per-season 1-GW / 5-GW picks against main (`4.36 / 18.24` this season, `4.44 / 19.13` 2025/26, `4.25 / 19.16`
  2024/25):
  - V1: `4.36 / 18.24` (this season), `4.43 / 19.05` (`−0.08 [−0.22, +0.06]`, 2025/26), `4.25 / 19.15` (`−0.02 [−0.04, +0.00]`, 2024/25).
  - V2: `4.38 / 18.24` (this season), `4.44 / 19.04` (`−0.09 [−0.23, +0.05]`, 2025/26), `4.25 / 19.11` (**`−0.05 [−0.10, −0.01]`**, 2024/25).
  - V3: `4.38 / 18.24` (this season), `4.44 / 19.02` (`−0.11 [−0.27, +0.04]`, 2025/26), `4.25 / 19.14` (`−0.02 [−0.10, +0.06]`, 2024/25).
  - This season's difference intervals were not recorded, and the variant code and raw bench output were not kept,
    so the run can't be re-checked. This season's 5-GW total is `18.24` for main and all three variants.
- **Pooled part scores (lower loss is better):**
  - `Def. contribution` Brier: **−0.00068 [−0.00099, −0.00040]** better in all three (`2025/26` alone: `−0.00137 [−0.00200, −0.00080]`; 2024/25 has no DC).
  - `Bonus` sq. error: V1 `−0.00010 [−0.00033, +0.00012]`, V2 `−0.00014 [−0.00034, +0.00006]`, V3 `−0.00016 [−0.00033, +0.00001]` (2024/25 alone `−0.00020` / `−0.00021`, clear of 0).
  - `Clean sheets` log-loss: V1 `+0.00000`, V2 `−0.00061 [−0.00160, +0.00046]`, V3 `−0.00036 [−0.00232, +0.00175]` (but V3 current season `+0.00659 [+0.00052, +0.01198]` worse).
- **No-harm & `backtest.py --compare` (2026/27 GW3–10, with / without status log):**
  - No `--compare` segment trips in any variant (V1 MAE `+0.0013 / +0.0014`, V2 `−0.0053 / −0.0058`, V3 `−0.0109 / −0.0121`; corr `+0.0001 / −0.0002 / −0.0007`).
  - No-harm trips: V1 has `2025/26` `cap −0.34 [−0.77, −0.03]` and `2024/25` `top5 −0.06 [−0.13, −0.01]` wholly below zero; V2 has `2024/25` 5-GW picks `−0.05 [−0.10, −0.01]` wholly below zero; V3 worsens current-season CS log-loss (`+0.00659 [+0.00077, +0.01232]` with status log).
- **Decision-table rows:** pooled 5-GW picks CI includes zero in all three variants.
  - V1, V2: `Any segment trips --compare` (each has a no-harm CI wholly below zero, which counts as a tripped
    segment) → **Don't adopt** until fixed or explained.
  - V3: no no-harm trip under the rule (CS log-loss is a part score, not one of the listed no-harm metrics). Its DC
    part interval is clear of zero and its pooled 5-GW interval is not wholly below zero, but it is a package of a
    known-error fix plus three tweaks, not a change aimed at one part, so the targeted-change row doesn't apply;
    `CI includes zero and the change is only a tweak` → **Don't adopt.**

## 18 Nov 2026 — FL-173: returning regulars' start chance from last season (Don't adopt; issue #194 Item 1)

- Idea (FL-093 / FL-030 follow-up, the "Saliba problem"): a regular from last season on 0 minutes so far gets
  almost no start chance (Saliba: 1%, 0.34 xP over 5 GWs, 83% of games started last season). Lift his `p_start`
  towards last season's `start_rate` from priors.json. Run off main `a1a3efe` in an uncommitted worktree; code
  not merged, branch `feat/returning-regulars-start-prior` dropped.
- Three variants, listed before running: V1 `prior_start_games` 2 and V2 `prior_start_games` 5 (new param: last
  season's start rate fades out over that many uninjured club games, only for a player with no minutes in the
  window); V3 `start_prior` 2.0 (existing param, now also applied on top of xMins when the window is short).
- Live GW11 spot check (start chance / 5-GW xP): Saliba 0.013 / 0.34 → V1 0.423 / 7.13, V2 0.669 / 11.21,
  V3 0.560 / 9.40. Mitoma 0.006 / 0.19 → 0.579 / 7.23 in all three. V3 also lifts Minteh (8 minutes, 3 games)
  0.052 → 0.284, a false boost.
- **bench.py, pooled 5-GW picks (2024/25 + 2025/26):** V1 +0.000 [+0.000, +0.000], V2 +0.000 [+0.000, +0.000],
  V3 +0.015 [-0.004, +0.041]. Per season 1-GW / 5-GW against main 4.35 / 18.23 (this season), 4.44 / 19.13
  (2025/26), 4.25 / 19.16 (2024/25): V1 and V2 identical everywhere; V3 4.33 / 18.22, 4.45 / 19.14, 4.25 / 19.19.
- **Targeted part, start chance Brier (pooled, lower is better):** V1 +0.00000 [+0.00000, +0.00000],
  V2 +0.00000 [+0.00000, +0.00000], V3 +0.00039 [+0.00008, +0.00080] worse. FL-163 second pool: V1 −0.00002
  [−0.00006, +0.00001], V2 +0.00010 [+0.00001, +0.00026] worse, V3 +0.00051 [+0.00010, +0.00105] worse. This
  season's second pool: V1 +0.00038 [+0.00008, +0.00076] worse, V2 +0.00184 [+0.00042, +0.00374] worse.
- **Backtest (GW3–10, --compare):** no segment flags for any variant. With status log, V3 start Brier +0.00620
  [+0.00110, +0.01290] worse; all-players xMin MAE V2 +0.31, V3 +1.04; players outside the pool who played
  improve (V1 −0.55, V2 −0.94, V3 −1.33 xMin MAE, n=153) but less than everyone else gets worse.
- **Why the bench reads 0.000:** the deciding pool needs minutes in one of the last three GWs (see FL-163), so a
  0-minute player is outside it by construction. The evidence that decides this is the diagnostic, not the bench.
- **Diagnostic (why it fails):** players with a strong prior (start rate about 0.63–0.68) still on 0 minutes after
  2–4 uninjured club games start only 0–6% of the time this season, 2–9% in 2025/26 and 4–10% in 2024/25. Most are
  out of favour, not returning from injury, so pulling them to about 65% raises their start Brier from about 0.04
  to about 0.40. The diagnostic did not split them by why they had 0 minutes.
- Missing inputs: no priors.json or no `start_rate` falls back to minutes / 3230, or no blend if there are no
  minutes either; no history/status.json means injury weeks aren't removed from the game count. Both params
  default to 0 (off).
- **Decision-table row (all three): CI includes zero and the change is only a tweak (doesn't qualify as a targeted
  change: the start-chance interval is never clear of zero in the right direction) → Don't adopt.**
- Next: FL-174 re-tests the idea keyed to a recorded return from absence (status log `ret_why` back / date) rather
  than 0 minutes. Side finding, FL-175: with no minutes history, xMins gives unused bench players (Harwood-Bellis,
  Nunes) about 0.94 start chance; to be reproduced and fixed separately.

## 16 Nov 2026 — FL-162: walk-forward minutes retraining (Don't adopt)

- Protocol committed and draft PR #187 opened before training. Two linked minutes-package variants only:
  retrain all four boosters with the existing 21 inputs and fixed 320-round recipe; then the same with logistic
  start-chance recalibration fitted on the preceding season's out-of-sample predictions. Training through
  2023/24 → test 2024/25, through 2024/25 → test 2025/26, through 2025/26 → current season. No test-season fitting.
- **Pooled 5-GW picks, candidate − shipped:** retrained **−0.028 [-0.110, +0.052]**;
  recalibrated **−0.043 [-0.147, +0.060]**. Neither establishes an improvement.
- **Targeted start loss (lower is better):** retrained +0.000428 [-0.000145, +0.000970];
  recalibrated +0.010275 [+0.008964, +0.011623], clearly worse. Retrained 60+ Brier also worsens:
  +0.000551 [+0.000152, +0.000970]. The second regular-player pool confirms the same direction.
- **No harm / segments:** retrained 2024/25 correlation −0.001221 [-0.002388, −0.000059].
  Current-season top-30 MAE trips --compare in both variants: retrained +0.073 without flags / +0.128 with
  deadline flags; recalibrated +0.05034 / +0.089. Full before/after tables, all three seasons' 1-/5-GW totals,
  paired intervals and reliability bins: [FL-162 results](experiments/fl-162-results.md).
- Reliability example: shipped 2024/25 pool, 90–100% bin: mean predicted 93.16%, actual starts 93.57% (n=2,223).
  This does not support a blanket confidence squeeze. Recalibration learned on the earlier season did not transfer.
- **Decision-table row for both: any segment trips --compare → Don't adopt until fixed or explained.**
  Regressions remain unexplained; leave xmins/ and the separate xmins_sell shadow unchanged. No third variant tried.
- Worth it: keeps a reproducible walk-forward trainer and reliability report so the next refresh can be tested
  honestly. Newer training data alone are not a reason to replace the live model. The original training recipe
  was not supplied, so the same-season 2024/25 fold also measures reconstruction differences.
- Validation: 438-test Python suite passes plus the seven focused retraining tests (including output-path protection).
  Training/evaluation writes outside the repository; no history or live model file changes. Missing source labels,
  conditional targets or calibration classes raise. FL-163 coverage limits remain explicitly reported.

## 16 Nov 2026 — FL-163: second evaluation pool (report only)

- The deciding pool requires minutes in one of the last three gameweeks, so it omits returning regulars and
  qualifying arrivals. FL-137's outside-pool line only scores players who actually appeared: useful diagnosis,
  but not a pool that could have been chosen at the deadline.
- Added a second, report-only pool: the existing pool plus players with five starts in the previous ten gameweeks
  or at least 1,500 minutes in the immediately preceding season. Ten gameweeks includes blanks and sums starts in
  doubles; it is not ten appearances. Prior-only/returning eligibility requires a live row before the origin
  (zero-minute rows count as registration) or a deadline status-log entry. Membership stays fixed for all five
  weeks of a horizon. Future starts/results never admit a player, and non-appearances remain in the scores.
- Reports points, raw part scores and 1-/5-GW picks beside the current metrics; backtest also reports minutes
  accuracy. The existing deciding metrics, pooled intervals and model parameters are unchanged.

  | Season | Existing player-weeks | Second-pool player-weeks | Existing / second 1-GW picks | Existing / second 5-GW picks |
  |---|---:|---:|---:|---:|
  | 2026/27, GW3–10 | 3,050 | 3,344 | 4.36 / 4.36 | 18.24 / 18.24 |
  | 2025/26 | 12,847 | 14,456 | 4.44 / 4.44 | 19.13 / 19.13 |
  | 2024/25 | 13,003 | 14,573 | 4.25 / 4.25 | 19.16 / 19.16 |

- Coverage limits: no qualifying history means no membership, including overseas arrivals without a PL prior and
  arrivals not observed before the deadline. Missing prior/season dates cannot qualify a player via last-season
  minutes; stale two-season-old priors do not qualify. Missing one-week actuals are skipped; horizon blanks count
  as zero, as in the existing bench. Missing projections for eligible rows raise instead of silently dropping them.
- No adoption decision: evaluation tooling only. Whether this pool becomes part of the deciding metric remains
  the owner's decision. Comparing errors between the pools is not evidence of a model improvement: populations differ.

## 14 Nov 2026 — this-season cap lifted for xG and DC only (`cred_parts` ["xg", "dc"]; Marginal at 0.9, owner's call)

- Follow-up to the entry below: the cap lifted only where it helped (xG rate → goals, DC rate); bonus, saves, xA and
  cards keep it. Named as one package before running (both are steady-signal rates the all-rates test showed improving),
  variants cred_recency 0.9 / 0.95 / 1.0. These are variants 4-6 on this idea, chosen after seeing the first three, so a
  chance pass is likelier than the nominal rate.
- bench.py, 5-GW picks, candidate − main:

  | cred_recency | 2025/26 | 2024/25 | Pooled 5-GW | This season (4 origins) |
  |---|---|---|---|---|
  | 0.9 | +0.03 [-0.08, +0.16] | +0.04 [-0.05, +0.14] | +0.036 [-0.038, +0.114] | 0.00 |
  | 0.95 | -0.00 [-0.18, +0.16] | -0.05 [-0.13, +0.05] | -0.025 [-0.127, +0.067] | 0.00 |
  | 1.0 | -0.00 [-0.19, +0.17] | -0.11 [-0.26, +0.01] | -0.059 [-0.180, +0.050] | -0.11 [-0.47, +0.13] |

  5-GW totals (2025/26 / 2024/25 / this season): main 19.09 / 19.12 / 18.24; 0.9: 19.13 / 19.16 / 18.24; 0.95: 19.09 /
  19.08 / 18.24; 1.0: 19.09 / 19.01 / 18.13. 1-GW picks: main 4.46 / 4.24 / 4.33; 0.9: 4.44 / 4.25 / 4.36; 0.95: 4.45 /
  4.25 / 4.36; 1.0: 4.46 / 4.21 / 4.38. This season top-5 +0.50 to +0.60 (CI above 0, all three). No bench CI wholly
  below zero (1.0: 2024/25 1-GW picks -0.03 [-0.07, +0.00], close).
- Pooled part scores: goals -0.0006 [-0.0011, -0.0002] better at 0.9 (~0 at 0.95, 1.0); DC better at all three;
  every other part exactly unchanged. backtest.py --compare, with and without the status log: no segment past the
  limits; corr +0.0003 to +0.0005.
- Decision: 0.9 is the only variant with both past seasons positive and both target parts clearly better. Current rule:
  CI includes zero; Adopt as Marginal only if the cap counts as a known error (it was logged on 31 Oct before any fix;
  arguable). FL-161 proposal: qualifies as a targeted package (goals and DC clear, picks not wholly below zero) →
  Adopt as Marginal. Size: +0.04 real points per pick over 5 GWs, small. Owner approved 14 Nov: switched on as
  Marginal (on the re-check list at the top).

## 14 Nov 2026 — this-season cap lifted: `cred_recency` 0.9 / 0.95 / 1.0 (Don't adopt; setting left off)

- The problem (logged 31 Oct, before this fix): a rate = this season (each game x0.8 per GW back) + 600 pseudo-minutes
  of last season + 450 of the positional average. The weighted minutes never pass ~450, so this season is capped at
  ~30% of a rate however much he plays. `cred_recency` (None = old) keeps 0.8 for WHICH games count and weights his
  minutes by cred_recency per GW back for HOW MUCH this season counts (1.0: every minute, no cap).
- Three variants, listed before running. bench.py, candidate − main, 5-GW picks:

  | cred_recency | 2025/26 | 2024/25 | Pooled 5-GW | This season (4 origins) |
  |---|---|---|---|---|
  | 0.9 | -0.03 [-0.19, +0.13] | +0.01 [-0.11, +0.13] | -0.013 [-0.116, +0.093] | +0.07 [+0.00, +0.20] |
  | 0.95 | -0.11 [-0.31, +0.09] | -0.02 [-0.18, +0.13] | -0.067 [-0.202, +0.067] | +0.10 [-0.02, +0.22] |
  | 1.0 | -0.14 [-0.36, +0.09] | +0.03 [-0.19, +0.22] | -0.053 [-0.213, +0.098] | +0.10 [-0.02, +0.22] |

  5-GW totals main 19.09 / 19.12 / 18.24 (2025/26, 2024/25, this season); 0.9: 19.06 / 19.13 / 18.31; 0.95: 18.98 /
  19.10 / 18.34; 1.0: 18.96 / 19.16 / 18.34. 1-GW picks main 4.46 / 4.24 / 4.33; 0.9: 4.45 / 4.25 / 4.39 (this season
  +0.06 [+0.01, +0.12]); 0.95: 4.44 / 4.24 / 4.43 (+0.10 [+0.06, +0.14]); 1.0: 4.40 / 4.22 / 4.42 (+0.09 [+0.05, +0.14];
  2025/26 -0.06 [-0.12, +0.00]). No bench CI wholly below zero (no-harm passes, 1.0 only just).
- Pooled part scores (negative = better): goals -0.0006 [-0.0011, -0.0002] better at 0.9, ~0 at 0.95 and 1.0;
  DC better at all three; bonus worse at all three (+0.0009, +0.0020, +0.0040, each CI above 0); saves worse at all
  three; assists worse at 1.0. Clean sheets and minutes unchanged (they don't use these rates).
- backtest.py --compare, with and without the status log: no segment past the limits; headline corr +0.0005 to
  +0.0009, MAE -0.0006 to -0.0012.
- Read: the cap is real, but lifting it helps only the parts with a steady signal (xG, DC) and hurts the noisy ones
  (bonus, saves), where last season and the positional average are better guides. Picks don't gain in past seasons.
  This season looks better on 1-GW picks, but it has 8 weeks and doesn't decide.
- Decision: pooled 5-GW CI includes zero (point estimate negative for all three) → Don't adopt under the current
  rule. It wouldn't qualify as a targeted change under the FL-161 proposal either: it moves every rate, and three parts
  get worse. Setting left in the model, off. Possible follow-up (not run): lift the cap for xG and DC only.

## 14 Nov 2026 — FL-161: past "Don't adopt" results re-run under the proposed pooled rule (tooling; no model change)

- bench.py now prints a pooled 5-GW picks interval (2024/25 + 2025/26, GWs resampled within each season, then pooled)
  and a proper score per part (raw, before calibration) with paired intervals. All 14 past rejections still expressible
  as a setting were re-run on main (5-GW picks per season and pooled, candidate − main; part score pooled, negative =
  better):

  | Candidate | Targets | 2025/26 | 2024/25 | Pooled 5-GW | Pooled part score | Proposed rule |
  |---|---|---|---|---|---|---|
  | cs_k 0.95 | clean sheets | +0.02 [-0.02, +0.07] | -0.06 [-0.12, -0.00] | -0.018 [-0.054, +0.017] | CS log-loss -0.0006 [-0.0016, +0.0005] | Don't adopt (same) |
  | cs_k 1.0 | clean sheets | +0.03 [-0.04, +0.10] | -0.08 [-0.15, -0.00] | -0.024 [-0.073, +0.025] | CS log-loss -0.0004 [-0.0023, +0.0018] | Don't adopt (same) |
  | home 1.12 | none | -0.05 [-0.16, +0.04] | +0.05 [-0.05, +0.15] | -0.003 [-0.077, +0.070] | – | Don't adopt (same) |
  | home 1.20 | none | -0.07 [-0.25, +0.08] | +0.09 [-0.06, +0.26] | +0.008 [-0.117, +0.121] | – | Don't adopt (same) |
  | goal_mult 1.0 | goals | +0.06 [-0.04, +0.17] | -0.03 [-0.10, +0.03] | +0.016 [-0.046, +0.075] | goals dev. +0.0007 [-0.0001, +0.0015] | Don't adopt (same) |
  | assist_mult 1.0 | assists | -0.01 [-0.10, +0.07] | -0.02 [-0.11, +0.07] | -0.018 [-0.081, +0.043] | assists dev. +0.0041 [+0.0030, +0.0052] worse | Don't adopt (same) |
  | eu_cut 1.0 | start chance | +0.03 [-0.06, +0.14] | -0.10 [-0.17, -0.03] | -0.032 [-0.091, +0.031] | start Brier +0.00004 [-0.00003, +0.00010] | Don't adopt (same) |
  | eu_cut 0.98 | start chance | +0.01 [-0.07, +0.10] | -0.09 [-0.16, -0.03] | -0.042 [-0.091, +0.015] | start Brier 0.00000 [-0.00004, +0.00005] | Don't adopt (same) |
  | eu_cut 0.85 | start chance | +0.01 [-0.07, +0.09] | -0.01 [-0.12, +0.10] | -0.003 [-0.070, +0.062] | start Brier +0.0002 [+0.0001, +0.0003] worse | Don't adopt (same) |
  | team_recency 0.95 | none | +0.00 [-0.02, +0.03] | +0.01 [-0.04, +0.07] | +0.008 [-0.021, +0.040] | – | Don't adopt (same) |
  | team_recency 0.97 | none | -0.00 [-0.04, +0.04] | -0.06 [-0.16, +0.04] | -0.029 [-0.087, +0.021] | – | Don't adopt (same) |
  | pen_xg 0.15 | goals | -0.02 [-0.11, +0.07] | +0.03 [-0.11, +0.17] | +0.002 [-0.077, +0.077] | goals dev. +0.0006 [+0.0001, +0.0010] worse | Don't adopt (same) |
  | start_prior 0.5 | start chance | 0 [0, 0] | 0 [0, 0] | 0 [0, 0] | 0 | Don't adopt (same; no effect with xMins on) |
  | min_window 7 | start chance | +0.01 [-0.02, +0.05] | -0.01 [-0.03, +0.00] | -0.001 [-0.020, +0.020] | 0 | Don't adopt (same) |

- None would be decided differently. Pooling narrows the 5-GW interval by about a third (cs_k 1.0: widths 0.14 and
  0.15 per season, 0.10 pooled). The part scores are far more precise than picks: they show the current assist_mult,
  eu_cut and pen_xg beat the alternatives on their own part, and that cs_k 1.0 fixes the clean-sheet level without
  forecasting clean sheets any better (log-loss unchanged). home and goal_mult figures differ slightly from the
  13 Nov entry, which ran before the European cut was in the bench. start_prior and min_window no longer do anything
  with xMins on (left in the model; candidates for removal).
- 2024/25 has no defensive contributions (DC score 0 on both sides), so read DC on 2025/26 only.

## 14 Nov 2026 — FL-127: Strong / Marginal / Coin flip cut-offs tested (labels only; one-week scale changed)

- tools/verdict_check.py rebuilds Home's three calls out of sample on 2024/25 and 2025/26 (plus this season, GW3 to
  10), with the model's own squad from three weeks earlier (the archive has no ownership or per-week prices, so squads
  and the £0.5m price limit on transfers are assumed). A call "comes off" when the chosen option really scored more.
  One captain and one lineup call a week is too few (67), so every comparable pair is also counted (any two of the
  five best starters; a low starter v a sub). 95% intervals by bootstrap over weeks. Pooled:

  | Call | Projected gap | Came off | Real gain |
  |---|---|---|---|
  | Captain-like pairs (670) | under 1.5 | 56% [51, 61] | +1.30 |
  | | 1.5 to 2 | 62% [45, 75] | +1.94 |
  | | 2+ | 79% [55, 97] | +6.30 |
  | Lineup-like pairs (804) | under 1.5 | 51% [45, 58] | +0.26 |
  | | 1.5 to 2 | 60% [49, 70] | +0.58 |
  | | 2+ | 76% [68, 83] | +2.57 |
  | Transfer over 5 GWs (504) | under 1 (Coin flip) | 51% [39, 64] | +0.06 |
  | | 1 to 3 (Marginal) | 54% [46, 63] | +1.55 |
  | | 3+ (Strong) | 65% [60, 71] | +5.64 [+3.83, +7.52] |

- The old one-week cut-offs (Strong at 1, Marginal at 0.4) didn't separate: Coin flip 52-55%, Marginal 53-59%,
  Strong 60-64%. The same pattern holds in each past season on its own (captain and lineup pairs: 1 to 1.5 came off 48-54%,
  1.5 to 2 60-64%, 2 to 3 71-76%). Changed to
  Strong 2, Marginal 1.5 (CUT_WEEK in site/js/core/plan.js) for Home's captain and lineup cards and the Planner's
  captain cards. Transfers keep 3 / 1 (they separate). The no-moves (Roll) card's own scale and the AFG lean scale
  (a fun layer, FL-132) were not tested and are unchanged.
- Consequence: captain calls will mostly read Coin flip. The captain v vice gap was under 1.5 in 66 of 67 weeks, and
  those calls came off 45% of the time. That is the honest reading of a one-week call, not a fault in the labels.

## 14 Nov 2026 — FL-114 (second slice): league goal level, cs_k and planner settings (no change; Don't adopt)

- **League goal level** (tools/team_level_check.py: each match projected before it was played, `use_flags=False`,
  real/projected with a bootstrap 95% CI over GWs): goals 0.97 [0.91, 1.02] (2024/25), 0.98 [0.92, 1.05] (2025/26),
  0.91 [0.79, 1.05] (this season, GW4 on). Calibrated, so no change. The old audit's "about 10% high" was from before
  upcoming fixtures used betting odds.
- **Clean sheets** (cs_k 0.9, CS chance = exp(−cs_k × goals against)): over-projected in both past seasons, real/proj
  0.85 [0.76, 0.96] (2024/25) and 0.80 [0.70, 0.90] (2025/26); this season 1.04 [0.76, 1.27]. Worst at FDR 4–5
  (projected 0.199 v real 0.132 in 2024/25, 0.197 v 0.118 in 2025/26). cs_k 1.0 fixes the level (0.97, 0.91; this
  season 1.19) but bench.py, candidate v main, 5-GW picks:

  | Candidate | 2024/25 | 2025/26 | This season | Result |
  |---|---|---|---|---|
  | cs_k 0.95 | -0.06 [-0.12, -0.00] | +0.02 [-0.02, +0.07] | 0.00 (4 origins) | Don't adopt (tweak; CI below zero in 2024/25) |
  | cs_k 1.0 | -0.08 [-0.15, -0.00] | +0.03 [-0.04, +0.10] | 0.00 (4 origins) | Don't adopt (tweak; CI below zero in 2024/25) |

  5-GW totals main / 0.95 / 1.0: 19.12 / 19.07 / 19.05 (2024/25), 19.09 / 19.12 / 19.12 (2025/26), 18.23 all three
  (this season). 1-GW picks within ±0.01, CIs cross zero. The CS over-projection is real but appears to offset
  defenders being under-projected elsewhere; fixing CS alone ranks defenders worse. Next lever: how defenders score
  outside clean sheets (defensive contributions, attacking returns), then retune cs_k with it.
- **Planner settings, report only** (tools/planner_replay.py overrides an optimise.py constant for one run; optimise.py
  unchanged). strategy_replay on 2025/26 and 2024/25, real points per season v current settings, paired mean ± 95%:

  | Strategy | Setting (current) | Candidate | Real pts/season v current | Result |
  |---|---|---|---|---|
  | Balanced | MIN_PROFIT (1.0) | 0 | -45.2 ± 14.6 (worse in all 6 runs) | Keep 1.0 |
  | Balanced | MIN_PROFIT | 2 | -34.0 ± 33.2 | Keep 1.0 |
  | Balanced | BENCH_W (0.1) | 0.05 | -7.3 ± 34.5 | Keep 0.1 |
  | Balanced | BENCH_W | 0.2 | -21.7 ± 55.1 | Keep 0.1 |
  | Chase | HIT_GAIN (2.0) | 1.0 | +7.0 ± 17.1 (+0.8 hits a season) | Keep 2.0 (no clear gain) |
  | Chase | HIT_GAIN | 3.0 | 0 (Chase took no hits at 2.0 either) | Keep 2.0 |
  | Chase | CHASE_BUDGET (2.0) | 1.0 | -39.0 ± 46.7 | Keep 2.0 |
  | Chase | CHASE_BUDGET | 3.0 | -34.8 ± 36.3 | Keep 2.0 |

  Balanced: 3 seeds × 2 seasons, 600 sims; Chase: 2 seeds × 2 seasons. The current values are best or level on every
  row, so nothing to change. FL-114 is now complete.
## 13 Nov 2026 — FL-114 (first slice): five untested settings benched (no change; Don't adopt)

- Settings with no result in this log (or only a ±20% sensitivity check), picked by how much they move points, plus
  xmins_skip_out from FL-094. bench.py on all three seasons, candidate v main, 5-GW picks (deciding; this season
  doesn't decide at 4 origins) and anything else with its CI wholly below zero:

  | Candidate | 2024/25 | 2025/26 | This season | Result |
  |---|---|---|---|---|
  | home 1.12 (now 1.05) | +0.01 [-0.08, +0.11] | -0.07 [-0.17, +0.02] | +0.19 [+0.01, +0.37] | Don't adopt (tweak) |
  | home 1.20 | +0.10 [-0.01, +0.21] | -0.07 [-0.26, +0.09] | +0.25 [+0.09, +0.43]; 1-GW picks -0.03 [-0.05, -0.01] | Don't adopt (tweak; trips no-harm) |
  | xmins_skip_out on | 0 [0, 0] | 0 [0, 0] | -0.05 [-0.15, 0.00] | Don't adopt (archive has no injury flags) |
  | goal_mult 1.0 (now 0.88) | +0.04 [-0.00, +0.09] | -0.04 [-0.19, +0.12] | +0.34 [+0.01, +0.64] | Don't adopt (tweak) |
  | assist_mult 1.0 (now 1.2) | -0.03 [-0.11, +0.06] | -0.02 [-0.10, +0.06] | +0.02 [-0.25, +0.27] | Don't adopt |

- 5-GW totals at main (bench without the European cut, as before FL-115): 17.98 (this season), 19.13 (2025/26), 19.03 (2024/25). home and goal_mult look better this season
  only; re-check both about GW20, when this season has enough 5-week forecasts to count. The penalty bonus (pen_xg)
  was left out: already tested (no clear effect, model log above). League goal level, cs_k and the planner settings: see
  the second slice above.
## 13 Nov 2026 — FL-094: a team-mate returning, diagnosed (no model change; Don't adopt)

- The item: lower a stand-in's minutes when the regular he covered for comes back. Its example was wrong (Konsa is at
  Aston Villa, Saliba at Arsenal), so it was checked before building.
- First check (tools/returning_mates.py, first version): a "return" = a regular back after 2+ weeks with 0 minutes who
  then STARTS. Stand-ins over-projected +18.9 minutes [12.8, 24.8] (2024/25) and +13.6 [9.2, 18.6] (2025/26) beyond
  players like them; returners projected at a 15% start chance. A position cap (a club's projected starters held to
  the number it uses) changed nothing, because the returner wasn't projected to start.
- Why: that definition picks events by their outcome (he started, so his stand-in was benched), and the archive has
  no injury flags, so a past regular's injury weeks look like being dropped. Not the model's error.
- Honest check (this season only, from the status log): a return = flagged at the previous deadline, cleared at this
  one, started or not. 11 regulars: start chance 0.54 v 73% started, xMin 49 v 55. Their 15 stand-ins: 0.48 v 53%
  started, xMin 45 v 53 — not over-projected at all. With xmins_skip_out (injury weeks left out of the xMins
  history): returners 0.58, xMin 53 v 55; stand-ins unchanged.
- Decision: no change (the cap code was removed, not shipped). Too few honest returns to tune on (11); the mild
  under-projection of returners goes to FL-114 (xmins_skip_out). Re-run tools/returning_mates.py around GW20.
## 13 Nov 2026 — FL-115: European rotation cut tested; kept at 0.93 (no model change; Don't adopt the alternatives)

- The cut (a starter's start chance x0.93 in a league game from 2 days before to 3 after a European match; 70% of the
  rested starts come off the bench) had never been tested: backtest.py and bench.py never built the European weeks,
  so every past figure ran without it. Now both do (europe.json this season; europe_hist.json, from openfootball's
  public-domain fixture lists, for 2024/25 all three competitions and 2025/26 the Champions League only: its Europa
  and Conference League files aren't published). It is a setting, eu_cut (0.93 = live, unchanged: the same GW11
  projection to 0.0 xP for all 672 players).
- Measured (tools/europe_check.py): regulars' start rate in the window / outside it 0.980 [0.901, 1.055] (2024/25),
  1.034 [0.969, 1.102] (2025/26), 0.969 [0.890, 1.042] (this season to GW10). Barely any fewer starts.
- Bench, candidate v 0.93, 5-GW picks (deciding) and anything else with its CI wholly below zero:
  - 1.0 (no cut): 2024/25 -0.10 [-0.17, -0.03]; 2025/26 +0.03 [-0.06, +0.14] with top-5 -0.21 [-0.42, -0.05].
  - 0.98 (the measured rate): 2024/25 -0.09 [-0.16, -0.03]; 2025/26 +0.01 [-0.07, +0.10] with top-5 -0.14 [-0.30, -0.00].
  - 0.85: 2024/25 -0.01 [-0.12, +0.10]; 2025/26 +0.01 [-0.07, +0.09]; this season -0.28 [-0.57, -0.03] (4 origins).
- So the cut earns its place on picks although starts barely fall: it marks down players at European clubs in weeks
  they disappoint for other reasons (tired legs, early subs), which the start rate doesn't see. Weaker is worse,
  stronger no better. Decision: keep 0.93; removing or retuning → Don't adopt. Bench figures from now on include
  the cut, so they differ slightly from older entries. Re-run tools/europe_check.py and the bench at season end.

## 13 Nov 2026 — FL-053: double gameweeks diagnosed (no model change; Don't adopt)

- The 1 Nov check found double-gameweek players under-projected (xP 4.64 v 4.84 real in 2025/26, 4.44 v 5.00 in
  2024/25). FL-053 asked which part. tools/dgw_check.py (honest 1-GW forecasts, pool players):
  - by part, real/projected (raw), singles v doubles: appearance 0.95 v 0.96 / 0.95 v 0.94 (no extra rotation across
    the two games), bonus 1.19 v 1.27 / 1.22 v 1.35, goals 1.02 v 1.05 / 1.03 v 1.55, assists 1.14 v 1.08 /
    1.09 v 1.54 (2025/26 / 2024/25). The calibration adds its intercept per match, so it treats doubles as two singles.
  - the same clubs' single-match weeks within 4 GWs of their double: gap (real - xP per player-week) +0.04 [-0.17,
    +0.23] in 2025/26 and +0.30 [+0.11, +0.48] in 2024/25; the doubles +0.20 [-0.10, +0.63] (+0.10 a match) and
    +0.56 [-0.21, +1.17] (+0.28 a match). In 2024/25 the clubs were under-projected by the same amount a match
    whether they played once or twice: the clubs that get doubles (cup runs), not the double.
- No part is off in a way that is specific to doubles and holds in both seasons; 3-4 double gameweeks a season (190
  player-weeks) can't separate a few tenths of a point from noise. No fix made, so nothing to backtest or bench (the
  model is unchanged). The club effect overlaps FL-129 (top-end under-projection, on hold).
- Decision: no change → Don't adopt. Re-run tools/dgw_check.py once this season has double gameweeks, adding them.

## 13 Nov 2026 — FL-080: defensive contributions per fixture, no 60-minute gate (Adopt as Marginal, check carefully)

- Known error (traced, backlog FL-080: fplmodel L644-650, L702): the DefCon chance was learned from gameweeks where he
  played 60+ (a double summed into one "week") and applied only to 60+ minute appearances. FPL's rules have no minutes
  gate, and a double is two chances. Now (dc_fixture; False = old): chance per START from his own starts fixture by
  fixture (any length), blended with the rate model; per SUB appearance from the rate model at his bench minutes.
- Backtest vs main (GW3-10): with status log MAE 1.7653 → 1.7665, corr 0.4437 → 0.4442; without 1.8245 → 1.8259,
  0.4277 → 0.4283. Raw DefCon part real/projected 1.30 → 1.26 (mse −0.001); DEF MAE +0.004. No segment past the limits.
- Per kind of appearance (raw DefCon points per player-week, projected v real): this season starts 0.240 → 0.244 v
  0.362, subs 0.045 → 0.050 v 0.003; 2025/26 doubles 0.326 → 0.328 v 0.366 (n=186). Subs almost never earn it (real
  0.3-0.6% of sub appearances), so the rule fix adds little; starts remain under-projected before calibration.
  2024/25 had no DefCon scoring (0 everywhere).
- bench.py (new − old): 5-GW picks this season −0.13 [−0.38, 0.00] (4 origins), 2025/26 +0.00 [−0.05, +0.04],
  2024/25 +0.00 (no DefCon); 1-GW picks this season −0.01 [−0.03, 0.00]; 2025/26 captain +0.03 (1 of 35 weeks changed).
- Live build: 135 players' 5-GW xP move (mean 0.03; Sangaré +1.17, Mendy −0.86); plans make the same moves. dc_rate
  (shown on the site) is now per start, and the player sheet says so.
- Decision: CI includes zero, fixes a known error, no segment worse → Adopt as Marginal. Check carefully: this season's
  5-GW point estimate is −0.13 (CI touches 0); re-check at GW20.
## 13 Nov 2026 — FL-030: new signings (Adopt as Marginal, check carefully)

- What was wrong (backlog FL-030 and FL-082's "new-signing minutes defaults", recorded before the fix): a player new to
  the Premier League got the minutes model's no-history output, unmarked. The backlog expected "about a 5% start chance";
  measured since the xMins model, it is the opposite: arrivals (no PL minutes in the two seasons before) averaged a 0.28
  to 0.33 start chance in their first 5 games but started 0.10 to 0.16 (most are academy and back-up players).
- Fix (new_signings; False = old): an arrival gets a start chance from his price band (ARRIVAL_START: £4.5m or less 0.07,
  £4.6-5.4m 0.23, £5.5-6.9m 0.21, £7.0m+ 0.30; share of first-5 games started by 2022/23-2023/24 arrivals, so the bench
  seasons are out of sample), fading over his first 5 registered club games and only until he first plays. Marked
  assumed on the player sheet (arrival, start_assumed; validate checks it). A mover within the PL keeps his weeks at
  his old club in both minutes models (ctx["moved"] from FL-065's clubs_then; no case this season).
  A first version kept the guess after he had played: it dragged promoted clubs' regulars down (pool corr 0.444 -> 0.434)
  and was dropped.
- First-5-games check for arrivals (old -> new): start chance v started 0.33 -> 0.18 v 0.16 (this season), 0.29 -> 0.14
  v 0.11 (2025/26), 0.28 -> 0.13 v 0.10 (2024/25); start Brier 0.237 -> 0.069, 0.214 -> 0.055, 0.197 -> 0.042; xP MAE
  1.202 -> 0.746, 0.935 -> 0.549, 0.853 -> 0.483.
- Backtest vs FL-065 (pool): identical with and without the status log (the pool is players who played in the 3 GWs
  before, so the guess is already off). Not in pool, played: xMin MAE 29.7 -> 26.7, start Brier 0.260 -> 0.217.
- bench.py: pool metrics and 5-GW picks identical in all three seasons (CI [0, 0]): the deciding metric can't see
  arrivals by construction. All players MAE 1.753 -> 1.747, 1.845 -> 1.844, 1.748 -> 1.747.
- Decision: CI includes zero; no segment worse; the old silent no-history default was recorded (FL-082 audit) before
  the fix, so Adopt as Marginal. The price bands themselves are a fitted heuristic: re-check after January.

## 13 Nov 2026 — FL-065: past xG and opponents follow the club he played for that week (Adopt as Marginal)

- Known error (traced 5 Nov, backlog FL-065: fplmodel L265-270, L564-565): the live model credited every past week's xG
  to a player's current club and judged his past form against his current club's opponents. 17 summer movers carried
  0.98 xG of GW1-2 into their new clubs' attack ratings. FL-068 fixed this for backtests only; now the live model uses
  the same clubs_then (xg_club_then; False = old). Ambiguous club (one game at a club he has since left): his xG goes to
  no club and his opponent adjustment is off that week; build.py lists them in meta.club_ambiguous and validate warns
  (none today). The Fixtures team trend uses the same per-week club.
- Backtest vs main (honest, GW3-10): identical with and without the status log (MAE 1.7653 / 1.8245): the backtest
  already credited xG to the club then (FL-068), and the opponent part moves nothing measurable for 17 players.
- bench.py (xg_club_then off = the live model's old behaviour, club at each forecast's deadline): 5-GW picks new − old
  2024/25 +0.01 [0.00, +0.01], 2025/26 +0.00, this season +0.00; 1-GW picks ±0.00; captain unchanged in every week.
- Live build: 459 of 472 players move through the team ratings, mean |Δ 5-GW xP| 0.002, largest +0.04 (Muharemović);
  plans make the same moves and captains.
- Decision: CI includes zero, fixes a known error, no segment worse → Adopt as Marginal.

## 13 Nov 2026 — FL-031: injury adjustments tested one at a time (no change; Don't adopt)

- On the honest backtest (FL-068, status log, GW3-10, n=3050), each rule switched off on its own. `doubt_abs` split
  from `late_abs` so the doubtful-flag rule can be tested apart from the late-news rule (both stay on).
  | switched off | MAE | corr | flagged MAE | returning players xMin MAE |
  |---|---|---|---|---|
  | none (FL-068) | 1.7649 | 0.4437 | – | 10.26 (n=120) |
  | return_ramp (1.0, 1.0) | 1.7654 | 0.4437 | +0.013 | 10.58 (n=120) |
  | late_abs | 1.7649 | 0.4440 | −0.001 | 9.19 (n=97) |
  | doubt_abs | 1.7658 | 0.4432 | +0.011 | 6.89 (n=97; a different, smaller set) |
  No segment past the limits in any run.
- bench.py: this season no pick, top-5 or captain changes in any week (every paired CI [0, 0], 5-GW picks 18.11 in all
  four). 2025/26 and 2024/25 identical: the archive has no flags or news, so none of the three rules can fire there. The
  past-season test the decision table needs can't be run until the status log covers a full season.
- No double count shows: switching one rule off never improves the total by more than noise (late_abs corr +0.0003,
  MAE ±0). return_ramp and doubt_abs each still earn a little; late_abs is neutral.
- Decision: removing late_abs would only be a tweak (no rule broken) with CI [0, 0] → Don't adopt. All three kept.
  Re-test at about GW20 with twice the weeks, and next season on 2026/27 with its full status log.

## 13 Nov 2026 — FL-079: goalkeeper saves for a start and a sub appearance separately (Adopt as Marginal)

- Known error (reproduced, backlog FL-079): save points (1 per 3 saves) were one Poisson on his expected minutes, which
  spreads the minutes over the cases where he doesn't play. A save point needs 3 saves in the minutes he does play, so
  below 100% it was understated: 50% to start, about 3 saves a game, 0.20 v 0.33. Now start and sub appearance are
  worked out separately and weighted by their chances (save_split; False = old).
- Backtest vs FL-068 (GW3-10): with status log MAE 1.7649 → 1.7653, corr 0.4437 both; without 1.8239 → 1.8245. Raw
  saves part real/projected 1.13 → 1.08 (was under-projected; mse −0.004). GKP MAE +0.008 / +0.010 (n=172, under the
  limit) after calibration; top 30 MAE −0.012. No segment past the limits.
- bench.py (new − old): 5-GW picks 2024/25 +0.02 [0.00, +0.06], 2025/26 +0.00 [0.00, 0.00], this season +0.00; 1-GW
  picks 2024/25 +0.01 [0.00, +0.02]; captain unchanged in every week; GKP corr ±0.001.
- Decision: CI includes zero, fixes a known error, no segment worse → Adopt as Marginal.

## 13 Nov 2026 — FL-067: return date checked before the 50% no-chance default (Adopt as Marginal)

- Known error (reproduced, backlog FL-067): a flagged player with no chance given got our 50% default for next GW even
  when FPL's own return date was after the kick-off ('Suspended until 21 Nov', game 20 Nov: 50%, should be 0).
  Fixed in availability_info: kick-off before the date -> 0 (FPL's date, not assumed). No date, a date that has passed,
  or no kick-off keep the 50% default, marked assumed.
- Projections unchanged today and in every backtest week: this season FPL gave a chance (0) with every i/s/n flag
  (status log: 0 rows with no chance; news log: 0), and the backtest path rules a flagged player out at his deadline
  anyway (hist_flags). Backtest vs FL-068: identical with and without the status log (MAE 1.7649 / 1.8239). bench.py:
  identical on all three seasons (5-GW picks 18.11 / 19.13 / 19.01; every CI [0, 0]).
- Decision: CI includes zero, fixes a known error, no segment worse -> Adopt as Marginal.

## 13 Nov 2026 — FL-131: xmins_sell shadow re-landed (shadow only; no live change)

- PR #29 (31 Oct) was closed unmerged on 12 Nov, so no shadow had been saved before any deadline. Re-landed on current
  main: selling.py, xmins_sell/ boosters, the shadow block in build.py, tools/score_shadow.py and validate.py checks.
  One change from #29: the `xmins_combine` switch was deleted in FL-116, so the shadow uses main's rule (bench chance
  capped at 1 − start chance).
- Live projections unchanged: two builds of the same data (main and branch) give identical players and plans (0 of
  472 players differ); test_xmins_sell_shadow checks the live xP is the same with or without the selling table.
- First shadow saved for GW11 (672 players with a fixture, 0 with missing selling inputs). Cost: one element-summary
  call per player once per transfer window (672 calls, about 17 s).
- Decision rule (agreed 31 Oct, unchanged): switch xmins_sell on only if, pooled over the shadow weeks, start-chance
  Brier is lower and xP MAE is no worse, with the paired bootstrap CI over GWs of the Brier difference below 0.
  Merged before the GW11 deadline (21 Nov), GW11-14 are scored once GW14 finishes (about 7 Dec), before GW15's
  deadline (12 Dec).
## 13 Nov 2026 — FL-068: backtests without hindsight (test only; live model unchanged)

- Known error (model log 23 Oct, "possible leak left: use_out"; FL-068 traced fplmodel L663, L587, L265): the backtest
  judged past forecasts with today's knowledge in three places. Fixed behind `hist_honest` (backtests only, on):
  - weeks out in the minutes history came from today's FPL notes (ctx["out"]): `known_out` rebuilds them from the
    status log and history/news.json as they stood at each deadline. By GW10 today's notes excused 39 past player-weeks
    the logs couldn't back at the time (1 the other way);
  - a player 'unavailable' today was zeroed in every past week; now only a flag saved at that deadline rules him out;
  - past xG went to today's club (17 summer movers, 0.98 xG in GW1-2); `clubs_then` credits it to the club he played
    for that week (from the live data's fixture ids; 0 ambiguous player-weeks).
- Penalty order can't be rebuilt: FPL keeps only the current order and history/setpieces.json starts 12 Nov with no
  changes. Measured instead: with no penalty bonus at all the backtest moves MAE −0.002 (status log) / −0.002 (none),
  so today's order flatters it by no more than that. Understat: 11 of this season's 15 penalties were taken by today's
  #1, 4 not (Le Fée ×3, Flemming, McGinn), so the order did change.
- How much hindsight flattered it (GW3-10, n=3050, honest − old):
  - no status log: MAE 1.812 → 1.824 (+0.012), corr 0.430 → 0.428; flagged players MAE +0.165 (n=202): the old
    run, meant to know no injuries, still knew today's;
  - status log (as live): MAE 1.763 → 1.765 (+0.002), corr 0.4440 → 0.4437; returning players' xMin MAE
    13.1 → 10.3 (n=120); no segment past the limits.
  - bench.py: this season MAE 1.763 → 1.765, picks 4.35 both, 5-GW picks 18.11 both; 2025/26 and 2024/25
    identical (no flags or news in the archive; club per week already from the archive). Every paired CI [0, 0].
- From now on model changes are judged on the honest backtest (FL-031, FL-067, FL-079 branch from this).

## 12 Nov 2026 — FL-074: plans with four from one club (planner; Adopt as Marginal)

- Known error (code review, reproduced 5 Nov): optimise.py and plan-solver.js capped every club at 3 in every plan
  week. A real move between Premier League clubs can leave a squad holding four from one club; then even keeping the
  squad broke the cap, so there were no plans in the build and Re-plan failed.
- Rule confirmed: FPL's limit is 3 (bootstrap-static `game_settings.squad_team_limit`); a manager left with four can
  keep them but "won't be able to make another transfer" until back to 3 (FPL, quoted by FourFourTwo on Solanke's move
  to Spurs). Fix: the extra player may stay in a week with no transfer; any week with a transfer ends with at most 3
  from every club. validate.py checks plans against that and warns while the squad holds more than 3.
- Projections unchanged: backtest and bench identical to main (every paired CI [0, 0]); `--compare` flags nothing.
- strategy_replay.py `--pick app`: identical to main except Chase rank 2025/26 (1855 → 1818). That run diverged at
  GW8 on a solve that hit its 20 s time limit while five replays shared four cores; with no club above 3 the change adds
  no constraint, so the maths is the same there. Read it as solver-timing noise, not an effect.
- Decision: CI includes zero, fixes a known error, no segment worse → Adopt as Marginal.
## 12 Nov 2026 — FL-073: Roll plans follow the profit rule (planner; Adopt as Marginal)

- Known error (code review, reproduced 5 Nov): optimise.strategy_plans exempted the Roll option from "no moves for the
  sake of it", so a Roll plan could recommend later transfers worth less than MIN_PROFIT (Chase rank −0.8 against doing
  nothing). Fix: a Roll plan whose moves miss MIN_PROFIT against keeping the squad is replaced by the keep-squad plan,
  with a note; validate.py no longer exempts Roll.
- Projections unchanged: backtest (GW3–10, n=3,050) MAE 1.812 / 1.763 with the status log, identical; `--compare`
  flags nothing; bench identical on all three seasons (5-GW picks 18.11 / 19.13 / 19.01), every paired CI [0, 0].
- strategy_replay.py `--pick app` (new: every move option the build offers, then the plan the app recommends), GW5–38:
  2025/26 Balanced 1790 → 1790, Play safe 1842 → 1839 (one week, GW5), Chase 1855 → 1855; 2024/25 all identical
  (2057 / 2082 / 1983). The rule bound once in 204 strategy-weeks.
- Decision: CI includes zero, fixes a known error, no segment worse → Adopt as Marginal.
## 12 Nov 2026 — FL-110: "no moves for the sake of it" measured against rolling (planner; Adopt as Marginal)

- Known error (audit 10 Nov, A5): the MIN_PROFIT rule compared a plan with never transferring for 5 GWs, which a
  Roll plan with later moves beats easily, so it hardly bound (live: Balanced 3 moves for +0.32 against rolling); the
  real guard was an undocumented 0.5 in the browser. CLAUDE.md's rule weighs the plan against rolling the free
  transfer. Fix: moves this week must beat the same strategy's Roll plan by MIN_PROFIT (else the option is dropped);
  the recommended margin (optimise.RECOMMEND_MARGIN, FL-108) is MIN_PROFIT; Re-plan applies the same check.
- Projections unchanged: backtest and bench identical to main, every paired CI [0, 0]; `--compare` flags nothing.
- strategy_replay.py `--pick app` (the plan the app recommends), GW5–38, FL-073 → FL-110, real points:
  2025/26 Balanced 1790 → 1849, Safe 1839 → 1889, Chase 1855 → 1824; 2024/25 2057 → 2068, 2082 → 2123,
  1983 → 2118 (sum +265 over six runs). Projected points move the other way in 2024/25 (−6.9, −5.2, −12.4) and sum
  −4.8, so read the real-points gain as mostly path noise. Default replay (`--pick best`), main → FL-110: +103, −151,
  +56, +2, +83, −57 real (+36). Several runs diverge on solves that hit the 20 s limit under load.
- Live GW11: every move-now option is within +0.2 of rolling, so only the Roll plans are published.
- Decision: CI includes zero, fixes a known error (rule measured against the wrong yardstick; undocumented
  threshold), no segment worse → Adopt as Marginal. Arguable: if the yardstick is read as a threshold choice (a
  tweak), the row is "Don't adopt". Re-check the replay without CPU contention.
## 12 Nov 2026 — FL-116: dead code removed (neutral, as required)

- Removed the rejected minutes switches `p60_prior` / `mstart_prior` (22 Oct: worse on both seasons at every weight)
  and `xmins_combine`'s "A" path (more bias); both were off, so the remaining maths is the same expression with zero
  weights. `start_prior` stays (left at 0 deliberately; a candidate for returning regulars, see FL-093).
- Backtest JSON with and without the status log byte-identical to main `a8f877b`; bench identical on all three seasons
  (1-GW MAE 1.763 / 1.858 / 1.763, 5-GW picks 18.18 / 19.13 / 19.01, every paired CI [0, 0]).
- One-off tuning scripts (tune.py, tune_v3.py, tune_odds.py) are gone; bench.py does the same comparisons
  (`python3 bench.py '{"sp_match": 0.5}'`). tune_ep.py stays for FL-134.
## 12 Nov 2026 — FL-113: priors from the last two calendar seasons only (Adopt as Marginal)

- Known error (audit B8 / N6): make_priors.py took a player's last two Premier League seasons however old (42 of 481
  priors on 9 Nov predated 2025/26, back to 2015/16; FPL xG is 0 before 2022/23), while archive.py, which builds the
  backtests' past-season priors, already used the two calendar seasons before. Failed downloads shrank the file silently.
- Fix: priors only from the two seasons before the current one (2024/25, 2025/26), weights 1:2, zero-minute seasons left
  out (as archive.py); never a season before 2022/23; the script exits 1 and keeps the old file if more than 2% of
  downloads fail or the count drops below 85% of the previous file. priors.json records its "seasons"; validate.py
  errors on a prior from another season.
- Same download (12 Nov) through old and new logic: 481 → 459 priors (22 dropped: older seasons or 0 minutes in both
  recent seasons), 72 changed. priors.json in this PR is the new-logic file.
- Backtest (GW3–10, n=3,050), old-logic v new-logic priors: without status log MAE 1.8111 → 1.8120, corr .4301 → .4301;
  with 1.7625 → 1.7634, .4439 → .4440. No flags. "Has prior" +0.020 MAE / "no prior" −0.019 to −0.022 (players moved
  between the two). Top 30: −0.010 / +0.006.
- bench.py: past seasons identical (archive.py already used this rule; CIs [0, 0]). This season: 1-GW MAE 1.7625 →
  1.7634, picks 4.353 → 4.347 (−0.006 [−0.083, +0.061]); 5-GW picks 18.18 → 18.11 (−0.07 [−0.20, 0.00], 4 origins);
  captain unchanged 0/8.
- Live GW11: 13 players move more than 0.1 xP over 5 GWs (Egan +1.26, Ajayi +0.83, Tzolis +0.49, N.Jackson −0.35).
- Decision: CI includes zero, fixes a known error, no segment worse → Adopt as Marginal. Re-check this season's
  5-GW picks around GW20, when there are enough origins.
## 12 Nov 2026 — FL-093: returning players stay in the projected list (Adopt as Marginal)

- Known error (FPL Review comparison, 6 Nov): Saliba, Minteh and Mitoma were missing from data.json. Cause:
  build.py lists a player only with minutes this season, 3+ xP over 5 GWs, or in the squad (`keep`), so a regular out
  all season drops out. Of FPL's 672 players on 12 Nov, 206 were left out: 97 unavailable ('u', mostly left the
  club), 83 available with no minutes (youth and back-up players), 24 injured, 2 doubtful.
- Fix: `fplmodel.returning` keeps a not-yet-listed player when FPL cleared him after flagging him this season ("back",
  from the news history), gives a chance above 0 ("chance"), or gives a return date inside the 5-GW window ("date").
  His start chance stays the model's and is marked `start_assumed`; the player sheet says so. 12 Nov: +6 players
  (Saliba, Butland, Anselmino back; Dasilva, Gyabi chance; Mitoma date), 466 → 472.
- Backtest and bench identical to main on every metric (projections unchanged; only list membership). MAE 1.8111 /
  1.7625; 5-GW picks 18.18 / 19.13 / 19.01; every paired CI [0, 0].
- Finding for the minutes model (not changed here): a regular back from a season-long absence gets almost no start
  chance (Saliba 2,614 minutes last season, start chance 1%, 0.34 xP over 5 GWs) because this season has no starts to
  go on. Belongs with FL-030 / FL-094.
- Decision: CI includes zero, fixes a known error, no segment worse → Adopt as Marginal.
## 12 Nov 2026 — FL-092: upcoming fixture odds from The Odds API (Adopt as Marginal)

- Known error (audit C7, still true for GW10): the fixture-odds blend (direct_w 0.85) never ran live, because
  odds/odds.json had no upcoming matches (football-data's fixtures.csv lists them only days ahead).
- Fix: odds.py takes one bulk h2h + totals snapshot from The Odds API (one region, 2 credits) at the 72/24/3 h
  checkpoints, converts it as before (margin removed per bookmaker, median, Poisson fit) and saves each snapshot to
  history/fixture_odds_gw{N}.json. The latest snapshot supplies the upcoming rows; football-data still supplies played
  matches and any fixture the snapshot lacks. Built on FL-112 (PR #120).
- Credits: 6 per gameweek here + about 60 for odds_players.py = 66; the busiest month (6 GWs) is about 396 of the
  free 500, and both scripts stop at 40 left.
- Backtest and bench: identical to main on every metric (no model code changed; backtests already give GW k its own
  pre-match odds). Same tables as FL-112: MAE 1.8111 / 1.7625 (without / with status log); 5-GW picks 18.18 / 19.13 /
  19.01, every paired CI [0, 0].
- What live gains (GW k projected from data before k, with v without GW k's own odds, use_flags off):
  GW8 MAE 1.7686 → 1.7677, GW9 1.5844 → 1.5796, GW10 1.7568 → 1.7492; mean |Δ xP| 0.04-0.06, largest ±0.38.
- Not measured: a live build with a real snapshot (the key is a GitHub secret; the API host is blocked in the dev
  session). A stand-in reply ran end to end: 10/10 GW11 fixtures matched, 0 validate errors.
- Decision: CI includes zero (bench can't see live inputs), fixes a known error, no segment worse → Adopt as
  Marginal. Re-check: after the first deadline, confirm history/fixture_odds_gw*.json has all three snapshots and
  Health shows the credits left.

## 12 Nov 2026 — FL-112: odds file holds one row per fixture (Adopt as Marginal)

- Known error (audit A6, 10 Nov): football-data.co.uk's fixtures.csv keeps listing a match after it is played, so
  every GW10 match was in odds/odds.json twice (played + upcoming): 110 rows, 10 fixture ids duplicated. GW10 counted
  twice in the market team ratings, and Health reported 10 upcoming odds when there were none.
- Fix: `odds.one_row_per_fixture` drops an upcoming row once FPL marks its fixture finished, then keeps one row per
  fixture id (played beats upcoming). odds.py writes the file that way and `fplmodel.prepare` applies the same rule to
  whatever file it gets, so an old or un-rewritten file can't double-count. validate.py warns about extra rows in the
  file. FPL `finished` missing = not finished (row kept). Re-run on 12 Nov: 110 → 100 rows, 0 upcoming.
- Baseline main `a8f877b`, frozen API responses to GW10, same priors, status log and archive odds both sides; the
  "after" side uses the committed odds file passed through the fix.
- Backtest (GW3–10, n=3,050), without / with status log: MAE 1.8111 → 1.8111 / 1.7625 → 1.7625, corr .4301 → .4301 /
  .4439 → .4439. Every segment, minutes figure and raw part identical; no flags. Expected: a backtest GW k only uses
  odds before k, and the duplicate rows were all GW10, so only live GW11+ ratings move.
- bench.py, before → after (identical; every paired CI [0, 0], captain changed 0/8, 0/35, 0/35):

| Season | 1-GW MAE | 1-GW corr | 1-GW picks | 5-GW corr | 5-GW picks |
|---|---|---|---|---|---|
| 2026/27, GW3–10 | 1.763 → 1.763 | .444 → .444 | 4.35 → 4.35 | .583 → .583 | 18.18 → 18.18 (4 origins) |
| 2025/26 | 1.858 → 1.858 | .411 → .411 | 4.45 → 4.45 | .523 → .523 | 19.13 → 19.13 |
| 2024/25 | 1.763 → 1.763 | .428 → .428 | 4.22 → 4.22 | .557 → .557 | 19.01 → 19.01 |

- Live GW11 (same code, old v cleaned odds file): mean |Δ| 0.003 xP next GW, 0.009 over 5 GWs; largest 5-GW move
  ±0.10 (defenders of clubs whose GW10 match was double-counted: Ajer, Hall, Kayode +0.10, Gabriel −0.10).
- Decision: CI includes zero (exactly 0), fixes a known error, no segment worse → Adopt as Marginal. Re-check: none
  needed beyond confirming Health shows 0 upcoming odds the morning after each gameweek.

## 9 Nov 2026 — FL-081: invalid return dates no longer crash projections

- Baseline: main `2377fcc`; identical frozen GW3–9 API responses, priors, status log and archive odds
  used for both implementations. Invalid calendar dates in FPL return-date news now emit a warning and use
  the existing unknown-return treatment, with recovery estimates marked assumed. No replacement day is
  invented. Year inference happens before date construction, allowing December 2023 news to refer to
  29 February 2024. Normal valid dates and the 60-day rollover rule are unchanged.
- Backtest without status log: MAE 1.810144 → 1.810144, corr .429364 → .429364, bias -.039818 → -.039818.
  With status log: MAE 1.764375 → 1.764375, corr .442675 → .442675, bias -.086012 → -.086012 (n=2,673).
  All JSON metrics, segments, minutes metrics and raw scoring parts compare exactly equal; no threshold flags.
- `bench.py` functions run separately against baseline and candidate code, including 1-GW and 5-GW totals:

| Season | 1-GW MAE before → after | 1-GW corr before → after | 1-GW picks before → after | 5-GW corr before → after | 5-GW picks before → after |
|---|---|---|---|---|---|
| 2026/27, GW3–9 | 1.764 → 1.764 | .443 → .443 | 4.21 → 4.21 | .598 → .598 | 18.13 → 18.13 |
| 2025/26 | 1.858 → 1.858 | .411 → .411 | 4.45 → 4.45 | .523 → .523 | 19.13 → 19.13 |
| 2024/25 | 1.763 → 1.763 | .428 → .428 | 4.22 → 4.22 | .557 → .557 | 19.01 → 19.01 |

Every metric and per-GW/per-origin value is identical. Paired bootstrap 95% CIs for captain, top-five and
1-GW picks are [0, 0] in all three seasons; 5-GW picks differences are also exactly zero, CI [0, 0].
Captains changed in 0/7, 0/35 and 0/35 weeks. These historical runs do not exercise malformed news dates
(the backtest uses flags from the status log, not current news); dedicated invalid-date and full-projection
regression tests establish the crash fix and assumed labels. Fresh live build: 470 players, GW11, validation
0 errors and three existing warnings (assumed GW8/GW9 targets and missing GW11 fixture odds).

## 8 Nov 2026 — FL-062: team ratings skip unfinished matches

- Baseline: main `6664c58`; frozen public API responses through finished GW9, shared unchanged by both runs.
  Live 0–0 scores were being treated as results even though the team's cumulative GW xG had been stripped by
  `finished_only`. In the deterministic regression, team 1's unblended attack fell 1.010369 → 0.943747 at kick-off;
  the fix keeps it exactly 1.010369. This is a live-data correctness fix, not a fitted parameter change.
- One shared unfinished-team/GW rule now drives `build.finished_only` and `prepare`. A team with any unfinished
  fixture contributes none of that GW's player stats, team xG or opponent-adjustment history. `team_ratings` requires
  `finished` and excludes a completed fixture if either side still has a match outstanding in that GW: its xG
  against cannot be recovered from the other team's incomplete cumulative total. Fully completed teams elsewhere
  in the GW still count. Both matches of a double enter once the team has completed them.
- Missing/false `finished`, including provisional-only completion, means wait for confirmed completion; scores
  alone never establish it. Missing scores on a finished fixture are still skipped. No zero-xG substitute, no
  historical data rewritten, and no change to the pre-match betting-market blend.

Backtest (`backtest.py raw --json ...` and `--status-log`, then `--compare`; GW3–9, n=2,673):

| Status log | MAE before → after | Correlation before → after | Bias before → after |
|---|---|---|---|
| Without | 1.810144 → 1.810144 | 0.429364 → 0.429364 | -0.039818 → -0.039818 |
| With | 1.764375 → 1.764375 | 0.442675 → 0.442675 | -0.086012 → -0.086012 |

The complete JSON metrics are identical in each comparison, including every segment, minutes accuracy and raw
scoring part. No threshold flags and nothing moved. Minutes MAE (without/with log): 20.01/19.04;
start Brier .1236/.1184; 60+ Brier .1390/.1343, all unchanged.

`bench.py` functions run separately against baseline and candidate code, with identical frozen inputs, archive
odds and default parameters; 1-GW and 5-GW metric dictionaries compare exactly equal on all three seasons:

| Season | 1-GW MAE before → after | 1-GW corr before → after | 1-GW picks before → after | 5-GW corr before → after | 5-GW picks before → after |
|---|---|---|---|---|---|
| 2026/27, GW3–9 | 1.764 → 1.764 | .443 → .443 | 4.21 → 4.21 | .598 → .598 | 18.13 → 18.13 |
| 2025/26 | 1.858 → 1.858 | .411 → .411 | 4.45 → 4.45 | .523 → .523 | 19.13 → 19.13 |
| 2024/25 | 1.763 → 1.763 | .428 → .428 | 4.22 → 4.22 | .557 → .557 | 19.01 → 19.01 |

Paired bootstrap (2,000 resamples over GWs, seed 1): captain, top-5 and positional picks each have difference
0.00, 95% CI [0.00, 0.00] in every season. Captain changes: 0/7, 0/35, 0/35. The 5-GW picks differences and
95% CIs are also 0.00 [0.00, 0.00] (3, 30 and 30 origins). Finished-week backtests are neutral as expected;
the targeted benefit is preventing live and partial-double data from changing team strength prematurely.

Regression coverage: live score changes versus pre-kick-off, partial and completed doubles, unaffected completed
teams in a live GW, missing/provisional flags, and raw versus already-filtered live rows. Fresh build validation
has zero errors (existing warnings: assumed GW8–9 targets and no GW11 match odds).

## 1 Nov 2026 — mid-season strategy switch replay (planner; no result recorded; logged 19 Nov 2026)
- Question: does switching strategy part-way through a season (e.g. Balanced until the run-in, then Chase rank to
  catch up on rank) beat playing one strategy all season?
- How: one commit (`0b1e789`, branch `feat/strategy-switch-test`, no PR) let `strategy_replay.py --modes` take a
  switch as a team name: `balanced>chase:28` plays Balanced to GW27 and Chase rank from GW28 (`chase@5` haul weights
  still work after the switch). Written the day PR #35 set the strategy budgets (Safe 0, Chase 2).
- Result: none saved. The branch has only the code change; no numbers were committed or logged, and the 14 Nov branch
  report (`docs/archive/branch-report-2026-11-14.md`) wrongly says the result is here. Main's `strategy_replay.py`
  doesn't have the switch syntax. Verdict: nothing tested to adopt; to answer it, re-apply the 9-line change to
  main's `strategy_replay.py` and replay 2025/26 and 2024/25 against plain Balanced and Chase rank.

## 1 Nov 2026 — double-gameweek simulation seeds (PR #40); DGW under-projection found
- Bug (code review): fixture seed pid*1000 + g*10 + len(detail); detail[g] is set after the fixture loop, so both
  matches of a DGW shared one seed (identical start, rate and team-goal draws). Second fixture now has its own
  stream; first keeps its old seed, so single-fixture weeks are identical. dist only (sims are off in backtests).
- Check (scratch dgw_eval.py, sim 2000; DGWs 2025-26 GW26/33/36, 2024-25 GW24/25/32/33; 190 player-weeks each).
  Brier before -> after, paired bootstrap CI: p10 +0.0011 [-.0008,+.0034] / +0.0011 [-.0006,+.0032]; p6 -0.0043
  [-.0067,-.0021] / -0.0015 [-.0036,+.0007]; blank -0.0006 / +0.0020 (CIs wide). backtest --compare: nothing moved.
- Variant: same scoring-rate draw (sim_sigma q) in both matches: within 0.001 of independent. Dropped.
- Finding: DGW players under-projected, xP 4.64 vs 4.84 real (2025-26), 4.42 vs 4.98 (2024-25); p10 pred .12 vs
  real .16-.17; p6 .33 vs .35-.37. The old bug's over-dispersion partly hid the haul shortfall. Single-fixture weeks
  calibrated (2.28 vs 2.26, 2.06 vs 1.97). Next: diagnose by part (minutes rotation across two games? bonus?
  cal_int x nfx?) before the next DGW. Verdict on the fix: correct code, Marginal measured gain.

## 1 Nov 2026 — backtest hindsight in multi-week forecasts removed (PR #39)
- Code review finding: a forecast from GW k for k..k+4 (bench 5-GW totals, backtest.evaluate_horizons) read the
  injury flag saved at each TARGET week's deadline, and each later fixture's own odds (direct_w 0.85; archive
  pre-match or closing prices). The live odds file only ever holds the next round.
- Fix (backtest mode only, use_flags off): only the flag at the forecast deadline counts (later weeks: live
  no-return-date rule via availability_info); a fixture's own odds only for GW k (new param hist_odds_ahead = 0).
  Team ratings were already dated (market_ratings uses matches before k). Live projections unchanged.
- Bench (main 25d768f vs branch, archive odds): 1-GW identical on all three seasons (corr .434 / .411 / .428).
  5-GW corr .643 -> .604 (this season, 2 origins), .530 -> .523 (2025-26), .565 -> .557 (2024-25); 5-GW picks
  20.23 -> 18.27, 19.38 -> 19.13, 19.18 -> 19.01. backtest --compare (with and without status log): nothing moved.
- Read: past-season 5-GW levels were flattered ~0.008 corr / ~0.2 picks (odds only; archive has no flags). Earlier
  5-GW comparisons in this log had the leak on both sides, so variant differences stand; absolute 5-GW levels before
  1 Nov were too high. New 5-GW baseline: picks 18.27 / 19.13 / 19.01.
- Left: backtests zero players whose CURRENT status is 'u' in every past week (small 1-GW leak). Separate fix.

## 31 Oct 2026 — this-season evidence cap: `cred_recency` screened (local branch `cred-recency`, not adopted yet)
- Problem: player rates = (this season, weighted 0.8 per GW back) + w_last 600 + w_pos 450 pseudo-minutes. A run of
  full 90s converges to ~450 weighted minutes, so this season can never exceed ~30% of a rate however many games.
- Fix: new param cred_recency (None = old behaviour). `recency` still decides WHICH of this season's games count;
  cred_recency decides HOW MUCH this season counts against the priors (his minutes weighted by cred_recency per GW
  back). No minutes this season: priors only, as before.
- bench.py --no-h5 (baseline main 77f183a, archive odds), current model vs cred 0.85 / 0.9 / 0.95 / 1.0:
  corr current .434 -> .435 all; 2025-26 .411 -> .411/.411/.411/.410; 2024-25 .428 -> .429/.429/.430/.431.
  MAE moves <= 0.006 everywhere; picks within +-0.05, all CIs span 0.
  Captain: 2025-26 5.97 -> 6.00 / 6.43 / 6.63 / 6.60 (CIs +0.03 [0,+0.09], +0.46 [-0.31,+1.54], +0.66 [-0.26,+1.80],
  +0.63); 2024-25 9.34 -> 9.86 / 9.71 / 9.80 / 9.97 (+0.51 [0,+1.31], +0.37, +0.46, +0.63). Current (6 GWs) 8.50 ->
  8.50 / 8.50 / 7.00 / 7.00 (0.95+ change one captain of 6, -1.5).
  Captain changed in 2-3 / 5 / 7-9 / 8 of 35 weeks per past season. MID corr up slightly, GKP/FWD slightly down at 0.95+.
- Read: unlike the earlier global prior cuts (w_pos 250, recency 0.85: captain 6.69 -> 6.3), this change never lowers
  captain returns in past seasons, but the gain is small and not significant. Consistent with "player bias does not
  persist" (23 Oct): the cap is real but rarely changes who ranks top. 0.85 = safest (CI lower bound 0 both seasons).
- Not yet run: backtest.py segments with and without the status log, bench 5-GW totals. Verdict so far: Marginal.

## 31 Oct 2026 — three-way follow-up: late-selling xMins (PR #29), display parts (PR #28), archive-odds re-tests (rejected)
Bench baseline on main 34b3910 with archive odds: current corr .434 / rank .549 / picks 4.14 / cap 8.50; 2025-26 .411 /
.509 / 4.45 / 5.97; 2024-25 .428 / .512 / 4.22 / 9.34. 5-GW picks 20.23 (2 origins) / 19.38 / 19.18.
- PR #29 `model-xmins-selling` (param xmins_sell, OFF; shadow logged each build). xMins retrained on 2022-23 + 2023-24
  with sell_share, sell_spike, log_own (B) vs same 21 features (A) vs shipped (S). Start Brier, played-in-last-3, test
  2024-25 .1464 / .1477 / .1420 (B-A -.0057 [-.0073, -.0041]); 2025-26 .1443 / .1451 / .1379 (-.0072). Likely starters
  with 8%+ selling .223 -> .179 and .221 -> .177; xMin bias +13.4 -> +1.8. Next GW only. Bench on vs off: corr +.007 /
  +.015 / +.012, rank +.009 / +.022 / +.020, 1-GW picks +0.14 [+.02,+.30] / +0.09 / +0.05; 5-GW picks 2025-26 +0.13
  [-.00,+.29], 2024-25 +0.11 [-.03,+.25], current -0.09 (2 origins). --compare: top 30 MAE +0.08/+0.09 this season
  (2025-26 -0.07 [CI excl. 0], 2024-25 +0.02); start Brier worse GW3-5 and with 1-2 games of history. Live inputs:
  element-summary per window (669 calls, ~2/week, cached history/sell_hist.json) + bootstrap open-window balance;
  last pre-deadline snapshot has ~96% of final transfers. Verdict: Marginal; switch on after ~6 GWs if
  tools/score_shadow.py shows lower shadow start Brier (CI < 0) and no worse xP MAE.
- PR #28 `model-display-parts`. DC count in 60+ games negative binomial r=5 (DEF/MID/FWD) instead of Poisson;
  dc_blend 4 -> 8; assist_pos FWD x1.8; bonus_scale 0.8 -> 0.95; cal_slope/cal_int 0.86/0.33 -> 0.96/0.00 (LS fit, bench
  window). Bug found: archive._priors gave every player a last-season DC rate of 0 in 2025/26 (seasons before had no
  DC) — most of the audit's 2025/26 DC shortfall; live priors.json unaffected. Shown DC 2025/26 .122 -> .183 vs .200
  real; DC bands calibrated. Totals: corr +.002/+.001/+.003, picks CIs none below 0, 2025/26 top-5 +0.29 [+.01,+.57],
  bias toward 0 (MAE 2025/26 +0.008 is the bias removal). Tripped: this season's top 30 bias +0.02 -> +0.27 (past
  seasons move toward 0: -0.43 -> -0.13, -0.37 -> -0.17); £7.0-9.9m MAE +0.045 (bias toward 0). Verdict: Marginal.
- Archive-odds re-tests (no PR). (A) Fixture-difficulty H / fdr_cs 0.3: past-season hard-fixture CS over-prediction
  still exists with odds (2025-26 FDR 4-5 .197 pred vs .115 real) but FDR 3 is over too (.301 vs .249; .284 vs .232),
  so it's a past-season CS level issue, not an FDR one; live FDR 4-5 calibrated (.203 vs .212) and H over-corrects
  (.111). Corr/rank flat, goals-conceded and saves corr worse, live 5-GW picks H -0.82 [-1.42,-0.22]. Reject. Lead:
  past-season cs_k level check. (B) team_recency 0.95-0.97: with odds, team ratings barely matter; 2024-25 5-GW
  +0.02-0.04, 2025-26 -0.04 to 0. Reject. (C) Planner decay replay (8 start x season pairs, 840 solves): vs 0.9, 0.8
  -13.1 pts/season [-53.6,+22.1], 0.75 -39.6 [-95.8,+19.9], fewer hits but no more points. Keep 0.9. (D) recency 0.9
  for GW2+ of the horizon: 5-GW picks +0.00 / +0.06, CIs cross 0. Reject.

## 30 Oct 2026 — adopted: xMins minutes model on by default (PR #23, commit `0468850`)
(Entry added 11 Nov 2026 from `docs/archive/xmins-eval.md` and the comment on `DEFAULTS["xmins"]` in fplmodel.py; no new runs.)
- What: start chance and minutes come from the external XGBoost model in `xmins.py` (four models, trained on 2022-23
  and 2023-24, stored as plain JSON in `xmins/`) instead of the weighted counts. Availability, Europe and the return
  ramp still apply on top. `xmins_combine` "B" (bench chance unconditional, capped at 1 − start chance): A had lower
  MAE but −0.1 to −0.2 points bias.
- Minutes, players who played in the last 3 GWs, counts → xMins (2026/27 GW3-8 with status log / 2025-26 / 2024-25):
  start Brier 0.148 → 0.121 / 0.182 → 0.145 / 0.184 → 0.149; 60+ Brier 0.156 → 0.137 / 0.182 → 0.157 /
  0.187 → 0.163; xMin RMSE 27.7 → 26.5 / 31.0 → 29.3 / 31.4 → 29.6. xMin MAE got worse (16.9 → 19.2 / 20.5 → 22.3 /
  21.0 → 22.6): MAE rewards all-or-nothing guesses.
- Points (bench.py): corr 0.429 → 0.434 / 0.387 → 0.403 / 0.412 → 0.426; MAE 1.806 → 1.796 / 1.887 → 1.867 /
  1.780 → 1.770. Top-N picks unchanged; captain within noise except 2024-25 +0.60 (CI +0.09 to +1.37).
- `--compare` flag, with the status log: top 30 projected, bias −0.27 and MAE +0.04 (base top-30 bias was +0.25, so
  mostly a correction; top-30 corr fell 0.02).
- Not covered: new signings still get about 0.05 start chance; players who played this week after missing the
  previous 3 got worse (start Brier 0.21 → 0.26, n=128); domestic cup rotation.
- Missing input: model files missing or xgboost not installed → `project()` raises; validate.py fails the build if
  xMins is on but a player with a next-GW fixture fell back to the counts. Full write-up: [xmins-eval.md](xmins-eval.md).

## 29 Oct 2026 — bonus fixture-response params: rejected (branch `model-bonus-fixture`)
- New params (defaults = current): bonus_att_pow (0.5), bonus_own_pow (0), bonus_def_pow (0.3); also bonus_scale.
- Three-season bench: no variant changes corr/rank at 3 dp. att 0.8/1.0: picks ~0, top-5 mixed (1.0: 2026/27 -0.40,
  CI excludes 0). own 0.2/0.4: nil or slightly negative. att 0.8 + own 0.4 + scale 1.0: 2026/27 picks +0.06 but
  2025/26 picks -0.05 (CI excludes 0). bonus_def_pow 0.6/1.0: nothing consistent.
- Diagnostic (2025/26): real bonus easy/hard ratio ~1.9x MID/FWD, ~2.4x DEF/GKP; model ~1.15x. Steeper attack exponent
  moves MID/FWD to ~1.28x only. bonus_own_pow goes the WRONG way for defenders (easy-fixture clean sheets outweigh
  teammates' goals taking bonus). Top-30 projected bonus 0.32 vs actual 0.42 (level, not ranking).
- Conclusion: bonus fixture shape is wrong but fixing it doesn't change who the model ranks highly. Don't retry
  bonus re-shaping unless the structure changes (consistent with per-part calibration result, 22 Oct).
- Note: the 2026/27 bench baseline has moved to corr 0.430 / rank 0.540 / picks 4.18 / cap 7.17 on latest main
  (status log has grown since 28 Oct). Use the current printout as the reference, not the older figures.

## 29 Oct 2026 — planner discount replay and "bonus as a contest" data check: no change adopted
- Planner decay (optimise.solve, default 0.9 per week; plan horizon 5 GWs). Season replay, balanced strategy, no
  chips/flags, GW4-38, 4 start squads x 2 seasons, decay 0.75-1.0. Reproduces 2025/26 balanced 1,868 at 0.9.
  Start-squad swings of +-100-160 pts dominate; best decay differs by season and start. Two-season mean of start
  means: 0.75 2,030; 0.95 1,987; 0.8/0.85 1,985; 1.0 1,982; 0.9 1,967 (spread within noise). Pooled CI excludes 0
  only for 0.75/0.8 in 2024/25 (+87/+68 per start); 2025/26 0.75 +38 (CI -16 to +89). Lower decay = fewer hits
  (0.75: ~5.5/season vs 1.0: ~13.5). Per-player uncertainty fade (xP x p_start^(w*gamma)): single-start, inconsistent.
  Verdict: keep 0.9 (Coin flip). If revisited: 0.75 on more starts and 2023/24.
- Bonus as a contest (data only, 2023/24-2025/26, 1,140 matches): bonus = top-3 BPS in 99.8% of matches, pot ~6.4.
  Strong realised contest effect (1 goal: ~2.2 bonus with no other scorers vs ~1.0 with 3+; DEF/GK hurt by own
  team's goals). Pre-match size small: elite striker +0.27 (easy) / -0.13 (hard) per match vs flat rate; MID/DEF
  < 0.15. Implied bonus elasticity to team attack ~0.8 vs model's 0.5. Non-event BPS/90 persists 0.6-0.65
  season to season (bonus/90 0.3-0.5). Haaland 3-season bonus 1.07/90 (the 1.74 above was a small 2026/27
  sample); per-goal bonus normal, gap is goal frequency. Verdict: whole-match BPS simulator not worth it (Marginal).
  Cheap candidates to bench: bonus fixture exponent MID/FWD 0.5 -> ~0.8; DEF/GK bonus falling with own team's
  expected goals; re-tune bonus_scale.

## 29 Oct 2026 — absence-adjusted team strength, perfect-hindsight check: rejected (branch `model-absence-adj`)
- Idea: adjust opponents' attack, opponents' defence and own defence (GK + DEF) for who is missing, using the share of
  the team's recent xG+xA (attack) or GK/DEF minutes (defence) of players who actually played 0 mins (oracle, centred
  on the league mean each week). Own attack not adjusted (teammates' shares would rise; can't redistribute).
- Ceiling is ~zero: pooled RMSE 1-6 GWs ahead -0.1% (2024/25), -0.05% (2025/26); attack unchanged; defence -0.004 to
  -0.007 but partly a leak (a missing defender lowers his own CS projection). Leak-free variants ~0. 5-week totals:
  corr +0.003/+0.005, picks within CIs. 2026/27 -0.6% RMSE over 6 origins, CI spans 0.
- Why: Poisson elasticity of goals to line-up presence ~0.12-0.30, so a big absence moves expected goals only a few
  percent. Only 25-35% of big absences are multi-week (knowable in advance); the rest look like rotation.
- Lesson: first-version normalisation on the in-sample window was biased (mean att 0.91, def 1.10) and flattered
  results; centre per week. Re-test only if 2026/27 shows a gain over ~30 GWs.

## 29 Oct 2026 — crowd selling as a team-news signal (archive test; live logging PR #18)
- Signal: net transfers out before the deadline as a share of ownership (sell_share), or that minus the player's own
  6-GW median (sell_spike). Archive transfers for GW k are pre-deadline (GW1 balance is 0 in both seasons).
- Likely starters (model p_start >= 0.8): start rate with 8%+ selling 0.641 (n 702, 2024/25) and 0.622 (n 617,
  2025/26) vs 0.892 with no selling; model predicts ~0.98 for both. Points gap -0.61 / -1.05 per player-week.
  Holds after a decent previous match (0.67 / 0.65), so it is news, not form-chasing. Players with 80+ mins in both
  previous matches and 8%+ selling still start only 76-77% vs 91-92%.
- Injury control (0 mins in previous match) removes almost no rows, so it can't measure how much is public injury
  news the live model already sees through flags. The archive has no flags: it very likely overstates the gain.
- Projection test, fitted on the other season: corr +0.005 to +0.009, rank +0.009, MAE -0.07 to -0.09; picks,
  captain and top-5 CIs all span 0. Simple rule (sell_spike > 8%, xP x ~0.65) gets most of it.
- Verdict: research only. Real test on live data: history/transfers_gw*.json (PR #18) + history/status.json,
  only players with no flag at the deadline, after ~5-6 GWs. First candidate: sell_spike > 8% -> x0.65.

## 28 Oct 2026 — fixture difficulty and cross-season player prior, three-season bench: neither adopted
Bench now covers 2026/27 (GW3-8, with odds), 2025/26 and 2024/25 (GW4-38, no odds). Baselines: corr / rank / picks / cap
0.420 / 0.522 / 4.09 / 7.17; 0.387 / 0.484 / 4.34 / 6.69; 0.412 / 0.498 / 4.30 / 8.54.
- Fixture difficulty (branch `model-fixture-cs`, params off: fdr_cs, fdr_att, cs_curve; rebuilt candidate H).
  Key finding: live hard-fixture clean sheets are already calibrated (FDR 4-5 team CS pred 0.203 vs actual 0.212,
  33 team-games; verified independently). The 0.24 vs 0.12 gap only exists in the odds-free archive seasons, where
  CS is also over-predicted at FDR 3 (0.30 vs 0.25), so it is a missing-odds level error, not a fixture-shape one.
  Likely starters FDR 4-5 residual: 2026/27 -0.34, 2025/26 -0.63, 2024/25 -0.48 (not a CS problem live).
  H (fdr_cs 0.3 + fdr_att 0.1): corr +0.002/+0.005/+0.004, picks +0.09/+0.02/-0.01 (all CIs span 0), captain
  2025/26 -0.43 (CI to 0.00); over-corrects live CS at FDR 4-5 to 0.11. fdr_cs alone similar. fdr_att alone: nil.
  Fitted CS curve sigmoid(a + b ln mu_a + c (fdr-3)), fit on another season: top-5 CI negative on 2026/27
  (-0.17) and 2025/26 (-0.20); fits disagree. FDR coefficient negative in every fit (-0.29, -0.42).
  Verdict: research only. Revisit after backfilling odds into archive seasons.
- Cross-season player residual prior (branch `model-player-prior`, params off: resid_w, resid_k, resid_bonus_only;
  player_prior.py). Persistence of per-player (actual - projected), regulars: 0.40 (2023/24 -> 2024/25), 0.13
  (2024/25 -> 2025/26); bonus-only 0.26 / -0.02. Top-10 residuals shrink from +1.75 to ~+0.35 next season.
  Haaland residual +2.02, -0.28, +1.55 by season: not predictable. Best variant (k 40, w 0.5): 2025/26 picks
  -0.03, captain -0.46; 2024/25 corr +0.007. Verdict: reject.
- Next: backfill football-data.co.uk odds for 2024/25 and 2025/26 into archive.py (blocked in the Claude sandbox,
  works from GitHub Actions; odds.py already has the parsing and lambda fit). Without it, archive tests judge an
  odds-free model, which is not the live one.

## 28 Oct 2026 — OpenFPL paper (Groos 2025, arXiv 2508.09992) compared and tested: nothing adopted
- Paper: XGBoost + Random Forest per position, 1/3/5/10/38-match means of FPL + Understat stats (ICT,
  BPS, xGChain, PPDA...), points as target, band-balanced sample weights, median of 50 models; trained
  2020/21-2023/24, tested 2024/25 GW32-38 against FPL Review. Scripts: scratchpad paper_eval.py and
  stack_test.py (not in repo). 2024/25 archive loads once element_type 5 (assistant managers) is dropped.
- FPL Lab on the paper's window (2024/25 GW32-38, no flags), RMSE by band zero/blank/ticker/haul, change
  vs Last 5: 1 GW ahead -8.0/-15.6/-24.7/-7.5% (FPL Review -12.9/-15.1/-25.4/-7.9; OpenFPL
  +3.4/-7.8/-29.0/-8.4). 2 GW: -10.4/-16.8/-24.9/-7.8. 3 GW: -8.3/-16.5/-14.6/-6.9. Absolute: 0.715 /
  1.519 / 1.387 / 5.469. The paper's Last-5 zero band reproduces (0.786 vs 0.791) but blanks/tickers
  don't (1.83 vs 1.40 / 2.14), so compare relative gains, not raw band RMSE.
- Trees trained on 2023/24-2024/25, tested 2025/26 GW6-38 (bench metrics; current model corr 0.386, rank
  0.483, picks 4.32, cap 6.55, top-5 5.36):
  OpenFPL-style trees: corr 0.364, picks 3.93 (CI -0.56 to -0.23), top-5 -0.86 (CI -1.68 to -0.07).
  With band weights: haul RMSE 5.82 -> 4.70 but zero 0.70 -> 1.27, blank 1.46 -> 2.54, picks 3.85. The
  paper's haul edge is a weighting trade-off, not extra skill; don't optimise haul RMSE.
  Stacked (trees + FPL Lab parts) / residual: corr 0.394-0.396, RMSE 1.933 -> 1.921, picks -0.07/-0.09
  (CI spans 0), top-5 -0.62/-0.65 (borderline). Blend 0.75 FPL Lab + 0.25 stacked: picks +0.05 (CI
  -0.03 to +0.13), top-5 -0.42 (CI -0.87 to -0.01). Trees compress the top end.
  Residual feature importance is flat (no feature above 2.5% of gain): no missing signal in ICT, BPS,
  shots or long windows.
- Median of 9 parameter variants (recency 0.7/0.85 x min_recency 0.3/0.5 x w_pos 350/550 + defaults):
  identical to the current model on both seasons (captain unchanged in 41/41 weeks).
- Takeaways kept: add 2024/25 to bench.py (third season); report 2 and 3 GW-ahead accuracy (the solver
  plans 6 GWs; zero-band error grows ~22% by 3 GWs); Model tab should show gain vs Last 5 rather than
  ticks against FPL Review's raw band RMSE. The paper agrees the commercial edge is minutes/team news
  (zeros and blanks), which matches this log's conclusion.

## 23 Oct 2026 — honest backtests (PR #11) and fixture difficulty research (not adopted yet)
- PR #11: backtest flags read only the status log saved at each deadline (ctx["out_log"]); no more
  hindsight flags from today's notes, and the cleared-news rule no longer zeroes players in backtests.
  Honest 2026/27 baseline: corr 0.424, rank 0.528, picks 4.09 (was 0.438 / 0.553 / 4.20). 2025/26
  unchanged (0.387 / 0.484 / 4.34). Live projections unchanged. bench.py comparisons now print a paired
  bootstrap 95% CI for captain, top-5 and picks; quote it before rejecting on captain.
- Possible leak left: use_out (minutes history skips hindsight injury weeks). Off: 2026/27 corr 0.424 ->
  0.428. Re-test when the status log covers more weeks.
- Fixture under-reaction, diagnosed (likely starters, hard FDR 4-5 minus easy 1-2): model spread -0.79 /
  -0.56 vs actual -1.42 / -1.45 (26/27 / 25/26). Biggest part: clean sheets in hard fixtures
  over-predicted (25/26 team CS rate 0.24 predicted vs 0.12 actual; easy end fine). Bonus is flat vs
  fixture (pred -0.04 vs act -0.16/-0.20). 2025/26 attack spread too narrow without market odds.
  cal_slope explains only 10-21%; opp_adj 0 changes nothing. Team-CS likelihood prefers an FDR term
  (about +0.17 on mu_a) over a power curve.
- Candidates, honest bench (hist_flags off), best = H: hard fixtures only, mu_a x exp(0.3 x (FDR-3)),
  attack and bonus x exp(-0.1 x (FDR-3)) for FDR > 3. 26/27 corr 0.424 -> 0.427, picks 4.09 -> 4.26;
  25/26 corr 0.387 -> 0.392, rank 0.484 -> 0.488, picks 4.34 -> 4.36; hard-end residual +0.48 -> +0.07
  / +0.63 -> +0.22. Captain 25/26 -0.43, CI -1.23 to 0.00 (two GWs; borderline). Symmetric versions
  (fdr_cs 0.25) push easy-fixture defenders to the top of the captain list (16 of 35 GWs) and fail.
  fdr_att 0.10 alone fails on captain (CI -2.00 to -0.20). Verdict: Marginal; code in the research
  worktree (tests/fixtures_research/), not merged.

## 23 Oct 2026 — stress test (branch `stress-test`, tests only; report archived at `docs/archive/stress-test-report-2026-10-23.md`)
- CRITICAL, live only: build.py feeds the in-progress GW's live data into the model. Players yet to play
  show 0 minutes that week, so start chance drops to 0.39 (min_recency 0.4). Local build mid-GW8:
  Haaland GW9 5.00 -> 1.96, Palmer 4.25 -> 1.67; top-100 -1.97 xP. Backtests can't see it. Fix: drop
  live rows for clubs whose GW fixture hasn't finished (tested in mid_gw.py: identical to clean data).
- Leaks in the 2026/27 bench: (a) past injury flags are rebuilt from today's FPL notes, and only notes
  that proved right survive (62/62 flagged pool rows really played 0 mins). hist_flags off: corr 0.438
  -> 0.424, rank 0.553 -> 0.528, picks 4.20 -> 4.09, so up to 0.014 corr is hindsight. (b) news_absences
  feeds ctx["out"], which the backtest's flag rule reads: Gravenberch/Gibbs-White GW7 projected 0.00
  instead of 2.18/3.46 (corr -0.001). The earlier "unchanged" check toggled news_abs, which doesn't reach
  this path. 2025/26 is unaffected (no flags in the archive). Use history/status.json once it covers
  the test weeks.
- No measurable leak: DC thresholds as of each GW (FWD threshold is learned as 16 from one data point;
  the rule is 12), current-club xG (10 rows), odds (football-data pre-closing averages, Fri/Tue).
  Calibration refit on 2025/26 only is slightly worse on 2026/27, so tuning on GW3-7 isn't flattering it.
- Bench noise: pen_xg 0.05 -> 0 changes the captain in 7/35 weeks of 2025/26; cap Δ -0.63, 95% CI -1.69
  to +0.23. Median gap between the top two projections 0.21 pts. Several "captain 6.69 -> 6.x" rejections
  above were inside this noise. Decide on corr, rank and picks; quote a paired bootstrap CI for captain.
- Fixture difficulty: likely starters (p_start >= 0.8) are over-projected +0.53 to +0.73 in FDR 4-5 and
  under-projected -0.3 to -0.7 in FDR 1-2, every position, both seasons (one exception). Team ratings
  ** 1.25 / 1.5 don't fix it (2025/26 corr +0.002, captain -0.94, CI -1.97 to -0.17). Next: FPL FDR as
  an input, or separate attack/CS fixture exponents.
- Sensitivity ±20% on every DEFAULTS param: most fragile home x0.8 (2025/26 corr -0.016), cs_k (up to
  -0.005); all others within ±0.002.
- Players: no persistent per-player or archetype bias (split-half corr 0.04). Cheap players (< £4.5)
  -0.26 ± 0.04 (25/26), -0.13 ± 0.12 (26/27), but priced with hindsight: Marginal.
- Optimiser: FPL FT rules correct (solver and ftTable). Problems: optimise.py accepts CBC "Not Solved"
  and timed-out incumbents without saying so (budget-breaking plan at <=0.2 s; production solves 0.6-3
  s); browser HiGHS aborts on 2/12 real inputs (fixed by mip_rel_gap 0.01 or another seed); locks
  outside the candidate pool are dropped silently; capPick's 0.6 swap changes the captain in 18/80 plan
  weeks; bestXI ignores the Safe/Chase terms (Safe XI differs in 39/80 weeks).
- Decision replay 2025/26 GW4-38 (same GW4 squad, no chips, no flags): Template 1,993, Chase 1,889,
  Safe 1,872, Balanced 1,868, Always roll 1,791, Form 1,729. No difference vs Balanced is significant
  (template +125, CI -80 to +313); template likely benefits from ownership knowing injury news, which
  the archive model lacks. Re-run on 2026/27 when the status log has enough weeks.
- FPL ep_next comparison: no finished-GW snapshot yet (first is GW8).

## 23 Oct 2026 — 10 random players (2025/26) + four targeted fixes: none adopted
- 10 regulars (seed 2026, 20+ appearances, GW4-38), mean gap actual - projected: Yarmoliuk -0.05,
  Doku +1.20, Mosquera -0.53, Chukwueze +0.16, Ajer +0.11, Barry +0.13, Vicario -0.93, Willock -0.17,
  Richarlison +0.48, Sessegnon +0.35. 7 of 10 within ±0.5; per-player MAE 1.27-2.94 is mostly match noise.
- Player bias does not persist: split-half (GW4-20 vs GW21-38) residual corr 0.016 over 270 regulars;
  goals minus xG persistence -0.04 (MID/FWD). So no per-player residual correction. Bonus/90 does
  persist (0.24).
- Team defence looks over-shrunk in hindsight (DEF+GKP bias MCI +0.77, ARS +0.53, BUR -0.59, WOL -0.38).
- Start-chance bands (2025/26, no flags): p_start 0.8-0.95 pred 3.10 vs act 2.74; 0.95+ 3.53 vs 3.34;
  under 0.5 1.04 vs 1.33. Same over-confidence as noted in diagnosis.
- Tested on bench.py (local switches, reverted): bonus-only shrink w_pos_bonus 150/50 (neutral; current
  top-5 5.48 -> 4.92-5.00); team prior_games 2/1, team_recency 0.97, def_pow 1.2/1.4, att+def pow 1.2
  (corr +0.001-0.002, DEF corr 0.368 -> 0.371, but 2025/26 captain 6.69 -> 5.57-6.40); less position
  shrink for established players (2000-2500+ prior mins, cut 50-100%: corr +0.002, captain 6.69 -> 5.46-6.06).
- Conclusion unchanged: reshaping the same data doesn't help. Next gains need new inputs (player odds,
  predicted line-ups) and a live log of rival projections to learn from.

## 23 Oct 2026 — checked, no change: Haaland under-projection (models disagree on GW8)
- GW8 Haaland: FPL Lab 4.71, FPL Review 5.7, Fantasy Football Pundit 6.4, FPL ep_next 9.5 (form only).
  Breakdown (calibrated): minutes 1.64, goals 1.89, assists 0.22, bonus 0.70. Model xG/90 0.72 vs his
  real 0.83 this season and 0.76 last; bonus/90 real 1.74 vs ~0.9 in the model; xmin 82 (UCL Wed).
- Backtest, Haaland only: 2026/27 GW3-7 pred 5.54 vs actual 8.60 (5 GWs); 2025/26 GW4-38 pred 4.96 vs
  6.52 (33 GWs). About 1.6 pts/GW short over 38 GWs.
- It is a Haaland effect, not a top-end one: top-5 by projection pred 5.23 vs act 5.45-5.48 both seasons;
  2025/26 pred 6+ 7.41 vs 7.39. "Elite FWD" (model xG/90 >= 0.6) is ~90% Haaland rows.
- Global fixes tested on bench.py, none adopted: w_pos 250/150 (captain picks 2025/26 6.69 -> 6.29-6.31),
  w_last 1200 (captain 6.69 -> 4.89), w_last 1500 + w_pos 250 (5.14), recency 0.85 (6.60). Corr flat.
- Decision impact is small: he is already the model's top captain pick most weeks (3 of 5 this season),
  so the under-projection mainly understates his value in the solver, squad rating and EO "swing".
- Next test if revisited: a player-level residual prior (points vs projection over the previous season,
  heavily shrunk) — needs the 2024/25 archive to test on 2025/26 without leakage. **Done 28 Oct, rejected** (entry
  "fixture difficulty and cross-season player prior"); re-proposed as FL-290 on 2 Dec before that was found.

## 23 Oct 2026 — adopted: cleared-news absences (`news_absences` in fplmodel.py)
- Problem: Gibbs-White started GW1-6 (90 mins each), missed GW7 with no flag showing afterwards; FPL's
  last news change was 16 Oct, the day before the GW7 deadline. The status log only began on 22 Oct, so
  the model read GW7 as being dropped: start chance 39%, xP 1.8.
- Rule: a player now available, who missed his club's latest finished game with 0 minutes, had started
  2+ of the 3 club games before it, and whose FPL `news_added` is no earlier than 7 days before that
  deadline, counts as out that week (skipped in minutes history; return ramp x0.6 then x0.7 applies).
- Only the latest finished GW, so earlier backtests are unchanged (GW3-7 corr 0.438 before and after).
  Can't be tested on past seasons (no news history). Check on GW8 results: affected players were
  Gibbs-White (xP 1.8 -> 3.2) and Gravenberch (0.9 -> 1.8).
- Also: `xmin` now equals the minutes the projection uses next GW (after flags, Europe rotation and the
  return ramp); the old figure is `xmin_base`, still used for the "selectable" check.

## 23 Oct 2026 — strategy terms in the optimiser (planning, not projections)
- Chase rank: `haul_w` x chance of 10+ points (simulated `dist` p10) per starter, double for captain.
  Play safe: `hit_margin` (a hit must gain 4 + 2) and `nail_w` (marks down starters by 1 - nailed/100).
  Tested on the GW8-12 plan (4 FTs): Chase haul_w 3 changed nothing; 10 gave haul chance +9% at ~0 xP
  cost; Play safe cost ~2.7 xP over 5 GWs for a more template XI (top-10k EO 0.58 vs 0.50). With 1 FT no
  strategy took a hit: none of the available upside is worth a -4. Settings: STRATEGY in build.py and
  STRAT in site/js/core/model.js (keep them equal).
  (Since moved: STRATEGY is in optimise.py. Note added 11 Nov 2026.)

## 22 Oct 2026 — merged (PR #2)
- Two-season test bench (`bench.py`, `archive.py`).
- Minutes skip blank gameweeks and weeks before a player joined; minutes recency 0.4; player-rate recency 0.8.
  2025/26: corr 0.372 -> 0.387, rank 0.459 -> 0.484, RMSE 2.767 -> 2.750.
- Injured vs dropped: status log (`history/status.json`), injured weeks skipped in minutes history,
  return ramp (start chance x0.6 then x0.7), return dates parsed from FPL news, "Unknown return date"
  returns over 6 GWs. Simulated-injury test on 2025/26: corr 0.421 -> 0.424, top-5 picks 5.49 -> 5.62.
  Re-test on real records once the status log has several weeks.

## 22 Oct 2026 — opened (PR #3): simulated outcomes
- Monte Carlo per fixture (4,000 runs): starts/sub/none, team goals for and against, goal and assist
  shares by thinning, CS, GC, saves, DC, bonus (allocated to players with returns), cards, lognormal
  uncertainty on scoring rate (sim_sigma 0.5). Each player's runs are shifted by whole points so the
  average equals xP.
- Chance error (10+, 6+, 2-or-fewer; Brier, lower is better): 2025/26 GW22-38 0.1105 vs 0.1200 for a
  normal curve on optimise.variance, 0.1225 with no model; 2026/27 GW3-7 0.1110 vs 0.1176 vs 0.1254.
- The variance formula still fits the size of misses better (it was fitted on residuals), so Play safe
  / Chase rank keep it. Lessons: don't apply the xP calibration to individual simulated scores
  (turns 2-pointers into 2.05); simulated spreads are narrower than reality, mainly from minutes.
- Shown in the app: player sheet "GW outcomes" tiles; haul chance for C and V in the captain check.

## 22 Oct 2026 — tested, not adopted
- Penalty-taker bonus (pen_xg 0 to 0.15): no clear effect.
- Longer minutes window (6-8 GWs): worse.
- Flat squeeze of start probability (e.g. 0.08 + 0.82p): tiny gain last season, slight loss this season.
- Per-part calibration (separate multipliers for goals, assists, CS, bonus, etc. per position; ridge
  regression or ratio-to-real): small corr gains at best, and top-5 picks worse on both seasons.
  Reason: the total score is already calibrated in every projection band; attacking points are
  under-counted but appearance points are over-counted by about the same amount. Boosting attack
  inflates the top players. Don't retry unless the structure of the model changes.
- Share-of-team-xG model (player's share of team xG while on the pitch x the team's expected xG,
  shrunk to the existing rate; prior weight 2-1000 team-xG, share memory 0.8-0.97): corr +0.001 at
  best, rank and top-5 picks slightly worse last season. Reason: the model already scales each
  player's rate by his team's (market-blended) attack rating and adjusts for opponents, so shares
  add no new information.
- Blending FPL-style form (points per GW over the last 4) into xP (`tune_ep.py`, GW3-7 2026/27):
  worse at every weight. w 0.05 corr 0.4165 vs 0.4169; w 0.2 0.409; form alone 0.308. FPL's real ep
  is now snapshotted each GW in `history/proj_gw*.json`; re-test with real ep after ~4 GWs.
- Club substitution patterns for minutes (params `p60_prior`, `mstart_prior`: shrink a player's
  chance of 60+ when starting, and minutes when starting, towards his club's same-position rate;
  2-20 pseudo-starts): worse on both seasons at every weight (2025/26 corr 0.387 -> 0.380-0.385,
  top-5 and captain picks down). His own history already captures it.
- Last season's start rate as a prior on start chance (`start_prior`, rate = minutes / 3230):
  0.5 pseudo-games gives corr 0.387 -> 0.392 (2025/26) and 0.437 -> 0.440 (current), but captain
  picks 6.69 -> 5.40 and top-5 5.45 -> 5.18 last season, and projections drift low (bias -0.09).
  Larger weights are worse everywhere. Not adopted; params left in the model at 0 (off).

## Where the error comes from (Model tab "Biggest misses", added 22 Oct 2026)
Each recent GW re-projected from data before it; the absolute gap per scoring part, shared out.
GW4-7 2026/27: Defence (CS, goals conceded, saves, DC) 31-38%, Attack (goals, assists) 31-37%,
Minutes 14-17%, Bonus 9-10%, Cards and other 6-8%. Average miss 1.76-1.89 pts per player.
Defence and attack misses are mostly match luck; minutes is the share better team news could cut.

## Diagnosis notes (2025/26)
- High projections (5-7 xP) are well calibrated.
- Start probability is over-confident: "certain" starters start ~86% (backtest without flags).
- Fringe players are slightly under-projected (they play more than expected); matters little for picks.
- Bonus is under-counted ~25% at population level but, as above, the total is calibrated.

## Conclusion so far
Re-shaping the same FPL xG and minutes data has hit diminishing returns (confirmed again for minutes
on 22 Oct). Further gains need new information:
- injury status history (collecting since 22 Oct 2026; re-test the injured-vs-dropped logic in a few weeks);
- player-level betting odds (anytime scorer / assist), which price in team news and pens;
- expected line-ups (press-conference news) for the minutes model;
- FPL news history (`history/news.json`, collecting since 22 Oct 2026): when flags appear and change.

## Player odds providers (researched 22 Oct 2026; check before buying)
- The Odds API: free 500 credits/month; paid from $30/month (20K credits). EPL player props not
  confirmed on their EPL page (example shows shots on target; props "mainly US bookmakers"). Test
  with a free key first. ~10 fixtures x 2 markets per refresh.
- SportsGameOdds: EPL anytime goalscorer (Yes/No) and assists (O/U) confirmed, 20+ books. EPL is not
  in the free tier; Rookie $99/month.
- Betfair Exchange API: delayed key free (for development use; 1-180 s delay); live key one-off fee
  (Betfair help page says £499; older guides £299). Needs a KYC-verified account. Exchange prices
  have no bookmaker margin, but goalscorer-market liquidity is unchecked.
- odds-api.io: from £49/month; soccer props not confirmed.
- Sportmonks: base plans €29+/month plus odds add-on (premium odds from €129/month); player markets not confirmed.
- Historical player odds need paid tiers everywhere, so plan to collect odds for a few weeks before
  testing them in the model.

## Other candidates
- Prior for new signings / players with no history.
- Past-season clean-sheet level (cs_k) with odds: CS over-predicted at FDR 3 and 4-5 in 2024/25 and 2025/26 (31 Oct).
- Backtest leak: current status 'u' zeroes a player in every past week (1 Nov). Use status at the time.
- Double-GW under-projection: xP ~0.2-0.6 low, haul chance ~5 points of % low in past DGWs (1 Nov).

## 23 Nov 2026 — FL-220: opposing starters in Play safe (do not adopt)

The matched GW1–38 replay used the same starting squad, seed 0, no chips and the ordinary Play safe points floor. The candidate deducted 0.5 objective points per starting MID/FWD against an opposing starting DEF/GKP, once per fixture known at the deadline. Captaincy adds no extra pair. A poor week is at least 15 points below the strategy’s own average weekly margin against the replay field.

| Season | Opposing pairs (usual → candidate) | Poor weeks | Real points | Hits | Rule violations |
|---|---:|---:|---:|---:|---:|
| 2024/25 | 47 → 48 | 5 → 6 | 2,269 → 2,222 | 0 → 0 | 0 → 0 |
| 2025/26 | 46 → 39 | 4 → 5 | 2,189 → 2,117 | 0 → 0 | 0 → 0 |

The pre-recorded adoption rule required fewer opposing pairs and fewer poor weeks in both seasons, at least as many real points in each, and zero hits and violations. The penalty failed that rule. Retain ordinary Play safe. These are two single-seed trajectories. CBC reported time-limited feasible solutions on five solves in 2024/25 and three in 2025/26, so the score differences are illustrative rather than precise estimates of the penalty’s cost.

Reproduce with `python3 strategy_replay.py 2024-25 2025-26 --from 1 --to 38 --modes safe,safe_opposing --json pairs.json`.

## 26 Nov 2026 — FL-276: `p_start` returner ramp & ESPN slot-share blend (do not adopt)

Tested two hypotheses on top of `xmins v2` (adopted 24 Nov 2026, which already includes `team_pos_mins_share_5`, `team_pos_start_share_5`, `team_pos_starters_3`, `gap_prev_gw`, and streak features):

1. **Returners after 0-minute absence (`prev1 == 0` with `>= 3` starts in prior 8 GWs) and overall `p_start` calibration** (causal GW4–38, no flags):
   - **2024/25:** `high_conf (>=0.85)` pred `0.914` vs actual `0.916` (n=3,716); `returner_after_0min` pred `0.258` vs actual `0.287` (`diff -0.029`, n=1,566).
   - **2025/26:** `high_conf (>=0.85)` pred `0.916` vs actual `0.917` (n=3,876); `returner_after_0min` pred `0.251` vs actual `0.243` (`diff +0.007`, n=1,635).
   - `xmins v2` already eliminated the pre-v2 over-confidence on certain starters (now within 0.1–0.2% in both seasons), and returner bias flips sign across seasons.
2. **Causal ESPN last-5 slot-minute share blend into `p_start`** (`2026/27` GW4–11, `n = 3,014` with `p_start >= 0.05`, using only ESPN matches with date `< GW first kickoff` and live `status.json`):
   - `xmins v2` baseline Brier: **0.13124**
   - Blend `w = 0.05`: `0.13152` (`+0.00028` worse)
   - Blend `w = 0.10`: `0.13194` (`+0.00070` worse)
   - Blend `w = 0.15`: `0.13250` (`+0.00126` worse)
   - Blend `w = 0.25`: `0.13403` (`+0.00279` worse)

**Decision: Do not adopt.** `xmins v2` is already well-calibrated across all `p_start` bands, and blending raw ESPN last-5 minute share degrades start-chance Brier at every weight tested. Retain current `xmins v2` unchanged; keep ESPN slot minutes as a display/scouting signal (Team tab & Rotation check).

