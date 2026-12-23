# %% [markdown]
# # Task 5 – Analytics Report & Insights: Customer Churn at a Telecom Provider
# **Dataset:** IBM *Telco Customer Churn* sample (7,043 customers, one quarter, published by IBM on GitHub).
#
# ## 1. Business objective
# The retention team wants to know **who is leaving, why, and how much revenue is at risk**, so it can decide where to spend a limited retention budget.
#
# **Key questions**
# 1. What is the churn rate and how much monthly revenue does it cost?
# 2. Which customer segments churn the most (contract, tenure, service, payment, demographics)?
# 3. Which factors matter most when looked at together?
# 4. What actions should be taken first?
#
# **Stakeholders:** Head of Customer Retention (decides budget), Marketing (runs offers), Customer Service (support add-ons), Finance (revenue impact).
#
# **KPIs:** churn rate, monthly recurring revenue (MRR) lost, average tenure of churners, churn rate by segment.

# %%
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

SEED = 42
FIG_DIR = Path("figures"); FIG_DIR.mkdir(exist_ok=True)
sns.set_theme(style="whitegrid")
results = {}

raw = pd.read_csv("../data/telco_churn.csv")
print(raw.shape); print(raw.head(3).T)

# %% [markdown]
# ## 2. Data preparation

# %%
df = raw.copy()
blank = (df["TotalCharges"].str.strip() == "").sum()
print("blank TotalCharges:", blank, "– tenure of those customers:", df.loc[df["TotalCharges"].str.strip() == "", "tenure"].unique())
df["TotalCharges"] = pd.to_numeric(df["TotalCharges"], errors="coerce").fillna(0)   # brand-new customers, nothing billed yet
df["churn"] = (df["Churn"] == "Yes").astype(int)
df["SeniorCitizen"] = df["SeniorCitizen"].map({0: "No", 1: "Yes"})
df["tenure_band"] = pd.cut(df["tenure"], [-1, 6, 12, 24, 48, 72], labels=["0-6 m", "7-12 m", "13-24 m", "25-48 m", "49-72 m"])
addons = ["OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport", "StreamingTV", "StreamingMovies"]
df["n_addons"] = (df[addons] == "Yes").sum(axis=1)
df["has_security_or_support"] = ((df["OnlineSecurity"] == "Yes") | (df["TechSupport"] == "Yes")).map({True: "Yes", False: "No"})
print("duplicates on customerID:", df["customerID"].duplicated().sum(), "| missing:", df.isna().sum().sum())
results["customers"] = len(df); results["blank_total_charges"] = int(blank)

# %% [markdown]
# ## 3. Headline metrics

# %%
churn_rate = df["churn"].mean()
mrr_total = df["MonthlyCharges"].sum()
mrr_lost = df.loc[df.churn == 1, "MonthlyCharges"].sum()
kpis = {
    "churn_rate_pct": round(churn_rate * 100, 1),
    "churned_customers": int(df["churn"].sum()),
    "mrr_total": round(mrr_total), "mrr_lost": round(mrr_lost),
    "mrr_lost_pct": round(mrr_lost / mrr_total * 100, 1),
    "annualised_revenue_lost": round(mrr_lost * 12),
    "avg_monthly_charge_churned": round(df.loc[df.churn == 1, "MonthlyCharges"].mean(), 2),
    "avg_monthly_charge_stayed": round(df.loc[df.churn == 0, "MonthlyCharges"].mean(), 2),
    "median_tenure_churned": float(df.loc[df.churn == 1, "tenure"].median()),
    "median_tenure_stayed": float(df.loc[df.churn == 0, "tenure"].median()),
}
for k, v in kpis.items(): print(f"{k:<30}{v}")
results["kpis"] = kpis

# %% [markdown]
# ## 4. Segment analysis

# %%
def segment(col):
    g = df.groupby(col, observed=True).agg(customers=("churn", "size"), churn_rate=("churn", "mean"),
                                           mrr_lost=("MonthlyCharges", lambda s: s[df.loc[s.index, "churn"] == 1].sum()))
    g["churn_rate"] = (g["churn_rate"] * 100).round(1); g["share_of_lost_mrr_%"] = (g["mrr_lost"] / mrr_lost * 100).round(1)
    chi2, p, *_ = stats.chi2_contingency(pd.crosstab(df[col], df["churn"]))
    g["mrr_lost"] = g["mrr_lost"].round(0)
    return g, p

seg_cols = ["Contract", "tenure_band", "InternetService", "PaymentMethod", "has_security_or_support", "SeniorCitizen", "PaperlessBilling", "Partner", "gender"]
seg_tables = {}
for c in seg_cols:
    t, p = segment(c); seg_tables[c] = t
    print(f"\n=== {c}  (chi-square p = {p:.1e})"); print(t)
    results.setdefault("segments", {})[c] = {"table": t["churn_rate"].to_dict(), "share_lost_mrr": t["share_of_lost_mrr_%"].to_dict(), "p": float(f"{p:.1e}")}

# %%
fig, axes = plt.subplots(2, 3, figsize=(16, 9))
for ax, c in zip(axes.flat, ["Contract", "tenure_band", "InternetService", "PaymentMethod", "has_security_or_support", "SeniorCitizen"]):
    t = seg_tables[c]
    bars = ax.bar(t.index.astype(str), t["churn_rate"], color=["#C44E52" if v > churn_rate * 100 else "#4C72B0" for v in t["churn_rate"]])
    ax.axhline(churn_rate * 100, color="black", ls="--", lw=1, label=f"overall {churn_rate:.1%}")
    ax.bar_label(bars, fmt="%.1f%%", fontsize=9); ax.set_title(f"Churn rate by {c}"); ax.set_ylabel("churn %")
    ax.tick_params(axis="x", rotation=15)
axes[0, 0].legend()
plt.tight_layout(); plt.savefig(FIG_DIR / "t5_segments.png", dpi=150); plt.show()

# %% [markdown]
# ## 5. Combined view: contract × tenure, and revenue at risk

# %%
heat = df.pivot_table(values="churn", index="Contract", columns="tenure_band", aggfunc="mean", observed=True) * 100
counts = df.pivot_table(values="churn", index="Contract", columns="tenure_band", aggfunc="size", observed=True)
fig, axes = plt.subplots(1, 2, figsize=(15, 4.5))
sns.heatmap(heat, annot=True, fmt=".0f", cmap="Reds", ax=axes[0], cbar_kws={"label": "churn %"}); axes[0].set_title("Churn % by contract and tenure")
sns.kdeplot(data=df, x="MonthlyCharges", hue="Churn", common_norm=False, fill=True, ax=axes[1]); axes[1].set_title("Monthly charges: churned vs stayed")
plt.tight_layout(); plt.savefig(FIG_DIR / "t5_contract_tenure.png", dpi=150); plt.show()
print(counts)
results["mtm_new_churn_pct"] = round(heat.loc["Month-to-month", "0-6 m"], 1)
results["two_year_churn_pct"] = round(df.loc[df.Contract == "Two year", "churn"].mean() * 100, 1)

# %%
# the highest-risk group in plain words
risk = df[(df.Contract == "Month-to-month") & (df.InternetService == "Fiber optic") & (df.has_security_or_support == "No")]
results["risk_group"] = {"customers": len(risk), "share_of_base_pct": round(len(risk) / len(df) * 100, 1),
                         "churn_rate_pct": round(risk.churn.mean() * 100, 1),
                         "share_of_churners_pct": round(risk.churn.sum() / df.churn.sum() * 100, 1),
                         "share_of_lost_mrr_pct": round(risk.loc[risk.churn == 1, "MonthlyCharges"].sum() / mrr_lost * 100, 1)}
print(results["risk_group"])

# %% [markdown]
# ## 6. Which factors matter when looked at together? (logistic regression)
# A simple, explainable model: odds ratios show how much each factor multiplies the odds of churn, holding the others fixed.

# %%
feat = pd.get_dummies(df[["Contract", "InternetService", "PaymentMethod", "has_security_or_support", "SeniorCitizen", "PaperlessBilling", "Partner", "Dependents"]], drop_first=True).astype(int)
feat["tenure_years"] = df["tenure"] / 12
feat["monthly_charges_x10"] = df["MonthlyCharges"] / 10
Xtr, Xte, ytr, yte = train_test_split(feat, df["churn"], test_size=0.25, random_state=SEED, stratify=df["churn"])
lr = LogisticRegression(max_iter=2000).fit(Xtr, ytr)
auc = roc_auc_score(yte, lr.predict_proba(Xte)[:, 1])
odds = pd.Series(np.exp(lr.coef_[0]), index=feat.columns).sort_values()
print(f"test ROC-AUC = {auc:.3f}"); print(odds.round(2))
results["logit_auc"] = round(auc, 3); results["odds_ratios"] = odds.round(2).to_dict()
plt.figure(figsize=(8, 5.5)); colors = ["#55A868" if v < 1 else "#C44E52" for v in odds]
plt.barh(odds.index, odds.values, color=colors); plt.axvline(1, color="black", lw=1); plt.xscale("log")
plt.title("Odds ratio of churn (log scale; <1 protects, >1 raises risk)"); plt.tight_layout()
plt.savefig(FIG_DIR / "t5_odds_ratios.png", dpi=150); plt.show()

# %% [markdown]
# ## 7. Sizing the opportunity (scenario, not a forecast)
# **Assumption:** a retention offer moves 20 % of month-to-month customers in their first year onto a one-year contract, and those customers then churn at the one-year-contract rate.

# %%
target = df[(df.Contract == "Month-to-month") & (df.tenure <= 12)]
rate_now = target.churn.mean(); rate_one_year = df.loc[df.Contract == "One year", "churn"].mean()
moved = 0.20 * len(target)
saved_customers = moved * (rate_now - rate_one_year)
saved_mrr = saved_customers * target["MonthlyCharges"].mean()
results["scenario"] = {"target_customers": len(target), "target_churn_pct": round(rate_now * 100, 1), "one_year_churn_pct": round(rate_one_year * 100, 1),
                       "customers_saved": round(saved_customers), "mrr_saved": round(saved_mrr), "annual_saved": round(saved_mrr * 12)}
print(results["scenario"])

# %% [markdown]
# ## 8. Executive summary
# - **26.5 % of customers (1,869 of 7,043) churned**, taking **$139,131 of monthly recurring revenue (30.5 % of MRR)** – about **$1.67 M a year**. Churners paid more per month ($74.44 vs $61.27), so revenue loss is larger than the customer count suggests.
# - **Churn is an early-life, month-to-month problem.** Month-to-month contracts churn at 42.7 % (two-year: 2.8 %) and carry 86.9 % of lost MRR. Customers in their first 6 months churn at 52.9 %; month-to-month customers in that window at 55.2 %.
# - **Fiber-optic customers churn at 41.9 %** and are 82.2 % of lost MRR – a likely price/value or service-quality issue.
# - **Electronic-check payers churn at 45.3 %**, about three times the rate of automatic card or bank payers (15–17 %).
# - **Customers with online security or tech support churn half as often** (17.1 % vs 33.4 %).
# - **One group stands out:** month-to-month + fiber + no security/support = 21.6 % of customers but 49.5 % of churners and 56.3 % of lost MRR (churn 60.7 %).
# - Gender makes no difference (p = 0.49). Seniors churn more (41.7 % vs 23.6 %).
# - Holding everything else fixed (logistic regression, test ROC-AUC 0.84), a two-year contract cuts churn odds by ~74 %, security/support by ~45 %; fiber raises them by ~66 % and electronic check by ~49 %.
#
# ## 9. Recommendations (in priority order)
# | # | Action | Target | Why | Measure of success |
# |---|---|---|---|---|
# | 1 | Offer a discounted move to a 1-year contract in months 1–6 | Month-to-month, tenure ≤ 12 m (1,994 customers) | 51.4 % churn vs 11.3 % on 1-year contracts | churn of this group, contract conversion % |
# | 2 | Bundle free online security + tech support for 3 months | Fiber customers without either | protective factor; the highest-risk group lacks it | churn of fiber customers, add-on uptake |
# | 3 | Incentivise switching to automatic payment | Electronic-check payers | 45.3 % vs ~16 % churn | share on auto-pay, churn of switchers |
# | 4 | Review fiber pricing and service quality | All fiber customers | 41.9 % churn despite being the premium product | NPS / complaints / churn by region |
# | 5 | Early-tenure onboarding calls and a senior-customer support line | New and senior customers | first 6 months and seniors churn most | 90-day churn |
#
# **Scenario:** if action 1 moves just 20 % of the 1,994 target customers onto 1-year contracts, about **160 customers and $9.3k MRR (~$112k a year)** would be retained (assumes they then churn like current 1-year customers).
#
# **Limitations:** one snapshot quarter of a sample dataset, no cost data for offers, no reasons-for-leaving field; associations are not proof of cause, so actions should be A/B tested.

# %%
Path("results.json").write_text(json.dumps(results, indent=2, default=str))
print(json.dumps(results, indent=2, default=str))
