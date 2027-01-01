from decimal import Decimal
import pytest
from trading.calculations import calculate_gross_pnl, calculate_r_multiple


def test_long_trade_profit():
    assert calculate_gross_pnl("long", Decimal("100"), Decimal("110"), Decimal("2")) == Decimal("20")


def test_short_trade_profit():
    assert calculate_gross_pnl("short", Decimal("100"), Decimal("90"), Decimal("2")) == Decimal("20")


def test_loss_is_negative():
    assert calculate_gross_pnl("long", Decimal("100"), Decimal("95"), Decimal("1")) == Decimal("-5")


def test_r_multiple():
    assert calculate_r_multiple(Decimal("30"), Decimal("10")) == Decimal("3")


def test_zero_risk_rejected():
    with pytest.raises(ValueError):
        calculate_r_multiple(Decimal("10"), Decimal("0"))
