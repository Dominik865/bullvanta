"""Broker-aware P/L primitives.

All inputs must use the broker's documented contract specifications.
No symbol defaults are assumed: XAUUSD and crypto contract sizes vary by broker.
"""
from decimal import Decimal


def calculate_instrument_gross_pnl(
    side: str,
    entry_price: Decimal,
    exit_price: Decimal,
    quantity: Decimal,
    contract_size: Decimal,
) -> Decimal:
    """Return gross P/L in the instrument's quote currency."""
    values = (entry_price, exit_price, quantity, contract_size)
    if side not in {"long", "short"}:
        raise ValueError("side must be 'long' or 'short'")
    if any(not value.is_finite() or value <= 0 for value in values):
        raise ValueError("prices, quantity and contract size must be finite and positive")
    direction = Decimal("1") if side == "long" else Decimal("-1")
    return (exit_price - entry_price) * quantity * contract_size * direction


def calculate_net_pnl(
    gross_pnl: Decimal,
    commission: Decimal = Decimal("0"),
    swap: Decimal = Decimal("0"),
    other_costs: Decimal = Decimal("0"),
) -> Decimal:
    """Subtract total round-trip costs, all denominated in one currency."""
    values = (gross_pnl, commission, swap, other_costs)
    if any(not value.is_finite() for value in values):
        raise ValueError("P/L and costs must be finite")
    if commission < 0 or other_costs < 0:
        raise ValueError("commission and other costs must be non-negative")
    return gross_pnl - commission - other_costs + swap
