"""
Drug Wars Global — Lab system.
Lab production, yield rolls, and lab destruction (DESIGN.md §9).
Pure Python. Zero pygame imports.

Key rules (DESIGN.md §9):
- Labs produce a city's lab_specialty drug each day the player is present
- Yield = randint(production_min, production_max) × quality_multiplier
- Labs can be raided (destroyed) — probability scales with heat
- A city can have at most max_labs_per_city labs
- Labs cost base_lab_cost to establish
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Optional

from models import City, GameConstants


# ---------------------------------------------------------------------------
# Lab dataclass (stored as dict in RunState.labs_owned for JSON compat)
# ---------------------------------------------------------------------------

@dataclass
class Lab:
    """Represents one owned lab."""
    city_id: str
    drug_id: str            # always the city's lab_specialty
    quality: float          # 0.5–1.5; set at build time, affects yield
    days_active: int = 0
    destroyed: bool = False

    def to_dict(self) -> dict:
        return {
            "city_id":    self.city_id,
            "drug_id":    self.drug_id,
            "quality":    self.quality,
            "days_active": self.days_active,
            "destroyed":  self.destroyed,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Lab":
        return cls(
            city_id=d["city_id"],
            drug_id=d["drug_id"],
            quality=d["quality"],
            days_active=d.get("days_active", 0),
            destroyed=d.get("destroyed", False),
        )


# ---------------------------------------------------------------------------
# Establish a lab
# ---------------------------------------------------------------------------

def can_build_lab(
    city: City,
    labs_in_city: int,
    constants: GameConstants,
) -> tuple[bool, str]:
    """
    Check whether the player can build a lab in the given city.

    Rules:
    - City must have a lab_specialty (not all cities can host labs)
    - labs_in_city must be below max_labs_per_city

    Args:
        city: City dataclass.
        labs_in_city: Number of labs the player already owns in this city.
        constants: GameConstants.

    Returns:
        (True, "") on success, (False, reason) on failure.
    """
    if not city.lab_specialty:
        return False, f"{city.name} has no lab specialty — labs cannot be built here"
    max_labs = constants.economy.get("max_labs_per_city", 2)
    if labs_in_city >= max_labs:
        return False, f"Already at max labs ({max_labs}) in {city.name}"
    return True, ""


def build_cost(constants: GameConstants) -> int:
    """
    Return the cost to establish a new lab.

    Args:
        constants: GameConstants.

    Returns:
        Integer cost in USD.
    """
    return constants.economy.get("base_lab_cost", 50_000)


def build_lab(
    city: City,
    constants: GameConstants,
    rng: Optional[random.Random] = None,
) -> Lab:
    """
    Create a new Lab instance for the given city.

    Quality is rolled uniformly between lab_quality_min and lab_quality_max.

    Args:
        city: City where the lab is being built.
        constants: GameConstants.
        rng: Optional seeded Random.

    Returns:
        A new Lab dataclass instance.
    """
    r = rng or random
    qmin = constants.economy.get("lab_quality_min", 0.5)
    qmax = constants.economy.get("lab_quality_max", 1.5)
    quality = r.uniform(qmin, qmax)
    return Lab(
        city_id=city.id,
        drug_id=city.lab_specialty,  # type: ignore[arg-type]
        quality=round(quality, 3),
    )


# ---------------------------------------------------------------------------
# Daily production
# ---------------------------------------------------------------------------

def daily_yield(
    lab: Lab,
    constants: GameConstants,
    rng: Optional[random.Random] = None,
) -> int:
    """
    Compute a lab's daily drug production.

    Formula:
      yield = randint(production_min, production_max) × lab.quality

    Args:
        lab: Lab to produce from.
        constants: GameConstants.
        rng: Optional seeded Random.

    Returns:
        Integer units produced (0 if lab is destroyed).
    """
    if lab.destroyed:
        return 0
    r = rng or random
    pmin = constants.economy.get("lab_production_min", 5)
    pmax = constants.economy.get("lab_production_max", 20)
    base = r.randint(pmin, pmax)
    return max(0, round(base * lab.quality))


def advance_lab_day(
    lab: Lab,
    constants: GameConstants,
    heat_total: int,
    rng: Optional[random.Random] = None,
) -> int:
    """
    Advance a lab by one game day: produce drugs and check for raid.

    The lab is destroyed if a raid roll succeeds. Raid probability scales
    with total heat (heat_total / 400 × raid_base_probability).

    Args:
        lab: Lab to advance.
        constants: GameConstants.
        heat_total: Sum of all four heat tiers.
        rng: Optional seeded Random.

    Returns:
        Units produced this day (0 if raided or already destroyed).
    """
    if lab.destroyed:
        return 0
    r = rng or random

    # Raid check — probability scales with heat
    raid_base = constants.economy.get("lab_raid_base_probability", 0.02)
    heat_factor = min(1.0, heat_total / 400.0)
    raid_chance = raid_base + heat_factor * raid_base * 4
    if r.random() < raid_chance:
        lab.destroyed = True
        lab.days_active += 1
        return 0

    lab.days_active += 1
    return daily_yield(lab, constants, rng=r)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def labs_in_city(labs: list[dict], city_id: str) -> int:
    """
    Count active (non-destroyed) labs the player owns in a city.

    Args:
        labs: List of lab dicts from RunState.labs_owned.
        city_id: City to count for.

    Returns:
        Integer count.
    """
    return sum(
        1 for d in labs
        if d["city_id"] == city_id and not d.get("destroyed", False)
    )


def active_labs(labs: list[dict]) -> list[Lab]:
    """
    Return Lab instances for all non-destroyed labs.

    Args:
        labs: List of lab dicts from RunState.labs_owned.

    Returns:
        List of Lab instances.
    """
    return [Lab.from_dict(d) for d in labs if not d.get("destroyed", False)]
