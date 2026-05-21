"""
Drug Wars Global — Steroid system.
Cycle mechanics, organ damage, buff/debuff calculations (DESIGN.md §6).
Pure Python. Zero pygame imports.

Key rules:
- 1-3 compounds per cycle (max_stack_size = 3)
- Cycle duration 14-56 days
- Daily organ damage: liver, kidney, cardio each take hits on dirty gear
- Organ health < 30 → debuffs; < 10 → death risk on next cycle day
- Clean gear: organ_damage_per_day_clean damage/day
- Dirty gear: clean_damage × uniform(dirty_multiplier_min, dirty_multiplier_max)
- Back-to-back cycles are allowed
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Optional

from models import GameConstants, RunState


# ---------------------------------------------------------------------------
# Cycle validation
# ---------------------------------------------------------------------------

def is_valid_cycle(
    compounds: list[str],
    duration_days: int,
    constants: GameConstants,
    known_compound_ids: Optional[set[str]] = None,
) -> tuple[bool, str]:
    """
    Validate a proposed steroid cycle before starting it.

    Args:
        compounds: Proposed compound IDs.
        duration_days: Planned cycle length in game days.
        constants: GameConstants.
        known_compound_ids: Optional set of valid compound IDs for validation.

    Returns:
        (True, "") on success, (False, reason) on failure.
    """
    s = constants.steroids
    max_stack = s["max_stack_size"]
    min_days = s["cycle_min_days"]
    max_days = s["cycle_max_days"]

    if len(compounds) < 1:
        return False, "At least one compound required"
    if len(compounds) > max_stack:
        return False, f"Max stack size is {max_stack} compounds"
    if duration_days < min_days:
        return False, f"Minimum cycle length is {min_days} days"
    if duration_days > max_days:
        return False, f"Maximum cycle length is {max_days} days"

    if known_compound_ids:
        unknown = set(compounds) - known_compound_ids
        if unknown:
            return False, f"Unknown compounds: {unknown}"

    return True, ""


# ---------------------------------------------------------------------------
# Daily organ damage
# ---------------------------------------------------------------------------

def daily_organ_damage(
    constants: GameConstants,
    dirty: bool = False,
    rng: Optional[random.Random] = None,
) -> float:
    """
    Compute organ damage taken per day on a steroid cycle.

    Clean gear: fixed damage per day (organ_damage_per_day_clean).
    Dirty gear: clean_damage × uniform(min_multiplier, max_multiplier).

    Args:
        constants: GameConstants.
        dirty: True if any compound in the current cycle is dirty.
        rng: Optional seeded Random.

    Returns:
        Float damage to apply to each organ tracked (liver, kidney, cardio).
    """
    r = rng or random
    s = constants.steroids
    base = float(s["organ_damage_per_day_clean"])
    if dirty:
        lo = s["organ_damage_per_day_dirty_multiplier_min"]
        hi = s["organ_damage_per_day_dirty_multiplier_max"]
        base *= r.uniform(lo, hi)
    return base


def apply_cycle_day(
    run: RunState,
    constants: GameConstants,
    dirty: bool = False,
    rng: Optional[random.Random] = None,
) -> None:
    """
    Advance the steroid cycle by one game day.

    - Applies organ damage to liver, kidney, and cardio.
    - Decrements cycle_days_remaining.
    - Ends the cycle automatically when days reach 0.

    Args:
        run: Active RunState to mutate.
        constants: GameConstants.
        dirty: Whether any compound in the cycle is dirty.
        rng: Optional seeded Random.
    """
    if not run.on_cycle:
        return

    dmg = daily_organ_damage(constants, dirty=dirty, rng=rng)

    run.liver_health   = max(0, run.liver_health   - round(dmg))
    run.kidney_health  = max(0, run.kidney_health  - round(dmg))
    run.cardio_health  = max(0, run.cardio_health  - round(dmg))

    run.cycle_days_remaining -= 1
    if run.cycle_days_remaining <= 0:
        run.on_cycle = False
        run.cycle_days_remaining = 0
        run.cycle_compounds = []
        run.cycle_buffs = {}


# ---------------------------------------------------------------------------
# Organ-health effects
# ---------------------------------------------------------------------------

def organ_debuff_active(run: RunState, constants: GameConstants) -> bool:
    """
    Return True if any organ is below the debuff threshold (< 30 HP).

    Below this threshold the player suffers reduced max health and encounter
    penalties.

    Args:
        run: Active RunState.
        constants: GameConstants.

    Returns:
        True if any organ is debuffed.
    """
    threshold = constants.steroids["debuff_threshold"]
    return (
        run.liver_health < threshold
        or run.kidney_health < threshold
        or run.cardio_health < threshold
    )


def death_risk_active(run: RunState, constants: GameConstants) -> bool:
    """
    Return True if any organ is below the death risk threshold (< 10 HP).

    At this level, the next cycle day has a chance of killing the player.

    Args:
        run: Active RunState.
        constants: GameConstants.

    Returns:
        True if death risk is active.
    """
    threshold = constants.steroids["death_risk_threshold"]
    return (
        run.liver_health < threshold
        or run.kidney_health < threshold
        or run.cardio_health < threshold
    )


# ---------------------------------------------------------------------------
# Healing
# ---------------------------------------------------------------------------

def heal_organs(
    run: RunState,
    liver_amount: int,
    kidney_amount: int,
    cardio_amount: int,
) -> None:
    """
    Restore organ health up to their maximum of 100.

    Args:
        run: Active RunState to mutate.
        liver_amount: HP to restore to liver.
        kidney_amount: HP to restore to kidney.
        cardio_amount: HP to restore to cardio.
    """
    run.liver_health   = min(100, run.liver_health   + liver_amount)
    run.kidney_health  = min(100, run.kidney_health  + kidney_amount)
    run.cardio_health  = min(100, run.cardio_health  + cardio_amount)


def full_organ_heal(run: RunState) -> None:
    """Restore all organs to 100 HP (peptide clinic full heal)."""
    run.liver_health  = 100
    run.kidney_health = 100
    run.cardio_health = 100


# ---------------------------------------------------------------------------
# Organ health snapshot (for UI)
# ---------------------------------------------------------------------------

def organ_snapshot(run: RunState) -> dict[str, int]:
    """
    Return current organ health as a plain dict.

    Args:
        run: Active RunState.

    Returns:
        Dict with keys liver, kidney, cardio.
    """
    return {
        "liver":  run.liver_health,
        "kidney": run.kidney_health,
        "cardio": run.cardio_health,
    }


def min_organ_health(run: RunState) -> int:
    """Return the health of the most damaged organ."""
    return min(run.liver_health, run.kidney_health, run.cardio_health)
