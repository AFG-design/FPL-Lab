# Player Archetypes & Counter-Matchup Roadmap

This document records:
1. The **free-data archetype layer** shipped in `FL-271` (display & scouting only, zero `xP` change).
2. The **paid-data upgrade path** (`FL-272`) and **archetype counter-matchup matrix** for when FPL Lab eventually adopts commercial event data and tests matchup modifiers in `xP`.

---

## 1. Free-Data Layer (`FL-271`, live in `styles.py` -> `site/styles.json`)

Every archetype in `FL-271` is derived strictly from free sources already collected by FPL Lab:
- **ESPN lineups** (`slot_minutes` / `role-shifts.json`): real pitch slot (`GK`, `CB`, `LB/RB/LWB/RWB`, `DM/CM`, `AM/LW/RW`, `ST`).
- **Understat** (`understat/fpl_players.json` & `shots.json`): `npxG`, shots in box (`sib`), headed xG, set-piece xG, key passes (`kp`), `xGChain`, `xGBuildup`, and 5-channel shot shares (`box_central`, `box_wide`, `outside_box`, `header`, `set_piece`).
- **FPL API** (`bootstrap-static`): minutes, `defensive_contribution` (`dc/90`), saves, `xGC`, `GC`, `xA`.

### Guardrails
- **Minimum sample:** `>= 270` minutes played (3 full matches). Players below 270 minutes are marked `eligible: false` and never given an archetype label.
- **No forced labels:** Players who do not clear a specialist threshold in their pitch group get `archetype: null` (shown as a balanced profile rather than a guessed label).
- **Exact proof:** Every assigned archetype carries a plain-English `proof` string citing the exact stats that triggered it.
- **Display only:** Archetypes do not alter `xP` projections or the Planner.

---

## 2. Paid-Data Upgrade Tiers (`FL-272`, future)

About half of the full 24-role football scouting taxonomy requires event or tracking metrics unavailable in free feeds (take-ons, dribbled-past %, aerial duel %, progressive carries, passes by pitch third, PSxG, sweeper OPA, sprint speed).

| Tier | Example providers | Rough cost | What it unlocks |
|---|---|---|---|
| **Tier 1: Event counts** | Sportmonks, API-Football, Sofascore-class commercial feeds | ~£30–£150 / mo | Take-ons, dribbled-past, aerial duel %, tackles/interceptions, crosses, pass accuracy, GK high claims. Unlocks ~18–20 of 24 archetypes; best first paid step. |
| **Tier 2: Full `(x, y)` events** | Opta (Stats Perform), StatsBomb (Hudl), Wyscout | ~£500–£2,000+ / mo | Progressive carries, passes into box, half-space touches, PSxG+/-, sweeper OPA, attacking-third turnovers. Unlocks all 24 archetypes cleanly. |
| **Tier 3: Tracking / physical** | SkillCorner (broadcast tracking), Second Spectrum | Enterprise (£2k+ / mo) | True sprint speed, acceleration, off-ball runs in behind, recovery pace (literal "slow full-back" measurement; at Tier 1–2 this is proxied via dribbled-past/90 + low tackle win % + fouls). |

---

## 3. Archetype Counter-Matchup Matrix (Long-Term `xP` Hypothesis)

Unlike coarse team-level shot-channel matchups (which did not improve `xP` in the 20 Nov 2026 model log), **player-vs-direct-opponent** matchups operate flank-to-flank and zone-to-zone:

| Attacker archetype | Direct opponent archetype | Pitch dynamic | Hypothesised FPL impact |
|---|---|---|---|
| **Explosive / Dribbling Winger** (`LW`/`RW`) | **Slow / Overlapping FB** (high dribbled-past %, caught high) | Wins 1v1s, enters box, draws fouls/pens | `↑ xG`, `↑ xA`, `↑ pens won` |
| **Explosive / Dribbling Winger** (`LW`/`RW`) | **Lockdown FB** (high true tackle win %, low dribbled-past %) | Forced wide into low-xG crosses | `↓ winger xG/xA` · **`↑ FB Defcon`** |
| **Poacher / Runs in Behind** (`ST`) | **High-Line CBs + Line Keeper** | Through-balls into space behind high line | `↑ big chances & xG` |
| **Poacher / Runs in Behind** (`ST`) | **Sweeper-Keeper + Covering CB** | Through-balls intercepted outside box | `↓ big chances` |
| **Target Man / Aerial CB** | **Ball-Playing CBs + Low-Claim GK** | Back-post headers & set-piece dominance | `↑ headed xG & set-piece goals` |
| **Classic #10 / Mezzala** (`AM`) | **Open Pivot (no Destroyer DM)** | Free turns between lines | `↑ xA & central-box shots` |
| **Classic #10 / Mezzala** (`AM`) | **Destroyer DM** | Crowded out / tactical fouls | `↓ #10 xA` · **`↑ DM Defcon`** |
| **Pressing Forward** (`ST`) | **Risky Ball-Playing GK/CB** | High turnovers in attacking third | `↑ high-value transition shots` |
| **Long-Range Shooter team** | **Shot-Stopper GK** | High volume of savable shots | **`↑ GK saves & bonus`** |

---

## 4. Team Tactical Archetypes (`FL-273` free + `FL-272` paid upgrades)

### Free-Data Layer (`FL-273`, live on Team tab via `styles.py`)
Every club with `>= 3` matches of ESPN stats receives an honest 2-part tactical identity with exact proof text:
- **In possession:** *Possession Control*, *Direct & Long-Ball*, *Wide & Crossing-Heavy*, *Counter-Attacking*, or *Balanced* (from possession %, pass accuracy, long balls/100, crosses/100).
- **Out of possession:** *High-Press*, *Low-Block*, *Aggressive & Physical*, or *Mid-Block* (from opp. passes per defensive action, clearances/blocks/fouls per match, opp. offsides/game, opp. pass accuracy).

### Paid-Data Upgrades (`FL-272`, future)
When `(x, y)` event/sequence data is adopted, expand team classification to unlock:
- **In possession:** **Bait-and-Break (Artificial Transition)** (def.-third passes under pressure + direct-speed spikes), **Field Tilt %**, **Passes per Sequence**, and true **Direct Speed (m/s)**.
- **Out of possession:** **Mid-Block Pressing Traps** (mid-third touchline action spikes), **true Defensive Line Height (metres)**, **attacking-40% PPDA**, and **1v1 duel / dribbled-past rates**.

---

## 5. Modelling Guardrails Before Any `xP` Adoption

Per `CLAUDE.md`, no counter-archetype modifier may enter `xP` without passing out-of-sample testing in `replay.py` / `backtest.py`:
1. **Expected-opponent weighting:** Weight each flank/zone clash by opposing starters' projected minute share from `slot_minutes` (never assume 100% lineup certainty before deadline).
2. **Multi-season shrinkage:** Blend multi-season historical priors with current-season rates so 5–6 match noise (e.g. dribbled-past %) does not over-swing projections.
3. **Small, component-level multipliers:** Target bounded adjustments (e.g. ±3–8%) on specific components (`xG`, `xA`, `saves`, `Defcon`) rather than broad points tweaks.
4. **Strict adoption gate:** Must beat baseline on out-of-sample backtest (`docs/model-log.md`) across multiple seasons before enabling.
