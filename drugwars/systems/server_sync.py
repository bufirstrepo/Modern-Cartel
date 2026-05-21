"""
systems/server_sync.py — T3 supply/demand factor logic and server cache I/O.

Pure Python — zero network calls, zero pygame imports.
All networking lives in server_client.py.

T3 design (DESIGN.md §14.3):
  - Factor range: 0.7 – 1.5 (T3_FACTOR_MIN / T3_FACTOR_MAX)
  - Buying pushes factor up; selling pushes it down.
  - Decay brings factor back toward 1.0 on each update tick.
  - Offline mode: all factors default to 1.0.
"""

from __future__ import annotations

import json
import os
from typing import Optional

# Sentinel for "all factors are at baseline"
_EMPTY_T3: dict[str, dict[str, float]] = {}

_CACHE_FILENAME = "server_state.json"

# ── constants ─────────────────────────────────────────────────────────────────
#  These match constants.json  economy section; the functions accept a dict
#  so callers can override during tests.

_DEFAULT_MIN      = 0.7
_DEFAULT_MAX      = 1.5
_DELTA_PER_UNIT   = 0.0001   # ±0.01 per 100 units traded
_DECAY_RATE       = 0.05     # 5 % of (factor-1.0) decays toward 1.0 per tick


# ---------------------------------------------------------------------------
# Factor update
# ---------------------------------------------------------------------------

def update_t3(
    city_id: str,
    drug_id: str,
    qty: int,
    is_buy: bool,
    current_map: dict[str, dict[str, float]],
    constants: Optional[dict] = None,
) -> dict[str, dict[str, float]]:
    """
    Return a *new* T3 map after applying one trade.

    Args:
        city_id: City where the trade occurred.
        drug_id: Drug that was traded.
        qty:     Units bought or sold.
        is_buy:  True = buy (demand up → factor up); False = sell (factor down).
        current_map: Existing T3 map {city_id: {drug_id: factor}}.
        constants: Optional dict with 't3_factor_min' / 't3_factor_max' keys.

    Returns:
        Updated T3 map (shallow copy — does not mutate the input).
    """
    lo  = constants.get("t3_factor_min", _DEFAULT_MIN)  if constants else _DEFAULT_MIN
    hi  = constants.get("t3_factor_max", _DEFAULT_MAX)  if constants else _DEFAULT_MAX

    # Deep-copy only the affected city to avoid mutating the caller's map
    result: dict[str, dict[str, float]] = {
        city: dict(drugs) for city, drugs in current_map.items()
    }
    city_map = result.setdefault(city_id, {})
    current  = city_map.get(drug_id, 1.0)

    delta     = _DELTA_PER_UNIT * qty
    direction = 1.0 if is_buy else -1.0
    city_map[drug_id] = max(lo, min(hi, current + direction * delta))
    result[city_id] = city_map
    return result


def decay_t3(
    t3_map: dict[str, dict[str, float]],
    constants: Optional[dict] = None,
    decay_rate: float = _DECAY_RATE,
) -> dict[str, dict[str, float]]:
    """
    Drift all factors toward 1.0 by `decay_rate × (factor – 1.0)`.

    Called on each 5-minute server tick.  Offline clients never call this.

    Returns:
        New T3 map with decayed values.
    """
    lo = constants.get("t3_factor_min", _DEFAULT_MIN) if constants else _DEFAULT_MIN
    hi = constants.get("t3_factor_max", _DEFAULT_MAX) if constants else _DEFAULT_MAX

    result: dict[str, dict[str, float]] = {}
    for city_id, drug_map in t3_map.items():
        result[city_id] = {}
        for drug_id, factor in drug_map.items():
            delta          = (factor - 1.0) * decay_rate
            new_factor     = factor - delta
            result[city_id][drug_id] = max(lo, min(hi, new_factor))
    return result


# ---------------------------------------------------------------------------
# Disk cache (offline fallback)
# ---------------------------------------------------------------------------

def load_server_cache(save_dir: str) -> dict[str, dict[str, float]]:
    """
    Load the cached T3 map from *save_dir*/server_state.json.

    Returns an empty dict (all factors will default to 1.0) if the file
    does not exist or is corrupt.
    """
    path = os.path.join(save_dir, _CACHE_FILENAME)
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        t3 = data.get("t3", {})
        if isinstance(t3, dict):
            return t3
    except (json.JSONDecodeError, OSError):
        pass
    return {}


def save_server_cache(
    t3_map: dict[str, dict[str, float]],
    save_dir: str,
) -> None:
    """
    Persist the T3 map to *save_dir*/server_state.json.

    Silently swallows I/O errors so a full disk never crashes the game.
    """
    path = os.path.join(save_dir, _CACHE_FILENAME)
    try:
        os.makedirs(save_dir, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"t3": t3_map}, f, indent=2)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Convenience helpers
# ---------------------------------------------------------------------------

def get_factor(
    t3_map: dict[str, dict[str, float]],
    city_id: str,
    drug_id: str,
) -> float:
    """Return the T3 factor for one drug/city pair (defaults to 1.0)."""
    return t3_map.get(city_id, {}).get(drug_id, 1.0)


def merge_server_response(
    server_data: dict,
    constants: Optional[dict] = None,
) -> dict[str, dict[str, float]]:
    """
    Validate and clamp a raw T3 response from the master server.

    The server sends ``{"t3": {city_id: {drug_id: factor}}}``.  This
    function guards against malformed data from the wire.
    """
    lo = constants.get("t3_factor_min", _DEFAULT_MIN) if constants else _DEFAULT_MIN
    hi = constants.get("t3_factor_max", _DEFAULT_MAX) if constants else _DEFAULT_MAX

    result: dict[str, dict[str, float]] = {}
    raw_t3 = server_data.get("t3", {}) if isinstance(server_data, dict) else {}
    if not isinstance(raw_t3, dict):
        return result

    for city_id, drug_map in raw_t3.items():
        if not isinstance(drug_map, dict):
            continue
        result[city_id] = {}
        for drug_id, factor in drug_map.items():
            try:
                f = float(factor)
                result[city_id][drug_id] = max(lo, min(hi, f))
            except (TypeError, ValueError):
                result[city_id][drug_id] = 1.0
    return result
