---
name: trader-alerts
description: >-
  Price Alerts and the NSE clock. Rings when a price, your stop or your
  target hits, when a stock moves X%, at the opening bell (9:15 IST) and at
  your square-off time (15:10). Knows NSE holidays and special sessions
  (Muhurat, the Budget Sunday session). Use when the user says "alert me
  when", "is the market open", "watch my stop", "remind me to square off",
  "what's the price of", or after /trader-budget and /trader-broker.
argument-hint: "[clock | quote SYMBOL | add | check]"
---

# trader-alerts

`${CLAUDE_SKILL_DIR}` below is this skill's folder.

```bash
python3 "${CLAUDE_SKILL_DIR}/alerts.py" clock                     # is the NSE open? (IST)
python3 "${CLAUDE_SKILL_DIR}/alerts.py" quote RELIANCE SBIN --write
python3 "${CLAUDE_SKILL_DIR}/alerts.py" add --from-plan           # stop, target, square off at flat_by
python3 "${CLAUDE_SKILL_DIR}/alerts.py" add --symbol SBIN --pct 3
python3 "${CLAUDE_SKILL_DIR}/alerts.py" add --opening-bell
python3 "${CLAUDE_SKILL_DIR}/alerts.py" check                     # rings what hit, once
python3 "${CLAUDE_SKILL_DIR}/alerts.py" list
```

Run `check` every few minutes while a trade is open (a scheduled task or
/loop). Each alert rings once; `reset ID` re-arms it.

## Keep in mind

- An alert is information, not an order. The stop-loss order at the broker
  is what actually stops you out; an alert on a delayed quote can come late.
- When the stop or the target fills, cancel the other exit order (NSE has
  no bracket order for retail traders).
- Free Yahoo quotes are delayed and unofficial; Kite / Groww show the price
  that fills.
- The holiday list covers 2023 and 2026; for 2027 check nseindia.com once
  NSE publishes it in December.

Not financial advice.
