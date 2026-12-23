# Finance Root-Cause Analysis – Northbank Wealth Partners (fictional)

YuvaIntern Statistical Analyst internship – **Project path**.

**Question:** collection efficiency (CE) at a Guwahati wealth-management firm fell from **94.32 %** (FY26) to **90.47 %** (Q1–Q2 FY27). Managers blame different causes. Which ones are real, how much does each explain, and what should management do?

## Answer in one picture

![Driver tree](figures/driver_tree.png)

| Driver | Impact | Share of decline | Type |
|---|---|---|---|
| Insta Personal Loan (new DSA-sourced product, first-payment defaults) | −2.11 pp | 54.9 % | Structural |
| Loan Against Shares – pledged shares > 20 % below their 6-month high | −0.92 pp | 23.9 % | Structural (market) |
| Quarter-end posting backlog, Sep 2026 | −0.69 pp | 18.0 % | One-off |
| Residual | −0.12 pp | 3.1 % | – |

The driver tree explains **96.8 %** of the decline (target ≥ 80 %). Rejected, with evidence: the Silchar team (Simpson's paradox: product mix), the floating-rate reset (difference-in-differences ≈ 0) and data artefacts (raw vs cleaned trend < 0.1 pp).
**Early warning:** a weekly first-EMI bounce indicator flags the problem **16 weeks** before the headline drop.

## Deliverables

| File | What it is |
|---|---|
| [hypothesis_log.md](hypothesis_log.md) | Problem statement and 6 hypotheses (Part A, committed **before** the data), then results with evidence (Part B) |
| [Root_Cause_Analysis.ipynb](Root_Cause_Analysis.ipynb) | Analysis notebook: cleaning and joining, breakdowns, statistical tests, driver tree, one-off vs structural, early warning, causation checks |
| [figures/driver_tree.png](figures/driver_tree.png) | Driver tree diagram |
| [Root_Cause_Memo.docx](Root_Cause_Memo.docx) | Two-page root-cause memo for management |
| [figures/early_warning.png](figures/early_warning.png), `early_warning_weekly.csv` | Weekly early-warning view |
| [generate_data.py](generate_data.py), `data/` | Simulated dataset (~967k rows) and its generator |
| `results.json` | Every number quoted in the memo and report |

## Data note

The brief describes a fictional firm and supplies no data, so `generate_data.py` (fixed seed) builds a realistic simulated dataset that matches it. It has five sources (customer KYC 65k rows, loans 78k, repayments 702k, daily stock prices 120k, quarterly company financials 1.6k) and the stated quality problems: missing quarterly results, amounts in lakhs and rupees mixed, and duplicate KYC rows. The notebook works only from the raw tables. All company and firm names are fictional.

## Reproduce

```bash
pip install -r ../requirements.txt
python generate_data.py
python ../tools/build_notebook.py root_cause_analysis.py Root_Cause_Analysis.ipynb
```
