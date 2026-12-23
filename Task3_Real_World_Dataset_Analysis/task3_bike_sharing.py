# %% [markdown]
# # Task 3 – Real-World Dataset Analysis: Capital Bikeshare Demand (Washington DC, 2011–2012)
# **Source:** UCI Machine Learning Repository, *Bike Sharing Dataset* (Fanaee-T & Gama, 2013), id 275.
# Hourly rental counts from the Capital Bikeshare system joined with weather and holiday data – 17,379 hours over two years.
#
# **Business context.** A bike-share operator must have bikes and free docks in the right place at the right time.
# Knowing *when* demand rises and falls, and how much weather moves it, drives rebalancing trucks, maintenance windows and membership marketing.
#
# **Questions**
# 1. How did demand change between 2011 and 2012, and across seasons?
# 2. What does a typical day look like for members (registered) versus casual riders?
# 3. How strongly do temperature, humidity, wind and weather situation affect rentals?
# 4. What should the operator do with these findings?

# %%
import json
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats

FIG_DIR = Path("figures"); FIG_DIR.mkdir(exist_ok=True)
sns.set_theme(style="whitegrid")
results = {}

hour = pd.read_csv("../data/bike/hour.csv")
day = pd.read_csv("../data/bike/day.csv")
print(hour.shape, day.shape)
print(hour.head())

# %% [markdown]
# ## 1. Variables
# | Column | Meaning |
# |---|---|
# | dteday, yr, mnth, hr, weekday | date and time parts (yr 0 = 2011, 1 = 2012) |
# | season | 1 spring, 2 summer, 3 fall, 4 winter |
# | holiday, workingday | calendar flags |
# | weathersit | 1 clear, 2 mist/cloudy, 3 light rain/snow, 4 heavy rain/snow |
# | temp, atemp, hum, windspeed | **normalised** to 0–1 (divided by 41 °C, 50 °C, 100 %, 67 respectively) |
# | casual, registered, cnt | rentals by non-members, members and total (cnt = casual + registered) |

# %% [markdown]
# ## 2. Explore structure and quality

# %%
print(hour.dtypes)
print("missing values:", int(hour.isna().sum().sum()))
print("duplicate rows:", int(hour.duplicated().sum()))
print("cnt == casual + registered for every row:", bool((hour["cnt"] == hour["casual"] + hour["registered"]).all()))

expected_hours = len(pd.date_range("2011-01-01", "2012-12-31 23:00", freq="h"))
print(f"hours present {len(hour)} of {expected_hours} -> {expected_hours - len(hour)} hours missing from the log")
results["rows"] = len(hour); results["missing_hours"] = expected_hours - len(hour)
results["missing_values"] = int(hour.isna().sum().sum()); results["duplicates"] = int(hour.duplicated().sum())

# %% [markdown]
# ## 3. Clean and preprocess

# %%
df = hour.copy()
df["dteday"] = pd.to_datetime(df["dteday"])
df["timestamp"] = df["dteday"] + pd.to_timedelta(df["hr"], unit="h")
# de-normalise weather to real units
df["temp_c"] = df["temp"] * 41
df["feels_like_c"] = df["atemp"] * 50
df["humidity_pct"] = df["hum"] * 100
df["wind_kmh"] = df["windspeed"] * 67
df["year"] = df["yr"].map({0: 2011, 1: 2012})
df["season_name"] = df["season"].map({1: "spring", 2: "summer", 3: "fall", 4: "winter"})
df["weather"] = df["weathersit"].map({1: "clear", 2: "mist/cloudy", 3: "light rain/snow", 4: "heavy rain/snow"})
df["day_type"] = np.where(df["workingday"] == 1, "working day", "weekend/holiday")
for c in ["season_name", "weather", "day_type"]:
    df[c] = df[c].astype("category")

# data-quality checks
zero_hum = df.loc[df["humidity_pct"] == 0, "dteday"].dt.date.unique()
print("dates with humidity exactly 0 %:", zero_hum, "-> sensor error, set to NaN and interpolate")
results["zero_humidity_hours"] = int((df["humidity_pct"] == 0).sum())
df.loc[df["humidity_pct"] == 0, "humidity_pct"] = np.nan
df["humidity_pct"] = df["humidity_pct"].interpolate()

print("hours with wind exactly 0:", int((df["wind_kmh"] == 0).sum()), "(plausible calm hours or missing readings; kept, flagged)")
results["zero_wind_hours"] = int((df["wind_kmh"] == 0).sum())
df["wind_was_zero"] = (df["wind_kmh"] == 0).astype(int)
print("heavy rain/snow hours:", int((df["weathersit"] == 4).sum()), "-> merged into 'light rain/snow' as 'rain/snow' for analysis")
results["heavy_rain_hours"] = int((df["weathersit"] == 4).sum())
df["weather"] = df["weather"].cat.add_categories("rain/snow")
df.loc[df["weathersit"] >= 3, "weather"] = "rain/snow"
df["weather"] = df["weather"].cat.remove_unused_categories()

# outliers in demand: IQR within each hour-of-day (a busy 5 pm is not an outlier)
grp = df.groupby("hr")["cnt"]
q1, q3 = grp.transform(lambda s: s.quantile(.25)), grp.transform(lambda s: s.quantile(.75))
df["demand_outlier"] = ((df["cnt"] > q3 + 1.5 * (q3 - q1)) | (df["cnt"] < q1 - 1.5 * (q3 - q1))).astype(int)
print("hour-adjusted demand outliers:", int(df["demand_outlier"].sum()), "(kept – they are real busy/quiet hours)")
results["demand_outliers"] = int(df["demand_outlier"].sum())
df.to_csv("bike_hour_clean.csv", index=False)

# %% [markdown]
# ## 4. Exploratory data analysis
# ### 4.1 Growth and seasonality

# %%
yearly = df.groupby("year")["cnt"].agg(total="sum", mean_per_hour="mean").round(1)
yearly["registered_share_%"] = (df.groupby("year")["registered"].sum() / df.groupby("year")["cnt"].sum() * 100).round(1)
print(yearly)
growth = yearly.loc[2012, "total"] / yearly.loc[2011, "total"] - 1
print(f"year-on-year growth: {growth:.1%}")
results["total_2011"] = int(yearly.loc[2011, "total"]); results["total_2012"] = int(yearly.loc[2012, "total"])
results["yoy_growth_pct"] = round(growth * 100, 1)
results["registered_share_pct"] = round(df["registered"].sum() / df["cnt"].sum() * 100, 1)

season = df.groupby("season_name", observed=True)["cnt"].mean().round(1).sort_values()
print(season)
results["mean_hourly_by_season"] = season.to_dict()

monthly = df.set_index("timestamp")["cnt"].resample("MS").sum()
results["peak_month"] = monthly.idxmax().strftime("%b %Y"); results["peak_month_total"] = int(monthly.max())
results["low_month"] = monthly.idxmin().strftime("%b %Y"); results["low_month_total"] = int(monthly.min())

fig, ax = plt.subplots(figsize=(11, 4))
daily = df.groupby("dteday")["cnt"].sum()
ax.plot(daily.index, daily.values, alpha=0.35, label="daily rentals")
ax.plot(daily.rolling(30, center=True).mean(), color="crimson", lw=2, label="30-day average")
ax.set_title("Daily rentals, 2011–2012"); ax.set_ylabel("rentals per day"); ax.legend()
plt.tight_layout(); plt.savefig(FIG_DIR / "t3_daily_trend.png", dpi=150); plt.show()

# %% [markdown]
# ### 4.2 A typical day: members vs casual riders

# %%
profile = df.groupby(["day_type", "hr"], observed=True)[["casual", "registered"]].mean().reset_index()
fig, axes = plt.subplots(1, 2, figsize=(13, 4.2), sharey=True)
for ax, (dt, g) in zip(axes, profile.groupby("day_type", observed=True)):
    ax.plot(g["hr"], g["registered"], marker="o", label="registered (members)")
    ax.plot(g["hr"], g["casual"], marker="s", label="casual")
    ax.set_title(f"Average rentals by hour – {dt}"); ax.set_xlabel("hour of day"); ax.set_xticks(range(0, 24, 2))
axes[0].set_ylabel("mean rentals per hour"); axes[0].legend()
plt.tight_layout(); plt.savefig(FIG_DIR / "t3_hourly_profile.png", dpi=150); plt.show()

wd = df[df["workingday"] == 1].groupby("hr")["cnt"].mean()
we = df[df["workingday"] == 0].groupby("hr")["cnt"].mean()
print("working-day peaks:", wd.nlargest(3).round(0).to_dict()); print("weekend peaks:", we.nlargest(3).round(0).to_dict())
results["workday_peak_hours"] = {int(k): round(v) for k, v in wd.nlargest(2).items()}
results["weekend_peak_hours"] = {int(k): round(v) for k, v in we.nlargest(2).items()}
results["quietest_hour_mean"] = round(df.groupby("hr")["cnt"].mean().min(), 1)
results["quietest_hour"] = int(df.groupby("hr")["cnt"].mean().idxmin())
casual_share = df.groupby("day_type", observed=True).apply(lambda g: g["casual"].sum() / g["cnt"].sum() * 100, include_groups=False).round(1)
print("casual share of rentals:", casual_share.to_dict())
results["casual_share_pct"] = casual_share.to_dict()

# %%
pivot = df.pivot_table(values="cnt", index="weekday", columns="hr", aggfunc="mean")
pivot.index = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
plt.figure(figsize=(13, 3.8)); sns.heatmap(pivot, cmap="YlOrRd", cbar_kws={"label": "mean rentals"})
plt.title("Mean rentals by weekday and hour"); plt.xlabel("hour"); plt.tight_layout()
plt.savefig(FIG_DIR / "t3_weekday_hour_heatmap.png", dpi=150); plt.show()

# %% [markdown]
# ### 4.3 Weather

# %%
fig, axes = plt.subplots(1, 3, figsize=(16, 4.2))
sns.boxplot(data=df, x="weather", y="cnt", ax=axes[0], order=["clear", "mist/cloudy", "rain/snow"])
axes[0].set_title("Hourly rentals by weather")
tb = df.assign(temp_band=pd.cut(df["temp_c"], bins=range(-10, 45, 5))).groupby("temp_band", observed=True)["cnt"].mean()
axes[1].bar([str(i) for i in tb.index], tb.values, color="#DD8452"); axes[1].tick_params(axis="x", rotation=45)
axes[1].set_title("Mean hourly rentals by temperature (°C)")
sns.scatterplot(data=day.assign(temp_c=day.temp * 41), x="temp_c", y="cnt", hue=day["yr"].map({0: 2011, 1: 2012}), ax=axes[2], alpha=.7)
axes[2].set_title("Daily rentals vs temperature"); axes[2].set_xlabel("temp °C")
plt.tight_layout(); plt.savefig(FIG_DIR / "t3_weather.png", dpi=150); plt.show()
results["mean_by_temp_band"] = {str(k): round(v, 1) for k, v in tb.items()}

# %%
w = df.groupby("weather", observed=True)["cnt"].mean()
results["mean_by_weather"] = w.round(1).to_dict()
results["rain_drop_pct"] = round((1 - w["rain/snow"] / w["clear"]) * 100, 1)
print(w.round(1), f"rain/snow lowers mean hourly rentals by {results['rain_drop_pct']}% vs clear")
# same hour-of-day comparison to remove the "rain happens at night" confound
same_hour = df[df.hr.between(7, 19)].groupby("weather", observed=True)["cnt"].mean()
results["rain_drop_daytime_pct"] = round((1 - same_hour["rain/snow"] / same_hour["clear"]) * 100, 1)
print("daytime only (7–19h):", same_hour.round(1).to_dict())

kw = stats.kruskal(*[g["cnt"] for _, g in df.groupby("weather", observed=True)])
print("Kruskal-Wallis across weather groups:", kw)
results["kruskal_weather_p"] = float(f"{kw.pvalue:.2e}")

corr = day.assign(temp_c=day.temp * 41, humidity=day.hum * 100, wind=day.windspeed * 67)[["cnt", "temp_c", "humidity", "wind", "casual", "registered"]].corr(method="spearman").round(2)
print(corr)
results["spearman_daily_cnt"] = corr["cnt"].drop("cnt").to_dict()
plt.figure(figsize=(6, 4.6)); sns.heatmap(corr, annot=True, cmap="coolwarm", center=0)
plt.title("Spearman correlation (daily data)"); plt.tight_layout(); plt.savefig(FIG_DIR / "t3_correlation.png", dpi=150); plt.show()

# %% [markdown]
# ### 4.4 Distribution of hourly demand

# %%
print("skew of hourly cnt:", round(df["cnt"].skew(), 2), "| median", df["cnt"].median(), "| mean", round(df["cnt"].mean(), 1))
results["cnt_skew"] = round(df["cnt"].skew(), 2); results["cnt_median"] = float(df["cnt"].median()); results["cnt_mean"] = round(df["cnt"].mean(), 1)
fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
sns.histplot(df["cnt"], bins=50, ax=axes[0]); axes[0].set_title("Hourly rentals (right-skewed)")
sns.histplot(np.log1p(df["cnt"]), bins=50, ax=axes[1], color="green"); axes[1].set_title("log(1 + rentals)")
plt.tight_layout(); plt.savefig(FIG_DIR / "t3_distribution.png", dpi=150); plt.show()

# working day vs weekend total daily rentals
t = stats.mannwhitneyu(day.loc[day.workingday == 1, "cnt"], day.loc[day.workingday == 0, "cnt"])
results["daily_mean_workday"] = round(day.loc[day.workingday == 1, "cnt"].mean()); results["daily_mean_weekend"] = round(day.loc[day.workingday == 0, "cnt"].mean())
results["workday_vs_weekend_p"] = round(t.pvalue, 3)
print(results["daily_mean_workday"], results["daily_mean_weekend"], t)

# %% [markdown]
# ## 5. Key findings
# 1. **Fast growth.** Rentals rose from 1.24 million (2011) to 2.05 million (2012), +64.9 %. The best month was Sep 2012 (218,573) and the worst Jan 2011 (38,189).
# 2. **Members carry the system.** Registered riders made 81.2 % of all rentals. Casual riders are 13.2 % of rentals on working days but 31.7 % on weekends/holidays.
# 3. **Two different daily shapes.** Working days have commuter peaks at 08:00 (~477/h) and 17:00–18:00 (~525 and ~492/h). Weekends have one broad midday hump (12:00–14:00, ~365–373/h). 04:00 is the quietest hour (~6/h).
# 4. **Temperature is the strongest weather driver** (Spearman ρ = 0.62 with daily rentals). Mean hourly demand climbs from ~49 at 0–5 °C to ~330 at 30–35 °C and dips slightly above 35 °C.
# 5. **Rain or snow cuts demand by about 46 %** versus clear hours (47.5 % if only daytime hours are compared, so this is not just "rain falls at night"). The difference between weather groups is highly significant (Kruskal-Wallis p ≈ 6e-87).
# 6. **Working days and weekends have similar daily totals** (4,585 vs 4,330, Mann-Whitney p = 0.12): the *timing* differs, not the volume.
# 7. **Season codes:** the dataset's "spring" (season 1) covers late Dec–mid Mar, so it is really the coldest part of the year – which is why it is the weakest season (111/h).
#
# **Data-quality notes:** 165 hours are absent from the log (system outages), 22 humidity readings of exactly 0 % on 10 Mar 2011 were sensor errors and were interpolated, 2,180 zero wind readings were kept but flagged.
#
# ## 6. Recommendations
# - **Rebalance before the peaks**: move bikes to residential stations before 07:00 and to business districts before 16:00 on working days.
# - **Schedule maintenance 01:00–05:00 and in Jan–Feb**, when demand is lowest.
# - **Convert casual riders**: weekend casual riders are almost a third of weekend rentals – offer weekend-to-membership deals at tourist stations.
# - **Use the weather forecast** in daily fleet planning: plan for roughly half the usual demand on rainy days and more bikes on warm days.
# - **Limitations**: one city, two years, no station-level data; correlations are not causal and the 2012 growth may partly come from the system adding stations, which this data cannot separate out.

# %%
Path("results.json").write_text(json.dumps(results, indent=2, default=str))
print(json.dumps(results, indent=2, default=str))
