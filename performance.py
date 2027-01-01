"""Currency-aware trading performance calculations for BullVanta.

Only closed trades with a recorded P/L contribute to realised monetary metrics.
R-multiples are used only when explicitly stored in pnl_r.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from math import isfinite
from typing import Any


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if isfinite(number) else None


def _date(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def _outcome(trade: dict[str, Any], pnl: float) -> str:
    explicit = str(trade.get("outcome") or "").lower()
    if explicit in {"win", "loss", "breakeven"}:
        return explicit
    return "win" if pnl > 0 else "loss" if pnl < 0 else "breakeven"


def _currency_stats(items: list[dict[str, Any]]) -> dict[str, Any]:
    values = [item["pnl"] for item in items]
    wins = [value for value in values if value > 0]
    losses = [value for value in values if value < 0]
    breakeven = sum(value == 0 for value in values)
    gross_profit = sum(wins)
    gross_loss = abs(sum(losses))
    peak = 0.0
    running = 0.0
    max_drawdown = 0.0
    # Drawdown requires a reliable close-time sequence; undated trades remain in P&L\n    # totals but are excluded from the drawdown path.\n    dated_items = [item for item in items if item["closed_at"] is not None]\n    for item in sorted(dated_items, key=lambda row: row["closed_at"]):
        running += item["pnl"]
        peak = max(peak, running)
        max_drawdown = max(max_drawdown, peak - running)

    r_values = [item["r"] for item in items if item["r"] is not None]
    r_wins = [value for value in r_values if value > 0]
    r_losses = [value for value in r_values if value < 0]
    monthly: dict[str, float] = defaultdict(float)
    yearly: dict[str, float] = defaultdict(float)
    undated = 0
    for item in items:
        closed_at = item["closed_at"]
        if closed_at is None:
            undated += 1
            continue
        monthly[closed_at.strftime("%Y-%m")] += item["pnl"]
        yearly[closed_at.strftime("%Y")] += item["pnl"]

    return {
        "closed_trades_with_pnl": len(values),
        "wins": len(wins),
        "losses": len(losses),
        "breakeven": breakeven,
        "win_rate": len(wins) / (len(wins) + len(losses)) * 100 if wins or losses else None,
        "net_pnl": sum(values),
        "gross_profit": gross_profit,
        "gross_loss": gross_loss,
        "profit_factor": gross_profit / gross_loss if gross_loss else None,
        "average_win": sum(wins) / len(wins) if wins else None,
        "average_loss": sum(losses) / len(losses) if losses else None,
        "max_realised_pnl_drawdown": max_drawdown,
        "r_trade_count": len(r_values),
        "average_r": sum(r_values) / len(r_values) if r_values else None,
        "net_r": sum(r_values) if r_values else None,
        "r_win_rate": len(r_wins) / (len(r_wins) + len(r_losses)) * 100 if r_wins or r_losses else None,
        "monthly_pnl": dict(sorted(monthly.items())),
        "yearly_pnl": dict(sorted(yearly.items())),
        "undated_closed_trades": undated,
    }


def calculate_performance(trades: list[dict[str, Any]]) -> dict[str, Any]:
    """Return accurate realised performance, grouped by account currency."""
    open_count = sum(1 for trade in trades if trade.get("trade_status") == "open")
    closed_count = sum(1 for trade in trades if trade.get("trade_status") == "closed")
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    excluded_closed_without_pnl = 0

    for trade in trades:
        if trade.get("trade_status") != "closed":
            continue
        pnl = _number(trade.get("pnl_amount"))
        if pnl is None:
            excluded_closed_without_pnl += 1
            continue
        currency = str(trade.get("currency") or "USD").strip().upper() or "USD"
        grouped[currency].append({
            "pnl": pnl,
            "r": _number(trade.get("pnl_r")),
            "closed_at": _date(trade.get("closed_at")),
            "outcome": _outcome(trade, pnl),
        })

    by_currency = {currency: _currency_stats(items) for currency, items in sorted(grouped.items())}
    single_currency = next(iter(by_currency)) if len(by_currency) == 1 else None
    overall = by_currency[single_currency] if single_currency else None
    return {
        "total_trades": len(trades),
        "open_trades": open_count,
        "closed_trades": closed_count,
        "closed_without_pnl": excluded_closed_without_pnl,
        "currencies": by_currency,
        "single_currency": single_currency,
        "overall": overall,
    }
