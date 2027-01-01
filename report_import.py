"""Conservative CSV/HTML trade-report parsing for BullVanta.

Only explicitly labelled columns are imported. Unknown columns are ignored, and
rows missing a valid symbol or BUY/SELL direction are rejected for review.
No database writes happen in this module.
"""
from __future__ import annotations

import csv
import io
import re
from datetime import datetime
from html.parser import HTMLParser
from typing import Any

ALIASES = {
    "symbol": {"symbol", "pair", "instrument", "asset", "market"},
    "direction": {"direction", "type", "side", "trade type", "position type"},
    "timeframe": {"timeframe", "period", "interval"},
    "entry_price": {"entry", "entry price", "open price", "price open", "open rate"},
    "exit_price": {"exit", "exit price", "close price", "price close", "close rate"},
    "stop_loss": {"stop loss", "sl", "s l"},
    "take_profit": {"take profit", "tp", "t p"},
    "position_size": {"lots", "lot", "volume", "size", "quantity", "qty"},
    "pnl_amount": {"profit", "pnl", "p l", "profit loss", "net profit", "net p l"},
    "pnl_percent": {"profit percent", "pnl percent", "return percent", "return %"},
    "currency": {"currency", "profit currency", "account currency"},
    "trade_status": {"status", "state"},
    "opened_at": {"open time", "opened at", "open date", "date opened", "time open"},
    "closed_at": {"close time", "closed at", "close date", "date closed", "time close"},
}
NUMERIC_FIELDS = {
    "entry_price", "exit_price", "stop_loss", "take_profit",
    "position_size", "pnl_amount", "pnl_percent",
}
DATE_FIELDS = {"opened_at", "closed_at"}


def _normalise_header(value: str) -> str:
    return re.sub(r"[^a-z0-9% ]+", " ", (value or "").strip().lower()).replace("_", " ").strip()


HEADER_LOOKUP = {
    _normalise_header(alias): field
    for field, aliases in ALIASES.items()
    for alias in aliases
}


def _parse_number(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text in {"-", "—", "N/A", "n/a"}:
        return None
    negative = text.startswith("(") and text.endswith(")")
    text = text.strip("()").replace(",", "").replace("%", "")
    text = re.sub(r"^[^0-9+\-.]+", "", text)
    text = re.sub(r"[^0-9eE+\-.]+$", "", text)
    try:
        number = float(text)
    except ValueError:
        return None
    return -number if negative else number


def _parse_datetime(value: Any) -> str | None:
    text = str(value or "").strip()
    if not text:
        return None
    # Preserve valid ISO values; accept common broker export date formats.
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return parsed.isoformat()
    except ValueError:
        pass
    for fmt in ("%Y.%m.%d %H:%M:%S", "%Y-%m-%d %H:%M:%S",
                "%d.%m.%Y %H:%M:%S", "%m/%d/%Y %H:%M:%S",
                "%Y.%m.%d", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt).isoformat()
        except ValueError:
            continue
    return None


def _canonical_status(value: Any) -> str | None:
    text = str(value or "").strip().lower()
    if text in {"open", "opened", "active", "live"}:
        return "open"
    if text in {"closed", "close", "history", "complete", "completed"}:
        return "closed"
    if text in {"cancelled", "canceled"}:
        return "cancelled"
    return None


def _row_to_trade(row: dict[str, Any], row_number: int) -> tuple[dict[str, Any] | None, str | None]:
    trade: dict[str, Any] = {}
    for header, value in row.items():
        field = HEADER_LOOKUP.get(_normalise_header(header))
        if not field or value is None or not str(value).strip():
            continue
        if field in NUMERIC_FIELDS:
            parsed = _parse_number(value)
            if parsed is not None:
                trade[field] = parsed
        elif field in DATE_FIELDS:
            parsed = _parse_datetime(value)
            if parsed:
                trade[field] = parsed
        elif field == "direction":
            direction = str(value).strip().lower()
            if direction in {"buy", "long", "b"}:
                trade[field] = "buy"
            elif direction in {"sell", "short", "s"}:
                trade[field] = "sell"
        elif field == "trade_status":
            parsed = _canonical_status(value)
            if parsed:
                trade[field] = parsed
        else:
            trade[field] = str(value).strip()

    trade["symbol"] = str(trade.get("symbol", "")).strip().upper()
    if not trade["symbol"]:
        return None, f"Row {row_number}: missing or unrecognised symbol column/value."
    if trade.get("direction") not in {"buy", "sell"}:
        return None, f"Row {row_number}: direction must be BUY/SELL or LONG/SHORT."
    if "trade_status" not in trade:
        # A populated close timestamp or close-price column is evidence of a
        # completed history row. P/L alone is never used to infer closed status.
        trade["trade_status"] = (
            "closed" if trade.get("closed_at") or trade.get("exit_price") is not None
            else "open"
        )
    if trade["trade_status"] == "closed" and trade.get("pnl_amount") is not None:
        pnl = trade["pnl_amount"]
        trade["outcome"] = "win" if pnl > 0 else "loss" if pnl < 0 else "breakeven"
    return trade, None


class _TableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag == "tr":
            self._row = []
        elif tag in {"td", "th"} and self._row is not None:
            self._cell = []

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {"td", "th"} and self._cell is not None and self._row is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None


def _dict_rows(headers: list[str], rows: list[list[str]]) -> list[dict[str, Any]]:
    result = []
    for cells in rows:
        if len(cells) < len(headers):
            cells = cells + [""] * (len(headers) - len(cells))
        result.append(dict(zip(headers, cells)))
    return result


def parse_csv_report(content: str) -> dict[str, Any]:
    """Parse a CSV report into validated trade candidates and row warnings."""
    try:
        dialect = csv.Sniffer().sniff(content[:4096], delimiters=",;\\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(content), dialect=dialect)
    if not reader.fieldnames:
        return {"trades": [], "errors": ["CSV has no header row."], "total_rows": 0}
    trades, errors, total = [], [], 0
    for total, row in enumerate(reader, start=2):
        trade, error = _row_to_trade(row, total)
        if error:
            errors.append(error)
        elif trade:
            trades.append(trade)
    return {"trades": trades, "errors": errors, "total_rows": max(0, total - 1)}


def parse_html_report(content: str) -> dict[str, Any]:
    """Parse the first usable HTML table with a recognised trade header."""
    parser = _TableParser()
    parser.feed(content)
    trades, errors = [], []
    total = 0
    for table_rows in _split_tables(parser.rows):
        if len(table_rows) < 2:
            continue
        headers = table_rows[0]
        recognised = sum(_normalise_header(h) in HEADER_LOOKUP for h in headers)
        if recognised < 2:
            continue
        data_rows = table_rows[1:]
        for index, row in enumerate(_dict_rows(headers, data_rows), start=2):
            total += 1
            trade, error = _row_to_trade(row, index)
            if error:
                errors.append(error)
            elif trade:
                trades.append(trade)
        if total:
            break
    if not total:
        errors.append("No HTML table with recognisable trade columns was found.")
    return {"trades": trades, "errors": errors, "total_rows": total}


def _split_tables(rows: list[list[str]]) -> list[list[list[str]]]:
    # HTMLParser's simple row collection can contain multiple tables. Split when
    # a new header row begins; the first candidate with recognised headings wins.
    tables: list[list[list[str]]] = []
    current: list[list[str]] = []
    for row in rows:
        if current and sum(_normalise_header(v) in HEADER_LOOKUP for v in row) >= 2:
            tables.append(current)
            current = []
        current.append(row)
    if current:
        tables.append(current)
    return tables


def parse_trade_report(content: str, file_name: str) -> dict[str, Any]:
    suffix = (file_name or "").lower().rsplit(".", 1)[-1]
    if suffix == "csv":
        return parse_csv_report(content)
    if suffix in {"html", "htm"}:
        return parse_html_report(content)
    return {"trades": [], "errors": ["Unsupported file type. Upload CSV or HTML."], "total_rows": 0}
