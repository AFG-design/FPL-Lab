"""FL-199: Pre-deadline team-news collector (write-once history/team_news_gw{N}.json).

Collects free, timestamped pre-deadline team-news metadata before each gameweek deadline so a
later minutes/team-news reader can be backtested without hindsight:
  1. Official FPL API (`bootstrap-static`): players with non-empty `news` or non-'a' `status`.
  2. Public RSS syndication metadata (headlines, RSS summary snippet, link, published date)
     from BBC Sport Premier League and The Guardian Football Premier League RSS feeds,
     filtered to team-news / injury / press-conference items (never scrapes full articles).

Write-once / causal guarantees (AGENTS.md P0):
  - Never writes to `history/team_news_gw{N}.json` at or after the GW deadline (`now >= deadline`).
  - Appends checkpoint snapshots (`72h`, `24h`, `3h` before deadline) without overwriting or
    deleting any previously recorded snapshot.
  - Uses atomic temp-file + `os.replace` writes.
  - Records explicit per-source `ok` / `error` status (no silent fallback).
"""
import datetime as dt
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

# Checkpoints in hours before the GW deadline (same cadence as odds.py / odds_players.py)
CHECKPOINTS_H = (72, 24, 3)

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


def _fetch_bytes(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 fpl-lab/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def parse_rss_items(xml_bytes, source_name, filter_news=True):
    """Parse RSS 2.0 XML into compact team-news metadata dicts (title, summary, link, published)."""
    root = ET.fromstring(xml_bytes)
    items = []
    for item in root.findall(".//item"):
        title = _strip_html(item.findtext("title") or "")
        desc = _strip_html(item.findtext("description") or "")
        link = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        if not title:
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


def extract_fpl_news(boot):
    """Extract players with active news text or non-available status from bootstrap-static."""
    teams = {t["id"]: t["short_name"] for t in (boot.get("teams") or [])}
    out = []
    for e in boot.get("elements") or []:
        news = (e.get("news") or "").strip()
        st = e.get("status") or "a"
        ch = e.get("chance_of_playing_next_round")
        if news or st != "a" or (ch is not None and ch < 100):
            out.append({
                "id": e["id"],
                "name": e.get("web_name", ""),
                "team": teams.get(e.get("team"), str(e.get("team", ""))),
                "status": st,
                "chance": ch,
                "news": news,
                "news_added": e.get("news_added"),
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
    """Return checkpoint label ('72h', '24h', '3h') if due and not yet recorded, else None."""
    if hours_left <= 0:
        return None
    for h in CHECKPOINTS_H:
        lbl = f"{h}h"
        if hours_left <= h and lbl not in recorded_labels:
            return lbl
    return None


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


def collect(history_dir=HISTORY, now=None, fetch_boot=None, fetch_rss=None, force=False):
    """Collect a pre-deadline team-news snapshot if due. Returns path written or None."""
    now = now or dt.datetime.now(dt.timezone.utc)
    fetch_boot = fetch_boot or (lambda: json.loads(_fetch_bytes(FPL_BOOT)))
    fetch_rss = fetch_rss or (lambda url: _fetch_bytes(url))

    boot = fetch_boot()
    nxt = next_gw_event(boot, now)
    if nxt is None:
        print("team_news: no upcoming gameweek deadline; nothing to collect")
        return None
    gw, deadline, deadline_iso = nxt
    hours_left = (deadline - now).total_seconds() / 3600.0
    if hours_left <= 0:
        print(f"team_news: GW{gw} deadline already passed; refusing to write")
        return None

    path = os.path.join(history_dir, f"team_news_gw{gw}.json")
    existing = None
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            existing = json.load(fh)
        # Write-once guard: never touch a file whose recorded deadline has passed
        if existing.get("deadline") and _parse_iso(existing["deadline"]) <= now:
            print(f"team_news: GW{gw} file frozen (deadline passed); leaving untouched")
            return None

    recorded = {s.get("checkpoint") for s in (existing or {}).get("snapshots", [])}
    cp = due_checkpoint(hours_left, recorded)
    if cp is None and not force:
        print(f"team_news: GW{gw} ({hours_left:.1f}h to deadline) no new checkpoint due (have {sorted(recorded)})")
        return None
    if cp is None:
        cp = f"manual_{int(round(hours_left))}h"

    fpl_items = extract_fpl_news(boot)
    sources = {"fpl": {"ok": True, "count": len(fpl_items)}}
    rss_items = []
    for name, url in RSS_FEEDS.items():
        try:
            raw = fetch_rss(url)
            parsed = parse_rss_items(raw, name, filter_news=True)
            rss_items.extend(parsed)
            sources[name] = {"ok": True, "count": len(parsed)}
        except Exception as exc:
            sources[name] = {"ok": False, "count": 0, "error": str(exc)}

    snap = {
        "checkpoint": cp,
        "collected_at": now.isoformat().replace("+00:00", "Z"),
        "hours_to_deadline": round(hours_left, 2),
        "sources": sources,
        "fpl_news": fpl_items,
        "rss_items": rss_items,
    }
    doc = {
        "gw": gw,
        "deadline": deadline_iso,
        "snapshots": list((existing or {}).get("snapshots", [])) + [snap],
    }
    _atomic_write_json(path, doc)
    print(f"team_news: saved GW{gw} checkpoint {cp} ({len(fpl_items)} FPL, {len(rss_items)} RSS) -> {path}")
    return path


def main():
    force = "--force" in sys.argv[1:]
    collect(force=force)


if __name__ == "__main__":
    main()
