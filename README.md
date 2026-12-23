# Statistical Analyst Internship – YuvaIntern

Work for the six tasks and the end-to-end project of the YuvaIntern **Statistical Analyst** virtual internship (16 Dec 2026 – 10 Feb 2027) by **Palla Chetana Reddy**.

Every task has an executed Jupyter notebook (code, output and charts), the same code as a plain Python script, a `results.json` holding every number quoted in the report, and the charts in `figures/`.

| # | Task | Dataset | What it shows | Folder |
|---|------|---------|---------------|--------|
| 1 | Data Science Fundamentals Assessment | Restaurant tips (244 bills) | Python basics, statistics written by hand and checked against NumPy, probability, data types | [Task1_Data_Science_Fundamentals](Task1_Data_Science_Fundamentals) |
| 2 | Hands-On Data Lab Implementation | Titanic (891 passengers) | Environment setup, Pandas/NumPy, cleaning decisions, 9 chart types, chi-square tests | [Task2_Hands_On_Data_Lab](Task2_Hands_On_Data_Lab) |
| 3 | Real-World Dataset Analysis | UCI Bike Sharing, Washington DC (17,379 hours) | Data-quality fixes, demand patterns, weather effects, recommendations | [Task3_Real_World_Dataset_Analysis](Task3_Real_World_Dataset_Analysis) |
| 4 | Data Science Tool Mastery | California Housing (20,640 districts) | scikit-learn pipelines and 4 models, 6 SQL queries, interactive Plotly dashboard | [Task4_Tool_Mastery_Project](Task4_Tool_Mastery_Project) |
| 5 | Analytics Report & Insights | IBM Telco Customer Churn (7,043 customers) | KPIs, segments, revenue at risk, odds ratios, prioritised recommendations | [Task5_Analytics_Report_and_Insights](Task5_Analytics_Report_and_Insights) |
| 6 | Final Capstone Project | UCI Bank Marketing (41,188 calls) | End-to-end classifier, lift/gains, threshold tuning, error analysis, time-drift check, slide deck | [Task6_Capstone_Project](Task6_Capstone_Project) |
| Project | Finance Root-Cause Analysis (Project path) | Simulated wealth-management firm (~967k rows, 5 sources) | Pre-registered hypotheses, statistical tests, driver tree explaining 96.8 % of the decline, early warning 16 weeks ahead, 2-page memo | [Project_Finance_Root_Cause_Analysis](Project_Finance_Root_Cause_Analysis) |

## Main results

- **Task 3:** rentals grew 64.9 % from 2011 to 2012; rain or snow cuts hourly demand by about 46 %; working days have commuter peaks at 08:00 and 17:00–18:00.
- **Task 4:** Hist Gradient Boosting predicts house value with test RMSE $39.4k (R² 0.833), against $96.4k for a predict-the-mean baseline.
- **Task 5:** 26.5 % churn costs 30.5 % of monthly revenue; one segment (month-to-month + fiber + no security/support) is 21.6 % of customers but 49.5 % of churners.
- **Task 6:** ROC-AUC 0.812 without the leaky `duration` column; calling the top 20 % of ranked clients reaches 65.9 % of subscribers (lift 3.3). A time-ordered check drops AUC to 0.66, so the model needs regular retraining.

## How to run

```bash
git clone https://github.com/Chetanareddy18/yuvaintern-statistical-analyst.git
cd yuvaintern-statistical-analyst
python -m venv venv
venv\Scripts\activate            # Windows  (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
jupyter notebook                 # open any TaskN notebook and choose Run All
```

To rebuild a notebook from its script: `python tools/build_notebook.py <task folder>/<script>.py <task folder>/<notebook>.ipynb`.
Every random step uses seed 42, so results are reproducible.

## Repository layout

```
data/                 raw public datasets (sources below)
TaskN_.../            notebook, script, results.json, figures/, task outputs
tools/                notebook builder, report builder, slide-deck builder
requirements.txt      exact library versions
```

## Data sources

- Tips – Bryant & Smith (1995), via [seaborn-data](https://github.com/mwaskom/seaborn-data)
- Titanic – Kaggle training set, via [seaborn-data](https://github.com/mwaskom/seaborn-data)
- Bike Sharing – Fanaee-T & Gama (2013), [UCI ML Repository #275](https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset)
- California Housing – Pace & Barry (1997), via [ageron/handson-ml2](https://github.com/ageron/handson-ml2)
- Telco Customer Churn – [IBM sample data](https://github.com/IBM/telco-customer-churn-on-icp4d)
- Bank Marketing – Moro, Cortez & Rita (2014), [UCI ML Repository #222](https://archive.ics.uci.edu/dataset/222/bank+marketing)

All datasets are public and used for learning purposes.
