---
name: trader-budget
description: >-
  Budget Manager for NSE intraday trades, in rupees. Sizes the trade from
  trader-exit's plan to your budget and your max loss per trade AFTER every
  Indian charge (brokerage, STT, exchange charge, SEBI fee, stamp duty,
  GST), says which limit decided it and writes one order set (entry,
  stop-loss, target) to trader/orders.json. Use when the user says "how many
  shares", "size this trade", "I have one lakh", "I only want to risk Rs
  1,000 a trade", "what will the charges be", "set my rules", or after
  /trader-exit.
argument-hint: "[budget in rupees]"
---

# trader-budget

`${CLAUDE_SKILL_DIR}` below is this skill's folder.

```bash
python3 "${CLAUDE_SKILL_DIR}/size.py"                         # trader/plan.json + trader/config.json
python3 "${CLAUDE_SKILL_DIR}/size.py" --write                 # write trader/orders.json
python3 "${CLAUDE_SKILL_DIR}/size.py" --limit --write         # a limit order at the plan's entry
python3 "${CLAUDE_SKILL_DIR}/size.py" --weights RELIANCE=60,SBIN=40 --budget 100000   # a delivery split
```

## Step 1: set the rules once

If `trader/config.json` does not exist, copy `config.example.json` from this
folder and ask the user, in plain words, for:

- **budget** (rupees): only money they can afford to lose.
- **max_loss_per_trade_inr** (1,000): the most one trade may lose at the
  stop, charges included. **max_daily_loss_inr** (3,000),
  **max_trades_per_day** (3).
- **broker**: `zerodha` (Rs 20 or 0.03% an order, whichever is lower) or
  `groww` (Rs 20 or 0.1%, at least Rs 5). Other rates: set
  `brokerage_pct` and `brokerage_cap_inr`.
- **cash_buffer_pct** (10), **max_position_pct** (100), **max_order_inr**
  (1,00,000), **min_order_inr** (500).
- **allow_margin** stays false: intraday (MIS) leverage multiplies losses.
  If the user turns it on, set `mis_leverage` and say what it means.
- **paper** stays true until the user decides otherwise (see trader-broker).

## How it sizes

The most whole shares for which every limit holds: the loss at the stop
plus the round trip's charges within the max loss; the position within the
cap, the max order and the cash after the buffer. The smallest wins, and the
report says which. A stop too far away is a plain refusal, not a smaller
order. So is a target whose profit does not cover the charges.

## Example (real data)

RELIANCE, entry 2390.00, stop 2377.40, target 2402.60, Rs 1,00,000 budget,
Zerodha: 37 shares (bound by the cash after the 10% buffer) = Rs 88,430.
Loss at the stop 37 x 12.60 = Rs 466.20 plus Rs 78.44 charges = Rs 544.64.
Profit at the target after Rs 78.71 charges: Rs 387.49. The charges eat
about a sixth of each move: that is why small targets rarely pay.

Then: `/trader-risk` checks it, `/trader-broker` asks yes or no. Nothing is
placed here. Education and tooling, not financial advice.
