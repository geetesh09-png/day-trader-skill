---
name: trader-exit
description: >-
  Exit Planner for NSE intraday trades. Sets the stop and the target BEFORE
  the entry, on NSE's tick grid, and the square-off time (15:10, before the
  broker's auto square-off), so you know when to get out. Stops: the
  opening-range midpoint or low, a price, a percent, or K x ATR. Targets: 1R,
  2R ... or a price. Writes trader/plan.json. Use when the user says "where
  should my stop be", "set a target", "plan the exit", "how much am I
  risking per share", or after /trader-entry triggers.
argument-hint: "[--stop or-mid|or-low|price:X|pct:X|atr:K] [--target 2R]"
---

# trader-exit

`${CLAUDE_SKILL_DIR}` below is this skill's folder.

```bash
python3 "${CLAUDE_SKILL_DIR}/exit.py" plan                                   # from trader/entry.json, or-mid, 2R
python3 "${CLAUDE_SKILL_DIR}/exit.py" plan --stop or-mid --target 1R --write
python3 "${CLAUDE_SKILL_DIR}/exit.py" plan --symbol RELIANCE --entry 2390 --or-high 2386.90 --or-low 2368
python3 "${CLAUDE_SKILL_DIR}/exit.py" plan --stop atr:1.5
python3 "${CLAUDE_SKILL_DIR}/exit.py" show
```

## Rules it applies

- A long's stop rounds DOWN to NSE's tick (under Rs 250: 0.01; 250-1,000:
  0.05; 1,000-5,000: 0.10; 5,000-10,000: 0.50; 10,000-20,000: 1; above:
  5). Targets round to the tick too. NSE reviews each stock's tick monthly,
  so the broker can reject a price off its grid: check the tick in Kite.
- Refused: a stop at or above the entry, a target at or below it, a risk
  under 0.05% of the price (too tight to survive the spread).
- `flat_by` (15:10 by default): out by then, win or lose. Zerodha and Groww
  square off intraday (MIS) positions themselves around 15:15-15:25 and
  charge a fee for it.

## Example (real data)

RELIANCE 24 Feb 2023: entry 2390.00 at 10:05 AM. Stop at the range midpoint
(2386.90 + 2368.00) / 2 = 2377.45, rounded down to the 0.10 tick: 2377.40.
Risk Rs 12.60 a share. Target 1R: 2402.60. Flat by 15:10.

Then: `/trader-timemachine` replays it, `/trader-budget` sizes it after
charges. A stop is a plan, not a guarantee: a gap or a fast market can fill
past it. Not financial advice.
