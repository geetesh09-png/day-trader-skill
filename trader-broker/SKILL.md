---
name: trader-broker
description: >-
  Order Executor for Indian brokers. Shows each order trader-risk passed as
  a plain ticket, asks the user yes or no for ONE order at a time, and only
  then places it: through Zerodha's Kite MCP server (place_order: the entry,
  then the stop-loss and the target as separate orders) or, for Groww, as a
  ticket the user places in the Groww app. Paper by default: Indian brokers
  have no paper account, so on paper nothing is sent. Records every decision
  and fill. Use when the user says "place the order", "buy it", "execute",
  "send it to Zerodha", "square off", "close my position", or after
  /trader-risk passes an order.
---

# trader-broker

`${CLAUDE_SKILL_DIR}` below is this skill's folder.

```bash
python3 "${CLAUDE_SKILL_DIR}/ticket.py" show                       # every ticket, READY or not
python3 "${CLAUDE_SKILL_DIR}/ticket.py" approve --index 1 --reply "<the user's words>"
python3 "${CLAUDE_SKILL_DIR}/ticket.py" result --index 1 --status placed --broker-id <id> \
    --filled-qty 37 --filled-price 2390.40
python3 "${CLAUDE_SKILL_DIR}/ticket.py" fill --symbol RELIANCE --side sell --qty 37 --price 2402.60
python3 "${CLAUDE_SKILL_DIR}/ticket.py" flatten --symbol RELIANCE   # a square-off sell ticket
python3 "${CLAUDE_SKILL_DIR}/ticket.py" log
```

## The one rule

No order goes anywhere without the user's explicit yes for THAT order,
typed in the chat. Show the ticket first (`show`), then wait. `approve`
records the reply word for word and refuses "ok", "sure", "haan", "yes to
all", a yes with a doubt in it, or a yes that names another stock or amount.
One yes covers one ticket. Never approve on the user's behalf, never batch.

## Paper (the default, "paper": true)

Nothing is sent to any broker. After the yes, record it as placed and note
the fill at the price the user sees; trader/portfolio.json and the log track
it like a real trade. Stay on paper until the user has a record they trust.

## Live with Zerodha ("paper": false, "broker": "zerodha")

The ticket shows the exact `place_order` calls for Zerodha's Kite MCP
server: 1) the entry (MIS, market or limit); 2) once it fills, the
stop-loss (SELL, SL-M, trigger price); 3) the target (SELL, LIMIT). NSE has
no bracket order for retail traders, so these are separate orders: when one
exit fills, cancel the other at once (`cancel_order`), or it can open a new
position. Claude's own Allow once / Deny card asks again for each call: keep
the Kite tools on "Needs approval", never "Always allow".

Setup the user does themselves (never in the chat): Zerodha's hosted server
(mcp.kite.trade) is read-only for orders; placing needs their own
self-hosted Kite MCP server with their Kite Connect API key and secret, and
SEBI's rules for API orders ask for a static IP registered with the broker.
Keys go in environment variables, never in the chat.

## Groww ("broker": "groww")

Groww has no official MCP server. After the yes, the user places the
orders in the Groww app (Stocks, Intraday) exactly as the ticket says, then
tells Claude the order id for `result`.

## Square-off

At `flat_by` (15:10) anything still open gets closed: `flatten --symbol
X` writes the sell ticket, then trader-risk (an exit always passes) and the
user's yes. Cancel the open stop-loss and target orders FIRST.

Not financial advice. Most people who day trade lose money.
