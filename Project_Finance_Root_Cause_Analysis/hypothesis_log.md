# Hypothesis Log – Finance Root-Cause Analysis

**Firm:** Northbank Wealth Partners, Guwahati (fictional)
**Analyst:** Palla Chetana Reddy
**Part A written:** 23 Dec 2026, before any data was loaded or explored (see git history: this file is committed before the data and the notebook).

---

## Part A – Pre-registered (written before touching the data)

### Problem statement

Northbank's headline metric, **collection efficiency (CE)**, the share of EMI money that falls due in a period and is collected on time, has slipped over the last two quarters (Q1 and Q2 FY27, April to September 2026). Managers each blame a different cause. The aim is to find which causes actually drive the decline, measure how much of it each one explains, separate one-off effects from structural trends, and recommend actions with a named owner and a measurable target.

**Metric definition (as used in the firm's MIS report):**
CE = Σ amount collected and posted within 5 days of the due date ÷ Σ amount due, for EMIs falling due in the period.

**Comparison:** baseline = the four quarters of FY26 (Apr 2025 to Mar 2026); decline period = Q1 + Q2 FY27 (Apr to Sep 2026).

**Success criteria:** the driver tree explains at least 80% of the observed decline; every rejected hypothesis is documented with evidence; every recommendation names an owner and a measurable target.

### Hypotheses

| ID | Raised by | Hypothesis | Test planned | Would be rejected if |
|----|-----------|-----------|--------------|----------------------|
| H1 | Head of Lending | Falling prices of shares pledged under Loan Against Shares (LAS) push LAS borrowers into missed EMIs. | Dose-response of on-time rate against pledged-stock drawdown; chi-square of shocked vs unshocked LAS loans; logistic regression with controls. | LAS on-time rate shows no relationship with the drawdown, or the relationship existed before the price fall. |
| H2 | Chief Risk Officer | The new *Insta Personal Loan* (launched Feb 2026, sold mainly through DSAs) brought in weak borrowers who are not paying. | Compare Insta with other personal loans in the same segment (chi-square / two-proportion test); first-EMI bounce rate; logistic regression controlling for segment, bureau score and branch; check whether other products changed. | Insta's on-time rate matches comparable products after controls, or the decline is just as large outside Insta. |
| H3 | Regional Manager | The Silchar branch collections team is underperforming. | Branch-level CE trend (t-test on monthly CE); the same comparison *within each product* (logistic regression with product controls). | Silchar's gap disappears once product mix is held constant. |
| H4 | Head of Operations | Much of the drop is a quarter-end posting backlog: customers paid, but payments were posted late. | Compare posting date with the customer's payment (value) date; posting lag in quarter-end weeks vs other weeks (t-test); CE recomputed on value date. | CE on value date falls as much as CE on posting date. |
| H5 | CFO | The April 2026 floating-rate reset raised EMIs and pushed borrowers into delay. | Difference-in-differences: floating vs fixed loans, before vs after April 2026, within the same products (logistic interaction term). | The floating × after-reset interaction is not significant. |
| H6 | Data team | Part of the decline is a data artefact: amounts in lakhs and rupees mixed, and duplicate KYC rows. | Compare CE from raw vs cleaned data over time; check whether unit-mixed or duplicate rows become more common in the decline period. | Cleaning changes the level but not the trend of CE. |

**Note on cause vs correlation:** whichever driver ends up on top must be backed by more than a correlation: timing (the effect starts when the driver starts), dose-response, a comparison group that did not change, a placebo check before the driver existed, and a plausible mechanism.

---

## Part B – Results (filled in after the analysis)

*To be completed from the notebook.*
