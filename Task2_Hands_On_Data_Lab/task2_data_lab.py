# %% [markdown]
# # Task 2 – Hands-On Data Lab Implementation
# **Dataset:** Titanic passenger list (891 passengers, seaborn-data copy of the Kaggle training set)
#
# Objectives covered: (1) environment setup, (2) Pandas & NumPy operations, (3) data cleaning,
# (4) visualisation with Matplotlib and Seaborn, (5) basic analysis, (6) documented observations.

# %% [markdown]
# ## 1. Environment setup
# Created with:
# ```
# python -m venv venv
# venv\Scripts\activate          # Windows
# pip install -r requirements.txt  # numpy pandas matplotlib seaborn scikit-learn scipy jupyter
# jupyter notebook
# ```
# The cell below confirms every library imports and prints its version so the run can be reproduced.

# %%
import json, platform, sys
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy
import seaborn as sns
import sklearn
from scipy import stats

print("Python", platform.python_version())
for lib in (np, pd, matplotlib, sns, sklearn, scipy):
    print(f"{lib.__name__:<12}{lib.__version__}")

SEED = 42
FIG_DIR = Path("figures"); FIG_DIR.mkdir(exist_ok=True)
sns.set_theme(style="whitegrid")
results = {}

# %% [markdown]
# ## 2. Working with data using Pandas & NumPy

# %%
raw = pd.read_csv("../data/titanic.csv")
print(raw.shape)
print(raw.head())
print(raw.info())

# %%
# selection
print(raw[["age", "fare", "survived"]].head(3))
print(raw.loc[raw["fare"] > 200, ["pclass", "sex", "fare"]].head())
print(raw.iloc[10:13, :5])

# filtering with several conditions
women_first_class = raw.query("sex == 'female' and pclass == 1")
print("women in 1st class:", len(women_first_class), "survival rate:", round(women_first_class["survived"].mean(), 3))

# sorting
print(raw.sort_values(["pclass", "fare"], ascending=[True, False])[["pclass", "fare", "age"]].head())

# %%
# grouping and aggregation
agg = raw.groupby(["pclass", "sex"]).agg(passengers=("survived", "size"),
                                        survival_rate=("survived", "mean"),
                                        median_fare=("fare", "median"),
                                        mean_age=("age", "mean")).round(2)
print(agg)

# merging with a lookup table
ports = pd.DataFrame({"embarked": ["S", "C", "Q"],
                      "port_name": ["Southampton", "Cherbourg", "Queenstown"],
                      "country": ["England", "France", "Ireland"]})
merged = raw.merge(ports, on="embarked", how="left")
print(merged[["embarked", "port_name", "country"]].drop_duplicates())

# pivot / reshape
print(pd.pivot_table(raw, values="survived", index="pclass", columns="sex", aggfunc="mean").round(2))

# %%
# NumPy numerical operations
fares = raw["fare"].to_numpy()
print("fare mean / std:", fares.mean().round(2), fares.std().round(2))
print("log1p fare (first 5):", np.log1p(fares[:5]).round(3))
z = (fares - fares.mean()) / fares.std()
print("fares with |z| > 3:", int((np.abs(z) > 3).sum()))
print("vectorised where:", np.where(fares > 100, "high", "normal")[:8])

# %% [markdown]
# ## 3. Data cleaning

# %%
missing = raw.isna().sum().to_frame("missing")
missing["percent"] = (missing["missing"] / len(raw) * 100).round(1)
print(missing[missing["missing"] > 0])
results["missing"] = missing[missing["missing"] > 0]["missing"].to_dict()
dups = int(raw.duplicated().sum())
print("fully duplicated rows:", dups)
results["duplicate_rows"] = dups

# %% [markdown]
# **Decisions**
# - `deck` is 77% missing – dropped (too sparse to impute honestly). A `has_cabin` flag keeps the signal that a cabin was recorded.
# - `age` (19.9% missing) – imputed with the median age of the passenger's group (child / man / woman, from the `who` column) within the same class. This is more accurate than one global median, because children and 3rd-class passengers are much younger than 1st-class adults.
# - `embarked`/`embark_town` (2 missing) – filled with the mode, "S".
# - Duplicates: this copy has no names or ticket numbers, so rows that look identical are almost always *different* passengers with the same class, sex, age and fare. They are kept; dropping them would delete real people.
# - Redundant columns (`alive` = `survived`, `class` = `pclass`, `embark_town` = `embarked`, `adult_male`) are dropped.
# - Types: categorical columns converted to `category`, `survived` to int, `pclass` to ordered category.

# %%
df = raw.copy()
df["has_cabin"] = df["deck"].notna().astype(int)
df["title_group"] = np.select([df["who"] == "child", df["sex"] == "male", df["sex"] == "female"],
                              ["child", "man", "woman"], default="unknown")
age_by_group = df.groupby(["title_group", "pclass"])["age"].median()
print(age_by_group.round(1))
df["age_was_missing"] = df["age"].isna().astype(int)
df["age"] = df["age"].fillna(df.groupby(["title_group", "pclass"])["age"].transform("median"))
df["embarked"] = df["embarked"].fillna(df["embarked"].mode()[0])
df = df.drop(columns=["deck", "alive", "class", "embark_town", "adult_male", "who"])

# consistency fixes
df["sex"] = df["sex"].str.strip().str.lower()
for col in ["sex", "embarked", "title_group"]:
    df[col] = df[col].astype("category")
df["pclass"] = pd.Categorical(df["pclass"], categories=[1, 2, 3], ordered=True)
df["alone"] = df["alone"].astype(int)

# feature engineering
df["family_size"] = df["sibsp"] + df["parch"] + 1
df["age_band"] = pd.cut(df["age"], bins=[0, 12, 18, 35, 60, 81], labels=["child", "teen", "young adult", "adult", "senior"])
df["fare_quartile"] = pd.qcut(df["fare"], 4, labels=["Q1 low", "Q2", "Q3", "Q4 high"])
print(df.isna().sum().sum(), "missing values left")
print(df.dtypes)
results["rows_after_cleaning"] = len(df)
df.to_csv("titanic_clean.csv", index=False)

# %%
# zero fares are a data-quality issue worth flagging (crew/guests travelling free?)
zero_fare = df[df["fare"] == 0]
print(len(zero_fare), "passengers with fare 0 – all male:", (zero_fare["sex"] == "male").all())
results["zero_fare"] = len(zero_fare)

# %% [markdown]
# ## 4. Visualisations

# %%
fig, axes = plt.subplots(2, 3, figsize=(16, 9))
# bar chart
sns.barplot(data=df, x="pclass", y="survived", hue="sex", errorbar=None, ax=axes[0, 0])
axes[0, 0].set_title("Survival rate by class and sex"); axes[0, 0].set_ylabel("survival rate")
# histogram
sns.histplot(data=df, x="age", hue="survived", bins=30, multiple="stack", ax=axes[0, 1])
axes[0, 1].set_title("Age distribution by survival (after imputation)")
# box plot
sns.boxplot(data=df, x="pclass", y="fare", ax=axes[0, 2]); axes[0, 2].set_yscale("log")
axes[0, 2].set_title("Fare by class (log scale)")
# scatter
sns.scatterplot(data=df, x="age", y="fare", hue="survived", alpha=0.6, ax=axes[1, 0]); axes[1, 0].set_yscale("log")
axes[1, 0].set_title("Age vs fare, coloured by survival")
# line chart
fam = df.groupby("family_size")["survived"].mean()
axes[1, 1].plot(fam.index, fam.values, marker="o"); axes[1, 1].set_xlabel("family size"); axes[1, 1].set_ylabel("survival rate")
axes[1, 1].set_title("Survival rate by family size")
# count plot
sns.countplot(data=df, x="embarked", hue="pclass", ax=axes[1, 2]); axes[1, 2].set_title("Passengers by port and class")
plt.tight_layout(); plt.savefig(FIG_DIR / "t2_visual_grid.png", dpi=150); plt.show()

# %%
plt.figure(figsize=(7, 5))
num = df[["survived", "age", "fare", "sibsp", "parch", "family_size", "has_cabin", "alone"]].copy()
num["pclass"] = df["pclass"].astype(int); num["is_female"] = (df["sex"] == "female").astype(int)
sns.heatmap(num.corr().round(2), annot=True, cmap="coolwarm", center=0)
plt.title("Correlation heatmap"); plt.tight_layout(); plt.savefig(FIG_DIR / "t2_heatmap.png", dpi=150); plt.show()

# %%
plt.figure(figsize=(8, 4.5))
sns.violinplot(data=df, x="age_band", y="fare", hue="survived", split=True, inner="quart")
plt.yscale("log"); plt.title("Fare by age band and survival"); plt.tight_layout()
plt.savefig(FIG_DIR / "t2_violin.png", dpi=150); plt.show()

# %% [markdown]
# ## 5. Basic data analysis

# %%
print(df[["age", "fare", "family_size"]].describe().round(2))
print("skewness of fare:", round(df["fare"].skew(), 2), "| after log1p:", round(np.log1p(df["fare"]).skew(), 2))
results["fare_skew"] = round(df["fare"].skew(), 2)
results["fare_skew_log"] = round(np.log1p(df["fare"]).skew(), 2)

overall = df["survived"].mean()
by_sex = df.groupby("sex", observed=True)["survived"].mean()
by_class = df.groupby("pclass", observed=True)["survived"].mean()
by_band = df.groupby("age_band", observed=True)["survived"].mean()
by_cabin = df.groupby("has_cabin")["survived"].mean()
print("overall survival", round(overall, 3)); print(by_sex.round(3)); print(by_class.round(3)); print(by_band.round(3)); print(by_cabin.round(3))
results.update({
    "overall_survival": round(overall, 3),
    "survival_by_sex": by_sex.round(3).to_dict(),
    "survival_by_class": {str(k): v for k, v in by_class.round(3).items()},
    "survival_by_age_band": {str(k): v for k, v in by_band.round(3).items()},
    "survival_by_has_cabin": {str(k): v for k, v in by_cabin.round(3).items()},
    "survival_by_family_size": fam.round(3).to_dict(),
})

# %%
# are the differences real? chi-square tests of independence
for col in ["sex", "pclass", "embarked", "has_cabin"]:
    table = pd.crosstab(df[col], df["survived"])
    chi2, p, dof, _ = stats.chi2_contingency(table)
    n = table.to_numpy().sum(); cramers_v = np.sqrt(chi2 / (n * (min(table.shape) - 1)))
    print(f"{col:<10} chi2={chi2:7.1f}  p={p:.2e}  Cramer's V={cramers_v:.2f}")
    results.setdefault("chi2", {})[col] = {"chi2": round(chi2, 1), "p": float(f"{p:.2e}"), "cramers_v": round(cramers_v, 2)}

t, p = stats.mannwhitneyu(df.loc[df.survived == 1, "fare"], df.loc[df.survived == 0, "fare"])
print(f"Mann-Whitney fare survivors vs not: p = {p:.2e}; medians {df.loc[df.survived==1,'fare'].median():.2f} vs {df.loc[df.survived==0,'fare'].median():.2f}")
results["fare_median_survived"] = round(df.loc[df.survived == 1, "fare"].median(), 2)
results["fare_median_died"] = round(df.loc[df.survived == 0, "fare"].median(), 2)

# %% [markdown]
# ## 6. Observations and insights
# 1. **Sex is the strongest single factor**: about 74% of women survived versus about 19% of men (Cramér's V ≈ 0.54).
# 2. **Class matters**: survival falls from about 63% in 1st class to 47% in 2nd and 24% in 3rd.
# 3. **Children** (age ≤ 12) survived more often than any adult band – consistent with "women and children first".
# 4. **Family size is non-linear**: small families (2–4) did best; travelling alone or in families of 5+ was worse.
# 5. **Fare is extremely right-skewed** (skew ≈ 4.8); a log transform brings it close to symmetric, which matters for any later modelling.
# 6. **Data quality**: `deck` is too sparse to use directly, 15 passengers have a fare of 0, and apparent duplicate rows are real distinct passengers.
#
# These are associations from one historical event, not causal effects – class, fare, cabin and port are all entangled with each other.

# %%
Path("results.json").write_text(json.dumps(results, indent=2, default=str))
print(json.dumps(results, indent=2, default=str))
