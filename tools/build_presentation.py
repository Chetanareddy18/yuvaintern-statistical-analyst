"""Build the Task 6 capstone slide deck from the executed notebook's results and figures."""
import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
T6 = ROOT / "Task6_Capstone_Project"
R = json.loads((T6 / "results.json").read_text())
FIG = T6 / "figures"

NAVY, GREY, ACCENT = RGBColor(0x1F, 0x3A, 0x5F), RGBColor(0x44, 0x44, 0x44), RGBColor(0x2E, 0x86, 0x6B)
prs = Presentation(); prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def add_title(slide, text, sub=None):
    bar = slide.shapes.add_shape(1, 0, 0, prs.slide_width, Inches(0.12)); bar.fill.solid(); bar.fill.fore_color.rgb = ACCENT; bar.line.fill.background()
    tb = slide.shapes.add_textbox(Inches(0.6), Inches(0.35), Inches(12), Inches(0.9)).text_frame
    tb.text = text; p = tb.paragraphs[0]; p.font.size = Pt(30); p.font.bold = True; p.font.color.rgb = NAVY
    if sub:
        q = tb.add_paragraph(); q.text = sub; q.font.size = Pt(15); q.font.color.rgb = GREY


def bullets(slide, items, left=0.6, top=1.5, width=12, height=5.5, size=19):
    tf = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height)).text_frame; tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = "•  " + it; p.font.size = Pt(size); p.font.color.rgb = GREY; p.space_after = Pt(10)


def slide_with_image(title, img, items, sub=None, img_w=7.6):
    s = prs.slides.add_slide(BLANK); add_title(s, title, sub)
    pic = s.shapes.add_picture(str(FIG / img), Inches(0.4), Inches(1.5), width=Inches(img_w))
    max_h = Inches(5.7)
    if pic.height > max_h:                       # too tall: shrink to fit
        pic.width = int(pic.width * max_h / pic.height); pic.height = max_h
    else:                                         # short and wide: stretch to fill height, up to 9.6 in wide
        scale = min(max_h / pic.height, Inches(9.6) / pic.width)
        pic.width, pic.height = int(pic.width * scale), int(pic.height * scale)
    left = pic.width / 914400 + 0.7
    bullets(s, items, left=left, top=1.7, width=13.333 - left - 0.4, size=16)


# 1 title
s = prs.slides.add_slide(BLANK)
bg = s.shapes.add_shape(1, 0, 0, prs.slide_width, prs.slide_height); bg.fill.solid(); bg.fill.fore_color.rgb = NAVY; bg.line.fill.background()
tf = s.shapes.add_textbox(Inches(0.8), Inches(2.2), Inches(11.5), Inches(3)).text_frame; tf.word_wrap = True
tf.text = "Who Will Subscribe?"; tf.paragraphs[0].font.size = Pt(48); tf.paragraphs[0].font.bold = True; tf.paragraphs[0].font.color.rgb = RGBColor(255, 255, 255)
for line, size in [("Targeting a bank's term-deposit phone campaign with machine learning", 22),
                   ("Capstone project – Statistical Analyst Internship, YuvaIntern", 16), ("Palla Chetana Reddy", 16)]:
    p = tf.add_paragraph(); p.text = line; p.font.size = Pt(size); p.font.color.rgb = RGBColor(0xDD, 0xE6, 0xEE)

# 2 problem
s = prs.slides.add_slide(BLANK); add_title(s, "The problem", "Only about 1 in 9 calls ends in a sale")
bullets(s, [f"41,188 phone contacts by a Portuguese bank, May 2008 – Nov 2010 (UCI Bank Marketing)",
            f"Only {R['positive_rate_pct']}% of calls led to a term-deposit subscription",
            "Goal: rank clients before the call so agents phone the most promising first",
            "Call duration removed: it is only known after the call and would leak the answer",
            "Success = AUC clearly above chance, lift ≥ 2 in the top 20 %, stable over time"])

# 3 data prep
s = prs.slides.add_slide(BLANK); add_title(s, "Data preparation")
bullets(s, [f"{R['duplicates']} duplicate rows removed → {R['rows_after_dedup']:,} rows",
            f"'unknown' kept as its own category (e.g. {R['unknown_counts']['default']:,} unknown credit-default values carry signal)",
            "pdays = 999 means 'never contacted' – turned into a flag instead of a number",
            "Number of calls capped at 10 to tame a long tail",
            f"Macro indicators strongly correlated (Euribor vs employees ρ = {R['corr_euribor_employed']})"])

# 4 EDA
slide_with_image("What the data says", "t6_eda.png",
                 [f"Previous success → {R['rate_by_poutcome']['success']}% subscribe",
                  f"Mobile {R['rate_by_contact']['cellular']}% vs landline {R['rate_by_contact']['telephone']}%",
                  f"Students {R['rate_by_job_top']['student']}%, retirees {R['rate_by_job_top']['retired']}%",
                  f"May: busiest month, worst rate ({R['rate_by_month']['may']}%)",
                  "Low interest rates → far higher success"], img_w=7.8)

# 5 models
ms = R["model_scores"]
s = prs.slides.add_slide(BLANK); add_title(s, "Models compared", "Stratified 75/25 split, 5-fold cross-validation on the training part")
rows = [("Model", "CV ROC-AUC", "Test ROC-AUC", "Test PR-AUC", "Brier")] + [
    (m, f"{v['cv_auc_mean']:.3f} ± {v['cv_auc_std']:.3f}", f"{v['test_roc_auc']:.3f}", f"{v['test_pr_auc']:.3f}", f"{v['brier']:.3f}") for m, v in ms.items()]
tbl = s.shapes.add_table(len(rows), 5, Inches(0.8), Inches(1.8), Inches(11.7), Inches(2.2)).table
for i, r in enumerate(rows):
    for j, val in enumerate(r):
        c = tbl.cell(i, j); c.text = val; c.text_frame.paragraphs[0].font.size = Pt(16); c.text_frame.paragraphs[0].font.bold = i == 0
bullets(s, [f"No-skill PR-AUC = {R['no_skill_pr_auc']}; chosen model: {R['best_model']}",
            "Gradient boosting chosen: same AUC as the forest but far better-calibrated probabilities"], top=4.4, size=17)

# 6 curves
slide_with_image("How good is the ranking?", "t6_roc_pr_calibration.png",
                 [f"ROC-AUC {ms[R['best_model']]['test_roc_auc']:.3f}", f"PR-AUC {ms[R['best_model']]['test_pr_auc']:.3f} (≈ {ms[R['best_model']]['test_pr_auc']/R['no_skill_pr_auc']:.1f}× no-skill)",
                  "Calibration close to the diagonal"], img_w=9.4)

# 7 business value
slide_with_image("Business value: call the top of the list first", "t6_gains.png",
                 [f"Top 10 % of clients: {R['top10_rate_pct']}% subscribe", f"Top 20 % reaches {R['top20_capture_pct']}% of all subscribers (lift {R['top20_lift']})",
                  f"Threshold {R['threshold']}: recall {R['recall']:.0%}, precision {R['precision']:.0%}", f"Default 0.5 threshold would find only {R['default_threshold_recall']:.0%}"], img_w=8.4)

# 8 drivers
slide_with_image("What drives the prediction", "t6_importance.png",
                 ["Economy first: employees, month, Euribor", "Contact type (mobile vs landline)", "Campaign history (pdays, previous)",
                  "Shared importance among correlated macro features – do not over-read the order"], img_w=6.5)

# 9 limitations
t = R["temporal"]
s = prs.slides.add_slide(BLANK); add_title(s, "Errors and limitations")
bullets(s, [f"Missed subscribers: {R['fn_share_never_contacted_pct']}% were first-time contacts in high-rate periods (median Euribor {R['fn_median_euribor']:.2f} vs {R['tp_median_euribor']:.2f})",
            f"Time drift: success rate {t['train_positive_pct']}% in older data vs {t['test_positive_pct']}% in the latest 20 % of rows",
            f"Trained on the past, AUC on the latest period drops to {t['roc_auc']} – retraining and monitoring are required",
            "One bank, 2008–2010, no call-cost data → threshold tuned on F1, not profit"])

# 10 recommendations
s = prs.slides.add_slide(BLANK); add_title(s, "Recommendations and next steps")
bullets(s, ["Rank the call list by score; call the top 20–30 % first",
            "Prioritise past subscribers and mobile numbers",
            "Scale campaigns up when interest rates fall, keep them small and targeted when rates are high",
            "Spread calling across the year instead of the low-yield May rush",
            "Retrain monthly; track predicted vs actual success rate",
            "Next: profit-based threshold, uplift modelling, SHAP explanations, rolling time validation"])

out = T6 / "Task6_Capstone_Presentation.pptx"; prs.save(out); print("saved", out)
