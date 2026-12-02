---
name: trader-analyst
description: >-
  Results Analyst for Indian companies. Reads the quarterly results a
  company filed with NSE and sums up what changed: revenue, net profit, net
  margin and EPS, growth against the same quarter a year earlier and the
  quarter before, the last four quarters, with India's April-March
  financial year (Q3 FY23 = October-December 2022). Use when the user says
  "how were the results", "Q3 numbers", "is the company growing", "what
  changed in the quarter", or before trading a stock on its results day.
argument-hint: "SYMBOL [SYMBOL ...]"
---

# trader-analyst

`${CLAUDE_SKILL_DIR}` below is this skill's folder.

```bash
python3 "${CLAUDE_SKILL_DIR}/facts.py" RELIANCE
python3 "${CLAUDE_SKILL_DIR}/facts.py" RELIANCE TCS --quarters 8
python3 "${CLAUDE_SKILL_DIR}/facts.py" RELIANCE --standalone
python3 "${CLAUDE_SKILL_DIR}/facts.py" RELIANCE --metrics trader/metrics.json
python3 "${CLAUDE_SKILL_DIR}/facts.py" RELIANCE --csv my-quarters.csv     # your own numbers
```

## Where the numbers come from

NSE's results data (what the company filed under SEBI's LODR rules),
consolidated by default. NSE's site wants a browser, does not document this
API and blocks some networks. When the tool cannot read NSE's answer it
says so: then take the numbers from the company's results PDF (trader-news
shows the link in its NSE announcement) into a CSV with columns
`quarter_end,revenue,net_profit,eps` (rupees crore, EPS in rupees) and use
`--csv`, or read the PDF directly.

## How to report it

Lead with the latest quarter against the same quarter a year earlier
(Indian results are seasonal), then margins, then anything odd (profit up
while revenue fell usually means other income, tax or an exceptional item:
say "check the results PDF"). Amounts in rupees crore (1 crore = 1,00,00,000).

Numbers only: never say whether a stock is a buy. Not financial advice.
