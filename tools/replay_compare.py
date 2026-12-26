#!/usr/bin/env python3
"""FL-293: the planner-replay test in docs/model-changes.md, as one command.

Runs strategy_replay.py for the base and the candidate on the same seeds (default 0-4), both past seasons, Balanced and
Chase, and prints the per-seed table, each cell's average, the five-seed average of the four cells summed, its likely
range (bootstrap over seeds, 95%) and the verdict: FAIL only when that whole range is below zero ("no clear harm").
Cells whose average is worse than -50 are marked ** (information only, not part of the verdict).

    python3 tools/replay_compare.py --params '{"cal_slope": 0.95, "cal_int": 0.04}'          # an accuracy change
    python3 tools/replay_compare.py --planner '{"MIN_PROFIT": 1.2}'                            # a planner setting
    python3 tools/replay_compare.py --params '{...}' --planner '{"MIN_PROFIT": 1.16}' --seeds 5-9
    python3 tools/replay_compare.py --plan-gws 6                                                # plan length 6 vs 5
    python3 tools/replay_compare.py --chips solver --chip-plan horizon                         # chips on both sides

--params are fplmodel.DEFAULTS keys (checked by strategy_replay.py); --planner are names of existing optimise.py
settings (MIN_PROFIT, FT_SCALE, BENCH_W ...); --base-params / --base-planner set the base side (default: the
code as it stands). Projections are cached per params in --cache-dir, so the planner-only comparison reuses them.

FL-297: a --planner override reaches every optimise.py function that takes that setting as a default (solve's decay,
bench_w, gk_bench_w, wc_bench_w, ft_value, hit, max_moves_week; ft_bonus; recommended's margin), not only the module
name. Before FL-297 those defaults were bound when optimise.py loaded, so the override was silently ignored and the
replay judged the unchanged planner. --plan-gws / --base-plan-gws set the plan length (strategy_replay.py's H, default
5; both sides start with the squad a 5-gameweek plan picks, FL-377); --chips (both sides, default none) and --chip-plan
/ --base-chip-plan turn chips on.

FL-299: after the verdict it prints each strategy's risk against the field, averaged over the seeds, per side: weekly
spread, weeks 15+ below / above its own usual lead over the field, and the worst / best 5-GW run against that lead.
Information for judging Play safe and Chase rank against Balanced (GLOSSARY: Risk), never part of the verdict.
--modes balanced,safe,chase adds Play safe (default balanced,chase; the verdict sums every replayed cell).

FL-296: every replay solve runs to its 0.1% gap (strategy_replay.py --time-cap, default 300 s as a safety cap), so
the same seed gives the same answer however busy the machine is. The report counts solves the cap stopped per side;
any count above zero is printed as a warning, because those runs may not repeat. --time-cap sets it on both sides.

FL-304: every replay plays each strategy the way the site picks its plan (--pick app, the default: its own Roll, one-,
two-move and best options, then optimise.recommended), on both sides. --pick best, the default before FL-304 and about
twice as fast, replays only the best-move option and falls back to Balanced's plan when a strategy's own plan is dropped,
so Play safe and Chase rank play as Balanced in most weeks (FL-300 part B, seed 0: Chase's own plan in 20 of 68
gameweeks). Use it only to repeat a verdict from before FL-304.

Missing or failed runs: if any replay exits non-zero or its JSON lacks a cell, the tool stops with the run's log path
and prints no verdict. It never fills a missing cell.
"""
import argparse, json, os, random, statistics, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEASONS = ("2024-25", "2025-26")
MODES = ("balanced", "chase")   # the verdict's default strategies
ALL_MODES = ("balanced", "safe", "chase")
CELLS = [(s, m) for s in SEASONS for m in MODES]
WEAK_CELL = -50.0
RISK_KEYS = ("spread", "red", "green", "slump", "surge")   # FL-299, from strategy_replay.summary


def parse_modes(text):
    """--modes 'balanced,safe,chase' -> tuple in the order given; None -> MODES. Unknown names fail loudly."""
    if not text:
        return MODES
    modes = tuple(m.strip() for m in text.split(",") if m.strip())
    bad = [m for m in modes if m not in ALL_MODES]
    if bad or not modes or len(set(modes)) != len(modes):
        raise SystemExit(f"--modes: expected names from {', '.join(ALL_MODES)} without repeats, got {text!r}")
    return modes


def cells_for(modes):
    return [(s, m) for s in SEASONS for m in modes]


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
    bad = sorted(k for k in d if not k.isupper() or k.startswith("_") or not hasattr(optimise, k))
    if bad:
        raise SystemExit(f"--planner: unknown optimise.py settings {bad}")
    return d


def default_links(op):
    """[(function, parameter, SETTING)] for every module-level optimise.py function whose parameter default is an
    upper-case setting of the module, e.g. ("solve", "decay", "DECAY"). Read from the source, so a new link is covered
    without editing this list."""
    import ast, inspect
    links = []
    for node in ast.parse(inspect.getsource(op)).body:
        if not isinstance(node, ast.FunctionDef):
            continue
        a = node.args
        pos = a.posonlyargs + a.args
        pairs = list(zip(pos[len(pos) - len(a.defaults):], a.defaults)) + list(zip(a.kwonlyargs, a.kw_defaults))
        for arg, d in pairs:
            if isinstance(d, ast.Name) and d.id.isupper() and not d.id.startswith("_") and hasattr(op, d.id):
                links.append((node.name, arg.arg, d.id))
    return links


def apply_planner(op, planner):
    """Set planner overrides on module op AND on every function default that reads them (default_links), so the
    override is what actually runs. MIN_PROFIT also moves RECOMMEND_MARGIN unless that is given ("RECOMMEND_MARGIN is
    MIN_PROFIT", optimise.py, FL-110). Raises if a linked default didn't take the new value: an override must never be
    silently ignored."""
    for k, v in planner.items():
        setattr(op, k, tuple(v) if isinstance(v, list) else v)
    if "MIN_PROFIT" in planner and "RECOMMEND_MARGIN" not in planner:
        op.RECOMMEND_MARGIN = op.MIN_PROFIT
    for func, param, const in default_links(op):
        f = getattr(op, func)
        val = getattr(op, const)
        if f.__kwdefaults__ and param in f.__kwdefaults__:
            f.__kwdefaults__ = {**f.__kwdefaults__, param: val}
        else:
            import inspect
            names = [p.name for p in inspect.signature(f).parameters.values()
                     if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
            d = list(f.__defaults__)
            d[names.index(param) - (len(names) - len(d))] = val
            f.__defaults__ = tuple(d)
        import inspect
        if inspect.signature(f).parameters[param].default is not val:
            raise RuntimeError(f"replay_compare: {func}({param}=...) did not take the {const} override")


def side(params, planner, chip_plan, plan_gws):
    """One side of the comparison: what the replay is run with."""
    return {"params": params, "planner": planner, "chip_plan": chip_plan, "plan_gws": plan_gws}


def check_replay_options(chips, chip_plans, plan_gws):
    """Fail loudly on options strategy_replay.py would reject, before any replay starts."""
    sys.path.insert(0, HERE)
    if chips not in ("none", "simple", "solver"):
        raise SystemExit(f"--chips: expected none, simple or solver, got {chips!r}")
    from strategy_replay import parse_chip_plan, check_chip_plan
    for cp in chip_plans:
        try:
            parts = check_chip_plan(parse_chip_plan(cp))
        except ValueError as e:
            raise SystemExit(f"--chip-plan: {e}")
        if cp != "off" and chips == "none":
            raise SystemExit("--chip-plan needs --chips simple or solver (chips are off)")
        if "search" in parts and chips != "solver":
            raise SystemExit("--chip-plan search needs --chips solver")
    for n in plan_gws:
        if not 1 <= n <= 8:
            raise SystemExit(f"--plan-gws: expected 1 to 8 gameweeks, got {n}")


def verdict(base, cand, n=5000, seed=1, cells=CELLS):
    """base, cand: {seed: {(season, mode): real points}}. Paired by seed. Returns a dict with per-seed totals, cell
    averages, the average total, its bootstrap 95% range over seeds, and pass (False only if the range is wholly < 0)."""
    seeds = sorted(set(base) & set(cand))
    if len(seeds) < 2:
        raise ValueError("need at least 2 paired seeds")
    diff = {s: {c: cand[s][c] - base[s][c] for c in cells} for s in seeds}
    totals = [sum(diff[s].values()) for s in seeds]
    cells = {c: statistics.mean(diff[s][c] for s in seeds) for c in cells}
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
    apply_planner(optimise, planner)
    import runpy
    sys.argv = ["strategy_replay.py"] + args.rest
    runpy.run_path(os.path.join(HERE, "strategy_replay.py"), run_name="__main__")


def replay_cmd(sd, seed, chips, sim, cache_dir, out, modes=MODES, time_cap=None, pick="app"):
    """The child command for one side and seed (sd from side()). time_cap None: strategy_replay.py's default."""
    cap = ([] if time_cap is None else ["--time-cap", str(time_cap)]) + ["--pick", pick]
    return [sys.executable, os.path.abspath(__file__), "--_child", json.dumps(sd["planner"]), "--",
            *SEASONS, "--modes", ",".join(modes), "--chips", chips, "--chip-plan", sd["chip_plan"],
            "--plan-gws", str(sd["plan_gws"]), "--seed", str(seed), "--sim", str(sim), "--quiet",
            "--cache-dir", cache_dir, "--params", json.dumps(sd["params"]), "--json", out + ".json", *cap]


def time_stops(res):
    """FL-296: solves the clock stopped in one replay. Missing (a JSON from before FL-296) raises KeyError: never
    assumed to be zero."""
    return res["time_stops"]


def stops_note(stops):
    """stops: {side: {seed: count}} -> one line for the report."""
    per = ", ".join(f"{name} {sum(by.values())}" for name, by in stops.items())
    if not any(sum(by.values()) for by in stops.values()):
        return f"Solves stopped by the clock: none ({per}). Every solve reached its gap, so these runs repeat exactly."
    bad = ", ".join(f"{name} seed {s}" for name, by in stops.items() for s, n in sorted(by.items()) if n)
    return (f"WARNING: solves stopped by the clock: {per} ({bad}). Those runs depend on machine load and may not "
            "repeat; raise --time-cap and run again before trusting a close verdict.")


def read_result(res, cells):
    """strategy_replay.py's JSON -> ({cell: real points}, {cell: {spread, red, green, slump, surge}}). A missing cell
    or risk measure raises KeyError: never filled in."""
    pts = {(s, m): res[s][m]["real"] for s, m in cells}
    risk = {}
    for s, m in cells:
        r = res[s][m]
        risk[(s, m)] = {"spread": r["spread"], "red": r["red"], "green": r["green"],
                        "slump": r["risk"]["slump"], "surge": r["risk"]["surge"]}
    return pts, risk


def run_side(name, seed, sd, chips, out_dir, cache_dir, sim, modes=MODES, time_cap=None, pick="app"):
    out = os.path.join(out_dir, f"{name}_s{seed}")
    cmd = replay_cmd(sd, seed, chips, sim, cache_dir, out, modes, time_cap, pick)
    with open(out + ".log", "w") as log:
        rc = subprocess.run(cmd, cwd=HERE, stdout=log, stderr=subprocess.STDOUT).returncode
    if rc != 0:
        raise SystemExit(f"replay {name} seed {seed} failed (exit {rc}); see {out}.log. No verdict.")
    res = json.load(open(out + ".json"))
    try:
        return (*read_result(res, cells_for(modes)), time_stops(res))
    except KeyError as e:
        raise SystemExit(f"replay {name} seed {seed}: no result for {e}; see {out}.log. No verdict.")


def _signed(x):
    return "n/a" if x is None else f"{x:+.0f}".replace("-", "\u2212")


def risk_table(risk, cells):
    """risk: {side: {seed: {cell: measures}}}. One row per side, season and strategy, each measure averaged over the
    seeds. Information for judging Play safe and Chase rank against Balanced; not part of the verdict. A measure that
    is None on any seed (season shorter than a run) shows n/a."""
    lines = ["| Side | Season | Strategy | Weekly spread | Weeks 15+ below usual | Weeks 15+ above usual "
             "| Worst 5-GW run | Best 5-GW run |", "|---|---|---|---|---|---|---|---|"]
    for name, by_seed in risk.items():
        for c in cells:
            rows = [by_seed[s][c] for s in sorted(by_seed)]
            avg = {}
            for k in RISK_KEYS:
                vals = [r[k] for r in rows]
                avg[k] = None if any(x is None for x in vals) else statistics.mean(vals)
            lines.append(f"| {name} | {c[0]} | {c[1]} | {avg['spread']:.1f} | {avg['red']:.1f} | {avg['green']:.1f} "
                         f"| {_signed(avg['slump'])} | {_signed(avg['surge'])} |")
    lines.append("")
    lines.append(f"Risk against the field (FL-299), averaged over {len(next(iter(risk.values())))} seeds. Measured "
                 "around each strategy's own usual weekly lead over the field (the replay teams beat it by ~16 a week): "
                 "spread is the weekly standard deviation; runs are the worst and best 5-GW stretch, in points. Play "
                 "safe should sit below Balanced on every column but the best run; Chase rank above. Information only, "
                 "not part of the verdict.")
    return "\n".join(lines)


def report(v, cells=CELLS):
    lines = ["| Seed | " + " | ".join(f"{s} {m}" for s, m in cells) + " | Total |",
             "|---|" + "---|" * (len(cells) + 1)]
    for s, t in zip(v["seeds"], v["totals"]):
        lines.append(f"| {s} | " + " | ".join(f"{v['diff'][s][c]:+d}" for c in cells) + f" | {t:+d} |")
    out_cells = []
    for c in cells:
        x = f"{v['cells'][c]:+.1f}"
        out_cells.append(f"**{x}**" if v["cells"][c] < WEAK_CELL else x)
    lines.append("| Average | " + " | ".join(out_cells) + f" | {v['mean']:+.1f} |")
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
    ap.add_argument("--chips", default="none", help="chips on both sides: none (default), simple or solver")
    ap.add_argument("--chip-plan", default="off", help="candidate --chip-plan (strategy_replay.py), e.g. horizon")
    ap.add_argument("--base-chip-plan", default="off")
    ap.add_argument("--plan-gws", type=int, default=5, help="candidate plan length in gameweeks (default 5)")
    ap.add_argument("--base-plan-gws", type=int, default=5)
    ap.add_argument("--modes", default=None, help="strategies to replay and judge (default balanced,chase); add safe "
                    "to see Play safe's risk (FL-299)")
    ap.add_argument("--time-cap", type=float, default=None, help="FL-296: solve safety cap in seconds on both sides "
                    "(default: strategy_replay.py's REPLAY_TIME_CAP)")
    ap.add_argument("--pick", choices=("app", "best"), default="app", help="FL-304: app (default) replays each strategy "
                    "the way the site picks its plan, both sides; best: best-move only, as before FL-304 (about twice "
                    "as fast, plays Balanced's plan when a strategy's own is dropped)")
    ap.add_argument("--seeds", default="0-4")
    ap.add_argument("--sim", type=int, default=150)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--out", default=os.path.join(HERE, "replay_compare_out"), help="logs and JSON per run")
    ap.add_argument("--cache-dir", default=os.path.join(HERE, "replay_cache"))
    a = ap.parse_args(argv)
    seeds = parse_seeds(a.seeds)
    modes = parse_modes(a.modes)
    cells = cells_for(modes)
    check_replay_options(a.chips, (a.chip_plan, a.base_chip_plan), (a.plan_gws, a.base_plan_gws))
    sides = {"base": side(json.loads(a.base_params), planner_overrides(a.base_planner), a.base_chip_plan,
                          a.base_plan_gws),
             "cand": side(json.loads(a.params), planner_overrides(a.planner), a.chip_plan, a.plan_gws)}
    if sides["base"] == sides["cand"]:
        raise SystemExit("base and candidate are identical: nothing to compare")
    os.makedirs(a.out, exist_ok=True)
    jobs = [(name, s) for name in sides for s in seeds]
    print(f"{len(jobs)} replays ({len(seeds)} seeds x base, candidate), {a.jobs} at a time; logs in {a.out}", flush=True)
    with ThreadPoolExecutor(a.jobs) as ex:
        res = dict(zip(jobs, ex.map(lambda j: run_side(j[0], j[1], sides[j[0]], a.chips, a.out, a.cache_dir, a.sim,
                                                       modes, a.time_cap, a.pick), jobs)))
    v = verdict({s: res[("base", s)][0] for s in seeds}, {s: res[("cand", s)][0] for s in seeds}, cells=cells)
    risk = {name: {s: res[(name, s)][1] for s in seeds} for name in sides}
    print(report(v, cells))
    print()
    print(risk_table(risk, cells))
    stops = {name: {s: res[(name, s)][2] for s in seeds} for name in sides}
    print()
    print(stops_note(stops))
    with open(os.path.join(a.out, "verdict.json"), "w") as f:
        json.dump({"seeds": v["seeds"], "totals": v["totals"], "mean": v["mean"], "lo": v["lo"], "hi": v["hi"],
                   "pass": v["pass"], "cells": {f"{s} {m}": x for (s, m), x in v["cells"].items()},
                   "chips": a.chips, "pick": a.pick, "modes": list(modes), "time_stops": stops, "base": sides["base"], "candidate": sides["cand"],
                   "risk": {name: {f"{c[0]} {c[1]}": {k: statistics.mean(risk[name][s][c][k] for s in seeds)
                                                      if all(risk[name][s][c][k] is not None for s in seeds) else None
                                                      for k in RISK_KEYS} for c in cells} for name in sides}},
                  f, indent=1)
    return 0 if v["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
