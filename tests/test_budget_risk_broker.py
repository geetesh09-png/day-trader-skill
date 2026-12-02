"""trader-budget, trader-risk and trader-broker: sizing after Indian charges, the pre-trade check
and the Kite order tickets, on the RELIANCE plan of 24 Feb 2023 (entry 2390.00, stop 2377.40,
target 2402.60) with config.example.json (a Rs 1,00,000 budget, Rs 1,000 max loss per trade).
"""

import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest

from _load import load, ROOT

size = load("trader-budget", "size")
check = load("trader-risk", "check")
ticket = load("trader-broker", "ticket")
CFG = os.path.join(ROOT, "trader-budget", "config.example.json")
NOW = "2023-02-24 10:05"
TODAY = "2023-02-24"
PLAN = {"created_by": "trader-exit", "symbol": "RELIANCE", "side": "buy", "date": TODAY, "setup": "orb",
        "entry": 2390.0, "entry_time": "10:05 AM", "stop": 2377.4, "stop_label": "opening-range midpoint",
        "target": 2402.6, "target_label": "1R (one times the risk)", "risk_per_share": 12.6, "reward_risk": 1.0,
        "flat_by": "15:10", "product": "MIS", "exchange": "NSE"}


def cfg(**over):
    with open(CFG, encoding="utf-8") as fh:
        c = json.load(fh)
    c.update(over)
    return c


def order(**over):
    s = size.size_trade(PLAN, cfg(**over.pop("cfg", {})), today=TODAY)
    o = size.bracket_order(s)
    o.update(over)
    return o


def run(mod, argv, cwd):
    out, old = io.StringIO(), os.getcwd()
    os.chdir(cwd)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = mod.main(argv)
    finally:
        os.chdir(old)
    return code, out.getvalue()


class Charges(unittest.TestCase):
    def test_zerodha_round_trip(self):
        c = size.charges(37, 2390.0, 2377.4, {"broker": "zerodha"})
        self.assertEqual(c["brokerage"], 40.0)            # 0.03% of Rs 88,430 is over Rs 20: capped, x2
        self.assertEqual(c["stt"], 21.99)                 # 0.025% of the sell
        self.assertEqual(c["stamp"], 2.65)                # 0.003% of the buy
        self.assertEqual(c["total"], 78.44)

    def test_groww_small_order_minimum(self):
        rule = size.brokerage_rule({"broker": "groww"})
        self.assertEqual(size.brokerage(1000, rule), 5.0)  # 0.1% is Rs 1, under Rs 5: the lower of Rs 5 and 2.5%
        self.assertEqual(size.brokerage(100, rule), 2.5)
        self.assertEqual(size.brokerage(100000, rule), 20.0)

    def test_money_indian_grouping(self):
        self.assertEqual(size.money(8843000), "₹88,43,000")
        self.assertEqual(size.money(544.64), "₹544.64")
        self.assertEqual(size.money(100000), "₹1,00,000")


class Budget(unittest.TestCase):
    def test_the_example(self):
        s = size.size_trade(PLAN, cfg(), today=TODAY)
        self.assertEqual((s["qty"], s["bound_by"], s["cost"]), (37, "cash", 88430.0))
        self.assertEqual((s["move_loss"], s["charges_at_stop"]["total"], s["max_loss"]), (466.2, 78.44, 544.64))
        self.assertEqual(s["profit_at_target"], 387.49)
        limits = {l["name"]: l["shares"] for l in s["limits"]}
        self.assertEqual(limits, {"max loss": 70, "position cap": 41, "max order": 41, "cash": 37})

    def test_max_loss_includes_charges(self):
        s = size.size_trade(PLAN, cfg(budget=1000000, max_order_inr=10000000), today=TODAY)
        self.assertEqual(s["bound_by"], "max loss")
        self.assertLessEqual(s["max_loss"], 1000.0)
        self.assertGreater(size.loss_at_stop(s["qty"] + 1, 2390.0, 2377.4, cfg()), 1000.0)

    def test_order_set(self):
        o = order()
        self.assertEqual({k: o[k] for k in ("symbol", "exchange", "side", "qty", "type", "product", "order_class",
                                            "stop_loss_stop_price", "take_profit_limit_price")},
                         {"symbol": "RELIANCE", "exchange": "NSE", "side": "buy", "qty": "37", "type": "market",
                          "product": "MIS", "order_class": "bracket", "stop_loss_stop_price": "2377.40",
                          "take_profit_limit_price": "2402.60"})

    def test_refusals(self):
        s = size.size_trade(dict(PLAN, stop=1000.0), cfg(), today=TODAY)
        self.assertEqual(s["qty"], 0)
        self.assertIn("more than your ₹1,000 max loss", s["refusal"])
        with self.assertRaises(size.SizeError):
            size.size_trade(PLAN, cfg(), today="2023-02-27")
        tiny = size.size_trade(dict(PLAN, target=2390.3), cfg(min_reward_risk=0), today=TODAY)
        self.assertIn("does not cover", tiny["refusal"])

    def test_leverage_is_off_by_default(self):
        s = size.size_trade(PLAN, cfg(allow_margin=True, mis_leverage=5, max_position_pct=500,
                                      max_order_inr=500000), today=TODAY)
        self.assertEqual(s["leverage"], 5.0)
        self.assertEqual(s["bound_by"], "max loss")

    def test_weights_mode(self):
        rows = size.parse_weights({"RELIANCE": 60, "SBIN": 40})
        res = size.size(rows, cfg(max_position_pct=100), 100000, {"RELIANCE": 2381.9, "SBIN": 521.6})
        shares = {p["ticker"]: p["shares"] for p in res["positions"]}
        self.assertEqual(shares, {"RELIANCE": 22, "SBIN": 72})        # the spare cash buys 3 more SBIN
        self.assertLessEqual(res["invested"], 90000)
        orders = size.orders_from(res)
        self.assertEqual(orders[0]["product"], "CNC")


class Risk(unittest.TestCase):
    def res(self, orders, now=NOW, **c):
        return check.check(orders, cfg(**c), None, {}, None, None, check.parse_now(now), None)

    def test_the_example_passes(self):
        r = self.res([order()])
        self.assertEqual(r["pass"], 1, r["results"][0]["reasons"])
        self.assertEqual(r["results"][0]["max_loss"], 544.64)

    def test_fingerprints_match_the_broker(self):
        o = order()
        self.assertEqual(check.fingerprint(o), ticket.fingerprint(o))

    def test_charges_tip_it_over(self):
        r = self.res([order()], max_loss_per_trade_inr=500)
        self.assertIn("plus ₹78.44 charges = ₹544.64, over your ₹500 max loss", r["results"][0]["reasons"][0])

    def test_window_and_square_off(self):
        self.assertIn("window: no new entries before 09:30 IST", self.res([order()], "2023-02-24 09:20")["results"][0]["reasons"][-1])
        self.assertIn("no new entries after 14:45", self.res([order()], "2023-02-24 14:50")["results"][0]["reasons"][-1])
        r = self.res([order()], "2023-02-24 15:12", no_entries_after=None)
        self.assertTrue(any(x.startswith("square-off") for x in r["results"][0]["reasons"]))
        r = self.res([order()], "2023-01-26 10:05")
        self.assertIn("NSE holiday: Republic Day", " ".join(r["results"][0]["reasons"]))

    def test_format_and_assets(self):
        bad = dict(order(), notional="5000")
        self.assertIn("not a rupee amount", " ".join(self.res([bad])["results"][0]["reasons"]))
        fo = dict(order(), symbol="NIFTY23FEB17500CE")
        self.assertIn("futures or options", " ".join(self.res([fo])["results"][0]["reasons"]))
        frac = dict(order(), qty="1.5")
        self.assertIn("whole shares only", " ".join(self.res([frac])["results"][0]["reasons"]))
        prod = dict(order(), product="BO")
        self.assertIn("product must be MIS", " ".join(self.res([prod])["results"][0]["reasons"]))

    def test_duplicate_in_a_batch(self):
        r = self.res([order(), order()])
        self.assertEqual((r["pass"], r["block"]), (1, 1))

    def test_exit_is_never_blocked_by_the_window(self):
        sell = {"symbol": "RELIANCE", "exchange": "NSE", "side": "sell", "qty": "37", "type": "market",
                "product": "MIS", "time_in_force": "day"}
        pf = {"cash": 11570, "positions": [{"ticker": "RELIANCE", "shares": 37, "lots": []}]}
        r = check.check([sell], cfg(), pf, {"RELIANCE": 2381.9}, None, None, check.parse_now("2023-02-24 15:12"), None)
        self.assertEqual((r["pass"], r["results"][0]["kind"]), (1, "exit"))


class Broker(unittest.TestCase):
    def test_kite_calls(self):
        calls = ticket.kite_calls(order())
        self.assertEqual([c["leg"] for c in calls], ["entry", "stop-loss", "target"])
        self.assertEqual(calls[0]["args"], {"variety": "regular", "exchange": "NSE", "tradingsymbol": "RELIANCE",
                                            "quantity": 37, "product": "MIS", "validity": "DAY",
                                            "transaction_type": "BUY", "order_type": "MARKET"})
        self.assertEqual((calls[1]["args"]["order_type"], calls[1]["args"]["trigger_price"],
                          calls[1]["args"]["transaction_type"]), ("SL-M", 2377.4, "SELL"))
        self.assertEqual((calls[2]["args"]["order_type"], calls[2]["args"]["price"]), ("LIMIT", 2402.6))

    def test_plain(self):
        self.assertTrue(ticket.plain(order()).startswith(
            "BUY 37 RELIANCE, market, intraday (MIS), good for today / stop-loss 2377.40 (SL-M) / target 2402.60"))

    def test_explicit_yes(self):
        o = order()
        for r in ("yes", "Yes.", "y", "yes 37 RELIANCE", "yes RELIANCE"):
            self.assertTrue(ticket.parse_yes(r, o, ["RELIANCE", "SBIN"])[0], r)
        for r in ("ok", "haan", "sure", "yes to all", "yes but wait", "yes SBIN", "yes 40 shares", "yes?"):
            self.assertFalse(ticket.parse_yes(r, o, ["RELIANCE", "SBIN"])[0], r)

    def test_the_whole_flow_on_paper(self):
        d = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(d, "trader"))
            shutil.copy(CFG, os.path.join(d, "trader", "config.json"))
            with open(os.path.join(d, "trader", "plan.json"), "w", encoding="utf-8") as fh:
                json.dump(PLAN, fh)
            code, text = run(size, ["--now", NOW, "--write"], d)
            self.assertEqual(code, 0, text)
            self.assertIn("Max loss at the stop: 37 x 12.60 = ₹466.20, plus ₹78.44 charges = ₹544.64.", text)
            code, text = run(check, ["--now", NOW], d)
            self.assertEqual(code, 0, text)
            code, text = run(ticket, ["show", "--now", NOW], d)
            self.assertEqual(code, 0, text)
            self.assertIn("PAPER (nothing is sent)", text)
            self.assertIn("PAPER: nothing is sent to Zerodha (Kite)", text)
            code, text = run(ticket, ["approve", "--index", "1", "--reply", "yes", "--now", NOW], d)
            self.assertEqual(code, 0, text)
            code, text = run(ticket, ["result", "--index", "1", "--status", "placed", "--filled-qty", "37",
                                      "--filled-price", "2390.40", "--now", NOW], d)
            self.assertEqual(code, 0, text)
            with open(os.path.join(d, "trader", "portfolio.json"), encoding="utf-8") as fh:
                pf = json.load(fh)
            self.assertEqual(pf["positions"][0]["shares"], 37.0)
            code, text = run(ticket, ["flatten", "--symbol", "RELIANCE", "--now", "2023-02-24 15:10"], d)
            self.assertEqual(code, 0, text)
            self.assertIn("SELL 37 shares of RELIANCE, market order, intraday (MIS)", text)
            code, text = run(check, ["--now", "2023-02-24 15:10"], d)
            self.assertEqual(code, 0, text)                      # an exit after the window still passes
            code, text = run(ticket, ["log", "--now", "2023-02-24 15:10"], d)
            self.assertIn("placed", text)
        finally:
            shutil.rmtree(d)

    def test_live_kite_ticket_and_groww(self):
        o = order()
        lines = "\n".join(ticket.how_lines(o, {"paper": False, "broker": "zerodha"}))
        self.assertIn("place_order (Zerodha's Kite MCP server) 3 times", lines)
        self.assertIn("cancel the other one", lines)
        lines = "\n".join(ticket.how_lines(o, {"paper": False, "broker": "groww"}))
        self.assertIn("place it yourself in the Groww app", lines)


if __name__ == "__main__":
    unittest.main()
