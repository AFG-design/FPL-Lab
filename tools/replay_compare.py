#!/usr/bin/env python3
"""FL-293: the planner-replay test in docs/model-changes.md, as one command.

Runs strategy_replay.py for the base and the candidate on the same seeds (default 0-4), both past seasons, Balanced and
Chase, and prints the per-seed table, each cell's average, the five-seed average of the four cells summed, its likely
range (bootstrap over seeds, 95%) and the verdict: FAIL only when that whole range is below zero ("no clear harm").
Cells whose average is worse than -50 are marked ** (information only, not part of the verdict).

    python3 tools/replay_compare.py --params '{"cal_slope": 0.95, "cal_int": 0.04}'          # an accuracy change
    python3 tools/replay_compare.py --planner '{"MIN_PROFIT": 1.2}'                            # a planner setting
    python3 tools/replay_compare.py --params '{...}' --planner '{"MIN_PROFIT": 1.16}' --seeds 5-9

--params are fplmodel.DEFAULTS keys (checked by strategy_replay.py); --planner are names of existing optimise.py
settings (MIN_PROFIT, HIT_GAIN, FT_SCALE, BENCH_W ...); --base-params / --base-planner set the base side (default: the
code as it stands). Projections are cached per params in --cache-dir, so the planner-only comparison reuses them.

Missing or failed runs: if any replay exits non-zero or its JSON lacks a cell, the tool stops with the run's log path
and prints no verdict. It never fills a missing cell.
"""
import argparse, json, os, random, statistics, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEASONS = ("2024-25", "2025-26")
MODES = ("balanced", "chase")
CELLS = [(s, m) for s in SEASONS for m in MODES]
WEAK_CELL = -50.0


def parse_seeds(text):
    """'0-4' or '0,2,5' -> sorted list of ints. At least 2 seeds, or the likely range can't be estimated."""
    seeds = set()
    for part in text.split(","):
        a, _, b = part.strip().partition("-")
        seeds.update(range(int(a), int(b) + 1) if b else [int(a)])
    if len(seeds) < 2:
        raise SystemExit("--seeds: need at least 2 seeds to estimate a likely range")
    return sorted(seeds)


def planner_overrides(text):
    """--planner JSON -> dict of existing optimise.py setting names. Unknown names fail loudly."""
    sys.path.insert(0, HERE)
    import optimise
    try:
        d = json.loads(text)
    except ValueError as e:
        raise SystemExit(f"--planner: not JSON ({e})")
    if not isinstance(d, dict):
        raise SystemExit("--planner: must be a JSON object, e.g. '{\"MIN_PROFIT\": 1.2}'")
    bad = sorted(k for k in d if not k.isupper() or not hasattr(optimise, k))
    if bad:
        raise SystemExit(f"--planner: unknown optimise.py settings {bad}")
    return d


def verdict(base, cand, n=5000, seed=1):
    """base, cand: {seed: {(season, mode): real points}}. Paired by seed. Returns a dict with per-seed totals, cell
    averages, the average total, its bootstrap 95% range over seeds, and pass (False only if the range is wholly < 0)."""
    seeds = sorted(set(base) & set(cand))
    if len(seeds) < 2:
        raise ValueError("need at least 2 paired seeds")
    diff = {s: {c: cand[s][c] - base[s][c] for c in CELLS} for s in seeds}
    totals = [sum(diff[s].values()) for s in seeds]
    cells = {c: statistics.mean(diff[s][c] for s in seeds) for c in CELLS}
    rng = random.Random(seed)
    means = sorted(statistics.mean(rng.choice(totals) for _ in totals) for _ in range(n))
    lo, hi = means[int(0.025 * n)], means[int(0.975 * n) - 1]
    return {"seeds": seeds, "diff": diff, "totals": totals, "cells": cells, "mean": statistics.mean(totals),
            "lo": lo, "hi": hi, "pass": not hi < 0}


def _child(args):
    """Runs strategy_replay.py's own command line in this process, after applying planner overrides."""
    planner = json.loads(args.planner_json)
    sys.path.insert(0, HERE)
    import optimise
    for k, v in planner.items():
        setattr(optimise, k, tuple(v) if isinstance(v, list) else v)
    if "MIN_PROFIT" in planner and "RECOMMEND_MARGIN" not in planner:
        optimise.RECOMMEND_MARGIN = optimise.MIN_PROFIT   # "RECOMMEND_MARGIN is MIN_PROFIT" (optimise.py, FL-110)
    import runpy
    sys.argv = ["strategy_replay.py"] + args.rest
    runpy.run_path(os.path.join(HERE, "strategy_replay.py"), run_name="__main__")


def run_side(name, seed, params, planner, out_dir, cache_dir, sim):
    out = os.path.join(out_dir, f"{name}_s{seed}")
    cmd = [sys.executable, os.path.abspath(__file__), "--_child", json.dumps(planner), "--",
           *SEASONS, "--modes", ",".join(MODES), "--chips", "none", "--seed", str(seed), "--sim", str(sim), "--quiet",
           "--cache-dir", cache_dir, "--params", json.dumps(params), "--json", out + ".json"]
    with open(out + ".log", "w") as log:
        rc = subprocess.run(cmd, cwd=HERE, stdout=log, stderr=subprocess.STDOUT).returncode
    if rc != 0:
        raise SystemExit(f"replay {name} seed {seed} failed (exit {rc}); see {out}.log. No verdict.")
    res = json.load(open(out + ".json"))
    try:
        return {(s, m): res[s][m]["real"] for s, m in CELLS}
    except KeyError as e:
        raise SystemExit(f"replay {name} seed {seed}: no result for {e}; see {out}.log. No verdict.")


def report(v):
    lines = ["| Seed | " + " | ".join(f"{s} {m}" for s, m in CELLS) + " | Total |",
             "|---|" + "---|" * (len(CELLS) + 1)]
    for s, t in zip(v["seeds"], v["totals"]):
        lines.append(f"| {s} | " + " | ".join(f"{v['diff'][s][c]:+d}" for c in CELLS) + f" | {t:+d} |")
    cells = []
    for c in CELLS:
        x = f"{v['cells'][c]:+.1f}"
        cells.append(f"**{x}**" if v["cells"][c] < WEAK_CELL else x)
    lines.append("| Average | " + " | ".join(cells) + f" | {v['mean']:+.1f} |")
    lines.append("")
    lines.append(f"Candidate minus base, real points, paired by seed. Likely range of the average total (95%, bootstrap "
                 f"over seeds): [{v['lo']:+.1f}, {v['hi']:+.1f}]. Verdict: "
                 + ("PASS (no clear harm)" if v["pass"] else "FAIL (clear harm: the whole range is below zero)")
                 + f". Cells averaging below {WEAK_CELL:+.0f} are in bold (information only).")
    return "\n".join(lines)


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if argv[:1] == ["--_child"]:
        ns = argparse.Namespace(planner_json=argv[1], rest=argv[3:])
        return _child(ns)
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--params", default="{}", help="candidate model params (fplmodel.DEFAULTS keys)")
    ap.add_argument("--planner", default="{}", help="candidate optimise.py settings, e.g. '{\"MIN_PROFIT\": 1.2}'")
    ap.add_argument("--base-params", default="{}")
    ap.add_argument("--base-planner", default="{}")
    ap.add_argument("--seeds", default="0-4")
    ap.add_argument("--sim", type=int, default=150)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--out", default=os.path.join(HERE, "replay_compare_out"), help="logs and JSON per run")
    ap.add_argument("--cache-dir", default=os.path.join(HERE, "replay_cache"))
    a = ap.parse_args(argv)
    seeds = parse_seeds(a.seeds)
    sides = {"base": (json.loads(a.base_params), planner_overrides(a.base_planner)),
             "cand": (json.loads(a.params), planner_overrides(a.planner))}
    if sides["base"] == sides["cand"]:
        raise SystemExit("base and candidate are identical: nothing to compare")
    os.makedirs(a.out, exist_ok=True)
    jobs = [(name, s) for name in sides for s in seeds]
    print(f"{len(jobs)} replays ({len(seeds)} seeds x base, candidate), {a.jobs} at a time; logs in {a.out}", flush=True)
    with ThreadPoolExecutor(a.jobs) as ex:
        res = dict(zip(jobs, ex.map(lambda j: run_side(j[0], j[1], *sides[j[0]], a.out, a.cache_dir, a.sim), jobs)))
    v = verdict({s: res[("base", s)] for s in seeds}, {s: res[("cand", s)] for s in seeds})
    print(report(v))
    with open(os.path.join(a.out, "verdict.json"), "w") as f:
        json.dump({"seeds": v["seeds"], "totals": v["totals"], "mean": v["mean"], "lo": v["lo"], "hi": v["hi"],
                   "pass": v["pass"], "cells": {f"{s} {m}": x for (s, m), x in v["cells"].items()},
                   "base": sides["base"], "candidate": sides["cand"]}, f, indent=1)
    return 0 if v["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
