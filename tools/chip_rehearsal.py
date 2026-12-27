"""Chip rehearsal (FL-387): build the site as if a set of chips were open this gameweek, on today's real data and squad.

    python3 tools/chip_rehearsal.py OUT_DIR [SCENARIO ...]     # default: every scenario, two at a time

Only the chip windows, the chips you've played and (for "double") the fixture list are changed, in the answers build.py gets from FPL.
Each scenario is built in its own copy of the repo in OUT_DIR, so site/data.json and history/ here are never touched, and
its site can be opened from OUT_DIR/SCENARIO/site. Prints the Chip Coach's advice for each. Never publish one: they're made up.

  open      the set opens this gameweek (as GW20 will be)
  third     two gameweeks into the set: the Wildcard is weighed too (as GW22)
  after_wc  the Wildcard was played last gameweek, so the Bench Boost should follow it
  double    the set is two gameweeks old and the clubs of your two best attackers play twice this gameweek
  expiring  as many chips left as gameweeks before they expire, so one has to be played
Missing input: no next gameweek, or an FPL request that fails, stops that scenario with its error; the others still run.
"""
import json, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEAM = "8122679"
SCENARIOS = ("open", "third", "after_wc", "double", "expiring")


def rewrite(name, path, data, k, double_clubs=()):
    """FPL's answer for path, changed for scenario name. k: the next gameweek."""
    start = k if name == "open" else k - 2
    stop = k + 3 if name == "expiring" else 38
    if path == "/bootstrap-static/":
        for c in data["chips"]:
            if c["stop_event"] < 38:
                c["stop_event"] = start - 1
            else:
                c["start_event"], c["stop_event"] = start, stop
    elif path.endswith("/history/"):
        for c in data["chips"]:
            c["event"] = min(c["event"], start - 1)      # what you've played belongs to the first set
        if name == "after_wc":
            data["chips"].append({"name": "wildcard", "time": "", "event": k - 1})
    elif path == "/fixtures/" and name == "double":
        for club in double_clubs:                        # bring the club's last fixture forward to this gameweek
            busy = lambda f: {f["team_h"], f["team_a"]} & set(double_clubs)
            f = next(f for f in reversed(data) if club in (f["team_h"], f["team_a"]) and (f["event"] or 0) > k + 4 and len(busy(f)) == 1)
            f["event"], f["kickoff_time"] = k, next(x["kickoff_time"] for x in data if x["event"] == k)
    return data


def build_one(name, team):
    """Runs inside a scenario's copy of the repo."""
    sys.path.insert(0, os.getcwd())
    import build
    real, k, clubs = build.get, None, ()

    def get(path, tries=4):
        nonlocal k, clubs
        data = real(path, tries)
        if path == "/bootstrap-static/":
            k = next(e["id"] for e in data["events"] if e["is_next"])
            if name == "double":
                gw = next(e["id"] for e in data["events"] if e["is_current"])
                mine = {p["element"] for p in real(f"/entry/{team}/event/{gw}/picks/", tries)["picks"]}
                best = sorted((e for e in data["elements"] if e["id"] in mine and e["element_type"] > 2),
                              key=lambda e: -float(e["ep_next"] or 0))
                clubs = tuple(dict.fromkeys(e["team"] for e in best))[:2]
        return rewrite(name, path, data, k, clubs)

    build.get = get
    build.main([team, "site/data.json"])


def run(out, name):
    d = out / name
    if d.exists():
        shutil.rmtree(d)
    shutil.copytree(ROOT, d, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__", "raw"))
    p = subprocess.run([sys.executable, str(d / "tools" / Path(__file__).name), "--build", name], cwd=d, capture_output=True, text=True)
    (d / "build.log").write_text(p.stdout + p.stderr)
    if p.returncode:
        return f"== {name}: build failed\n" + "\n".join((p.stdout + p.stderr).splitlines()[-6:])
    data = json.loads((d / "site/data.json").read_text())
    C, names = data["chip_coach"], {x["id"]: x["name"] for x in data["players"]}
    lines = [f"== {name}: GW{C['gw']}, play {C['play'] or 'nothing'}" + (f" ({C['missing']})" if C["missing"] else "")]
    for r in C["rows"]:
        lines.append("   " + ", ".join(f"{a} {names.get(b, b) if a == 'captain' else b}" for a, b in r.items() if a != "team" and b not in (None, False)))
    v = subprocess.run([sys.executable, "validate.py", "site/data.json"], cwd=d, capture_output=True, text=True)
    lines.append("   " + ((v.stdout + v.stderr).strip().splitlines() or ["validate: no output"])[-1])
    return "\n".join(lines)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--build"]:
        build_one(sys.argv[2], TEAM)
    elif len(sys.argv) < 2 or set(sys.argv[2:]) - set(SCENARIOS):
        sys.exit(__doc__)
    else:
        out = Path(sys.argv[1]).resolve()
        out.mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(2) as pool:
            for text in pool.map(lambda n: run(out, n), sys.argv[2:] or SCENARIOS):
                print(text, flush=True)
