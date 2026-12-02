---
name: trader-scanner
description: >-
  Chart Scanner for the Indian market (NSE). Scans the NSE F&O stocks (or
  every NSE stock) for setups: opening-range breakouts after 9:30 AM IST, and
  before the open the daily setups (20-day breakout, bull flag, reclaimed the
  20-day average, oversold, oversold bounce). Writes trader/watchlist.json.
  Use when the user says "scan the market", "what's breaking out", "find me
  a setup", "which stocks crossed the opening range", "pre-market scan",
  "Nifty stocks moving", or starts a trading day.
argument-hint: "[orb | daily | universe]"
---

# trader-scanner

The Chart Scanner finds charts that match a rule. A scan is a list of charts,
not a list of stocks to buy. Day trading loses most people money.

`${CLAUDE_SKILL_DIR}` below is this skill's folder (where this SKILL.md lives).

```bash
python3 "${CLAUDE_SKILL_DIR}/scan.py" universe                 # NSE F&O stocks -> trader/universe.txt
python3 "${CLAUDE_SKILL_DIR}/scan.py" universe --all           # every EQ-series NSE stock (~2,000)
python3 "${CLAUDE_SKILL_DIR}/scan.py" daily                    # before 9:15 IST: daily setups
python3 "${CLAUDE_SKILL_DIR}/scan.py" orb                      # after 9:35 IST: breakouts so far
python3 "${CLAUDE_SKILL_DIR}/scan.py" orb --at 10:15           # cut the clock at 10:15 IST
python3 "${CLAUDE_SKILL_DIR}/scan.py" daily --symbols RELIANCE,SBIN,TCS
```

Times are India time (IST, UTC+5:30, no daylight saving). `--now
"2023-02-24 10:15"` replays a past moment with `--offline FILE`.

## How to run it

1. **No universe yet?** Run `universe` first. It downloads NSE's
   `fo_mktlots.csv` (the ~200 stocks with futures and options: liquid, the
   ones intraday traders use). `--all` uses `EQUITY_L.csv` and keeps the EQ
   series only (BE / BZ stocks are trade-for-trade: no intraday). NSE blocks
   some networks; if it does, ask the user to download the file in a browser
   from nsearchives.nseindia.com and pass the folder with `--offline`.
2. **Before 9:15**: `daily`. Liquidity floor Rs 50 and 5,00,000 shares.
3. **After 9:35**: `orb`. The opening range is 9:15 to 9:30 (three
   5-minute bars). A hit is the first completed bar that CLOSES above the
   range high. No new entries after `no_entries_after` (14:45 by default).
4. Show the hits in a short table (time, symbol, price, range, % over) and
   say how many charts were scanned. Then: pick ONE chart, `/trader-news
   SYMBOL`, then `/trader-entry SYMBOL`.

## Facts to keep straight

- Symbols are NSE symbols (RELIANCE, M&M, BAJAJ-AUTO). Yahoo gets
  RELIANCE.NS; indices NIFTY (^NSEI) and BANKNIFTY (^NSEBANK).
- The NSE calendar inside covers 2023 and 2026 (holidays, the Union Budget
  Sunday session, Muhurat). For 2027 NSE publishes the list in December.
- Yahoo's data is free, unofficial and can lag. A stock frozen at its upper
  or lower circuit shows flat bars or none: the scan skips a chart with a
  missing bar.

Not financial advice.
