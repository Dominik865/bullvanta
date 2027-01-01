"""Pure performance analytics for closed trades."""
from decimal import Decimal


def summarize_closed_trades(trades: list[dict]) -> dict:
    """Calculate realised gross-P/L metrics; caller supplies one user's trades."""
    closed = [
        trade for trade in trades
        if trade.get("status") == "closed" and trade.get("pnl") is not None
    ]
    # Drawdown must follow trade-close chronology, not the journal display order.\n    closed.sort(key=lambda t: str(t.get("closed_at") or t.get("opened_at") or ""))\n    pnls = [Decimal(str(t["pnl"])) for t in closed]
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]
    total = sum(pnls, Decimal("0"))
    gross_profit = sum(wins, Decimal("0"))
    gross_loss = abs(sum(losses, Decimal("0")))
    avg_win = gross_profit / len(wins) if wins else Decimal("0")
    avg_loss = gross_loss / len(losses) if losses else Decimal("0")
    profit_factor = gross_profit / gross_loss if gross_loss else None

    running = Decimal("0")
    peak = Decimal("0")
    max_drawdown = Decimal("0")
    for pnl in pnls:
        running += pnl
        peak = max(peak, running)
        max_drawdown = max(max_drawdown, peak - running)

    r_values = [
        Decimal(str(t["r_multiple"])) for t in closed
        if t.get("r_multiple") is not None
    ]
    return {
        "closed": len(closed),
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": (Decimal(len(wins)) / Decimal(len(closed)) * 100) if closed else Decimal("0"),
        "total_pnl": total,
        "gross_profit": gross_profit,
        "gross_loss": gross_loss,
        "average_win": avg_win,
        "average_loss": avg_loss,
        "profit_factor": profit_factor,
        "expectancy": total / len(closed) if closed else Decimal("0"),
        "max_drawdown": max_drawdown,
        "total_r": sum(r_values, Decimal("0")),
    }
