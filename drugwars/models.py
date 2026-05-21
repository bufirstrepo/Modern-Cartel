"""
Drug Wars Global — data model dataclasses.
Pure Python. Zero pygame imports. Fully testable in isolation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# ---------------------------------------------------------------------------
# Static game-data models (loaded once at startup from JSON)
# ---------------------------------------------------------------------------

@dataclass
class Neighborhood:
    """One of the six archetype neighborhoods within a city."""
    archetype: str           # slum, market, docks, nightlife, industrial, elite
    name: str                # city-specific neighbourhood name (e.g. "The Bronx")
    price_modifier: float    # 0.80 – 1.30


@dataclass
class City:
    """A city with its six neighborhoods, travel data, and special rules."""
    id: str
    name: str
    region: str
    country: str
    lab_specialty: Optional[str]
    heat_multiplier: float
    is_starter_city: bool
    has_bank: bool
    healing: list[str]              # ["clinic", "hospital"], ["hospital"], or []
    special_rules: Optional[str]    # "death_zone", "steroid_trap", "consumption_hub", or None
    neighborhoods: dict[str, Neighborhood]  # archetype -> Neighborhood

    # Optional city-specific extra fields (present on some cities)
    us_military_encounter_chance: Optional[float] = None
    hospital_quality_min: Optional[float] = None
    hospital_quality_max: Optional[float] = None
    consumption_hub_drugs: Optional[dict[str, float]] = None  # drug_id -> price multiplier


@dataclass
class Weapon:
    """One of the 30 weapons across 6 tiers."""
    id: str
    name: str
    street_name: Optional[str]
    tier: int                       # 1-6
    damage_min: int
    damage_max: int
    cost: int
    concealability: int             # 0-100; lower = harder to hide
    jam_chance: float               # per-shot miss probability
    heat_local: int
    heat_fbi: int
    heat_military: int
    heat_international: int
    regional_bonus: dict[str, float]  # city_id -> damage multiplier
    ammo_type: Optional[str]
    wipe_behavior: Optional[str] = None  # Tier 6 only


@dataclass
class Drug:
    """One of the 20 tradeable drugs."""
    id: str
    name: str
    drug_class: str    # cannabis, stimulant, opioid, psychedelic, dissociative
    tier: str          # starter, mid, premium, exotic
    global_average: float
    city_prices: dict[str, float]  # city_id -> base price


@dataclass
class SteroidCompound:
    """One of the 6 steroid compounds (self-use only, never tradeable)."""
    id: str
    name: str
    gameplay_role: str
    visual_form: str
    market_tier: str


@dataclass
class GameConstants:
    """
    All tunable balance values from constants.json.
    Stored as typed sub-dicts for easy access without magic strings.
    """
    travel: dict
    combat: dict
    customs: dict
    economy: dict
    starting_state: dict
    buyback_insurance: dict
    steroids: dict
    heat: dict
    corpse_loot: dict
    intra_city_events: dict
    server: dict
    concealability: dict
    healing: dict


# ---------------------------------------------------------------------------
# Run-time state models (mutable during a game session)
# ---------------------------------------------------------------------------

@dataclass
class PlayerProfile:
    """
    Persistent across all deaths and runs.
    Saved to player_profile.json via platformdirs.
    """
    profile_id: str
    player_name: str
    portrait_id: int                    # 1-24
    total_lifetime_earnings: int = 0
    nuclear_badges: list[str] = field(default_factory=list)
    runs_completed: int = 0
    has_buyback_insurance: bool = False


@dataclass
class RunState:
    """
    Wiped on death. Saved to run_state.json via platformdirs.
    All mutations go through GameState methods — never mutate fields directly.
    """
    # Money
    cash: float
    bank: float
    debt: float
    debt_days_overdue: int = 0

    # Inventory
    inventory: dict[str, int] = field(default_factory=dict)  # drug_id -> quantity
    inventory_capacity: int = 100

    # Location
    current_city: str = "nyc"
    current_neighborhood: str = "market"
    market_prices: dict[str, float] = field(default_factory=dict)

    # Combat
    health: int = 100
    weapons: list[str] = field(default_factory=list)  # weapon_ids owned

    # Heat (per-tier, 0-100)
    heat_local: int = 0
    heat_fbi: int = 0
    heat_military: int = 0
    heat_international: int = 0

    # Steroid system
    on_cycle: bool = False
    cycle_days_remaining: int = 0
    cycle_compounds: list[str] = field(default_factory=list)
    liver_health: int = 100
    kidney_health: int = 100
    cardio_health: int = 100
    cycle_buffs: dict[str, float] = field(default_factory=dict)

    # Labs
    labs_owned: list[dict] = field(default_factory=list)

    # Reputation & progression
    reputation: int = 0
    kills: int = 0

    # Server context
    server_mode: str = "offline"
    server_zone_id: Optional[str] = None
    last_sync: Optional[str] = None  # ISO datetime string

    @property
    def inventory_used(self) -> int:
        """Total units currently in inventory."""
        return sum(self.inventory.values())

    @property
    def inventory_free(self) -> int:
        """Remaining inventory capacity."""
        return self.inventory_capacity - self.inventory_used
