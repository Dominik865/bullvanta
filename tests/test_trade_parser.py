import unittest

from trade_parser import parse_trade_text


class ParseTradeTextTests(unittest.TestCase):
    def test_extracts_explicit_labels(self):
        trade = parse_trade_text(
            "XAUUSD SELL\nEntry Price: 4320.50\nExit Price: 4310.50\n"
            "Profit: 100.00\nStatus: CLOSED"
        )
        self.assertEqual(trade["symbol"], "XAUUSD")
        self.assertEqual(trade["direction"], "sell")
        self.assertEqual(trade["entry_price"], 4320.5)
        self.assertEqual(trade["exit_price"], 4310.5)
        self.assertEqual(trade["pnl_amount"], 100.0)
        self.assertEqual(trade["trade_status"], "closed")
        self.assertEqual(trade["outcome"], "win")

    def test_three_unlabelled_numbers_do_not_close_trade(self):
        trade = parse_trade_text("XAUUSD BUY\n4320.50 4310.50 100.00")
        self.assertEqual(trade["trade_status"], "open")
        self.assertTrue(trade["needs_status_confirmation"])
        self.assertIsNone(trade["entry_price"])
        self.assertIsNone(trade["exit_price"])
        self.assertIsNone(trade["pnl_amount"])

    def test_maps_long_and_short_to_buy_and_sell(self):
        self.assertEqual(parse_trade_text("BTCUSDT LONG")["direction"], "buy")
        self.assertEqual(parse_trade_text("BTCUSDT SHORT")["direction"], "sell")

    def test_empty_text_is_safe(self):
        trade = parse_trade_text("")
        self.assertIsNone(trade["symbol"])
        self.assertIsNone(trade["direction"])
        self.assertEqual(trade["trade_status"], "open")


if __name__ == "__main__":
    unittest.main()
