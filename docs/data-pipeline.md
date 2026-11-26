# Tactical data pipeline (Tactical Engine Rank #2: T-05, T-06b, T-07)

Free sources only (CLAUDE.md): Understat and ESPN's public API. API-Football is not used: its free plan doesn't
cover the current season, and lineups, formations, slots and substitution times already come from ESPN
(`slot_minutes.py`). Per-player defensive stats (tackles, CBIT, recoveries) come from FPL's own live data, which
`build.py` downloads for every gameweek on every run, so they are not copied here.

## Files

| File | Written by | What |
|---|---|---|
| `understat/shots.json` | `understat.py` (Refresh, hourly) | Current season shots, cache v3, keyed by Understat match id |
| `understat/shots_<YYYY>.json` | `understat.py --backfill YYYY` (Backfill Understat workflow, manual) | Past season, same schema, `complete: true` when every match is in |
| `understat/ppda.json` | both | `seasons[YYYY].teams[<Understat title>]`: `fpl_id`, `games`, `matches[]`, `season` totals |
| `understat/id_map.json` | `understat.py` | Understat player id → this season's FPL id (`method`: auto or override), plus `unmatched[]` with reasons |
| `understat/fpl_players.json` | `understat.py` | Per-FPL-player Understat totals the site uses (unchanged), `meta.error`, `meta.unmapped_pct` |
| `slot_minutes/team_stats.json` | `slot_minutes.py` (Refresh) | Per FPL club: each match's ESPN team stats (date, gw, opp, home) and season means |

### Shot row (v3)

`[player_id, player, X, Y, xG, result, situation, assister, h_a, shotType, shot_id, minute, lastAction]`

Positions 0–9 are the v2 row, which `build.py` and `fplmodel.py` read by position, so they never move. `match_id` is
the key of the match the row sits in; `season` is the file's. X and Y are pitch fractions (0–1, attacking right).
`lastAction` is Understat's text (Pass, Cross, Throughball, Rebound, Standard, None…). Rows cached before v3 have 10
fields and are re-fetched 15 matches per Refresh run.

### PPDA

PPDA = opponent passes ÷ our defensive actions (in their 60% of the pitch, Understat's definition): lower means more
pressing. OPPDA is the same the other way round. Season figures are sum of passes ÷ sum of actions, not a mean of
the per-match ratios. A history row that can't be joined to a match (title + kickoff) keeps `match_id: null` and is
counted in `unjoined`.

### ID mapping

Understat's player id is stable across seasons; FPL's element ids are not. `id_map.json` maps Understat ids to *this
season's* FPL ids (one-to-one: club + name similarity, close calls rejected, `understat_overrides.json` first). Past
seasons' shots keep Understat ids; a player who has left the league has no FPL id and stays unmapped, never guessed.

## Failure rules

- Understat down (it currently serves a "We will come back soon" page): nothing is overwritten, `meta.error` is set
  (Data health warning) and the collector exits 1 (Actions warning in Refresh; the site still publishes).
- A match with an incomplete shot row is not stored; a re-fetch with fewer shots than cached keeps the cached rows.
- More than 5% of active Understat players (minutes > 0, club in FPL) unmapped: the mapping and `fpl_players.json`
  are not replaced.
- `validate.py` (`check_understat_files`) errors on a broken schema, null required fields, inconsistent PPDA totals,
  more than 5% unmapped or one FPL id mapped twice. The collector refuses to write any of these, so an error means
  the gate was bypassed.

## Commands

```
python3 understat.py --dry-run          # fetch and check everything, write nothing
python3 understat.py                    # incremental (what Refresh runs)
python3 understat.py --backfill 2025    # past season, resumable; --max N limits matches per run
python3 -m pytest tests/test_understat_pipeline.py tests/test_slot_minutes.py
```
