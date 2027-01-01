from decimal import Decimal
import pytest

from trading.broker_pnl import calculate_instrument_gross_pnl, calculate_net_pnl


def test_gold_like_contract_long():
    # Illustrative only: 1 lot × 100 units per lot × $10 price move.
    assert calculate_instrument_gross_pnl(
        "long", Decimal("2300"), Decimal("2310"), Decimal("1"), Decimal("100")
    ) == Decimal("1000")


def test_short_trade_reverses_direction():
    assert calculate_instrument_gross_pnl(
        "short", Decimal("100"), Decimal("90"), Decimal("2"), Decimal("1")
    ) == Decimal("20")


def test_net_pnl_subtracts_costs_and_adds_signed_swap():
    assert calculate_net_pnl(
        Decimal("100"), commission=Decimal("4"), swap=Decimal("-2"),
        other_costs=Decimal("1")
    ) == Decimal("93")


@pytest.mark.parametrize("quantity", [Decimal("0"), Decimal("-1"), Decimal("NaN")])
def test_rejects_invalid_quantity(quantity):
    with pytest.raises(ValueError):
        calculate_instrument_gross_pnl(
            "long", Decimal("10"), Decimal("11"), quantity, Decimal("1")
        )


def test_rejects_missing_or_invalid_contract_size():
    with pytest.raises(ValueError):
        calculate_instrument_gross_pnl(
            "long", Decimal("10"), Decimal("11"), Decimal("1"), Decimal("0")
        )
