# Tactical data pipeline (Tactical Engine Rank #2: T-05, T-06b, T-07)

Free sources only (CLAUDE.md): PitchAPI (free key `PITCHAPI_KEY`, primary shot/PPDA collector since FL-288 while
Understat is down), Understat (fallback), and ESPN's public API. API-Football is not used: its free plan doesn't
cover the current season, and lineups, formations, slots and substitution times already come from ESPN
(`slot_minutes.py`). Per-player defensive stats (tackles, CBIT, recoveries) come from FPL's own live data, which
`build.py` downloads for every gameweek on every run, so they are not copied here.

## Files

| File | Written by | What |
|---|---|---|
| `understat/shots.json` | `pitchapi.py` (or `understat.py` fallback, Refresh hourly) | Current season shots, cache v3, keyed by provider match id (`source: "pitchapi"` or Understat) |
| `understat/pitchapi_matches.json` | `pitchapi.py` (Refresh, hourly) | Cached per-match PitchAPI player stats (minutes, chances created, big chances created, xGChain/Buildup) and PPDA |
| `understat/shots_<YYYY>.json` | `understat.py --backfill YYYY` (Backfill Understat workflow, manual) | Past season, same schema, `complete: true` when every match is in |
| `understat/ppda.json` | `pitchapi.py` / `understat.py` | `seasons[YYYY].teams[<team title>]`: `fpl_id`, `games`, `matches[]`, `season` totals |
| `understat/id_map.json` | `pitchapi.py` / `understat.py` | Provider player id → this season's FPL id (`method`: auto or override), plus `unmatched[]` with reasons |
| `understat/fpl_players.json` | `pitchapi.py` / `understat.py` | Per-FPL-player totals the site uses (`meta.source`, `meta.error`, `meta.unmapped_pct`, `meta.quota_remaining`) |
| `history/pred_lineups_gw<N>.json` | `pred_lineups.py` (Refresh, 24h/3h/1h before deadline) | Write-once PitchAPI predicted XI snapshots per checkpoint (FL-321 shadow logging; evaluated by `tools/pred_lineups_eval.py`) |
| `cup_blanks/forecast.json` | `cup_blanks.py` (Refresh, once a day) | Chance each league match is moved for the League Cup final and the FA Cup semi-finals (ESPN cup ties, football-data.co.uk results); Chips page only (FL-358). Checked on past seasons by `tools/cup_blanks_eval.py` |
| `slot_minutes/shirt_numbers.json` | `shirt_numbers.py` (Refresh, once a day) | Each FPL player's shirt number from ESPN's club squads, for the captain's shirt on Home (FL-353). A club that fails keeps its last numbers |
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

## Style profiles (Item 3 Stage 1, shadow only)

`styles.py`, run by `build.py` (`write_styles`), writes `site/styles.json`, loaded on demand. Nothing in xP or the
planner reads it: a read-only probe of style match-ups (model-log, 20 Nov 2026) found no gain in projected points, so
this is information shown as facts side by side, not a verdict.

- **Players:** share of non-penalty xG by channel (`box_central`, `box_wide`, `outside_box`, `header`, `set_piece`),
  shrunk toward his FPL position's league-wide shares with 1.0 xG of prior. `low_sample` under 1.0 npxG or 8 shots
  (no match-ups listed). `tags`: channels he leans on (share ≥ 25% and ≥ 1.25× his position's).
- **Teams:** `leak` (xG conceded per match by channel, shrunk with 5 matches of league mean, z and rank, 1 = concedes
  most) from Understat; `style` (possession, pass accuracy, long balls and crosses per 100 passes, pressing = opponent
  passes ÷ our tackles + interceptions + fouls, whole pitch) from ESPN, plus Understat PPDA when collected.
- **Fixtures:** each upcoming fixture (next 5 GWs) for players with enough data: `fit` (Σ share × opponent z; for
  sorting only) and `facts`: channels he leans on where the opponent ranks top 5 (`weak`) or bottom 5 (`strong`).
- **Freshness:** `meta.shots_to` (Understat stopped on 1 Nov 2026) and `meta.espn_pending`; validate.py warns on both.
- **Not yet:** chance creation style (assists are named, not id'd, in Understat rows) and through-ball/cross-fed
  shots wait for `lastAction` (cache v3, once Understat is back).
