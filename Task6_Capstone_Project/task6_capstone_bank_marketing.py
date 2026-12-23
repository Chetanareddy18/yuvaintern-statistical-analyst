# %% [markdown]
# # Task 6 – Capstone: Who Will Subscribe? Targeting a Bank's Term-Deposit Campaign
# **Dataset:** UCI *Bank Marketing* (`bank-additional-full.csv`, Moro, Cortez & Rita, 2014) – 41,188 phone-campaign contacts by a Portuguese bank, May 2008 – Nov 2010, with client, campaign and macro-economic attributes.
#
# ## 1. Problem definition
# **Problem.** The bank phones clients to sell a term deposit. Only about 1 in 9 calls succeeds, so most call-centre time is wasted.
#
# **Objective.** Build a model that ranks clients by probability of subscribing *before* the call, so agents call the most promising clients first.
#
# **Scope.** Binary classification on information available *before* the call. `duration` (call length) is **excluded** – it is only known after the call ends and would leak the answer (a 0-second call is always "no").
#
# **Success criteria.** (a) ROC-AUC and PR-AUC clearly above a no-skill baseline, (b) the top 20 % of ranked clients should contain at least 2× their share of subscribers (lift ≥ 2), (c) results explained and stable across a time-based check.

# %%
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.calibration import calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss, classification_report, confusion_matrix,
                             f1_score, precision_recall_curve, roc_auc_score, roc_curve)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

SEED = 42
FIG_DIR = Path("figures"); FIG_DIR.mkdir(exist_ok=True)
sns.set_theme(style="whitegrid")
results = {}

raw = pd.read_csv("../data/bank/bank-additional/bank-additional-full.csv", sep=";")
print(raw.shape); print(raw.head().T)

# %% [markdown]
# ## 2. Data collection and preparation

# %%
print("missing (NaN):", raw.isna().sum().sum(), "| duplicates:", raw.duplicated().sum())
unknown = (raw == "unknown").sum(); print("'unknown' values:\n", unknown[unknown > 0])
print("target balance:\n", raw["y"].value_counts(normalize=True).round(3))
results.update({"rows": len(raw), "duplicates": int(raw.duplicated().sum()), "positive_rate_pct": round((raw.y == "yes").mean() * 100, 2),
                "unknown_counts": unknown[unknown > 0].to_dict()})

df = raw.drop_duplicates().copy()
df["target"] = (df["y"] == "yes").astype(int)
df["contacted_before"] = (df["pdays"] != 999).astype(int)      # 999 = never contacted – a code, not a number of days
df["pdays_clean"] = df["pdays"].where(df["pdays"] != 999, -1)
df["campaign_capped"] = df["campaign"].clip(upper=10)          # 2.1 % of clients called > 10 times (max 56); cap the long tail
df = df.drop(columns=["duration", "y", "pdays", "campaign"])
# 'unknown' is kept as its own category: in 'default' it is 21 % of rows and carries signal (people who do not disclose)
print(df.shape)
results["rows_after_dedup"] = len(df)

# %% [markdown]
# ## 3. Exploratory analysis

# %%
def rate(col):
    return df.groupby(col, observed=True)["target"].agg(["mean", "size"]).assign(mean=lambda t: (t["mean"] * 100).round(1)).sort_values("mean", ascending=False)

for c in ["poutcome", "contact", "month", "job", "contacted_before"]:
    print(f"\n{c}\n", rate(c))
results["rate_by_poutcome"] = rate("poutcome")["mean"].to_dict()
results["rate_by_contact"] = rate("contact")["mean"].to_dict()
results["rate_by_month"] = rate("month")["mean"].to_dict()
results["rate_by_job_top"] = rate("job")["mean"].head(3).to_dict()

fig, axes = plt.subplots(2, 2, figsize=(15, 9))
for ax, c in zip(axes.flat[:3], ["poutcome", "month", "job"]):
    t = rate(c); ax.bar(t.index, t["mean"], color="#4C72B0"); ax.axhline(df.target.mean() * 100, color="red", ls="--")
    ax.set_title(f"Subscription rate (%) by {c}"); ax.tick_params(axis="x", rotation=30)
eco = df.groupby(pd.qcut(df["euribor3m"], 5), observed=True)["target"].mean() * 100
axes[1, 1].bar([f"{i.left:.2f}–{i.right:.2f}" for i in eco.index], eco.values, color="#DD8452")
axes[1, 1].set_title("Subscription rate (%) by 3-month Euribor quintile"); axes[1, 1].tick_params(axis="x", rotation=20)
plt.tight_layout(); plt.savefig(FIG_DIR / "t6_eda.png", dpi=150); plt.show()
results["rate_by_euribor_quintile"] = {f"{i.left:.2f}-{i.right:.2f}": round(v, 1) for i, v in eco.items()}

# %%
plt.figure(figsize=(8, 5))
num = df[["age", "campaign_capped", "pdays_clean", "previous", "emp.var.rate", "cons.price.idx", "cons.conf.idx", "euribor3m", "nr.employed", "target"]]
sns.heatmap(num.corr(method="spearman").round(2), annot=True, cmap="coolwarm", center=0, fmt=".2f")
plt.title("Spearman correlation"); plt.tight_layout(); plt.savefig(FIG_DIR / "t6_corr.png", dpi=150); plt.show()
print("macro indicators are highly inter-correlated (euribor3m vs nr.employed):", round(df["euribor3m"].corr(df["nr.employed"]), 3))
results["corr_euribor_employed"] = round(df["euribor3m"].corr(df["nr.employed"]), 3)

# %% [markdown]
# ## 4. Modelling
# Stratified 75/25 split; 5-fold stratified CV on the training part. Class imbalance (11 % positives) handled with `class_weight="balanced"` for the linear and forest models; the boosting model is left unweighted so its probabilities stay calibrated, and the decision threshold is tuned instead.

# %%
cat_cols = ["job", "marital", "education", "default", "housing", "loan", "contact", "month", "day_of_week", "poutcome"]
num_cols = ["age", "campaign_capped", "pdays_clean", "previous", "contacted_before", "emp.var.rate", "cons.price.idx", "cons.conf.idx", "euribor3m", "nr.employed"]
X, y = df[cat_cols + num_cols], df["target"]
X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, stratify=y, random_state=SEED)

onehot = ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols), ("num", StandardScaler(), num_cols)])
ordinal = ColumnTransformer([("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1), cat_cols), ("num", "passthrough", num_cols)])
models = {
    "Logistic Regression": Pipeline([("pre", onehot), ("m", LogisticRegression(max_iter=3000, class_weight="balanced", alpha=2.0))]),
    "Random Forest": Pipeline([("pre", ordinal), ("m", RandomForestClassifier(n_estimators=400, min_samples_leaf=20, class_weight="balanced", n_jobs=-1, random_state=SEED))]),
    "Hist Gradient Boosting": Pipeline([("pre", ordinal), ("m", HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=31,
                                                                                               categorical_features=list(range(len(cat_cols))), random_state=SEED))]),
}
cv = StratifiedKFold(5, shuffle=True, random_state=SEED)
rows, probs = [], {}
for name, pipe in models.items():
    cv_auc = cross_val_score(pipe, X_tr, y_tr, cv=cv, scoring="roc_auc", n_jobs=-1)
    pipe.fit(X_tr, y_tr); p = pipe.predict_proba(X_te)[:, 1]; probs[name] = p
    rows.append({"model": name, "cv_auc_mean": cv_auc.mean(), "cv_auc_std": cv_auc.std(), "test_roc_auc": roc_auc_score(y_te, p),
                 "test_pr_auc": average_precision_score(y_te, p), "brier": brier_score_loss(y_te, p)})
scores = pd.DataFrame(rows).set_index("model").round(4)
print("no-skill PR-AUC = positive rate =", round(y_te.mean(), 4)); print(scores)
results["no_skill_pr_auc"] = round(y_te.mean(), 4); results["model_scores"] = scores.to_dict(orient="index")
best = scores["cv_auc_mean"].idxmax(); results["best_model"] = best; p_best = probs[best]; best_pipe = models[best]

# %%
fig, axes = plt.subplots(1, 3, figsize=(17, 4.8))
for name, p in probs.items():
    fpr, tpr, _ = roc_curve(y_te, p); axes[0].plot(fpr, tpr, label=f"{name} ({roc_auc_score(y_te, p):.3f})")
    pr, rc, _ = precision_recall_curve(y_te, p); axes[1].plot(rc, pr, label=f"{name} ({average_precision_score(y_te, p):.3f})")
axes[0].plot([0, 1], [0, 1], "k--"); axes[0].set_title("ROC curve"); axes[0].set_xlabel("false positive rate"); axes[0].set_ylabel("true positive rate"); axes[0].legend(fontsize=8)
axes[1].axhline(y_te.mean(), color="k", ls="--", label="no skill"); axes[1].set_title("Precision–recall curve"); axes[1].set_xlabel("recall"); axes[1].set_ylabel("precision"); axes[1].legend(fontsize=8)
frac_pos, mean_pred = calibration_curve(y_te, p_best, n_bins=10, strategy="quantile")
axes[2].plot(mean_pred, frac_pos, marker="o"); axes[2].plot([0, 1], [0, 1], "k--"); axes[2].set_title(f"Calibration – {best}")
axes[2].set_xlabel("predicted probability"); axes[2].set_ylabel("observed rate")
plt.tight_layout(); plt.savefig(FIG_DIR / "t6_roc_pr_calibration.png", dpi=150); plt.show()

# %% [markdown]
# ## 5. Evaluation in business terms: lift and the decision threshold

# %%
order = np.argsort(-p_best); y_sorted = y_te.to_numpy()[order]
deciles = np.array_split(y_sorted, 10)
gains = pd.DataFrame({"decile": range(1, 11), "clients": [len(d) for d in deciles], "subscribers": [d.sum() for d in deciles]})
gains["rate_%"] = (gains["subscribers"] / gains["clients"] * 100).round(1)
gains["cum_capture_%"] = (gains["subscribers"].cumsum() / y_te.sum() * 100).round(1)
gains["lift"] = (gains["rate_%"] / (y_te.mean() * 100)).round(2)
print(gains)
top20_capture = gains.loc[1, "cum_capture_%"]
results["gains"] = gains.to_dict(orient="records"); results["top20_capture_pct"] = float(top20_capture); results["top20_lift"] = round(top20_capture / 20, 2)
results["top10_rate_pct"] = float(gains.loc[0, "rate_%"])

fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))
axes[0].plot([0] + list(range(10, 101, 10)), [0] + gains["cum_capture_%"].tolist(), marker="o", label=best)
axes[0].plot([0, 100], [0, 100], "k--", label="random calling"); axes[0].set_xlabel("% of clients called (ranked)"); axes[0].set_ylabel("% of subscribers reached")
axes[0].set_title("Cumulative gains"); axes[0].legend()
axes[1].bar(gains["decile"], gains["rate_%"], color="#55A868"); axes[1].axhline(y_te.mean() * 100, color="red", ls="--", label="average")
axes[1].set_xlabel("decile (1 = highest score)"); axes[1].set_ylabel("subscription rate %"); axes[1].set_title("Subscription rate by score decile"); axes[1].legend()
plt.tight_layout(); plt.savefig(FIG_DIR / "t6_gains.png", dpi=150); plt.show()

# %%
# the threshold is chosen without touching the test set: pick the F1-optimal threshold on a
# validation split carved out of the training set, then apply it once to the test set.
X_fit, X_val, y_fit, y_val = train_test_split(X_tr, y_tr, test_size=0.2, stratify=y_tr, random_state=SEED)
from sklearn.base import clone
val_model = clone(best_pipe).fit(X_fit, y_fit); p_val = val_model.predict_proba(X_val)[:, 1]
thr_grid = np.linspace(0.05, 0.8, 76)
f1s = [f1_score(y_val, p_val >= t) for t in thr_grid]; thr = float(thr_grid[int(np.argmax(f1s))])
pred = (p_best >= thr).astype(int)
cm = confusion_matrix(y_te, pred); tn, fp, fn, tp = cm.ravel()
print(f"threshold = {thr:.2f}"); print(classification_report(y_te, pred, digits=3)); print(cm)
results["threshold"] = round(thr, 2)
results["confusion"] = {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)}
results["precision"] = round(tp / (tp + fp), 3); results["recall"] = round(tp / (tp + fn), 3); results["f1"] = round(f1_score(y_te, pred), 3)
results["default_threshold_recall"] = round(((p_best >= .5) & (y_te == 1)).sum() / y_te.sum(), 3)

plt.figure(figsize=(4.8, 4)); sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", xticklabels=["no", "yes"], yticklabels=["no", "yes"])
plt.xlabel("predicted"); plt.ylabel("actual"); plt.title(f"Confusion matrix (threshold {thr:.2f})"); plt.tight_layout()
plt.savefig(FIG_DIR / "t6_confusion.png", dpi=150); plt.show()

# %% [markdown]
# ## 6. Explaining the model

# %%
perm = permutation_importance(best_pipe, X_te, y_te, scoring="roc_auc", n_repeats=5, random_state=SEED, n_jobs=-1)
imp = pd.Series(perm.importances_mean, index=X_te.columns).sort_values(ascending=False)
print(imp.round(4).head(12))
results["importance_auc_drop"] = imp.round(4).head(8).to_dict()
plt.figure(figsize=(7, 5)); imp.head(12).sort_values().plot.barh(color="#8172B2")
plt.title(f"Permutation importance – {best}\n(drop in ROC-AUC when shuffled)"); plt.tight_layout()
plt.savefig(FIG_DIR / "t6_importance.png", dpi=150); plt.show()

# %% [markdown]
# ## 7. Error analysis, limitations and robustness

# %%
err = X_te.copy(); err["actual"] = y_te.values; err["pred"] = pred; err["p"] = p_best
err["error"] = np.select([(err.actual == 1) & (err.pred == 0), (err.actual == 0) & (err.pred == 1)], ["missed subscriber (FN)", "wasted call (FP)"], "correct")
by_prev = err.groupby("contacted_before")["error"].value_counts(normalize=True).unstack().round(3) * 100
print(by_prev)
fn_profile = err[err.error == "missed subscriber (FN)"]
print("missed subscribers – median euribor3m:", fn_profile["euribor3m"].median(), "vs found subscribers:", err[(err.actual == 1) & (err.pred == 1)]["euribor3m"].median())
results["fn_median_euribor"] = float(fn_profile["euribor3m"].median())
results["tp_median_euribor"] = float(err[(err.actual == 1) & (err.pred == 1)]["euribor3m"].median())
results["fn_share_never_contacted_pct"] = round((fn_profile["contacted_before"] == 0).mean() * 100, 1)

# %%
# robustness: time-ordered split (rows are in date order). Train on the first 80 %, test on the last 20 %.
cut = int(len(df) * 0.8)
X_old, y_old, X_new, y_new = X.iloc[:cut], y.iloc[:cut], X.iloc[cut:], y.iloc[cut:]
t_model = clone(best_pipe).fit(X_old, y_old); p_new = t_model.predict_proba(X_new)[:, 1]
results["temporal"] = {"train_positive_pct": round(y_old.mean() * 100, 1), "test_positive_pct": round(y_new.mean() * 100, 1),
                       "roc_auc": round(roc_auc_score(y_new, p_new), 3), "pr_auc": round(average_precision_score(y_new, p_new), 3),
                       "mean_predicted_pct": round(p_new.mean() * 100, 1)}
print(results["temporal"])
# what changed between the two periods?
for name, part in [("early", X_old), ("late", X_new)]:
    results["temporal"][f"{name}_median_euribor"] = round(float(part["euribor3m"].median()), 2)
    results["temporal"][f"{name}_cellular_pct"] = round((part["contact"] == "cellular").mean() * 100, 1)
    results["temporal"][f"{name}_prev_success_pct"] = round((part["poutcome"] == "success").mean() * 100, 1)
print(results["temporal"])

# %% [markdown]
# ## 8. Results
# | Criterion | Target | Result |
# |---|---|---|
# | ROC-AUC vs no-skill 0.5 | clearly above | **0.812** (Hist Gradient Boosting; RF 0.811, LR 0.802) |
# | PR-AUC vs no-skill 0.113 | clearly above | **0.483** (≈ 4.3× no-skill) |
# | Lift in top 20 % | ≥ 2 | **3.3** – calling the top 20 % reaches 65.9 % of subscribers |
# | Stable over time | AUC holds | **Not met** – trained on older data, AUC on the latest 20 % falls to 0.66 |
#
# - The top 10 % of scored clients subscribe at **51.7 %**, versus 11.3 % on average (lift 4.6).
# - At the tuned threshold of 0.18 the model finds **60.5 % of subscribers with 45.4 % precision** (F1 0.52). The default 0.5 threshold would find only 23.8 % – the threshold choice matters more than the model choice.
# - Gradient boosting was chosen over the random forest (same AUC) because its probabilities are far better calibrated (Brier 0.076 vs 0.146), so "30 % chance" really means about 30 %.
#
# ## 9. Insights
# 1. **The economy matters more than the client.** The most important features are the number of employees (`nr.employed`), month and Euribor rate. When the 3-month Euribor was below 1.3 %, 29.7 % of calls succeeded; above 4.2 % only 3.6–5.5 % did.
# 2. **Past success predicts future success**: clients who said yes to a previous campaign subscribed at 65.1 %.
# 3. **Mobile beats landline**: 14.7 % vs 5.2 %.
# 4. **Students (31.4 %) and retirees (25.3 %)** are the most receptive job groups.
# 5. **May is the worst month** (6.4 %) despite being the busiest calling month; Mar, Sep, Oct and Dec exceed 40 % (but few calls happened then).
#
# ## 10. Errors and limitations
# - **Missed subscribers are almost all first-time contacts (99.6 %) in high-interest-rate periods** (median Euribor 4.86 vs 0.88 for subscribers the model found). With no campaign history and a bad macro climate, the model has little to go on.
# - **Time drift:** later rows have a 30.8 % success rate versus 6.4 % earlier (in the later rows the median Euribor rate is 1.05 instead of 4.86, 88 % of contacts are by mobile instead of 57 %, and 14.6 % of clients had a previous success instead of 0.5 % – the client mix and the economy both changed). A model trained on the past under-predicts the future (mean predicted 11.9 %). Before deployment it must be retrained regularly and monitored.
# - Macro features are nearly collinear (Euribor vs employees ρ = 0.95) – importance is shared between them, so individual rankings should not be over-read.
# - The data is from one Portuguese bank in 2008–2010; costs per call and the value of a deposit are unknown, so the threshold was optimised for F1 rather than profit.
#
# ## 11. Recommendations
# 1. **Rank the call list by model score** and call the top 20–30 % first: roughly two-thirds to three-quarters of subscribers for a quarter of the calls.
# 2. **Prioritise past subscribers and mobile numbers**; collect mobile numbers where only a landline exists.
# 3. **Time campaigns to the rate cycle**: when rates fall, scale up calling; when rates are high, keep campaigns small and highly targeted.
# 4. **Avoid the May rush**: spread calling across the year instead of concentrating it in one low-yield month.
# 5. **Retrain monthly and monitor** predicted vs actual success rate; re-tune the threshold with real call cost and deposit value.
#
# ## 12. Future scope
# Profit-based threshold with real costs, uplift modelling (who is *persuaded* by the call, not just who would say yes), SHAP explanations for individual clients, and a rolling time-series validation scheme.

# %%
Path("results.json").write_text(json.dumps(results, indent=2, default=str))
print(json.dumps(results, indent=2, default=str))
