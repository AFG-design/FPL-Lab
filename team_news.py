"""FL-199: Pre-deadline team-news collector (write-once history/team_news_gw{N}.json).

Collects free, timestamped pre-deadline team-news metadata before each gameweek deadline so a
later minutes/team-news reader can be backtested without hindsight:
  1. Official FPL API (`bootstrap-static`): players with non-empty `news` or non-'a' `status`.
  2. Public RSS syndication metadata (headlines, RSS summary snippet, link, published date)
     from BBC Sport Premier League and The Guardian Football Premier League RSS feeds,
     filtered to team-news / injury / press-conference items (never scrapes full articles).

Write-once, concurrency & causal guarantees (AGENTS.md P0):
  - Never writes to `history/team_news_gw{N}.json` at or after the GW deadline (`now >= deadline`),
    re-checked both before fetching and after all fetches finish (prevents deadline-straddling leaks).
  - Filters out any individual FPL `news_added` or RSS `pubDate` timestamp at or after the deadline.
  - Uses an OS advisory file lock (in the system temp dir, never inside `history/`) and re-reads
    existing on-disk snapshots inside the lock before appending, so concurrent runs cannot erase
    earlier snapshots.
  - Uses atomic temp-file + `os.replace` writes.
  - Records explicit per-source `ok` / `error` status (no silent fallback).
"""
import contextlib
import datetime as dt
import email.utils
import fcntl
import hashlib
import json
import os
import re
import sys
import tempfile
import urllib.request
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
HISTORY = os.path.join(HERE, "history")
FPL_BOOT = "https://fantasy.premierleague.com/api/bootstrap-static/"

RSS_FEEDS = {
    "bbc_rss": "https://feeds.bbci.co.uk/sport/football/premier-league/rss.xml",
    "guardian_rss": "https://www.theguardian.com/football/premierleague/rss",
}

# Checkpoints in hours before the GW deadline (tightest matching window wins: <=3h -> 3h, <=24h -> 24h, <=72h -> 72h)
CHECKPOINTS_H = (3, 24, 72)

NEWS_RE = re.compile(
    r"\b(team news|injur\w*|press conference|fitness|doubt\w*|return\w*|ruled out|"
    r"sidelined|suspend\w*|available|line-?up|training|hamstring|knee|ankle|"
    r"illness|knock|calf|groin|thigh|shoulder|concussion|ban|banned|miss\w*)\b",
    re.IGNORECASE,
)
TAG_RE = re.compile(r"<[^>]+>")


def _strip_html(text):
    return " ".join(TAG_RE.sub(" ", text or "").split())


def _parse_iso(ts):
    return dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))


def _parse_rss_date(pub):
    if not pub:
        return None
    try:
        d = email.utils.parsedate_to_datetime(pub)
        return d if d.tzinfo is not None else d.replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError):
        return None


def _fetch_bytes(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 fpl-lab/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def parse_rss_items(xml_bytes, source_name, filter_news=True, deadline=None):
    """Parse RSS 2.0 XML into compact team-news metadata dicts (title, summary, link, published).

    When `deadline` (timezone-aware UTC datetime) is given, any item whose parsed `pubDate` is
    at or after `deadline` is excluded so post-deadline news can never enter a snapshot.
    """
    root = ET.fromstring(xml_bytes)
    items = []
    for item in root.findall(".//item"):
        title = _strip_html(item.findtext("title") or "")
        desc = _strip_html(item.findtext("description") or "")
        link = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        if not title:
            continue
        if deadline is not None:
            pub_dt = _parse_rss_date(pub)
            if pub_dt is not None and pub_dt >= deadline:
                continue
        blob = f"{title} {desc}"
        if filter_news and not NEWS_RE.search(blob):
            continue
        items.append({
            "source": source_name,
            "title": title,
            "summary": desc[:400],
            "link": link,
            "published": pub,
        })
    return items


def extract_fpl_news(boot, deadline=None):
    """Extract players with active news text or non-available status from bootstrap-static.

    When `deadline` is given, any player whose `news_added` timestamp is at or after `deadline`
    is excluded so post-deadline edits cannot leak into a pre-deadline snapshot.
    """
    teams = {t["id"]: t["short_name"] for t in (boot.get("teams") or [])}
    out = []
    for e in boot.get("elements") or []:
        news = (e.get("news") or "").strip()
        st = e.get("status") or "a"
        ch = e.get("chance_of_playing_next_round")
        added = e.get("news_added")
        if deadline is not None and added:
            try:
                if _parse_iso(added) >= deadline:
                    continue
            except ValueError:
                pass
        if news or st != "a" or (ch is not None and ch < 100):
            out.append({
                "id": e["id"],
                "name": e.get("web_name", ""),
                "team": teams.get(e.get("team"), str(e.get("team", ""))),
                "status": st,
                "chance": ch,
                "news": news,
                "news_added": added,
            })
    out.sort(key=lambda x: x["id"])
    return out


def next_gw_event(boot, now):
    """Return (gw_id, deadline_dt, deadline_iso) for the next upcoming GW with deadline > now, or None."""
    upcoming = []
    for ev in boot.get("events") or []:
        dl_s = ev.get("deadline_time")
        if not dl_s or ev.get("finished"):
            continue
        dl = _parse_iso(dl_s)
        if dl > now:
            upcoming.append((dl, int(ev["id"]), dl_s))
    if not upcoming:
        return None
    dl, gid, dl_s = min(upcoming, key=lambda x: x[0])
    return gid, dl, dl_s


def due_checkpoint(hours_left, recorded_labels):
    """Return the tightest checkpoint label ('3h', '24h', '72h') due for `hours_left`, or None.

    Example: at 2h before deadline, returns '3h' (never mislabelling it as '72h').
    """
    if hours_left <= 0:
        return None
    for h in sorted(CHECKPOINTS_H):
        if hours_left <= h:
            lbl = f"{h}h"
            return None if lbl in recorded_labels else lbl
    return None


@contextlib.contextmanager
def _file_lock(target_path):
    """Process-safe exclusive lock stored in system temp dir (never pollutes history/)."""
    key = hashlib.sha256(os.path.abspath(target_path).encode("utf-8")).hexdigest()[:16]
    lock_path = os.path.join(tempfile.gettempdir(), f"fpl_lab_team_news_{key}.lock")
    with open(lock_path, "a+", encoding="utf-8") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def _atomic_write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".team_news_", suffix=".json", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, indent=1, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _read_existing(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def collect(history_dir=HISTORY, now=None, fetch_boot=None, fetch_rss=None, force=False, clock=None):
    """Collect a pre-deadline team-news snapshot if due. Returns path written or None.

    `clock`: optional zero-arg callable returning current UTC datetime (used for testing
    deadline-straddling fetches). If `now` is supplied and `clock` is omitted, `clock`
    returns `now`.
    """
    if clock is None:
        clock = (lambda: now) if now is not None else (lambda: dt.datetime.now(dt.timezone.utc))
    started_at = clock()
    fetch_boot = fetch_boot or (lambda: json.loads(_fetch_bytes(FPL_BOOT)))
    fetch_rss = fetch_rss or (lambda url: _fetch_bytes(url))

    boot = fetch_boot()
    nxt = next_gw_event(boot, started_at)
    if nxt is None:
        print("team_news: no upcoming gameweek deadline; nothing to collect")
        return None
    gw, deadline, deadline_iso = nxt
    hours_left_start = (deadline - started_at).total_seconds() / 3600.0
    if hours_left_start <= 0:
        print(f"team_news: GW{gw} deadline already passed; refusing to write")
        return None

    path = os.path.join(history_dir, f"team_news_gw{gw}.json")
    # Quick pre-check before hitting RSS feeds so idle runs make zero RSS requests
    existing_pre = _read_existing(path)
    if existing_pre is not None and existing_pre.get("deadline") and _parse_iso(existing_pre["deadline"]) <= started_at:
        print(f"team_news: GW{gw} file frozen (deadline passed); leaving untouched")
        return None
    recorded_pre = {s.get("checkpoint") for s in (existing_pre or {}).get("snapshots", [])}
    cp_pre = due_checkpoint(hours_left_start, recorded_pre)
    if cp_pre is None and not force:
        print(f"team_news: GW{gw} ({hours_left_start:.1f}h to deadline) no new checkpoint due (have {sorted(recorded_pre)})")
        return None

    # Fetch all external sources outside the lock so the lock is held only for the fast merge+write
    fpl_items = extract_fpl_news(boot, deadline=deadline)
    sources = {"fpl": {"ok": True, "count": len(fpl_items)}}
    rss_items = []
    for name, url in RSS_FEEDS.items():
        try:
            raw = fetch_rss(url)
            parsed = parse_rss_items(raw, name, filter_news=True, deadline=deadline)
            rss_items.extend(parsed)
            sources[name] = {"ok": True, "count": len(parsed)}
        except Exception as exc:
            sources[name] = {"ok": False, "count": 0, "error": str(exc)}

    # Re-check clock AFTER all fetches finish: never save data received at or after the deadline
    finished_at = clock()
    hours_left_end = (deadline - finished_at).total_seconds() / 3600.0
    if finished_at >= deadline:
        print(f"team_news: GW{gw} deadline passed during fetch ({finished_at.isoformat()} >= {deadline_iso}); refusing to write")
        return None

    # Acquire exclusive lock, re-read latest on-disk file, and append without ever losing prior snapshots
    with _file_lock(path):
        existing = _read_existing(path)
        if existing is not None and existing.get("deadline") and _parse_iso(existing["deadline"]) <= finished_at:
            print(f"team_news: GW{gw} file frozen (deadline passed); leaving untouched")
            return None
        prev_snaps = list((existing or {}).get("snapshots", []))
        recorded = {s.get("checkpoint") for s in prev_snaps}
        cp = due_checkpoint(hours_left_end, recorded)
        if cp is None and not force:
            print(f"team_news: GW{gw} checkpoint already recorded by concurrent run (have {sorted(recorded)})")
            return None
        if cp is None:
            base_lbl = f"manual_{int(round(hours_left_end))}h"
            cp = base_lbl
            idx = 2
            while cp in recorded:
                cp = f"{base_lbl}_{idx}"
                idx += 1

        snap = {
            "checkpoint": cp,
            "collected_at": finished_at.isoformat().replace("+00:00", "Z"),
            "hours_to_deadline": round(hours_left_end, 2),
            "sources": sources,
            "fpl_news": fpl_items,
            "rss_items": rss_items,
        }
        doc = {
            "gw": gw,
            "deadline": (existing or {}).get("deadline") or deadline_iso,
            "snapshots": prev_snaps + [snap],
        }
        _atomic_write_json(path, doc)
    print(f"team_news: saved GW{gw} checkpoint {cp} ({len(fpl_items)} FPL, {len(rss_items)} RSS) -> {path}")
    return path


def main():
    force = "--force" in sys.argv[1:]
    collect(force=force)


if __name__ == "__main__":
    main()
