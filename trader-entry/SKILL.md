---
name: trader-entry
description: >-
  Entry Timer for NSE stocks. Watches a setup bar by bar and says the exact
  moment to get in: an opening-range breakout (the first 5-minute bar that
  closes above the 9:15-9:30 range high) or a close above a level. Says
  waiting, triggered (with the time and price) or expired. Never places an
  order. Use when the user says "tell me when to get in", "watch RELIANCE",
  "has it broken out", "is it time to buy", or after /trader-scanner.
argument-hint: "SYMBOL [--setup orb|level]"
---

# trader-entry

`${CLAUDE_SKILL_DIR}` below is this skill's folder.

```bash
python3 "${CLAUDE_SKILL_DIR}/entry.py" check RELIANCE              # waiting / triggered / expired
python3 "${CLAUDE_SKILL_DIR}/entry.py" check RELIANCE --write      # save trader/entry.json
python3 "${CLAUDE_SKILL_DIR}/entry.py" watch RELIANCE --every 30   # bar by bar until it triggers
python3 "${CLAUDE_SKILL_DIR}/entry.py" check SBIN --setup level --level 530
python3 "${CLAUDE_SKILL_DIR}/entry.py" watchlist                   # every hit in trader/watchlist.json
```

## The rule (longs only)

- The opening range is the high and low of the 9:15, 9:20 and 9:25 bars.
- It triggers on the first COMPLETED bar after the range that CLOSES above
  the range high. A wick above is not a trigger. The trigger's time is that
  bar's close (the 10:00 bar closes at 10:05 AM).
- No entries before `no_entries_before` (9:30) or after `no_entries_after`
  (14:45) in trader/config.json. On a special session (Muhurat) both move
  with the session.
- A trigger that is minutes old is a different trade: the price, the stop
  distance and the odds have moved. Say so.

`watch` can run in the background (or with /loop): it wakes after each bar
closes and stops on a trigger, on expiry or at the close.

## Example (real data)

RELIANCE, Friday 24 February 2023: range 2368.00 to 2386.90. The 10:00 bar
closed 2390.00: TRIGGERED at 10:05 AM, bar 9. Next: `/trader-exit` sets the
stop and target BEFORE the buy. Nothing was placed.

Yahoo's free bars can lag a few seconds; the broker's price is the one that
fills. Day trading loses most people money. Not financial advice.
