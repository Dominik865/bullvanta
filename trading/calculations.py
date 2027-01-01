"""Deterministic trade P/L and R-multiple calculations."""
from decimal import Decimal
from trading.models import Side


def calculate_gross_pnl(side: Side, entry_price: Decimal, exit_price: Decimal, quantity: Decimal) -> Decimal:
    direction = Decimal("1") if side == "long" else Decimal("-1")
    return (exit_price - entry_price) * quantity * direction


def calculate_r_multiple(pnl: Decimal, risk_amount: Decimal) -> Decimal:
    if risk_amount <= 0:
        raise ValueError("risk_amount must be greater than zero")
    return pnl / risk_amount
