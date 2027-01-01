from datetime import datetime, timezone
from decimal import Decimal
import pytest
from pydantic import ValidationError
from trading.models import TradeInput


def valid_trade(**overrides):
    data = {
        "symbol": "xauusd",
        "side": "long",
        "entry_price": "2650.5",
        "quantity": "0.2",
        "opened_at": datetime(2026, 12, 1, tzinfo=timezone.utc),
    }
    data.update(overrides)
    return TradeInput(**data)


def test_symbol_is_normalized():
    assert valid_trade().symbol == "XAUUSD"


def test_blank_symbol_is_rejected_after_trimming():
    with pytest.raises(ValidationError):
        valid_trade(symbol="   ")


def test_trade_accepts_positive_prices_and_quantity():
    trade = valid_trade()
    assert trade.entry_price == Decimal("2650.5")
    assert trade.quantity == Decimal("0.2")


@pytest.mark.parametrize("field", ["entry_price", "quantity", "risk_amount"])
def test_non_finite_numeric_values_are_rejected(field):
    with pytest.raises(ValidationError):
        valid_trade(**{field: "NaN"})


def test_zero_entry_price_is_rejected():
    with pytest.raises(ValidationError):
        valid_trade(entry_price="0")


def test_close_date_before_open_date_is_rejected():
    with pytest.raises(ValidationError):
        valid_trade(
            exit_price="2660",
            closed_at=datetime(2026, 11, 30, tzinfo=timezone.utc),
        )


def test_closed_trade_requires_exit_price():
    with pytest.raises(ValidationError):
        valid_trade(closed_at=datetime(2026, 12, 2, tzinfo=timezone.utc))
