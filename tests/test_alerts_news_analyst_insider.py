"""trader-alerts (the NSE clock and quotes), trader-news, trader-analyst and trader-insider.

trader-alerts/yahoo-RELIANCE.json and yahoo-SBIN.json: real prices of 24 Feb 2023 at 15:09 IST in
Yahoo's chart shape. The news, analyst and insider fixtures are constructed in the shape of the live
feeds for a made-up company (DEMOIND, Demo Industries), see their README.txt.
"""

import contextlib
import datetime
import io
import json
import os
import tempfile
import unittest

from _load import load, FIX

alerts = load("trader-alerts", "alerts")
news = load("trader-news", "news")
facts = load("trader-analyst", "facts")
insider = load("trader-insider", "insider")
QDIR = os.path.join(FIX, "trader-alerts")
NDIR = os.path.join(FIX, "trader-news")
ADIR = os.path.join(FIX, "trader-analyst")
IDIR = os.path.join(FIX, "trader-insider")
DT = datetime.datetime


def quiet(fn, argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = fn(argv)
    return code, out.getvalue()


class NseClock(unittest.TestCase):
    def st(self, text):
        return alerts.market_status(alerts.parse_now(text))

    def test_open_and_closed(self):
        s = self.st("2023-02-24 10:05")
        self.assertEqual((s["open"], s["opens"], s["closes"], s["now_india"]), (True, "09:15", "15:30", "2023-02-24 10:05"))
        self.assertEqual(self.st("2023-02-24 09:10")["reason"], "before the open")
        after = self.st("2023-02-24 15:30")
        self.assertEqual((after["open"], after["next_open"]), (False, "2023-02-27 09:15"))

    def test_holiday_and_muhurat(self):
        s = self.st("2026-11-10 10:00")
        self.assertEqual(s["reason"], "NSE holiday: Diwali Balipratipada")
        m = self.st("2026-11-08 14:30")
        self.assertEqual((m["open"], m["special"]), (True, "Muhurat trading (Diwali)"))
        self.assertEqual(self.st("2026-11-08 10:00")["next_open"], "2026-11-08 14:20")

    def test_calendar_years(self):
        self.assertFalse(self.st("2027-01-04 10:00")["calendar_known"])

    def test_before_close_rule_on_a_special_session(self):
        st = {"closes": "19:15"}
        self.assertEqual(alerts.ring_time({"at": "15:10", "before_close": True}, st), datetime.time(18, 55))
        self.assertEqual(alerts.ring_time({"at": "15:10", "before_close": True}, {"closes": "15:30"}),
                         datetime.time(15, 10))


class Quotes(unittest.TestCase):
    def test_offline_quotes(self):
        q, errors = alerts.get_quotes(["RELIANCE", "SBIN"], offline=QDIR)
        self.assertEqual(errors, [])
        self.assertEqual((q["RELIANCE"]["price"], q["RELIANCE"]["prev_close"], q["RELIANCE"]["currency"]),
                         (2381.9, 2366.5, "INR"))
        self.assertEqual(q["SBIN"]["price"], 521.6)

    def test_yahoo_symbol(self):
        self.assertEqual(alerts.to_yahoo("RELIANCE"), "RELIANCE.NS")
        self.assertIn("/M%26M.NS?", alerts.yahoo_url("M&M"))

    def test_rules_from_plan_ring(self):
        plan = {"symbol": "RELIANCE", "date": "2023-02-24", "stop": 2377.4, "target": 2402.6, "flat_by": "15:10",
                "stop_label": "opening-range midpoint"}
        rules = alerts.rules_from_plan(plan)
        self.assertEqual([r["type"] for r in rules], ["stop", "target", "time"])
        now = alerts.parse_now("2023-02-24 15:10")
        q, _ = alerts.get_quotes(["RELIANCE"], offline=QDIR)
        rings, state = alerts.evaluate(rules, q, alerts.market_status(now), {}, now)
        self.assertEqual(len(rings), 1)
        self.assertIn("Square off: it is 15:10 IST (set for 15:10), the market closes at 15:30.", rings[0]["message"])
        q["RELIANCE"]["price"] = 2377.0
        rings, _ = alerts.evaluate(rules, q, alerts.market_status(now), state, now)
        self.assertIn("RELIANCE is ₹2377.00: at or below your stop ₹2377.40", rings[0]["message"])

    def test_cli_clock(self):
        code, text = quiet(alerts.main, ["clock", "--now", "2023-02-24 10:05"])
        self.assertEqual(code, 0)
        self.assertIn("India 2023-02-24 10:05 IST (Friday): NSE OPEN, regular session.", text)


class News(unittest.TestCase):
    def run_news(self, *extra):
        with tempfile.TemporaryDirectory() as d:
            return quiet(news.main, ["--symbols", "DEMOIND", "--offline", NDIR, "--now", "2023-02-24T10:05:00+05:30",
                                     "--state", os.path.join(d, "s.json"), "--hours", "240"] + list(extra))

    def test_nse_announcements(self):
        with open(os.path.join(NDIR, "nse-DEMOIND.json"), "rb") as fh:
            items = news.parse_nse(fh.read(), "DEMOIND")
        self.assertEqual(len(items), 3)
        self.assertTrue(items[0]["important"])                   # financial results
        self.assertFalse(items[1]["important"])                  # trading window closure
        self.assertEqual(news.to_ist(items[0]["time"]), DT(2023, 2, 24, 8, 20, 15))

    def test_report(self):
        code, text = self.run_news()
        self.assertEqual(code, 0)
        self.assertIn("DEMOIND    ₹1,062.40 +4.16% vs yesterday's close ₹1,020.00 at 10:05 IST  MOVING", text)
        self.assertIn("! 2023-02-24 08:20 IST  DEMOIND     NSE filing", text)
        self.assertIn("tags: analyst", text)
        self.assertIn("tags: macro", text)
        self.assertNotIn("upper circuit", text)                  # published after the pinned clock

    def test_tags(self):
        items = news.tag([{"title": "Bags Rs 500 crore order from NHAI; promoter pledge cut", "summary": "",
                           "ticker": "X", "kind": "headline"}], {"X": None})
        self.assertEqual(items[0]["tags"], ["orders", "promoter"])

    def test_yahoo_feed_is_the_india_edition(self):
        self.assertIn("s=RELIANCE.NS&region=IN&lang=en-IN", news.YAHOO % news.quoted("RELIANCE"))


class Analyst(unittest.TestCase):
    def test_nse_results(self):
        with open(os.path.join(ADIR, "nse-results-DEMOIND.json"), encoding="utf-8") as fh:
            q = facts.rows_from_nse(json.load(fh))
        res = facts.analyse(q, 6)
        cur = res["rows"][0]
        self.assertEqual((cur["end"], cur["fiscal"], cur["revenue"], cur["net_profit"], cur["eps"]),
                         ("2022-12-31", "Q3 FY23", 2400.0, 212.4, 31.4))
        self.assertEqual((cur["revenue_yoy"], cur["net_profit_yoy"], cur["eps_yoy"]), (20.0, 18.0, 18.0))
        self.assertEqual(res["ttm"]["revenue"], 8750.0)
        self.assertEqual(len(res["rows"]), 6)                     # the full-year row is not a quarter

    def test_standalone(self):
        with open(os.path.join(ADIR, "nse-results-DEMOIND.json"), encoding="utf-8") as fh:
            q = facts.rows_from_nse(json.load(fh), standalone=True)
        self.assertEqual(q["2022-12-31"]["revenue"], 1920.0)

    def test_fiscal_labels(self):
        self.assertEqual(facts.fiscal_label("2023-03-31"), "Q4 FY23")
        self.assertEqual(facts.fiscal_label("2023-06-30"), "Q1 FY24")
        self.assertEqual(facts.cr(220592), "₹2,20,592 cr")

    def test_cli_csv_and_metrics(self):
        with tempfile.TemporaryDirectory() as d:
            m = os.path.join(d, "metrics.json")
            code, text = quiet(facts.main, ["DEMOIND", "--csv", os.path.join(ADIR, "demo-quarters.csv"),
                                            "--metrics", m])
            self.assertEqual(code, 0, text)
            self.assertIn("Q3 FY23", text)
            with open(m, encoding="utf-8") as fh:
                doc = json.load(fh)
            self.assertEqual(doc["companies"][0]["revenue_growth_yoy"], 20.0)

    def test_bad_answer(self):
        with self.assertRaises(facts.FactsError):
            facts.rows_from_nse({"something": "else"})


class Insider(unittest.TestCase):
    def test_pit(self):
        with open(os.path.join(IDIR, "nse-pit.json"), "rb") as fh:
            rows = insider.parse_pit(fh.read())
        sides = [r["side"] for r in rows]
        self.assertEqual(sides, ["buy", "sell", "inter-se transfer", "pledge released"])
        self.assertEqual((rows[0]["value_cr"], rows[0]["days_to_disclose"]), (26.5, 1))
        buys = insider.select_insider(rows, side="buy", cats=["promoter"])
        self.assertEqual([r["person"] for r in buys], ["Demo Family Trust"])

    def test_deals(self):
        with open(os.path.join(IDIR, "bulk.csv"), "rb") as fh:
            rows = insider.parse_deals(fh.read(), "bulk")
        self.assertEqual((rows[0]["qty"], rows[0]["value_cr"], rows[0]["side"]), (600000.0, 63.31, "buy"))
        got = insider.select_deals(rows, client="growth")
        self.assertEqual(len(got), 1)

    def test_new_alerts_once(self):
        with tempfile.TemporaryDirectory() as d:
            st = os.path.join(d, "s.json")
            argv = ["new", "--offline", IDIR, "--today", "2023-02-24", "--state", st]
            code, text = quiet(insider.main, argv)
            self.assertEqual(code, 0)
            self.assertIn("Demo Family Trust, promoter group, BUY 2,50,000 shares of DEMOIND", text)
            self.assertIn("BLOCK deal 2023-02-24: EXAMPLE PENSION FUND BOUGHT 20,00,000 shares", text)
            code, text = quiet(insider.main, argv)
            self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
