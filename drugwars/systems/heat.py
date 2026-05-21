"""
Drug Wars Global — Heat system.
Four-tier heat tracking and decay rules (DESIGN.md §8).
Pure Python. Zero pygame imports.

Tiers:
  local       → decays to 0 on city change
  fbi         → never decays (persists until death/arrest)
  military    → never decays
  international → never decays

Heat resets fully only on death (§12) or buy-back respawn (§12.3).
"""

from __future__ import annotations

from models import GameConstants, RunState


# ---------------------------------------------------------------------------
# Heat tier names
# ---------------------------------------------------------------------------

HEAT_TIERS: list[str] = ["local", "fbi", "military", "international"]


# ---------------------------------------------------------------------------
# Apply heat increases
# ---------------------------------------------------------------------------

def add_heat(
    run: RunState,
    constants: GameConstants,
    local: int = 0,
    fbi: int = 0,
    military: int = 0,
    international: int = 0,
) -> None:
    """
    Increase one or more heat tiers, each capped at the tier maximum (100).

    Args:
        run: Active RunState to mutate.
        constants: GameConstants (for tier_max).
        local: Local heat to add.
        fbi: FBI heat to add.
        military: Military heat to add.
        international: International heat to add.
    """
    cap = constants.heat["tier_max"]
    run.heat_local         = min(cap, run.heat_local + local)
    run.heat_fbi           = min(cap, run.heat_fbi + fbi)
    run.heat_military      = min(cap, run.heat_military + military)
    run.heat_international = min(cap, run.heat_international + international)


# ---------------------------------------------------------------------------
# City-change decay
# ---------------------------------------------------------------------------

def decay_on_city_change(run: RunState, constants: GameConstants) -> None:
    """
    Reset local heat to 0 when the player travels to a different city.

    Only local heat decays — FBI/Military/International are permanent.
    (DESIGN.md §8)

    Args:
        run: Active RunState to mutate.
        constants: GameConstants (local_decay_on_city_change flag check).
    """
    if constants.heat.get("local_decay_on_city_change", True):
        run.heat_local = 0


# ---------------------------------------------------------------------------
# Enforcement level lookup
# ---------------------------------------------------------------------------

def enforcement_level(city_id: str, constants: GameConstants) -> int:
    """
    Return the enforcement level for a city (used in customs checks).

    Higher = stricter customs scrutiny. Defaults to 50 if city not listed.

    Args:
        city_id: City to look up.
        constants: GameConstants with customs.enforcement_levels.

    Returns:
        Integer enforcement level (10–50).
    """
    levels = constants.customs.get("enforcement_levels", {})
    return levels.get(city_id, 50)


# ---------------------------------------------------------------------------
# Customs / border check (DESIGN.md §customs)
# ---------------------------------------------------------------------------

def triggers_customs_check(
    inventory_tier_max: int,
    constants: GameConstants,
) -> bool:
    """
    Determine whether a customs check is triggered on arrival.

    Tier 4+ inventory always triggers a check (constants.json customs.tier4_plus_triggers_check).
    Tier 5+ inventory is always blocked (constants.json customs.tier5_plus_blocked).

    Args:
        inventory_tier_max: Highest tier of any drug being carried (1–6).
        constants: GameConstants.

    Returns:
        True if a customs check is triggered.
    """
    if constants.customs.get("tier5_plus_blocked") and inventory_tier_max >= 5:
        return True
    if constants.customs.get("tier4_plus_triggers_check") and inventory_tier_max >= 4:
        return True
    return False


# ---------------------------------------------------------------------------
# Heat snapshot (for UI display)
# ---------------------------------------------------------------------------

def heat_snapshot(run: RunState) -> dict[str, int]:
    """
    Return current heat values as a plain dict for easy UI consumption.

    Args:
        run: Active RunState.

    Returns:
        Dict with keys local, fbi, military, international and their int values.
    """
    return {
        "local":         run.heat_local,
        "fbi":           run.heat_fbi,
        "military":      run.heat_military,
        "international": run.heat_international,
    }


def max_heat(run: RunState) -> int:
    """Return the maximum heat value across all four tiers."""
    return max(
        run.heat_local,
        run.heat_fbi,
        run.heat_military,
        run.heat_international,
    )


def total_heat(run: RunState) -> int:
    """Return the sum of all heat tiers."""
    return run.heat_local + run.heat_fbi + run.heat_military + run.heat_international
