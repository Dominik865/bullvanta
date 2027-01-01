import unittest

from trading_calendar import summarize_month, trade_activity_date


class TradingCalendarTests(unittest.TestCase):
    def test_closed_trade_uses_close_date_and_open_trade_uses_open_date(self):
        closed = {"trade_status": "closed", "opened_at": "2026-01-30T10:00:00Z", "closed_at": "2026-02-02T10:00:00Z"}
        opened = {"trade_status": "open", "opened_at": "2026-02-03T10:00:00Z"}
        self.assertEqual(str(trade_activity_date(closed)), "2026-02-02")
        self.assertEqual(str(trade_activity_date(opened)), "2026-02-03")
        closed_without_close_date = {"trade_status": "closed", "opened_at": "2026-02-04T10:00:00Z", "created_at": "2026-02-01T10:00:00Z"}
        self.assertEqual(str(trade_activity_date(closed_without_close_date)), "2026-02-04")

    def test_month_summarises_daily_activity_and_currency_separately(self):
        trades = [
            {"trade_status": "closed", "closed_at": "2026-02-02T10:00:00Z", "pnl_amount": 100, "currency": "USD"},
            {"trade_status": "closed", "closed_at": "2026-02-02T12:00:00Z", "pnl_amount": -20, "currency": "USD"},
            {"trade_status": "closed", "closed_at": "2026-02-02T14:00:00Z", "pnl_amount": 500, "currency": "NGN"},
            {"trade_status": "open", "opened_at": "2026-02-03T10:00:00Z"},
            {"trade_status": "closed", "closed_at": "2026-03-01T10:00:00Z", "pnl_amount": 40, "currency": "USD"},
        ]
        result = summarize_month(trades, 2026, 2)
        self.assertEqual(result["daily_counts"], {2: 3, 3: 1})
        self.assertEqual(result["monthly_pnl"], {"USD": 80, "NGN": 500})
        self.assertEqual(result["monthly_closed"], 3)
        self.assertEqual(result["monthly_open"], 1)

    def test_missing_dates_are_counted_as_undated(self):
        result = summarize_month([{"trade_status": "closed", "pnl_amount": 10}], 2026, 2)
        self.assertEqual(result["undated_trades"], 1)
        self.assertEqual(result["daily_counts"], {})

    def test_invalid_month_rejected(self):
        with self.assertRaises(ValueError):
            summarize_month([], 2026, 13)


if __name__ == "__main__":
    unittest.main()
