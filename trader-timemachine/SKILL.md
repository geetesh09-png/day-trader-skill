---
name: trader-timemachine
description: >-
  Time Machine for NSE day trades. Before you risk a rupee, replays the rest
  of the session 10,000 times from the stock's own last 60 sessions of
  5-minute bars (9:15 to 3:30 IST), and re-runs the same rule on every one
  of those past sessions. Says how often the target came first, the stop
  came first, or neither, with a plain verdict. Use when the user says
  "what are the odds", "replay this trade", "backtest it", "will it hit my
  target", or after /trader-exit writes a plan.
argument-hint: "[--until 15:10] [--seed 19]"
---

# trader-timemachine

`${CLAUDE_SKILL_DIR}` below is this skill's folder.

```bash
python3 "${CLAUDE_SKILL_DIR}/timemachine.py" run                    # trader/plan.json, 10,000 replays, seed 19
python3 "${CLAUDE_SKILL_DIR}/timemachine.py" run --until 15:10 --write
python3 "${CLAUDE_SKILL_DIR}/timemachine.py" chart                  # ASCII fan chart
```

Use `--until 15:10` (the square-off time) so the replays end when the
trade would. The verdict: the target's share of the replays that hit one
side, against the share that breaks even at that R (50% at 1R, 33% at 2R).

## Example (real data)

RELIANCE 24 Feb 2023, entry 2390.00, stop 2377.40, target 2402.60 (1R),
replayed from the 60 sessions 1 Dec 2022 to 23 Feb 2023: target first 40.5%,
stop first 54.1%, neither 5.3%. The same rule on those 60 real days fired 33
times: 14 target, 13 stop, 6 neither. Verdict: leans toward the stop.
That is the point of looking before you risk money.

## Keep in mind

- R here is before charges. On a small move the charges (brokerage, STT,
  GST ...) are a big share of it: trader-budget shows the rupees.
- It is a simulation built from 60 recent sessions, not a prediction:
  results, news, circuit limits and F&O ban days can do what those days
  never did. Special sessions (Muhurat) are not replayed.
- Same plan, same data and same seed give the same numbers.

Not financial advice.
