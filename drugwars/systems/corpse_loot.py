"""
Drug Wars Global — Corpse loot system.
War Zone dead-body persistence and search/loot mechanics (DESIGN.md §14).
Pure Python. Zero pygame imports.

Key rules (DESIGN.md §14):
- Bodies persist for corpse_loot.decay_days game days (default 30)
- Searching a body costs search_action_day_cost days
- Search roll: d100 + freshness_bonus ≥ search_roll_target (50)
- Freshness bonus decays linearly from max to min over decay_days
- Value bonus on success: +0–20% over base loot value
- Only available in war_zone and friend_room_war server modes
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Optional

from models import GameConstants


# ---------------------------------------------------------------------------
# Corpse dataclass (stored as dict in server sync layer)
# ---------------------------------------------------------------------------

@dataclass
class Corpse:
    """Represents a dead player's body in the War Zone."""
    player_id: str
    city_id: str
    neighborhood: str
    cash_loot: float
    drug_loot: dict[str, int]       # drug_id -> quantity
    weapon_loot: list[str]          # weapon_ids
    day_of_death: int               # game day number
    searched_by: list[str] = field(default_factory=list)  # player_ids who already looted

    def to_dict(self) -> dict:
        return {
            "player_id":    self.player_id,
            "city_id":      self.city_id,
            "neighborhood": self.neighborhood,
            "cash_loot":    self.cash_loot,
            "drug_loot":    self.drug_loot,
            "weapon_loot":  self.weapon_loot,
            "day_of_death": self.day_of_death,
            "searched_by":  self.searched_by,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Corpse":
        return cls(
            player_id=d["player_id"],
            city_id=d["city_id"],
            neighborhood=d["neighborhood"],
            cash_loot=d["cash_loot"],
            drug_loot=d["drug_loot"],
            weapon_loot=d["weapon_loot"],
            day_of_death=d["day_of_death"],
            searched_by=d.get("searched_by", []),
        )


# ---------------------------------------------------------------------------
# Freshness bonus
# ---------------------------------------------------------------------------

def freshness_bonus(
    corpse: Corpse,
    current_day: int,
    constants: GameConstants,
) -> int:
    """
    Compute the freshness bonus for searching a corpse.

    Decays linearly from freshness_bonus_max to freshness_bonus_min over
    decay_days. Returns 0 once the corpse has fully decayed.

    Args:
        corpse: Target corpse.
        current_day: Current game day number.
        constants: GameConstants.

    Returns:
        Integer freshness bonus to add to the search roll.
    """
    cl = constants.corpse_loot
    decay_days = cl["decay_days"]
    age = current_day - corpse.day_of_death
    if age >= decay_days:
        return 0
    b_max = cl["freshness_bonus_max"]
    b_min = cl["freshness_bonus_min"]
    fraction = 1.0 - (age / decay_days)
    return round(b_min + fraction * (b_max - b_min))


# ---------------------------------------------------------------------------
# Decay check
# ---------------------------------------------------------------------------

def is_decayed(
    corpse: Corpse,
    current_day: int,
    constants: GameConstants,
) -> bool:
    """
    Return True if the corpse has exceeded its decay period.

    Args:
        corpse: Target corpse.
        current_day: Current game day.
        constants: GameConstants.

    Returns:
        True if the body has disappeared.
    """
    age = current_day - corpse.day_of_death
    return age >= constants.corpse_loot["decay_days"]


# ---------------------------------------------------------------------------
# Search roll
# ---------------------------------------------------------------------------

def roll_search(
    corpse: Corpse,
    searcher_id: str,
    current_day: int,
    constants: GameConstants,
    rng: Optional[random.Random] = None,
) -> tuple[bool, str]:
    """
    Attempt to search and loot a corpse.

    Conditions checked:
    - Corpse must not be decayed.
    - Searcher must not have already looted this body.
    - Roll: d100 + freshness_bonus ≥ search_roll_target.

    Args:
        corpse: Target corpse.
        searcher_id: Player ID attempting the loot.
        current_day: Current game day.
        constants: GameConstants.
        rng: Optional seeded Random.

    Returns:
        (True, "") on success, (False, reason) on failure.
    """
    if is_decayed(corpse, current_day, constants):
        return False, "Body has decayed — nothing left to loot"
    if searcher_id in corpse.searched_by:
        return False, "You have already looted this body"

    r = rng or random
    bonus = freshness_bonus(corpse, current_day, constants)
    roll = r.randint(1, 100) + bonus
    target = constants.corpse_loot["search_roll_target"]
    if roll < target:
        return False, f"Search failed (roll {roll} vs target {target})"

    corpse.searched_by.append(searcher_id)
    return True, ""


# ---------------------------------------------------------------------------
# Value bonus
# ---------------------------------------------------------------------------

def loot_value_bonus(
    base_cash: float,
    constants: GameConstants,
    rng: Optional[random.Random] = None,
) -> float:
    """
    Apply a random value bonus (0–20%) to the cash loot on a successful search.

    Args:
        base_cash: Base cash from the corpse.
        constants: GameConstants.
        rng: Optional seeded Random.

    Returns:
        Final cash loot including the bonus.
    """
    r = rng or random
    bonus_pct = r.uniform(0.0, constants.corpse_loot["value_bonus_max"] / 100.0)
    return round(base_cash * (1.0 + bonus_pct), 2)


# ---------------------------------------------------------------------------
# Mode check
# ---------------------------------------------------------------------------

def loot_enabled_in_mode(server_mode: str, constants: GameConstants) -> bool:
    """
    Return True if corpse looting is enabled in the current server mode.

    Args:
        server_mode: Current server mode string.
        constants: GameConstants.

    Returns:
        True if the mode is in corpse_loot.enabled_in_modes.
    """
    return server_mode in constants.corpse_loot["enabled_in_modes"]


# ---------------------------------------------------------------------------
# Purge decayed bodies
# ---------------------------------------------------------------------------

def purge_decayed(
    corpses: list[dict],
    current_day: int,
    constants: GameConstants,
) -> list[dict]:
    """
    Remove decayed corpses from a list of corpse dicts.

    Args:
        corpses: List of corpse dicts.
        current_day: Current game day.
        constants: GameConstants.

    Returns:
        Filtered list with only non-decayed bodies.
    """
    return [
        d for d in corpses
        if not is_decayed(Corpse.from_dict(d), current_day, constants)
    ]
