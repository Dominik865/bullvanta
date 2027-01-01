"""Monthly trading-calendar aggregation for journal entries."""
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal


def _date_part(value: str | datetime | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date()


def build_month_calendar(trades: list[dict], year: int, month: int) -> dict[str, dict]:
    """Group opened/closed trades and realised gross P/L by calendar day."""
    if month < 1 or month > 12:
        raise ValueError("month must be between 1 and 12")
    days = defaultdict(lambda: {
        "opened": 0, "closed": 0, "pnl": Decimal("0")
    })
    for trade in trades:
        opened = _date_part(trade.get("opened_at"))
        if opened and opened.year == year and opened.month == month:
            days[opened.isoformat()]["opened"] += 1
        closed = _date_part(trade.get("closed_at"))
        if closed and closed.year == year and closed.month == month:
            item = days[closed.isoformat()]
            item["closed"] += 1
            if trade.get("pnl") is not None:
                item["pnl"] += Decimal(str(trade["pnl"]))
    return dict(sorted(days.items()))
