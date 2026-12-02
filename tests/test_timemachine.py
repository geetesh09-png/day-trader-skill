"""trader-timemachine on real NSE data: RELIANCE, 60 full sessions (1 Dec 2022 to 23 Feb 2023) of
5-minute bars plus 24 Feb 2023 to 10:45, in Yahoo's 60d chart shape (RELIANCE-60d5m.json.gz).

The plan: the 24 Feb 2023 opening-range breakout, entry 2390.00 at 10:05 AM (bar 9), stop 2377.40
(the range midpoint rounded down to NSE's 0.10 tick), target 2402.60 (1R).
"""

import contextlib
import io
import os
import unittest

from _load import load, FIX

tm = load("trader-timemachine", "timemachine")
DATA = os.path.join(FIX, "trader-timemachine", "RELIANCE-60d5m.json.gz")
with __import__("gzip").open(DATA, "rt", encoding="utf-8") as _fh:
    TEXT = _fh.read()
NOW = tm.parse_now("2023-02-24 10:50")
PLAN = {"created_by": "trader-exit", "symbol": "RELIANCE", "side": "buy", "date": "2023-02-24", "setup": "orb",
        "entry": 2390.0, "entry_time": "10:05 AM", "entry_bar": 9, "interval": "5m",
        "opening_range": {"high": 2386.9, "low": 2368.0, "minutes": 15}, "stop": 2377.4, "stop_rule": "or_mid",
        "target": 2402.6, "target_r": 1.0, "risk_per_share": 12.6, "reward_risk": 1.0, "flat_by": "15:10"}


def machine(plan=None, **kw):
    return tm.time_machine(TEXT, tm.normalize_plan(dict(PLAN, **(plan or {}))), NOW, **kw)


class Session(unittest.TestCase):
    def test_constants(self):
        self.assertEqual((tm.SESSION_BARS, tm.OPEN_MIN, tm.CLOSE_MIN), (75, 555, 930))

    def test_bars_are_ist(self):
        res = tm.chart_result(TEXT, "RELIANCE")
        meta, bars, dropped = tm.parse_bars(res, NOW)
        self.assertEqual((bars[0]["date"], bars[0]["start"]), ("2022-12-01", "09:15"))
        self.assertEqual(dropped["off_grid"], 1)           # the 10:49:45 live tick
        self.assertEqual(dropped["not_complete"], 1)       # the 10:45 bar: the data stops at 10:49:45
        sessions, short = tm.full_sessions(tm.split_sessions(bars), "2023-02-24")
        self.assertEqual((len(sessions), short), (60, []))

    def test_tick_rounding(self):
        self.assertEqual(tm.cents_away(2377.45, True, 2390.0), 2377.4)
        self.assertEqual(tm.cents_away(523.43, True, 523.0), 523.4)
        self.assertEqual(tm.cents_away(123.456, True, 123.0), 123.45)


class Reel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = machine()

    def test_replays(self):
        m = self.doc["mc"]
        self.assertEqual((m["replays"], m["seed"], m["window"], m["until"], m["bars_left"]),
                         (10000, 19, 2, "15:30", 65))
        self.assertEqual((m["p_target"], m["p_stop"], m["p_neither"]), (0.4052, 0.5415, 0.0533))
        self.assertEqual((m["median_close"], m["p5_close"], m["p95_close"]), (2386.13, 2354.35, 2418.25))
        self.assertEqual((m["pool_sessions"], m["pool_from"], m["pool_to"]), (60, "2022-12-01", "2023-02-23"))

    def test_history(self):
        h = self.doc["history"]
        self.assertEqual((h["sessions"], h["triggered"], h["target"], h["stop"], h["close"]), (60, 33, 14, 13, 6))

    def test_verdict(self):
        self.assertEqual(self.doc["verdict"], "Leans toward the stop: target first 40.5 % vs stop first 54.1 %.")
        self.assertEqual(self.doc["data"]["symbol"], "RELIANCE")
        self.assertEqual(self.doc["data"]["yahoo_symbol"], "RELIANCE.NS")
        self.assertTrue(self.doc["data"]["last_bar"].endswith("IST"))

    def test_same_seed_same_numbers(self):
        a = machine(replays=500)
        b = machine(replays=500)
        self.assertEqual(a["mc"]["p_target"], b["mc"]["p_target"])

    def test_until_square_off(self):
        doc = machine(until="15:10")
        self.assertEqual((doc["mc"]["until"], doc["mc"]["bars_left"]), ("15:10", 61))


class Refusals(unittest.TestCase):
    def test_special_session(self):
        with self.assertRaises(tm.TMError) as e:
            tm.time_machine(TEXT, tm.normalize_plan(dict(PLAN, date="2026-11-08")), NOW)
        self.assertIn("special session", str(e.exception))

    def test_wrong_symbol(self):
        with self.assertRaises(tm.TMError):
            machine({"symbol": "SBIN"})

    def test_entry_must_leave_bars(self):
        with self.assertRaises(tm.TMError) as e:
            tm.normalize_plan(dict(PLAN, entry_time="3:30 PM", entry_bar=None))
        self.assertIn("9:20 AM and 3:25 PM", str(e.exception))


class Cli(unittest.TestCase):
    def test_report(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = tm.main(["run", "--symbol", "RELIANCE", "--date", "2023-02-24", "--entry", "2390",
                            "--stop", "2377.40", "--target", "2402.60", "--entry-time", "10:05 AM",
                            "--offline", DATA, "--now", "2023-02-24 10:50", "--replays", "2000"])
        text = out.getvalue()
        self.assertEqual(code, 0, text)
        self.assertIn("entry ₹2390.00 at 10:05 AM (bar 9), stop ₹2377.40, target ₹2402.60", text)
        self.assertIn("2022-12-01 to 2023-02-23", text)


if __name__ == "__main__":
    unittest.main()
