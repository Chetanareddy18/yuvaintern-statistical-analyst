"""Generate the SIMULATED dataset for the Finance Root-Cause Analysis project.

YuvaIntern's brief describes a fictional Guwahati wealth-management firm but supplies no data, so this
script builds a realistic synthetic dataset that matches the brief: about 900,000 rows across loans,
repayments, stock prices, company financial statements and customer KYC, including the data-quality
problems the brief lists (missing quarterly results, amounts in lakhs and rupees mixed, duplicate KYC rows).

All firm, customer and company names are fictional. Run:  python generate_data.py  (seed fixed -> identical output)
"""
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(2026)
OUT = Path(__file__).parent / "data"; OUT.mkdir(exist_ok=True)

BRANCHES = ["Guwahati-Dispur", "Guwahati-Paltan Bazaar", "Jorhat", "Dibrugarh", "Silchar", "Tezpur", "Shillong", "Nagaon"]
SEGMENTS = ["HNI", "Affluent", "Mass Affluent", "New-to-Credit"]

# ------------------------------------------------------------------ companies, prices, financials
n_comp = 120
sectors = ["Tea & Plantations", "Infrastructure", "Specialty Chemicals", "Financial Services", "Consumer", "Pharma", "IT Services", "Power"]
prefix = ["Luit", "Barak", "Kopili", "Manas", "Dhansiri", "Subansiri", "Kaziranga", "Majuli", "Umiam", "Dihing", "Jatinga", "Haflong"]
suffix = {"Tea & Plantations": "Estates", "Infrastructure": "Infra Projects", "Specialty Chemicals": "Chemicals", "Financial Services": "Finserv",
          "Consumer": "Consumer Products", "Pharma": "Lifesciences", "IT Services": "Technologies", "Power": "Power Systems"}
comp = pd.DataFrame({"company_id": [f"C{i:03d}" for i in range(n_comp)],
                     "sector": rng.choice(sectors, n_comp),
                     "cap_bucket": np.repeat(["Large", "Mid", "Small"], [30, 45, 45])})
comp["company_name"] = [f"{prefix[i % 12]} {suffix[s]} Ltd" + ("" if i < 12 * 8 else f" {i // 12}") for i, s in enumerate(comp["sector"])]
comp["company_name"] = comp["company_name"].where(~comp["company_name"].duplicated(), comp["company_name"] + " II")
# a mid/small-cap sell-off from mid-April to mid-August 2026; companies that later miss filings fall hardest
hit_sectors = {"Infrastructure", "Specialty Chemicals", "Tea & Plantations"}
comp["selloff"] = comp["cap_bucket"].isin(["Mid", "Small"]) & (comp["sector"].isin(hit_sectors) | (rng.random(n_comp) < 0.25))
comp["missed_filing"] = False
comp.loc[comp[comp["selloff"]].sample(15, random_state=7).index, "missed_filing"] = True

days = pd.bdate_range("2023-01-02", "2026-10-30")
t = np.arange(len(days))
shock_start, shock_end = days.searchsorted(pd.Timestamp("2026-04-15")), days.searchsorted(pd.Timestamp("2026-08-14"))
prices = []
for _, c in comp.iterrows():
    vol = {"Large": 0.012, "Mid": 0.017, "Small": 0.022}[c.cap_bucket]
    r = rng.normal(0.0004, vol, len(days))
    if c.selloff:
        depth = rng.uniform(0.22, 0.42) + (0.15 if c.missed_filing else 0)
        r[shock_start:shock_end] += np.log(1 - depth) / (shock_end - shock_start)
    p = rng.uniform(80, 2500) * np.exp(np.cumsum(r))
    prices.append(pd.DataFrame({"company_id": c.company_id, "trade_date": days, "close_price": p.round(2),
                                "volume": rng.integers(5_000, 900_000, len(days))}))
prices = pd.concat(prices, ignore_index=True)

quarters = pd.period_range("2024Q1", "2027Q2", freq="Q-MAR")          # Indian FY quarters FY24Q1 (Apr-Jun 2023) .. FY27Q2 (Jul-Sep 2026)
fin = []
for _, c in comp.iterrows():
    rev0 = rng.uniform(200, 20_000)                                       # Rs crore
    for i, q in enumerate(quarters):
        trend = 1 + 0.02 * i - (0.25 if c.selloff and q >= pd.Period("2027Q1", "Q-MAR") else 0)
        rev = rev0 * trend * rng.normal(1, 0.05)
        npm = rng.normal(0.10, 0.03) - (0.08 if c.missed_filing and q >= pd.Period("2026Q3", "Q-MAR") else 0)
        fin.append({"company_id": c.company_id, "fiscal_quarter": f"FY{q.qyear % 100}Q{q.quarter}", "quarter_end": q.end_time.date(),
                    "revenue": rev, "net_profit": rev * npm, "total_debt": rev * rng.uniform(0.3, 1.8)})
fin = pd.DataFrame(fin)
# missing quarterly results: the 15 'missed filing' companies have no Q4 FY26 / Q1 FY27 rows; 10 others miss one random quarter
gone = fin["company_id"].isin(comp.loc[comp.missed_filing, "company_id"]) & fin["fiscal_quarter"].isin(["FY26Q4", "FY27Q1"])
rand_gone = fin.sample(10, random_state=3).index
fin = fin[~gone].drop(index=rand_gone, errors="ignore")
# unit mixing in financials: one data vendor reports in Rs lakhs instead of Rs crore
vendor_b = fin["company_id"].isin(comp["company_id"].sample(35, random_state=5))
fin["unit"] = np.where(vendor_b, "Rs lakh", "Rs crore")
for col in ["revenue", "net_profit", "total_debt"]:
    fin.loc[vendor_b, col] *= 100
    fin[col] = fin[col].round(2)

# ------------------------------------------------------------------ customers + duplicate KYC
n_cust = 62_000
seg = rng.choice(SEGMENTS, n_cust, p=[0.08, 0.27, 0.45, 0.20])
branch_p = np.array([0.20, 0.15, 0.12, 0.11, 0.12, 0.10, 0.11, 0.09])
cust = pd.DataFrame({"customer_id": [f"K{i:06d}" for i in range(n_cust)], "segment": seg,
                     "home_branch": rng.choice(BRANCHES, n_cust, p=branch_p),
                     "age": rng.integers(22, 72, n_cust)})
base_score = pd.Series(seg).map({"HNI": 790, "Affluent": 760, "Mass Affluent": 725, "New-to-Credit": 680}).to_numpy()
cust["bureau_score"] = np.clip(rng.normal(base_score, 35), 300, 900).astype(int)
cust["kyc_updated_on"] = pd.to_datetime("2022-01-01") + pd.to_timedelta(rng.integers(0, 1400, n_cust), unit="D")
dup = cust.sample(3_100, random_state=11).copy()                         # re-KYC created a second row instead of updating
dup["kyc_updated_on"] = dup["kyc_updated_on"] + pd.to_timedelta(rng.integers(30, 500, len(dup)), unit="D")
dup["home_branch"] = np.where(rng.random(len(dup)) < 0.5, dup["home_branch"].str.upper() + " ", dup["home_branch"])
kyc = pd.concat([cust, dup]).sample(frac=1, random_state=1).reset_index(drop=True)

# ------------------------------------------------------------------ loans
def months(a, b): return pd.date_range(a, b, freq="MS")
SCALE = 0.56                                                             # tuned so the whole dataset is ~900k rows
rows = []
plan = {  # product: (monthly disbursals, start, channel probs [Branch RM, Digital, DSA], tenure range, ticket Rs)
    "Loan Against Shares": (650, "2023-04-01", [0.85, 0.15, 0.0], (12, 36), (3e5, 3e6)),
    "Loan Against Mutual Funds": (450, "2023-04-01", [0.6, 0.4, 0.0], (12, 24), (2e5, 2e6)),
    "Personal Loan": (800, "2023-04-01", [0.7, 0.3, 0.0], (12, 48), (1e5, 1.2e6)),
    "Business Loan": (300, "2023-04-01", [0.95, 0.05, 0.0], (24, 60), (3e5, 3e6)),
    "Insta Personal Loan": (3_800, "2026-02-01", [0.0, 0.2, 0.8], (6, 12), (1e5, 6e5)),
}
seg_pref = {"Loan Against Shares": [0.35, 0.45, 0.20, 0.0], "Loan Against Mutual Funds": [0.15, 0.45, 0.40, 0.0],
            "Personal Loan": [0.0, 0.25, 0.60, 0.15], "Business Loan": [0.25, 0.45, 0.30, 0.0], "Insta Personal Loan": [0.0, 0.05, 0.35, 0.60]}
cust_by_seg = {s: cust.loc[cust.segment == s, "customer_id"].to_numpy() for s in SEGMENTS}
lid = 0
for prod, (vol, start, ch_p, ten, tick) in plan.items():
    for m in months(start, "2026-09-01"):
        n = rng.poisson(SCALE * (vol * (1 + 0.012 * ((m - pd.Timestamp("2023-04-01")).days / 30)) if prod != "Insta Personal Loan" else vol * min(1, 0.4 + 0.15 * ((m - pd.Timestamp(start)).days / 30))))
        segs = rng.choice(SEGMENTS, n, p=seg_pref[prod])
        cids = np.array([rng.choice(cust_by_seg[s]) for s in segs])
        rows.append(pd.DataFrame({"loan_id": [f"L{lid + i:07d}" for i in range(n)], "customer_id": cids, "product": prod,
                                  "channel": rng.choice(["Branch RM", "Digital", "DSA"], n, p=ch_p),
                                  "disbursal_date": m + pd.to_timedelta(rng.integers(0, 28, n), unit="D"),
                                  "tenure_months": rng.integers(ten[0], ten[1] + 1, n),
                                  "principal_inr": np.exp(rng.uniform(np.log(tick[0]), np.log(tick[1]), n)).round(-3)}))
        lid += n
loans = pd.concat(rows, ignore_index=True)
loans = loans.merge(cust[["customer_id", "home_branch", "segment", "bureau_score"]], on="customer_id")
loans = loans.rename(columns={"home_branch": "branch"})
# the DSA partner selling Insta loans is based in Silchar -> Silchar books far more Insta loans (product-mix, not team, problem)
insta = loans["product"] == "Insta Personal Loan"
loans.loc[insta & (rng.random(len(loans)) < 0.45), "branch"] = "Silchar"
# Insta underwriting: DSA files accepted with a lower bureau cut-off
loans.loc[insta, "bureau_score"] = np.clip(loans.loc[insta, "bureau_score"] - rng.integers(20, 80, insta.sum()), 300, 900)
loans["interest_type"] = np.where(loans["product"].isin(["Personal Loan", "Business Loan", "Loan Against Shares"]) & (rng.random(len(loans)) < 0.5), "Floating", "Fixed")
loans["annual_rate"] = loans["product"].map({"Loan Against Shares": 10.5, "Loan Against Mutual Funds": 9.75, "Personal Loan": 13.0,
                                             "Business Loan": 14.0, "Insta Personal Loan": 21.0}) + rng.normal(0, 0.5, len(loans)).round(2)
las = loans["product"] == "Loan Against Shares"
pledge_w = comp["cap_bucket"].map({"Large": 1, "Mid": 2.2, "Small": 2.6}).to_numpy(); pledge_w = pledge_w / pledge_w.sum()
loans["pledged_company_id"] = None
loans.loc[las, "pledged_company_id"] = rng.choice(comp["company_id"], las.sum(), p=pledge_w)

# ------------------------------------------------------------------ repayment schedule (EMIs due Apr 2025 - Sep 2026)
L = loans.loc[loans["disbursal_date"] < "2026-09-01"].reset_index(drop=True)
k = L["tenure_months"].to_numpy()
rep_idx = np.repeat(np.arange(len(L)), k)
emi_no = np.concatenate([np.arange(1, x + 1) for x in k])
due = (L["disbursal_date"].to_numpy()[rep_idx].astype("datetime64[M]") + emi_no.astype("timedelta64[M]")).astype("datetime64[D]") \
      + (L["disbursal_date"].dt.day.clip(upper=28).to_numpy()[rep_idx] - 1).astype("timedelta64[D]")
keep = (due >= np.datetime64("2025-04-01")) & (due <= np.datetime64("2026-09-30"))
rep_idx, emi_no, due = rep_idx[keep], emi_no[keep], due[keep]
R = L.iloc[rep_idx][["loan_id", "product", "segment", "branch", "bureau_score", "interest_type", "annual_rate",
                     "principal_inr", "tenure_months", "pledged_company_id", "channel"]].reset_index(drop=True)
R["emi_no"], R["due_date"] = emi_no, pd.to_datetime(due)
reset = (R["interest_type"] == "Floating") & (R["due_date"] >= "2026-04-01")      # +75 bp reset from April 2026
rate = (R["annual_rate"] + np.where(reset, 0.75, 0)) / 1200
R["amount_due"] = (R["principal_inr"] * rate / (1 - (1 + rate) ** (-R["tenure_months"]))).round(0)

# pledged-stock drawdown at the due date vs the 120-day high (drives LAS stress)
px = prices.pivot(index="trade_date", columns="company_id", values="close_price")
hi = px.rolling(120, min_periods=1).max()
dd = (1 - px / hi)
lasm = R["product"] == "Loan Against Shares"
pos = px.index.searchsorted(R.loc[lasm, "due_date"]) - 1
R["dd"] = 0.0
R.loc[lasm, "dd"] = dd.to_numpy()[pos, px.columns.get_indexer(R.loc[lasm, "pledged_company_id"])]

# behaviour model (logit of paying within 5 days of the due date)
base = R["product"].map({"Loan Against Shares": 3.4, "Loan Against Mutual Funds": 3.6, "Personal Loan": 3.0,
                         "Business Loan": 2.8, "Insta Personal Loan": 2.55}).to_numpy()
z = base + R["segment"].map({"HNI": 0.3, "Affluent": 0.15, "Mass Affluent": 0.0, "New-to-Credit": -0.25}).to_numpy() \
    + 0.006 * (R["bureau_score"].to_numpy() - 730)
insta_r = (R["product"] == "Insta Personal Loan").to_numpy()
z -= np.where(insta_r & (R["emi_no"].to_numpy() <= 2), 0.9, 0)                    # early payment default
z -= np.where(lasm, 7.5 * np.clip(R["dd"].to_numpy() - 0.15, 0, None), 0)          # dose-response margin stress
z += rng.normal(0, 0.25, len(R))
p_on = 1 / (1 + np.exp(-z))
u = rng.random(len(R))
late_p = np.where(insta_r, 0.45, 0.70)                                             # of those not on time, share paid within 60 days
delay = np.where(u < p_on, rng.integers(-3, 4, len(R)),
                 np.where(rng.random(len(R)) < late_p, rng.integers(6, 60, len(R)), -999))
R["value_date"] = np.where(delay == -999, pd.NaT, R["due_date"] + pd.to_timedelta(np.where(delay == -999, 0, delay), unit="D"))
R["value_date"] = pd.to_datetime(R["value_date"])
R["amount_paid"] = np.where(R["value_date"].notna(), R["amount_due"], 0.0)
partial = R["value_date"].notna() & (rng.random(len(R)) < 0.02)
R.loc[partial, "amount_paid"] = (R.loc[partial, "amount_due"] * rng.uniform(0.3, 0.9, partial.sum())).round(0)

# posting: normally T+0/1; quarter-end backlog in the last 7 days of each quarter; Sep 2026 was exceptional
vd = R["value_date"]
q_end = vd.dt.to_period("Q").dt.end_time.dt.normalize()
last_week = (q_end - vd).dt.days.between(0, 6)
lag = rng.integers(0, 2, len(R)).astype(float)
lag += np.where(last_week, rng.integers(1, 5, len(R)), 0)
lag += np.where(last_week & (vd.dt.to_period("Q") == pd.Period("2026Q3", "Q")) & (rng.random(len(R)) < 0.3), rng.integers(4, 10, len(R)), 0)
R["posted_date"] = vd + pd.to_timedelta(np.where(vd.notna(), lag, 0), unit="D")

# unit mixing: the legacy system in Jorhat and Tezpur exports amounts in Rs lakh for part of the period, plus stray blanks
legacy = R["branch"].isin(["Jorhat", "Tezpur"]) & (rng.random(len(R)) < 0.55)
R["amt_unit"] = np.where(legacy, rng.choice(["LAKH", "Lakhs", "lakh"], len(R)), "INR")
for col in ["amount_due", "amount_paid"]:
    R[col] = np.where(legacy, (R[col] / 1e5).round(4), R[col])
blank = rng.random(len(R)) < 0.01
R.loc[blank, "amt_unit"] = None
R = R.sample(frac=1, random_state=4).reset_index(drop=True)
R.insert(0, "repayment_id", [f"R{i:08d}" for i in range(len(R))])
repay = R[["repayment_id", "loan_id", "emi_no", "due_date", "amount_due", "amount_paid", "amt_unit", "value_date", "posted_date"]]

# loans table: amounts in mixed units too (sanction letters from some branches typed in lakhs)
loans_out = loans[["loan_id", "customer_id", "product", "channel", "branch", "disbursal_date", "tenure_months", "interest_type",
                   "annual_rate", "pledged_company_id"]].copy()
lak = rng.random(len(loans)) < 0.18
loans_out["sanctioned_amount"] = np.where(lak, (loans["principal_inr"] / 1e5).round(2), loans["principal_inr"])
loans_out["amount_unit"] = np.where(lak, rng.choice(["Lakhs", "L", "lakh"], len(loans)), rng.choice(["INR", "Rs"], len(loans), p=[0.9, 0.1]))
loans_out["bureau_score_at_sanction"] = loans["bureau_score"]

# ------------------------------------------------------------------ write
kyc.to_csv(OUT / "customer_kyc.csv.gz", index=False)
loans_out.to_csv(OUT / "loans.csv.gz", index=False)
repay.to_csv(OUT / "repayments.csv.gz", index=False)
prices.to_csv(OUT / "stock_prices.csv.gz", index=False)
fin.to_csv(OUT / "company_financials.csv.gz", index=False)
comp[["company_id", "company_name", "sector", "cap_bucket"]].to_csv(OUT / "companies.csv", index=False)
sizes = {n: len(d) for n, d in [("customer_kyc", kyc), ("loans", loans_out), ("repayments", repay), ("stock_prices", prices),
                                ("company_financials", fin), ("companies", comp)]}
print(sizes, "total rows:", sum(sizes.values()))
