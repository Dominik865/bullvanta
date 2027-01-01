"""Trading calendar aggregation helpers for BullVanta."""
from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date, datetime
from math import isfinite
from typing import Any


def _parse_date(value: Any) -> date | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date()
    except (TypeError, ValueError):
        return None


def trade_activity_date(trade: dict[str, Any]) -> date | None:
    """Use close date for closed trades, open date for open trades, then creation date."""
    status = str(trade.get("trade_status") or "").lower()
    preferred = trade.get("closed_at") if status == "closed" else trade.get("opened_at")
    return _parse_date(preferred) or _parse_date(trade.get("opened_at")) or _parse_date(trade.get("created_at"))


def _amount(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return None
    return amount if isfinite(amount) else None


def summarize_month(trades: list[dict[str, Any]], year: int, month: int) -> dict[str, Any]:
    """Summarise activity by day without combining different currencies."""
    calendar.monthrange(year, month)  # validate year/month
    daily_counts: dict[int, int] = defaultdict(int)
    daily_closed_counts: dict[int, int] = defaultdict(int)
    daily_pnl: dict[int, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    monthly_pnl: dict[str, float] = defaultdict(float)
    monthly_closed = 0
    monthly_open = 0
    undated = 0

    for trade in trades:
        activity_date = trade_activity_date(trade)
        if activity_date is None:
            undated += 1
            continue
        if activity_date.year != year or activity_date.month != month:
            continue
        day = activity_date.day
        daily_counts[day] += 1
        status = str(trade.get("trade_status") or "").lower()
        if status == "open":
            monthly_open += 1
        elif status == "closed":
            monthly_closed += 1
            amount = _amount(trade.get("pnl_amount"))
            if amount is not None:
                currency = str(trade.get("currency") or "USD").strip().upper() or "USD"
                daily_pnl[day][currency] += amount
                monthly_pnl[currency] += amount
                daily_closed_counts[day] += 1

    return {
        "year": year,
        "month": month,
        "days_in_month": calendar.monthrange(year, month)[1],
        "first_weekday": calendar.monthrange(year, month)[0],
        "daily_counts": dict(daily_counts),
        "daily_closed_counts": dict(daily_closed_counts),
        "daily_pnl": {day: dict(values) for day, values in daily_pnl.items()},
        "monthly_pnl": dict(monthly_pnl),
        "monthly_closed": monthly_closed,
        "monthly_open": monthly_open,
        "undated_trades": undated,
    }
