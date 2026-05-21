"""
Drug Wars Global — Travel system.
Implements the travel cost formula from DESIGN.md §22.
Pure Python. Zero pygame imports.

Travel cost formula:
  Final_Cost = Base_Route_Cost
               × Risk_Multiplier      (1.60 on high-risk direct routes)
               × Fluctuation_Roll     (0.82 – 1.28, from constants.json)
"""

from __future__ import annotations

import random
from typing import Optional

from data_loader import GameData
from models import GameConstants


# ---------------------------------------------------------------------------
# Route cost lookup
# ---------------------------------------------------------------------------

def base_route_cost(
    origin: str,
    destination: str,
    game_data: GameData,
) -> Optional[int]:
    """
    Look up the base travel cost between two cities.

    Tries both key orderings since the JSON is asymmetrically keyed but
    semantically symmetric.

    Args:
        origin: Origin city ID.
        destination: Destination city ID.
        game_data: Loaded GameData instance.

    Returns:
        Base cost in USD, or None if no direct route exists.
    """
    key = game_data.route_key(origin, destination)
    return game_data.travel_routes.get(key)


def find_cheapest_2hop(
    origin: str,
    destination: str,
    game_data: GameData,
) -> Optional[int]:
    """
    Find the cheapest 2-hop path between two cities with no direct route.

    Iterates all possible intermediate cities and returns the lowest
    sum of the two legs.

    Args:
        origin: Origin city ID.
        destination: Destination city ID.
        game_data: Loaded GameData instance.

    Returns:
        Cheapest 2-hop cost in USD, or None if no path found.
    """
    best: Optional[int] = None
    for via in game_data.cities:
        if via in (origin, destination):
            continue
        leg1 = base_route_cost(origin, via, game_data)
        leg2 = base_route_cost(via, destination, game_data)
        if leg1 is not None and leg2 is not None:
            total = leg1 + leg2
            if best is None or total < best:
                best = total
    return best


# ---------------------------------------------------------------------------
# Risk multiplier
# ---------------------------------------------------------------------------

def risk_multiplier(
    origin: str,
    destination: str,
    game_data: GameData,
) -> float:
    """
    Return the risk multiplier for a direct route.

    High-risk routes (e.g. Kabul → NYC) carry a 1.60× multiplier per
    DESIGN.md §22.3.  All other routes are 1.0×.

    Args:
        origin: Origin city ID.
        destination: Destination city ID.
        game_data: Loaded GameData instance.

    Returns:
        1.60 for high-risk routes, 1.0 otherwise.
    """
    if game_data.is_high_risk_route(origin, destination):
        return game_data.constants.travel["high_risk_route_multiplier"]
    return 1.0


# ---------------------------------------------------------------------------
# Fluctuation roll
# ---------------------------------------------------------------------------

def fluctuation_roll(
    constants: GameConstants,
    rng: Optional[random.Random] = None,
) -> float:
    """
    Roll a random travel-cost fluctuation multiplier.

    Range: [fluctuation_min, fluctuation_max] from constants.json (0.82–1.28).

    Args:
        constants: GameConstants with travel sub-dict.
        rng: Optional seeded Random for deterministic tests.

    Returns:
        Float multiplier between 0.82 and 1.28.
    """
    r = rng or random
    lo = constants.travel["fluctuation_min"]
    hi = constants.travel["fluctuation_max"]
    return r.uniform(lo, hi)


# ---------------------------------------------------------------------------
# Final cost calculation
# ---------------------------------------------------------------------------

def calculate_travel_cost(
    origin: str,
    destination: str,
    game_data: GameData,
    rng: Optional[random.Random] = None,
) -> Optional[int]:
    """
    Compute the final travel cost between two cities.

    Formula (DESIGN.md §22.1):
      Final_Cost = Base_Route_Cost × Risk_Multiplier × Fluctuation_Roll

    If no direct route exists, falls back to the cheapest 2-hop path
    (no risk premium on 2-hop routes — breaking the trip avoids it).

    Args:
        origin: Origin city ID.
        destination: Destination city ID.
        game_data: Loaded GameData instance.
        rng: Optional seeded Random for tests.

    Returns:
        Final cost in USD (integer), or None if no route found.
    """
    if origin == destination:
        return 0

    base = base_route_cost(origin, destination, game_data)
    if base is not None:
        rm = risk_multiplier(origin, destination, game_data)
        fl = fluctuation_roll(game_data.constants, rng=rng)
        return max(1, round(base * rm * fl))

    # Fall back to cheapest 2-hop (no risk premium)
    two_hop = find_cheapest_2hop(origin, destination, game_data)
    if two_hop is not None:
        fl = fluctuation_roll(game_data.constants, rng=rng)
        return max(1, round(two_hop * fl))

    return None


# ---------------------------------------------------------------------------
# Intra-city travel
# ---------------------------------------------------------------------------

def intra_city_cost() -> int:
    """
    Return the cost of intra-city travel (within a single city's neighborhoods).

    Intra-city travel is currently free (the cost is time, not cash).

    Returns:
        0 — intra-city movement costs no cash.
    """
    return 0


def triggers_intra_city_event(
    constants: GameConstants,
    rng: Optional[random.Random] = None,
) -> bool:
    """
    Determine whether an intra-city travel action triggers a random event.

    20% chance per DESIGN.md §15 / constants.json intra_city_events.probability.

    Args:
        constants: GameConstants.
        rng: Optional seeded Random.

    Returns:
        True if an event is triggered.
    """
    r = rng or random
    return r.random() < constants.intra_city_events["probability"]
