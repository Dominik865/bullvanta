import unittest

from performance import calculate_performance


class PerformanceTests(unittest.TestCase):
    def test_realised_metrics_and_drawdown(self):
        trades = [
            {"trade_status": "closed", "pnl_amount": 100, "pnl_r": 2, "currency": "USD", "closed_at": "2026-01-01T10:00:00Z"},
            {"trade_status": "closed", "pnl_amount": -40, "pnl_r": -1, "currency": "USD", "closed_at": "2026-01-02T10:00:00Z"},
            {"trade_status": "closed", "pnl_amount": 0, "pnl_r": 0, "currency": "USD", "closed_at": "2026-01-03T10:00:00Z"},
            {"trade_status": "open", "pnl_amount": 900, "currency": "USD"},
        ]
        result = calculate_performance(trades)
        stats = result["overall"]
        self.assertEqual(stats["net_pnl"], 60)
        self.assertEqual(stats["wins"], 1)
        self.assertEqual(stats["losses"], 1)
        self.assertEqual(stats["breakeven"], 1)
        self.assertEqual(stats["win_rate"], 50)
        self.assertEqual(stats["profit_factor"], 2.5)
        self.assertEqual(stats["average_win"], 100)
        self.assertEqual(stats["average_loss"], -40)
        self.assertEqual(stats["max_realised_pnl_drawdown"], 40)
        self.assertEqual(stats["net_r"], 1)
        self.assertEqual(stats["monthly_pnl"], {"2026-01": 60})

    def test_currencies_are_never_added_together(self):
        result = calculate_performance([
            {"trade_status": "closed", "pnl_amount": 100, "currency": "USD"},
            {"trade_status": "closed", "pnl_amount": 100, "currency": "NGN"},
        ])
        self.assertIsNone(result["overall"])
        self.assertEqual(result["currencies"]["USD"]["net_pnl"], 100)
        self.assertEqual(result["currencies"]["NGN"]["net_pnl"], 100)

    def test_missing_pnl_and_open_trades_are_excluded(self):
        result = calculate_performance([
            {"trade_status": "closed", "pnl_amount": None},
            {"trade_status": "open", "pnl_amount": 50},
        ])
        self.assertEqual(result["closed_without_pnl"], 1)
        self.assertEqual(result["open_trades"], 1)
        self.assertEqual(result["currencies"], {})

    def test_missing_losses_has_no_infinite_profit_factor(self):
        result = calculate_performance([
            {"trade_status": "closed", "pnl_amount": 25, "currency": "USD"}
        ])
        self.assertIsNone(result["overall"]["profit_factor"])

    def test_r_metrics_only_use_explicit_pnl_r(self):
        result = calculate_performance([
            {"trade_status": "closed", "pnl_amount": 20, "currency": "USD"},
            {"trade_status": "closed", "pnl_amount": 10, "pnl_r": 1.5, "currency": "USD"},
        ])
        self.assertEqual(result["overall"]["r_trade_count"], 1)
        self.assertEqual(result["overall"]["average_r"], 1.5)


if __name__ == "__main__":
    unittest.main()
