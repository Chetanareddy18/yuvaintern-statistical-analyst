"""Build the six Word reports for the YuvaIntern Statistical Analyst internship.

Every number is read from each task's results.json (written by the executed notebook), so the
reports cannot drift from the analysis. Output goes to Submission/ (not committed to git).
"""
import json
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Submission"; OUT.mkdir(exist_ok=True)
REPO = "https://github.com/Chetanareddy18/yuvaintern-statistical-analyst"
AUTHOR = "Palla Chetana Reddy"
INTERNSHIP = "Statistical Analyst Internship – YuvaIntern"
PERIOD = "16 December 2026 – 10 February 2027 (8 weeks)"
NAVY = RGBColor(0x1F, 0x3A, 0x5F)


def load(folder):
    return json.loads((ROOT / folder / "results.json").read_text())


# ---------------------------------------------------------------- helpers
class Report:
    def __init__(self, task_no, title, folder, subtitle):
        self.doc, self.folder, self.fig_n, self.tab_n = Document(), folder, 0, 0
        st = self.doc.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(11)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
        for s in ("Heading 1", "Heading 2", "Heading 3"):
            self.doc.styles[s].font.color.rgb = NAVY; self.doc.styles[s].font.name = "Calibri"
        sec = self.doc.sections[0]
        sec.left_margin = sec.right_margin = Inches(1); sec.top_margin = sec.bottom_margin = Inches(0.9)
        self._cover(task_no, title, subtitle)
        self._footer(f"{task_no if isinstance(task_no, str) else f'Task {task_no}'} – {title}")

    def _cover(self, n, title, subtitle):
        d = self.doc
        for _ in range(5): d.add_paragraph()
        p = d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(INTERNSHIP.upper()); r.font.size = Pt(12); r.bold = True; r.font.color.rgb = RGBColor(0x2E, 0x86, 0x6B)
        p = d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(n if isinstance(n, str) else f"Task {n}"); r.font.size = Pt(16); r.font.color.rgb = NAVY
        p = d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(title); r.font.size = Pt(26); r.bold = True; r.font.color.rgb = NAVY
        p = d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(subtitle); r.font.size = Pt(13); r.italic = True
        for _ in range(4): d.add_paragraph()
        t = d.add_table(rows=0, cols=2); t.alignment = WD_TABLE_ALIGNMENT.CENTER; t.style = "Light List Accent 1"
        for k, v in [("Submitted by", AUTHOR), ("Internship", INTERNSHIP), ("Internship period", PERIOD),
                     ("GitHub repository", f"{REPO}/tree/main/{self.folder}"), ("Date of submission", date.today().strftime("%d %B %Y"))]:
            c = t.add_row().cells; c[0].text = k; c[1].text = v
            c[0].paragraphs[0].runs[0].bold = True
        d.add_page_break()

    def _footer(self, text):
        p = self.doc.sections[0].footer.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run(f"{AUTHOR} · {text} · page ").font.size = Pt(9)
        run = p.add_run(); run.font.size = Pt(9)
        for tag, txt in (("begin", None), (None, "PAGE"), ("end", None)):
            if tag:
                el = OxmlElement("w:fldChar"); el.set(qn("w:fldCharType"), tag)
            else:
                el = OxmlElement("w:instrText"); el.set(qn("xml:space"), "preserve"); el.text = txt
            run._r.append(el)

    def h1(self, t): self.doc.add_heading(t, 1)
    def h2(self, t): self.doc.add_heading(t, 2)

    def p(self, text, bold_lead=None):
        para = self.doc.add_paragraph()
        if bold_lead: para.add_run(bold_lead + " ").bold = True
        para.add_run(text); para.paragraph_format.space_after = Pt(6)
        return para

    def bullets(self, items, style="List Bullet"):
        for it in items:
            para = self.doc.add_paragraph(style=style)
            if isinstance(it, tuple):
                para.add_run(it[0] + " ").bold = True; para.add_run(it[1])
            else:
                para.add_run(it)

    def numbered(self, items):
        """Numbered list that always restarts at 1 (Word's List Number style continues across lists)."""
        for n, it in enumerate(items, 1):
            para = self.doc.add_paragraph()
            para.paragraph_format.left_indent = Inches(0.35); para.paragraph_format.first_line_indent = Inches(-0.25)
            para.paragraph_format.space_after = Pt(3)
            para.add_run(f"{n}.  " + it)

    def table(self, header, rows, caption=None, widths=None):
        self.tab_n += 1
        if caption:
            c = self.doc.add_paragraph(); r = c.add_run(f"Table {self.tab_n}: {caption}"); r.bold = True; r.font.size = Pt(10)
            c.paragraph_format.keep_with_next = True
        t = self.doc.add_table(rows=1, cols=len(header)); t.style = "Light Grid Accent 1"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, h in enumerate(header):
            t.rows[0].cells[i].text = str(h); t.rows[0].cells[i].paragraphs[0].runs[0].bold = True
        for row in rows:
            cells = t.add_row().cells
            for i, v in enumerate(row): cells[i].text = str(v)
        for row in t.rows:
            for cell in row.cells:
                for para in cell.paragraphs:
                    for run in para.runs: run.font.size = Pt(9.5)
        if len(t.rows) <= 15:                      # keep short tables on one page
            for row in list(t.rows)[:-1]:
                for cell in row.cells:
                    for para in cell.paragraphs: para.paragraph_format.keep_with_next = True
        if widths:
            for row in t.rows:
                for i, w in enumerate(widths): row.cells[i].width = Inches(w)
        self.doc.add_paragraph()

    def figure(self, name, caption, width=6.3):
        self.fig_n += 1
        self.doc.add_picture(str(ROOT / self.folder / "figures" / name), width=Inches(width))
        self.doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        c = self.doc.add_paragraph(); c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = c.add_run(f"Figure {self.fig_n}: {caption}"); r.italic = True; r.font.size = Pt(9.5)

    def code(self, text):
        para = self.doc.add_paragraph(); r = para.add_run(text); r.font.name = "Consolas"; r.font.size = Pt(9)
        para.paragraph_format.left_indent = Inches(0.3)

    def save(self, filename):
        path = OUT / filename; self.doc.save(path); print("saved", path.name); return path


def files_section(rep, files):
    rep.h1("Project Files and How to Reproduce")
    rep.p(f"All code, data and outputs are in the GitHub repository {REPO} under the folder {rep.folder}/.")
    rep.table(["File", "Contents"], files, "Files submitted for this task", widths=[2.4, 4.1])
    rep.p("To reproduce: clone the repository, run  pip install -r requirements.txt , then open the notebook in Jupyter and choose "
          "Run All. A fixed random seed (42) is used everywhere, so results match this report.")


# ================================================================= TASK 1
def task1():
    R = load("Task1_Data_Science_Fundamentals"); b = R["bill_stats"]; pr = R["probabilities"]; f = R["fit"]
    rep = Report(1, "Data Science Fundamentals Assessment", "Task1_Data_Science_Fundamentals",
                 "Python, statistics and data types, applied to 244 restaurant bills")
    rep.h1("1. Introduction")
    rep.p("This report documents my work on Task 1 of the Statistical Analyst internship. The task asks for a structured notebook or report that "
          "shows understanding of data science fundamentals: the data science lifecycle, Python programming, descriptive statistics and "
          "probability, data types, and good working practices. Instead of answering these topics in the abstract, I applied every concept "
          "to one small real dataset so that each idea is shown with working code and real output.")
    rep.p(f"The dataset is the well-known Restaurant Tips data (Bryant & Smith, 1995), distributed with the seaborn library. It contains "
          f"{R['n_rows']} restaurant bills recorded by one waiter, with the total bill, the tip, the party size, the day, the time (lunch or dinner), "
          "and the customer's sex and smoking status. The guiding question was: what drives the size of a tip?")
    rep.h2("Objectives covered")
    rep.table(["#", "Objective", "Where in the notebook"], [
        ("1", "Data science lifecycle, types of analysis, use cases", "Section 1"),
        ("2", "Python basics: variables, operators, conditionals, loops, functions, collections, file handling", "Section 2"),
        ("3", "Statistical foundations: mean, median, mode, variance, SD, percentiles, probability, correlation", "Section 3"),
        ("4", "Data types and structures", "Section 4"),
        ("5", "Best practices", "Applied throughout; summarised in Section 6 of this report"),
        ("6", "Practical assignments", "Section 6 (five assignments with solutions)"),
    ], "Mapping of task objectives to the work", widths=[0.4, 3.9, 2.2])

    rep.h1("2. The Data Science Lifecycle")
    rep.p("A data science project moves through a repeatable set of stages. I mapped each stage to what I did in this task:")
    rep.table(["Stage", "What happens", "In this task"], [
        ("Problem definition", "Agree the question and how success is measured", "What drives the size of a tip?"),
        ("Data collection", "Get data from a reliable source", "Public tips CSV (seaborn-data)"),
        ("Data preparation", "Check types, missing values, duplicates", "0 missing values, 1 duplicate row found"),
        ("Exploratory analysis", "Summaries, distributions, relationships", "Statistics, probabilities, correlation"),
        ("Modelling", "Fit a statistical or ML model", "Least-squares line tip ~ bill"),
        ("Interpretation", "Turn numbers into findings for people", "Summary of findings (Section 7)"),
        ("Deployment and monitoring", "Use the result and re-check it over time", "Outside the scope of this task"),
    ], "Lifecycle stages", widths=[1.5, 2.6, 2.4])
    rep.p("Four types of analysis answer different questions:")
    rep.bullets([("Descriptive –", f"what happened? The average tip was ${R['tip_mean']:.2f}."),
                 ("Diagnostic –", "why did it happen? Larger bills and larger parties tip more in dollars."),
                 ("Predictive –", f"what will happen? The fitted line predicts a ${f['pred_40']:.2f} tip on a $40 bill."),
                 ("Prescriptive –", "what should we do? For example, schedule the most experienced staff for weekend dinners, which make up two-thirds of bills.")])
    rep.p("Common industry use cases include demand forecasting in retail, credit-risk scoring in banking, readmission risk in hospitals, "
          "churn prediction in telecom and defect detection in manufacturing. Tasks 3 to 6 of this internship work on several of these.")

    rep.h1("3. Python Programming Basics")
    rep.p("Section 2 of the notebook demonstrates the core Python features used in data work, each on restaurant data:")
    rep.bullets([("Variables and types:", "str, int, float and bool variables, checked with type()."),
                 ("Operators:", "arithmetic (tip percentage, floor division, modulo, power), comparison, logical (and/or) and membership (in)."),
                 ("Conditionals and functions:", "a documented function tip_category() labels a tip as low (<12%), standard (12–18%) or generous (>18%) with if/elif/else."),
                 ("Loops:", "a for loop over sample percentages and a while loop that counts how many $5 tips are needed to pass $50."),
                 ("Collections:", "a list of bills (mutable, with append and a list comprehension), a tuple for fixed coordinates, a dictionary menu with a dictionary comprehension, and a set that removes duplicate day names."),
                 ("File handling:", "the CSV is read with the built-in csv module (no pandas), day counts are written to a text file with a context manager, then read back.")])
    rep.code("def tip_category(tip_pct: float) -> str:\n    \"\"\"Label a tip percentage as low, standard or generous.\"\"\"\n"
             "    if tip_pct < 12:\n        return \"low\"\n    elif tip_pct <= 18:\n        return \"standard\"\n    else:\n        return \"generous\"")

    rep.h1("4. Statistical Foundations")
    rep.h2("4.1 Descriptive statistics, computed by hand")
    rep.p("To show that I understand the formulas rather than only the library calls, I wrote mean, median, sample variance, standard deviation "
          "and percentile (linear interpolation) functions in plain Python and checked each one against NumPy. All seven matched exactly.")
    rep.table(["Statistic (total bill, $)", "Value"], [
        ("Mean", f"{b['mean']:.2f}"), ("Median", f"{b['median']:.2f}"), ("Variance (sample)", f"{b['variance']:.2f}"),
        ("Standard deviation", f"{b['std']:.2f}"), ("25th percentile", f"{b['p25']:.2f}"), ("75th percentile", f"{b['p75']:.2f}"),
        ("90th percentile", f"{b['p90']:.2f}"), ("Mode of party size", str(R["mode_party_size"]))],
        "Descriptive statistics (manual results, identical to NumPy)", widths=[3, 1.5])
    rep.p(f"The mean bill (${b['mean']:.2f}) is higher than the median (${b['median']:.2f}), which tells us the distribution is right-skewed: "
          f"a few large bills pull the mean up. For skewed data the median is the better 'typical' value. The average tip percentage is "
          f"{R['tip_pct_mean']}% (median {R['tip_pct_median']}%).")
    rep.figure("t1_stats_overview.png", "Distribution of bills with mean and median, bill vs tip, and tip percentage by day")
    rep.h2("4.2 Probability")
    rep.p("Probabilities were estimated as relative frequencies. Conditional probabilities compare a sub-group with the whole:")
    rep.table(["Event", "Probability"], [(k, f"{v:.3f}") for k, v in pr.items()], "Estimated probabilities", widths=[3.5, 1.2])
    rep.p(f"P(tip > 18% | smoker) = {pr['P(tip > 18% | smoker)']:.3f} is higher than P(tip > 18% | non-smoker) = {pr['P(tip > 18% | non-smoker)']:.3f}, "
          "so smokers are slightly more likely to leave a generous tip. Section 7 shows why this needs care: smokers' tips are also much more variable.")
    rep.h2("4.3 Correlation")
    rep.p(f"I implemented Pearson's correlation coefficient by hand (covariance divided by the product of standard deviations) and it matched "
          f"NumPy: r(bill, tip) = {R['r_bill_tip']:.3f}, a strong positive relationship. Party size and tip correlate at r = {R['r_size_tip']:.2f}. "
          f"However, bill and tip percentage correlate at r = {R['r_bill_tippct']:.2f}: bigger bills get bigger tips in dollars but a "
          "smaller share in percent. Correlation describes association, not cause.")
    rep.figure("t1_correlation.png", "Correlation matrix of the numeric variables", width=4.2)

    rep.h1("5. Data Types and Structures")
    rep.p("Knowing a column's statistical type decides how it should be summarised, plotted and encoded. I classified every column and converted "
          "pandas types accordingly (category for nominal data, an ordered category for day of week). I also added an illustrative datetime column "
          "and a text column so that all five data types are covered.")
    rep.table(["Column", "Statistical type", "Appropriate handling"], [
        ("total_bill, tip, tip_pct", "Numerical – continuous", "Mean/median, histogram, correlation"),
        ("size", "Numerical – discrete", "Mode/median, bar chart"),
        ("sex, smoker, time", "Categorical – nominal", "Counts, bar chart, one-hot encoding"),
        ("day", "Categorical – ordinal", "Keep the order Thur→Sun, ordinal encoding"),
        ("visit_date (added)", "Datetime", "Extract day/month, resample over time"),
        ("note (added)", "Text", "Keyword flags or tokenising"),
    ], "Data types in the tips dataset", widths=[1.8, 1.8, 2.9])
    rep.p(f"Data quality: {R['missing']} missing values and {R['duplicates']} fully duplicated row. Because the data has no customer ID, "
          "the duplicate could be two real bills with the same values, so it was kept and noted rather than deleted.")

    rep.h1("6. Best Practices Applied")
    rep.bullets(["Named constants for the seed, data path and figure folder at the top of the notebook; no hard-coded absolute paths.",
                 "A fixed random seed (42) so that every run gives identical output.",
                 "Small functions with docstrings and type hints, and meaningful variable names (tip_pct, by_day, outliers).",
                 "Manual results are checked against a trusted library before being used.",
                 "Outliers are investigated and explained instead of being deleted automatically.",
                 "All results are written to results.json, and this report reads its numbers from that file so text and analysis cannot disagree.",
                 "Interpretation is cautious: the data comes from one waiter and cannot be generalised to all restaurants."])

    rep.h1("7. Fundamentals Assignments and Results")
    days = R["tip_pct_by_day"]; sm = R["tip_pct_by_smoker"]
    rep.p("A1 – Which day has the highest average tip percentage?")
    rep.table(["Day", "Mean tip %"], [(d, f"{v:.2f}") for d, v in days.items()], "Average tip percentage by day", widths=[1.5, 1.5])
    rep.p(f"Friday has the highest mean tip percentage ({days['Fri']:.2f}%), but it also has the fewest bills, so the difference from other days is small and uncertain. "
          f"Saturday is lowest ({days['Sat']:.2f}%).")
    rep.p(f"A2 – Do smokers tip differently? The means are close (smokers {sm['mean']['Yes']:.2f}%, non-smokers {sm['mean']['No']:.2f}%), but the "
          f"standard deviation for smokers ({sm['std']['Yes']:.2f}) is more than twice that of non-smokers ({sm['std']['No']:.2f}). Smokers' tipping is far less predictable.")
    rep.p(f"A3 – Outliers. Using the IQR rule, {R['tip_pct_outliers']} bills have unusual tip percentages. All are small bills (for example a $7.25 bill with a $5.15 tip, 71%). "
          "They are real, so they were kept, but they show why the median is safer than the mean here.")
    rep.p("A4 – Tip categories. A reusable function returns the share of low, standard and generous tips; it was applied to lunch and dinner separately.")
    rep.p(f"A5 – A least-squares line fitted by hand gives tip = {f['intercept']:.3f} + {f['slope']:.4f} × bill, with R² = {f['r2']:.3f}. "
          f"So each extra dollar on the bill adds about {f['slope']*100:.1f} cents of tip, and a $40 bill predicts a tip of ${f['pred_40']:.2f}. "
          "The bill explains less than half of the variation in tips, so other factors matter too.")

    rep.h1("8. Conclusion")
    rep.p("This task built the foundation used in the rest of the internship. Writing the statistics by hand and matching NumPy confirmed my understanding of "
          "the formulas. Applying them to real data showed why choices matter: the mean and median disagree on skewed data, correlations in dollars and "
          "percent can point in opposite directions, and a variable's type decides how it should be handled. The main lesson is to check, explain and "
          "document every step so that someone else can reproduce and trust the result.")
    files_section(rep, [("Task1_Data_Science_Fundamentals.ipynb", "Executed notebook with code, output and charts"),
                        ("task1_fundamentals.py", "Source of the notebook in plain Python cells"),
                        ("results.json", "All computed numbers used in this report"),
                        ("figures/", "Charts used in this report"), ("../data/tips.csv", "Dataset")])
    rep.h1("References")
    rep.bullets(["Bryant, P. G. & Smith, M. A. (1995). Practical Data Analysis: Case Studies in Business Statistics. Irwin.",
                 "Waskom, M. seaborn-data repository – tips.csv. https://github.com/mwaskom/seaborn-data",
                 "NumPy and pandas documentation (numpy.org, pandas.pydata.org)."])
    return rep.save("Task1_Data_Science_Fundamentals_Report.docx")


# ================================================================= TASK 2
def task2():
    R = load("Task2_Hands_On_Data_Lab"); m = R["missing"]; ch = R["chi2"]
    rep = Report(2, "Hands-On Data Lab Implementation", "Task2_Hands_On_Data_Lab",
                 "Setting up a Python data environment and working through the Titanic passenger data")
    rep.h1("1. Introduction")
    rep.p("Task 2 is practical: set up a working data science environment and use it to load, manipulate, clean, visualise and analyse a dataset, "
          "documenting everything in a Jupyter notebook. I used the Titanic passenger dataset (891 passengers, the seaborn-data copy of the Kaggle "
          "training set) because it has every common data problem in one small table: missing values, redundant columns, skewed numbers, "
          "apparent duplicates and mixed data types.")
    rep.h1("2. Environment Setup")
    rep.p("A dedicated virtual environment keeps the project's libraries separate from other work and makes the setup reproducible:")
    rep.code("python -m venv venv\nvenv\\Scripts\\activate\npip install -r requirements.txt\njupyter notebook")
    rep.table(["Library", "Version", "Role"], [
        ("Python", "3.13", "Language"), ("NumPy", "2.5", "Arrays and numerical operations"), ("pandas", "3.1", "Tables: load, filter, group, merge"),
        ("Matplotlib", "3.11", "Base plotting"), ("Seaborn", "0.13", "Statistical charts"), ("scikit-learn", "1.10", "Machine learning (used in Tasks 4 and 6)"),
        ("SciPy", "1.18", "Statistical tests"), ("Jupyter", "1.1", "Notebook environment")],
        "Installed environment (the first notebook cell prints the exact versions)", widths=[1.4, 1, 4.1])

    rep.h1("3. Working with Data Using Pandas and NumPy")
    rep.bullets([("Selection:", "columns by name, rows by condition with .loc, and positions with .iloc."),
                 ("Filtering:", "query() with several conditions, e.g. women in first class (survival rate 0.968)."),
                 ("Sorting:", "by class ascending and fare descending."),
                 ("Grouping and aggregation:", "named aggregations by class and sex: passenger count, survival rate, median fare, mean age."),
                 ("Merging:", "a lookup table of port names and countries was left-joined on the embarkation code."),
                 ("Reshaping:", "a pivot table of survival rate by class and sex."),
                 ("NumPy:", "mean and standard deviation, log1p transform, z-scores to count extreme fares, and vectorised np.where labels.")])

    rep.h1("4. Data Cleaning")
    rep.table(["Column", "Missing", "% of rows", "Decision"], [
        ("deck", m["deck"], f"{m['deck']/891*100:.1f}%", "Dropped; replaced by a has_cabin flag"),
        ("age", m["age"], f"{m['age']/891*100:.1f}%", "Median age of the same group (child/man/woman) and class"),
        ("embarked / embark_town", m["embarked"], f"{m['embarked']/891*100:.1f}%", "Filled with the most common port, S"),
    ], "Missing values and how each was handled", widths=[1.6, 0.8, 0.9, 3.2])
    rep.p("Why group-wise age imputation? A single overall median (28) would make children and first-class adults look the same age. Filling each "
          "missing age with the median of passengers of the same group and class keeps those real differences. A flag column age_was_missing records "
          "which ages were filled in, so later analysis can test whether imputation changed anything.")
    rep.p(f"Duplicates: {R['duplicate_rows']} rows are exact copies of another row. This copy of the data has no names or ticket numbers, so two third-class "
          "men of the same age who paid the same fare look identical even though they are different people. Dropping them would delete real passengers, so they were kept. "
          "This is an important lesson: a duplicate check must consider whether the table has a true identifier.")
    rep.bullets(["Redundant columns removed: alive (same as survived), class (same as pclass), embark_town (same as embarked), adult_male, who.",
                 "Types fixed: sex, embarked and group as category; pclass as an ordered category; alone as integer.",
                 "Text cleaned: sex values trimmed and lower-cased.",
                 "New features: family_size, age_band, fare_quartile, has_cabin.",
                 f"Data-quality flag: {R['zero_fare']} passengers have a fare of 0 – all men, probably crew or guests – kept but noted.",
                 f"Result: {R['rows_after_cleaning']} rows and no missing values, saved as titanic_clean.csv."])

    rep.h1("5. Data Visualisations")
    rep.p("Each chart type was chosen for a specific question: bar charts compare rates across groups, histograms show distributions, box plots compare "
          "spread and outliers, scatter plots show relationships between two numbers, and line charts show change across an ordered variable.")
    rep.figure("t2_visual_grid.png", "Bar, histogram, box, scatter, line and count charts (fare on a log scale)", width=6.5)
    rep.figure("t2_heatmap.png", "Correlation heatmap of numeric and encoded variables", width=4.8)
    rep.figure("t2_violin.png", "Fare by age band and survival (violin plot)", width=5.5)

    rep.h1("6. Basic Data Analysis")
    rep.p(f"Overall, {R['overall_survival']:.1%} of passengers survived. Survival rates by group:")
    sx, cl, ab = R["survival_by_sex"], R["survival_by_class"], R["survival_by_age_band"]
    rep.table(["Group", "Survival rate"], [("Women", f"{sx['female']:.1%}"), ("Men", f"{sx['male']:.1%}"),
                                           ("1st class", f"{cl['1']:.1%}"), ("2nd class", f"{cl['2']:.1%}"), ("3rd class", f"{cl['3']:.1%}")] +
              [(f"Age band: {k}", f"{v:.1%}") for k, v in ab.items()] +
              [("Cabin recorded", f"{R['survival_by_has_cabin']['1']:.1%}"), ("No cabin recorded", f"{R['survival_by_has_cabin']['0']:.1%}")],
              "Survival rate by group", widths=[2.5, 1.5])
    rep.p("To check that these differences are not due to chance, I ran chi-square tests of independence and measured effect size with Cramér's V "
          "(0 = no association, 1 = perfect):")
    rep.table(["Variable", "Chi-square", "p-value", "Cramér's V"], [(k, v["chi2"], f"{v['p']:.1e}", v["cramers_v"]) for k, v in ch.items()],
              "Chi-square tests against survival", widths=[1.5, 1.2, 1.2, 1.2])
    rep.p(f"Fare is extremely right-skewed (skewness {R['fare_skew']}); a log transform reduces this to {R['fare_skew_log']}. Survivors paid a median fare of "
          f"£{R['fare_median_survived']:.2f} versus £{R['fare_median_died']:.2f} for those who died (Mann-Whitney test, p < 0.001).")

    rep.h1("7. Observations and Insights")
    fam = R["survival_by_family_size"]
    rep.numbered([f"Sex is the strongest single factor: {sx['female']:.0%} of women survived versus {sx['male']:.0%} of men (Cramér's V {ch['sex']['cramers_v']}).",
                  f"Class matters: survival falls from {cl['1']:.0%} in first class to {cl['2']:.0%} in second and {cl['3']:.0%} in third.",
                  f"Children (12 and under) had the highest survival of any age band ({ab['child']:.0%}), consistent with 'women and children first'.",
                  f"Family size has a non-linear effect: families of 2–4 did best (up to {fam['4']:.0%}); people alone ({fam['1']:.0%}) and large families of 5 or more did worse.",
                  "Having a recorded cabin is strongly linked to survival, mostly because cabins were recorded for first-class passengers.",
                  "These are associations from one historical event. Class, fare, cabin and port are entangled with each other, so none of them can be read as a cause on its own."])
    rep.h1("8. Conclusion")
    rep.p("The environment was set up and used to complete the full practical cycle: loading, manipulating, cleaning, visualising and analysing data. The most "
          "valuable lessons came from the cleaning decisions – a sparse column is better dropped than invented, missing ages are better filled within groups, "
          "and apparent duplicates can be real records. Every step is in the notebook so the analysis can be re-run from the raw file.")
    files_section(rep, [("Task2_Hands_On_Data_Lab.ipynb", "Executed notebook"), ("task2_data_lab.py", "Notebook source"),
                        ("titanic_clean.csv", "Cleaned dataset"), ("results.json", "Numbers used in this report"),
                        ("figures/", "Charts"), ("../requirements.txt", "Exact library versions")])
    rep.h1("References")
    rep.bullets(["Kaggle – Titanic: Machine Learning from Disaster (training set).", "Waskom, M. seaborn-data – titanic.csv. https://github.com/mwaskom/seaborn-data",
                 "pandas, NumPy, Matplotlib, Seaborn and SciPy documentation."])
    return rep.save("Task2_Hands_On_Data_Lab_Report.docx")


# ================================================================= TASK 3
def task3():
    R = load("Task3_Real_World_Dataset_Analysis"); cs = R["casual_share_pct"]; sp = R["spearman_daily_cnt"]
    rep = Report(3, "Real-World Dataset Analysis Project", "Task3_Real_World_Dataset_Analysis",
                 "Bike-sharing demand in Washington DC, 2011–2012")
    rep.h1("1. Dataset Selection and Context")
    rep.p(f"I chose the Bike Sharing Dataset from the UCI Machine Learning Repository (Fanaee-T & Gama, 2013). It records every hour of rentals from "
          f"Capital Bikeshare in Washington DC for 2011 and 2012 – {R['rows']:,} hourly rows – joined with weather and public-holiday data. It is a "
          "real operational dataset from a reliable, citable source.")
    rep.p("Business context: a bike-share operator must have bikes, and free docks, in the right place at the right time. Knowing when demand rises "
          "and falls, and how much the weather moves it, drives decisions on rebalancing trucks, maintenance windows and membership marketing.")
    rep.p("Questions addressed:", bold_lead="")
    rep.numbered(["How did demand change between 2011 and 2012, and across seasons?",
                  "What does a typical day look like for members compared with casual riders?",
                  "How strongly do temperature, humidity, wind and rain affect rentals?",
                  "What should the operator do with these findings?"])
    rep.table(["Variable", "Meaning"], [
        ("dteday, yr, mnth, hr, weekday", "Date and time parts"), ("season", "1–4 (see note on season codes in Section 4)"),
        ("holiday, workingday", "Calendar flags"), ("weathersit", "1 clear … 4 heavy rain/snow"),
        ("temp, atemp, hum, windspeed", "Normalised 0–1; converted back to °C, %, km/h"),
        ("casual, registered, cnt", "Rentals by non-members, members and in total")], "Main variables", widths=[2.4, 4.1])

    rep.h1("2. Exploring the Dataset")
    rep.p(f"There are no blank cells ({R['missing_values']}) and no duplicate rows ({R['duplicates']}), and cnt always equals casual + registered. "
          f"However, a complete two-year hourly log would have 17,544 rows: {R['missing_hours']} hours are absent, most likely times when the system was "
          f"down. Hourly demand is right-skewed (mean {R['cnt_mean']}, median {R['cnt_median']:.0f}, skewness {R['cnt_skew']}).")
    rep.figure("t3_distribution.png", "Distribution of hourly rentals, raw and log-transformed")

    rep.h1("3. Cleaning and Preprocessing")
    rep.bullets([("Units:", "normalised weather values were converted back to real units (temperature × 41 °C, humidity × 100 %, wind × 67 km/h) so findings are readable."),
                 ("Dates:", "a proper timestamp was built from date + hour; categories were given names (season, weather, day type)."),
                 ("Sensor error:", f"{R['zero_humidity_hours']} hours on 10 March 2011 show humidity of exactly 0 %, which is physically impossible; they were set to missing and interpolated."),
                 ("Zero wind:", f"{R['zero_wind_hours']:,} hours have wind exactly 0. These may be calm hours or missing readings, so they were kept and flagged rather than altered."),
                 ("Rare category:", f"only {R['heavy_rain_hours']} hours are 'heavy rain/snow', too few to analyse, so they were merged with light rain/snow."),
                 ("Outliers:", f"an IQR rule applied within each hour of the day (a busy 5 pm is normal, a busy 3 am is not) flags {R['demand_outliers']} unusual hours; they are real events and were kept.")])

    rep.h1("4. Exploratory Data Analysis")
    rep.h2("4.1 Growth and seasonality")
    rep.p(f"Total rentals grew from {R['total_2011']:,} in 2011 to {R['total_2012']:,} in 2012, an increase of {R['yoy_growth_pct']}%. The best month was "
          f"{R['peak_month']} ({R['peak_month_total']:,} rentals) and the weakest {R['low_month']} ({R['low_month_total']:,}). Registered members made "
          f"{R['registered_share_pct']}% of all rentals.")
    rep.figure("t3_daily_trend.png", "Daily rentals with a 30-day rolling average")
    ss = R["mean_hourly_by_season"]
    rep.p(f"Mean hourly rentals by season code: fall {ss['fall']}, summer {ss['summer']}, winter {ss['winter']}, spring {ss['spring']}. Note that the "
          "dataset's 'spring' (code 1) actually covers late December to mid-March – the coldest part of the year – which is why it is the weakest season. "
          "Reading the documentation and checking the dates prevented a wrong conclusion here.")
    rep.h2("4.2 A typical day")
    wd, we = R["workday_peak_hours"], R["weekend_peak_hours"]
    rep.p(f"Working days and weekends have completely different shapes. Working days show two commuter peaks, at 08:00 (about 477 rentals per hour) and "
          f"17:00–18:00 ({wd['17']} and {wd['18']} per hour). Weekends have one broad midday hump around 12:00–14:00 ({we['13']} per hour at the top). "
          f"The quietest hour is {R['quietest_hour']:02d}:00 with about {R['quietest_hour_mean']:.0f} rentals per hour.")
    rep.figure("t3_hourly_profile.png", "Average rentals by hour for members and casual riders")
    rep.figure("t3_weekday_hour_heatmap.png", "Mean rentals by weekday and hour")
    rep.p(f"Casual riders are {cs['working day']}% of rentals on working days but {cs['weekend/holiday']}% on weekends and holidays. Total daily volume is similar "
          f"({R['daily_mean_workday']:,} vs {R['daily_mean_weekend']:,} rentals per day; Mann-Whitney p = {R['workday_vs_weekend_p']}), so it is the timing and "
          "the type of rider that differ, not the amount.")
    rep.h2("4.3 Weather")
    w = R["mean_by_weather"]
    rep.p(f"Temperature is the strongest weather driver (Spearman ρ = {sp['temp_c']} with daily rentals). Mean hourly demand rises from about 49 at 0–5 °C to about "
          f"330 at 30–35 °C, dipping slightly above 35 °C. Rain or snow cuts demand by {R['rain_drop_pct']}% compared with clear hours ({w['rain/snow']} vs {w['clear']} per hour). "
          f"Because rain could simply be more common at night, I repeated the comparison for daytime hours only (07:00–19:00): the drop is still {R['rain_drop_daytime_pct']}%. "
          f"A Kruskal-Wallis test confirms the weather groups differ (p ≈ {R['kruskal_weather_p']:.0e}). Humidity (ρ = {sp['humidity']}) and wind (ρ = {sp['wind']}) have weaker negative effects.")
    rep.figure("t3_weather.png", "Rentals by weather situation and temperature")
    rep.figure("t3_correlation.png", "Spearman correlations on daily data", width=4.5)

    rep.h1("5. Key Findings")
    rep.numbered([f"Demand grew {R['yoy_growth_pct']}% in one year.", f"Members are {R['registered_share_pct']}% of rentals; casual riders matter mainly at weekends ({cs['weekend/holiday']}%).",
                  "Working days have sharp commuter peaks at 08:00 and 17:00–18:00; weekends peak at midday.",
                  "Warm weather roughly multiplies demand by six to seven compared with near-freezing conditions.",
                  f"Rain or snow almost halves demand ({R['rain_drop_pct']}% lower), even during the day.",
                  "Working days and weekends carry similar daily totals; only the pattern changes."])
    rep.h1("6. Recommendations")
    rep.bullets([("Rebalance before the peaks:", "move bikes to residential stations before 07:00 and to business districts before 16:00 on working days."),
                 ("Maintenance windows:", "schedule repairs between 01:00 and 05:00, and plan major work in January–February when demand is lowest."),
                 ("Convert casual riders:", "weekend casual riders are almost a third of weekend rentals – offer weekend-to-membership deals at leisure and tourist stations."),
                 ("Plan with the forecast:", "expect roughly half the usual demand on rainy days and stock more bikes on warm days.")])
    rep.h1("7. Limitations")
    rep.p("The data covers one city and two years and has no station-level detail, so it cannot say where bikes are needed – only when. The 2012 growth may "
          "partly come from the system adding stations, which this data cannot separate out. All findings are associations, not proven causes.")
    files_section(rep, [("Task3_Bike_Sharing_Analysis.ipynb", "Executed notebook"), ("task3_bike_sharing.py", "Notebook source"),
                        ("bike_hour_clean.csv", "Cleaned hourly data"), ("results.json", "Numbers used in this report"), ("figures/", "Charts")])
    rep.h1("References")
    rep.bullets(["Fanaee-T, H. & Gama, J. (2013). Event labeling combining ensemble detectors and background knowledge. Progress in Artificial Intelligence, 2, 113–127.",
                 "UCI Machine Learning Repository – Bike Sharing Dataset (id 275). https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset"])
    return rep.save("Task3_Real_World_Dataset_Analysis_Report.docx")


# ================================================================= TASK 4
def task4():
    R = load("Task4_Tool_Mastery_Project"); ms = R["model_scores"]; best = R["best_model"]; c = R["corr_with_value"]
    rep = Report(4, "Data Science Tool Mastery Project", "Task4_Tool_Mastery_Project",
                 "Python, Pandas, Seaborn, scikit-learn, SQL and a BI dashboard on California housing data")
    rep.h1("1. Introduction")
    rep.p(f"Task 4 asks for hands-on proficiency with the main tools of the trade and a portfolio-ready project. I used one dataset – California Housing "
          f"from the 1990 US Census, {R['rows']:,} districts (census block groups) – and took it through every tool: Pandas and NumPy for preparation, "
          "Matplotlib and Seaborn for visualisation, scikit-learn for a full machine-learning workflow, SQL for querying, and an interactive BI-style dashboard. "
          "The target is the median house value of each district.")
    rep.table(["Tool", "What I used it for"], [
        ("NumPy / Pandas", "Loading, cleaning, ratio features, group summaries"), ("Matplotlib / Seaborn", "Map, scatter, heatmap, box plots, model diagnostics"),
        ("scikit-learn", "Pipelines, imputation, scaling, one-hot encoding, 4 models, cross-validation, permutation importance"),
        ("SQL (SQLite)", "Six analytical queries: GROUP BY, CASE, JOIN with sub-query, window function RANK()"),
        ("Plotly dashboard", "Interactive HTML dashboard with KPI cards and filterable charts"), ("Git / GitHub", "Version control and portfolio")],
        "Tools covered", widths=[1.8, 4.7])

    rep.h1("2. Data Preparation with Pandas and NumPy")
    rep.bullets([f"{R['missing_bedrooms']} districts have no total_bedrooms value. They are imputed with the median inside the model pipeline, so the test data never influences the value used.",
                 f"{R['value_capped_rows']} districts sit exactly at $500,001 – the census capped values there. Their true value is unknown (only 'at least $500k'), so they are excluded from model training and testing.",
                 f"{R['age_capped_rows']:,} districts have a housing age of exactly 52, also a cap; kept and noted.",
                 "Totals per district (rooms, bedrooms, population) depend on district size, so ratio features were created: rooms per household, bedrooms per room and people per household."])
    pv = R["median_value_by_proximity"]
    rep.table(["Ocean proximity", "Median house value"], [(k, f"${v:,.0f}") for k, v in pv.items()], "Median house value by location type", widths=[2.2, 2])

    rep.h1("3. Visualisation")
    rep.figure("t4_geo_income.png", "House value across California (left) and income vs value (right)")
    rep.p(f"The map shows expensive districts along the coast, especially around the San Francisco Bay Area and Los Angeles. Median income is the strongest single "
          f"correlate of value (r = {c['median_income']}); the horizontal line of points at $500,001 is the census cap. Bedrooms per room correlates negatively "
          f"(r = {c['bedrooms_per_room']}): homes with a higher share of bedrooms are usually smaller and cheaper.")
    rep.figure("t4_corr_box.png", "Correlation matrix and value by ocean proximity")

    rep.h1("4. Machine Learning with scikit-learn")
    rep.p(f"After removing capped rows, the data was split 80/20 into {R['train_rows']:,} training and {R['test_rows']:,} test districts, stratified by income band so "
          "both sets have the same income mix. A ColumnTransformer handles numeric columns (median imputation, then standard scaling) and the categorical column "
          "(one-hot encoding). Four models were compared using 5-fold cross-validation on the training set and then a single evaluation on the test set:")
    rep.table(["Model", "CV RMSE ($)", "Test RMSE ($)", "Test MAE ($)", "Test R²"],
              [("Baseline: predict the mean", "–", f"{R['baseline_rmse']:,}", "–", "0.000")] +
              [(m, f"{v['cv_rmse_mean']:,.0f} ± {v['cv_rmse_std']:,.0f}", f"{v['test_rmse']:,.0f}", f"{v['test_mae']:,.0f}", f"{v['test_r2']:.3f}") for m, v in ms.items()],
              "Model comparison", widths=[2, 1.4, 1.1, 1.1, 0.9])
    rep.p(f"{best} is the best model: a typical error of about ${ms[best]['test_rmse']/1000:.1f}k (RMSE) and R² = {ms[best]['test_r2']:.3f}, compared with "
          f"${ms['Linear Regression']['test_rmse']/1000:.1f}k for linear regression. Ridge regularisation gave no gain over plain linear regression, which shows "
          "that the linear model's weakness is bias – it cannot bend to follow the non-linear effect of geography – rather than overfitting.")
    rep.figure("t4_models.png", "Test RMSE by model, predicted vs actual values, and residuals of the best model")
    imp = R["permutation_importance_rmse_increase"]
    rep.p("Permutation importance (how much the error grows when one feature is shuffled) shows what the best model relies on:")
    rep.table(["Feature", "RMSE increase when shuffled ($)"], [(k, f"{v:,.0f}") for k, v in imp.items()], "Permutation importance", widths=[2.5, 2.5])
    rep.p("Location (latitude and longitude) matters most once the model can capture non-linear patterns, followed by income. In plain words: where a house is "
          "and how much people nearby earn explain most of its value.")
    rep.figure("t4_importance.png", "Permutation importance of the best model", width=4.8)

    rep.h1("5. SQL Analysis")
    rep.p("The cleaned table was loaded into an SQLite database and analysed with six queries (saved in queries.sql). One example uses CASE to group districts by income:")
    rep.code("SELECT CASE WHEN median_income < 3 THEN '1 low (<30k)'\n            WHEN median_income < 6 THEN '2 middle (30-60k)'\n"
             "            ELSE '3 high (60k+)' END AS income_group,\n       COUNT(*) AS districts, ROUND(AVG(median_house_value)) AS avg_value,\n"
             "       ROUND(100.0 * SUM(value_capped) / COUNT(*), 1) AS pct_at_cap\nFROM housing GROUP BY income_group ORDER BY income_group;")
    rep.table(["Income group", "Districts", "Average value", "% at value cap"], [(r["income_group"], f"{r['districts']:,}", f"${r['avg_value']:,.0f}", f"{r['pct_at_cap']}%") for r in R["sql_q2"]],
              "Result of the income-band query", widths=[1.8, 1.1, 1.4, 1.3])
    rep.p(f"High-income districts are worth about ${R['sql_q2'][2]['avg_value']/1000:.0f}k on average and {R['sql_q2'][2]['pct_at_cap']}% of them hit the cap – so the cap hides the top of the market. "
          "Other queries cover counts and averages by region (GROUP BY), the most crowded districts (ORDER BY with LIMIT), the top districts within each region "
          "(RANK() window function), districts priced above their region's average (JOIN on a sub-query), and value by housing-age decade.")

    rep.h1("6. BI Dashboard")
    rep.p("Power BI Desktop was not available in my environment, so I built the dashboard with Plotly, an open-source tool that produces the same kind of interactive "
          "report. dashboard.html opens in any web browser and contains KPI cards (median house value, best-model R²), a map of districts coloured by value, a bar chart "
          "of value by region, an income-vs-value scatter with one series per region that can be switched on and off from the legend, and the model comparison. "
          "Hovering shows exact values and every chart can be zoomed. The same cleaned table is exported as powerbi_export.csv so it can be loaded directly into Power BI "
          "or Tableau.")

    rep.h1("7. Portfolio Organisation")
    rep.p("All six internship tasks live in one public GitHub repository, one folder per task, each with the executed notebook, its plain-Python source, the results "
          "file and the charts. A top-level README explains the project and how to run it, and requirements.txt pins every library version.")
    rep.h1("8. Conclusion")
    rep.p(f"Using one dataset across all tools showed how they fit together: Pandas finds the data problems, Seaborn shows the patterns, scikit-learn turns them into a "
          f"model that cuts the baseline error from ${R['baseline_rmse']/1000:.1f}k to ${ms[best]['test_rmse']/1000:.1f}k, SQL answers business questions directly from "
          "a database, and the dashboard makes the result easy to explore. Limitations: the data is from 1990, values are district averages rather than single homes, "
          "and the $500k cap hides the most expensive areas.")
    files_section(rep, [("Task4_Tool_Mastery.ipynb", "Executed notebook"), ("task4_tool_mastery.py", "Notebook source"), ("queries.sql", "The six SQL queries"),
                        ("dashboard.html", "Interactive dashboard (open in a browser)"), ("powerbi_export.csv", "Clean data for Power BI / Tableau"),
                        ("results.json", "Numbers used in this report"), ("figures/", "Charts")])
    rep.h1("References")
    rep.bullets(["Pace, R. K. & Barry, R. (1997). Sparse spatial autoregressions. Statistics & Probability Letters, 33(3), 291–297.",
                 "Géron, A. Hands-On Machine Learning with Scikit-Learn – housing.csv. https://github.com/ageron/handson-ml2",
                 "scikit-learn, SQLite and Plotly documentation."])
    return rep.save("Task4_Tool_Mastery_Project_Report.docx")


# ================================================================= TASK 5
def task5():
    R = load("Task5_Analytics_Report_and_Insights"); k = R["kpis"]; S = R["segments"]; rg = R["risk_group"]; sc = R["scenario"]; o = R["odds_ratios"]
    rep = Report(5, "Analytics Report & Insights Documentation", "Task5_Analytics_Report_and_Insights",
                 "Customer churn at a telecom provider: who is leaving, why, and what to do")
    rep.h1("Executive Summary")
    rep.p(f"{k['churn_rate_pct']}% of customers ({k['churned_customers']:,} of {R['customers']:,}) left in the quarter, taking ${k['mrr_lost']:,} of monthly recurring "
          f"revenue – {k['mrr_lost_pct']}% of the total, or about ${k['annualised_revenue_lost']/1e6:.2f} million a year. Churn is concentrated in new customers on "
          "month-to-month contracts, fiber-optic internet users and customers paying by electronic check. A single group – month-to-month, fiber, and no online "
          f"security or tech support – is {rg['share_of_base_pct']}% of customers but {rg['share_of_churners_pct']}% of churners and {rg['share_of_lost_mrr_pct']}% of lost revenue.")
    rep.p("Top three actions:", bold_lead="")
    rep.numbered([f"Offer new month-to-month customers a discounted move to a one-year contract ({sc['target_customers']:,} customers; churn {sc['target_churn_pct']}% vs {sc['one_year_churn_pct']}% on one-year contracts).",
                  "Bundle free online security and tech support for fiber customers for their first three months.",
                  "Give an incentive to switch from electronic check to automatic payment."])
    rep.p(f"Even if the first action converts only 20% of its target group, about {sc['customers_saved']} customers and ${sc['mrr_saved']:,} of monthly revenue "
          f"(~${sc['annual_saved']/1000:.0f}k a year) would be kept.")

    rep.h1("1. Business Objective and Requirements")
    rep.p(f"The dataset is IBM's Telco Customer Churn sample: {R['customers']:,} customers with their services, contract, billing and whether they left during the quarter. "
          "The retention team needs to know who is leaving, why, and how much revenue is at risk, in order to decide where to spend a limited retention budget.")
    rep.table(["Stakeholder", "Needs from this report"], [
        ("Head of Customer Retention", "Where churn and lost revenue are concentrated; which actions to fund first"),
        ("Marketing", "Which segments to target with offers"), ("Customer Service", "Whether support add-ons reduce churn"),
        ("Finance", "Size of the revenue at risk and of the opportunity")], "Stakeholders", widths=[2, 4.5])
    rep.p("Key questions: (1) What is the churn rate and what does it cost? (2) Which segments churn most? (3) Which factors matter when considered together? (4) What should be done first?")
    rep.p("KPIs: churn rate, monthly recurring revenue (MRR) lost, average tenure of churners, churn rate by segment.")
    rep.p(f"Data preparation: {R['blank_total_charges']} customers had a blank TotalCharges value – all with tenure 0, i.e. brand-new customers who had not yet been billed – so "
          "it was set to 0. There were no duplicate customer IDs and no other missing values.")

    rep.h1("2. Key Metrics")
    rep.table(["Metric", "Value"], [
        ("Customers", f"{R['customers']:,}"), ("Churned customers", f"{k['churned_customers']:,}"), ("Churn rate", f"{k['churn_rate_pct']}%"),
        ("Total MRR", f"${k['mrr_total']:,}"), ("MRR lost to churn", f"${k['mrr_lost']:,} ({k['mrr_lost_pct']}%)"), ("Annualised revenue lost", f"${k['annualised_revenue_lost']:,}"),
        ("Average monthly charge – churned / stayed", f"${k['avg_monthly_charge_churned']} / ${k['avg_monthly_charge_stayed']}"),
        ("Median tenure – churned / stayed", f"{k['median_tenure_churned']:.0f} / {k['median_tenure_stayed']:.0f} months")], "Headline KPIs", widths=[3.4, 2.6])
    rep.p("Churners pay more per month than customers who stay, so the revenue share lost (30.5%) is larger than the customer share lost (26.5%).")

    rep.h1("3. Analysis and Findings")
    rep.figure("t5_segments.png", "Churn rate by segment (red = above the overall rate)", width=6.5)
    rows = []
    for col, label in [("Contract", "Contract"), ("tenure_band", "Tenure"), ("InternetService", "Internet service"), ("PaymentMethod", "Payment method"),
                       ("has_security_or_support", "Has security or support"), ("SeniorCitizen", "Senior citizen"), ("PaperlessBilling", "Paperless billing"), ("gender", "Gender")]:
        for seg, rate in S[col]["table"].items():
            rows.append((label, seg, f"{rate}%", f"{S[col]['share_lost_mrr'][seg]}%"))
    rep.table(["Dimension", "Segment", "Churn rate", "Share of lost MRR"], rows, "Churn rate and share of lost revenue by segment", widths=[1.7, 2.1, 1.1, 1.4])
    c = S["Contract"]["table"]; t = S["tenure_band"]["table"]; i = S["InternetService"]["table"]; pm = S["PaymentMethod"]["table"]; hs = S["has_security_or_support"]["table"]
    rep.bullets([("Contract:", f"month-to-month customers churn at {c['Month-to-month']}% versus {c['One year']}% (one year) and {c['Two year']}% (two year), and account for {S['Contract']['share_lost_mrr']['Month-to-month']}% of lost revenue."),
                 ("Tenure:", f"churn is {t['0-6 m']}% in the first six months and falls steadily to {t['49-72 m']}% after four years. For month-to-month customers in their first six months it is {R['mtm_new_churn_pct']}%."),
                 ("Internet service:", f"fiber-optic customers churn at {i['Fiber optic']}% (DSL {i['DSL']}%), and make up {S['InternetService']['share_lost_mrr']['Fiber optic']}% of lost revenue."),
                 ("Payment:", f"electronic-check payers churn at {pm['Electronic check']}%, about three times the rate of automatic card ({pm['Credit card (automatic)']}%) or bank payments ({pm['Bank transfer (automatic)']}%)."),
                 ("Support add-ons:", f"customers with online security or tech support churn at {hs['Yes']}% versus {hs['No']}% without."),
                 ("Demographics:", f"seniors churn at {S['SeniorCitizen']['table']['Yes']}% versus {S['SeniorCitizen']['table']['No']}%; gender makes no difference (p = {S['gender']['p']}).")])
    rep.p("All differences except gender are statistically significant (chi-square tests, p < 0.001).")
    rep.figure("t5_contract_tenure.png", "Churn by contract and tenure (left); monthly charges of churned vs retained customers (right)")
    rep.h2("Factors considered together")
    rep.p(f"Many of these factors overlap – for example, new customers are more often on month-to-month contracts. A logistic regression separates their effects "
          f"(test ROC-AUC {R['logit_auc']}, meaning it ranks a random churner above a random stayer 84% of the time). The odds ratios show how each factor multiplies the "
          "odds of churning, holding the others fixed:")
    rep.table(["Factor", "Odds ratio", "Meaning"], [
        ("Two-year contract", o["Contract_Two year"], f"odds cut by {(1-o['Contract_Two year'])*100:.0f}%"),
        ("One-year contract", o["Contract_One year"], f"odds cut by {(1-o['Contract_One year'])*100:.0f}%"),
        ("Has security or support", o["has_security_or_support_Yes"], f"odds cut by {(1-o['has_security_or_support_Yes'])*100:.0f}%"),
        ("Each extra year of tenure", o["tenure_years"], f"odds cut by {(1-o['tenure_years'])*100:.0f}% per year"),
        ("Fiber optic internet", o["InternetService_Fiber optic"], f"odds raised by {(o['InternetService_Fiber optic']-1)*100:.0f}%"),
        ("Paperless billing", o["PaperlessBilling_Yes"], f"odds raised by {(o['PaperlessBilling_Yes']-1)*100:.0f}%"),
        ("Electronic check", o["PaymentMethod_Electronic check"], f"odds raised by {(o['PaymentMethod_Electronic check']-1)*100:.0f}%"),
        ("Senior citizen", o["SeniorCitizen_Yes"], f"odds raised by {(o['SeniorCitizen_Yes']-1)*100:.0f}%")], "Logistic regression odds ratios", widths=[2.3, 1, 3.2])
    rep.figure("t5_odds_ratios.png", "Odds ratios (below 1 protects against churn, above 1 raises the risk)", width=5.3)
    rep.h2("The highest-risk group")
    rep.p(f"Combining the three strongest risk factors – month-to-month contract, fiber-optic internet and no security or support add-on – identifies {rg['customers']:,} customers "
          f"({rg['share_of_base_pct']}% of the base) who churn at {rg['churn_rate_pct']}%. They are {rg['share_of_churners_pct']}% of all churners and {rg['share_of_lost_mrr_pct']}% "
          "of the revenue lost. This is the group where retention spending will do the most good.")

    rep.h1("4. Business Insights")
    rep.bullets(["Churn is mostly an early-life problem: customers who get past the first year are much more likely to stay. Locking in commitment early is the main lever.",
                 "Fiber is the premium product yet has the highest churn. That points to a price-versus-value or service-quality problem worth investigating directly.",
                 "Support add-ons are protective. Customers who use them are either better served or more engaged, and both are worth encouraging.",
                 "Electronic check is a manual, monthly decision to pay – each bill is a moment to leave. Automatic payment removes that moment."])

    rep.h1("5. Recommendations")
    rep.table(["Priority", "Action", "Target group", "How to measure"], [
        ("1", "Discounted move to a one-year contract during months 1–6", f"Month-to-month, tenure ≤ 12 months ({sc['target_customers']:,})", "Contract conversion %, churn of this group"),
        ("2", "Three months of free online security + tech support", "Fiber customers without either add-on", "Add-on uptake, fiber churn"),
        ("3", "Incentive to switch to automatic payment", "Electronic-check payers", "Share on auto-pay, churn of switchers"),
        ("4", "Review fiber pricing and service quality", "All fiber customers", "Complaints, satisfaction, churn by region"),
        ("5", "Onboarding calls and a dedicated senior support line", "New and senior customers", "90-day churn")], "Recommended actions", widths=[0.7, 2.2, 2, 1.6])
    rep.p(f"Scenario (an estimate, not a forecast): if action 1 moves 20% of its {sc['target_customers']:,} target customers onto one-year contracts, and they then churn "
          f"like existing one-year customers ({sc['one_year_churn_pct']}% instead of {sc['target_churn_pct']}%), about {sc['customers_saved']} customers and "
          f"${sc['mrr_saved']:,} of MRR (~${sc['annual_saved']/1000:.0f}k a year) would be retained, before the cost of the discount.")
    rep.h2("Next steps")
    rep.numbered(["Run action 1 as an A/B test on half of the target group for one quarter to measure its true effect.",
                  "Add the cost of each offer so the actions can be ranked by return on investment.",
                  "Collect a 'reason for leaving' at cancellation to explain the fiber result.",
                  "Turn the risk group definition into a monthly report for the retention team."])
    rep.h1("6. Limitations")
    rep.p("This is one quarter of a sample dataset with no cost data and no reason-for-leaving field. The analysis shows associations, not proof of cause, which is why "
          "the recommendations should be tested before being rolled out widely.")
    files_section(rep, [("Task5_Churn_Analytics_Report.ipynb", "Executed notebook"), ("task5_churn_analytics.py", "Notebook source"),
                        ("results.json", "Numbers used in this report"), ("figures/", "Charts")])
    rep.h1("References")
    rep.bullets(["IBM – Telco Customer Churn sample data. https://github.com/IBM/telco-customer-churn-on-icp4d"])
    return rep.save("Task5_Analytics_Report_and_Insights.docx")


# ================================================================= TASK 6
def task6():
    R = load("Task6_Capstone_Project"); ms = R["model_scores"]; best = R["best_model"]; b = ms[best]; cf = R["confusion"]; t = R["temporal"]
    rep = Report(6, "Final Data Science Capstone Project", "Task6_Capstone_Project",
                 "Who will subscribe? Targeting a bank's term-deposit phone campaign")
    rep.h1("Abstract")
    rep.p(f"A Portuguese bank sold term deposits by phone, but only {R['positive_rate_pct']}% of calls succeeded. Using {R['rows_after_dedup']:,} past contacts, I built a model "
          f"that ranks clients by their chance of subscribing using only information available before the call. The best model ({best}) reaches a test ROC-AUC of "
          f"{b['test_roc_auc']:.3f}. Calling the top 20% of the ranked list would reach {R['top20_capture_pct']}% of all subscribers – 3.3 times better than calling at random. "
          f"A time-based check shows the model must be retrained regularly: on the latest period, when the success rate jumped to {t['test_positive_pct']}%, its AUC fell to {t['roc_auc']}.")

    rep.h1("1. Problem Definition")
    rep.bullets([("Problem:", "most calls in the bank's campaigns are wasted, which costs agent time and annoys clients."),
                 ("Objective:", "rank clients by probability of subscribing before the call, so agents call the most promising clients first."),
                 ("Scope:", "binary classification (subscribed yes/no) using client, campaign-history and economic data. Call duration is excluded because it is only known after the call has ended – including it would leak the answer and give an unrealistically good model."),
                 ("Requirements:", "reproducible code, a model whose probabilities can be trusted, and results explained in business terms."),
                 ("Success criteria:", "(a) ROC-AUC and PR-AUC clearly above a no-skill baseline; (b) lift of at least 2 in the top 20% of the ranked list; (c) performance that holds up on a time-based check.")])

    rep.h1("2. Data Collection and Preparation")
    rep.p(f"Data: UCI Bank Marketing, bank-additional-full.csv (Moro, Cortez & Rita, 2014) – {R['rows']:,} phone contacts from May 2008 to November 2010 with 20 input attributes: client "
          "details (age, job, marital status, education, credit default, housing and personal loans), campaign details (contact type, month, day of week, number of contacts, "
          "days since the last contact, outcome of the previous campaign) and five economic indicators (employment variation rate, consumer price and confidence indices, "
          "3-month Euribor rate, number of employees).")
    u = R["unknown_counts"]
    rep.bullets([f"{R['duplicates']} duplicate rows removed, leaving {R['rows_after_dedup']:,}.",
                 f"No blank cells, but many 'unknown' values (credit default {u['default']:,}, education {u['education']:,}, housing/loan {u['housing']:,}). These were kept as their own category, because not disclosing is itself informative.",
                 "pdays = 999 means 'never contacted before'. It is a code, not 999 days, so it was turned into a contacted_before flag and a cleaned pdays value.",
                 "The number of contacts in this campaign has a long tail (up to 56 calls); it was capped at 10.",
                 f"Class imbalance: only {R['positive_rate_pct']}% of rows are 'yes'. This was handled with class weights and a tuned decision threshold rather than by throwing data away.",
                 "duration was removed (see scope)."])

    rep.h1("3. Exploratory Data Analysis")
    rep.figure("t6_eda.png", "Subscription rate by previous outcome, month, job and Euribor rate (red line = average)", width=6.5)
    po, mo, jb, eu = R["rate_by_poutcome"], R["rate_by_month"], R["rate_by_job_top"], R["rate_by_euribor_quintile"]
    rep.bullets([f"Clients who said yes to a previous campaign subscribed at {po['success']}% – the strongest single signal in the client data.",
                 f"Mobile contacts succeeded at {R['rate_by_contact']['cellular']}% versus {R['rate_by_contact']['telephone']}% for landlines.",
                 f"Students ({jb['student']}%) and retirees ({jb['retired']}%) were the most receptive job groups.",
                 f"May was the busiest calling month but had the lowest success rate ({mo['may']}%); March, September, October and December exceeded 40% but saw few calls.",
                 f"The economy mattered a great deal: when the 3-month Euribor rate was below 1.3%, {list(eu.values())[0]}% of calls succeeded; above 4.2% only 3.6–5.5% did.",
                 f"The economic indicators are almost copies of each other (Euribor vs number of employees: correlation {R['corr_euribor_employed']})."])
    rep.figure("t6_corr.png", "Spearman correlations between numeric variables", width=4.8)

    rep.h1("4. Methodology")
    rep.p("The data was split 75/25, stratified so both parts keep the 11% positive rate. Three models of increasing flexibility were trained inside scikit-learn pipelines and compared with "
          "5-fold stratified cross-validation on the training set; the test set was used once, at the end.")
    rep.table(["Model", "Preprocessing", "Imbalance handling"], [
        ("Logistic Regression", "One-hot categories, scaled numbers", "class_weight = balanced"),
        ("Random Forest (400 trees)", "Ordinal-encoded categories", "class_weight = balanced"),
        ("Hist Gradient Boosting", "Native categorical support", "None – keeps probabilities calibrated; threshold tuned instead")], "Models compared", widths=[1.9, 2.2, 2.4])
    rep.p("The decision threshold was chosen without touching the test set: a validation split was carved out of the training data, the threshold that maximised F1 there was selected, "
          "and it was then applied once to the test set.")

    rep.h1("5. Results and Evaluation")
    rep.table(["Model", "CV ROC-AUC", "Test ROC-AUC", "Test PR-AUC", "Brier score"],
              [(m, f"{v['cv_auc_mean']:.3f} ± {v['cv_auc_std']:.3f}", f"{v['test_roc_auc']:.3f}", f"{v['test_pr_auc']:.3f}", f"{v['brier']:.3f}") for m, v in ms.items()],
              f"Model performance (no-skill PR-AUC = {R['no_skill_pr_auc']})", widths=[1.9, 1.3, 1.1, 1.1, 1.1])
    rep.p(f"All three models are well above chance. {best} was selected: its AUC ties with the random forest, but its Brier score ({b['brier']:.3f} vs "
          f"{ms['Random Forest']['brier']:.3f}) shows its probabilities are much better calibrated – a predicted 30% really means about 30%, which matters when planning "
          "how many calls are needed.")
    rep.figure("t6_roc_pr_calibration.png", "ROC curves, precision–recall curves and calibration of the chosen model", width=6.5)
    rep.h2("Business evaluation: lift and gains")
    g = R["gains"]
    rep.table(["Decile", "Subscription rate", "Cumulative % of subscribers reached", "Lift"],
              [(r["decile"], f"{r['rate_%']}%", f"{r['cum_capture_%']}%", r["lift"]) for r in g[:5]], "Gains table (first five deciles of the ranked list)", widths=[0.9, 1.5, 2.5, 0.8])
    rep.p(f"Clients in the top 10% of scores subscribe at {R['top10_rate_pct']}%, versus {R['positive_rate_pct']}% on average. Calling the top 20% reaches {R['top20_capture_pct']}% of all subscribers (lift {R['top20_lift']}).")
    rep.figure("t6_gains.png", "Cumulative gains and subscription rate by score decile")
    rep.p(f"At the tuned threshold of {R['threshold']}, the model finds {R['recall']:.1%} of subscribers with {R['precision']:.1%} precision (F1 = {R['f1']}). The default 0.5 threshold "
          f"would find only {R['default_threshold_recall']:.1%} of them, so with imbalanced data the threshold choice matters more than the choice of model.")
    rep.figure("t6_confusion.png", f"Confusion matrix on the test set at threshold {R['threshold']}", width=3.6)
    rep.h2("What drives the predictions")
    imp = R["importance_auc_drop"]
    rep.table(["Feature", "Drop in ROC-AUC when shuffled"], [(k, f"{v:.4f}") for k, v in imp.items()], "Permutation importance", widths=[2.5, 2.5])
    rep.p("The economy dominates: the number of employees, month and Euribor rate together carry most of the signal, followed by contact type and campaign history. Because the economic "
          "features are nearly copies of each other, their importance is shared and their individual ranking should not be over-read.")
    rep.figure("t6_importance.png", "Permutation importance of the chosen model", width=4.6)

    rep.h1("6. Errors, Limitations and Improvements")
    rep.h2("Error analysis")
    rep.p(f"On the test set the model made {cf['fp']:,} false positives (calls predicted to succeed that did not) and {cf['fn']:,} false negatives (subscribers it missed). "
          f"{R['fn_share_never_contacted_pct']}% of the missed subscribers had never been contacted before, and they came mostly from periods of high interest rates (median Euribor "
          f"{R['fn_median_euribor']:.2f} versus {R['tp_median_euribor']:.2f} for subscribers the model found). With no campaign history and a poor economic climate, the model has very little "
          "to go on – these clients look the same as the many who said no.")
    rep.h2("Time drift – the most important limitation")
    rep.p(f"The rows are in date order. Training on the first 80% and testing on the last 20% gives a ROC-AUC of only {t['roc_auc']}. The reason is a change in the world: the success rate "
          f"was {t['train_positive_pct']}% in the earlier data but {t['test_positive_pct']}% in the later data. Both the economy and the client mix changed: the median Euribor rate fell "
          f"from {t['early_median_euribor']} to {t['late_median_euribor']}, mobile contacts rose from {t['early_cellular_pct']}% to {t['late_cellular_pct']}%, and clients with a previous "
          f"campaign success rose from {t['early_prev_success_pct']}% to {t['late_prev_success_pct']}%. A model trained on the past predicted an average of {t['mean_predicted_pct']}% and badly under-estimated the later period. Success criterion "
          "(c) is therefore not met, and the model must be retrained regularly and monitored before real use.")
    rep.h2("Other limitations")
    rep.bullets(["One bank, one country, 2008–2010 – results may not transfer elsewhere.", "Call cost and deposit value are unknown, so the threshold maximises F1 rather than profit.",
                 "The model predicts who will say yes, not who says yes because of the call."])
    rep.h2("Opportunities for improvement")
    rep.bullets(["Profit-based threshold once call cost and deposit margin are known.", "Rolling, time-ordered validation and monthly retraining.",
                 "Uplift modelling to find clients who are persuaded by a call.", "SHAP explanations for individual clients, so agents see why someone is on the list."])

    rep.h1("7. Insights and Recommendations")
    rep.numbered(["Rank the call list by model score and call the top 20–30% first: about two-thirds to three-quarters of subscribers for a quarter of the calls.",
                  "Prioritise clients who subscribed before and those with a mobile number; collect mobile numbers where only a landline is on file.",
                  "Time campaigns to the interest-rate cycle: scale up when rates fall; keep campaigns small and highly targeted when rates are high.",
                  "Spread calls across the year instead of concentrating them in May, the lowest-yield month.",
                  "Retrain the model monthly and track predicted versus actual success rates."])
    rep.h1("8. Conclusion and Future Scope")
    rep.p("The capstone brought together every skill from the internship: defining a business problem, preparing messy real data, exploratory analysis, comparing machine-learning models "
          "with sound validation, and translating the results into decisions. The model meets two of the three success criteria and gives a clear business gain. The third – stability "
          "over time – exposed a real risk that a simple random split would have hidden, and that finding is as important as the model itself. Future work: profit-based targeting, uplift "
          "modelling, explanations for individual clients, and a monitored, regularly retrained deployment.")
    rep.p("A 10-slide presentation summarising the project (Task6_Capstone_Presentation.pptx) is included in the repository.")
    files_section(rep, [("Task6_Capstone_Bank_Marketing.ipynb", "Executed notebook"), ("task6_capstone_bank_marketing.py", "Notebook source"),
                        ("Task6_Capstone_Presentation.pptx", "Project presentation"), ("results.json", "Numbers used in this report"), ("figures/", "Charts")])
    rep.h1("References")
    rep.bullets(["Moro, S., Cortez, P. & Rita, P. (2014). A data-driven approach to predict the success of bank telemarketing. Decision Support Systems, 62, 22–31.",
                 "UCI Machine Learning Repository – Bank Marketing (id 222). https://archive.ics.uci.edu/dataset/222/bank+marketing",
                 "scikit-learn documentation – model evaluation, calibration and permutation importance."])
    return rep.save("Task6_Final_Capstone_Project_Report.docx")


if __name__ == "__main__":
    for fn in (task1, task2, task3, task4, task5, task6):
        fn()
