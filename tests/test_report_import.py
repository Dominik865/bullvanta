import unittest

from report_import import parse_csv_report, parse_html_report, parse_trade_report


class CsvReportTests(unittest.TestCase):
    def test_imports_labelled_rows_and_normalises_direction(self):
        result = parse_csv_report(
            "Ticket,Symbol,Type,Open Time,Open Price,Close Time,Close Price,Profit\n"
            "1,XAUUSD,SELL,2026-12-01 10:00:00,4320.5,2026-12-01 12:00:00,4310.5,100\n"
            "2,BTCUSDT,LONG,2026-12-02 10:00:00,90000,,,,"
        )
        self.assertEqual(len(result["trades"]), 2)
        first = result["trades"][0]
        self.assertEqual(first["symbol"], "XAUUSD")
        self.assertEqual(first["direction"], "sell")
        self.assertEqual(first["trade_status"], "closed")
        self.assertEqual(first["outcome"], "win")
        self.assertEqual(first["entry_price"], 4320.5)
        self.assertEqual(first["pnl_amount"], 100.0)
        self.assertEqual(result["trades"][1]["direction"], "buy")
        self.assertEqual(result["trades"][1]["trade_status"], "open")

    def test_rejects_rows_without_direction_or_symbol(self):
        result = parse_csv_report("Symbol,Type,Profit\nXAUUSD,,20\n,BUY,10\n")
        self.assertEqual(result["trades"], [])
        self.assertEqual(len(result["errors"]), 2)

    def test_parenthesised_negative_pnl(self):
        result = parse_csv_report("Symbol,Side,Profit,Status\nEURUSD,SELL,(12.50),CLOSED\n")
        self.assertEqual(result["trades"][0]["pnl_amount"], -12.5)
        self.assertEqual(result["trades"][0]["outcome"], "loss")


class HtmlReportTests(unittest.TestCase):
    def test_imports_trade_table(self):
        html = """
        <html><body><table>
        <tr><th>Symbol</th><th>Type</th><th>Open Price</th><th>Close Price</th><th>Profit</th><th>Status</th></tr>
        <tr><td>XAUUSD</td><td>BUY</td><td>4300.00</td><td>4310.00</td><td>25.5</td><td>CLOSED</td></tr>
        </table></body></html>
        """
        result = parse_html_report(html)
        self.assertEqual(len(result["trades"]), 1)
        trade = result["trades"][0]
        self.assertEqual(trade["symbol"], "XAUUSD")
        self.assertEqual(trade["direction"], "buy")
        self.assertEqual(trade["trade_status"], "closed")
        self.assertEqual(trade["pnl_amount"], 25.5)

    def test_unsupported_file_is_rejected(self):
        result = parse_trade_report("not a report", "report.xlsx")
        self.assertEqual(result["trades"], [])
        self.assertTrue(result["errors"])


if __name__ == "__main__":
    unittest.main()
