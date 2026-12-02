"""trader-entry and trader-exit on a real NSE session: RELIANCE, Friday 24 February 2023.

RELIANCE-2023-02-24-5m.json: 5-minute bars from 9:15 to the 10:45 bar, plus Yahoo's live tick at
10:49:45 (built from github.com/aeron7/nifty-banknifty-intraday-data, in Yahoo's chart JSON shape).
Opening range 9:15-9:30: high 2386.90, low 2368.00. The 10:00 bar closed 2390.00: the trigger, at 10:05.
"""

import contextlib
import datetime
import io
import json
import os
import tempfile
import unittest
from decimal import Decimal

from _load import load, FIX

entry = load("trader-entry", "entry")
exitp = load("trader-exit", "exit")
CHART = os.path.join(FIX, "trader-entry", "RELIANCE-2023-02-24-5m.json")


def chart():
    with open(CHART, encoding="utf-8") as fh:
        return entry.parse_chart(fh.read(), "RELIANCE")


def at(text, **kw):
    return entry.evaluate(chart(), entry.parse_now(text), **kw)


def run(mod, argv, cwd):
    out, old = io.StringIO(), os.getcwd()
    os.chdir(cwd)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = mod.main(argv)
    finally:
        os.chdir(old)
    return code, out.getvalue()


class Entry(unittest.TestCase):
    def test_the_symbol_comes_back_as_nse(self):
        c = chart()
        self.assertEqual((c["symbol"], c["yahoo"]), ("RELIANCE", "RELIANCE.NS"))

    def test_triggered_at_10_05(self):
        r = at("2023-02-24 10:05")
        self.assertEqual(r["status"], "triggered")
        self.assertEqual(r["opening_range"]["high"], 2386.9)
        self.assertEqual(r["opening_range"]["low"], 2368.0)
        t = r["trigger"]
        self.assertEqual((t["time"], t["price"], t["bar_start"], t["bar_index"]), ("10:05 AM", 2390.0, "10:00", 9))

    def test_waiting_before_the_trigger(self):
        r = at("2023-02-24 10:00")
        self.assertEqual(r["status"], "waiting")
        self.assertEqual(r["last"]["close"], 2386.75)

    def test_range_forming(self):
        r = at("2023-02-24 09:25")
        self.assertEqual(r["phase"], "forming")

    def test_pre_open(self):
        r = at("2023-02-24 09:05")
        self.assertEqual(r["phase"], "pre-open")
        self.assertIn("the NSE opens at 9:15", r["reason"])

    def test_level_setup(self):
        r = at("2023-02-24 10:30", setup="level", level=2391.0)
        self.assertEqual(r["status"], "triggered")                # the 10:05 bar closed 2390.75, under
        self.assertEqual((r["trigger"]["bar_start"], r["trigger"]["price"]), ("10:10", 2391.05))

    def test_entry_cutoff_and_special_sessions(self):
        day = datetime.date(2026, 11, 8)                           # Muhurat, 14:20 to 15:30
        self.assertEqual(entry.early_cutoff(day, datetime.time(14, 45), datetime.datetime(2026, 11, 8, 15, 30)),
                         datetime.datetime(2026, 11, 8, 14, 45))
        day = datetime.date(2023, 11, 12)                          # Muhurat 2023, 18:15 to 19:15
        self.assertEqual(entry.early_cutoff(day, datetime.time(14, 45), datetime.datetime(2023, 11, 12, 19, 15)),
                         datetime.datetime(2023, 11, 12, 18, 30))
        self.assertEqual(entry.shifted_start(day, datetime.time(9, 30), datetime.datetime(2023, 11, 12, 18, 15)),
                         datetime.datetime(2023, 11, 12, 18, 30))

    def test_holiday(self):
        r = entry.evaluate(chart(), entry.parse_now("2023-01-26 10:15"))
        self.assertEqual(r["status"], "no-data")
        self.assertIn("NSE is closed today (NSE holiday: Republic Day)", r["reason"])
        self.assertEqual(r["next_open"], "2023-01-27 09:15")

    def test_yahoo_symbol(self):
        self.assertEqual(entry.yahoo_symbol("RELIANCE"), "RELIANCE.NS")
        self.assertEqual(entry.nse_symbol("^NSEBANK"), "BANKNIFTY")

    def test_watch_replays_the_morning(self):
        with tempfile.TemporaryDirectory() as d:
            code, text = run(entry, ["watch", "RELIANCE", "--now", "2023-02-24 09:10", "--offline", CHART], d)
            self.assertEqual(code, 0)
            self.assertIn(" 9:25 bar  closed ₹2379.25  opening range set: high ₹2386.90, low ₹2368.00", text)
            self.assertIn("10:00 bar  closed ₹2390.00  TRIGGERED", text)
            with open(os.path.join(d, "trader", "entry.json"), encoding="utf-8") as fh:
                saved = json.load(fh)
            self.assertEqual((saved["symbol"], saved["price"], saved["time"]), ("RELIANCE", 2390.0, "10:05 AM"))


class Ticks(unittest.TestCase):
    def test_nse_tick_table(self):
        T = exitp.tick_for
        self.assertEqual(T(249.99), Decimal("0.01"))
        self.assertEqual(T(250), Decimal("0.05"))
        self.assertEqual(T(1000), Decimal("0.05"))
        self.assertEqual(T(1000.05), Decimal("0.10"))
        self.assertEqual(T(5000), Decimal("0.10"))
        self.assertEqual(T(9999), Decimal("0.50"))
        self.assertEqual(T(15000), Decimal("1"))
        self.assertEqual(T(25000), Decimal("5"))

    def test_rounding(self):
        self.assertEqual(exitp.floor_tick(Decimal("2377.45"), Decimal("0.10")), Decimal("2377.40"))
        self.assertEqual(exitp.round_tick(Decimal("2402.55"), Decimal("0.10")), Decimal("2402.60"))
        self.assertEqual(exitp.floor_tick(Decimal("523.43"), Decimal("0.05")), Decimal("523.40"))


class ExitPlan(unittest.TestCase):
    def test_or_mid_1r(self):
        c = exitp.compute(2390.0, "or_mid", None, "r", Decimal("1"), 2386.9, 2368.0)
        self.assertEqual((c["stop"], c["target"], c["risk"]), (Decimal("2377.40"), Decimal("2402.60"), Decimal("12.60")))
        self.assertEqual(c["tick"], Decimal("0.10"))

    def test_2r_and_or_low(self):
        c = exitp.compute(2390.0, "or_low", None, "r", Decimal("2"), 2386.9, 2368.0)
        self.assertEqual((c["stop"], c["target"]), (Decimal("2368.00"), Decimal("2434.00")))

    def test_refusals(self):
        with self.assertRaises(exitp.PlanError):
            exitp.compute(2390.0, "price", Decimal("2395"), "r", Decimal("1"))
        with self.assertRaises(exitp.PlanError) as e:
            exitp.compute(2390.0, "price", Decimal("2389.90"), "r", Decimal("1"))
        self.assertIn("too tight", str(e.exception))

    def test_cli_from_entry_json(self):
        with tempfile.TemporaryDirectory() as d:
            run(entry, ["check", "RELIANCE", "--now", "2023-02-24 10:05", "--offline", CHART, "--write"], d)
            code, text = run(exitp, ["plan", "--stop", "or-mid", "--target", "1R", "--now", "2023-02-24 10:05",
                                     "--write"], d)
            self.assertEqual(code, 0, text)
            self.assertIn("Stop          ₹2,377.40  opening-range midpoint", text)
            self.assertIn("Target        ₹2,402.60  1R (one times the risk)", text)
            self.assertIn("Risk a share  ₹12.60 (0.53% of the entry)", text)
            self.assertIn("Flat by       15:10 IST", text)
            with open(os.path.join(d, "trader", "plan.json"), encoding="utf-8") as fh:
                plan = json.load(fh)
            self.assertEqual((plan["stop"], plan["target"], plan["product"], plan["exchange"]),
                             (2377.4, 2402.6, "MIS", "NSE"))

    def test_flat_by_on_a_special_session(self):
        flat, note = exitp.resolve_flat_by(datetime.date(2023, 11, 12), None, {"flat_by": "15:10"}, None)
        self.assertEqual(flat, "18:55")
        self.assertIn("special session", note)
        flat, note = exitp.resolve_flat_by(datetime.date(2023, 2, 24), None, {"flat_by": "15:10"}, None)
        self.assertEqual((flat, note), ("15:10", ""))

    def test_atr_stop(self):
        with tempfile.TemporaryDirectory() as d:
            code, text = run(exitp, ["plan", "--symbol", "RELIANCE", "--entry", "2390", "--stop", "atr:1.5",
                                     "--time", "10:05 AM", "--entry-bar", "9", "--date", "2023-02-24",
                                     "--now", "2023-02-24 10:05", "--offline", CHART], d)
            self.assertEqual(code, 0, text)
            self.assertIn("1.5 x ATR(10) under the entry", text)
            self.assertIn("Stop          ₹2,379.60", text)


if __name__ == "__main__":
    unittest.main()
