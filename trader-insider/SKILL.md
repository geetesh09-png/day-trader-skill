---
name: trader-insider
description: >-
  Insider and Big-Money Tracker for India. Reads what promoters, directors
  and key managers disclose about their own trades under SEBI's insider
  trading (PIT) rules, and the bulk and block deals NSE publishes every day
  with the client's name. Shows buys and sells by value, flags late
  disclosures and stocks on your list, and alerts once on what is new. Use
  when the user says "are promoters buying", "insider trading in RELIANCE",
  "bulk deals today", "what did a big investor buy", "block deals", or on a
  schedule after the close.
argument-hint: "[insider | deals | new]"
---

# trader-insider

India's version of following the big money. (India has no equivalent of
the US Congress trade reports; these are the public disclosures it has.)

`${CLAUDE_SKILL_DIR}` below is this skill's folder.

```bash
python3 "${CLAUDE_SKILL_DIR}/insider.py" insider --symbols RELIANCE        # last 30 days
python3 "${CLAUDE_SKILL_DIR}/insider.py" insider --days 7 --side buy --category promoter
python3 "${CLAUDE_SKILL_DIR}/insider.py" insider --min-value 5            # Rs 5 crore and up
python3 "${CLAUDE_SKILL_DIR}/insider.py" deals                            # today's bulk and block deals
python3 "${CLAUDE_SKILL_DIR}/insider.py" deals --client "FUND NAME"
python3 "${CLAUDE_SKILL_DIR}/insider.py" new                              # only what is new
```

## What the user should know

- Insider trades: promoters, directors and key managers must tell the
  company within 2 trading days of a trade, and the company tells NSE
  within 2 more. The tool flags disclosures that took much longer.
- Not every row is a market trade: an inter-se transfer moves shares
  inside the promoter family, and pledge rows are loans against shares
  (a pledge invoked by a lender can mean forced selling). The tool labels
  them.
- A bulk deal is one client trading over 0.5% of a company's shares in a
  day; a block deal is a single trade of at least Rs 10 crore in the block
  window. They show who traded, not why.
- These are public disclosures, published after the fact. Reading them fast
  is not inside information. Who bought is not a reason to buy.

NSE's site wants a browser and blocks some networks: if it fails, say so and
point the user to nseindia.com (Companies > Insider Trading; Market data >
Bulk / Block deals). Not financial advice.
