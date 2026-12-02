#!/usr/bin/env python3
"""Insider and big-money tracker for trader-insider (India, NSE). Standard library only.

India has no Congress trade reports. What it does have, and publishes every
day, is who inside a company and who with big money is buying or selling:

  insider   SEBI's insider-trading rules (PIT Regulations, 2015) make
            promoters, directors and key managers disclose their trades in
            the company's shares within two trading days; NSE publishes them.
  deals     a BULK deal is one client trading more than 0.5 % of a company's
            shares in a day; a BLOCK deal is a single trade of at least
            Rs 10 crore in the special block window. NSE publishes both
            after the close, with the client's name.

    python3 insider.py insider --symbols RELIANCE SBIN         # insider trades, last 30 days
    python3 insider.py insider --days 7 --side buy             # every insider BUY this week
    python3 insider.py insider --category promoter --min-value 1  # promoter trades over Rs 1 crore
    python3 insider.py deals                                   # today's bulk and block deals
    python3 insider.py deals --client "GOLDMAN"                # one investor's deals
    python3 insider.py new                                     # only what is new since last check

Where the data comes from:
  - Insider trades: https://www.nseindia.com/api/corporates-pit?index=equities&from_date=DD-MM-YYYY&to_date=DD-MM-YYYY
    (one symbol: &symbol=RELIANCE)
  - Bulk deals:  https://nsearchives.nseindia.com/content/equities/bulk.csv
  - Block deals: https://nsearchives.nseindia.com/content/equities/block.csv
  NSE's site wants a browser: the tool first opens www.nseindia.com for its
  cookies. NSE blocks some networks and cloud servers; the tool says so.

What these are, and are not:
  - They are PUBLIC disclosures. Reading them fast is not inside information.
  - An insider's buy is information, not a signal: promoters also buy to
    defend a pledge, sell for taxes, or move shares between family members
    (an "inter-se transfer" is not a market trade and is labelled as such).
  - A bulk or block deal shows who traded, not why. A big name on the buy
    side can be one leg of a fund's rebalancing.

State: `new` remembers what it has shown in trader/state/insider.json, so each
disclosure and deal alerts once. Offline: --offline DIR reads nse-pit.json,
bulk.csv and block.csv from DIR instead of the network. The tests use it.

Not financial advice: who bought is not a reason to buy.
"""

import argparse
import csv
import datetime as _dt
import gzip
import hashlib
import http.cookiejar
import io
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

NSE_HOME = "https://www.nseindia.com/"
PIT_URL = "https://www.nseindia.com/api/corporates-pit?index=equities&from_date=%s&to_date=%s"
BULK_URL = "https://nsearchives.nseindia.com/content/equities/bulk.csv"
BLOCK_URL = "https://nsearchives.nseindia.com/content/equities/block.csv"
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/131.0 Safari/537.36")
CRORE = 1e7
KEEP_DAYS = 60
FIRST_DAYS = 7      # on the very first `new`, show only the last week

# NSE's field names for a PIT disclosure; each list is tried in order.
PIT = {
    "symbol": ["symbol"],
    "company": ["company", "companyName"],
    "person": ["acqName", "acquirerName", "name"],
    "category": ["personCategory", "category"],
    "security": ["secType", "securityType"],
    "qty": ["secAcq", "noOfSecurities", "qty"],
    "value": ["secVal", "value", "valueOfSecurities"],
    "side": ["tdpTransactionType", "transactionType", "acqMode_type"],
    "mode": ["acqMode", "modeOfAcquisition"],
    "from": ["acqfromDt", "fromDate"],
    "to": ["acqtoDt", "toDate"],
    "intimated": ["intimDt", "intimationDate"],
    "broadcast": ["date", "broadcastDate", "xbrl_dt"],
    "before_pct": ["befAcqSharesPer", "beforePct"],
    "after_pct": ["afterAcqSharesPer", "afterPct"],
    "id": ["did", "id", "anex"],
}
CATEGORIES = {"promoter": r"promoter", "director": r"director", "kmp": r"key managerial|kmp",
              "employee": r"employee|designated", "other": r"."}


class InsiderError(Exception):
    pass


# ---------------------------------------------------------------- fetching

class Fetcher(object):
    def __init__(self, offline=None):
        self.offline = offline
        self._opener = None

    def get(self, url, name, nse_api=False):
        if self.offline:
            path = os.path.join(self.offline, name)
            if not os.path.isfile(path):
                raise InsiderError("offline: no file %s" % path)
            with open(path, "rb") as fh:
                return fh.read()
        if self._opener is None:
            jar = http.cookiejar.CookieJar()
            self._opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
            try:
                req = urllib.request.Request(NSE_HOME, headers={"User-Agent": BROWSER_UA, "Accept": "text/html"})
                with self._opener.open(req, timeout=30) as r:
                    r.read()
            except (urllib.error.URLError, OSError):
                pass
        headers = {"User-Agent": BROWSER_UA, "Accept-Encoding": "gzip", "Referer": NSE_HOME,
                   "Accept": "application/json, text/plain, */*" if nse_api else "text/csv,*/*"}
        try:
            with self._opener.open(urllib.request.Request(url, headers=headers), timeout=30) as r:
                data = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    data = gzip.decompress(data)
                return data
        except urllib.error.HTTPError as e:
            raise InsiderError("NSE answered HTTP %d for %s (it blocks some networks and cloud servers: run it "
                               "from your own computer)" % (e.code, url.split("?")[0].rsplit("/", 1)[-1]))
        except urllib.error.URLError as e:
            raise InsiderError("could not reach NSE: %s" % e.reason)


# ---------------------------------------------------------------- parsing

def _get(row, key):
    for k in PIT[key]:
        if k in row and row[k] not in (None, "", "-", "Nil", "NIL"):
            return row[k]
    return None


def _num(v):
    if v is None:
        return None
    try:
        return float(str(v).replace(",", "").strip())
    except ValueError:
        return None


def _date(v):
    """NSE dates: 24-Feb-2023, 24-FEB-2023, 24-Feb-2023 18:30, 2023-02-24 -> ISO date, or None."""
    if not v:
        return None
    s = str(v).strip()
    for fmt, n in (("%d-%b-%Y", 11), ("%Y-%m-%d", 10), ("%d/%m/%Y", 10), ("%d-%m-%Y", 10)):
        try:
            return _dt.datetime.strptime(s[:n].title() if "%b" in fmt else s[:n], fmt).date().isoformat()
        except ValueError:
            continue
    return None


def side_of(text):
    t = (text or "").lower()
    if "revoke" in t or "release" in t:
        return "pledge released"
    if "pledge" in t or "invoc" in t:
        return "pledge"
    if "inter" in t and "se" in t:
        return "inter-se transfer"
    if "buy" in t or "acqui" in t or "purchase" in t:
        return "buy"
    if "sell" in t or "sale" in t or "dispos" in t:
        return "sell"
    return t or "unknown"


def parse_pit(data):
    """NSE corporates-pit JSON ({"data": [...]} or a list) -> insider rows."""
    try:
        doc = json.loads(data.decode("utf-8") if isinstance(data, bytes) else data)
    except ValueError:
        raise InsiderError("NSE's insider data is not JSON (often its block page)")
    rows = doc.get("data", []) if isinstance(doc, dict) else doc
    if not isinstance(rows, list):
        raise InsiderError("NSE's insider data is not the shape this tool knows")
    out = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        sym = str(_get(r, "symbol") or "").upper()
        if not sym:
            continue
        mode = str(_get(r, "mode") or "")
        side = side_of(str(_get(r, "side") or "") + " " + mode)
        if "inter" in mode.lower() and "se" in mode.lower():
            side = "inter-se transfer"
        value = _num(_get(r, "value"))
        row = {"symbol": sym, "company": str(_get(r, "company") or "").strip(),
               "person": " ".join(str(_get(r, "person") or "?").split()),
               "category": " ".join(str(_get(r, "category") or "?").split()),
               "security": str(_get(r, "security") or "Equity Shares").strip(),
               "qty": _num(_get(r, "qty")), "value": value,
               "value_cr": round(value / CRORE, 2) if value is not None else None,
               "side": side, "mode": mode.strip(),
               "traded_from": _date(_get(r, "from")), "traded_to": _date(_get(r, "to")),
               "intimated": _date(_get(r, "intimated")), "broadcast": _date(_get(r, "broadcast")),
               "before_pct": _num(_get(r, "before_pct")), "after_pct": _num(_get(r, "after_pct"))}
        if row["traded_to"] and row["intimated"]:
            row["days_to_disclose"] = (_dt.date.fromisoformat(row["intimated"]) -
                                       _dt.date.fromisoformat(row["traded_to"])).days
        ident = _get(r, "id") or "|".join(str(row[k]) for k in ("symbol", "person", "qty", "traded_to", "side"))
        row["id"] = "pit:" + hashlib.sha1(str(ident).encode("utf-8")).hexdigest()[:16]
        out.append(row)
    return out


def parse_deals(data, kind):
    """bulk.csv / block.csv -> rows. Columns: Date, Symbol, Security Name, Client Name, Buy/Sell,
    Quantity Traded, Trade Price / Wght. Avg. Price, Remarks (header names padded with spaces)."""
    text = data.decode("utf-8", "replace") if isinstance(data, bytes) else data
    text = text.lstrip("﻿")
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return []
    hdr = [h.strip().lower() for h in rows[0]]

    def col(*names):
        for n in names:
            for i, h in enumerate(hdr):
                if h.startswith(n):
                    return i
        return None
    ix = {"date": col("date"), "symbol": col("symbol"), "name": col("security name", "security"),
          "client": col("client name", "client"), "side": col("buy/sell", "buy / sell", "buy"),
          "qty": col("quantity"), "price": col("trade price", "wght", "price"), "remarks": col("remarks")}
    if ix["symbol"] is None or ix["client"] is None or ix["qty"] is None:
        raise InsiderError("%s.csv is not the shape this tool knows (header %s)" % (kind, ",".join(hdr)[:80]))
    out = []
    for r in rows[1:]:
        if not any(x.strip() for x in r):
            continue

        def at(k):
            i = ix.get(k)
            return r[i].strip() if i is not None and i < len(r) else ""
        if at("symbol").upper() in ("NO RECORDS", "") or "no records" in " ".join(r).lower():
            continue
        qty, price = _num(at("qty")), _num(at("price"))
        value = qty * price if qty is not None and price is not None else None
        row = {"kind": kind, "date": _date(at("date")), "symbol": at("symbol").upper(), "company": at("name"),
               "client": " ".join(at("client").split()), "side": "buy" if at("side").upper().startswith("B") else "sell",
               "qty": qty, "price": price, "value": value,
               "value_cr": round(value / CRORE, 2) if value is not None else None, "remarks": at("remarks")}
        row["id"] = "%s:%s" % (kind, hashlib.sha1("|".join(str(row[k]) for k in
                                                           ("date", "symbol", "client", "side", "qty", "price"))
                                                  .encode("utf-8")).hexdigest()[:16])
        out.append(row)
    return out


# ---------------------------------------------------------------- selection

def category_match(row, cats):
    if not cats:
        return True
    return any(re.search(CATEGORIES.get(c, re.escape(c)), row["category"], re.I) for c in cats)


def select_insider(rows, symbols=None, side=None, cats=None, min_value_cr=None, since=None):
    out = []
    for r in rows:
        if symbols and r["symbol"] not in symbols:
            continue
        if side and r["side"] != side:
            continue
        if not category_match(r, cats):
            continue
        if min_value_cr and (r["value_cr"] or 0) < min_value_cr:
            continue
        if since and (r["broadcast"] or r["intimated"] or r["traded_to"] or "") < since:
            continue
        out.append(r)
    out.sort(key=lambda r: (-(r["value"] or 0), r["symbol"]))
    return out


def select_deals(rows, symbols=None, side=None, client=None, min_value_cr=None):
    out = []
    for r in rows:
        if symbols and r["symbol"] not in symbols:
            continue
        if side and r["side"] != side:
            continue
        if client and client.lower() not in r["client"].lower():
            continue
        if min_value_cr and (r["value_cr"] or 0) < min_value_cr:
            continue
        out.append(r)
    out.sort(key=lambda r: (-(r["value"] or 0), r["symbol"]))
    return out


# ---------------------------------------------------------------- state

def load_state(path):
    if path and os.path.isfile(path):
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    return {"seen": {}, "last_check": None}


def save_state(path, state):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2)
        fh.write("\n")


def new_since(items, state, today, first_days=FIRST_DAYS):
    """Items not seen before. On the first run only the last first_days days, so you are not flooded."""
    seen = state.get("seen") or {}
    if isinstance(seen, list):
        seen = {k: "" for k in seen}
    out = []
    cutoff = (today - _dt.timedelta(days=first_days)).isoformat()
    for it in items:
        if it["id"] in seen:
            continue
        when = it.get("broadcast") or it.get("intimated") or it.get("date") or ""
        if state.get("last_check") is None and when and when < cutoff:
            continue
        out.append(it)
    return out


def remember(items, state, today):
    seen = state.get("seen") or {}
    if isinstance(seen, list):
        seen = {k: "" for k in seen}
    for it in items:
        seen.setdefault(it["id"], today.isoformat())
    cutoff = (today - _dt.timedelta(days=KEEP_DAYS)).isoformat()
    state["seen"] = {k: v for k, v in seen.items() if not v or v >= cutoff}
    state["last_check"] = today.isoformat()


# ---------------------------------------------------------------- output

def crore(v):
    return "-" if v is None else "₹%s cr" % ("{:,.2f}".format(v))


def _qty(q):
    """Indian grouping: 250000 -> 2,50,000."""
    if q is None:
        return "-"
    s = str(int(q))
    if len(s) > 3:
        head, tail, parts = s[:-3], s[-3:], []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        s = ",".join(([head] if head else []) + parts + [tail])
    return s


def describe_insider(r):
    what = "%s, %s, %s %s shares of %s" % (r["person"], r["category"].lower(), r["side"].upper()
                                           if r["side"] in ("buy", "sell") else r["side"], _qty(r["qty"]), r["symbol"])
    bits = [what]
    if r["value_cr"] is not None:
        bits.append(crore(r["value_cr"]))
    if r["mode"]:
        bits.append(r["mode"].lower())
    when = "traded %s" % (r["traded_to"] or r["traded_from"] or "?")
    if r.get("days_to_disclose") is not None:
        when += ", disclosed %d day%s later%s" % (r["days_to_disclose"], "" if r["days_to_disclose"] == 1 else "s",
                                                  " (LATE: the rules give about 4 trading days from the trade to NSE)" if r["days_to_disclose"] > 6 else "")
    bits.append(when)
    if r["before_pct"] is not None and r["after_pct"] is not None:
        bits.append("holding %.2f%% -> %.2f%%" % (r["before_pct"], r["after_pct"]))
    return ", ".join(bits)


def describe_deal(r):
    return "%s deal %s: %s %s %s shares of %s at ₹%s = %s" % (
        r["kind"].upper(), r["date"] or "?", r["client"], "BOUGHT" if r["side"] == "buy" else "SOLD",
        _qty(r["qty"]), r["symbol"], "{:,.2f}".format(r["price"]) if r["price"] is not None else "?",
        crore(r["value_cr"]))


def render(insider_rows, deal_rows, notes, watch=()):
    out = []
    if insider_rows is not None:
        out.append("Insider trades (SEBI PIT disclosures on NSE): %d" % len(insider_rows))
        for r in insider_rows:
            flag = "  <- on your list" if r["symbol"] in watch else ""
            out.append("  - %s%s" % (describe_insider(r), flag))
    if deal_rows is not None:
        if out:
            out.append("")
        out.append("Bulk and block deals: %d" % len(deal_rows))
        for r in deal_rows:
            flag = "  <- on your list" if r["symbol"] in watch else ""
            out.append("  - %s%s" % (describe_deal(r), flag))
    for n in notes:
        out.append("note: " + n)
    out.append("Public disclosures. Who bought is not why, and not a reason to buy. Not financial advice.")
    return "\n".join(out) + "\n"


def _json_rows(rows):
    return rows


# ---------------------------------------------------------------- CLI

def watchlist(args):
    syms = {s.upper() for s in (getattr(args, "symbols", None) or [])}
    for path, key in ((getattr(args, "portfolio", None), "positions"), (getattr(args, "watchlist", None), "hits")):
        if path and os.path.isfile(path):
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
            for p in doc.get(key, []) if isinstance(doc, dict) else []:
                s = p.get("symbol") or p.get("ticker")
                if s:
                    syms.add(s.upper())
    return syms


def fetch_insider(fetcher, today, days, symbol=None):
    url = PIT_URL % ((today - _dt.timedelta(days=days)).strftime("%d-%m-%Y"), today.strftime("%d-%m-%Y"))
    if symbol:
        url += "&symbol=%s" % urllib.parse.quote(symbol)
    return parse_pit(fetcher.get(url, "nse-pit.json", nse_api=True))


def fetch_deals(fetcher):
    rows, notes = [], []
    for kind, url in (("bulk", BULK_URL), ("block", BLOCK_URL)):
        try:
            rows += parse_deals(fetcher.get(url, "%s.csv" % kind), kind)
        except InsiderError as e:
            notes.append("%s deals: %s" % (kind, e))
    return rows, notes


def _parser():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd")

    def common(p):
        p.add_argument("--symbols", nargs="*", help="NSE symbols (default: every symbol)")
        p.add_argument("--side", choices=["buy", "sell"])
        p.add_argument("--min-value", type=float, help="only trades worth at least this many rupees crore")
        p.add_argument("--offline", metavar="DIR", help="read nse-pit.json, bulk.csv and block.csv from DIR")
        p.add_argument("--today", help="YYYY-MM-DD, for reproducible runs")
        p.add_argument("--portfolio", default="trader/portfolio.json")
        p.add_argument("--watchlist", default="trader/watchlist.json")
        p.add_argument("--limit", type=int, default=40)
        p.add_argument("--json", action="store_true")

    p = sub.add_parser("insider", help="insider trades disclosed under SEBI's PIT rules")
    common(p)
    p.add_argument("--days", type=int, default=30, help="look back this many days (default 30)")
    p.add_argument("--category", action="append", choices=sorted(CATEGORIES),
                   help="promoter, director, kmp, employee; repeat for more")
    p = sub.add_parser("deals", help="today's bulk and block deals")
    common(p)
    p.add_argument("--client", help="part of a client's name, e.g. GOLDMAN or a fund's name")
    p = sub.add_parser("new", help="insider trades and deals not seen at the last check")
    common(p)
    p.add_argument("--days", type=int, default=7)
    p.add_argument("--category", action="append", choices=sorted(CATEGORIES))
    p.add_argument("--client")
    p.add_argument("--state", default="trader/state/insider.json")
    p.add_argument("--dry-run", action="store_true", help="do not update the state file")
    return ap


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):   # the rupee sign on a Windows console
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    args = _parser().parse_args(argv)
    if not args.cmd:
        _parser().print_help()
        return 2
    try:
        return _run(args)
    except (InsiderError, OSError, ValueError) as exc:
        print("insider: %s" % exc, file=sys.stderr)
        return 2


def _run(args):
    today = _dt.date.fromisoformat(args.today) if args.today else _dt.date.today()
    fetcher = Fetcher(offline=args.offline)
    syms = {s.upper() for s in (args.symbols or [])}
    watch = watchlist(args)
    notes = []
    ins = deals = None
    if args.cmd in ("insider", "new"):
        try:
            one = list(syms)[0] if len(syms) == 1 else None
            rows = fetch_insider(fetcher, today, args.days, one)
            since = (today - _dt.timedelta(days=args.days)).isoformat()
            ins = select_insider(rows, syms or None, args.side, args.category, args.min_value, since)
        except InsiderError as e:
            notes.append("insider trades: %s" % e)
            ins = []
    if args.cmd in ("deals", "new"):
        rows, n2 = fetch_deals(fetcher)
        notes += n2
        deals = select_deals(rows, syms or None, args.side, getattr(args, "client", None), args.min_value)
    if args.cmd == "new":
        state = load_state(args.state)
        ins = new_since(ins or [], state, today)
        deals = new_since(deals or [], state, today)
        if not args.dry_run:
            remember((ins or []) + (deals or []), state, today)
            save_state(args.state, state)
    if ins is not None:
        ins = ins[:args.limit]
    if deals is not None:
        deals = deals[:args.limit]
    if args.json:
        print(json.dumps({"today": today.isoformat(), "insider": ins, "deals": deals, "notes": notes}, indent=2))
    else:
        sys.stdout.write(render(ins, deals, notes, watch))
    return 0 if (ins or deals) else 1


if __name__ == "__main__":
    sys.exit(main())
