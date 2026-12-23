# %% [markdown]
# # Task 4 – Data Science Tool Mastery: California Housing
# **Dataset:** California Housing, 1990 US Census (Pace & Barry, 1997; version with `ocean_proximity` from Géron, *Hands-On Machine Learning*).
# 20,640 census block groups, target = median house value.
#
# | Tool | Used for |
# |---|---|
# | NumPy / Pandas | loading, cleaning, feature engineering, aggregation |
# | Matplotlib / Seaborn | distributions, geography, correlation, model diagnostics |
# | Scikit-learn | preprocessing pipeline, 4 regression models, cross-validation, permutation importance |
# | SQL (SQLite) | 6 analytical queries incl. CASE bands, window functions, sub-queries |
# | BI dashboard (Plotly) | interactive HTML dashboard with KPI cards and filters (`dashboard.html`) |

# %%
import json, sqlite3, time
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

SEED = 42
FIG_DIR = Path("figures"); FIG_DIR.mkdir(exist_ok=True)
sns.set_theme(style="whitegrid")
results = {}

raw = pd.read_csv("../data/california_housing.csv")
print(raw.shape); print(raw.head()); print(raw.describe().round(2).T)

# %% [markdown]
# ## 1. Pandas & NumPy: cleaning and feature engineering

# %%
print(raw.isna().sum()[raw.isna().sum() > 0])
print("duplicates:", raw.duplicated().sum())
cap_value = (raw["median_house_value"] >= 500001).sum()
cap_age = (raw["housing_median_age"] == 52).sum()
print(f"rows at the $500,001 value cap: {cap_value} | rows at the age cap of 52: {cap_age}")
print(raw["ocean_proximity"].value_counts())
results.update({"rows": len(raw), "missing_bedrooms": int(raw["total_bedrooms"].isna().sum()),
                "value_capped_rows": int(cap_value), "age_capped_rows": int(cap_age)})

df = raw.copy()
df["rooms_per_household"] = df["total_rooms"] / df["households"]
df["bedrooms_per_room"] = df["total_bedrooms"] / df["total_rooms"]
df["people_per_household"] = df["population"] / df["households"]
df["income_band"] = pd.cut(df["median_income"], [0, 1.5, 3, 4.5, 6, np.inf], labels=["<15k", "15-30k", "30-45k", "45-60k", "60k+"])
df["value_capped"] = (df["median_house_value"] >= 500001).astype(int)
print(df[["rooms_per_household", "bedrooms_per_room", "people_per_household"]].describe().round(2))

# %%
summary = df.groupby("ocean_proximity").agg(districts=("median_house_value", "size"),
                                             median_value=("median_house_value", "median"),
                                             median_income=("median_income", "median"),
                                             capped_share=("value_capped", "mean")).sort_values("median_value", ascending=False).round(2)
print(summary)
results["median_value_by_proximity"] = summary["median_value"].to_dict()

# %% [markdown]
# ## 2. Visualisation

# %%
fig, axes = plt.subplots(1, 2, figsize=(15, 5.5))
sc = axes[0].scatter(df["longitude"], df["latitude"], c=df["median_house_value"], s=df["population"] / 300, cmap="viridis", alpha=0.4)
plt.colorbar(sc, ax=axes[0], label="median house value ($)")
axes[0].set_title("House value across California (size = population)"); axes[0].set_xlabel("longitude"); axes[0].set_ylabel("latitude")
sns.scatterplot(data=df.sample(4000, random_state=SEED), x="median_income", y="median_house_value", hue="ocean_proximity", alpha=.5, ax=axes[1])
axes[1].axhline(500001, color="red", ls="--", lw=1); axes[1].text(10.5, 510000, "value cap", color="red")
axes[1].set_title("Income vs house value (4,000-row sample)")
plt.tight_layout(); plt.savefig(FIG_DIR / "t4_geo_income.png", dpi=150); plt.show()

# %%
num_cols = ["median_house_value", "median_income", "housing_median_age", "rooms_per_household", "bedrooms_per_room", "people_per_household", "latitude", "longitude"]
corr = df[num_cols].corr().round(2)
results["corr_with_value"] = corr["median_house_value"].drop("median_house_value").to_dict()
fig, axes = plt.subplots(1, 2, figsize=(15, 5))
sns.heatmap(corr, annot=True, cmap="coolwarm", center=0, ax=axes[0]); axes[0].set_title("Correlation matrix")
sns.boxplot(data=df, x="ocean_proximity", y="median_house_value", order=summary.index, ax=axes[1]); axes[1].set_title("Value by ocean proximity")
axes[1].tick_params(axis="x", rotation=20)
plt.tight_layout(); plt.savefig(FIG_DIR / "t4_corr_box.png", dpi=150); plt.show()

# %% [markdown]
# ## 3. Scikit-learn: preprocessing pipeline and models
# - Districts at the $500,001 cap are **excluded from training and testing**: their true value is unknown (only "≥ $500k"), so keeping them teaches models a fake ceiling.
# - Imputation sits *inside* the pipeline, so the test set never leaks into the medians.
# - Train/test split 80/20, stratified on income band so both sets have the same income mix.

# %%
model_df = df[df["value_capped"] == 0].copy()
features_num = ["longitude", "latitude", "housing_median_age", "total_rooms", "total_bedrooms", "population", "households",
                "median_income", "rooms_per_household", "bedrooms_per_room", "people_per_household"]
features_cat = ["ocean_proximity"]
X, y = model_df[features_num + features_cat], model_df["median_house_value"]
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=SEED, stratify=model_df["income_band"])
print("train", X_train.shape, "test", X_test.shape)
results["train_rows"], results["test_rows"] = len(X_train), len(X_test)

pre = ColumnTransformer([
    ("num", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), features_num),
    ("cat", OneHotEncoder(handle_unknown="ignore"), features_cat),
])
models = {
    "Linear Regression": LinearRegression(),
    "Ridge (alpha=10)": Ridge(alpha=10),
    "Random Forest": RandomForestRegressor(n_estimators=300, min_samples_leaf=2, n_jobs=-1, random_state=SEED),
    "Hist Gradient Boosting": HistGradientBoostingRegressor(max_iter=500, learning_rate=0.06, random_state=SEED),
}
cv = KFold(5, shuffle=True, random_state=SEED)
rows, fitted = [], {}
for name, est in models.items():
    pipe = Pipeline([("pre", pre), ("model", est)])
    t0 = time.time()
    cv_rmse = -cross_val_score(pipe, X_train, y_train, cv=cv, scoring="neg_root_mean_squared_error", n_jobs=-1)
    pipe.fit(X_train, y_train); pred = pipe.predict(X_test)
    rows.append({"model": name, "cv_rmse_mean": cv_rmse.mean(), "cv_rmse_std": cv_rmse.std(),
                 "test_rmse": np.sqrt(mean_squared_error(y_test, pred)), "test_mae": mean_absolute_error(y_test, pred),
                 "test_r2": r2_score(y_test, pred), "seconds": time.time() - t0})
    fitted[name] = (pipe, pred)
baseline_rmse = np.sqrt(mean_squared_error(y_test, np.full(len(y_test), y_train.mean())))
scores = pd.DataFrame(rows).set_index("model").round(3)
print(f"baseline (predict the training mean) RMSE: {baseline_rmse:,.0f}")
print(scores)
results["baseline_rmse"] = round(baseline_rmse)
results["model_scores"] = scores.round(3).to_dict(orient="index")

# %%
best_name = scores["cv_rmse_mean"].idxmin(); best_pipe, best_pred = fitted[best_name]
results["best_model"] = best_name
resid = y_test - best_pred
fig, axes = plt.subplots(1, 3, figsize=(16, 4.5))
scores["test_rmse"].sort_values().plot.barh(ax=axes[0], color="#55A868"); axes[0].set_title("Test RMSE by model ($)")
axes[1].scatter(y_test, best_pred, s=4, alpha=.3); axes[1].plot([0, 5e5], [0, 5e5], "r--")
axes[1].set_title(f"{best_name}: predicted vs actual"); axes[1].set_xlabel("actual"); axes[1].set_ylabel("predicted")
sns.histplot(resid, bins=60, ax=axes[2]); axes[2].set_title("Residuals (actual − predicted)")
plt.tight_layout(); plt.savefig(FIG_DIR / "t4_models.png", dpi=150); plt.show()

# %%
perm = permutation_importance(best_pipe, X_test, y_test, n_repeats=5, random_state=SEED, scoring="neg_root_mean_squared_error", n_jobs=-1)
imp = pd.Series(perm.importances_mean, index=X_test.columns).sort_values()
print(imp.round(0))
results["permutation_importance_rmse_increase"] = imp.sort_values(ascending=False).round(0).head(6).to_dict()
plt.figure(figsize=(7, 4.5)); imp.plot.barh(color="#C44E52"); plt.title(f"Permutation importance – {best_name}\n(increase in RMSE when the feature is shuffled)")
plt.tight_layout(); plt.savefig(FIG_DIR / "t4_importance.png", dpi=150); plt.show()

# %% [markdown]
# ## 4. SQL analysis (SQLite)
# The cleaned table is loaded into an SQLite database; queries are also saved in `queries.sql`.

# %%
con = sqlite3.connect("housing.db")
df.drop(columns=["income_band"]).assign(income_band=df["income_band"].astype(str)).to_sql("housing", con, if_exists="replace", index=False)
queries = {
"Q1 districts and value by ocean proximity": """
SELECT ocean_proximity, COUNT(*) AS districts,
       ROUND(AVG(median_house_value)) AS avg_value,
       ROUND(AVG(median_income) * 10000) AS avg_income_usd
FROM housing GROUP BY ocean_proximity ORDER BY avg_value DESC;""",
"Q2 income bands with CASE": """
SELECT CASE WHEN median_income < 3 THEN '1 low (<30k)'
            WHEN median_income < 6 THEN '2 middle (30-60k)'
            ELSE '3 high (60k+)' END AS income_group,
       COUNT(*) AS districts, ROUND(AVG(median_house_value)) AS avg_value,
       ROUND(100.0 * SUM(value_capped) / COUNT(*), 1) AS pct_at_cap
FROM housing GROUP BY income_group ORDER BY income_group;""",
"Q3 top 5 most crowded districts (people per household)": """
SELECT ROUND(longitude, 2) AS lon, ROUND(latitude, 2) AS lat, population, households,
       ROUND(1.0 * population / households, 1) AS people_per_hh
FROM housing WHERE households >= 50 ORDER BY people_per_hh DESC LIMIT 5;""",
"Q4 rank within region (window function)": """
SELECT ocean_proximity, ROUND(median_income, 2) AS income, median_house_value, rnk FROM (
  SELECT *, RANK() OVER (PARTITION BY ocean_proximity ORDER BY median_house_value DESC, median_income DESC) AS rnk
  FROM housing WHERE value_capped = 0)
WHERE rnk <= 2 ORDER BY ocean_proximity, rnk;""",
"Q5 districts priced above their region's average (sub-query)": """
SELECT h.ocean_proximity, COUNT(*) AS above_avg_districts
FROM housing h
JOIN (SELECT ocean_proximity, AVG(median_house_value) AS avg_v FROM housing GROUP BY ocean_proximity) r
  ON h.ocean_proximity = r.ocean_proximity
WHERE h.median_house_value > r.avg_v GROUP BY h.ocean_proximity ORDER BY above_avg_districts DESC;""",
"Q6 house age decade vs value": """
SELECT (housing_median_age / 10) * 10 AS age_decade, COUNT(*) AS districts, ROUND(AVG(median_house_value)) AS avg_value
FROM housing GROUP BY age_decade ORDER BY age_decade;""",
}
sql_out = {}
for title, q in queries.items():
    res = pd.read_sql(q, con)
    print(f"\n-- {title}"); print(res.to_string(index=False))
    sql_out[title] = res
Path("queries.sql").write_text("\n\n".join(f"-- {t}{q}" for t, q in queries.items()))
results["sql_q2"] = sql_out["Q2 income bands with CASE"].to_dict(orient="records")
con.close()

# %% [markdown]
# ## 5. BI dashboard
# Power BI Desktop is not available in this environment, so the dashboard is built with Plotly (an open-source BI-style tool).
# `dashboard.html` opens in any browser: KPI cards, a map, value-by-region, an income scatter and the model comparison, all interactive (hover, zoom, legend filtering).
# `powerbi_export.csv` is the same cleaned table, ready to import into Power BI or Tableau.

# %%
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

kpi = {"Districts": f"{len(df):,}", "Median house value": f"${df['median_house_value'].median():,.0f}",
       "Median income": f"${df['median_income'].median() * 10000:,.0f}", f"Best model test R²": f"{scores.loc[best_name, 'test_r2']:.3f}"}
fig = make_subplots(rows=3, cols=2, specs=[[{"type": "indicator"}, {"type": "indicator"}], [{"type": "scattergeo"}, {"type": "bar"}], [{"type": "scatter"}, {"type": "bar"}]],
                    row_heights=[0.12, 0.48, 0.40], subplot_titles=("", "", "Median house value by district", "Median value by ocean proximity",
                                                                     "Income vs value (sample)", "Model test RMSE ($)"))
fig.add_trace(go.Indicator(mode="number", value=df["median_house_value"].median(), number={"prefix": "$", "valueformat": ",.0f"}, title={"text": "Median house value"}), 1, 1)
fig.add_trace(go.Indicator(mode="number", value=scores.loc[best_name, "test_r2"], number={"valueformat": ".3f"}, title={"text": f"Test R² – {best_name}"}), 1, 2)
s = df.sample(5000, random_state=SEED)
fig.add_trace(go.Scattergeo(lon=s.longitude, lat=s.latitude, mode="markers", marker=dict(size=4, color=s.median_house_value, colorscale="Viridis", showscale=False),
                            text=s.ocean_proximity, name="districts"), 2, 1)
fig.add_trace(go.Bar(x=summary.index, y=summary["median_value"], marker_color="#4C72B0", name="median value"), 2, 2)
for prox, g in s.groupby("ocean_proximity"):
    fig.add_trace(go.Scatter(x=g.median_income * 10000, y=g.median_house_value, mode="markers", marker=dict(size=4, opacity=.5), name=prox), 3, 1)
fig.add_trace(go.Bar(x=scores.index, y=scores["test_rmse"], marker_color="#55A868", name="test RMSE"), 3, 2)
fig.update_geos(scope="usa", center=dict(lon=-119.5, lat=37), projection_scale=4.5, row=2, col=1)
fig.update_layout(height=1250, title_text="California Housing – Interactive Analysis Dashboard", template="plotly_white")
fig.write_html("dashboard.html", include_plotlyjs="cdn")
df.to_csv("powerbi_export.csv", index=False)
print("dashboard.html written;", kpi)

# %% [markdown]
# ## 6. Summary
# - **Data issues handled:** 207 missing `total_bedrooms` (median-imputed inside the pipeline), 965 districts at the $500,001 value cap (excluded from modelling), 1,273 at the age cap of 52 (kept, noted).
# - **Income is the strongest single correlate** of house value (r = 0.69). High-income districts (60k+) average ~$378k and 27.7 % of them sit at the value cap.
# - **Location dominates once models are non-linear**: in the best model, shuffling latitude or longitude raises RMSE by ~$50k each, more than income (~$29k).
# - **Model comparison (test set, capped rows removed):** baseline RMSE $96.4k → Linear Regression $58.1k (R² 0.64) → Random Forest $43.2k (R² 0.80) → **Hist Gradient Boosting $39.4k (R² 0.83)**, which was also the fastest of the tree models.
# - Ridge regularisation gave no gain over plain linear regression – the linear model's limit is bias (non-linear geography), not variance.
# - **Limitations:** 1990 data, block-group averages rather than individual homes, and the value cap hides the top of the market.

# %%
Path("results.json").write_text(json.dumps(results, indent=2, default=str))
print(json.dumps(results, indent=2, default=str))
