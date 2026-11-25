"""FL-217: Weighted fixture scenarios for uncertain blanks and doubles.

Lets the optimiser plan over several weighted versions of the fixture list (for example 60% a cup
clash moves from GW34 to GW33, 40% it stays), adapting the weighted-scenario approach of
open-fpl-solver (Apache 2.0) to FPL Lab's PuLP/HiGHS MILP and fplmodel.project().

Missing, late or ambiguous data:
  - No silent defaults or silent probability renormalisation. Scenario probabilities must be
    strictly positive finite numbers summing to 1.0 (within 1e-6), names must be unique non-empty
    strings, and every move must reference an existing unfinished fixture (when validated against a
    fixture list) with to_gw either None (postponed blank) or an int in 1..38. Invalid input raises
    ValueError.
"""
from collections import defaultdict
import math

import fplmodel

PROB_TOL = 1e-6


def validate_scenarios(scenarios, fixtures=None, as_of_gw=None):
    """Validate a list of fixture-scenario specs. Raises ValueError on any invalid input.
    When `as_of_gw` is given (historical replay), a fixture is considered already played iff
    its current `event < as_of_gw`; otherwise `fx.get('finished')` is checked (live build).
    """
    if not isinstance(scenarios, (list, tuple)) or not scenarios:
        raise ValueError("scenarios must be a non-empty list of scenario dicts")
    fx_by_id = {f["id"]: f for f in fixtures} if fixtures is not None else None
    seen_names = set()
    total_prob = 0.0

    for idx, sc in enumerate(scenarios):
        if not isinstance(sc, dict):
            raise ValueError(f"scenario[{idx}] must be a dict, got {type(sc).__name__}")
        name = sc.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"scenario[{idx}] must have a non-empty string 'name'")
        if name in seen_names:
            raise ValueError(f"duplicate scenario name: {name!r}")
        seen_names.add(name)

        prob = sc.get("prob")
        if isinstance(prob, bool) or not isinstance(prob, (int, float)) or not math.isfinite(prob) or not (0.0 < prob <= 1.0):
            raise ValueError(f"scenario {name!r} prob must be a finite number in (0, 1], got {prob!r}")
        total_prob += float(prob)

        moves = sc.get("moves", ())
        if not isinstance(moves, (list, tuple)):
            raise ValueError(f"scenario {name!r} 'moves' must be a list")
        seen_fids = set()
        for j, mv in enumerate(moves):
            if not isinstance(mv, dict):
                raise ValueError(f"scenario {name!r} move[{j}] must be a dict")
            fid = mv.get("fixture_id")
            if isinstance(fid, bool) or not isinstance(fid, int):
                raise ValueError(f"scenario {name!r} move[{j}] fixture_id must be an int, got {fid!r}")
            if fid in seen_fids:
                raise ValueError(f"scenario {name!r} moves fixture_id {fid} more than once")
            seen_fids.add(fid)
            if "to_gw" not in mv:
                raise ValueError(f"scenario {name!r} move[{j}] missing 'to_gw'")
            to_gw = mv["to_gw"]
            if to_gw is not None and (isinstance(to_gw, bool) or not isinstance(to_gw, int) or not 1 <= to_gw <= 38):
                raise ValueError(f"scenario {name!r} move[{j}] to_gw must be None or int 1..38, got {to_gw!r}")
            if fx_by_id is not None:
                fx = fx_by_id.get(fid)
                if fx is None:
                    raise ValueError(f"scenario {name!r} move[{j}] fixture_id {fid} not found in fixtures")
                if as_of_gw is not None:
                    if fx.get("event") is not None and fx["event"] < as_of_gw:
                        raise ValueError(f"scenario {name!r} move[{j}] cannot reschedule past fixture {fid} (GW{fx['event']} < GW{as_of_gw})")
                elif fx.get("finished"):
                    raise ValueError(f"scenario {name!r} move[{j}] cannot reschedule finished fixture {fid}")

    if abs(total_prob - 1.0) > PROB_TOL:
        raise ValueError(f"scenario probabilities must sum to 1.0 (got {total_prob:.6f})")


def apply_moves(fixtures, moves):
    """Return a fixture list copy with each move's fixture event updated to to_gw (None = blank)."""
    if not moves:
        return list(fixtures)
    by_id = {m["fixture_id"]: m["to_gw"] for m in moves}
    out = []
    for f in fixtures:
        fid = f.get("id")
        if fid in by_id and f.get("event") != by_id[fid]:
            f2 = dict(f)
            f2["event"] = by_id[fid]
            out.append(f2)
        else:
            out.append(f)
    return out


def team_fix_from_fixtures(fixtures):
    """Build fplmodel-style team_fix {tid: [(event, opp, is_home, fixture), ...]} from a fixture list."""
    tf = defaultdict(list)
    for f in fixtures:
        ev = f.get("event")
        if ev:
            tf[f["team_h"]].append((ev, f["team_a"], True, f))
            tf[f["team_a"]].append((ev, f["team_h"], False, f))
    return tf


def project_scenarios(ctx, start_gw, horizon, scenarios, params=None, team_at=None, as_of_gw=None):
    """Project each scenario with fplmodel.project() and return solver-ready scenario dicts.

    Returns [{"name": str, "prob": float, "xp": {pid: {gw: float}}, "p10": {pid: {gw: float}}}, ...].
    """
    validate_scenarios(scenarios, fixtures=ctx["fixtures"], as_of_gw=as_of_gw)
    out = []
    for sc in scenarios:
        fx_s = apply_moves(ctx["fixtures"], sc.get("moves", ()))
        ctx_s = dict(ctx, fixtures=fx_s, team_fix=team_fix_from_fixtures(fx_s))
        if team_at is not None:
            ctx_s["team_at"] = team_at
        proj = fplmodel.project(ctx_s, start_gw, horizon, params=params)
        xp_map = {pid: dict(r["xp"]) for pid, r in proj["players"].items()}
        p10_map = {
            pid: {g: d["p10"] for g, d in r.get("dist", {}).items()}
            for pid, r in proj["players"].items()
            if r.get("dist")
        }
        entry = {"name": sc["name"], "prob": float(sc["prob"]), "xp": xp_map}
        if p10_map:
            entry["p10"] = p10_map
        out.append(entry)
    return out


def average_scenario_players(base_players, solver_scenarios, gws):
    """Return a copy of `base_players` with `xp` (and `p10` if present) replaced by the
    probability-weighted average across `solver_scenarios`. Used as a single-lineup baseline
    against the two-stage stochastic solver in replay tests.
    """
    out = {}
    for pid, r in base_players.items():
        r2 = dict(r)
        r2["xp"] = {
            g: sum(s["prob"] * s["xp"].get(pid, {}).get(g, 0.0) for s in solver_scenarios)
            for g in gws
        }
        if any("p10" in s for s in solver_scenarios):
            r2["p10"] = {
                g: sum(s["prob"] * s.get("p10", {}).get(pid, {}).get(g, 0.0) for s in solver_scenarios)
                for g in gws
            }
        out[pid] = r2
    return out
