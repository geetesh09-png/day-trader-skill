#!/usr/bin/env python3
"""Results reader for trader-analyst (India, NSE). Standard library only.

Reads a company's quarterly results as filed with NSE and lays out what
changed, quarter by quarter: revenue, net profit, net margin, EPS, and growth
against the same quarter a year earlier (Indian results are seasonal, so a
year earlier is the fair comparison) and against the quarter before.

    python3 facts.py RELIANCE
    python3 facts.py RELIANCE TCS --quarters 8
    python3 facts.py RELIANCE --json
    python3 facts.py RELIANCE INFY --metrics trader/metrics.json
    python3 facts.py RELIANCE --csv my-quarters.csv     # your own numbers, same report

Sources:
  NSE's results comparison (the numbers companies file each quarter under
  SEBI's LODR rules):
    https://www.nseindia.com/api/results-comparision?symbol=<SYMBOL>
  NSE's site wants a browser: the tool first opens www.nseindia.com for its
  cookies. NSE does not document this API and blocks some networks and cloud
  servers; when it answers with something this tool cannot read, it says so.
  Then use --csv with the numbers from the company's results (the PDF in its
  NSE announcement, trader-news shows the link), or read the PDF yourself.

  --csv FILE  columns: quarter_end (YYYY-MM-DD), revenue, net_profit, eps
              (optional: start, other_income, expenses). One row a quarter.

How the quarters are built:
  - A quarter is a result covering about three months (80 to 100 days).
    India's financial year runs April to March: the quarter ending 31
    December is Q3 of FY23 when it ends in December 2022.
  - Standalone and consolidated: NSE carries both. The tool uses
    consolidated when the company files it (--standalone for the other).
    Audited and unaudited versions of the same quarter: the latest filed wins.
  - Revenue is "revenue from operations" (net sales / income from
    operations); net profit is the profit after tax for the period; EPS is
    diluted when filed, else basic.
  - Amounts are shown in rupees crore (1 crore = 1,00,00,000). NSE's API
    reports them in rupees lakh; the tool divides by 100.

--metrics FILE merges one row per symbol into a JSON file (for notes or a
sheet): TTM revenue, profit and EPS, margins, growth. Offline: --offline DIR
reads nse-results-<SYMBOL>.json from DIR.

Numbers only: this tool never says whether a stock is a buy.
"""

import argparse
import csv
import datetime as _dt
import gzip
import http.cookiejar
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

NSE_HOME = "https://www.nseindia.com/"
RESULTS_URL = "https://www.nseindia.com/api/results-comparision?symbol=%s"
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/131.0 Safari/537.36")
LAKH_PER_CRORE = 100.0

# NSE's field names vary between its pages; each list is tried in order.
FIELDS = {
    "start": ["re_from_dt", "fromDate", "from_date", "start", "period_from"],
    "end": ["re_to_dt", "toDate", "to_date", "quarter_end", "end", "period_to"],
    "revenue": ["re_net_sale", "re_rev_from_ops", "revenueFromOperations", "re_income_from_ops", "netSales",
                "revenue", "re_total_inc"],
    "net_profit": ["re_con_pro_loss", "re_net_profit", "re_pro_loss_aft_tax", "netProfit", "profitAfterTax",
                   "net_profit", "re_proloss_ord_act"],
    "eps": ["re_dil_eps", "re_diluted_eps", "dilutedEps", "re_basic_eps", "re_bsc_eps", "basicEps", "eps"],
    "consolidated": ["re_consolidated", "consolidated", "re_res_type_con", "isConsolidated"],
    "audited": ["re_audited", "audited", "re_res_type"],
    "filed": ["re_create_dt", "broadcastDate", "filingDate", "filed"],
}


class FactsError(Exception):
    pass


# ---------------------------------------------------------------- fetching

class Fetcher(object):
    def __init__(self, offline=None, pause=0.5):
        self.offline = offline
        self.pause = pause
        self._opener = None
        self._last = 0.0

    def json(self, url, name):
        if self.offline:
            path = os.path.join(self.offline, name)
            if not os.path.isfile(path):
                raise FactsError("offline: no file %s" % path)
            with open(path, encoding="utf-8") as fh:
                return json.load(fh)
        if self._opener is None:
            jar = http.cookiejar.CookieJar()
            self._opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
            try:
                req = urllib.request.Request(NSE_HOME, headers={"User-Agent": BROWSER_UA, "Accept": "text/html"})
                with self._opener.open(req, timeout=30) as r:
                    r.read()
            except (urllib.error.URLError, OSError):
                pass
        gap = time.time() - self._last
        if gap < self.pause:
            time.sleep(self.pause - gap)
        self._last = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA, "Accept": "application/json",
                                                   "Accept-Encoding": "gzip", "Referer": NSE_HOME})
        try:
            with self._opener.open(req, timeout=30) as r:
                data = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    data = gzip.decompress(data)
        except urllib.error.HTTPError as e:
            raise FactsError("NSE answered HTTP %d (it blocks some networks and cloud servers): run it from your "
                             "own computer, or use --csv with the numbers from the results PDF" % e.code)
        except urllib.error.URLError as e:
            raise FactsError("could not reach NSE: %s" % e.reason)
        try:
            return json.loads(data.decode("utf-8", "replace"))
        except ValueError:
            raise FactsError("NSE sent something that is not JSON (often its block page): use --csv")


# ---------------------------------------------------------------- parsing

def _get(row, key):
    for k in FIELDS[key]:
        if k in row and row[k] not in (None, "", "-"):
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
    """NSE dates come as 31-Dec-2022, 31-DEC-2022, 2022-12-31 or 31/12/2022."""
    if v is None:
        return None
    s = str(v).strip()[:11].title()
    for fmt in ("%d-%b-%Y", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return _dt.datetime.strptime(s if fmt != "%Y-%m-%d" else str(v).strip()[:10], fmt).date()
        except ValueError:
            continue
    return None


def _truthy(v):
    return str(v).strip().lower() in ("y", "yes", "true", "1", "consolidated", "c", "a", "audited")


def rows_from_nse(doc, standalone=False):
    """NSE's results JSON -> quarters {end: row}, amounts in rupees crore (NSE gives lakh)."""
    rows = None
    if isinstance(doc, dict):
        for k in ("resCmpData", "data", "results", "rows"):
            if isinstance(doc.get(k), list):
                rows = doc[k]
                break
    elif isinstance(doc, list):
        rows = doc
    if not rows:
        raise FactsError("NSE's answer has no results rows this tool can read (it may have changed shape): "
                         "use --csv with the numbers from the results PDF")
    picked = {}
    for r in rows:
        if not isinstance(r, dict):
            continue
        end, start = _date(_get(r, "end")), _date(_get(r, "start"))
        if end is None:
            continue
        cons = _get(r, "consolidated")
        is_cons = _truthy(cons) if cons is not None else None
        if is_cons is not None and is_cons == standalone:
            continue
        rev, np_, eps = _num(_get(r, "revenue")), _num(_get(r, "net_profit")), _num(_get(r, "eps"))
        if rev is None and np_ is None:
            continue
        row = {"end": end.isoformat(), "start": start.isoformat() if start else None,
               "revenue": None if rev is None else rev / LAKH_PER_CRORE,
               "net_profit": None if np_ is None else np_ / LAKH_PER_CRORE, "eps": eps,
               "audited": _truthy(_get(r, "audited")) if _get(r, "audited") is not None else None,
               "filed": str(_get(r, "filed") or "")}
        old = picked.get(row["end"])
        if old is None or (row["filed"] or "") >= (old["filed"] or ""):
            picked[row["end"]] = row
    if not picked:
        raise FactsError("no quarterly rows in NSE's answer (%s)" % ("standalone" if standalone else "consolidated"))
    return picked


def rows_from_csv(path):
    """Your own numbers: quarter_end, revenue, net_profit, eps (rupees crore; EPS in rupees)."""
    if not os.path.isfile(path):
        raise FactsError("no CSV at %s" % path)
    out = {}
    with open(path, encoding="utf-8-sig") as fh:
        for i, r in enumerate(csv.DictReader(fh), 2):
            r = {str(k).strip().lower(): v for k, v in r.items() if k}
            end = _date(r.get("quarter_end") or r.get("end"))
            if end is None:
                raise FactsError("%s line %d: quarter_end wants a date like 2022-12-31" % (path, i))
            out[end.isoformat()] = {"end": end.isoformat(), "start": (_date(r.get("start")) or end).isoformat()
                                    if r.get("start") else None,
                                    "revenue": _num(r.get("revenue")), "net_profit": _num(r.get("net_profit")),
                                    "eps": _num(r.get("eps")), "audited": None, "filed": ""}
    if not out:
        raise FactsError("%s has no rows" % path)
    return out


# ---------------------------------------------------------------- the analysis

def fiscal_label(end):
    """2022-12-31 -> 'Q3 FY23' (India's year runs April to March)."""
    d = _dt.date.fromisoformat(end)
    fy = d.year + 1 if d.month >= 4 else d.year
    q = {6: 1, 7: 1, 8: 1, 9: 2, 10: 2, 11: 2, 12: 3, 1: 3, 2: 3, 3: 4, 4: 4, 5: 4}[d.month]
    return "Q%d FY%02d" % (q, fy % 100)


def pct(a, b):
    if a is None or b is None or b == 0:
        return None
    return round((a / b - 1) * 100 * (1 if b > 0 else -1), 1)


def margin(part, whole):
    if part is None or not whole:
        return None
    return round(100.0 * part / whole, 1)


def _year_before(quarters, end, slack=12):
    d = _dt.date.fromisoformat(end)
    for e, r in quarters.items():
        if abs((d - _dt.date.fromisoformat(e)).days - 365) <= slack:
            return r
    return None


def analyse(quarters, n=6, name=None, source="NSE"):
    """Every number in the report, as a dict. quarters = {end: row}."""
    qs = {e: r for e, r in quarters.items()
          if r.get("start") is None or 80 <= (_dt.date.fromisoformat(e) - _dt.date.fromisoformat(r["start"])).days <= 100}
    if not qs:
        raise FactsError("no three-month results among the rows")
    ends = sorted(qs, reverse=True)
    rows = []
    for i, end in enumerate(ends[:n]):
        r = qs[end]
        ya = _year_before(qs, end)
        prev = qs[ends[i + 1]] if i + 1 < len(ends) else None
        rows.append({
            "end": end, "fiscal": fiscal_label(end), "revenue": r["revenue"], "net_profit": r["net_profit"],
            "eps": round(r["eps"], 2) if r["eps"] is not None else None,
            "net_margin": margin(r["net_profit"], r["revenue"]),
            "revenue_yoy": pct(r["revenue"], (ya or {}).get("revenue")),
            "net_profit_yoy": pct(r["net_profit"], (ya or {}).get("net_profit")),
            "eps_yoy": pct(r["eps"], (ya or {}).get("eps")),
            "revenue_qoq": pct(r["revenue"], (prev or {}).get("revenue")),
            "audited": r.get("audited"), "filed": r.get("filed")})
    ttm = {}
    last4 = ends[:4]
    if len(last4) == 4 and (_dt.date.fromisoformat(last4[0]) - _dt.date.fromisoformat(last4[-1])).days < 300:
        for k in ("revenue", "net_profit", "eps"):
            vals = [qs[e][k] for e in last4]
            if all(v is not None for v in vals):
                ttm[k] = round(sum(vals), 2)
    return {"entity": name, "rows": rows, "ttm": ttm, "source": source}


def changes(result):
    """Plain sentences: what changed in the latest quarter."""
    rows = result["rows"]
    if not rows:
        return []
    cur = rows[0]
    prev = rows[1] if len(rows) > 1 else None
    out = []
    line = "%s (quarter ending %s): revenue %s" % (cur["fiscal"], cur["end"], cr(cur["revenue"]))
    if cur["revenue_yoy"] is not None:
        line += " (%+.1f%% vs a year earlier)" % cur["revenue_yoy"]
    line += ", net profit %s" % cr(cur["net_profit"])
    if cur["net_profit_yoy"] is not None:
        line += " (%+.1f%%)" % cur["net_profit_yoy"]
    if cur["eps"] is not None:
        line += ", EPS ₹%.2f" % cur["eps"]
        if cur["eps_yoy"] is not None:
            line += " (%+.1f%%)" % cur["eps_yoy"]
    out.append(line + ".")
    if cur["net_margin"] is not None:
        s = "Net margin %.1f%%" % cur["net_margin"]
        if prev and prev["net_margin"] is not None:
            s += " (%+.1f points vs the quarter before)" % (cur["net_margin"] - prev["net_margin"])
        out.append(s + ".")
    if cur["revenue_qoq"] is not None:
        out.append("Revenue %+.1f%% vs the quarter before (results are seasonal: compare with a year "
                   "earlier first)." % cur["revenue_qoq"])
    if cur["net_profit_yoy"] is not None and cur["revenue_yoy"] is not None \
            and cur["net_profit_yoy"] > 0 > cur["revenue_yoy"]:
        out.append("Profit grew while revenue fell: check the results for other income, a tax item or an "
                   "exceptional gain before reading it as growth.")
    return out


# ---------------------------------------------------------------- output

def cr(v):
    """Rupees crore for people: 220592.0 -> '₹2,20,592 cr'."""
    if v is None:
        return "n/a"
    s = str(int(round(abs(v))))
    if len(s) > 3:
        head, tail, parts = s[:-3], s[-3:], []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        s = ",".join(([head] if head else []) + parts + [tail])
    return "%s₹%s cr" % ("-" if v < 0 else "", s)


def _p(v):
    return "-" if v is None else "%+.1f%%" % v


def _pm(v):
    return "-" if v is None else "%.1f%%" % v


def render(symbol, result):
    out = ["%s%s. Rupees crore except EPS. Source: %s." % (
        symbol, (" (%s)" % result["entity"]) if result.get("entity") else "", result["source"]), ""]
    out.append("%-11s %-8s %16s %8s %16s %8s %7s %9s %8s" % (
        "quarter end", "quarter", "revenue", "rev yoy", "net profit", "np yoy", "margin", "EPS", "EPS yoy"))
    for r in result["rows"]:
        out.append("%-11s %-8s %16s %8s %16s %8s %7s %9s %8s" % (
            r["end"], r["fiscal"], cr(r["revenue"]), _p(r["revenue_yoy"]), cr(r["net_profit"]),
            _p(r["net_profit_yoy"]), _pm(r["net_margin"]), "-" if r["eps"] is None else "₹%.2f" % r["eps"],
            _p(r["eps_yoy"])))
    t = result["ttm"]
    if t:
        out.append("")
        out.append("Last 4 quarters: revenue %s, net profit %s, EPS %s." % (
            cr(t.get("revenue")), cr(t.get("net_profit")),
            "₹%.2f" % t["eps"] if t.get("eps") is not None else "-"))
    out.append("")
    out.append("What changed:")
    for line in changes(result):
        out.append("  - " + line)
    out.append("")
    out.append("Check the numbers against the company's results PDF (its NSE announcement) before you act.")
    return "\n".join(out) + "\n"


def metrics_row(symbol, result):
    rows = result["rows"]
    cur = rows[0] if rows else {}
    t = result["ttm"]
    return {"symbol": symbol, "name": result.get("entity"), "period_end": cur.get("end"),
            "quarter": cur.get("fiscal"), "revenue_ttm_cr": t.get("revenue"),
            "net_profit_ttm_cr": t.get("net_profit"), "eps_ttm": t.get("eps"),
            "revenue_growth_yoy": cur.get("revenue_yoy"), "net_profit_growth_yoy": cur.get("net_profit_yoy"),
            "eps_growth_yoy": cur.get("eps_yoy"), "net_margin": cur.get("net_margin"),
            "source": result["source"]}


def write_metrics(path, rows, today):
    doc = {"as_of": today, "companies": []}
    if os.path.isfile(path):
        try:
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
        except ValueError:
            raise FactsError("%s is not valid JSON" % path)
    have = {c.get("symbol"): i for i, c in enumerate(doc.get("companies", []))}
    for r in rows:
        if r["symbol"] in have:
            doc["companies"][have[r["symbol"]]] = r
        else:
            doc.setdefault("companies", []).append(r)
    doc["as_of"] = today
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2)
        fh.write("\n")


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):   # the rupee sign on a Windows console
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Quarterly results, what changed (trader-analyst, India).")
    ap.add_argument("symbols", nargs="+", help="NSE symbols, e.g. RELIANCE TCS")
    ap.add_argument("--quarters", type=int, default=6)
    ap.add_argument("--standalone", action="store_true", help="standalone results instead of consolidated")
    ap.add_argument("--csv", help="your own quarters (one symbol only): quarter_end,revenue,net_profit,eps")
    ap.add_argument("--metrics", help="merge one row per symbol into this JSON file")
    ap.add_argument("--offline", metavar="DIR", help="read nse-results-<SYMBOL>.json from DIR")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.csv and len(a.symbols) != 1:
        print("facts.py: --csv goes with one symbol", file=sys.stderr)
        return 1
    fetcher = Fetcher(offline=a.offline)
    results, errors, metrics = {}, [], []
    for sym in [s.upper() for s in a.symbols]:
        try:
            if a.csv:
                quarters, src = rows_from_csv(a.csv), "your CSV %s" % os.path.basename(a.csv)
            else:
                doc = fetcher.json(RESULTS_URL % urllib.parse.quote(sym), "nse-results-%s.json" % sym)
                quarters = rows_from_nse(doc, a.standalone)
                src = "NSE results (%s), as filed by the company" % ("standalone" if a.standalone else
                                                                    "consolidated")
            res = analyse(quarters, a.quarters, None, src)
            results[sym] = res
            metrics.append(metrics_row(sym, res))
        except FactsError as e:
            errors.append("%s: %s" % (sym, e))
    if a.metrics and metrics:
        try:
            write_metrics(a.metrics, metrics, _dt.date.today().isoformat())
        except FactsError as e:
            errors.append(str(e))
    if a.json:
        print(json.dumps({"results": results, "errors": errors}, indent=2))
    else:
        for sym, res in results.items():
            sys.stdout.write(render(sym, res))
            sys.stdout.write("\n")
        for e in errors:
            print("note: " + e)
        if a.metrics and metrics:
            print("Wrote %d row(s) to %s." % (len(metrics), a.metrics))
        print("Numbers only: not a buy or sell call. Not financial advice.")
    return 0 if results else 1


if __name__ == "__main__":
    sys.exit(main())
