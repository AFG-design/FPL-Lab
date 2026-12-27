# FPL Lab

An FPL assistant: it projects each player's points and plans transfers. These are the words used when judging a
change to the projections. The rule that uses them is `docs/model-changes.md`.

## Projections

**xP**:
A player's projected points for one gameweek: the average he would score if the week were played many times, not his
usual score. Spans longer than one week are named (xP over 5 GWs).
_Avoid_: prediction, expected score (unqualified)

**Squash**:
The final calibration that pulls every **xP** towards the middle (`0.95 × raw + 0.04 × chance of playing`, 3 to 21 Dec 2026; off
since, ADR 0004).
_Avoid_: cap, shrinkage (shrinkage is the earlier pull of a player's rates towards his position's average)

**Mid-range cut**:
The 0.15 points taken off an **xP** of 2 to 3.5 a match, fading to nothing at 1.5 and 4 (`mid_cut`, FL-371), because players there
scored less than projected. Unlike the **squash** it leaves top players alone.
_Avoid_: squash, bend

**Start chance**:
How likely a player is to be in his club's starting eleven for one match.
_Avoid_: xMins, chance of playing (that includes coming on as a sub)

**Predicted line-up**:
The eleven an outside source expects a club to start, before the club has announced its team.
_Avoid_: likely XI, confirmed line-up

**Likely XI**:
The eleven our own **start chances** make most likely for a club.
_Avoid_: predicted line-up, best XI

## Judging a change

**5-GW picks**:
The average real points of the model's top picks per position over 5 gameweeks: the deciding measure for most
**model changes**, because it is what the planner uses.
_Avoid_: accuracy, picks score

**Squared miss**:
The average of (xP − real points)², so a big miss counts far more than a small one. Decides an **accuracy change**.
_Avoid_: MSE (in prose), error

**Average miss**:
The average of |xP − real points|: the backtest's readable headline and the measure behind its segment flags, never
the judge of an **accuracy change**.
_Avoid_: MAE (in prose), accuracy

**Model change**:
Any change to the projection model, its params, priors or odds. Exactly one kind: **known-error fix**, **targeted
change**, **accuracy change** or **tweak**.

**Known-error fix**:
A **model change** that corrects something wrong without reference to the backtest score (a hindsight leak, a double
count, a formula that disagrees with FPL's scoring rules, a crash, wrong data), recorded before the fix was written.

**Targeted change**:
A **model change** aimed at one named scoring part and judged on that part's own score.

**Accuracy change**:
A **model change** that makes **xP** truer overall without having to change the **5-GW picks**; judged on **squared
miss**. Its **replay** decides whether a **planner re-set** follows, not whether it is adopted.

**Tweak**:
A **model change** whose only evidence is that something else scores better, such as retuning a weight. Needs the
**5-GW picks** interval above zero.
_Avoid_: tune-up, improvement

**Replay**:
A re-run of a past season in which the planner manages a team week by week on the forecasts available at the time,
scored on the real points it would have earned. Judged on several **seeds**, never one.
_Avoid_: simulation, backtest (a backtest scores forecasts, not the planner's decisions)

**Seed**:
One starting squad for a **replay**: seed 0 is the best squad, each other seed bans four random players from it first.
_Avoid_: run, trial

**No clear harm**:
A **replay** result whose likely range, over **seeds**, is not wholly below zero: the change may not help, but it isn't
shown to hurt.

**Planner re-set**:
Re-tuning the planner's bars and fitted weights to an **accuracy change**'s numbers, because those settings were tuned
on the old ones.
_Avoid_: planner fix, rescale (a rescale is one way to do it)

**Adopt as Marginal**:
Adopted, but re-checked at season end against the old value and reverted if its gain has gone.

## Planning

**Plan length**:
How many gameweeks one plan covers, starting with the next one. A plan's gain adds up over all of them, so gains from plans of
different lengths can't be compared directly.
_Avoid_: horizon, look-ahead

## Your team

**Your FPL team**:
The squad, starting XI, bench order and armbands you last submitted on FPL, before FPL's automatic substitutions. Home shows it,
and Rivals compares it, until you **lock in** a plan. Changes made on FPL since that deadline aren't public, so they don't show.
_Avoid_: your plan, current plan

**Lock in**:
Put the plan into the team Home shows and Rivals compares, with its lineups and captains as they stand. It stays that way, whatever new projections say,
until you lock in again, unlock, or the gameweek's deadline passes. Nothing is sent to FPL.
_Avoid_: save (that changes the plan, not Home's team), confirm

**Gain over waiting**:
What a plan is projected to score above the best plan that makes no move this gameweek. The waiting plan still makes its moves
later, so this is smaller than the gain over never making a transfer, which Compare shows as "vs none".
_Avoid_: gain on its own, profit

**Try a move**:
The best plan built around one swap you choose, set against the model's pick, with as many moves this gameweek as the pick
makes. It answers "what does he cost me?". Nothing in your plan changes until you use it.
_Avoid_: simulate, what-if

**The model's own team**:
One squad that started as your 15 before GW10 and has made every move the model suggested since, with no chips. Its total shows
whether obeying the model pays off. The weekly comparison is different: it starts again from your squad each gameweek.
_Avoid_: the model's team (that is the weekly suggestion, for your squad)

**Season review**:
How your past decisions turned out, gameweek by gameweek: transfers, captains, chips and lineups, against what was known
before each deadline and against the model.
_Avoid_: Review (that is one page of it), backtest

## Chips

**Chip window**:
The span of gameweeks in which one copy of a chip can be played. From 2025-26 each chip has two: GW1–19 and GW20–38.
_Avoid_: chip period, half (unqualified)

**Chip week**:
The gameweek a plan puts a Bench Boost or Triple Captain in.
_Avoid_: best week (that is the Chips page's no-transfer estimate), target GW

**Hold value**:
The points you would expect from saving a chip for a better week later in its **chip window**. A plan only gets a
**chip week** when playing beats the hold value; otherwise not using the chip wins.
_Avoid_: threshold, bar

**Chip Coach**:
The Chips page's play or hold advice for this gameweek: each open chip's projected gain against its **hold value**, one chip
a week at most, with the Wildcard and Bench Boost weighed as a pair (`chip_coach.py`; the **replay** plays the same rules with
`--chip-plan pair`).
_Avoid_: chip planner, chip optimiser

## Strategies

**Risk**:
How far your score can swing away from the field's score. It is what moves your rank, so the strategies are told apart by
risk, not by how many points they aim for. The replay measures it around a strategy's own usual lead over the field:
how much its weekly lead varies, how many weeks fall 15+ points either side of that lead, and its worst and best
5-gameweek runs (FL-299).
_Avoid_: volatility, variance (in prose), aggression

**Balanced**:
The default strategy: the most projected points over the plan, ignoring **risk**. The yardstick the other two are
measured against.
_Avoid_: normal, standard

**Play safe**:
The strategy that takes less **risk** than **Balanced**, giving up at most a small fixed amount of projected points to do
it.
_Avoid_: conservative, defensive, safe mode

**Chase rank**:
The strategy that takes more **risk** than **Balanced** (differentials, players likely to haul), giving up at most a small
fixed amount of projected points to do it.
_Avoid_: aggressive, risky, differential mode

**Necessary hit**:
A −4 taken only because, however your free transfers and bench are used, your starting XI would still include a player
with no chance of playing (FPL: unavailable, or injured, suspended or not available at 0%). At most one, this gameweek
only, for any strategy, and only if it still beats not taking it by the profit rule; no other hit is ever planned.
_Avoid_: forced transfer, emergency hit
