"""
Drug Wars Global — GameState.
The single source of mutable truth for an active run.
Pure Python. Zero pygame imports. All scene and system code calls methods here;
nothing mutates RunState fields directly.
"""

from __future__ import annotations

import json
import os
import uuid
from typing import Optional

import platformdirs

from data_loader import GameData
from models import PlayerProfile, RunState

_APP_NAME = "DrugWarsGlobal"
_APP_AUTHOR = "DWG"

# Lazy import — server_client is optional at import time so tests that
# don't exercise networking don't need a live server.
try:
    from server_client import ServerClient as _ServerClient  # noqa: F401
    _ServerClientType = _ServerClient
except ImportError:
    _ServerClientType = None  # type: ignore


def _save_dir() -> str:
    """Return (and create if needed) the platform-specific save directory."""
    d = platformdirs.user_data_dir(_APP_NAME, _APP_AUTHOR)
    os.makedirs(d, exist_ok=True)
    return d


class GameState:
    """
    Owns PlayerProfile and RunState.  All gameplay mutations go through
    methods on this class; scenes and systems never touch the dataclasses
    directly.
    """

    def __init__(self, game_data: GameData) -> None:
        self.data: GameData = game_data
        self.profile: Optional[PlayerProfile] = None
        self.run: Optional[RunState] = None
        # ServerClient reference — set by main.py after attempting connect.
        # None = offline mode.  All methods guard against None.
        self.server_client: Optional[object] = None
        # Live T3 factor map fetched from master server.
        # None = offline; economy.calculate_price treats None as all-1.0.
        self.t3_cache: Optional[dict[str, dict[str, float]]] = None
        # Pending server mode chosen in ServerLobbyScene before a run exists.
        # Consumed by new_run() via CharacterSelectScene._commit().
        self.pending_server_mode: str = "offline"

    # -----------------------------------------------------------------------
    # Profile management
    # -----------------------------------------------------------------------

    def new_profile(self, player_name: str, portrait_id: int) -> None:
        """Create a fresh player profile. Called on first launch."""
        self.profile = PlayerProfile(
            profile_id=str(uuid.uuid4()),
            player_name=player_name,
            portrait_id=portrait_id,
        )

    def load_profile(self) -> bool:
        """
        Load player_profile.json from disk.

        Returns:
            True if a saved profile was found and loaded, False otherwise.
        """
        path = os.path.join(_save_dir(), "player_profile.json")
        if not os.path.exists(path):
            return False
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.profile = PlayerProfile(**data)
        return True

    def save_profile(self) -> None:
        """Persist PlayerProfile to disk."""
        if self.profile is None:
            return
        path = os.path.join(_save_dir(), "player_profile.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.profile.__dict__, f, indent=2)

    # -----------------------------------------------------------------------
    # Run management
    # -----------------------------------------------------------------------

    def new_run(
        self,
        starting_city: str,
        starter_weapon: str,
        server_mode: str = "offline",
    ) -> None:
        """
        Begin a new run from the meta starting state defined in constants.json.

        Args:
            starting_city: One of "nyc", "la", "miami".
            starter_weapon: One of "bat", "knife", "knuckles".
            server_mode: Game mode ("offline", "trade_hall", "war_zone", "friend_room").
        """
        ss = self.data.constants.starting_state
        self.run = RunState(
            cash=float(ss["cash"]),
            bank=0.0,
            debt=float(ss["debt"]),
            inventory_capacity=ss["inventory_capacity"],
            current_city=starting_city,
            current_neighborhood="market",
            health=ss["health"],
            weapons=[starter_weapon],
            liver_health=ss["liver_health"],
            kidney_health=ss["kidney_health"],
            cardio_health=ss["cardio_health"],
            server_mode=server_mode,
        )

    def load_run(self) -> bool:
        """
        Load run_state.json from disk.

        Returns:
            True if a saved run was found and loaded, False otherwise.
        """
        path = os.path.join(_save_dir(), "run_state.json")
        if not os.path.exists(path):
            return False
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.run = RunState(**data)
        return True

    def save_run(self) -> None:
        """Persist RunState to disk. Called after every meaningful action."""
        if self.run is None:
            return
        path = os.path.join(_save_dir(), "run_state.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.run.__dict__, f, indent=2)

    def wipe_run(self) -> None:
        """Delete run_state.json on death/arrest. Profile survives."""
        path = os.path.join(_save_dir(), "run_state.json")
        if os.path.exists(path):
            os.remove(path)
        self.run = None

    # -----------------------------------------------------------------------
    # Inventory mutations
    # -----------------------------------------------------------------------

    def buy_drug(self, drug_id: str, quantity: int, price_per_unit: float) -> bool:
        """
        Attempt to purchase `quantity` units of `drug_id` at `price_per_unit`.

        Args:
            drug_id: ID of the drug to buy.
            quantity: Number of units to purchase.
            price_per_unit: Current market price per unit (already computed by economy system).

        Returns:
            True on success, False if insufficient cash or inventory space.
        """
        assert self.run is not None, "buy_drug called with no active run"
        total_cost = price_per_unit * quantity
        if self.run.cash < total_cost:
            return False
        if self.run.inventory_free < quantity:
            return False
        self.run.cash -= total_cost
        self.run.inventory[drug_id] = self.run.inventory.get(drug_id, 0) + quantity
        self._report_trade(drug_id, quantity, is_buy=True)
        return True

    def sell_drug(self, drug_id: str, quantity: int, price_per_unit: float) -> bool:
        """
        Sell `quantity` units of `drug_id` at `price_per_unit`.

        Args:
            drug_id: ID of the drug to sell.
            quantity: Number of units to sell.
            price_per_unit: Current market price per unit.

        Returns:
            True on success, False if player doesn't own enough units.
        """
        assert self.run is not None, "sell_drug called with no active run"
        owned = self.run.inventory.get(drug_id, 0)
        if owned < quantity:
            return False
        self.run.cash += price_per_unit * quantity
        self.run.inventory[drug_id] = owned - quantity
        if self.run.inventory[drug_id] == 0:
            del self.run.inventory[drug_id]
        self._report_trade(drug_id, quantity, is_buy=False)
        return True

    # -----------------------------------------------------------------------
    # Travel
    # -----------------------------------------------------------------------

    def travel_to(self, city_id: str, neighborhood: str = "market") -> None:
        """
        Move the player to a new city and neighborhood.
        Local heat decays on city change (DESIGN.md §8).

        Args:
            city_id: Destination city ID.
            neighborhood: Starting neighborhood archetype in the destination.
        """
        assert self.run is not None, "travel_to called with no active run"
        if city_id != self.run.current_city:
            self.run.heat_local = 0  # local heat decays on city change
        self.run.current_city = city_id
        self.run.current_neighborhood = neighborhood

    def move_neighborhood(self, neighborhood: str) -> None:
        """
        Move within the current city to a different neighborhood.

        Args:
            neighborhood: Target neighborhood archetype.
        """
        assert self.run is not None, "move_neighborhood called with no active run"
        self.run.current_neighborhood = neighborhood

    # -----------------------------------------------------------------------
    # Combat / health
    # -----------------------------------------------------------------------

    def take_damage(self, amount: int) -> None:
        """
        Reduce player health by `amount`, floored at 0.

        Args:
            amount: Positive integer damage value.
        """
        assert self.run is not None, "take_damage called with no active run"
        self.run.health = max(0, self.run.health - amount)

    def heal(self, amount: int) -> None:
        """
        Restore player health by `amount`, capped at 100.

        Args:
            amount: Positive integer heal value.
        """
        assert self.run is not None, "heal called with no active run"
        self.run.health = min(100, self.run.health + amount)

    def heal_organs(self, pct: float) -> None:
        """
        Restore each organ toward 100 by `pct` of its current deficit.
        E.g. pct=1.0 → full restore; pct=0.60 → 60 % of deficit restored.

        Args:
            pct: Fraction in [0.0, 1.0].
        """
        assert self.run is not None, "heal_organs called with no active run"
        pct = max(0.0, min(1.0, pct))
        self.run.liver_health  = min(100, self.run.liver_health  + round((100 - self.run.liver_health)  * pct))
        self.run.kidney_health = min(100, self.run.kidney_health + round((100 - self.run.kidney_health) * pct))
        self.run.cardio_health = min(100, self.run.cardio_health + round((100 - self.run.cardio_health) * pct))

    @property
    def is_dead(self) -> bool:
        """True if the player has 0 HP."""
        return self.run is not None and self.run.health <= 0

    # -----------------------------------------------------------------------
    # Heat mutations
    # -----------------------------------------------------------------------

    def add_heat(
        self,
        local: int = 0,
        fbi: int = 0,
        military: int = 0,
        international: int = 0,
    ) -> None:
        """
        Increase heat tiers, capped at 100.  FBI/Military/International never decay.

        Args:
            local: Local heat to add.
            fbi: FBI heat to add.
            military: Military heat to add.
            international: International heat to add.
        """
        assert self.run is not None, "add_heat called with no active run"
        max_heat = self.data.constants.heat["tier_max"]
        self.run.heat_local = min(max_heat, self.run.heat_local + local)
        self.run.heat_fbi = min(max_heat, self.run.heat_fbi + fbi)
        self.run.heat_military = min(max_heat, self.run.heat_military + military)
        self.run.heat_international = min(max_heat, self.run.heat_international + international)

    # -----------------------------------------------------------------------
    # Bank / economy
    # -----------------------------------------------------------------------

    def spend_cash(self, amount: float) -> bool:
        """
        Deduct `amount` directly from cash (travel costs, purchases, etc.).

        Returns:
            True on success, False if amount exceeds cash on hand.
        """
        assert self.run is not None, "spend_cash called with no active run"
        if amount <= 0 or amount > self.run.cash:
            return False
        self.run.cash -= amount
        return True

    def sync_t3(self) -> None:
        """
        Fetch the latest T3 factor map from the master server and cache it.

        Called by the scene manager approximately every 5 minutes.
        Safe to call when offline — does nothing if server_client is None.
        """
        if self.server_client is None:
            return
        try:
            self.t3_cache = self.server_client.fetch_t3()  # type: ignore[attr-defined]
        except Exception:
            pass

    def _report_trade(self, drug_id: str, qty: int, is_buy: bool) -> None:
        """Fire-and-forget trade report to the master server."""
        if self.server_client is None or self.run is None:
            return
        try:
            self.server_client.report_trade(  # type: ignore[attr-defined]
                self.run.current_city,
                drug_id,
                qty,
                is_buy,
            )
        except Exception:
            pass

    def set_portrait(self, portrait_id: int) -> None:
        """
        Update the portrait selection on the active profile.

        Args:
            portrait_id: Portrait number (1-24).
        """
        assert self.profile is not None, "set_portrait called with no profile"
        self.profile.portrait_id = portrait_id

    def set_server_mode(self, mode: str) -> None:
        """
        Set the server_mode on the active run.

        Args:
            mode: One of 'offline', 'trade_hall', 'war_zone', 'friend_room'.
        """
        assert self.run is not None, "set_server_mode called with no active run"
        self.run.server_mode = mode

    def deposit(self, amount: float) -> bool:
        """
        Deposit cash into the bank.

        Returns:
            True on success, False if amount exceeds cash on hand.
        """
        assert self.run is not None, "deposit called with no active run"
        if amount <= 0 or amount > self.run.cash:
            return False
        self.run.cash -= amount
        self.run.bank += amount
        return True

    def withdraw(self, amount: float) -> bool:
        """
        Withdraw cash from the bank.

        Returns:
            True on success, False if amount exceeds bank balance.
        """
        assert self.run is not None, "withdraw called with no active run"
        if amount <= 0 or amount > self.run.bank:
            return False
        self.run.bank -= amount
        self.run.cash += amount
        return True

    def repay_debt(self, amount: float) -> bool:
        """
        Repay part or all of the loan shark debt.

        Returns:
            True on success, False if amount exceeds cash on hand or debt is 0.
        """
        assert self.run is not None, "repay_debt called with no active run"
        if amount <= 0 or self.run.debt <= 0 or amount > self.run.cash:
            return False
        actual = min(amount, self.run.debt)
        self.run.cash -= actual
        self.run.debt -= actual
        return True

    # -----------------------------------------------------------------------
    # Weapons
    # -----------------------------------------------------------------------

    def add_weapon(self, weapon_id: str) -> bool:
        """
        Add a weapon to the player's arsenal.

        Returns:
            True on success, False if weapon already owned.
        """
        assert self.run is not None, "add_weapon called with no active run"
        if weapon_id in self.run.weapons:
            return False
        self.run.weapons.append(weapon_id)
        return True

    def remove_weapon(self, weapon_id: str) -> bool:
        """
        Remove a weapon (confiscated, dropped, etc.).

        Returns:
            True on success, False if weapon not owned.
        """
        assert self.run is not None, "remove_weapon called with no active run"
        if weapon_id not in self.run.weapons:
            return False
        self.run.weapons.remove(weapon_id)
        return True

    def buy_weapon(self, weapon_id: str) -> bool:
        """
        Purchase a weapon from the market.

        Returns:
            True on success, False if insufficient cash or already owned.
        """
        assert self.run is not None, "buy_weapon called with no active run"
        weapon = self.data.get_weapon(weapon_id)
        if self.run.cash < weapon.cost:
            return False
        if weapon_id in self.run.weapons:
            return False
        self.run.cash -= weapon.cost
        self.run.weapons.append(weapon_id)
        return True

    # -----------------------------------------------------------------------
    # Steroid cycle
    # -----------------------------------------------------------------------

    def start_cycle(self, compounds: list[str], duration_days: int, dirty: bool = False) -> bool:
        """
        Begin a steroid cycle.

        Args:
            compounds: List of compound IDs (1-3 from the 6 available).
            duration_days: Planned cycle length (14-56 days).
            dirty: Whether the gear is black-market quality.

        Returns:
            True on success, False if already on a cycle or invalid compounds.
        """
        assert self.run is not None, "start_cycle called with no active run"
        constants = self.data.constants.steroids
        if len(compounds) < 1 or len(compounds) > constants["max_stack_size"]:
            return False
        self.run.on_cycle = True
        self.run.cycle_days_remaining = duration_days
        self.run.cycle_compounds = list(compounds)
        return True

    def end_cycle(self) -> None:
        """End the current steroid cycle."""
        assert self.run is not None, "end_cycle called with no active run"
        self.run.on_cycle = False
        self.run.cycle_days_remaining = 0
        self.run.cycle_compounds = []
        self.run.cycle_buffs = {}

    # -----------------------------------------------------------------------
    # Arrest / death outcomes
    # -----------------------------------------------------------------------

    def apply_arrest(self) -> None:
        """
        Apply the arrest outcome from DESIGN.md §11.4:
        - Lose 50% cash
        - If FBI heat >= 50, lose 50% bank
        - Confiscate all weapons
        - Drugs confiscated (wiped from inventory)
        """
        assert self.run is not None, "apply_arrest called with no active run"
        constants = self.data.constants.economy
        self.run.cash *= 1.0 - constants["arrest_cash_loss_percentage"]
        if self.run.heat_fbi >= self.data.constants.economy["bank_seizure_fbi_heat_threshold"]:
            self.run.bank *= 1.0 - constants["bank_seizure_percentage"]
        self.run.weapons = []
        self.run.inventory = {}

    def apply_death(self) -> None:
        """
        Handle player death:
        - Increment runs_completed on profile
        - Accumulate lifetime earnings
        - Wipe run state
        """
        assert self.run is not None, "apply_death called with no active run"
        if self.profile is not None:
            self.profile.runs_completed += 1
        self.wipe_run()

    # -----------------------------------------------------------------------
    # Buy-back insurance
    # -----------------------------------------------------------------------

    def purchase_buyback_insurance(self) -> bool:
        """
        Purchase buy-back insurance ($1M, non-stackable).

        Returns:
            True on success, False if insufficient cash or already owned.
        """
        assert self.run is not None and self.profile is not None
        constants = self.data.constants.buyback_insurance
        cost = constants["cost"]
        if self.run.cash < cost:
            return False
        if self.profile.has_buyback_insurance:
            return False
        self.run.cash -= cost
        self.profile.has_buyback_insurance = True
        return True

    def apply_buyback_respawn(self) -> None:
        """
        Consume buy-back insurance and respawn with the insured starting state.
        Resets all heat, organs, weapons. Preserves profile badges/name.
        """
        assert self.profile is not None
        constants = self.data.constants.buyback_insurance
        self.profile.has_buyback_insurance = False

        self.run = RunState(
            cash=float(constants["respawn_cash"]),
            bank=0.0,
            debt=float(constants["respawn_debt"]),
            current_city="nyc",
            current_neighborhood="market",
        )
