# %% [markdown]
# # Task 1 – Data Science Fundamentals Assessment
# **Internship:** Statistical Analyst (YuvaIntern) · **Dataset:** Restaurant Tips (244 bills, Bryant & Smith 1995, distributed with seaborn)
#
# This notebook covers the six objectives of Task 1:
# 1. The Data Science lifecycle and types of analysis
# 2. Python programming basics
# 3. Statistical foundations (computed by hand and checked against NumPy/pandas)
# 4. Data types and structures
# 5. Best practices (applied throughout: named constants, functions with docstrings, fixed seed, relative paths)
# 6. Practical assignments with solutions

# %% [markdown]
# ## 1. The Data Science lifecycle
# | Stage | What happens | In this notebook |
# |---|---|---|
# | 1. Problem definition | Decide the question and how success is measured | "What drives the size of a tip?" |
# | 2. Data collection | Get data from a reliable source | Public tips dataset (CSV) |
# | 3. Data preparation | Check types, missing values, duplicates | Section 4 |
# | 4. Exploratory analysis | Summaries, distributions, relationships | Sections 3 and 6 |
# | 5. Modelling | Statistical or ML model | Simple linear fit tip ~ bill (Assignment 5) |
# | 6. Interpretation and communication | Turn numbers into findings | Summary at the end |
# | 7. Deployment and monitoring | Put results to use, re-check over time | Out of scope here |
#
# **Four types of analysis**
# - *Descriptive* – what happened? (average tip was $3.00)
# - *Diagnostic* – why did it happen? (bigger bills and bigger parties tip more)
# - *Predictive* – what will happen? (expected tip for a $40 bill)
# - *Prescriptive* – what should we do? (e.g. staffing busier Saturday/Sunday dinners)
#
# **Industry use cases:** demand forecasting in retail, credit-risk scoring in banking, readmission prediction in hospitals, churn prediction in telecom, quality control in manufacturing.

# %%
import csv
import json
import math
import random
from collections import Counter
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

SEED = 42
DATA_PATH = Path("../data/tips.csv")
FIG_DIR = Path("figures"); FIG_DIR.mkdir(exist_ok=True)
random.seed(SEED); np.random.seed(SEED)
sns.set_theme(style="whitegrid")
results = {}

# %% [markdown]
# ## 2. Python programming basics
# ### 2.1 Variables, data types and operators

# %%
restaurant_name = "Demo Bistro"      # str
tables = 12                           # int
avg_bill = 19.79                      # float
is_open = True                        # bool
print(type(restaurant_name), type(tables), type(avg_bill), type(is_open))

# arithmetic, comparison, logical and membership operators
bill, tip = 24.59, 3.61
print("tip %:", round(tip / bill * 100, 2))
print("floor division 17 // 5 =", 17 // 5, "| modulo 17 % 5 =", 17 % 5, "| power 2 ** 10 =", 2 ** 10)
print("bill > 20 and tip > 3:", bill > 20 and tip > 3)
print("'Sun' in weekend:", "Sun" in ("Sat", "Sun"))

# %% [markdown]
# ### 2.2 Conditionals, loops and functions

# %%
def tip_category(tip_pct: float) -> str:
    """Label a tip percentage as low (<12%), standard (12-18%) or generous (>18%)."""
    if tip_pct < 12:
        return "low"
    elif tip_pct <= 18:
        return "standard"
    else:
        return "generous"

for pct in [8.5, 15.0, 22.3]:
    print(f"{pct:>5}% -> {tip_category(pct)}")

# while loop: how many $5 tips until we pass $50?
total, count = 0, 0
while total <= 50:
    total += 5
    count += 1
print("tips needed:", count)

# %% [markdown]
# ### 2.3 Lists, tuples, dictionaries and sets

# %%
bills = [16.99, 10.34, 21.01, 23.68, 24.59]           # list: ordered, mutable
location = (26.1445, 91.7362)                           # tuple: fixed (lat, lon of Guwahati)
menu = {"soup": 4.5, "thali": 9.0, "tea": 1.2}          # dict: key -> value
days = {"Thur", "Fri", "Sat", "Sun", "Sat"}             # set: unique values only

bills.append(25.29)
squares = [round(b ** 2, 1) for b in bills]             # list comprehension
cheap = {item: price for item, price in menu.items() if price < 5}
print(bills, squares, location, cheap, sorted(days), sep="\n")

# %% [markdown]
# ### 2.4 Basic file handling (csv module, no pandas)

# %%
with open(DATA_PATH, newline="") as f:
    rows = list(csv.DictReader(f))
print(len(rows), "rows; first row:", rows[0])

# write a small summary file and read it back
summary_path = Path("day_counts.txt")
day_counts = Counter(r["day"] for r in rows)
with open(summary_path, "w") as f:
    for day, n in day_counts.most_common():
        f.write(f"{day},{n}\n")
print(summary_path.read_text())

# %% [markdown]
# ## 3. Statistical foundations
# Each statistic is computed with plain Python first, then checked against NumPy/pandas.

# %%
df = pd.read_csv(DATA_PATH)
x = [float(r["total_bill"]) for r in rows]

def mean(v): return sum(v) / len(v)
def median(v):
    s, n = sorted(v), len(v)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2
def variance(v, ddof=1):
    m = mean(v); return sum((a - m) ** 2 for a in v) / (len(v) - ddof)
def std(v, ddof=1): return math.sqrt(variance(v, ddof))
def percentile(v, p):
    s = sorted(v); k = (len(s) - 1) * p / 100; lo, hi = math.floor(k), math.ceil(k)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)

manual = {
    "mean": mean(x), "median": median(x), "variance": variance(x), "std": std(x),
    "p25": percentile(x, 25), "p75": percentile(x, 75), "p90": percentile(x, 90),
}
library = {
    "mean": np.mean(x), "median": np.median(x), "variance": np.var(x, ddof=1), "std": np.std(x, ddof=1),
    "p25": np.percentile(x, 25), "p75": np.percentile(x, 75), "p90": np.percentile(x, 90),
}
check = pd.DataFrame({"manual": manual, "numpy": library}).round(3)
check["match"] = np.isclose(check["manual"], check["numpy"])
print(check)
mode_size = Counter(df["size"]).most_common(1)[0]
print("mode of party size:", mode_size)
results["bill_stats"] = {k: round(v, 2) for k, v in manual.items()}
results["mode_party_size"] = int(mode_size[0])

# %%
df["tip_pct"] = df["tip"] / df["total_bill"] * 100
desc = df[["total_bill", "tip", "tip_pct", "size"]].describe().round(2)
print(desc)
results["tip_mean"] = round(df["tip"].mean(), 2)
results["tip_pct_mean"] = round(df["tip_pct"].mean(), 2)
results["tip_pct_median"] = round(df["tip_pct"].median(), 2)
results["n_rows"] = len(df)

# %% [markdown]
# ### 3.1 Probability basics

# %%
p_smoker = (df["smoker"] == "Yes").mean()
p_dinner = (df["time"] == "Dinner").mean()
p_generous = (df["tip_pct"] > 18).mean()
p_generous_given_smoker = (df.loc[df["smoker"] == "Yes", "tip_pct"] > 18).mean()
p_generous_given_nonsmoker = (df.loc[df["smoker"] == "No", "tip_pct"] > 18).mean()
p_dinner_and_weekend = ((df["time"] == "Dinner") & df["day"].isin(["Sat", "Sun"])).mean()
probs = {
    "P(smoker)": p_smoker, "P(dinner)": p_dinner, "P(tip > 18%)": p_generous,
    "P(tip > 18% | smoker)": p_generous_given_smoker,
    "P(tip > 18% | non-smoker)": p_generous_given_nonsmoker,
    "P(dinner AND weekend)": p_dinner_and_weekend,
}
for k, v in probs.items():
    print(f"{k:<28} {v:.3f}")
results["probabilities"] = {k: round(v, 3) for k, v in probs.items()}

# %% [markdown]
# ### 3.2 Correlation (Pearson, computed by hand)

# %%
def pearson(a, b):
    ma, mb = mean(a), mean(b)
    cov = sum((i - ma) * (j - mb) for i, j in zip(a, b))
    return cov / math.sqrt(sum((i - ma) ** 2 for i in a) * sum((j - mb) ** 2 for j in b))

r_manual = pearson(df["total_bill"].tolist(), df["tip"].tolist())
r_numpy = np.corrcoef(df["total_bill"], df["tip"])[0, 1]
print(f"r(bill, tip): manual={r_manual:.4f}  numpy={r_numpy:.4f}")
corr = df[["total_bill", "tip", "tip_pct", "size"]].corr().round(2)
print(corr)
results["r_bill_tip"] = round(r_manual, 3)
results["r_size_tip"] = round(corr.loc["size", "tip"], 3)
results["r_bill_tippct"] = round(corr.loc["total_bill", "tip_pct"], 3)

# %%
fig, axes = plt.subplots(1, 3, figsize=(15, 4.2))
sns.histplot(df["total_bill"], bins=25, kde=True, ax=axes[0], color="#4C72B0")
axes[0].axvline(manual["mean"], color="red", ls="--", label=f"mean {manual['mean']:.2f}")
axes[0].axvline(manual["median"], color="green", ls="-", label=f"median {manual['median']:.2f}")
axes[0].legend(); axes[0].set_title("Distribution of total bill ($)")
sns.scatterplot(data=df, x="total_bill", y="tip", hue="time", ax=axes[1])
axes[1].set_title(f"Bill vs tip (r = {r_manual:.2f})")
sns.boxplot(data=df, x="day", y="tip_pct", order=["Thur", "Fri", "Sat", "Sun"], ax=axes[2])
axes[2].set_title("Tip % by day")
plt.tight_layout(); plt.savefig(FIG_DIR / "t1_stats_overview.png", dpi=150); plt.show()

# %%
plt.figure(figsize=(5.5, 4.2))
sns.heatmap(corr, annot=True, cmap="Blues", vmin=-1, vmax=1)
plt.title("Correlation matrix"); plt.tight_layout()
plt.savefig(FIG_DIR / "t1_correlation.png", dpi=150); plt.show()

# %% [markdown]
# ## 4. Data types and structures

# %%
df["visit_date"] = pd.Timestamp("2026-12-01") + pd.to_timedelta(np.random.randint(0, 28, len(df)), unit="D")  # illustrative datetime column
df["note"] = np.where(df["tip_pct"] > 25, "very happy customer", "")                                           # illustrative text column
df["day"] = pd.Categorical(df["day"], categories=["Thur", "Fri", "Sat", "Sun"], ordered=True)                 # ordinal
df[["sex", "smoker", "time"]] = df[["sex", "smoker", "time"]].astype("category")                              # nominal

type_table = pd.DataFrame({
    "pandas dtype": df.dtypes.astype(str),
    "statistical type": ["numerical (continuous)", "numerical (continuous)", "categorical (nominal)",
                         "categorical (nominal)", "categorical (ordinal)", "categorical (nominal)",
                         "numerical (discrete)", "numerical (continuous)", "datetime", "text"],
    "how to handle": ["mean/median, histogram", "mean/median, histogram", "counts, bar chart, one-hot",
                      "counts, bar chart, one-hot", "keep order, ordinal encoding", "counts, one-hot",
                      "mode/median, bar chart", "mean/median", "extract day/month, resample", "tokenise / keyword flags"],
}, index=df.columns)
print(type_table)
print("\nmissing values:", int(df.isna().sum().sum()), "| duplicate rows:", int(df.duplicated().sum()))
print("memory before/after category:", pd.read_csv(DATA_PATH).memory_usage(deep=True).sum(), "/", df.drop(columns=["visit_date", "note"]).memory_usage(deep=True).sum(), "bytes")
results["duplicates"] = int(pd.read_csv(DATA_PATH).duplicated().sum())
results["missing"] = int(pd.read_csv(DATA_PATH).isna().sum().sum())

# %% [markdown]
# ## 6. Fundamentals assignments
# **A1.** Which day has the highest average tip percentage, and how many bills does it have?

# %%
by_day = df.groupby("day", observed=True)["tip_pct"].agg(["mean", "median", "count"]).round(2)
print(by_day)
results["tip_pct_by_day"] = by_day["mean"].to_dict()

# %% [markdown]
# **A2.** Do smokers tip a different percentage from non-smokers? Compare mean, median and spread.

# %%
by_smoker = df.groupby("smoker", observed=True)["tip_pct"].agg(["mean", "median", "std", "count"]).round(2)
print(by_smoker)
results["tip_pct_by_smoker"] = by_smoker[["mean", "std"]].to_dict()

# %% [markdown]
# **A3.** Detect outliers in tip % with the IQR rule (below Q1 − 1.5·IQR or above Q3 + 1.5·IQR).

# %%
q1, q3 = df["tip_pct"].quantile([0.25, 0.75]); iqr = q3 - q1
outliers = df[(df["tip_pct"] < q1 - 1.5 * iqr) | (df["tip_pct"] > q3 + 1.5 * iqr)]
print(f"IQR bounds: {q1 - 1.5*iqr:.2f}% to {q3 + 1.5*iqr:.2f}%  -> {len(outliers)} outliers")
print(outliers[["total_bill", "tip", "tip_pct", "size"]].round(2))
results["tip_pct_outliers"] = len(outliers)

# %% [markdown]
# **A4.** Write a function that returns the share of bills in each tip category and use it on lunch vs dinner.

# %%
def category_share(frame):
    """Percent of bills in each tip category."""
    return frame["tip_pct"].apply(tip_category).value_counts(normalize=True).mul(100).round(1)

share = pd.DataFrame({t: category_share(g) for t, g in df.groupby("time", observed=True)}).fillna(0)
print(share)

# %% [markdown]
# **A5.** Fit a least-squares line tip = a + b·bill by hand and predict the tip on a $40 bill.

# %%
xb, yb = df["total_bill"].to_numpy(), df["tip"].to_numpy()
b = ((xb - xb.mean()) * (yb - yb.mean())).sum() / ((xb - xb.mean()) ** 2).sum()
a = yb.mean() - b * xb.mean()
r2 = 1 - ((yb - (a + b * xb)) ** 2).sum() / ((yb - yb.mean()) ** 2).sum()
print(f"tip = {a:.3f} + {b:.4f} * bill   (R^2 = {r2:.3f})")
print(f"predicted tip on a $40 bill: ${a + b * 40:.2f}")
results["fit"] = {"intercept": round(a, 3), "slope": round(b, 4), "r2": round(r2, 3), "pred_40": round(a + b * 40, 2)}

# %% [markdown]
# ## Summary
# - Manual implementations of mean, median, variance, standard deviation and percentiles match NumPy exactly.
# - Bill and tip are strongly correlated (r ≈ 0.68), but tip *percentage* falls as the bill grows (r ≈ −0.34): bigger bills get bigger tips in dollars, a smaller share in percent.
# - Smokers and non-smokers tip a similar average percentage, but smokers' tips are about twice as spread out.
# - Party size of 2 is by far the most common (mode).
# - A handful of extreme tip percentages exist (IQR rule); they come from very small bills and should be checked, not deleted blindly.
# - Correlation is not causation: these 244 bills come from one waiter and cannot be generalised to all restaurants.

# %%
Path("results.json").write_text(json.dumps(results, indent=2, default=str))
print(json.dumps(results, indent=2, default=str))
