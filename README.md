# The Day Trader skill, India edition (NSE)

11 Claude skills for intraday trading on India's NSE: scan the F&O stocks,
track NSE filings and breaking news, time every entry and exit on India
time, size every trade to your max loss after Indian charges, and replay
every outcome before you risk a rupee.

This is the India edition of Jake Schincariol's
[Day Trader skill](https://github.com/Jakeschincariol/day-trader-skill)
(MIT). The method is his. What changed for India:

| | US original | India edition |
| --- | --- | --- |
| Market | NYSE / Nasdaq, 9:30 to 4:00 ET, daylight saving | NSE, 9:15 to 3:30 IST, no daylight saving |
| Calendar | NYSE holidays and half days | NSE holidays, the Budget Sunday session, Muhurat trading |
| Universe | Nasdaq Trader lists | NSE's F&O stocks (fo_mktlots.csv) or every EQ-series stock (EQUITY_L.csv) |
| Prices | cents | NSE's tick grid (0.01 under Rs 250, 0.05 to 1,000, 0.10 to 5,000 ...) |
| Money | dollars, no costs | rupees with Indian grouping; brokerage, STT, exchange, SEBI, stamp duty and GST in every max loss |
| Square-off | flat by 3:55 PM | flat by 15:10, before the broker's MIS auto square-off |
| News | Yahoo + SEC 8-K filings | Yahoo India + NSE corporate announcements |
| Results | SEC XBRL | NSE quarterly results, India's April-March financial year |
| Big money | Pelosi / Congress trades | SEBI insider (PIT) disclosures + NSE bulk and block deals |
| Broker | Alpaca (paper account) | Zerodha Kite MCP (place_order) or Groww (by hand); paper = nothing sent |

Free, MIT, no signup. The tools are plain Python (3.8 or newer, nothing to
pip install) that read free public data: Yahoo Finance charts for NSE
symbols and NSE's own files. Nothing in this pack can place an order on its
own, and paper trading is the default.

## Install

Paste this into Claude:

```
https://github.com/geetesh09-png/day-trader-skill

install skill
```

Or as a plugin, in Claude Code:

```
/plugin marketplace add geetesh09-png/day-trader-skill
/plugin install india-day-trader-skill@india-day-trader-skill
```

Or copy the folders:

```bash
git clone https://github.com/geetesh09-png/day-trader-skill.git
cp -r day-trader-skill/trader-* ~/.claude/skills/
```

## The eleven

| command | job | what it does |
| --- | --- | --- |
| `/trader-scanner` | Chart Scanner | Scans the NSE F&O stocks for opening-range breakouts and daily setups. |
| `/trader-news` | News Monitor | Tracks headlines and NSE company filings on every stock you watch. |
| `/trader-entry` | Entry Timer | Watches a setup bar by bar and tells you the moment to get in. |
| `/trader-exit` | Exit Planner | Sets the stop and target on NSE's tick grid, and the square-off time. |
| `/trader-timemachine` | Time Machine | Replays the trade 10,000 times, plus every past day the setup fired. |
| `/trader-risk` | Risk Manager | Checks every order against your limits, charges included. |
| `/trader-budget` | Budget Manager | Sizes every trade to your budget and max loss after Indian charges. |
| `/trader-broker` | Order Executor | Zerodha Kite or Groww tickets, paper by default, never without your yes. |
| `/trader-alerts` | Price Alerts | Rings on your stop, your target, the opening bell and square-off, on the NSE clock. |
| `/trader-analyst` | Results Analyst | Reads quarterly results and sums up what changed (Q3 FY23 style). |
| `/trader-insider` | Insider Tracker | Promoter and director trades (SEBI PIT) and NSE bulk and block deals. |

## How to use it

Everything lands in a `trader/` folder in your project, and each skill reads
what the last one wrote:

```
scanner -> news -> entry -> exit -> timemachine -> budget -> risk -> broker   (one trade)
alerts: stop, target, square off by 15:10                                      (while it is open)
news / analyst / insider                                                       (on a schedule)
```

An example on real NSE data: RELIANCE, Friday 24 February 2023 (the tests
reproduce every number; the 1-minute bars are from
[aeron7/nifty-banknifty-intraday-data](https://github.com/aeron7/nifty-banknifty-intraday-data)).

1. **`/trader-scanner`** at 10:15 AM IST: of 88 usable F&O charts, 17 had
   closed above their 15-minute opening range. RELIANCE is one: range
   2368.00 to 2386.90, the 10:00 candle closed at 2390.00, 0.13% over.
2. **`/trader-news`**: any results, board meeting or order news in its NSE
   filings that morning, and its move vs yesterday's close.
3. **`/trader-entry`** watched RELIANCE bar by bar: TRIGGERED at 10:05 AM,
   the first 5-minute close above the range, 2390.00.
4. **`/trader-exit`** set the plan before the entry: stop at the range
   midpoint, 2377.45 rounded down to the 0.10 tick, 2377.40, so Rs 12.60 a
   share at risk; target 1R, 2402.60; flat by 15:10 either way.
5. **`/trader-timemachine`** replayed the rest of the day 10,000 times from
   RELIANCE's own last 60 sessions (seed 19): target first 40.5%, stop
   first 54.1%, neither 5.3%. The same rule on those 60 real sessions fired
   33 times: 14 target, 13 stop, 6 neither. Its verdict: leans toward the
   stop. That is the point of looking before you risk money.
6. **`/trader-budget`** with Rs 1,00,000 and a Rs 1,000 max loss per trade,
   Zerodha's charges: 37 shares (Rs 88,430, bound by the cash after the 10%
   buffer). Loss at the stop: Rs 466.20 plus Rs 78.44 of charges = Rs
   544.64. Profit at the target after charges: Rs 387.49. Charges take
   about a sixth of a move this size.
7. **`/trader-risk`** checks it: max loss with charges, daily loss, trades
   per day, reward to risk, the 9:30-14:45 entry window, the square-off
   time, product, cash. PASS or BLOCK, with the reason.
8. **`/trader-broker`** shows the ticket and waits for your typed yes for
   that one order. On paper (the default) nothing is sent. Live with
   Zerodha: three `place_order` calls (the entry, then an SL-M stop-loss and
   a LIMIT target once it fills), each behind Claude's own Allow once / Deny
   card. With Groww, you place the ticket in the Groww app.
9. **`/trader-alerts`** rings on the stop, the target and at 15:10 to
   square off whatever is still open.

## The tools

```bash
python3 trader-scanner/scan.py universe                       # NSE F&O stocks -> trader/universe.txt
python3 trader-scanner/scan.py daily                          # pre-market setups
python3 trader-scanner/scan.py orb --at 10:15                 # opening-range breakouts so far
python3 trader-news/news.py --symbols RELIANCE --hours 12     # headlines, NSE filings, today's move
python3 trader-entry/entry.py check RELIANCE --setup orb      # waiting / triggered / expired
python3 trader-entry/entry.py watch RELIANCE --every 30       # bar by bar until it triggers
python3 trader-exit/exit.py plan --stop or-mid --target 1R --write   # -> trader/plan.json
python3 trader-timemachine/timemachine.py run --until 15:10   # 10,000 replays + the history
python3 trader-budget/size.py --write                         # -> trader/orders.json, after charges
python3 trader-risk/check.py                                  # PASS / BLOCK per order
python3 trader-broker/ticket.py show                          # the tickets, READY or not
python3 trader-alerts/alerts.py add --from-plan               # stop, target, square off
python3 trader-alerts/alerts.py check                         # rings what hit, once
python3 trader-analyst/facts.py RELIANCE                      # quarters, growth, EPS
python3 trader-insider/insider.py deals                       # today's bulk and block deals
```

```bash
python3 -m unittest discover -s tests -v
```

The tests run offline. The scanner, entry, exit and time machine tests use
real NSE bars (90 stocks on 24 Feb 2023; RELIANCE from 1 Dec 2022). The
news, results and insider fixtures are constructed in the shape of the live
feeds for a made-up company, DEMOIND.

## Fine print

**Not financial advice.** This is software that reads public data and does
arithmetic. It does not know your situation and it cannot see the future.
SEBI's own study found that about 9 in 10 individual F&O traders lost money,
and most intraday traders lose too. You can lose money. Decide for
yourself, and talk to a SEBI-registered adviser if you need advice.

**No trade goes through until you say yes.** Only `/trader-broker` can lead
to an order, and only after `/trader-risk` passes that exact order and you
type yes for it in the chat. Set your broker tools to "Needs approval" in
Claude, never "Always allow". No F&O, margin (MIS leverage) or short
selling unless you turn them on.

**Paper first.** Indian brokers have no paper account, so `"paper": true`
(the default) means nothing is sent: you track the trade as if it filled.
Zerodha's hosted Kite MCP server is read-only for orders; placing orders
needs your own Kite Connect app and self-hosted Kite MCP server, and SEBI's
rules for API orders ask for a static IP registered with your broker. Keys
live in environment variables, never in the chat.

**Charges are real.** Every max loss and every target here is after
brokerage, STT, exchange charges, SEBI fees, stamp duty and GST, at 2026
rates. If your broker charges differently, set the rates in
`trader/config.json`.

**The Time Machine is a simulation, not a prediction.** Results days, news,
circuit limits and F&O ban periods can do what the last 60 sessions never
did.

**A stop is a plan, not a guarantee.** In a fast market, at a circuit
limit, or across a gap, a stop-loss can fill well past its price, or not at
all if the stock is frozen at its circuit.

**The data is free and unofficial.** Yahoo Finance's endpoints are not an
official API: they can lag, change or rate-limit you. NSE's site wants a
browser and blocks some networks and cloud servers. Check anything that
matters against your broker before you act on it.

**Taxes.** Intraday equity profits are speculative business income in
India. Nothing here is tax advice.

## Files

```
trader-scanner/     SKILL.md, scan.py
trader-news/        SKILL.md, news.py
trader-entry/       SKILL.md, entry.py
trader-exit/        SKILL.md, exit.py
trader-timemachine/ SKILL.md, timemachine.py
trader-risk/        SKILL.md, check.py
trader-budget/      SKILL.md, size.py, config.example.json, targets.example.json
trader-broker/      SKILL.md, ticket.py, claude_desktop_config.example.json
trader-alerts/      SKILL.md, alerts.py, alerts.example.json
trader-analyst/     SKILL.md, facts.py, metrics.example.json
trader-insider/     SKILL.md, insider.py
tests/              unittest suite + offline fixtures
```

MIT. Original US edition by [Jake Schincariol](https://opusjake.ai); India
edition adapted from it.
