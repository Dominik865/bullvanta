from decimal import Decimal
import pytest

from trading.calendar import build_month_calendar


def test_calendar_groups_opened_and_closed_trades_by_day():
    trades = [
        {"opened_at": "2026-12-02T09:00:00+00:00",
         "closed_at": "2026-12-03T10:00:00+00:00", "pnl": "25.5"},
        {"opened_at": "2026-12-03T11:00:00+00:00",
         "closed_at": "2026-12-03T12:00:00+00:00", "pnl": "-5"},
        {"opened_at": "2027-01-01T09:00:00+00:00",
         "closed_at": None, "pnl": None},
    ]
    result = build_month_calendar(trades, 2026, 12)
    assert result["2026-12-02"]["opened"] == 1
    assert result["2026-12-03"]["opened"] == 1
    assert result["2026-12-03"]["closed"] == 2
    assert result["2026-12-03"]["pnl"] == Decimal("20.5")
    assert "2027-01-01" not in result


def test_calendar_rejects_invalid_month():
    with pytest.raises(ValueError):
        build_month_calendar([], 2026, 13)


def test_calendar_handles_missing_pnl():
    result = build_month_calendar([
        {"opened_at": "2026-12-03T11:00:00Z",
         "closed_at": "2026-12-03T12:00:00Z", "pnl": None}
    ], 2026, 12)
    assert result["2026-12-03"]["pnl"] == Decimal("0")
