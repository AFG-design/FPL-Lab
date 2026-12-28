# FPL Lab roadmap decisions

**Status lives only in the backlog sheet** (Google Sheet "FPL Lab feature backlog": Board for Next / In progress /
Done, Cycles for the current two-week cycle, Milestones, How it works). This file keeps the *decisions*: what was
chosen, dropped or ranked, and why, so the reasons outlive the sheet's status columns.

A PR that settles a roadmap decision adds a dated line here (CLAUDE.md, How to work). Newest first. Until 2 Dec this
file also carried status lists ("done", "still open"); they were removed on 2 Dec (FL-289) because they duplicated the
sheet and went stale. Git history has them.

## 28 Dec 2026: FL-285 dropped, and other sites' xP figures taken out of the public docs
FL-285 (free Gemini reading the team news) is in Won't do: Google's terms say apps offered to UK users must use the paid
service, and only about 10 to 20 headlines a gameweek are saved, mostly match reports. Check the same terms before FL-233.
The model log, ADR 0004 and this file no longer quote other sites' projections (owner: keep the comparison private). Our
own numbers, the test results and the decisions are unchanged. The OpenFPL paper's published error figures stay.

## 28 Dec 2026: FL-390, a shorter Chips page
- **Removed:** "Compare two Bench Boost weeks" and "If you roll this week". The Chip Coach already says when to play each chip, and the
  Planner works out the plan with a chip in any week it covers.
- **Kept:** blanks and doubles, now one panel: what FPL's fixture list has, then our forecast of the likely ones.

## 28 Dec 2026: FL-389, the substitute chance
- **Not built:** correcting the model's sub chance in place of the mid-range cut (FL-371). The chance itself comes out right, but xP gets
  no closer to real points, even with goals and assists re-fitted. The cut stays.
- **Built:** player pages give real appearances off the bench instead of "often", which came from that too-high chance.

## 27 Dec 2026: FL-388, a scoreboard for the model
- **Built:** the model gets its own team. It started as the owner's 15 before GW10 and has made every move the model suggested since, so its
  total shows whether obeying the model pays off. It is set against the owner and FPL's average manager.
- **Kept:** the weekly comparison. It answers a different question (was this week's advice good for your team?).
- **Left out:** chips for the model's team, so the owner's score is also shown without chip points. GW1-9 can't be scored: no forecast was
  saved early enough.

## 27 Dec 2026: FL-386, try a move, and chips beside the pitch
- **Built:** tap a player and try a replacement: the best plan around that swap, against the model's pick. A chip can be set
  from the pitch, and the plan is worked out again with it.
- **Left out for now:** the gameweek timeline from the mock-up. It's tidier but won't change many decisions; look again once
  the new page has had a week or two of use.

## 27 Dec 2026: FL-385, the Planner answers "should I move?" first
Built in two parts. Part one: one panel with waiting and each number of moves side by side, measured against waiting a week rather than
against never making a transfer; the drafts fold goes and saved plans live in Compare. Part two, only when the owner says so: the gameweek
row, chips and trying a single move. The model, the optimiser and which plan is the pick don't change.

## 27 Dec 2026: FL-321, predicted line-ups get one fair test, then live or dropped
Two versions (25% and 50% line-up) are judged on GW18 to GW23, with one more look after GW29 only if that is unclear. A pass changes next
gameweek's start chances only. A fail means we stop collecting line-ups and drop the idea. No predicted line-ups page either way (FL-001
stays turned down). Rules: `docs/model-log.md`.

## 26 Dec 2026: FL-377, the Planner keeps planning 5 gameweeks ahead
- **Tested and dropped:** plans of 6 and 8 gameweeks. Over two past seasons and five starting squads, 6 averaged 45 points
  a pair of seasons worse than 5, and 8 averaged 9 worse. Both are within luck, but the agreed mark was a gain on two sets
  of squads and neither got past the first. Nothing on the site changes. Details: `docs/model-log.md`.

## 26 Dec 2026: FL-382, the Kits pitch style is retired
Every pitch is now drawn as Cards, and the Cards | Kits switch is gone. The owner found Kits "abit weird": with no tile behind them
the shirts seemed to float. Cards already showed everything Kits did. Anyone who had Kits saved sees Cards.

## 26 Dec 2026: FL-353, FPL LAB's own club shirts replace the official kits
Second try, after the flat drawings were turned down on 24 December. These are made in 3D, with real folds, in this season's colours, patterns
and necklines, and carry a Match Engine sponsor and logo. The owner chose the "Match Day" cut over five other styles, and a
two-line lower-case sponsor. A name and number go only on the captain's shirt in Home's banner: on the pitch they'd be too small
to read. Shirt numbers come from ESPN, because FPL's own list is empty.

## 26 Dec 2026: FL-380, the season review gets its own file
First pick from a review of how `build.py` is put together. The code that judges past gameweeks moved to `season_review.py`, with
tests on the owner's real season. Agreed as a move only: the site's data is the same before and after, and any rule that looks wrong
becomes its own item. It gains no rank by itself; it makes later changes to Review, You vs the model and the journal safer.

## 25 Dec 2026: FL-370 and FL-371, xP stays un-squashed, with a small cut in the middle
Going back to the old, squashed xP scale was tested and dropped (FL-370): it makes the average number a little truer but sets the
best players about 0.25 too low. FL-371 goes after the actual fault instead: players projected 2 to 3.5 points a match lose 0.15,
because they kept scoring less than projected. On probation until the season-end re-check. Details in `docs/model-log.md`.

## 25 Dec 2026: FL-374, Rivals compares your real team too; FL-373, a warning when European dates run out
Follow-up to FL-372. Rivals set the suggested plan against your rivals and the top 10k, so its gains and losses could be for players
you don't own. It now uses the team Home shows: your FPL team, or the plan you locked in. Chips still follows the plan, because the
Chip Coach is worked out from the recommended one. Of FL-373, only the warning is done: Data health says so once a competition's typed-in dates have
all passed. The knockout dates themselves wait until the league phases end on 28 January 2027 and we know which clubs are through.

## 25 Dec 2026: FL-372, Home shows your real team until you lock changes in
Owner: "The team on the homepage should be my team without any changes until I make them and lock them in". Home used to fill the
pitch with the plan, which is the model's recommendation until you make one. This replaces that part of FL-365: Home's pitch, captain,
bank, points and warnings are now the team you have on FPL, and the plan stays beside it as a suggestion with a Lock in button (also in
My team). Saving or optimising in the Planner doesn't lock anything in. Rivals and Chips still follow the plan.

## 24 Dec 2026: FL-368, My team and Build are one tab
The owner asked whether My team and Build could be one tab. They could: both showed the same pitch, and each had its own way of
making transfers. My team now becomes a draft when you take a player out or swap him, with the bank, transfers and hit on show and one
Save. Kept at the owner's say: the switch to your real FPL team while you edit. Dropped: the Build tab, the replace-a-player preview
(the draft's "Your changes" says the same with the whole team in view) and Build's own chip row (chips are in Options, plus "Play
Wildcard instead" when a draft would cost a hit). The mock-up it was agreed from is in `prototypes/planner-one-tab/`.

## 24 Dec 2026: FL-367, Wildcard and Bench Boost weighed as a pair
The Chip Coach now holds the Bench Boost for the Wildcard, builds the Wildcard's team with a playing bench, and then plays the
Bench Boost in the best week soon after. On average it beat the old rules in all three half-seasons tested, and by 31 points in 2023/24, a
season kept aside for the check: about 14 points a season over three second halves. The other idea, playing the Wildcard
earlier, clearly lost points (98 over the three half-seasons) and is dropped. Details in `docs/model-log.md`.

## 24 Dec 2026: FL-365, the Planner opens on your real FPL team
Owner: "when i go on my team, i need it to be my actual team first and then i optimise". My team and Build used to open with the
recommended transfers already made. They now open on the squad you own on FPL; Optimise, or a transfer you make, turns it into your
plan. A plan saved on an earlier visit is one tap away. Home, Rivals and Chips still follow your plan, or the build's recommendation
until you make one. A plan you never changed now follows each new build instead of staying as it was when you last pressed a button.

## 24 Dec 2026: FL-363, one Optimise button and a Build tab that counts transfers properly
The owner liked how fpl.team and FPL Copilot optimise a team with one button and felt ours didn't work well. It didn't: the
Rebuild tab added its moves on top of the week's planned ones (7 transfers and a −12 hit from one press), its "Best 15
(Wildcard)" never played the chip, the page froze for about 5 seconds, and Re-plan could answer differently from the
recommended plan. The Planner is now My team (one Optimise button, options folded), Build and Compare. Dropped: the separate
Plan and Edit tabs, and Rebuild's six optimise modes ("Use 1 FT", "Use all FT"), because they forced moves the planner's own
rule rejects; Other plans still shows the best plan for each number of moves.

## 24 Dec 2026: FL-362, smaller pitches and separate Home panels
The owner found the pitch huge and Home "like one block". On a laptop the pitch filled 80 to 89% of the screen's height; it is now
about 60 to 70%, with shirts and cards shrunk to match, and no pitch is wider than its players fill. The bench stands beside the pitch
on tablets. Home's edge-to-edge frame from FL-359 is gone: each panel has its own border and a 16px gap. Dropped: a colour for each
kind of panel (tinted panels, coloured title bars, coloured titles were drawn; the owner liked none).

## 24 Dec 2026: FL-364, Chip Coach: play or hold each chip
The Chips page now gives one answer each gameweek: play this chip, or hold them all, with each chip's projected gain against what
it is worth waiting for, and the full 15 for a Wildcard or Free Hit. Home says so when there is a chip to play. The rules are the
season replay's own, moved into `chip_coach.py` so the site and the replay can't drift apart; no new timing rule was made, because
three cleverer ones have failed (FL-157, FL-298, FL-358). Over GW20-38 of the last two seasons they added 69 points a season
against playing no chips at all. Managers who already play their chips will gain less. It works from the recommended plan of the
team the site is built for. The old text and the "Use now or wait?" card, which couldn't judge a Wildcard or Free Hit, are gone.

## 24 Dec 2026: FL-361, the owner's design rules written down
Eight rules from the owner's corrections to FL-350 to FL-359 are now in CLAUDE.md (Look and feel), so later sessions start from
them. The owner approved all eight. The no-gradients rule is also a stylelint check; two exemptions remain, the loading shimmer
and the fade under a pop-up's drag handle. Screens are now looked at from 320px to 2560px, not only 390px and 1280px.

## 24 Dec 2026: FL-358, cup blanks forecast on the Chips page, not in the planner
The site now shows the chance of each league match being moved for the League Cup final and the FA Cup semi-finals, before
FPL confirms it (`cup_blanks.py`). Checked on past seasons with only what was known on each date
(`tools/cup_blanks_eval.py`): over 212 cup ties the favourites won about as often as forecast (Brier 0.178, a coin toss is
0.250). The League Cup final weekend is useful by late December. The FA Cup semi-final weekend is little better than giving
every match the same chance until the quarter-final draw, and the page says it is rough.

**Not wired into the planner.** The rule was set before the run: if knowing every cup double and blank from the season's
start (more than any forecast could give) gained under 5 points a season over GW20-38, the forecast stays as information.
Over five seeds and two seasons (Balanced, `--chips solver`) it averaged 17 points a season worse: 2024/25 -93, -73, -80,
-10, +42; 2025/26 -50, -26, +7, -4, +116. The runs vary too much to call it harmful, but there is no sign of a gain. In all
five 2024/25 runs the replay's chip rules held Triple Captain for the later double (7 points) and skipped the GW24 one (29
points). Those rules are only in the replay; the live site doesn't time chips.

## 24 Dec 2026: FL-359, Home is one board
Both Home views are one frame of panels fitted edge to edge, after studying Football Manager's home screen. Each panel shows its
answer first (the call, one short table, one button); sums, tie-breakers and the pitch key open from "Details". The pitch keeps its
own shape and sets the height, and the panels beside it share that height. New from data already collected: a mini-league table and a
season rank line. The separate "Your matches", Outlook, "last gameweek" and "squad is locked" strips went, because the scores list,
tiles and season panel say the same. Phones get one column, tablets two, computers a pitch beside a column, and large monitors three.

## 24 Dec 2026: FL-356 and FL-357, number switch and a new Squad rating panel
Current GW's cards can show points, bonus or defensive contributions. The Squad rating panel is now one score on one scale; transfers
worth under a point over the weeks aren't offered, and ones already in the plan say so. The Kits style now shares the Cards pitch and
name bars, and the pitch is about a fifth shorter on desktop. Left out on purpose: tilted pitches, rows of event icons.

## 24 Dec 2026: FL-353 on hold, the official kits stay
FPL LAB's own plain club shirts were drawn and tried on every page. The owner found them too cartoonish, so the official kits
stay. The drawings are kept in `prototypes/club-shirts/` to revisit; they were never live.

## 24 Dec 2026: FL-351, pitch cards built like the official FPL pitch
The owner disliked the pitch cards, then a version with a club-colour fade, and asked for the official FPL look. Each card
is now a see-through tile filled by the shirt, a white name bar and a dark points bar, in FPL LAB's own colours. The
fixture is a full-width difficulty bar. The pitch is a brighter flat green and each line spreads across it. Gone: the club-colour stripe from FL-344,
"Finished" and "Armband included" on every card. No gradients on the cards or their pitch.
Later compared with Fantasy Football Fix's pitch and the App Store pictures of Scout, LiveFPL and Hub: all use flat name and
number labels, so the structure stayed. Taken from them: fuller pitch markings.

## 23 Dec 2026: FL-350, wider match tiles, two across
The owner disliked the match cards on Current GW. Each match is now a wide tile, two across: home, score, away, with scorers, red
cards and your players' points under their own team. The yellow "Your players" stripe and tag are gone there. Phones list
all ten matches instead of a sideways strip, which makes that page longer.

## 23 Dec 2026: FL-348, phone fixes from the ux-ui-agent-skills kit
The owner asked for a second UI pass with the `plugin87/ux-ui-agent-skills` kit. Its browser gates were run on all 17 pages
and its findings applied within the current look: xP table filters fold on phones, the Quiz answer box is a normal height,
nothing scrolls sideways at 320px, text lines are capped at 75 characters. Passed over: its rule against a coloured edge on
one side (ours marks your players), its "one accent colour" rule (difficulty needs five) and adding its gates to CI (our
own checks cover the same ground; axe found no accessibility faults).

## 23 Dec 2026: FL-346, data sooner on the inner pages
The owner asked for a UI upgrade using Anthropic's `frontend-design` skill. Its critique was applied within the FL-309 to
FL-345 look, not as a new one: that look was chosen from mock-ups today, and the skill itself says the brief wins. Model gets
a banner because it has one clear headline (gameweeks won against FPL's own projections). Players, Fixtures, Chips and the
xP table don't, so they get shorter intros and fewer rows above the data instead.

## 23 Dec 2026: FL-344, a stronger look for Home and Rivals
The owner found the site a bit boring after FL-309 to FL-343. From mock-ups they chose bold condensed headings, an opening
banner on Home (captain, shirt, moves) and Rivals (points gap), and a thin club-colour line on pitch cards, all on a plain
dark green background. Passed over: the striped turf (it ran through the text), a background in the captain's club colour,
and plain graphite. Other pages get a banner only if they have one clear headline to put in it.

## 23 Dec 2026: FL-295, three earlier planner settings kept
The saved free transfer scale, the reserve goalkeeper weight and the Wildcard bench weight were replayed against their old
values on five starting squads. None does clear harm (`+14.4`, `+1.8` and `+20.2` points over two seasons, every range
including zero), so none is reverted. The old 0.90/0.18 calibration is no longer live, so it wasn't re-run.

## 23 Dec 2026: FL-338, planner stays on raw xP (no re-set after FL-333)
FL-333's planner replay showed clear harm on seeds 0–4, so putting only the planner back on the old scale was tested on
fresh seeds with the bar set first. It failed (`−15.4` in total, `−31.6` for Balanced), and over all ten seeds the two
scales are level for Balanced (`+5.2 [−54.6, +58.5]`). FL-333 stays as it is; next check of the planner's bars at season
end (ADR 0004).

## 23 Dec 2026: FL-339 to FL-343, tidier and shorter pages, green only for good
Follow-up to the graphite look. Green is kept for good numbers, easy fixtures, availability and the main action;
selected tabs, "Yours" and other tags are neutral, and the yellow edge still marks your players. The Players list shows
at most two tags a row and counts the rest. Long explanations and secondary tables fold behind their headline figure,
so each page opens with the answer; nothing was removed. The Quiz keeps its own green.

## 23 Dec 2026: FL-309, neutral graphite look adopted
Surfaces move from green-black to neutral graphite in both themes, so the pitch is the green on the page. Headings and
labels are sentence-case Inter 500; Barlow Condensed stays for big numbers and for names on pitch cards, where Inter
would cut long names on phones. Pitch cards lose the club-colour stripe, turf tint and green bar (new signings keep
their "IN" badge). No looping pulses. The Quiz keeps its emojis: swapping them was optional and they are also in the
text people share.

## 23 Dec 2026: FL-308, rival-aware plan not built
Pre-registered replay: 20 pairs of independent teams over GW29–38 of two seasons, with "you" starting 10–30 points
behind or ahead of one rival. Aiming the plan at the rival's picks (differentials when behind, copying when ahead) never
won more often than Balanced with a likely range above zero; chasing cost 15.8 points over 10 weeks. Balanced stays
the plan in a mini-league, and no rival mode goes in the Planner. The replay modes stay in `strategy_replay.py`
(`rivalchase`, `rivalprotect`) and `tools/rival_eval.py` for a retest after a big model change.

## 22 Dec 2026: FL-335, last-season baseline BPS + light match-sim Bonus blend not adopted
FL-331's match contest rebuilt with a last-season BPS anchor and blended at 20% / 30%. Bonus itself improved
(`−0.00153` / `−0.00212`, pooled), 5-GW picks were flat, **but** `2024/25` correlation got strictly worse and total xP
leaned worse. The anchor added nothing over the same blend without it. Fourth Bonus rebuild with this pattern, so
the advice is to stop retrying simulated and event-linked Bonus. `fplmodel.py` unchanged; the simulator is kept in `tools/bonus_sim_eval.py`.

## 21 Dec 2026: FL-334, foreign-league priors for PL newcomers adopted as Marginal (`understat/foreign_priors.json`)
Built `tools/make_foreign_priors.py` and `understat/foreign_priors.json` (`93` matched `2026/27` PL newcomers from
`2025/26` Championship promoted clubs + LaLiga/Bundesliga/Serie A/Ligue 1 via PitchAPI, league-discounted). Blended
in `fplmodel.py` strictly for `xg/xa/dc` when a player has no `priors.json` entry (`bonus/saves/yc` and `priors.json`
untouched). `2026/27` GW3–15 paired bootstrap: DefCon Brier strictly better (`−0.00017 [−0.00031, −0.00002]` all,
`−0.00091 [−0.00166, −0.00012]` newcomers), Goals dev. `−0.00645` and xP MSE `−0.01749` on newcomers. Re-check at
season end.

## 21 Dec 2026: FL-333, removed 0.95× final calibration squash (`cal_slope = 1.0, cal_int = 0.0`, ADR 0004)
Owner product decision (see `docs/adr/0004-un-squashed-raw-xp.md`) to show un-squashed raw xP so headline numbers
sit closer to rival FPL models (`Haaland 5.35 → 5.59`, `B.Fernandes 5.13 → 5.36`, `Palmer 4.77 → 4.98` in GW17).
Pick and captain order are unchanged (`bench.py` 2 Dec: pooled 5-GW picks `−0.012 ~0`, 1-GW corr `+0.00066` /
`+0.00033`), with a small known MAE trade-off (`+0.025` to `+0.029` pts/player).

## 21 Dec 2026: FL-332, faster breakout-starter role trust (`w_pos = 150 / 250`) not adopted
Solio-inspired test lowering positional shrinkage (`w_pos` from `450` to `150` or `250`) strictly on breakout
`MID`/`FWD` starters (`pr_mins < 900`, `cur_mins ≥ 270`, `≥ 3` starts in last 5 GWs) across `2026/27`, `2025/26`,
and `2024/25`. Improved `2026/27` Goals dev. (`−0.00114` / `−0.00066`, Breakout MSE `−0.0216` / `−0.0137`) and was
flat in `2024/25`, **but** was strictly worse on `2025/26` Assists (`+0.00164 [+0.00083, +0.00255]` / `+0.00082`)
and Breakout MSE (`+0.0263` / `+0.0129`) by overreacting to early-season hot streaks. `fplmodel.py` unchanged.

## 21 Dec 2026: FL-331, 22-player match BPS contest simulator for Bonus not adopted
Built a vectorised 22-player match BPS contest simulator (`N = 500` draws/fixture: shared scorelines, causal
baseline non-event `bps/90`, real FPL BPS rules → top 3 win `3/2/1`). It closely reproduced Solio's GW17 Bonus
and lowered Bonus MSE in all 3 seasons
(`50%` blend: `−0.00204 / −0.00364 / −0.00035`), **but** worsened total xP MSE and correlation in `2024/25`
(`+0.00483`, `corr −0.00084`) and `2026/27` (`+0.00818`, `corr −0.00090`). `fplmodel.py` unchanged.

## 21 Dec 2026: FL-330, baseline-BPS, excess-BPS & GKP/DEF-only event-linked Bonus not adopted
Follow-up to FL-327. Replacing `bo90` with causal excess `bps` worsened xP MSE and corr in `2024/25` and `2026/27`
(no `priors.json` anchor for `bps`). Restricting event-linked Bonus to `GKP`/`DEF` only (`bonus_event_def_w = 0.50`)
fixed FL-327's 5-GW pick drop (`−0.000`) and kept a strong pooled Bonus sq. err win (`−0.00113 [−0.00152, −0.00077]`),
**but** tripped the No-Harm rule on `2026/27` correlation (`−0.00053 [−0.00099, −0.00005]`) and slightly worsened
pooled total xP squared miss (`+0.0006`). `fplmodel.py` unchanged.

## 21 Dec 2026: FL-329, "Next Man Up" teammate injury redistribution not adopted (revisit with full-season flags)
Tested redistributing `25% / 40% / 55%` of an absent star attacker's missing expected goals & assists to starting
`MID`/`FWD` teammates on `bench.py` across all 3 seasons. `w = 0.25` was strictly better on `2025/26` Goals
deviance (`−0.00027 [−0.00051, −0.00003]`) and correlation (`+0.00030`) and leaned positive on every pooled metric
(`5-GW picks +0.011`, `squared miss −0.0012 [−0.0025, +0.0002]`, `Goals −0.00009`, `Assists −0.00005`), **but**
every pooled 95% CI crossed zero because past-season archives lack pre-deadline injury flags. `fplmodel.py`
unchanged; revisit once a full season of pre-deadline flags / `FL-321` predicted lineups is collected.

## 21 Dec 2026: FL-328, Shot Volume vs Shot Quality & Open-Play vs Set-Piece xG split not adopted
Tested using PitchAPI shot-level data across `2025/26` (380 matches) and `2026/27` (150 matches). Split-half
reliability confirmed `shots/90` stabilises 4× faster (~182 mins) than `xG/shot` (~846 mins) and set-piece xG
(~982 mins), and standalone decomposition beat raw PitchAPI `xG/90` in both seasons. Inside the full
`fplmodel.py` (which already anchors xG with `priors.json` + `goal_share_w`), however, `shots/90 × xG/shot`
crossed zero on Goals deviance (`−0.00013` / `−0.00002`) and split direction on xP MSE (`−0.00148` / `+0.00232`),
while heavy set-piece shrinkage worsened xP MSE in both seasons (`+0.01206`, `+0.01716`). `fplmodel.py` unchanged.

## 21 Dec 2026: FL-327, event-linked Bonus model (`bonus_event_w`) not adopted
Tested blending historical `bo90` with non-negative event-linked Bonus (`eg`, `ea`, `cs_ev`, `sv_ev` aligned to FPL
BPS rules) at `0.35 / 0.50 / 0.65` on `bench.py` across all 3 seasons. Pooled Bonus sq. error improved hugely
(`−0.00225` to `−0.00298`, ~3–4× `bonus_scale=0.95`), **but** pooled 5-GW picks worsened across all three variants
(`−0.071` to `−0.117`, CI wholly below zero at `0.50`/`0.65`, `2024/25` no-harm failure at `0.35`) because replacing
`bo90` with `eg/ea/cs` discarded persistent baseline-BPS skill. `fplmodel.py` unchanged.

## 21 Dec 2026: FL-326, higher market weight / lower shrinkage in `team_ratings` not adopted
Tested `mkt_w = 0.85`, `mkt_w = 1.0`, and `prior_games = 2.0 + mkt_w = 0.85` on `bench.py` across `2026/27`,
`2025/26`, and `2024/25` to check whether leaning harder on past bookmaker-implied team strength improved no-odds
future-GW projections. All three leaned worse on pooled 5-GW picks (`−0.045` to `−0.071`), pooled 1-GW squared
miss (`+0.0002` to `+0.0007`), and `2025/26` Goals Poisson deviance (`+0.00008` to `+0.00018`, strictly worse).
Keeping `mkt_w = 0.70` and `prior_games = 4.0` protects against bookmakers overpricing heavy favourites.
`fplmodel.py` unchanged.

## 21 Dec 2026: FL-325, daily fixture odds refresh and retirement of player odds from refresh
Following FL-320 (Don't adopt), retired `odds_players.py` (~60 credits/GW) from `scripts/refresh.py` and added a
24-hour daily refresh to `odds.py` alongside the existing 72/24/3 h pre-deadline checkpoints (2 credits/call,
~60 credits/month total). Early-week planners (Monday/Tuesday) now pick up updated next-GW lines and newly opened
subsequent-GW odds as soon as bookmakers post them, while `history/fixture_odds_gw*.json` keeps all three
pre-deadline checkpoints intact.

## 21 Dec 2026: FL-324, forward goal & assist multipliers not adopted
Tested raising `fwd_goal_mult` (`0.88 → 0.92`), `fwd_assist_mult` (`1.8 → 2.1`), and both together on `bench.py`
across `2026/27`, `2025/26`, and `2024/25` to close striker under-projection (`FWD` bias `−0.06` to `−0.14`). All
three leaned slightly positive on pooled 1-GW squared miss (`−0.0006` to `−0.0012`) and targeted part deviance,
but every deciding 95% CI crossed zero (Goals `−0.00002 [−0.00015, +0.00011]`, Assists
`−0.00014 [−0.00051, +0.00021]`, 5-GW picks `+0.000` to `+0.004`) while nudging captain picks slightly lower in
both past seasons (`2025/26 −0.11` to `−0.26`, `2024/25 −0.31` to `−0.37`). `fplmodel.py` unchanged.

## 21 Dec 2026: FL-323, metric-specific shrinkage `w_pos_map = {"saves": 2000.0}` adopted as Marginal
Split-half reliability on `2024/25` and `2025/26` showed goalkeeper saves (`1,289–6,031` mins to stabilise) were
3–10× noisier than our shared `w_pos = 450`. Adopting `w_pos_map = {"saves": 2000.0}` (targeted change: Saves part)
improved pooled Saves sq. error by `−0.00697 [−0.01078, −0.00298]`, pooled 1-GW squared miss by
`−0.0014 [−0.0021, −0.0007]`, and GKP correlation in all 3 seasons (`0.348→0.352`, `0.393→0.396`, `0.311→0.314`)
with 0 captain changes and 0 flagged segments. `bonus=2000`, `yc=2000` and `dc=250` were not adopted (correlation /
1-GW picks no-harm flags).

## 21 Dec 2026: FL-322, separate npxG + penalty-taker xG not adopted
Tested subtracting causal PitchAPI penalty xG from FPL xG and replacing flat `pen_xg = 0.05` with `0.10 / 0.12 / 0.14`
on `2026/27` (GW4–15, `n = 4,547`) and `2025/26` (GW4–38, `n = 13,035`, 380/380 PitchAPI matches). Helped `2026/27`
(`ΔMSE −0.01355 [−0.02509, −0.00246]` at `0.14`), but worsened full-season `2025/26` MSE across all players
(`+0.01006 [+0.00190, +0.01785]`) and was flat noise on `2025/26` takers (`n = 411`). `fplmodel.py` unchanged.

## 21 Dec 2026: FL-320, player goalscorer & assist odds not adopted (GW8–15 re-test)
Re-tested saved pre-deadline `history/player_odds_gw*.json` snapshots across 8 completed GWs for goals (`n = 2,717`)
and 6 completed post-FL-091 GWs for assists (`GW10–15`, `n = 1,511`, 0 two-sided fair O/U pairs). Goals are worse at
every de-vigged weight and flat/worse team-normalised; assists lean slightly positive (`−0.00147 [−0.00381, +0.00077]`)
but cross zero; total xP squared miss is `+0.00218` (both) or `−0.00031 [−0.00404, +0.00317]` (assists only).
`fplmodel.py` unchanged. Next xP accuracy lever: **FL-321** (PitchAPI pre-deadline predicted lineups).

## 21 Dec 2026: FL-288, PitchAPI replaces Understat for shots, chances created and PPDA
Understat has been returning its maintenance page since 1 Nov (stuck at 89 matches). Adopted **PitchAPI** (`pitchapi.py`,
free tier €0, 15,000 req/day, 2025/26 & 2026/27 coverage, permissive terms allowing public-site publishing) as the
primary shot-level xG, chances-created and PPDA collector, normalising into our existing `understat/` schema so
`build.py`, `styles.py`, `role_shifts.py`, `validate.py` and the Stats/Shotmap views work unchanged. Validated across
all 159 finished 2026/27 PL matches: 0 missing player IDs/coords/xG, 469/469 active players matched (0.0% unmapped),
20/20 PPDA teams, 0 unrated matches. `scripts/refresh.py` runs `pitchapi.py` when `PITCHAPI_KEY` is set and keeps
`understat.py` as a fallback.

## 14 Dec 2026: FL-134, blending FPL's real `ep_next` not adopted
Tested on seven finished GWs of saved pre-deadline snapshots (GW8–14, `n = 3,372`): FPL's `ep_next` alone is far weaker
than our model (MSE `7.02` vs `5.66`, corr `0.400` vs `0.491`), and blending 5–20% crosses zero on squared miss while
cutting captain picks by `~2.0` pts/GW (`7.29 → 5.14–5.29`). `fplmodel.py` unchanged.

## 13 Dec 2026: FL-131, `xmins_sell` not adopted; shadow switched off
Scored GWs 11–14 via `tools/score_shadow.py` (`n = 2,698`): start-chance Brier `0.0884 → 0.0886` (`+0.0002 [−0.0034, +0.0033]`),
failing the pre-registered rule; on the 36 heavily-sold likely starters (`≥60%` start, `≥8%` sold), xMin MAE worsened
`23.61 → 26.33` and xP MAE `2.392 → 2.487`. `xmins_sell` stays off and the ~670-call shadow fetch is switched off in `build.py`.

## 13 Dec 2026: FL-307, Play safe and Chase rank retired
Following FL-300 (parts B–D) and FL-306, the strategy picker and the Play safe / Chase rank plans, settings and budgets
(`SAFE_BUDGET`, `CHASE_BUDGET`, `STRATEGY`) are removed from `optimise.py`, `build.py`, `data.json`, `validate.py` and
the Planner UI. Balanced becomes "your plan", alongside the "For your rank" safe/gamble captain and gamble move options
(FL-305). The retired settings stay in `strategy_replay.py` so replays can still retest them after a big model change.

## 2 Dec 2026
- **Rules refresh (FL-289).** Model changes gain an accuracy-change route judged on squared miss plus the planner
  replay (`docs/adr/0001-accuracy-change-route.md`); the model-change rule moved to `docs/model-changes.md`.
- **Player track-record test queued (FL-290)**, to run after FL-289: the global squash can't fix "under-rates the
  genuine big scorers, over-rates others", so the next model lever to test is player by player.
- **Understat (FL-288):** down since 1 Nov and still feeding the set-piece input; owner to decide what to do.

## 5 Dec 2026: FL-306, strategies judged by situation: none helps
Over 8-week stretches, Chase rank's best outcomes are worse than Balanced's (when you're behind, it doesn't help you
catch up) and Play safe's worst are no better (it doesn't protect a lead). Balanced is as good or better in both
situations. The rank options in the Planner stay the way to take risk knowingly; the owner decides what happens to the
two strategies. `tools/rank_situations.py` added for future strategy changes.

## 5 Dec 2026: FL-305 rank options in the Planner; FL-306 queued
No lever made Play safe or Chase rank pay over a season (FL-300 part D), because risk only pays in a situation the
site can't see. So the Planner now shows the risk choices with their cost instead: a safe captain, a gamble captain and
a gamble move, each with its ownership and projected-points cost, applied only if you tap it. Next: FL-306, a replay
that judges the strategies by rank from a given situation (weeks left, rank gap), the fair test for them.

## 5 Dec 2026: FL-300 part C and FL-304, neither strategy earns a bigger allowance
Rules agreed before the run. With twice the allowance Chase rank takes real risk but costs about 1.6 points a week
(limit 1); Play safe with an allowance of 2 is no steadier than Balanced (and today's isn't either). Settings
unchanged. Owner: keep both and find levers that make them work (captain and template first). The judging replay now plays each strategy the way
the site picks its plan (FL-304, about 100 minutes a run).

## 5 Dec 2026: FL-300 part B, Chase rank's dials left as they are
Replayed the way the site picks plans, today's Chase rank costs about 60 points over two seasons against Balanced and is
barely riskier. Four stronger settings either cost more or, re-tested on fresh seeds, changed nothing: within its
2-point allowance Chase can't buy real risk. Settings unchanged. Owner to decide: a bigger allowance for Chase, or drop
it. Fixed on the way: replay strategies leaked into each other through shared stand-in prices; `--pick app` added.

## 4 Dec 2026: FL-296 planner replays made repeatable
Replay solves now run to their gap instead of stopping on the clock (a node limit was tested on paper and dropped: the
clock stopped every slow solve before branching began). The same seed now gives the same answer under load; a full
five-seed comparison takes about 50 minutes instead of 35. The live planner is unchanged. Next: FL-300 part B.

## 4 Dec 2026: FL-300 part A, hits only when necessary
No strategy takes a hit for points any more (Chase rank's −4 went; it fired about 0.2 times a season). Every strategy
may take one necessary hit this gameweek when no hit-free plan can field eleven who can play. Next: part B (Chase rank
takes real risk; the 4 Dec baseline shows it swings only ~3% more than Balanced), then part C (Play safe allowance).

## 4 Dec 2026: FL-301 planner re-set for V3, nothing to change
`MIN_PROFIT` 1.2 against 1.1 looked better on seeds 0–4 (+87) and worse on fresh seeds 10–14 (−40): noise, so 1.1
stays. `HIT_GAIN` dropped from the item (FL-300 removes Chase's voluntary hits). Next: FL-299, then FL-300. Details in
`docs/model-log.md`.

## 3 Dec 2026: xP accuracy comes first (FL-302, ADR 0003)
The model is judged on how close xP is to real points; the planner is re-set to fit it, never the model bent to suit
the planner. A replay that leans negative after an accuracy change opens a planner re-set; clear harm waits for one.
**Order:** FL-302 (rules), FL-294 (adopt V3, PR #359), FL-301 (re-set `MIN_PROFIT` / `HIT_GAIN` for V3), then FL-299
and FL-300.

## 3 Dec 2026: FL-298 chip-week search not adopted
Five-seed replay against the current chip rule: −72 a season on average (likely range −140 to +47), below the
positive-average bar set for it. Triple Captain was spent in GW6–9 instead of waiting for doubles. Kept as an opt-in
replay option; live planner unchanged. Next: FL-299 (rank-based replay measure), then FL-300. Details in
`docs/model-log.md`.

## 3 Dec 2026: planner direction from the research note and grill-with-docs (no code yet)
Sources: `docs/research-planner-vs-solvers.md` (FPL Lab against open-fpl-solver and AIrsenal) and a 3 Dec interview.
- **Fix the replay tool first (FL-297):** `replay_compare.py --planner` silently ignored `DECAY`, `BENCH_W`,
  `GK_BENCH_W`, `WC_BENCH_W`, `FT_VALUE`, `HIT` and `MAX_MOVES_WEEK`, and can't change plan length or turn chips on.
- **Chip-week search for Bench Boost and Triple Captain (FL-298):** re-solve with the chip pinned to each plan week; hold
  value is a calendar rule (hold for a confirmed double later in the chip window), not fitted numbers, because FL-157's
  fitted hold values did not transfer across seasons. Replay first, against `--chips solver`; adopt only on no clear harm
  and a positive five-seed average. Wildcard and Free Hit unchanged.
- **Strategies differ by risk against the field (FL-299, FL-300):** Balanced stays the default (most xP). Play safe and
  Chase rank each get a 2-point allowance to trade xP for less or more risk. Chase loses voluntary hits; any strategy may
  take one necessary hit a week. Safe and Chase are to be judged on a rank-based replay measure, not season points.
- **Order:** FL-297, FL-298, FL-299, FL-300.

## 22 Nov 2026: lever priorities from the full-season replay (FL-242, PR #250, analysis only)
Replaying GW1–38 with causal 5-GW fixtures, causal chips and official transfer rules on 2024-25 and 2025-26 (5 seeds,
live `FT_SCALE`, 0 rule violations in 60 runs; likely flattering, as these seasons tuned the current settings) puts
FPL Lab around ~889k–2.15M overall, ~224–326 pts short of the top 10k (~30–50 pts of 2024-25's gap is the omitted
Assistant Manager chip; replays run with `use_flags=False`; the proxy field runs ~234–253 pts below real medians).
Levers, ordered by measured evidence:
1. **Chip quality and chip-aware multi-GW planning.** Free Hit went negative on forced-expiry weeks and minor blanks;
   Bench Boost (+2.8 to +17.4) and Triple Captain (+4.6 to +9.0) fell well short of elite +15–30 because transfers
   weren't planned into chip weeks. (Shipped as FL-260, 25 Nov.)
2. **Projection, double-gameweek and captaincy accuracy** (FL-053, FL-134, FL-021, FL-229). Earlier model changes moved
   5-GW picks by only +0.1 to +0.5 points, so small tweaks alone won't close the gap.
3. **Start chance and live team news** (FL-174, FL-175, FL-199, FL-131): not testable in this replay.
4. **Don't build:** automated strategy switching (the pre-registered rule lost −42.3 pts vs the best fixed strategy,
   1/10 positive) and selective hits for Balanced (0/5 positive in 2025-26; keep `MAX_HITS["balanced"] = 0`).

## 20 Nov 2026
- **FL-215 ClubElo test dropped:** ClubElo's API returned HTTP 502 on every try.
- **ID clash:** #247 and #248 used FL-224, already the Gemini team-news labels test. Git can't be renamed, so FL-224
  now means `dc_blend` and the Gemini test is FL-233.
- **Cycle 2 main goal: v1.4 Model check-ups**, because v1.1 (Plan you can trust) was 100% done.

## 5 Nov 2026
- **IDs:** every item is FL-nnn, numbered in the order it was added and never reused. Branches and PRs use the same ID.
  Old IDs (C1, B10, M2 …) are in the sheet's Old ID column; the model log and older docs still use them.
- **CLAUDE.md in the repo is the single source of build rules** (#67).
- **Synced plan privacy (FL-088):** move sync to a private repo (a secret gist is only unlisted, so not chosen), then
  delete the old public `sync` branch so its history goes too.
- **FL-060 (GW38 crash) left out of Cycle 1 on purpose:** cheap, but doesn't bite until May; it sits in v1.2.
- **Backlog sheet restructured:** types, status flow, Critical priority, milestones v1.1–v1.6 plus Housekeeping, the
  Board / Cycles / Milestones / How it works tabs and FL-nnn IDs. The old layout is the "Archive (before 5 Nov)" tab.

## 4 Nov 2026
- **Dropped:** FL-036 (F2), and with it FL-047 and FL-048 (D1, D2); FL-033 (M4); FL-049 (D3). FL-040 (F12) on hold.

## Standing processes
- **History check:** Sundays 08:37. Checks that last GW's write-once history files were saved before the deadline;
  messages only when something is missing.
- **Cycle review:** Thursdays 17:39, acting only on the last day of a cycle. Marks merged items Done, fills in the
  Cycles row and proposes the next cycle for approval.
- **Weekly hallucination audit:** Tuesdays.
