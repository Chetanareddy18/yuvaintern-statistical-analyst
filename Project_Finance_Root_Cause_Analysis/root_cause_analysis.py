# %% [markdown]
# # Finance Root-Cause Analysis – Why did Collection Efficiency fall?
# **Firm:** Northbank Wealth Partners, Guwahati (fictional) · **Analyst:** Palla Chetana Reddy
#
# **Data note.** YuvaIntern's brief describes a fictional firm and does not supply data, so the dataset was simulated with
# `generate_data.py` to match the brief: ~966,000 rows of loans, repayments, stock prices, company financial statements and
# customer KYC, with missing quarterly results, amounts in lakhs and rupees mixed, and duplicate KYC rows.
# This notebook uses only those raw tables.
#
# The problem statement and six hypotheses were written **before** the data was explored: see `hypothesis_log.md`, Part A
# (committed to git before the data and this notebook).
#
# **Headline metric – Collection Efficiency (CE), as defined in the firm's MIS:**
# CE = Σ amount collected and *posted* within 5 days of the due date ÷ Σ amount due, for EMIs due in the period.
# **Baseline:** FY26 (Apr 2025 – Mar 2026). **Decline period:** Q1 + Q2 FY27 (Apr – Sep 2026).

# %%
import json
from pathlib import Path

import matplotlib
import matplotlib.dates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import statsmodels.formula.api as smf
from scipy import stats

SEED = 42
FIG = Path("figures"); FIG.mkdir(exist_ok=True)
D = Path("data")
sns.set_theme(style="whitegrid")
pd.set_option("display.width", 160); pd.set_option("display.max_columns", 30)
results = {}
BASE = ("2025-04-01", "2026-03-31"); DECL = ("2026-04-01", "2026-09-30")
ON_TIME_DAYS = 5
STRESS = 0.20          # pledged share > 20% below its 6-month high = "stressed" (chosen from the dose-response table in H1)

# %% [markdown]
# ## 1. Load the raw sources

# %%
kyc = pd.read_csv(D / "customer_kyc.csv.gz", parse_dates=["kyc_updated_on"])
loans = pd.read_csv(D / "loans.csv.gz", parse_dates=["disbursal_date"], dtype={"pledged_company_id": "string"})
rep = pd.read_csv(D / "repayments.csv.gz", parse_dates=["due_date", "value_date", "posted_date"])
px = pd.read_csv(D / "stock_prices.csv.gz", parse_dates=["trade_date"])
fin = pd.read_csv(D / "company_financials.csv.gz", parse_dates=["quarter_end"])
comp = pd.read_csv(D / "companies.csv")
sizes = {n: len(t) for n, t in [("customer_kyc", kyc), ("loans", loans), ("repayments", rep), ("stock_prices", px), ("company_financials", fin), ("companies", comp)]}
print(sizes, "| total rows:", f"{sum(sizes.values()):,}")
results["row_counts"] = sizes; results["total_rows"] = sum(sizes.values())

# %% [markdown]
# ## 2. Data quality and cleaning
# ### 2.1 Duplicate KYC rows

# %%
dup_ids = kyc["customer_id"].duplicated(keep=False)
print("KYC rows:", len(kyc), "| unique customers:", kyc["customer_id"].nunique(), "| customers with >1 row:", kyc.loc[dup_ids, "customer_id"].nunique())
print(kyc[dup_ids].sort_values("customer_id").head(6))
naive = loans.merge(kyc, on="customer_id")
print(f"naive join: {len(loans):,} loans become {len(naive):,} rows (+{len(naive) - len(loans):,} phantom loans)")
results["kyc"] = {"rows": len(kyc), "customers": int(kyc["customer_id"].nunique()), "dup_customers": int(kyc.loc[dup_ids, "customer_id"].nunique()),
                  "naive_join_extra_rows": int(len(naive) - len(loans))}
# keep the most recent KYC record; normalise the branch text ('SILCHAR ' -> 'Silchar')
canon = {b.upper(): b for b in loans["branch"].unique()}
kyc["home_branch"] = kyc["home_branch"].str.strip().str.upper().map(canon)
cust = kyc.sort_values("kyc_updated_on").drop_duplicates("customer_id", keep="last")
print("after de-duplication:", len(cust), "customers; unmapped branches:", cust["home_branch"].isna().sum())

# %% [markdown]
# ### 2.2 Amounts in lakhs and rupees mixed

# %%
print("loan amount units:", loans["amount_unit"].value_counts().to_dict())
LAKH = {"lakhs", "lakh", "l"}
loans["principal_inr"] = np.where(loans["amount_unit"].str.lower().isin(LAKH), loans["sanctioned_amount"] * 1e5, loans["sanctioned_amount"])

print("repayment units:", rep["amt_unit"].value_counts(dropna=False).to_dict())
unit = rep["amt_unit"].str.lower()
# rule for blank units: an EMI of < Rs 100 is impossible (smallest real EMI in the book is several thousand), so < 100 means lakhs.
# Validate the rule on rows whose unit IS known:
known = unit.notna()
rule = rep["amount_due"] < 100
acc = ((rule & unit.isin(LAKH)) | (~rule & (unit == "inr")))[known].mean()
print(f"rule '< 100 means lakhs' is correct on {acc:.4%} of rows with a known unit")
is_lakh = unit.isin(LAKH) | (unit.isna() & rule)
for c in ["amount_due", "amount_paid"]:
    rep[c + "_inr"] = np.where(is_lakh, rep[c] * 1e5, rep[c])
results["units"] = {"repay_lakh_rows": int(unit.isin(LAKH).sum()), "repay_blank_unit": int(unit.isna().sum()), "rule_accuracy": round(float(acc), 6),
                    "loan_lakh_rows": int(loans["amount_unit"].str.lower().isin(LAKH).sum())}

print("financials units:", fin["unit"].value_counts().to_dict())
for c in ["revenue", "net_profit", "total_debt"]:
    fin[c + "_cr"] = np.where(fin["unit"] == "Rs lakh", fin[c] / 100, fin[c])

# %% [markdown]
# ### 2.3 Missing quarterly results

# %%
all_q = sorted(fin["fiscal_quarter"].unique())
grid = pd.MultiIndex.from_product([comp["company_id"], all_q], names=["company_id", "fiscal_quarter"])
have = fin.set_index(["company_id", "fiscal_quarter"]).index
missing = grid.difference(have).to_frame(index=False)
print("missing company-quarters:", len(missing)); print(missing["fiscal_quarter"].value_counts().sort_index())
recent_missing = missing[missing["fiscal_quarter"].isin(["FY26Q4", "FY27Q1"])].groupby("company_id").size()
missed_filers = recent_missing[recent_missing >= 1].index
comp["missed_recent_filing"] = comp["company_id"].isin(missed_filers)
print("companies that missed a FY26Q4 / FY27Q1 result:", comp["missed_recent_filing"].sum())
results["missing_fin_quarters"] = len(missing); results["missed_filers"] = int(comp["missed_recent_filing"].sum())
# profit trend for companies that did report: net margin FY25 avg vs FY26 Q3
fin["net_margin"] = fin["net_profit_cr"] / fin["revenue_cr"]

# %% [markdown]
# ### 2.4 Join everything into one EMI-level table

# %%
loans["pledged_company_id"] = loans["pledged_company_id"].astype("object")
df = (rep.merge(loans[["loan_id", "customer_id", "product", "channel", "branch", "disbursal_date", "interest_type", "pledged_company_id",
                       "bureau_score_at_sanction", "principal_inr"]], on="loan_id", how="left", validate="many_to_one")
         .merge(cust[["customer_id", "segment", "age"]], on="customer_id", how="left", validate="many_to_one"))
assert len(df) == len(rep) and df["product"].notna().all() and df["segment"].notna().all()
# pledged-stock drawdown at the due date: 1 - price / highest close of the previous 120 trading days (~6 months)
wide = px.pivot(index="trade_date", columns="company_id", values="close_price").sort_index()
dd = 1 - wide / wide.rolling(120, min_periods=20).max()
las = df["product"] == "Loan Against Shares"
pos = wide.index.searchsorted(df.loc[las, "due_date"]) - 1
df["drawdown"] = np.nan
df.loc[las, "drawdown"] = dd.to_numpy()[pos, wide.columns.get_indexer(df.loc[las, "pledged_company_id"])]
df = df.merge(comp[["company_id", "cap_bucket", "sector", "missed_recent_filing"]].rename(columns={"company_id": "pledged_company_id"}), on="pledged_company_id", how="left")

df["on_time_mis"] = (df["posted_date"] <= df["due_date"] + pd.Timedelta(days=ON_TIME_DAYS)).astype(int)
df["on_time_val"] = (df["value_date"] <= df["due_date"] + pd.Timedelta(days=ON_TIME_DAYS)).astype(int)
df["paid_mis"] = df["amount_paid_inr"] * df["on_time_mis"]
df["paid_val"] = df["amount_paid_inr"] * df["on_time_val"]
df["period"] = np.select([df["due_date"].between(*BASE), df["due_date"].between(*DECL)], ["baseline", "decline"], "other")
df["fq"] = "FY" + (df["due_date"].dt.to_period("Q-MAR").dt.qyear % 100).astype(str) + "Q" + df["due_date"].dt.to_period("Q-MAR").dt.quarter.astype(str)
df["month"] = df["due_date"].dt.to_period("M")
df["is_insta"] = (df["product"] == "Insta Personal Loan").astype(int)
print(df.shape); print(df["period"].value_counts())

def ce(g, kind="mis"):
    """Amount-weighted collection efficiency in percent."""
    return g[f"paid_{kind}"].sum() / g["amount_due_inr"].sum() * 100

# %% [markdown]
# ## 3. The headline decline

# %%
q = df.groupby("fq").apply(lambda g: pd.Series({"CE_MIS_%": ce(g), "CE_value_date_%": ce(g, "val"), "EMIs": len(g),
                                                "amount_due_cr": g["amount_due_inr"].sum() / 1e7}), include_groups=False).round(2)
print(q)
b, d = df[df.period == "baseline"], df[df.period == "decline"]
headline = {"baseline_ce": round(ce(b), 2), "decline_ce": round(ce(d), 2), "drop_pp": round(ce(d) - ce(b), 2),
            "q1_fy27": float(q.loc["FY27Q1", "CE_MIS_%"]), "q2_fy27": float(q.loc["FY27Q2", "CE_MIS_%"])}
headline["uncollected_cr"] = round((ce(b) - ce(d)) / 100 * d["amount_due_inr"].sum() / 1e7, 1)
print(headline); results["headline"] = headline; results["ce_by_quarter"] = q.to_dict(orient="index")

m = df.groupby("month").apply(lambda g: pd.Series({"MIS": ce(g), "value date": ce(g, "val")}), include_groups=False)
fig, ax = plt.subplots(figsize=(11, 4))
ax.plot(m.index.to_timestamp(), m["MIS"], marker="o", label="CE as reported (posting date)")
ax.plot(m.index.to_timestamp(), m["value date"], marker="s", ls="--", label="CE on customer payment date")
ax.axvspan(pd.Timestamp("2026-04-01"), pd.Timestamp("2026-09-30"), color="red", alpha=.07, label="decline period")
ax.axhline(ce(b), color="grey", lw=1, ls=":"); ax.set_ylabel("collection efficiency %"); ax.set_title("Monthly collection efficiency")
ax.legend(); plt.tight_layout(); plt.savefig(FIG / "headline_monthly.png", dpi=150); plt.show()

# %% [markdown]
# ## 4. Where is the decline concentrated?
# For each dimension, the change in CE is split into a **rate effect** (the group itself collects worse) and a **mix effect**
# (the group's share of money due grew or shrank):
# rate_i = w_D,i · (CE_D,i − CE_B,i) and mix_i = (w_D,i − w_B,i) · (CE_B,i − CE_B). The two sum exactly to the total change.
# (w = share of money due, B = baseline, D = decline period.)

# %%
def breakdown(col):
    out = []
    for name, g in df[df.period != "other"].groupby(col, observed=True):
        gb, gd = g[g.period == "baseline"], g[g.period == "decline"]
        wb, wd = gb["amount_due_inr"].sum() / b["amount_due_inr"].sum(), gd["amount_due_inr"].sum() / d["amount_due_inr"].sum()
        ceb, ced = (ce(gb) if len(gb) else ce(gd)), ce(gd)
        rate_e, mix_e = wd * (ced - ceb) / 100 * 100, (wd - wb) * (ceb - ce(b))
        out.append({col: name, "share_base_%": wb * 100, "share_decl_%": wd * 100, "CE_base": ceb, "CE_decl": ced,
                    "rate_pp": rate_e, "mix_pp": mix_e, "contribution_pp": rate_e + mix_e})
    t = pd.DataFrame(out).set_index(col)
    t["share_of_drop_%"] = t["contribution_pp"] / headline["drop_pp"] * 100
    assert abs(t["contribution_pp"].sum() - headline["drop_pp"]) < 0.02, t["contribution_pp"].sum()
    return t.round(2).sort_values("contribution_pp")

concentration = {}
for col in ["product", "branch", "segment", "channel"]:
    t = breakdown(col); concentration[col] = t
    print(f"\n=== {col}"); print(t)
results["concentration"] = {c: t[["share_base_%", "share_decl_%", "CE_base", "CE_decl", "rate_pp", "mix_pp", "contribution_pp", "share_of_drop_%"]].to_dict(orient="index") for c, t in concentration.items()}

# %%
fig, axes = plt.subplots(1, 3, figsize=(16, 4.6))
for ax, col in zip(axes, ["product", "branch", "segment"]):
    t = concentration[col]["contribution_pp"].sort_values()
    ax.barh(t.index, t.values, color=["#C44E52" if v < 0 else "#55A868" for v in t.values]); ax.axvline(0, color="k", lw=.8)
    ax.set_title(f"Contribution to CE change by {col} (pp)")
plt.tight_layout(); plt.savefig(FIG / "concentration.png", dpi=150); plt.show()

pm = df.pivot_table(index="month", columns="product", values=["paid_val", "amount_due_inr"], aggfunc="sum")
pm = (pm["paid_val"] / pm["amount_due_inr"] * 100)
fig, ax = plt.subplots(figsize=(11, 4))
for c in pm.columns: ax.plot(pm.index.to_timestamp(), pm[c], marker=".", label=c)
ax.set_title("CE by product (customer payment date)"); ax.set_ylabel("%"); ax.legend(fontsize=8); plt.tight_layout()
plt.savefig(FIG / "ce_by_product.png", dpi=150); plt.show()

# %% [markdown]
# ## 5. Testing the hypotheses
# EMI-level tests use the binary outcome *paid on time*; the headline metric is amount-weighted, so effect sizes are
# translated back into percentage points of CE in the driver tree (Section 6).

# %% [markdown]
# ### H1 – Falling pledged-share prices push LAS borrowers into missed EMIs

# %%
L = df[las & (df.period != "other")].copy()
L["dd_band"] = pd.cut(L["drawdown"], [-0.01, 0.10, 0.15, 0.20, 0.30, 1], labels=["<10%", "10-15%", "15-20%", "20-30%", ">30%"])
h1_dose = L.groupby("dd_band", observed=True).agg(EMIs=("on_time_val", "size"), on_time_pct=("on_time_val", "mean"))
h1_dose["on_time_pct"] *= 100; print(h1_dose.round(2))
L["stressed"] = (L["drawdown"] > STRESS).astype(int)
stressed_share = L.groupby("period").apply(lambda g: g.loc[g.stressed == 1, "amount_due_inr"].sum() / g["amount_due_inr"].sum() * 100, include_groups=False)
print("share of LAS money due on stressed pledges (%):", stressed_share.round(1).to_dict())
tab = pd.crosstab(L["stressed"], L["on_time_val"]); chi2, p_h1, *_ = stats.chi2_contingency(tab)
h1_model = smf.logit("on_time_val ~ drawdown + C(segment) + bureau_score_at_sanction + C(cap_bucket)", data=L.sample(150_000, random_state=SEED) if len(L) > 150_000 else L).fit(disp=0)
print(h1_model.summary().tables[1])
# placebo: did the drawdown effect already exist in the baseline year? (mechanism, not a new behaviour)
h1_base = smf.logit("on_time_val ~ drawdown", data=L[L.period == "baseline"]).fit(disp=0)
# link to company fundamentals: did companies that missed filings fall more?
peak = wide.loc["2026-08-14"] / wide.loc["2026-04-14"] - 1
fall = comp.assign(change_apr_aug=comp["company_id"].map(peak))
t_f, p_f = stats.ttest_ind(fall.loc[fall.missed_recent_filing, "change_apr_aug"], fall.loc[~fall.missed_recent_filing & (fall.cap_bucket != "Large"), "change_apr_aug"], equal_var=False)
print(fall.groupby(["cap_bucket", "missed_recent_filing"])["change_apr_aug"].mean().round(3))
results["H1"] = {"dose": h1_dose.round(2).to_dict(orient="index"), "stressed_share_pct": stressed_share.round(1).to_dict(),
                 "chi2": round(chi2, 1), "p": float(f"{p_h1:.2e}"), "coef_drawdown": round(h1_model.params["drawdown"], 3),
                 "p_drawdown": float(f"{h1_model.pvalues['drawdown']:.2e}"), "coef_drawdown_baseline": round(h1_base.params["drawdown"], 3),
                 "missed_filer_fall": round(fall.loc[fall.missed_recent_filing, "change_apr_aug"].mean(), 3),
                 "other_midsmall_fall": round(fall.loc[~fall.missed_recent_filing & (fall.cap_bucket != "Large"), "change_apr_aug"].mean(), 3),
                 "large_fall": round(fall.loc[fall.cap_bucket == "Large", "change_apr_aug"].mean(), 3), "p_filers": float(f"{p_f:.2e}"),
                 "las_ce_base": round(ce(L[L.period == "baseline"], "val"), 2), "las_ce_decl": round(ce(L[L.period == "decline"], "val"), 2)}
fig, axes = plt.subplots(1, 2, figsize=(13, 4.3))
axes[0].bar(h1_dose.index.astype(str), h1_dose["on_time_pct"], color="#4C72B0"); axes[0].set_ylim(60, 100)
axes[0].set_title("LAS on-time rate by pledged-share drawdown"); axes[0].set_xlabel("drawdown from 6-month high"); axes[0].set_ylabel("% EMIs on time")
norm = wide.loc["2026-01-01":] / wide.loc["2026-01-01":].iloc[0]
sector_px = norm.T.groupby(comp.set_index("company_id")["cap_bucket"]).mean().T
for c in sector_px.columns: axes[1].plot(sector_px.index, sector_px[c], label=f"{c} caps")
axes[1].set_title("Average pledged-company share price (1 Jan 2026 = 1)"); axes[1].legend()
axes[1].xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b %y")); axes[1].tick_params(axis="x", rotation=30)
plt.tight_layout(); plt.savefig(FIG / "h1_las.png", dpi=150); plt.show()

# %% [markdown]
# ### H2 – The new Insta Personal Loan brought in weak borrowers

# %%
PL = df[df["product"].isin(["Personal Loan", "Insta Personal Loan"]) & (df.period == "decline")]
h2_seg = PL.pivot_table(index="segment", columns="product", values="on_time_val", aggfunc="mean").mul(100).round(1)
print(h2_seg)
tab = pd.crosstab(PL["product"], PL["on_time_val"]); chi2_2, p_h2, *_ = stats.chi2_contingency(tab)
h2_model = smf.logit("on_time_val ~ is_insta + C(segment) + bureau_score_at_sanction + C(branch)", data=PL).fit(disp=0)
print(h2_model.summary().tables[1].data[:3])
ins = df[df.is_insta == 1]
emi1 = ins.groupby(ins["emi_no"].clip(upper=4))["on_time_val"].mean().mul(100).round(1)
emi1_other = df[(df["product"] == "Personal Loan") & (df.period == "decline")].groupby(df["emi_no"].clip(upper=4))["on_time_val"].mean().mul(100).round(1)
print("Insta on-time by EMI number:", emi1.to_dict(), "| Personal Loan:", emi1_other.to_dict())
score_band = pd.cut(PL["bureau_score_at_sanction"], [300, 650, 700, 750, 900])
h2_score = PL.pivot_table(index=score_band, columns="product", values="on_time_val", aggfunc="mean", observed=True).mul(100).round(1)
print(h2_score)
print("bureau score at sanction (median):", PL.groupby("product")["bureau_score_at_sanction"].median().to_dict())
results["H2"] = {"by_segment": h2_seg.to_dict(), "chi2": round(chi2_2, 1), "p": float(f"{p_h2:.2e}"),
                 "odds_ratio_insta": round(float(np.exp(h2_model.params["is_insta"])), 3), "p_insta": float(f"{h2_model.pvalues['is_insta']:.2e}"),
                 "insta_by_emi_no": emi1.to_dict(), "pl_by_emi_no": emi1_other.to_dict(),
                 "median_score": PL.groupby("product")["bureau_score_at_sanction"].median().to_dict(),
                 "insta_ce_decl": round(ce(df[(df.is_insta == 1) & (df.period == "decline")], "val"), 2),
                 "insta_share_decl_pct": round(df.loc[(df.is_insta == 1) & (df.period == "decline"), "amount_due_inr"].sum() / d["amount_due_inr"].sum() * 100, 1),
                 "insta_dsa_share_pct": round((loans.loc[loans["product"] == "Insta Personal Loan", "channel"] == "DSA").mean() * 100, 1),
                 "by_score": {str(k): v for k, v in h2_score.to_dict(orient="index").items()}}

# %% [markdown]
# ### H3 – The Silchar branch collections team is underperforming

# %%
df["silchar"] = (df["branch"] == "Silchar").astype(int)
mb = df[df.period != "other"].groupby(["month", "silchar"]).apply(lambda g: ce(g, "val"), include_groups=False).unstack()
gap = (mb[1] - mb[0])
t3, p3 = stats.ttest_ind(gap[gap.index >= pd.Period("2026-04", "M")], gap[gap.index < pd.Period("2026-04", "M")], equal_var=False)
print(f"Silchar minus other branches, monthly CE gap: baseline {gap[gap.index < pd.Period('2026-04','M')].mean():.2f} pp, decline {gap[gap.index >= pd.Period('2026-04','M')].mean():.2f} pp, t-test p = {p3:.3g}")
insta_mix = df[df.period == "decline"].groupby("silchar").apply(lambda g: g.loc[g.is_insta == 1, "amount_due_inr"].sum() / g["amount_due_inr"].sum() * 100, include_groups=False)
within = df[df.period == "decline"].groupby(["product", "silchar"])["on_time_val"].mean().unstack().mul(100).round(2)
print("Insta share of money due:", insta_mix.round(1).to_dict()); print(within)
h3_model = smf.logit("on_time_val ~ silchar + C(product) + C(segment) + bureau_score_at_sanction", data=df[df.period == "decline"].sample(200_000, random_state=SEED)).fit(disp=0)
h3_raw = smf.logit("on_time_val ~ silchar", data=df[df.period == "decline"].sample(200_000, random_state=SEED)).fit(disp=0)
print("Silchar coefficient raw:", round(h3_raw.params["silchar"], 3), "p", f"{h3_raw.pvalues['silchar']:.2e}", "| with product controls:", round(h3_model.params["silchar"], 3), "p", round(h3_model.pvalues["silchar"], 3))
sil_ex = df[(df.period != "other") & (df.is_insta == 0)].groupby(["period", "silchar"]).apply(lambda g: ce(g, "val"), include_groups=False).unstack().round(2)
print("CE excluding Insta:\n", sil_ex)
results["H3"] = {"gap_base": round(gap[gap.index < pd.Period("2026-04", "M")].mean(), 2), "gap_decl": round(gap[gap.index >= pd.Period("2026-04", "M")].mean(), 2),
                 "p_ttest": round(float(p3), 4), "insta_share_silchar": round(insta_mix[1], 1), "insta_share_others": round(insta_mix[0], 1),
                 "coef_raw": round(h3_raw.params["silchar"], 3), "p_raw": float(f"{h3_raw.pvalues['silchar']:.2e}"),
                 "coef_controlled": round(h3_model.params["silchar"], 3), "p_controlled": round(float(h3_model.pvalues["silchar"]), 3),
                 "ce_ex_insta": {f"{k[0]}_{'silchar' if k[1] else 'others'}": v for k, v in sil_ex.stack().to_dict().items()}}

# %% [markdown]
# ### H4 – A quarter-end posting backlog, not customer behaviour

# %%
paid = df[df["value_date"].notna()].copy()
paid["post_lag"] = (paid["posted_date"] - paid["value_date"]).dt.days
qe = paid["value_date"].dt.to_period("Q").dt.end_time.dt.normalize()
paid["qe_week"] = ((qe - paid["value_date"]).dt.days.between(0, 6)).astype(int)
paid["qe_label"] = paid["value_date"].dt.to_period("Q").astype(str)
lag_tab = paid[paid.qe_week == 1].groupby("qe_label")["post_lag"].mean().round(2)
print("mean posting lag in the last week of each quarter (days):", lag_tab.to_dict())
print("mean posting lag in other weeks:", round(paid.loc[paid.qe_week == 0, "post_lag"].mean(), 2))
t4, p4 = stats.ttest_ind(paid.loc[paid.qe_week == 1, "post_lag"], paid.loc[paid.qe_week == 0, "post_lag"], equal_var=False)
sep = paid[(paid.qe_week == 1) & (paid.qe_label == "2026Q3")]["post_lag"]; prev = paid[(paid.qe_week == 1) & (paid.qe_label != "2026Q3")]["post_lag"]
t4b, p4b = stats.ttest_ind(sep, prev, equal_var=False)
gap_q = q["CE_value_date_%"] - q["CE_MIS_%"]
print("value-date CE minus reported CE by quarter (pp):", gap_q.round(2).to_dict())
results["H4"] = {"lag_qe_by_quarter": lag_tab.to_dict(), "lag_other_weeks": round(paid.loc[paid.qe_week == 0, "post_lag"].mean(), 2),
                 "p_qe_vs_other": float(f"{p4:.2e}"), "p_sep_vs_prev_qe": float(f"{p4b:.2e}"), "gap_by_quarter": gap_q.round(2).to_dict()}

# %% [markdown]
# ### H5 – The April 2026 floating-rate reset pushed borrowers into delay
# Difference-in-differences: floating vs fixed loans, before vs after April 2026, for products that have both rate types.
# Insta loans (all fixed) and stressed LAS pledges are excluded so they cannot contaminate the comparison.

# %%
H5 = df[df["product"].isin(["Personal Loan", "Business Loan", "Loan Against Shares"]) & (df.period != "other") & ~(df["drawdown"] > STRESS)].copy()
H5["floating"] = (H5["interest_type"] == "Floating").astype(int); H5["after"] = (H5.period == "decline").astype(int)
h5_model = smf.logit("on_time_val ~ floating * after + C(product) + C(segment)", data=H5.sample(250_000, random_state=SEED)).fit(disp=0)
h5_cells = H5.groupby(["after", "floating"])["on_time_val"].mean().unstack().mul(100).round(2)
print(h5_cells); print("interaction:", round(h5_model.params["floating:after"], 4), "p =", round(h5_model.pvalues["floating:after"], 3))
emi_up = (df[(df.interest_type == "Floating")].groupby(df["due_date"] >= "2026-04-01")["amount_due_inr"].mean())
results["H5"] = {"cells": {f"{'after' if a else 'before'}_{'floating' if f else 'fixed'}": v for (a, f), v in h5_cells.stack().to_dict().items()},
                 "did_pp": round((h5_cells.loc[1, 1] - h5_cells.loc[0, 1]) - (h5_cells.loc[1, 0] - h5_cells.loc[0, 0]), 2),
                 "coef": round(h5_model.params["floating:after"], 4), "p": round(float(h5_model.pvalues["floating:after"]), 3)}

# %% [markdown]
# ### H6 – A data artefact (lakhs/rupees mixing, duplicate KYC)

# %%
raw = rep.merge(loans[["loan_id", "customer_id"]], on="loan_id").merge(kyc[["customer_id"]], on="customer_id")   # naive: no de-dup, no unit fix
raw["on"] = raw["posted_date"] <= raw["due_date"] + pd.Timedelta(days=ON_TIME_DAYS)
raw["fq"] = "FY" + (raw["due_date"].dt.to_period("Q-MAR").dt.qyear % 100).astype(str) + "Q" + raw["due_date"].dt.to_period("Q-MAR").dt.quarter.astype(str)
raw_q = raw.groupby("fq").apply(lambda g: (g["amount_paid"] * g["on"]).sum() / g["amount_due"].sum() * 100, include_groups=False)
cmp6 = pd.DataFrame({"raw_naive": raw_q, "cleaned": q["CE_MIS_%"]}).round(2); cmp6["difference"] = cmp6["raw_naive"] - cmp6["cleaned"]
lakh_share = df.groupby("fq").apply(lambda g: is_lakh[g.index].mean() * 100, include_groups=False).round(1)
print(cmp6); print("share of repayment rows recorded in lakhs:", lakh_share.to_dict())
print("raw-vs-clean drop:", round(raw_q[["FY27Q1", "FY27Q2"]].mean() - raw_q[["FY26Q1", "FY26Q2", "FY26Q3", "FY26Q4"]].mean(), 2), "pp (simple average of quarters)")
results["H6"] = {"comparison": cmp6.to_dict(orient="index"), "lakh_share_by_q": lakh_share.to_dict(),
                 "raw_rows": len(raw), "phantom_rows": len(raw) - len(rep)}

# %% [markdown]
# ## 6. Driver tree – how much of the decline does each factor explain?
# Sequential counterfactuals, each removing one driver from the decline period:
# 1. **Posting backlog (one-off):** reported CE vs CE on the customer's payment date.
# 2. **Insta Personal Loan (structural):** CE with and without Insta loans.
# 3. **LAS pledged-share stress (structural):** stressed LAS EMIs (drawdown > 20 %) are given the on-time rate of unstressed LAS EMIs in the same period.
# 4. **Residual:** whatever is left.

# %%
def period_ce(frame, kind):
    return ce(frame[frame.period == "decline"], kind) - ce(frame[frame.period == "baseline"], kind)

total = period_ce(df, "mis")
behaviour = period_ce(df, "val"); timing = total - behaviour
ex = df[df.is_insta == 0]; behaviour_ex = period_ce(ex, "val"); insta_c = behaviour - behaviour_ex

def las_cf(frame):
    f = frame.copy()
    for per in ["baseline", "decline"]:
        lp = f[(f.period == per) & (f["product"] == "Loan Against Shares")]
        calm = lp[~(lp["drawdown"] > STRESS)]
        rate = calm["paid_val"].sum() / calm["amount_due_inr"].sum()
        idx = lp.index[lp["drawdown"] > STRESS]
        f.loc[idx, "paid_val"] = f.loc[idx, "amount_due_inr"] * rate
    return f
las_c = behaviour_ex - period_ce(las_cf(ex), "val")
residual = total - timing - insta_c - las_c
# second-level splits
ins_d = df[(df.is_insta == 1) & (df.period == "decline")]
early_share = ((ins_d["amount_due_inr"] - ins_d["paid_val"])[ins_d.emi_no <= 2].sum() / (ins_d["amount_due_inr"] - ins_d["paid_val"]).sum())
L_d = ex[(ex["product"] == "Loan Against Shares") & (ex.period == "decline") & (ex["drawdown"] > STRESS)]
calm_rate = ex[(ex["product"] == "Loan Against Shares") & (ex.period == "decline") & ~(ex["drawdown"] > STRESS)].pipe(lambda g: g["paid_val"].sum() / g["amount_due_inr"].sum())
gap_amt = (L_d["amount_due_inr"] * calm_rate - L_d["paid_val"])
deep_share = gap_amt[L_d["drawdown"] > 0.30].sum() / gap_amt.sum()
filer_share = gap_amt[L_d["missed_recent_filing"] == True].sum() / gap_amt.sum()
qe_sep_share = None
tree = {"total_pp": round(total, 2), "timing_pp": round(timing, 2), "insta_pp": round(insta_c, 2), "las_pp": round(las_c, 2),
        "residual_pp": round(residual, 2), "explained_pct": round((timing + insta_c + las_c) / total * 100, 1),
        "insta_early_emi_share": round(early_share, 3), "las_deep_share": round(deep_share, 3), "las_missed_filer_share": round(filer_share, 3)}
for k in ["timing", "insta", "las", "residual"]:
    tree[f"{k}_pct"] = round(tree[f"{k}_pp"] / total * 100, 1)
print(json.dumps(tree, indent=2)); results["driver_tree"] = tree

# robustness: reverse the order of the two structural drivers
las_first = period_ce(las_cf(df), "val"); las_alt = behaviour - las_first
insta_alt = las_first - period_ce(las_cf(ex), "val")
results["driver_tree_alt_order"] = {"las_pp": round(las_alt, 2), "insta_pp": round(insta_alt, 2)}
print("alternative order – LAS first:", round(las_alt, 2), "Insta second:", round(insta_alt, 2))

# %%
def box(ax, x, y, w, h, title, value, color):
    ax.add_patch(plt.Rectangle((x, y), w, h, facecolor=color, edgecolor="#333", lw=1.2, zorder=2))
    ax.text(x + w / 2, y + h * 0.64, title, ha="center", va="center", fontsize=9.5, weight="bold", zorder=3, wrap=True)
    ax.text(x + w / 2, y + h * 0.28, value, ha="center", va="center", fontsize=9, zorder=3)
def link(ax, x1, y1, x2, y2): ax.plot([x1, x1, x2, x2], [y1, (y1 + y2) / 2, (y1 + y2) / 2, y2], color="#555", lw=1, zorder=1)
fig, ax = plt.subplots(figsize=(15, 8.2)); ax.set_xlim(0, 15); ax.set_ylim(0, 8.4); ax.axis("off")
pp = lambda v, s: f"{v:+.2f} pp  ({s:.0f}% of drop)"
box(ax, 5.6, 7.0, 3.8, 1.1, "Collection efficiency fell", f"{headline['baseline_ce']:.2f}% → {headline['decline_ce']:.2f}%  ({total:+.2f} pp)", "#F4CCCC")
box(ax, 0.6, 4.9, 3.6, 1.1, "One-off: quarter-end posting backlog", pp(timing, tree["timing_pct"]), "#FFF2CC")
box(ax, 5.0, 4.9, 5.0, 1.1, "Structural: customers paid later", pp(behaviour, behaviour / total * 100), "#D9EAD3")
box(ax, 11.0, 4.9, 3.4, 1.1, "Residual / unexplained", pp(residual, tree["residual_pct"]), "#EEEEEE")
box(ax, 3.4, 2.7, 3.8, 1.1, "Insta Personal Loan (Feb-26, DSA)", pp(insta_c, tree["insta_pct"]), "#D9EAD3")
box(ax, 7.8, 2.7, 3.8, 1.1, "LAS: pledged shares fell >20%", pp(las_c, tree["las_pct"]), "#D9EAD3")
box(ax, 2.4, 0.5, 2.8, 1.1, "First 2 EMIs missed", f"{early_share:.0%} of Insta shortfall", "#FFFFFF")
box(ax, 5.4, 0.5, 2.8, 1.1, "Later EMIs", f"{1 - early_share:.0%} of Insta shortfall", "#FFFFFF")
box(ax, 8.4, 0.5, 2.0, 1.1, "Drawdown >30%", f"{deep_share:.0%} of LAS gap", "#FFFFFF")
box(ax, 10.6, 0.5, 2.8, 1.1, "Pledges in companies\nthat missed filings", f"{filer_share:.0%} of LAS gap", "#FFFFFF")
for (x2, y2) in [(2.4, 6.0), (7.5, 6.0), (12.7, 6.0)]: link(ax, 7.5, 7.0, x2, y2)
for (x2, y2) in [(5.3, 3.8), (9.7, 3.8)]: link(ax, 7.5, 4.9, x2, y2)
for (x2, y2) in [(3.8, 1.6), (6.8, 1.6)]: link(ax, 5.3, 2.7, x2, y2)
for (x2, y2) in [(9.4, 1.6), (12.0, 1.6)]: link(ax, 9.7, 2.7, x2, y2)
ax.text(7.5, 8.3, f"Driver tree – explains {tree['explained_pct']:.0f}% of the decline (baseline FY26 vs Q1–Q2 FY27)", ha="center", fontsize=13, weight="bold")
plt.savefig(FIG / "driver_tree.png", dpi=170, bbox_inches="tight"); plt.show()

# %% [markdown]
# ## 7. One-off events vs structural trends

# %%
wk = df[df.period != "other"].copy(); wk["week"] = wk["due_date"].dt.to_period("W-SUN").dt.start_time
w = wk.groupby("week").apply(lambda g: pd.Series({"MIS": ce(g), "VAL": ce(g, "val"), "VAL_ex_insta": ce(g[g.is_insta == 0], "val")}), include_groups=False)
w["timing_gap"] = w["VAL"] - w["MIS"]
fig, axes = plt.subplots(2, 1, figsize=(12, 7), sharex=True)
axes[0].plot(w.index, w["MIS"], label="reported CE"); axes[0].plot(w.index, w["VAL"], label="CE on payment date"); axes[0].plot(w.index, w["VAL_ex_insta"], label="payment date, excl. Insta")
axes[0].legend(); axes[0].set_title("Weekly CE: the structural decline (payment-date lines) vs the reported line"); axes[0].set_ylabel("%")
axes[1].bar(w.index, w["timing_gap"], width=5, color="#DD8452"); axes[1].set_title("Gap caused by posting delays (pp) – spikes = quarter-end weeks")
for qd in ["2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]:
    for a in axes: a.axvline(pd.Timestamp(qd), color="grey", ls=":", lw=.8)
plt.tight_layout(); plt.savefig(FIG / "oneoff_vs_structural.png", dpi=150); plt.show()
# structural trend test: slope of monthly payment-date CE within the decline period
mm = m.loc[pd.Period("2026-04", "M"):, "value date"]
slope = stats.linregress(np.arange(len(mm)), mm.values)
qe_weeks = w["timing_gap"].nlargest(6)
results["oneoff"] = {"qe_gap_weeks": {str(k.date()): round(v, 2) for k, v in qe_weeks.items()}, "normal_week_gap": round(w["timing_gap"].median(), 2),
                     "structural_slope_pp_per_month": round(slope.slope, 3), "slope_p": round(slope.pvalue, 4)}
print(results["oneoff"])

# %% [markdown]
# ## 8. Stretch: weekly early-warning view
# Leading indicators, computed weekly by due date:
# - **First-EMI bounce rate** – share of first EMIs (all products) not paid within 5 days. New-loan quality shows up here first.
# - **Stressed pledge share** – share of LAS money due that is pledged against a share more than 20% below its 6-month high.
# - **Posting backlog** – share of payments posted more than 2 days after the customer paid.
#
# **Rule:** alert when an indicator is above its baseline mean + 3 standard deviations (baseline = Apr 2025 – Jan 2026) for two weeks in a row.
# **Headline drop date:** the first week the 4-week rolling reported CE falls below its baseline mean − 3 SD.

# %%
allw = df.copy(); allw["week"] = allw["due_date"].dt.to_period("W-SUN").dt.start_time
first = allw[allw.emi_no == 1].groupby("week")["on_time_val"].apply(lambda s: (1 - s.mean()) * 100)
stress = allw[allw["product"] == "Loan Against Shares"].groupby("week").apply(lambda g: g.loc[g["drawdown"] > STRESS, "amount_due_inr"].sum() / g["amount_due_inr"].sum() * 100, include_groups=False)
backlog = paid.assign(week=paid["value_date"].dt.to_period("W-SUN").dt.start_time).groupby("week")["post_lag"].apply(lambda s: (s > 2).mean() * 100)
head = allw.groupby("week").apply(lambda g: ce(g), include_groups=False).rolling(4).mean()
ew = pd.DataFrame({"headline_CE_4wk": head, "first_emi_bounce_%": first, "stressed_pledge_%": stress, "posting_backlog_%": backlog}).loc["2025-04-07":"2026-09-28"]
base_mask = ew.index < "2026-02-01"
mu, sd = ew[base_mask].mean(), ew[base_mask].std()
flags = {}
for c in ["first_emi_bounce_%", "stressed_pledge_%", "posting_backlog_%"]:
    above = ew[c] > mu[c] + 3 * sd[c]
    two = above & above.shift(1, fill_value=False)
    flags[c] = two[~base_mask].idxmax() if two[~base_mask].any() else None
below = ew["headline_CE_4wk"] < mu["headline_CE_4wk"] - 3 * sd["headline_CE_4wk"]
drop_week = below[~base_mask].idxmax()
first_alert = min(v for v in flags.values() if v is not None)
lead_weeks = (drop_week - first_alert).days / 7
print("headline drop flagged:", drop_week.date(), "| indicator alerts:", {k: (v.date() if v is not None else None) for k, v in flags.items()}, "| lead:", lead_weeks, "weeks")
results["early_warning"] = {"drop_week": str(drop_week.date()), "alerts": {k: (str(v.date()) if v is not None else None) for k, v in flags.items()},
                            "first_alert": str(first_alert.date()), "lead_weeks": lead_weeks}

fig, axes = plt.subplots(4, 1, figsize=(12, 10), sharex=True)
for ax, c, col in zip(axes, ew.columns, ["#4C72B0", "#C44E52", "#8172B2", "#DD8452"]):
    ax.plot(ew.index, ew[c], color=col); ax.set_ylabel(c, fontsize=8)
    thr = mu[c] - 3 * sd[c] if c == "headline_CE_4wk" else mu[c] + 3 * sd[c]
    ax.axhline(thr, color="red", ls="--", lw=1)
    mark = drop_week if c == "headline_CE_4wk" else flags.get(c)
    if mark is not None:
        ax.axvline(mark, color="red", lw=1.5); ax.text(mark, ax.get_ylim()[1], f" {'drop' if c == 'headline_CE_4wk' else 'alert'} {mark:%d %b %y}", color="red", va="top", fontsize=9)
axes[0].set_title(f"Weekly early-warning view – first alert {first_alert:%d %b %Y}, headline drop {drop_week:%d %b %Y} ({lead_weeks:.0f} weeks earlier)")
plt.tight_layout(); plt.savefig(FIG / "early_warning.png", dpi=150); plt.show()
ew.to_csv("early_warning_weekly.csv")

# %% [markdown]
# ## 9. Is the top driver a cause, not just a correlation?

# %%
# (a) timing: the Insta gap appears with the first Insta EMIs (Mar 2026), not before
ins_m = df[df.is_insta == 1].groupby("month").apply(lambda g: ce(g, "val"), include_groups=False).round(1)
# (b) dose-response across branches: branches that sold more Insta lost more CE
br = []
for bname, g in df[df.period != "other"].groupby("branch"):
    br.append({"branch": bname, "insta_share_%": g.loc[(g.period == "decline") & (g.is_insta == 1), "amount_due_inr"].sum() / g.loc[g.period == "decline", "amount_due_inr"].sum() * 100,
               "ce_change_pp": ce(g[g.period == "decline"], "val") - ce(g[g.period == "baseline"], "val"),
               "ce_change_ex_insta_pp": ce(g[(g.period == "decline") & (g.is_insta == 0)], "val") - ce(g[(g.period == "baseline") & (g.is_insta == 0)], "val")})
br = pd.DataFrame(br).set_index("branch").round(2); print(br)
r_dose, p_dose = stats.pearsonr(br["insta_share_%"], br["ce_change_pp"])
r_placebo, p_placebo = stats.pearsonr(br["insta_share_%"], br["ce_change_ex_insta_pp"])
# (c) comparison group: same customers' other loans did not deteriorate
ntc = df[(df.segment == "New-to-Credit") & (df.is_insta == 0) & (df.period != "other")].groupby("period").apply(lambda g: ce(g, "val"), include_groups=False).round(2)
# customers holding both an Insta and another loan: their other loan's on-time rate before vs after taking Insta
both = set(df.loc[df.is_insta == 1, "customer_id"]) & set(df.loc[(df.is_insta == 0) & (df["product"] != "Loan Against Shares"), "customer_id"])
sub = df[df.customer_id.isin(both) & (df.is_insta == 0) & (df["product"] != "Loan Against Shares") & (df.period != "other")]
both_rates = sub.groupby("period")["on_time_val"].mean().mul(100).round(2)
print("Insta CE by month:", ins_m.to_dict()); print(f"dose-response r = {r_dose:.2f} (p={p_dose:.3f}); placebo r (excl. Insta) = {r_placebo:.2f} (p={p_placebo:.3f})")
print("New-to-Credit customers, non-Insta loans:", ntc.to_dict()); print("customers with both, their other loans:", both_rates.to_dict(), "n customers", len(both))
results["causation"] = {"insta_ce_by_month": {str(k): v for k, v in ins_m.items()}, "branch_table": br.to_dict(orient="index"),
                        "r_dose": round(r_dose, 2), "p_dose": round(p_dose, 4), "r_placebo": round(r_placebo, 2), "p_placebo": round(p_placebo, 3),
                        "ntc_other_loans": ntc.to_dict(), "both_customers": len(both), "both_other_loan_rates": both_rates.to_dict()}
fig, ax = plt.subplots(figsize=(6.5, 4.5))
ax.scatter(br["insta_share_%"], br["ce_change_pp"], s=70, label="all loans")
ax.scatter(br["insta_share_%"], br["ce_change_ex_insta_pp"], s=70, marker="x", label="excluding Insta (placebo)")
ax.annotate("Silchar", (br.loc["Silchar", "insta_share_%"], br.loc["Silchar", "ce_change_pp"]), fontsize=8, xytext=(-45, 6), textcoords="offset points")
ax.annotate("other 7 branches", (br.drop("Silchar")["insta_share_%"].mean(), br.drop("Silchar")["ce_change_pp"].mean()), fontsize=8, xytext=(8, -14), textcoords="offset points")
ax.set_xlabel("Insta share of money due, decline period (%)"); ax.set_ylabel("CE change vs baseline (pp)"); ax.legend(fontsize=8)
ax.set_title(f"Dose-response across branches (r = {r_dose:.2f})"); plt.tight_layout(); plt.savefig(FIG / "causation_dose.png", dpi=150); plt.show()

# %%
Path("results.json").write_text(json.dumps(results, indent=2, default=str))
print("saved results.json")
