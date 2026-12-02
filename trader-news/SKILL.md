---
name: trader-news
description: >-
  News Monitor for the Indian market. Tracks headlines (Yahoo Finance India)
  and what companies file with NSE (results, board meetings, dividends,
  orders, resignations, rating changes) for every stock you watch or hold,
  shows only what is new, flags what moves a stock, and prints each stock's
  move vs yesterday's close. Use when the user says "any news on RELIANCE",
  "why is SBIN moving", "check the news", "results today", "what did the
  company announce", or before entering a trade.
argument-hint: "[SYMBOL ...]"
---

# trader-news

`${CLAUDE_SKILL_DIR}` below is this skill's folder.

```bash
python3 "${CLAUDE_SKILL_DIR}/news.py"                              # watchlist + plan + portfolio
python3 "${CLAUDE_SKILL_DIR}/news.py" --symbols RELIANCE SBIN
python3 "${CLAUDE_SKILL_DIR}/news.py" --symbols RELIANCE --all --hours 72
python3 "${CLAUDE_SKILL_DIR}/news.py" --no-nse                     # headlines only
python3 "${CLAUDE_SKILL_DIR}/news.py" --json
```

## How to read the output

- `!` marks an NSE filing that usually moves a stock the same day: results,
  board meeting outcomes, dividends / bonus / split / buyback, orders and
  contracts, resignations, pledges, SEBI or NCLT matters.
- Tags: results, analyst, legal, deal, capital, orders, people, promoter,
  rating, risk (circuits, defaults, F&O ban), macro (RBI, repo rate, CPI,
  GST, Budget, FII/DII flows, crude, the Fed).
- MOVING: the stock is 3% or more away from yesterday's close.

## Before a day trade

If the company reports results today, or a board meeting is due, the stock
can gap or jump in minutes: say so plainly. Indian companies often announce
results after 3:30 PM or in the evening; the next morning's open carries it.
An intraday trade is flat by 15:10, so it is not exposed to an evening
announcement, but a result due during market hours is a real risk.

## Facts to keep straight

- NSE's site wants a browser and blocks some networks and cloud servers.
  If the NSE part fails, the headlines still run; the user can read the
  announcements on nseindia.com (Company > Corporate Announcements).
- Headlines are leads, not facts. Open the story or the company's filing
  PDF before acting. Times print in IST.

Not financial advice.
