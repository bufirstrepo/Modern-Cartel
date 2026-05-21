"""
Drug Wars Global — Loan shark system.
Debt accrual, hit-squad spawning, overdue logic (DESIGN.md §13).
Pure Python. Zero pygame imports.

Key rules (DESIGN.md §13):
- Starting debt: $5,000 at 10%/day compounding (sourced from constants.json)
- Player can borrow up to 2× cash on hand
- Debt overdue after loan_shark_default_days days without full repayment
- Hit squads spawn after overdue: hit_squad_count enemies, hit_squad_tier tier
- Hit squads re-spawn every hit_squad_respawn_days days while debt remains
"""

from __future__ import annotations

from dataclasses import dataclass

from models import GameConstants, RunState


# ---------------------------------------------------------------------------
# Debt state helpers
# ---------------------------------------------------------------------------

def is_overdue(run: RunState, constants: GameConstants) -> bool:
    """
    Return True if the loan is past its grace period.

    Args:
        run: Active RunState.
        constants: GameConstants.

    Returns:
        True if debt_days_overdue >= loan_shark_default_days.
    """
    if run.debt <= 0:
        return False
    return run.debt_days_overdue >= constants.economy["loan_shark_default_days"]


def days_until_overdue(run: RunState, constants: GameConstants) -> int:
    """
    Return how many days remain before the loan goes overdue.

    Args:
        run: Active RunState.
        constants: GameConstants.

    Returns:
        Non-negative integer. 0 means already overdue.
    """
    default_days = constants.economy["loan_shark_default_days"]
    remaining = default_days - run.debt_days_overdue
    return max(0, remaining)


# ---------------------------------------------------------------------------
# Daily tick
# ---------------------------------------------------------------------------

def tick_debt(run: RunState, constants: GameConstants) -> None:
    """
    Apply one day of loan shark interest and increment overdue counter.

    - Compounds debt at loan_shark_daily_interest rate (10%/day).
    - Increments debt_days_overdue.
    - No interest charged once debt reaches 0.

    Args:
        run: Active RunState to mutate.
        constants: GameConstants.
    """
    if run.debt <= 0:
        return
    rate = constants.economy["loan_shark_daily_interest"]
    run.debt = round(run.debt * (1.0 + rate), 2)
    run.debt_days_overdue += 1


# ---------------------------------------------------------------------------
# Borrow
# ---------------------------------------------------------------------------

def borrow(run: RunState, amount: float, constants: GameConstants) -> tuple[bool, str]:
    """
    Attempt to borrow from the loan shark.

    Rules:
    - Max borrow = 2× current cash on hand.
    - Cannot borrow if already overdue (loan shark won't extend more credit).

    Args:
        run: Active RunState to mutate.
        amount: Amount to borrow.
        constants: GameConstants.

    Returns:
        (True, "") on success, (False, reason) on failure.
    """
    if amount <= 0:
        return False, "Amount must be positive"
    if is_overdue(run, constants):
        return False, "Loan is overdue — loan shark won't extend more credit"
    max_amount = run.cash * constants.economy["loan_shark_max_borrow_multiplier"]
    if amount > max_amount:
        return False, f"Cannot borrow more than ${max_amount:,.0f} (2× cash on hand)"
    run.cash += amount
    run.debt += amount
    return True, ""


# ---------------------------------------------------------------------------
# Repay
# ---------------------------------------------------------------------------

def repay(run: RunState, amount: float) -> tuple[bool, str]:
    """
    Repay part or all of the loan shark debt.

    Args:
        run: Active RunState to mutate.
        amount: Amount to repay.

    Returns:
        (True, "") on success, (False, reason) on failure.
    """
    if amount <= 0:
        return False, "Amount must be positive"
    if run.debt <= 0:
        return False, "No debt to repay"
    if amount > run.cash:
        return False, "Insufficient cash"
    actual = min(amount, run.debt)
    run.cash -= actual
    run.debt -= actual
    if run.debt <= 0:
        run.debt = 0.0
        run.debt_days_overdue = 0
    return True, ""


# ---------------------------------------------------------------------------
# Hit squad
# ---------------------------------------------------------------------------

@dataclass
class HitSquad:
    """Describes a loan shark hit squad encounter."""
    tier: int           # weapon tier of the enemies
    count: int          # number of enemies
    debt_at_spawn: float


def should_spawn_hit_squad(run: RunState, constants: GameConstants) -> bool:
    """
    Return True if a hit squad should ambush the player this turn.

    Conditions:
    - Debt is overdue.
    - Current overdue day is a multiple of hit_squad_respawn_days.

    Args:
        run: Active RunState.
        constants: GameConstants.

    Returns:
        True if a hit squad should spawn.
    """
    if run.debt <= 0 or not is_overdue(run, constants):
        return False
    respawn_interval = constants.economy["hit_squad_respawn_days"]
    overdue_days = run.debt_days_overdue - constants.economy["loan_shark_default_days"]
    return overdue_days > 0 and overdue_days % respawn_interval == 0


def spawn_hit_squad(constants: GameConstants, current_debt: float) -> HitSquad:
    """
    Create a HitSquad encounter based on current constants.

    Args:
        constants: GameConstants.
        current_debt: Player's current debt (for record-keeping).

    Returns:
        HitSquad instance.
    """
    return HitSquad(
        tier=constants.economy["hit_squad_tier"],
        count=constants.economy["hit_squad_count"],
        debt_at_spawn=current_debt,
    )


# ---------------------------------------------------------------------------
# Debt summary
# ---------------------------------------------------------------------------

def debt_snapshot(run: RunState, constants: GameConstants) -> dict:
    """
    Return a summary of the player's debt situation.

    Args:
        run: Active RunState.
        constants: GameConstants.

    Returns:
        Dict with keys debt, days_overdue, is_overdue, days_until_overdue.
    """
    return {
        "debt":               round(run.debt, 2),
        "days_overdue":       run.debt_days_overdue,
        "is_overdue":         is_overdue(run, constants),
        "days_until_overdue": days_until_overdue(run, constants),
    }
