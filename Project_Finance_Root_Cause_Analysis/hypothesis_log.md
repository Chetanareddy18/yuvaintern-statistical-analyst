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

Source: `Root_Cause_Analysis.ipynb`; every number below is in `results.json`.
Observed decline: CE fell from **94.32 %** (FY26) to **90.47 %** (Q1–Q2 FY27), **−3.84 pp**, about **₹39 crore** less collected on time.

| ID | Verdict | Share of decline | Evidence |
|----|---------|------------------|----------|
| H2 Insta Personal Loan | **Accepted – top driver (structural)** | 54.9 % (−2.11 pp) | Insta CE 78.8 % vs 92–95 % for other products. Same-segment comparison: New-to-Credit customers pay on time 76.1 % on Insta vs 91.8 % on regular personal loans (χ² = 7,644, p < 0.001). Logistic regression with segment, bureau score and branch controls: odds ratio 0.37 (p < 0.001). First and second EMIs are missed most (73 % on time, then 87 % from EMI 3), and 68 % of the Insta shortfall comes from those first two EMIs. Median bureau score at sanction 649 vs 726. 80 % sold through DSAs. |
| H1 LAS pledged-share fall | **Accepted (structural, market-driven)** | 23.9 % (−0.92 pp) | Clear dose-response: on-time rate 97.6 % below a 10 % drawdown, 95.2 % at 20–30 %, 85.4 % above 30 % (χ² = 3,832, p < 0.001; logistic coefficient −5.9, p < 0.001). The same relationship existed in FY26 (coefficient −4.8), so the mechanism is not new: what changed is exposure. The share of LAS money due on pledges > 20 % below their 6-month high rose from 19.3 % to 32.9 % after the April–August mid/small-cap sell-off. 89 % of the LAS gap comes from drawdowns > 30 %, and 56 % from shares of the 18 companies that missed FY26 Q4 / FY27 Q1 results (their shares fell 41 % vs 6 % for other mid/small caps, p < 0.001). |
| H4 Quarter-end posting backlog | **Partly accepted – one-off** | 18.0 % (−0.69 pp) | Customers paid, but posting lagged. Mean posting lag is 0.5 days in normal weeks and ~3 days in every quarter-end week, but 4.9 days at the end of Sep 2026 (p < 0.001 vs earlier quarter-ends). The gap between payment-date CE and reported CE was 1.2–1.3 pp every quarter, then 2.5 pp in Q2 FY27. It hits only the last week of September and reverses once payments post. |
| H3 Silchar branch | **Rejected** | 0 % once product mix is controlled | Raw: Silchar's CE fell 4.6 pp more than other branches (p < 0.001). But 40 % of Silchar's money due is Insta (others: 8 %), because the DSA partner is based there. Excluding Insta, Silchar collected 94.58 % vs 94.56 % elsewhere; with product controls the Silchar coefficient is −0.002 (p = 0.92). This is Simpson's paradox: a product-mix effect, not a team problem. |
| H5 Floating-rate reset | **Rejected** | ≈ 0 % | Difference-in-differences, floating vs fixed loans before vs after April 2026 (excluding Insta and stressed LAS): −0.04 pp; logistic interaction coefficient −0.06, p = 0.15. Floating-rate EMIs did go up after the reset, but payment behaviour did not change. |
| H6 Data artefact | **Rejected as a cause of the decline** (cleaning still required) | ≈ 0 % | The naive raw calculation (no de-duplication, no unit fix) differs from the cleaned CE by less than 0.1 pp in every quarter, and the share of rows recorded in lakhs is flat (11–12 % each quarter). Duplicate KYC rows (3,100 customers) would add 35,472 phantom EMI rows in a naive join; mixed units would wreck any rupee totals. These distort volumes, not the trend. |
| – | Residual | 3.1 % (−0.12 pp) | Unexplained remainder. |

**Driver tree explains 96.8 % of the decline (target ≥ 80 % ✔).** Reversing the order in which the two structural drivers are removed gives Insta −2.29 pp and LAS −0.75 pp, so the ranking holds either way.

**Why Insta is a cause, not just a correlation:**
1. *Timing:* the gap starts with the first Insta EMIs (March 2026), and the decline period follows.
2. *Dose-response across branches:* branches with a higher Insta share lost more CE (r = −1.0). With eight branches and only Silchar at a high Insta share (40 %), this is close to a two-group comparison, so it is weak on its own; the placebo in point 3 is the stronger check.
3. *Placebo:* with Insta removed, branch declines no longer relate to Insta share (r = −0.21, p = 0.62).
4. *Comparison group:* New-to-Credit customers' other loans held steady (90.8 % → 91.1 %), and 3,517 customers who hold both an Insta and another loan kept paying the other loan on time (94.2 % → 94.4 %). So the borrowers did not get worse in general; the problem sits with this product.
5. *Mechanism:* lower bureau cut-offs and DSA sourcing → first-payment defaults (73 % on time at EMI 1–2, recovering to 87 %).
6. *Robust to controls:* odds ratio 0.37 after segment, bureau-score and branch controls.

**Early warning (stretch):** a weekly first-EMI bounce-rate indicator crossed its mean + 3σ alert line in the week of **9 Mar 2026**, **16 weeks** before the headline CE drop was visible (29 Jun 2026). The stressed-pledge indicator alerted on 8 Jun 2026, three weeks before the drop.
