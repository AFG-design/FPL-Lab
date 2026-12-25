"""Which squad and bank the plans start from.

A Free Hit squad lasts one gameweek: FPL then restores the squad and bank from the week before. From the Free Hit
deadline until the next one, FPL's picks for the current GW are the temporary squad, while every plan for the next GW
must start from the restored one. The current GW's picks still drive live scores, rivals and review.
"""


def owned_picks(picks, picks_gw, next_gw, fetch):
    """Return (own_picks, squad_gw, fh_active).

    picks: FPL picks for picks_gw (None when the season hasn't started); fetch(gw) gets another GW's picks.
    Missing input: if the pre-Free-Hit picks can't be fetched, fetch raises and so does this, so the build fails
    rather than planning from the wrong squad. A Free Hit shown in GW1 (impossible in FPL) raises too.
    Ambiguous: a Free Hit GW with no next GW (GW38) has nothing to plan, so the picks are used as they are.
    """
    fh_active = bool(picks) and picks.get("active_chip") == "freehit" and next_gw is not None and next_gw > picks_gw
    if not fh_active:
        return picks, picks_gw, False
    if picks_gw <= 1:
        raise RuntimeError(f"Free Hit shown as active in GW{picks_gw}: no earlier squad to restore")
    return fetch(picks_gw - 1), picks_gw - 1, True


def submitted_slots(own_picks):
    """{player id: slot 1-15} as you submitted the team, for Home's "your FPL team" (FL-372).

    After a gameweek FPL's picks come back with its automatic substitutions already swapped in, but those last that
    gameweek only: your team for the next one is still the one you set. Each swap in automatic_subs is undone, so the
    substitute is back in the bench slot he came from. The slots inside the XI don't matter (the site only reads 1-11
    against 12-15 and the bench order).
    Missing: no picks (pre-season) gives {}; no automatic_subs field means none were made. A substitution naming a
    player who isn't in the picks raises: the lineup would be wrong and nothing would show it.
    """
    if not own_picks:
        return {}
    slots = {p["element"]: p["position"] for p in own_picks["picks"]}
    for s in reversed(own_picks.get("automatic_subs") or []):
        on, off = s["element_in"], s["element_out"]
        if on not in slots or off not in slots:
            raise ValueError(f"Automatic substitution {off} -> {on} names a player who isn't in the squad")
        slots[on], slots[off] = slots[off], slots[on]
    return slots


def team_value(own_picks, bank, now_cost, fh_active):
    """Team value as FPL shows it (bank plus current prices), in £m.

    After a Free Hit the pre-Free-Hit week's stored value is a week out of date, so it's worked out from today's prices
    (now_cost: {player id: price in tenths}); otherwise FPL's own figure is used as before.
    """
    if not own_picks:
        return 0.0
    if fh_active:
        return round(bank + sum(now_cost[p["element"]] for p in own_picks["picks"]) / 10, 1)
    return own_picks["entry_history"]["value"] / 10


def validation_source(history, picks_gw, next_gw, fetch, team_id):
    """Keep FPL history/picks evidence independent of owned_picks and its restore flags.

    Only a current Free Hit with a following deadline needs an older squad. Fetch failures propagate: missing
    evidence must not silently certify a restore. GW38 has no next squad to plan, matching owned_picks.
    """
    chips = history["chips"]
    restore = next_gw is not None and picks_gw and next_gw > picks_gw and any(
        c["name"] == "freehit" and c["event"] == picks_gw for c in chips)
    before = None
    if restore:
        if picks_gw <= 1:
            raise ValueError("Free Hit history has no previous gameweek to restore")
        pk = fetch(picks_gw - 1)
        before = {"gw": pk["entry_history"]["event"], "ids": [p["element"] for p in pk["picks"]]}
    return {"team_id": team_id, "picks_gw": picks_gw, "chips": chips, "before_free_hit": before}
