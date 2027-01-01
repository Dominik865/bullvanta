"""Conservative OCR parsing helpers for BullVanta trade screenshots.

This module deliberately extracts only labelled values. It never decides that a
trade is closed merely because an OCR result contains several numbers.
"""
from __future__ import annotations

import re
from typing import Any

SYMBOL_RE = re.compile(
    r"\b(XAUUSD|XAGUSD|BTCUSDZ|BTCUSD|BTCUSDT|ETHUSD|ETHUSDT|EURUSD|GBPUSD|"
    r"USDJPY|US30|NAS100|USTEC|SOLUSD|SOLUSDT)\b",
    re.IGNORECASE,
)
NUMBER = r"(-?\d[\d,]*(?:\.\d+)?)"
LABELS = {
    "entry_price": re.compile(
        rf"\b(?:entry(?:\s+price)?|open\s+price|price\s+opened)\s*[:=]?\s*{NUMBER}",
        re.IGNORECASE,
    ),
    "exit_price": re.compile(
        rf"\b(?:exit(?:\s+price)?|close(?:d)?\s+price|price\s+closed)\s*[:=]?\s*{NUMBER}",
        re.IGNORECASE,
    ),
    "pnl_amount": re.compile(
        rf"\b(?:profit|profit\s*/\s*loss|p\s*/\s*l|net\s+profit)\s*[:=]?\s*{NUMBER}",
        re.IGNORECASE,
    ),
    "current_price": re.compile(
        rf"\b(?:current\s+price|market\s+price)\s*[:=]?\s*{NUMBER}",
        re.IGNORECASE,
    ),
}


def _number(match: re.Match[str] | None) -> float | None:
    if not match:
        return None
    try:
        return float(match.group(1).replace(",", ""))
    except (TypeError, ValueError):
        return None


def parse_trade_text(text: str | None) -> dict[str, Any]:
    """Extract explicit trade details; leave ambiguous fields unset."""
    raw = text or ""
    upper = raw.upper()

    symbol_match = SYMBOL_RE.search(upper)
    direction_match = re.search(r"\b(BUY|SELL|LONG|SHORT)\b", upper)

    result: dict[str, Any] = {
        "symbol": symbol_match.group(1).upper() if symbol_match else None,
        "direction": None,
        "entry_price": None,
        "exit_price": None,
        "current_price": None,
        "pnl_amount": None,
        "trade_status": "open",
        "outcome": None,
        "needs_status_confirmation": True,
    }

    if direction_match:
        direction = direction_match.group(1).lower()
        result["direction"] = {"long": "buy", "short": "sell"}.get(direction, direction)

    for field, pattern in LABELS.items():
        result[field] = _number(pattern.search(raw))

    # A closed state requires explicit status wording. Numeric count is not evidence.
    explicit_closed = bool(
        re.search(r"\b(CLOSED|CLOSE[D]?\s+POSITION|HISTORY)\b", upper)
    )
    explicit_open = bool(
        re.search(r"\b(OPEN|OPEN\s+POSITION|POSITIONS)\b", upper)
    )

    if explicit_closed:
        result["trade_status"] = "closed"
        result["needs_status_confirmation"] = False
    elif explicit_open:
        result["trade_status"] = "open"
        result["needs_status_confirmation"] = False

    pnl = result["pnl_amount"]
    if result["trade_status"] == "closed" and pnl is not None:
        result["outcome"] = "win" if pnl > 0 else "loss" if pnl < 0 else "breakeven"

    return result
