# SeriesExam — Unofficial FINRA SIE 2026–2027 Math & Settlement Verifier

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Independent, zero-dependency Python library, CLI, and automated unit test suite by [SeriesExam](https://seriesexam.com/) for verifying **FINRA Securities Industry Essentials (SIE)** quantitative formulas and **2026–2027 NYSE T+1 settlement calendars**. *Not affiliated with, endorsed by, or sponsored by FINRA® or NASAA®. FINRA®, SIE®, and Securities Industry Essentials® are registered trademarks of FINRA.*

## Why This Repo Exists

Many legacy SIE textbooks and flashcards still contain outdated T+2 settlement dates, $100 Rule 3220 gift limits, or hand-calculated bond/option typos. This repository open-sources the deterministic Python verification engine used to audit every quantitative formula, holiday rollover, and option payoff chart on [SeriesExam](https://seriesexam.com/) — so candidates, tutors, and developers can inspect the math, run the test suite locally, or report discrepancies via GitHub Issues.

> **Start with FINRA Official First:** Every SIE candidate should take [FINRA's Official Free SIE Practice Exam](https://www.finra.org/registration-exams-ce/qualification-exams/securities-industry-essentials-exam/practice-test) first for authentic exam phrasing. This repository and our free browser calculators at [seriesexam.com/tools](https://seriesexam.com/tools) are independent study aids — not affiliated with or endorsed by FINRA® or NASAA®.

## What Is Included

- [`finra_sie_math.py`](finra_sie_math.py) — Zero-dependency library + CLI covering:
  - **2026–2027 NYSE Holiday Calendar**, **T+1 Regular-Way Settlement**, **Ex-Dividend Date**, and **Reg T (T+3)** payment deadlines
  - **Bond Seesaw**: Current Yield, straight-line approximate YTM & YTC, Yield-to-Worst (`YTW`), and premium/discount ordering
  - **Municipal Tax-Equivalent Yield (TEY)** and after-tax corporate yield comparisons
  - **Options T-Chart**: Breakeven, max gain, and max loss for Long/Short Calls & Puts
  - **Mutual Fund POP / Sales Charge %**, **Convertible Bond Parity**, **Forward Stock Splits**, and **Margin Reg T / 140% Rehypothecation**
  - **FINRA Regulatory Notice 26-18** retake waiting period schedule (`30/30/180` through Jan 18, 2027 → `15/15/60` starting Jan 19, 2027)
- [`test_finra_sie_math.py`](test_finra_sie_math.py) — Automated `unittest` suite covering holiday rollovers (Good Friday, Juneteenth), callable premium bonds, options, and margin edge cases.
- [`FINRA-SIE-2026-CHEATSHEET.md`](FINRA-SIE-2026-CHEATSHEET.md) — Concise 2026–2027 exam spec sheet (80 items = 75 scored + 5 pretest, 105 min, 70% scaled pass) with primary FINRA/SEC links.

## Quick Start

```bash
# Run all automated math & calendar assertions
python3 -m unittest -v test_finra_sie_math.py

# Check T+1 settlement & Reg T across Good Friday 2026
python3 finra_sie_math.py t1 2026-04-02

# Check T+1 ex-dividend date for a record date
python3 finra_sie_math.py exdiv 2026-06-11

# Verify a callable premium bond (6% coupon at $1,080, 10y maturity, 5y call)
python3 finra_sie_math.py bond --coupon 6 --price 1080 --ytm-years 10 --call-years 5

# Verify a Short Put payoff profile (Short 1 Jan 60 Put @ 3)
python3 finra_sie_math.py option short put --strike 60 --premium 3

# Compute municipal Tax-Equivalent Yield (4.50% muni in 25% bracket)
python3 finra_sie_math.py tey --muni 4.5 --bracket 25
```

## Contributing & Corrections

Spotted an edge case in a settlement holiday, regulatory threshold, or bond convention? Please open an issue or pull request with the primary FINRA/SEC/MSRB rule citation.


## 2026–2027 Official-First Free SIE Study Matrix

| Resource | Cost / Login | 2026 T+1 & $300 Rule 3220? | Best Use |
|---|---|---|---|
| **[FINRA Official SIE Practice Exam](https://www.finra.org/registration-exams-ce/qualification-exams/securities-industry-essentials-exam/practice-test)** | Free / No login | Official regulator baseline | Start here first for authentic exam phrasing (1 fixed 75-Q form) |
| **[FINRA SIE Content Outline (Oct 2025 PDF)](https://www.finra.org/sites/default/files/2025-10/SIE_Content_Outline.pdf)** | Free / PDF | Official 80-item (75+5) blueprint | Verify exact section weights (16% / 44% / 31% / 9%) |
| **[SeriesExam Calculators & 650-Q Free Exam Bank](https://seriesexam.com/tools)** *(Maintainer's project)* | Free core / No login | Yes — verified by this MIT repo | Drill 650 free original questions (6×75-Q SIE mocks + 4 SIE drills + Series 7/63/65/66 50-Q domain mocks; 1,100 total with optional $19 one-time Pass) + T+1 calendar, Bond Seesaw & Options T-Chart |
| **[SeriesExam 1-Page 2026 Formula Dump Sheet](https://seriesexam.com/sie-dump-sheet)** *(Maintainer's project)* | Free / Printable | Yes (2026–2027 rules) | Rapid pre-exam formula and rule review |
