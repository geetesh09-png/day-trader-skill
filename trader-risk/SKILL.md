---
name: trader-risk
description: >-
  Risk Manager for NSE orders. Checks every proposed order against your
  limits before anything goes to the broker: max loss per trade with
  charges, daily loss, trades per day, reward to risk, the entry window
  (9:30 to 14:45 IST) and square-off time, position size, cash, whole
  shares, MIS / CNC product, no F&O unless allowed, no short selling unless
  allowed. PASS or BLOCK with the reason. Use when the user says "is this
  safe", "check my order", "am I over my limit", or before /trader-broker.
---

# trader-risk

`${CLAUDE_SKILL_DIR}` below is this skill's folder.

```bash
python3 "${CLAUDE_SKILL_DIR}/check.py"                     # trader/orders.json, writes trader/state/risk.json
python3 "${CLAUDE_SKILL_DIR}/check.py" --json
python3 "${CLAUDE_SKILL_DIR}/check.py" --no-write
```

Exit code 0: every order passed. 1: something is blocked. Report each order
as PASS or BLOCK with the reasons, word for word. Never talk the user out
of a BLOCK: fix the order or the rules, then check again.

## What it checks

Every order: format (whole shares, market / limit / SL / SL-M, DAY / IOC,
MIS / CNC / NRML, an order set has both exits), asset (an NSE stock symbol;
futures and options blocked unless `"allow_options": true`), short sales.

Entries on top: blocked list, min / max order, position cap, cash buffer
and margin, duplicates today, orders per day, a stop is required, the loss
at the stop WITH charges against `max_loss_per_trade_inr`, reward:risk, the
daily loss, trades per day, the window (NSE holidays and special sessions
included) and, for intraday (MIS), no entry at or after `flat_by`.

An exit (a sell of shares you hold) is never blocked by the limits or the
window: getting out must always be possible.

The verdicts go to trader/state/risk.json with a fingerprint of each order,
so trader-broker only treats an order as ready if THIS exact order passed
today. Not financial advice.
