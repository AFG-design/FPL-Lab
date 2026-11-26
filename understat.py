#!/usr/bin/env python3
"""Shots, shots in the box and big chances from Understat, matched to FPL players.

Understat's per-shot data has pitch location and xG. We count:
  shots in the box  - X >= 0.843 and 0.204 <= Y <= 0.796 (the penalty area, as pitch fractions)
  big chances       - shots worth 0.3 xG or more (close to Opta's definition, which averages ~0.38 xG)
  chances created   - shots a player assisted; big chances created likewise. Shot rows name the assister only
                      (no id), so these are tallied per club + name and looked up through the player's own
                      club(s), whether or not he has taken a shot himself (see created_counts)
Finished matches are cached in understat/shots.json, so each run only downloads new games.
Writes understat/fpl_players.json keyed by FPL element id.

Data pipeline (Tactical Engine T-05), for the Style-of-Play Matchup Engine and Role-Shift Detector:
  understat/shots.json       cache v3. Each shot row is the v2 row [player_id, player, X, Y, xG, result, situation,
                             assister, h/a, shotType] + [shot_id, minute, lastAction]; match_id is the key, season the
                             file's. Matches cached before v3 (10-field rows) are re-fetched REFETCH_PER_RUN per run.
  understat/shots_<YYYY>.json  past seasons, same schema, from --backfill (manual workflow only)
  understat/ppda.json        PPDA (opponent passes per defensive action) and OPPDA (ours per theirs), per team per match
                             and season totals (sum of passes / sum of actions, not a mean of ratios)
  understat/id_map.json      Understat player id -> FPL id for this season (auto or understat_overrides.json), plus
                             every unmatched active player with the reason, for review
Missing / late / ambiguous data (never a silent default):
  - Understat unreachable or sending a non-data page (its "come back soon" page): nothing is overwritten; the error
    goes into fpl_players.json meta.error (Data health) and the run exits 1 (Refresh shows an Actions warning).
  - A match whose shot rows are incomplete (no id, minute, lastAction, X/Y/xG...) is not stored; a re-fetched match
    with fewer shots than cached keeps the cached rows. Either counts in meta.error and exits 1.
  - More than UNMAPPED_MAX_PCT of active Understat players (minutes > 0, club in FPL) without an FPL id: the mapping
    and fpl_players.json are not replaced (previous kept), meta.error set, exit 1.
  - PPDA: a team-history row that can't be joined to a match (team title + kickoff) keeps match_id None and counts in
    ppda.json meta; no team data at all is an error (exit 1, previous ppda.json kept).
Usage: python3 understat.py [SEASON] [--dry-run]         incremental (Refresh)
       python3 understat.py --backfill 2025 [--max N]    past season, resumable (Backfill Understat workflow)
"""
import argparse, gzip, json, os, re, sys, tempfile, time, unicodedata, urllib.request, difflib
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.join(HERE, "understat")
SEASON = None   # set by main() from its arguments, or the current FPL season
UA = {"User-Agent": "Mozilla/5.0 fpl-lab", "X-Requested-With": "XMLHttpRequest", "Accept-Encoding": "gzip"}
US_TO_FPL = {"BRI": "BHA", "FLH": "FUL", "LED": "LEE", "NOT": "NFO"}   # Understat code -> FPL short name
CACHE_V = 3
REFETCH_PER_RUN = 15      # pre-v3 matches re-fetched per incremental run (89 cached -> done in about 6 hourly runs)
UNMAPPED_MAX_PCT = 5.0    # above this share of active Understat players unmapped, the mapping is not replaced
BACKFILL_SAVE_EVERY = 25  # a backfill saves its progress this often, so a stopped run resumes where it was


# ---- match Understat players to FPL elements (team + name similarity)
PARTICLES = {"van", "von", "de", "da", "das", "do", "dos", "di", "del", "della", "der", "den", "la", "le", "el", "al", "ten", "ter"}


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", "", s).strip()


def first_surname(second_name):
    """First word of the FPL surname that isn't a particle: 'Raya Martín' -> raya, 'van Dijk' -> dijk.
    Not the last word, which for Spanish and Portuguese names is the mother's surname."""
    words = [w for w in norm(second_name).split() if w not in PARTICLES]
    return words[0] if words else ""


def score(p, e):
    un = norm(p["player_name"])
    options = [norm(f'{e["first_name"]} {e["second_name"]}'), norm(e["web_name"]), norm(e["second_name"]), norm(e.get("known_name") or "")]
    sc = max(difflib.SequenceMatcher(None, un, o).ratio() for o in options if o)
    # his (first) surname in the Understat name is a strong signal
    fs = first_surname(e["second_name"])
    if fs and fs in un.split():
        sc = max(sc, 0.86)
    if norm(e["web_name"]) and norm(e["web_name"]) in un.split():
        sc = max(sc, 0.84)
    # break ties with minutes played
    return sc + 0.02 * (1 - min(1, abs(e["minutes"] - int(p["time"])) / 300))


def match_players(us_players, by_team, title_to_fpl, overrides=None, cutoff=0.72, margin=0.02):
    """One-to-one Understat id -> (FPL id, score). Manual overrides ({us_id: fpl_id}) first; then every
    Understat player's best FPL candidate on his club(s), best scores first, each FPL id used once. A match is
    rejected when the runner-up candidate scores within `margin` of the best (too close to call).
    Returns (mapping, rejected {us_id: reason})."""
    mapping, rejected, used = {}, {}, set()
    for upid, fid in (overrides or {}).items():
        if upid in us_players and fid not in used:
            mapping[upid] = (fid, 1.0); used.add(fid)
    best = []
    for upid, p in us_players.items():
        if upid in mapping:
            continue
        # Understat lists a player's team title(s), "A,B" after a mid-season move; FPL has the current club
        titles = [x.strip() for x in p["team_title"].split(",")]
        cands = {e["id"]: e for x in titles for e in by_team.get(title_to_fpl.get(x), [])}
        if not cands:
            continue
        sc = sorted(((score(p, e), fid) for fid, e in cands.items()), reverse=True)
        if sc[0][0] < cutoff:
            continue
        if len(sc) > 1 and sc[0][0] - sc[1][0] < margin:
            rejected[upid] = f"too close: FPL {sc[0][1]} {sc[0][0]:.3f} vs {sc[1][1]} {sc[1][0]:.3f}"
            continue
        best.append((sc[0][0], upid, sc[0][1]))
    for s_, upid, fid in sorted(best, reverse=True):
        if fid in used:
            rejected[upid] = f"FPL {fid} already matched to a better-scoring Understat player"
            continue
        mapping[upid] = (fid, round(s_, 2)); used.add(fid)
    return mapping, rejected


# ---- chances created: shots a player assisted, tallied from the shot rows
CREATED = ("cc", "bcc", "cc_4", "bcc_4")


def created_counts(per, codes, name):
    """A player's chances created (cc, bcc and the last-4-gameweek pair), summed over every club he has played
    for this season. `per` holds the shot-row tallies under ("a", Understat club code, assister name): a shot row
    names the assister but carries no id for him, so club + name is the only key there is. `codes` are the
    Understat short codes of his club(s), from his own player record, NOT from his shots: looking the club up
    through his shots is what left every player who never shot with 0 created (audit B9).
    Missing input: a club/name pair with no tally adds nothing, so a player who created nothing gets real zeros.
    A club listed twice is counted once."""
    tot = dict.fromkeys(CREATED, 0)
    for code in dict.fromkeys(codes):
        a = per.get(("a", code, name)) or {}
        for k in CREATED:
            tot[k] += int(a.get(k, 0))
    return tot


def player_codes(p, title_to_code):
    """(Understat short codes of a player's club(s), team titles with no code). `team_title` is "A,B" after a
    mid-season move. A title with no short code should not happen (codes come from the same league feed); it
    contributes nothing and is returned so the caller can print it rather than drop it quietly."""
    titles = [x.strip() for x in p["team_title"].split(",") if x.strip()]
    return [title_to_code[t] for t in titles if t in title_to_code], [t for t in titles if t not in title_to_code]


def shared_creator_keys(us_players, title_to_code):
    """{(club code, player_name): [Understat ids]} for every club/name pair held by more than one Understat
    player (all of them, matched to FPL or not). Shot rows cannot tell such players apart, so their created
    tally is shared. Ambiguous input, and how it is handled: NEITHER player is given the tally (see main):
    crediting both would double-count and put a believable but wrong number on two players, while splitting it
    would be a guess. Zeros with key passes on the board are at least visibly wrong: the pair is printed, counted
    in meta["cc_ambiguous"] and in meta["kp_no_cc"], and validate.py warns on the Health page."""
    holders = defaultdict(list)
    for upid, p in us_players.items():
        for code in dict.fromkeys(player_codes(p, title_to_code)[0]):
            holders[(code, p["player_name"])].append(upid)
    return {k: sorted(v) for k, v in holders.items() if len(v) > 1}


LAST_FETCH_ERROR = None


def fetch(url, referer):
    """JSON from Understat, or None after 4 tries. Understat answers an outage with a 200 HTML page ("We will come
    back soon"), which is not JSON: that is a failure, recorded in LAST_FETCH_ERROR, never parsed as empty data."""
    global LAST_FETCH_ERROR
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers=dict(UA, Referer=referer))
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip" or raw[:2] == b"\x1f\x8b":
                    raw = gzip.decompress(raw)
                if raw.lstrip()[:1] not in (b"{", b"["):
                    title = re.search(rb"<title>([^<]*)</title>", raw[:6000])
                    raise ValueError("Understat maintenance page ('We will come back soon')" if b"come back soon" in raw
                                     else f"not JSON ({(title.group(1).decode('utf-8', 'replace') if title else 'empty or non-HTML')})")
                return json.loads(raw)
        except Exception as exc:
            LAST_FETCH_ERROR = f"{url.split('understat.com')[-1]}: {exc}"[:240]
            time.sleep(2 + 3 * i)
    return None


def save_json(path, obj):
    """Write atomically (temp file + rename), so a stopped run never leaves a half-written file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(obj, f, separators=(",", ":"))
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


# ---- shot rows (cache v3)
V2_LEN, V3_LEN = 10, 13
SHOT_COLUMNS = ["player_id", "player", "X", "Y", "xG", "result", "situation", "assister", "h_a", "shotType",
                "shot_id", "minute", "lastAction"]


def shot_row(s, side):
    """One Understat shot as a v3 row. Raises (KeyError/TypeError/ValueError) when a required field is missing, so
    the caller drops the whole match rather than storing a partial one."""
    for k in ("id", "minute", "player_id", "X", "Y", "xG", "result", "situation", "lastAction"):
        if s.get(k) is None:
            raise KeyError(f"shot missing {k}")
    return [int(s["player_id"]), s.get("player") or "", float(s["X"]), float(s["Y"]), round(float(s["xG"]), 4),
            s["result"], s["situation"], s.get("player_assisted") or "", side, s.get("shotType") or "",
            int(s["id"]), int(s["minute"]), str(s["lastAction"])]


def match_shots(d):
    """v3 rows for a getMatchData response, deduplicated by shot id (re-running never doubles a shot)."""
    rows, seen = [], set()
    for side in ("h", "a"):
        for s in (d.get("shots") or {}).get(side) or []:
            r = shot_row(s, side)
            if r[10] not in seen:
                seen.add(r[10])
                rows.append(r)
    return rows


def row_problems(row):
    """Why a cached shot row breaks the schema ([] when fine). v2 rows (10 fields) are valid but await re-fetch."""
    if not isinstance(row, list) or len(row) not in (V2_LEN, V3_LEN):
        return [f"row has {len(row) if isinstance(row, list) else type(row).__name__} fields"]
    out = []
    if not isinstance(row[0], int):
        out.append("player_id")
    for i, k in ((2, "X"), (3, "Y"), (4, "xG")):
        if not isinstance(row[i], (int, float)) or not (0 <= row[i] <= 1.0001):
            out.append(k)
    if not row[5] or not row[6] or row[8] not in ("h", "a"):
        out.append("result/situation/h_a")
    if len(row) == V3_LEN and (not isinstance(row[10], int) or not isinstance(row[11], int)
                               or not (0 <= row[11] <= 130) or not isinstance(row[12], str)):
        out.append("shot_id/minute/lastAction")
    return out


def cache_problems(cache, prev=None):
    """Schema and row-count gate for a shot cache before it is written: every row valid, shot ids unique per match,
    and (against the previous file) no match dropped and no match losing shots."""
    errs = []
    for mid, m in (cache.get("matches") or {}).items():
        for k in ("date", "h", "a", "shots"):
            if k not in m:
                errs.append(f"match {mid}: no {k}")
        ids = [r[10] for r in m.get("shots") or [] if isinstance(r, list) and len(r) == V3_LEN]
        if len(ids) != len(set(ids)):
            errs.append(f"match {mid}: duplicate shot ids")
        for r in m.get("shots") or []:
            for why in row_problems(r):
                errs.append(f"match {mid}: bad {why}")
                break
    for mid, m in ((prev or {}).get("matches") or {}).items():
        new = (cache.get("matches") or {}).get(mid)
        if new is None:
            errs.append(f"match {mid} dropped")
        elif len(new.get("shots") or []) < len(m.get("shots") or []):
            errs.append(f"match {mid} lost shots ({len(m['shots'])} -> {len(new['shots'])})")
    return errs[:20]


def update_matches(cache, todo, refetch, fetch_one):
    """Fetch new finished matches and re-fetch pre-v3 ones into cache (in place). fetch_one(match_id) -> response or
    None. Returns (new_count, refetched_count, problems). A response with bad rows is not stored; a re-fetch with
    fewer shots than cached keeps the cached rows."""
    problems, added, redone = [], 0, 0
    for m, is_refetch in [(m, False) for m in todo] + [(m, True) for m in refetch]:
        d = fetch_one(m["id"])
        if not d:
            problems.append(f"match {m['id']}: no data ({LAST_FETCH_ERROR})")
            continue
        try:
            shots = match_shots(d)
        except (KeyError, TypeError, ValueError) as exc:
            problems.append(f"match {m['id']}: incomplete shot rows ({exc})")
            continue
        old = cache["matches"].get(m["id"])
        if is_refetch and old and len(shots) < len(old["shots"]):
            problems.append(f"match {m['id']}: re-fetch has {len(shots)} shots, cached {len(old['shots'])}; kept cached")
            continue
        cache["matches"][m["id"]] = {"date": m["datetime"][:10], "h": m["h"]["short_title"], "a": m["a"]["short_title"],
                                     "shots": shots}
        redone += is_refetch
        added += not is_refetch
    return added, redone, problems


# ---- PPDA / OPPDA from Understat team histories
def ppda_season(league, title_to_fpl):
    """Per team (Understat title): each match's PPDA (opponent passes / our defensive actions in their 60%) and OPPDA
    (our passes / their actions), plus season totals as sum over sum. Joined to match ids by team title + kickoff.
    Returns (teams, unjoined) or raises ValueError when the league data has no team histories."""
    teams = league.get("teams")
    if not isinstance(teams, dict) or not teams:
        raise ValueError("league data has no team histories (teams)")
    by_key = {}
    for m in league.get("dates") or []:
        for side, other in (("h", "a"), ("a", "h")):
            by_key[(m[side]["title"], (m.get("datetime") or "")[:16])] = (m["id"], m[other]["title"], side)
    out, unjoined = {}, 0

    def ratio(a, b):
        return round(a / b, 2) if b else None

    for t in teams.values():
        title = t.get("title")
        rows, tot = [], {"pa": 0, "da": 0, "opa": 0, "oda": 0, "deep": 0, "deep_allowed": 0}
        for h in t.get("history") or []:
            pp, pa = h.get("ppda") or {}, h.get("ppda_allowed") or {}
            mid, opp, side = by_key.get((title, (h.get("date") or "")[:16]), (None, None, h.get("h_a")))
            unjoined += mid is None
            att, dfn, oatt, odfn = (int(pp.get("att") or 0), int(pp.get("def") or 0), int(pa.get("att") or 0), int(pa.get("def") or 0))
            tot["pa"] += att; tot["da"] += dfn; tot["opa"] += oatt; tot["oda"] += odfn
            tot["deep"] += int(h.get("deep") or 0); tot["deep_allowed"] += int(h.get("deep_allowed") or 0)
            rows.append({"match_id": mid, "date": (h.get("date") or "")[:10], "opp": opp, "h_a": side,
                         "ppda": ratio(att, dfn), "oppda": ratio(oatt, odfn),
                         "passes_allowed": att, "def_actions": dfn, "passes": oatt, "opp_def_actions": odfn,
                         "deep": int(h.get("deep") or 0), "deep_allowed": int(h.get("deep_allowed") or 0)})
        out[title] = {"fpl_id": title_to_fpl.get(title), "games": len(rows), "matches": rows,
                      "season": {"ppda": ratio(tot["pa"], tot["da"]), "oppda": ratio(tot["opa"], tot["oda"]),
                                 "deep": tot["deep"], "deep_allowed": tot["deep_allowed"]}}
    return out, unjoined


def save_ppda(season, teams, unjoined, dry):
    path = os.path.join(OUTDIR, "ppda.json")
    doc = load_json(path, {"meta": {}, "seasons": {}})
    doc.setdefault("seasons", {})[str(season)] = {"teams": teams, "unjoined": unjoined,
                                                  "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    doc["meta"] = {"seasons": sorted(doc["seasons"]), "built": doc["seasons"][str(season)]["built"]}
    if not dry:
        save_json(path, doc)


# ---- ID mapping table
def active_players(us_players, title_to_fpl):
    """Understat players with minutes whose club(s) FPL lists: the base for the unmapped share."""
    return {u: p for u, p in us_players.items()
            if int(p.get("time") or 0) > 0 and any(x.strip() in title_to_fpl for x in p["team_title"].split(","))}


def id_map_doc(season, us_players, title_to_fpl, mapping, rejected, overrides):
    act = active_players(us_players, title_to_fpl)
    unm = [u for u in act if u not in mapping]
    return {
        "meta": {"season": str(season), "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                 "active": len(act), "mapped": len(mapping), "unmapped": len(unm),
                 "unmapped_pct": round(100.0 * len(unm) / len(act), 2) if act else 0.0},
        "map": {str(u): {"fpl_id": fid, "score": round(sc, 3), "method": "override" if u in overrides else "auto"}
                for u, (fid, sc) in sorted(mapping.items())},
        "unmatched": [{"us_id": u, "name": act[u]["player_name"], "team": act[u]["team_title"], "mins": int(act[u]["time"]),
                       "reason": rejected.get(u, "no FPL player on his club scored above the cutoff")}
                      for u in sorted(unm)],
    }


def record_error(msg, dry):
    """Put a collector error on fpl_players.json (meta.error, shown on Data health) without touching its data."""
    path = os.path.join(OUTDIR, "fpl_players.json")
    doc = load_json(path, None)
    print("understat: " + msg)
    if doc and not dry:
        doc.setdefault("meta", {})["error"] = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "message": msg[:400]}
        save_json(path, doc)


def fpl(path):
    req = urllib.request.Request("https://fantasy.premierleague.com/api" + path, headers={"User-Agent": "Mozilla/5.0 fpl-lab"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def parse_args(argv):
    ap = argparse.ArgumentParser(description="Understat shots, PPDA and FPL id mapping")
    ap.add_argument("season", nargs="?", help="season start year (default: the current FPL season)")
    ap.add_argument("--dry-run", action="store_true", help="fetch and check everything, write nothing")
    ap.add_argument("--backfill", metavar="YEAR", help="fetch a past season into understat/shots_<YEAR>.json")
    ap.add_argument("--max", type=int, default=400, help="backfill: most matches fetched this run")
    return ap.parse_args(argv)


def league_maps(league, fpl_teams):
    title_to_fpl, title_to_code = {}, {}
    for m in league["dates"]:
        for side in ("h", "a"):
            title_to_code[m[side]["title"]] = m[side]["short_title"]
            code = US_TO_FPL.get(m[side]["short_title"], m[side]["short_title"])
            if code in fpl_teams:
                title_to_fpl[m[side]["title"]] = fpl_teams[code]
    return title_to_fpl, title_to_code


def get_league(season):
    league = fetch(f"https://understat.com/getLeagueData/EPL/{season}", f"https://understat.com/league/EPL/{season}")
    if league and not (isinstance(league.get("dates"), list) and isinstance(league.get("players"), list)):
        return None, "league data has no dates/players (format changed?)"
    return league, None if league else (LAST_FETCH_ERROR or "no response")


def fetch_match(mid):
    return fetch(f"https://understat.com/getMatchData/{mid}", f"https://understat.com/match/{mid}")


def backfill(season, args, boot):
    """A past season into understat/shots_<season>.json (resumable, at most --max matches a run) and its PPDA into
    ppda.json. Exit 1 when anything failed, so the manual workflow goes red; saved progress is kept either way."""
    cur = min(e["deadline_time"] for e in boot["events"])[:4]
    if str(season) >= cur:
        print(f"understat: --backfill is for past seasons; {season} is the current one (Refresh keeps it)")
        return 2
    league, err = get_league(season)
    if not league:
        print(f"understat: backfill {season} failed: {err}")
        return 1
    path = os.path.join(OUTDIR, f"shots_{season}.json")
    prev = load_json(path, {"season": str(season), "v": CACHE_V, "matches": {}})
    cache = json.loads(json.dumps(prev))
    done = [m for m in league["dates"] if m.get("isResult")]
    todo = [m for m in done if m["id"] not in cache["matches"]][:max(0, args.max)]
    problems = []
    for i in range(0, len(todo), BACKFILL_SAVE_EVERY):
        _, _, p = update_matches(cache, todo[i:i + BACKFILL_SAVE_EVERY], [], lambda mid: (time.sleep(0.6), fetch_match(mid))[1])
        problems += p
        cache["complete"] = len(cache["matches"]) >= len(done)
        errs = cache_problems(cache, prev)
        if errs:
            print("understat: backfill refused to write:", "; ".join(errs))
            return 1
        if not args.dry_run:
            save_json(path, cache)
        prev = json.loads(json.dumps(cache))
        print(f"understat: backfill {season}: {len(cache['matches'])}/{len(done)} matches")
    fpl_teams = {t["short_name"]: t["id"] for t in boot["teams"]}
    title_to_fpl, _ = league_maps(league, fpl_teams)
    try:
        teams, unjoined = ppda_season(league, title_to_fpl)
        save_ppda(season, teams, unjoined, args.dry_run)
    except ValueError as exc:
        problems.append(f"PPDA: {exc}")
    for p in problems:
        print("understat:", p)
    return 1 if problems else 0


def main(argv=None):
    global SEASON
    args = parse_args(argv if argv is not None else [])
    boot = fpl("/bootstrap-static/")
    if args.backfill:
        return backfill(args.backfill, args, boot)
    fixtures = fpl("/fixtures/")
    if args.season:
        SEASON = args.season
    if not SEASON:
        first = min(e["deadline_time"] for e in boot["events"])
        SEASON = first[:4]
    league, err = get_league(SEASON)
    if not league:
        record_error(f"Understat unavailable, previous data kept: {err}", args.dry_run)
        return 1

    os.makedirs(OUTDIR, exist_ok=True)
    cache_path = os.path.join(OUTDIR, "shots.json")
    prev = load_json(cache_path, {})
    if prev.get("season") != SEASON or prev.get("v") not in (2, CACHE_V):
        prev = {"season": SEASON, "v": CACHE_V, "matches": {}}
    cache = json.loads(json.dumps(prev))
    cache["v"] = CACHE_V   # v2 matches stay valid (10-field rows) until re-fetched

    done = [m for m in league["dates"] if m.get("isResult")]
    new = [m for m in done if m["id"] not in cache["matches"]]
    refetch = [m for m in done if m["id"] in cache["matches"]
               and any(len(r) == V2_LEN for r in cache["matches"][m["id"]]["shots"])][:REFETCH_PER_RUN]
    _, redone, problems = update_matches(cache, new, refetch, lambda mid: (time.sleep(0.4), fetch_match(mid))[1])
    errs = cache_problems(cache, prev)
    if errs:
        problems.append("shot cache not written: " + "; ".join(errs))
        cache = prev
    elif not args.dry_run:
        save_json(cache_path, cache)

    # ---- map Understat matches to FPL gameweeks (by teams and date)
    fpl_teams = {t["short_name"]: t["id"] for t in boot["teams"]}
    fx_by = {}
    for f in fixtures:
        if f["event"] and f["kickoff_time"]:
            fx_by[(f["team_h"], f["team_a"])] = f["event"]
    gw_of = {}
    for mid, m in cache["matches"].items():
        h = fpl_teams.get(US_TO_FPL.get(m["h"], m["h"])); a = fpl_teams.get(US_TO_FPL.get(m["a"], m["a"]))
        gw_of[mid] = fx_by.get((h, a))
    cur_gw = max([e["id"] for e in boot["events"] if e["finished"]] or [0])

    # ---- per Understat player: season and last-4-GW counts
    def in_box(x, y):
        return x >= 0.843 and 0.204 <= y <= 0.796


    per = defaultdict(lambda: defaultdict(float))
    SET = {"FromCorner", "SetPiece", "DirectFreekick"}
    team_sp = defaultdict(lambda: defaultdict(float))   # FPL team id -> sp_for/sp_against/op_for/op_against/games
    for mid, m in cache["matches"].items():
        g = gw_of.get(mid)
        recent = g is not None and g > cur_gw - 4
        tids = {side: fpl_teams.get(US_TO_FPL.get(m[side], m[side])) for side in ("h", "a")}
        for side in ("h", "a"):
            team_sp[tids[side]]["games"] += 1
        for pid, pname, x, y, xg, res, sit, assister, side, stype in (r[:V2_LEN] for r in m["shots"]):
            team = m[side]
            other = "a" if side == "h" else "h"
            kind = "sp" if sit in SET else ("pen" if sit == "Penalty" else "op")
            team_sp[tids[side]][kind + "_for"] += xg
            team_sp[tids[other]][kind + "_against"] += xg
            per[pid][kind + "_xg"] += xg
            per[pid][kind + "_shots"] += 1
            if stype == "Head":
                per[pid]["headers"] += 1
                per[pid]["head_xg"] += xg
                if sit in SET:
                    per[pid]["sp_headers"] += 1
            for key, add in (("shots", 1), ("sib", in_box(x, y)), ("bc", xg >= 0.3), ("bc_scored", xg >= 0.3 and res == "Goal"),
                             ("npxg", xg if sit != "Penalty" else 0), ("headers", 0)):
                per[pid][key] += add
                if recent:
                    per[pid][key + "_4"] += add
            if assister:
                per[("a", team, assister)]["cc"] += 1
                per[("a", team, assister)]["bcc"] += xg >= 0.3
                if recent:
                    per[("a", team, assister)]["cc_4"] += 1
                    per[("a", team, assister)]["bcc_4"] += xg >= 0.3

    els = boot["elements"]
    by_team = defaultdict(list)
    for e in els:
        by_team[e["team"]].append(e)
    us_players = {int(p["id"]): p for p in league["players"]}
    # Understat team title -> FPL team id, via Understat's own short codes; title -> Understat short code, as used
    # in the shot cache (m["h"], m["a"])
    title_to_fpl, title_to_code = league_maps(league, fpl_teams)
    try:
        overrides = {int(k): int(v) for k, v in json.load(open(os.path.join(HERE, "understat_overrides.json"))).items()
                     if not k.startswith("_")}
    except FileNotFoundError:
        overrides = {}
    mapping, rejected = match_players(us_players, by_team, title_to_fpl, overrides)
    for upid, why in rejected.items():
        print("Understat not matched:", us_players[upid]["player_name"], why)

    # Chances created are looked up by the player's own club(s) and name, so a player with no shots still gets
    # his (B9). Two Understat players sharing a club and a name get none of the shared tally: see
    # shared_creator_keys for why. A team title with no short code contributes nothing and is printed.
    shared = shared_creator_keys(us_players, title_to_code)
    for (code, nm), ids in shared.items():
        print(f"Understat chances created ambiguous: {nm} ({code}) is Understat ids {ids}; none of them is credited")
    shared_ids = {i for ids in shared.values() for i in ids}
    no_code = sorted({t for p in us_players.values() for t in player_codes(p, title_to_code)[1]})
    for t in no_code:
        print(f"Understat team title with no short code: {t!r}; its players' chances created are not counted")

    out = {}
    for upid, (eid, sc) in mapping.items():
        p = us_players[upid]
        c = per.get(upid, {})
        a = created_counts(per, [] if upid in shared_ids else player_codes(p, title_to_code)[0], p["player_name"])
        mins = int(p["time"])
        out[str(eid)] = {
            "us_id": upid, "match": sc, "mins": mins, "games": int(p["games"]), "upos": p.get("position", ""),
            "shots": int(p["shots"]), "kp": int(p["key_passes"]), "npxg": round(float(p["npxG"]), 2),
            "xgchain": round(float(p["xGChain"]), 2), "xgbuildup": round(float(p["xGBuildup"]), 2),
            "sib": int(c.get("sib", 0)), "bc": int(c.get("bc", 0)), "bc_scored": int(c.get("bc_scored", 0)),
            "cc": a["cc"], "bcc": a["bcc"],
            "shots_4": int(c.get("shots_4", 0)), "sib_4": int(c.get("sib_4", 0)), "bc_4": int(c.get("bc_4", 0)),
            "cc_4": a["cc_4"], "bcc_4": a["bcc_4"],
            "op_xg": round(c.get("op_xg", 0), 2), "sp_xg": round(c.get("sp_xg", 0), 2), "pen_xg": round(c.get("pen_xg", 0), 2),
            "sp_shots": int(c.get("sp_shots", 0)), "pen_shots": int(c.get("pen_shots", 0)),
            "headers": int(c.get("headers", 0)), "head_xg": round(c.get("head_xg", 0), 2), "sp_headers": int(c.get("sp_headers", 0)),
        }
    meta = {"season": SEASON, "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "matches": len(cache["matches"]),
            "new_matches": len(new), "players": len(out), "unmatched": len(us_players) - len(mapping), "last4_from_gw": cur_gw - 3,
            "overrides": len(overrides), "rejected": len(rejected),
            # health figures for chances created (validate.py warns on both): matched players left without the
            # tally because they share a club and name, team titles with no short code, and matched players with
            # 3+ Understat key passes but no chance created in the shot rows (the two should broadly agree)
            "cc_ambiguous": sum(1 for upid in mapping if upid in shared_ids), "cc_no_code": len(no_code),
            "kp_no_cc": sum(1 for r in out.values() if r["kp"] >= 3 and r["cc"] == 0)}
    teams_out = {str(t): {k: round(v, 2) for k, v in d.items()} for t, d in team_sp.items() if t}

    # PPDA / OPPDA (T-05): keeps the previous ppda.json when Understat sends no team histories
    try:
        ppda_teams, unjoined = ppda_season(league, title_to_fpl)
        save_ppda(SEASON, ppda_teams, unjoined, args.dry_run)
        meta["ppda_teams"] = len(ppda_teams)
        if unjoined:
            print(f"understat: PPDA rows not joined to a match: {unjoined}")
    except ValueError as exc:
        problems.append(f"PPDA not updated: {exc}")

    idm = id_map_doc(SEASON, us_players, title_to_fpl, mapping, rejected, overrides)
    for u in idm["unmatched"]:
        print(f"Understat unmatched: {u['name']} ({u['team']}, {u['mins']}'): {u['reason']}")
    meta.update({"unmapped_pct": idm["meta"]["unmapped_pct"], "refetched": redone,
                 "needs_refetch": sum(1 for m in cache["matches"].values() if any(len(r) == V2_LEN for r in m["shots"]))})
    write_players = True
    if idm["meta"]["unmapped_pct"] > UNMAPPED_MAX_PCT:
        problems.append(f"{idm['meta']['unmapped']} of {idm['meta']['active']} active Understat players "
                        f"({idm['meta']['unmapped_pct']}%) have no FPL id (limit {UNMAPPED_MAX_PCT}%): mapping and "
                        f"fpl_players.json not replaced; see the unmatched list above")
        write_players = False
    meta["error"] = {"at": meta["built"], "message": "; ".join(problems)[:400]} if problems else None
    if args.dry_run:
        print("understat: dry run, nothing written")
    elif write_players:
        save_json(os.path.join(OUTDIR, "id_map.json"), idm)
        save_json(os.path.join(OUTDIR, "fpl_players.json"), {"meta": meta, "players": out, "teams": teams_out})
    else:
        record_error(meta["error"]["message"], False)
    print(meta)
    for p in problems:
        print("understat:", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
