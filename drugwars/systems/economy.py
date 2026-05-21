"""
Drug Wars Global — Economy system.
Implements the locked pricing formula from DESIGN.md §10.1.
Pure Python. Zero pygame imports.

Pricing formula:
  Final_Price = Base_City_Price
                × Neighborhood_Modifier
                × Volatility_Roll
                × Event_Multiplier
                × T3_Supply_Demand_Factor
"""

from __future__ import annotations

import random
from typing import Optional

from models import Drug, GameConstants


# ---------------------------------------------------------------------------
# Neighborhood modifiers (DESIGN.md §10.1 and §4)
# ---------------------------------------------------------------------------

NEIGHBORHOOD_MODIFIERS: dict[str, float] = {
    "slum":       0.80,
    "market":     1.00,
    "docks":      0.90,
    "nightlife":  1.15,
    "industrial": 0.95,
    "elite":      1.30,
}


def neighborhood_modifier(archetype: str) -> float:
    """
    Return the price modifier for a neighborhood archetype.

    Args:
        archetype: One of slum, market, docks, nightlife, industrial, elite.

    Returns:
        Float multiplier (0.80 – 1.30).

    Raises:
        KeyError: If archetype is not recognised.
    """
    if archetype not in NEIGHBORHOOD_MODIFIERS:
        raise KeyError(f"Unknown neighborhood archetype: '{archetype}'")
    return NEIGHBORHOOD_MODIFIERS[archetype]


# ---------------------------------------------------------------------------
# Volatility roll
# ---------------------------------------------------------------------------

def volatility_roll(constants: GameConstants, rng: Optional[random.Random] = None) -> float:
    """
    Roll a random volatility multiplier for the current day.

    Volatility is ±0–40% (DESIGN.md §10.1), uniform between
    (1 - volatility_max_pct) and (1 + volatility_max_pct).

    Args:
        constants: GameConstants with economy sub-dict.
        rng: Optional seeded random.Random instance (for testing).

    Returns:
        Float multiplier in the range [0.60, 1.40].
    """
    r = rng or random
    vmin = constants.economy["volatility_min_pct"]
    vmax = constants.economy["volatility_max_pct"]
    delta = r.uniform(vmin, vmax)
    sign = r.choice([-1, 1])
    return 1.0 + sign * delta


# ---------------------------------------------------------------------------
# Event multiplier
# ---------------------------------------------------------------------------

def event_multiplier(
    drug_id: str,
    city_id: str,
    active_events: list[dict],
) -> float:
    """
    Combine all active market event multipliers that apply to this drug/city.

    Each event dict may contain:
      - affects_drugs: list[str] — drug_ids affected
      - applies_in_cities: list[str] — city_ids (absent = all cities)
      - price_multiplier_min / price_multiplier_max: range to sample from

    Args:
        drug_id: Drug being priced.
        city_id: City where pricing is computed.
        active_events: List of currently active market-event dicts.

    Returns:
        Combined multiplicative factor (1.0 if no events apply).
    """
    combined = 1.0
    for event in active_events:
        # Check city applicability
        applies_in = event.get("applies_in_cities")
        if applies_in and city_id not in applies_in:
            continue
        # Check drug applicability
        affected_drugs = event.get("affects_drugs")
        if affected_drugs and drug_id not in affected_drugs:
            continue
        # Sample a multiplier from the event's range
        lo = event.get("price_multiplier_min", 1.0)
        hi = event.get("price_multiplier_max", 1.0)
        combined *= random.uniform(lo, hi)
    return combined


# ---------------------------------------------------------------------------
# T3 supply/demand factor
# ---------------------------------------------------------------------------

def t3_factor(
    drug_id: str,
    city_id: str,
    server_t3: Optional[dict[str, dict[str, float]]] = None,
    constants: Optional[GameConstants] = None,
) -> float:
    """
    Return the T3 (real-time server supply/demand) factor.

    In offline mode, or when the server hasn't synced, defaults to 1.0.
    In online mode the server pushes a nested dict:
      server_t3[city_id][drug_id] = factor

    Args:
        drug_id: Drug being priced.
        city_id: City where pricing is computed.
        server_t3: Optional live T3 map from the server (None = offline).
        constants: GameConstants (used for factor bounds if clamping needed).

    Returns:
        Float T3 factor (0.7–1.5 when online, 1.0 when offline).
    """
    if server_t3 is None:
        return 1.0
    city_map = server_t3.get(city_id, {})
    raw = city_map.get(drug_id, 1.0)
    # Clamp to design bounds from constants (if provided)
    if constants:
        lo = constants.economy.get("t3_factor_min", 0.7)
        hi = constants.economy.get("t3_factor_max", 1.5)
        return max(lo, min(hi, raw))
    return raw


# ---------------------------------------------------------------------------
# London consumption hub premium
# ---------------------------------------------------------------------------

def london_premium(drug_id: str, city_id: str, cities: dict) -> float:
    """
    Apply London's special cocaine/MDMA demand premium (DESIGN.md §4.3).

    The hub premium is already baked into the base prices in drugs.json
    for London, so this function returns 1.0 (no additional adjustment).
    It exists as a named hook so future tuning is explicit.

    Args:
        drug_id: Drug being priced.
        city_id: City being priced in.
        cities: Loaded city dict.

    Returns:
        1.0 always — premium is in drugs.json base prices.
    """
    return 1.0


# ---------------------------------------------------------------------------
# Core pricing function
# ---------------------------------------------------------------------------

def calculate_price(
    drug: Drug,
    city_id: str,
    neighborhood: str,
    constants: GameConstants,
    active_events: Optional[list[dict]] = None,
    server_t3: Optional[dict[str, dict[str, float]]] = None,
    rng: Optional[random.Random] = None,
) -> float:
    """
    Compute the final market price for one unit of a drug.

    Formula (DESIGN.md §10.1):
      Final_Price = Base_City_Price
                    × Neighborhood_Modifier
                    × Volatility_Roll
                    × Event_Multiplier
                    × T3_Supply_Demand_Factor

    Args:
        drug: Drug dataclass instance.
        city_id: City where the drug is being bought/sold.
        neighborhood: Neighborhood archetype (slum, market, …).
        constants: GameConstants for volatility bounds.
        active_events: Currently active market events (empty list = none).
        server_t3: Live T3 factor map from server (None = offline).
        rng: Optional seeded random.Random for deterministic tests.

    Returns:
        Final price per unit as a float, floored at 0.01.
    """
    if city_id not in drug.city_prices:
        raise KeyError(f"Drug '{drug.id}' has no base price for city '{city_id}'")

    base = drug.city_prices[city_id]
    nb_mod = neighborhood_modifier(neighborhood)
    vol = volatility_roll(constants, rng=rng)
    evt = event_multiplier(drug.id, city_id, active_events or [])
    t3 = t3_factor(drug.id, city_id, server_t3, constants)

    price = base * nb_mod * vol * evt * t3
    return max(0.01, round(price, 2))


# ---------------------------------------------------------------------------
# Bank interest (DESIGN.md §10.2)
# ---------------------------------------------------------------------------

def apply_bank_interest(balance: float, constants: GameConstants) -> float:
    """
    Apply one day's bank interest (2% daily, compounding).

    Args:
        balance: Current bank balance.
        constants: GameConstants with economy sub-dict.

    Returns:
        New bank balance after interest.
    """
    rate = constants.economy["bank_daily_interest"]
    return round(balance * (1.0 + rate), 2)


# ---------------------------------------------------------------------------
# Loan shark interest (DESIGN.md §10.3)
# ---------------------------------------------------------------------------

def apply_loan_interest(debt: float, constants: GameConstants) -> float:
    """
    Apply one day's loan shark interest (10% daily, compounding).

    Args:
        debt: Current outstanding debt.
        constants: GameConstants with economy sub-dict.

    Returns:
        New debt after daily interest, rounded to 2 decimal places.
    """
    rate = constants.economy["loan_shark_daily_interest"]
    return round(debt * (1.0 + rate), 2)


def max_borrow_amount(cash_on_hand: float, constants: GameConstants) -> float:
    """
    Maximum amount the loan shark will lend (2× cash on hand).

    Args:
        cash_on_hand: Player's current cash.
        constants: GameConstants.

    Returns:
        Maximum borrowable amount.
    """
    multiplier = constants.economy["loan_shark_max_borrow_multiplier"]
    return cash_on_hand * multiplier
