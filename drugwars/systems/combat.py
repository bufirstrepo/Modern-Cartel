"""
Drug Wars Global — Combat system.
Implements the encounter resolution math from DESIGN.md §11.
Pure Python. Zero pygame imports.

Hit roll:     d100 + steroid_combat_buff − enemy_tier_penalty ≥ 50
Escape roll:  d100 + steroid_agility_bonus − heat_penalty ≥ 30
Jam check:    random() < weapon.jam_chance → MISS
Damage:       randint(weapon.damage_min, weapon.damage_max)
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from models import GameConstants, RunState, Weapon


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class CombatOutcome(str, Enum):
    WIN    = "win"
    ESCAPE = "escape"
    ARREST = "arrest"
    DEATH  = "death"
    MISS   = "miss"
    HIT    = "hit"


class EnemyTier(str, Enum):
    LOCAL       = "local"
    FBI         = "fbi"
    MILITARY    = "military"
    STRIKE_TEAM = "strike_team"


# ---------------------------------------------------------------------------
# Roll helpers
# ---------------------------------------------------------------------------

def _d100(rng: Optional[random.Random] = None) -> int:
    """Roll a d100 (1–100 inclusive)."""
    r = rng or random
    return r.randint(1, 100)


def steroid_combat_buff(run: RunState, constants: GameConstants) -> int:
    """
    Compute the active steroid combat buff.

    +5 per active compound, +10 bonus for a full 3-compound stack.
    (DESIGN.md §11.1 / constants.json combat)

    Args:
        run: Active RunState.
        constants: GameConstants.

    Returns:
        Integer buff to add to the hit roll.
    """
    if not run.on_cycle:
        return 0
    n = len(run.cycle_compounds)
    buff = n * constants.combat["steroid_buff_per_compound"]
    if n >= constants.combat.get("max_stack_size", 3):
        buff += constants.combat["steroid_3_stack_bonus"]
    return buff


def steroid_agility_bonus(run: RunState, constants: GameConstants) -> int:
    """
    Compute the steroid agility bonus for the escape roll.

    +10 if Anavar or Winstrol is in the active cycle.
    (DESIGN.md §11.3)

    Args:
        run: Active RunState.
        constants: GameConstants.

    Returns:
        Integer bonus for the escape roll.
    """
    if not run.on_cycle:
        return 0
    agility_compounds = set(constants.combat.get("agility_compounds", ["anavar", "winstrol"]))
    if agility_compounds & set(run.cycle_compounds):
        return constants.combat["steroid_agility_bonus"]
    return 0


def enemy_tier_penalty(tier: EnemyTier, constants: GameConstants) -> int:
    """
    Return the hit-roll penalty imposed by an enemy tier.

    Local: 0, FBI: −10, Military: −25, Strike Team: −40.
    (DESIGN.md §11.1 / constants.json combat.enemy_tier_penalty)

    Args:
        tier: EnemyTier enum value.
        constants: GameConstants.

    Returns:
        Non-negative integer to subtract from the hit roll.
    """
    penalties = constants.combat.get("enemy_tier_penalty", {})
    return abs(penalties.get(tier.value, 0))


def heat_penalty(run: RunState) -> int:
    """
    Compute the escape-roll penalty from heat.

    Average heat across all 4 tiers (integer floored).
    (DESIGN.md §11.3)

    Args:
        run: Active RunState.

    Returns:
        Integer penalty for the escape roll.
    """
    total = run.heat_local + run.heat_fbi + run.heat_military + run.heat_international
    return total // 4


# ---------------------------------------------------------------------------
# Core roll functions
# ---------------------------------------------------------------------------

def roll_hit(
    run: RunState,
    tier: EnemyTier,
    constants: GameConstants,
    rng: Optional[random.Random] = None,
) -> bool:
    """
    Resolve a single hit attempt against an enemy.

    Formula: d100 + steroid_combat_buff − enemy_tier_penalty ≥ 50

    Args:
        run: Active RunState.
        tier: Enemy tier for the penalty.
        constants: GameConstants.
        rng: Optional seeded Random.

    Returns:
        True if the hit succeeds.
    """
    roll = _d100(rng)
    buff = steroid_combat_buff(run, constants)
    penalty = enemy_tier_penalty(tier, constants)
    target = constants.combat["hit_roll_target"]
    return (roll + buff - penalty) >= target


def roll_escape(
    run: RunState,
    constants: GameConstants,
    rng: Optional[random.Random] = None,
) -> bool:
    """
    Resolve an escape attempt.

    Formula: d100 + steroid_agility_bonus − heat_penalty ≥ 30

    Args:
        run: Active RunState.
        constants: GameConstants.
        rng: Optional seeded Random.

    Returns:
        True if the escape succeeds.
    """
    roll = _d100(rng)
    agility = steroid_agility_bonus(run, constants)
    penalty = heat_penalty(run)
    target = constants.combat["escape_roll_target"]
    return (roll + agility - penalty) >= target


def roll_jam(weapon: Weapon, rng: Optional[random.Random] = None) -> bool:
    """
    Check whether a weapon jams on this shot.

    Args:
        weapon: Weapon being fired.
        rng: Optional seeded Random.

    Returns:
        True if the weapon jams (shot is a miss regardless of hit roll).
    """
    r = rng or random
    return r.random() < weapon.jam_chance


def roll_damage(
    weapon: Weapon,
    city_id: str,
    rng: Optional[random.Random] = None,
) -> int:
    """
    Roll damage for a successful, non-jammed shot.

    Applies the weapon's regional bonus if the city is in the bonus table.

    Args:
        weapon: Weapon being fired.
        city_id: City where combat is taking place (for regional bonus).
        rng: Optional seeded Random.

    Returns:
        Integer damage dealt.
    """
    r = rng or random
    base = r.randint(weapon.damage_min, weapon.damage_max)
    regional = weapon.regional_bonus.get(city_id, 1.0)
    return round(base * regional)


# ---------------------------------------------------------------------------
# Concealability pre-check (DESIGN.md §11.2)
# ---------------------------------------------------------------------------

def roll_concealability(
    weapon: Weapon,
    neighborhood: str,
    constants: GameConstants,
    rng: Optional[random.Random] = None,
) -> bool:
    """
    Check whether a Tier 4+ weapon can be deployed in this neighborhood.

    Only relevant when weapon.tier >= 4 and neighborhood in (slum, market).
    If the check fails, the weapon can still be used but heat is doubled
    (the caller is responsible for heat application).

    Formula: d100 + weapon.concealability − neighborhood_visibility ≥ 50

    Args:
        weapon: Weapon being deployed.
        neighborhood: Current neighborhood archetype.
        constants: GameConstants.
        rng: Optional seeded Random.

    Returns:
        True if concealment succeeds (or check not required).
    """
    # Only applies to Tier 4+
    if weapon.tier < 4:
        return True
    # Only in low-visibility neighborhoods
    if neighborhood not in ("slum", "market"):
        return True

    r = rng or random
    roll = r.randint(1, 100)
    target = constants.combat["concealability_pre_check_target"]
    return (roll + weapon.concealability) >= target


# ---------------------------------------------------------------------------
# Shot resolution (one round of combat)
# ---------------------------------------------------------------------------

@dataclass
class ShotResult:
    """Result of a single shot in a combat round."""
    jammed: bool
    hit: bool
    damage: int
    outcome: CombatOutcome  # HIT or MISS


def resolve_shot(
    weapon: Weapon,
    run: RunState,
    enemy_tier: EnemyTier,
    city_id: str,
    constants: GameConstants,
    rng: Optional[random.Random] = None,
) -> ShotResult:
    """
    Resolve one shot: jam check → hit roll → damage roll.

    Args:
        weapon: Weapon used.
        run: Active RunState.
        enemy_tier: Tier of the enemy being fought.
        city_id: City where combat is occurring.
        constants: GameConstants.
        rng: Optional seeded Random.

    Returns:
        ShotResult with jam/hit flags and damage.
    """
    # 1. Jam check
    if roll_jam(weapon, rng):
        return ShotResult(jammed=True, hit=False, damage=0, outcome=CombatOutcome.MISS)

    # 2. Hit roll
    if not roll_hit(run, enemy_tier, constants, rng):
        return ShotResult(jammed=False, hit=False, damage=0, outcome=CombatOutcome.MISS)

    # 3. Damage roll
    dmg = roll_damage(weapon, city_id, rng)
    return ShotResult(jammed=False, hit=True, damage=dmg, outcome=CombatOutcome.HIT)


# ---------------------------------------------------------------------------
# Heat generated by combat
# ---------------------------------------------------------------------------

def heat_from_weapon_use(weapon: Weapon) -> dict[str, int]:
    """
    Return the heat generated by using a weapon in combat.

    Args:
        weapon: Weapon used.

    Returns:
        Dict with keys local, fbi, military, international.
    """
    return {
        "local":         weapon.heat_local,
        "fbi":           weapon.heat_fbi,
        "military":      weapon.heat_military,
        "international": weapon.heat_international,
    }
