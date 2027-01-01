from decimal import Decimal

from trading.analytics import summarize_closed_trades


def test_analytics_calculates_profit_factor_expectancy_and_drawdown():
    trades = [
        {"status": "closed", "pnl": "100", "r_multiple": "2"},
        {"status": "closed", "pnl": "-40", "r_multiple": "-1"},
        {"status": "closed", "pnl": "20", "r_multiple": "0.5"},
        {"status": "open", "pnl": None, "r_multiple": None},
    ]
    result = summarize_closed_trades(trades)
    assert result["closed"] == 3
    assert result["wins"] == 2
    assert result["losses"] == 1
    assert result["win_rate"] == Decimal("200") / Decimal("3")
    assert result["total_pnl"] == Decimal("80")
    assert result["profit_factor"] == Decimal("3")
    assert result["expectancy"] == Decimal("80") / Decimal("3")
    assert result["max_drawdown"] == Decimal("40")
    assert result["total_r"] == Decimal("1.5")


def test_analytics_handles_no_closed_trades():
    result = summarize_closed_trades([{"status": "open", "pnl": None}])
    assert result["closed"] == 0
    assert result["profit_factor"] is None
    assert result["expectancy"] == Decimal("0")


def test_drawdown_uses_close_time_not_input_order():
    result = summarize_closed_trades([
        {"status": "closed", "pnl": "20", "closed_at": "2026-02-02T00:00:00Z"},
        {"status": "closed", "pnl": "-40", "closed_at": "2026-02-01T00:00:00Z"},
        {"status": "closed", "pnl": "100", "closed_at": "2026-01-31T00:00:00Z"},
    ])
    assert result["max_drawdown"] == Decimal("40")
