"""trader-scanner: NSE universe, symbols, the IST clock, daily setups and opening-range breakouts.

Fixtures (tests/fixtures/trader-scanner):
  wall5m-2023-02-24.json.gz   90 real NSE stocks, 5-minute bars of Fri 24 Feb 2023 to 10:15 IST
                              (built from the 1-minute data of github.com/aeron7/nifty-banknifty-intraday-data)
  daily-spark-2023-02-24.json 40 of them, daily bars 1 Dec 2022 to 23 Feb 2023, as one spark answer
  nse-lists/                  trimmed samples in the format of NSE's fo_mktlots.csv and EQUITY_L.csv
"""

import datetime
import io
import json
import os
import contextlib
import tempfile
import unittest

from _load import load, FIX

scan = load("trader-scanner", "scan")
SDIR = os.path.join(FIX, "trader-scanner")
WALL = os.path.join(SDIR, "wall5m-2023-02-24.json.gz")
DAILY = os.path.join(SDIR, "daily-spark-2023-02-24.json")
LISTS = os.path.join(SDIR, "nse-lists")
DT = datetime.datetime


def run(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = scan.main(argv)
    return code, out.getvalue()


class Symbols(unittest.TestCase):
    def test_to_yahoo(self):
        self.assertEqual(scan.to_yahoo("reliance"), "RELIANCE.NS")
        self.assertEqual(scan.to_yahoo("M&M"), "M&M.NS")
        self.assertEqual(scan.to_yahoo("BAJAJ-AUTO"), "BAJAJ-AUTO.NS")
        self.assertEqual(scan.to_yahoo("NIFTY"), "^NSEI")
        self.assertEqual(scan.to_yahoo("BANKNIFTY"), "^NSEBANK")
        self.assertEqual(scan.to_yahoo("TCS.BO"), "TCS.BO")

    def test_from_yahoo(self):
        self.assertEqual(scan.from_yahoo("RELIANCE.NS"), "RELIANCE")
        self.assertEqual(scan.from_yahoo("^NSEI"), "NIFTY")
        self.assertEqual(scan.from_yahoo("^NSEBANK"), "BANKNIFTY")

    def test_urls_escape_the_ampersand(self):
        self.assertIn("M%26M.NS", scan.chart_path("M&M", "1d", "5m"))
        self.assertIn("RELIANCE.NS,SBIN.NS", scan.spark_path(["RELIANCE", "SBIN"], "1d", "5m"))


class Universe(unittest.TestCase):
    def read(self, name):
        with open(os.path.join(LISTS, name), encoding="utf-8") as fh:
            return fh.read()

    def test_fo_list_keeps_stocks_not_indices(self):
        fo, counts = scan.parse_fo_lots(self.read("fo_mktlots.csv"))
        self.assertIn("RELIANCE", fo)
        self.assertIn("M&M", fo)
        self.assertIn("BAJAJ-AUTO", fo)
        self.assertNotIn("NIFTY", fo)
        self.assertNotIn("BANKNIFTY", fo)
        self.assertEqual(fo["RELIANCE"][1], 250)
        self.assertEqual(counts["index"], 3)

    def test_equity_list_keeps_eq_series_only(self):
        kept, counts = scan.parse_equity_list(self.read("EQUITY_L.csv"))
        self.assertIn("TCS", kept)
        for out in ("ABCLTD", "XYZSME", "PQRZ"):
            self.assertNotIn(out, kept)
        self.assertEqual(counts["series BE"], 1)

    def test_cli_universe(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "u.txt")
            code, text = run(["universe", "--offline", LISTS, "--out", out])
            self.assertEqual(code, 0)
            self.assertIn("Kept 10 NSE stocks with futures and options", text)
            with open(out, encoding="utf-8") as fh:
                lines = fh.read().splitlines()
            self.assertIn("RELIANCE|Reliance Industries Limited", lines)
            code, text = run(["universe", "--all", "--offline", LISTS, "--no-write"])
            self.assertIn("Kept 10 NSE stocks in the EQ series", text)


class Clock(unittest.TestCase):
    def test_ist_has_no_daylight_saving(self):
        self.assertEqual(scan.parse_now("2023-02-24 10:15"), DT(2023, 2, 24, 4, 45))
        self.assertEqual(scan.parse_now("2026-07-01 09:15"), DT(2026, 7, 1, 3, 45))
        self.assertEqual(scan.ts_to_ist(1677212100), DT(2023, 2, 24, 9, 45))

    def test_holidays_and_special_sessions(self):
        self.assertEqual(scan.trading_day(datetime.date(2023, 1, 26))[0], False)
        self.assertEqual(scan.trading_day(datetime.date(2026, 11, 10))[1], "NSE holiday: Diwali Balipratipada")
        self.assertEqual(scan.session(datetime.date(2026, 11, 8)), (datetime.time(14, 20), datetime.time(15, 30)))
        self.assertEqual(scan.session(datetime.date(2026, 2, 1)), (datetime.time(9, 15), datetime.time(15, 30)))
        self.assertIsNone(scan.session(datetime.date(2026, 2, 7)))           # a plain Saturday
        self.assertEqual(scan.session(datetime.date(2023, 2, 24)), (scan.OPEN, scan.CLOSE))


class Orb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.failed = scan.load_offline(WALL)

    def test_the_wall(self):
        self.assertEqual(len(self.data), 90)
        day, cutoff = scan.orb_window(scan.parse_now("2023-02-24 10:15"), None, 15, datetime.time(14, 45))
        hits, counts, _ = scan.scan_orb(self.data, sorted(self.data), day, cutoff, 15, 50.0, 0)
        self.assertEqual(counts["scanned"], 88)
        self.assertEqual(len(hits), 17)
        rel = [h for h in hits if h["symbol"] == "RELIANCE"][0]
        self.assertEqual((rel["at"], rel["price"], rel["or_high"], rel["or_low"], rel["pct_over"]),
                         ("10:05 AM", 2390.0, 2386.9, 2368.0, 0.13))
        self.assertEqual(hits[0]["at"], "9:35 AM")                       # sorted by time

    def test_before_the_range_is_set(self):
        with self.assertRaises(scan.ScanError) as e:
            scan.orb_window(scan.parse_now("2023-02-24 09:31"), None, 15, None)
        self.assertIn("opening range runs 9:15 AM to 9:30 AM", str(e.exception))

    def test_holiday(self):
        with self.assertRaises(scan.ScanError) as e:
            scan.orb_window(scan.parse_now("2023-01-26 10:15"), None, 15, None)
        self.assertIn("NSE holiday: Republic Day", str(e.exception))

    def test_after_the_entry_cutoff(self):
        with self.assertRaises(scan.ScanError) as e:
            scan.orb_window(scan.parse_now("2023-02-24 14:50"), None, 15, datetime.time(14, 45))
        self.assertIn("no_entries_after", str(e.exception))

    def test_cli(self):
        code, text = run(["orb", "--offline", WALL, "--now", "2023-02-24 10:15", "--no-write"])
        self.assertEqual(code, 0)
        self.assertIn("10:05 AM  RELIANCE      ₹2,390.00  range 2,368.00 to 2,386.90  +0.13% over", text)
        self.assertIn("15-minute range (9:15 AM to 9:30 AM)", text)


class Daily(unittest.TestCase):
    def test_daily_setups(self):
        data, _ = scan.load_offline(DAILY)
        hits, counts, last = scan.scan_daily(data, sorted(data), scan.parse_now("2023-02-24 08:45"), 50.0, 500000)
        self.assertEqual(last, datetime.date(2023, 2, 23))
        self.assertEqual(counts["scanned"], 33)
        self.assertEqual(len(hits), 10)
        adani = [h for h in hits if h["symbol"] == "ADANIENT"][0]
        self.assertEqual(adani["setups"], ["oversold"])

    def test_rsi(self):
        self.assertIsNone(scan.rsi([1, 2, 3]))
        self.assertEqual(scan.rsi([float(x) for x in range(1, 30)]), 100.0)


if __name__ == "__main__":
    unittest.main()
