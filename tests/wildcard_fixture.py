def bench_tradeoff():
    """£2m buys either a better starting forward or a reserve keeper for the week after Wildcard."""
    gws = [10, 11, 12, 13, 14]
    positions = ["GKP"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
    squad = list(range(1, 16))
    players = {i: {"pos": pos, "team": i, "price": 4.5, "ok": True,
                   "xp": {g: 1.0 if i in (2, 6, 7, 12) else 5.0 for g in gws}}
               for i, pos in zip(squad, positions)}
    players[16] = dict(players[2], price=6.5, xp={g: 4.8 if g == 11 else 1.0 for g in gws})
    players[17] = dict(players[13], price=6.5, xp={g: 5.4 for g in gws})
    return players, squad, gws
