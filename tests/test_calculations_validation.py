from decimal import Decimal

import pytest

from trading.calculations import calculate_gross_pnl, calculate_r_multiple


@pytest.mark.parametrize(
    ("side", "entry", "exit_price", "quantity", "expected"),
    [
        ("long", "100", "110", "2", "20"),
        ("short", "100", "90", "2", "20"),
        ("long", "100", "90", "2", "-20"),
    ],
)
def test_gross_pnl_direction(side, entry, exit_price, quantity, expected):
    assert calculate_gross_pnl(
        side, Decimal(entry), Decimal(exit_price), Decimal(quantity)
    ) == Decimal(expected)


def test_r_multiple_uses_recorded_risk():
    assert calculate_r_multiple(Decimal("150"), Decimal("50")) == Decimal("3")


def test_r_multiple_rejects_zero_or_negative_risk():
    for risk in (Decimal("0"), Decimal("-1")):
        with pytest.raises(ValueError):
            calculate_r_multiple(Decimal("10"), risk)
