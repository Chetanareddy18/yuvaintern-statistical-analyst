-- Q1 districts and value by ocean proximity
SELECT ocean_proximity, COUNT(*) AS districts,
       ROUND(AVG(median_house_value)) AS avg_value,
       ROUND(AVG(median_income) * 10000) AS avg_income_usd
FROM housing GROUP BY ocean_proximity ORDER BY avg_value DESC;

-- Q2 income bands with CASE
SELECT CASE WHEN median_income < 3 THEN '1 low (<30k)'
            WHEN median_income < 6 THEN '2 middle (30-60k)'
            ELSE '3 high (60k+)' END AS income_group,
       COUNT(*) AS districts, ROUND(AVG(median_house_value)) AS avg_value,
       ROUND(100.0 * SUM(value_capped) / COUNT(*), 1) AS pct_at_cap
FROM housing GROUP BY income_group ORDER BY income_group;

-- Q3 top 5 most crowded districts (people per household)
SELECT ROUND(longitude, 2) AS lon, ROUND(latitude, 2) AS lat, population, households,
       ROUND(1.0 * population / households, 1) AS people_per_hh
FROM housing WHERE households >= 50 ORDER BY people_per_hh DESC LIMIT 5;

-- Q4 rank within region (window function)
SELECT ocean_proximity, ROUND(median_income, 2) AS income, median_house_value, rnk FROM (
  SELECT *, RANK() OVER (PARTITION BY ocean_proximity ORDER BY median_house_value DESC, median_income DESC) AS rnk
  FROM housing WHERE value_capped = 0)
WHERE rnk <= 2 ORDER BY ocean_proximity, rnk;

-- Q5 districts priced above their region's average (sub-query)
SELECT h.ocean_proximity, COUNT(*) AS above_avg_districts
FROM housing h
JOIN (SELECT ocean_proximity, AVG(median_house_value) AS avg_v FROM housing GROUP BY ocean_proximity) r
  ON h.ocean_proximity = r.ocean_proximity
WHERE h.median_house_value > r.avg_v GROUP BY h.ocean_proximity ORDER BY above_avg_districts DESC;

-- Q6 house age decade vs value
SELECT (housing_median_age / 10) * 10 AS age_decade, COUNT(*) AS districts, ROUND(AVG(median_house_value)) AS avg_value
FROM housing GROUP BY age_decade ORDER BY age_decade;