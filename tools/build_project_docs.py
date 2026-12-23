"""Build the Finance Root-Cause Analysis deliverables: the two-page management memo and the project report.
Numbers come from Project_Finance_Root_Cause_Analysis/results.json (written by the executed notebook)."""
import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

import build_reports as br

ROOT = Path(__file__).resolve().parents[1]
FOLDER = "Project_Finance_Root_Cause_Analysis"
P = ROOT / FOLDER
R = json.loads((P / "results.json").read_text())
H, T, EW = R["headline"], R["driver_tree"], dict(R["early_warning"])
from datetime import date as _d
nice = lambda iso: _d.fromisoformat(iso).strftime("%d %b %Y").lstrip("0")   # 2026-03-09 -> 9 Mar 2026
EW["first_alert"], EW["drop_week"] = nice(EW["first_alert"]), nice(EW["drop_week"])
EW["alerts"] = {k: nice(v) for k, v in EW["alerts"].items()}
H1, H2, H3, H4, H5 = R["H1"], R["H2"], R["H3"], R["H4"], R["H5"]
C = R["concentration"]; CA = R["causation"]
NAVY = RGBColor(0x1F, 0x3A, 0x5F)

RECS = [
    ("1", "Tighten Insta underwriting: bureau cut-off 700 for New-to-Credit, mandatory auto-debit (NACH) before disbursal, claw back DSA payouts on EMI-1/2 bounces",
     "Chief Risk Officer", "First-EMI bounce on new Insta loans < 10% (now ~27%); Insta CE ≥ 88% by Q4 FY27 (now 78.8%)"),
    ("2", "LAS margin discipline: daily LTV check, margin call at a 20% drawdown, 10% cap per small-cap scrip, automatic flag on pledges in companies that miss a results filing",
     "Head – LAS Desk", f"Stressed-pledge share back below 20% (now {H1['stressed_share_pct']['decline']}%); LAS CE ≥ 95.5% by Q4 FY27 (now {H1['las_ce_decl']}%)"),
    ("3", "Quarter-end posting SLA: post 99% of payments within 1 day; extra staff in the last week of every quarter",
     "Head – Operations", "Gap between payment-date and reported CE ≤ 1.3 pp at every quarter-end, starting Dec 2026"),
    ("4", "Fix the MIS: report CE on the customer payment date beside the posted figure; a single INR amount field at source; one KYC row per customer",
     "Head – MIS & Data", "From the Jan 2027 extract: 0 non-INR unit rows, 0 duplicate customer IDs"),
    ("5", "Adopt the weekly early-warning view (first-EMI bounce, stressed pledges, posting backlog) and review it every Monday",
     "Chief Risk Officer", "Live by 15 Jan 2027; every alert reviewed within 5 working days"),
]


def set_cell_font(table, size):
    for row in table.rows:
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.space_after = Pt(0)
                for r in p.runs: r.font.size = Pt(size)


# ====================================================================== two-page memo
def memo():
    d = Document()
    st = d.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(10); st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    st.paragraph_format.space_after = Pt(3)
    for s in ("Heading 1", "Heading 2"):
        d.styles[s].font.color.rgb = NAVY; d.styles[s].font.name = "Calibri"
    d.styles["Heading 2"].font.size = Pt(11.5)
    sec = d.sections[0]; sec.left_margin = sec.right_margin = Inches(0.75); sec.top_margin = sec.bottom_margin = Inches(0.6)

    t = d.add_paragraph(); r = t.add_run("ROOT-CAUSE MEMO – Why collection efficiency fell"); r.bold = True; r.font.size = Pt(15); r.font.color.rgb = NAVY
    hdr = d.add_paragraph()
    hdr.add_run("To: ").bold = True; hdr.add_run("Management Committee, Northbank Wealth Partners (fictional)   ")
    hdr.add_run("From: ").bold = True; hdr.add_run("Palla Chetana Reddy, Statistical Analyst   ")
    hdr.add_run("Date: ").bold = True; hdr.add_run("23 December 2026")

    d.add_heading("Bottom line", 2)
    d.add_paragraph(f"Collection efficiency (CE) fell from {H['baseline_ce']}% in FY26 to {H['decline_ce']}% in Q1–Q2 FY27 ({H['drop_pp']} pp), about "
                    f"₹{H['uncollected_cr']:.0f} crore less collected on time. Three causes explain {T['explained_pct']:.0f}% of the fall. The biggest is the "
                    f"new Insta Personal Loan ({T['insta_pct']:.0f}%), followed by stress on Loan Against Shares after the mid/small-cap sell-off ({T['las_pct']:.0f}%). "
                    f"A quarter-end posting backlog adds {T['timing_pct']:.0f}%, but it is a one-off. Silchar's collections team, the April rate reset and data "
                    "errors are not causes.")

    d.add_heading("What is driving the decline", 2)
    tb = d.add_table(rows=1, cols=4); tb.style = "Light Grid Accent 1"
    for i, h in enumerate(["Driver", "Impact on CE", "Share", "Type"]): tb.rows[0].cells[i].text = h
    for row in [("Insta Personal Loan (launched Feb 2026, 80% via DSAs)", f"{T['insta_pp']} pp", f"{T['insta_pct']:.0f}%", "Structural"),
                ("LAS: pledged shares > 20% below their 6-month high", f"{T['las_pp']} pp", f"{T['las_pct']:.0f}%", "Structural (market)"),
                ("Quarter-end posting backlog, Sep 2026", f"{T['timing_pp']} pp", f"{T['timing_pct']:.0f}%", "One-off"),
                ("Unexplained", f"{T['residual_pp']} pp", f"{T['residual_pct']:.0f}%", "–")]:
        c = tb.add_row().cells
        for i, v in enumerate(row): c[i].text = v
    set_cell_font(tb, 9)
    d.add_picture(str(P / "figures" / "driver_tree.png"), width=Inches(5.6)); d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

    bl = [("Insta:", f"New-to-Credit customers pay on time {H2['by_segment']['Insta Personal Loan']['New-to-Credit']}% of the time on Insta versus "
                     f"{H2['by_segment']['Personal Loan']['New-to-Credit']}% on our regular personal loan. Two-thirds of the shortfall is the first two EMIs "
                     f"(first-payment default), and the median bureau score at sanction is {H2['median_score']['Insta Personal Loan']:.0f} versus "
                     f"{H2['median_score']['Personal Loan']:.0f}."),
          ("LAS:", f"the on-time rate drops from 97.6% to 85.4% when a pledged share is more than 30% below its high. Stressed pledges rose from "
                   f"{H1['stressed_share_pct']['baseline']}% to {H1['stressed_share_pct']['decline']}% of LAS dues. More than half of the gap sits in shares "
                   "of companies that missed their quarterly results."),
          ("Posting:", f"customers paid on time, but the Sep 2026 quarter-end posting lag reached {H4['lag_qe_by_quarter']['2026Q3']} days "
                       f"(usually ~3). This reverses once payments post.")]
    for lead, txt in bl:
        p = d.add_paragraph(style="List Bullet"); p.add_run(lead + " ").bold = True; p.add_run(txt)

    d.add_heading("What we ruled out", 2)
    for lead, txt in [("Silchar team:", f"Silchar looks worst only because 40% of its book is Insta (the DSA partner is based there). Excluding Insta it "
                                        f"collects {H3['ce_ex_insta']['decline_silchar']}% vs {H3['ce_ex_insta']['decline_others']}% elsewhere (p = {H3['p_controlled']})."),
                      ("Rate reset:", f"floating and fixed loans changed by the same amount (difference {H5['did_pp']} pp, p = {H5['p']})."),
                      ("Data errors:", "mixed lakh/rupee units and duplicate KYC rows distort totals, but they shift the CE trend by less than 0.1 pp.")]:
        p = d.add_paragraph(style="List Bullet"); p.add_run(lead + " ").bold = True; p.add_run(txt)

    d.add_heading("Why Insta is a cause, not a coincidence", 2)
    d.add_paragraph(f"The gap began with the first Insta EMIs in March 2026. Branches that sold more Insta lost more CE, but with Insta removed their "
                    f"declines are unrelated to Insta share (placebo r = {CA['r_placebo']}, p = {CA['p_placebo']}). The same New-to-Credit customers kept "
                    f"paying their other loans ({CA['ntc_other_loans']['baseline']}% → {CA['ntc_other_loans']['decline']}%), and so did the "
                    f"{CA['both_customers']:,} customers who hold an Insta loan and another loan ({CA['both_other_loan_rates']['baseline']}% → "
                    f"{CA['both_other_loan_rates']['decline']}%). The effect survives controls for segment, bureau score and branch (odds ratio "
                    f"{H2['odds_ratio_insta']}), and it has a clear mechanism: a lower bureau cut-off and DSA sourcing.")

    d.add_heading("Recommendations", 2)
    rt = d.add_table(rows=1, cols=4); rt.style = "Light Grid Accent 1"
    for i, h in enumerate(["#", "Action", "Owner", "Measurable target"]): rt.rows[0].cells[i].text = h
    for row in RECS:
        c = rt.add_row().cells
        for i, v in enumerate(row): c[i].text = v
    set_cell_font(rt, 8.5)
    for row in rt.rows:
        for i, w in enumerate([0.3, 3.1, 1.2, 2.4]): row.cells[i].width = Inches(w)

    d.add_heading("We could have seen this coming", 2)
    d.add_paragraph(f"A weekly first-EMI bounce-rate indicator crossed its alert line in the week of {EW['first_alert']}, {EW['lead_weeks']:.0f} weeks "
                    f"before the headline drop showed (week of {EW['drop_week']}). Recommendation 5 makes this a standing Monday review.")
    p = d.add_paragraph(); r = p.add_run("Data note: the firm is fictional and the data simulated for the YuvaIntern brief. Full analysis, driver tree and hypothesis log: "
                                         f"{br.REPO}/tree/main/{FOLDER}"); r.italic = True; r.font.size = Pt(8)
    out = br.OUT / "Root_Cause_Memo_2_pages.docx"; d.save(out); print("saved", out.name)
    d.save(P / "Root_Cause_Memo.docx")


# ====================================================================== project report
def report():
    rep = br.Report("Internship Project", "Finance Root-Cause Analysis", FOLDER,
                    "Why did a Guwahati wealth-management firm's collection efficiency fall – and what should management do?")
    rep.h1("Executive Summary")
    rep.p(f"Over the last two quarters, collection efficiency (CE) at Northbank Wealth Partners (a fictional Guwahati firm) fell from {H['baseline_ce']}% "
          f"to {H['decline_ce']}% ({H['drop_pp']} pp), about ₹{H['uncollected_cr']:.0f} crore less collected on time. Each manager blamed a different cause. "
          "I wrote down six testable hypotheses before touching the data, cleaned and joined five sources (about 967,000 rows), located where the decline is "
          "concentrated, tested each hypothesis statistically and built a driver tree.")
    rep.bullets([("Top driver – Insta Personal Loan:", f"{T['insta_pp']} pp ({T['insta_pct']:.0f}% of the decline). A new digital product sold mostly through DSAs, with a lower bureau cut-off and many first-payment defaults."),
                 ("Second – Loan Against Shares stress:", f"{T['las_pp']} pp ({T['las_pct']:.0f}%). The mid/small-cap sell-off pushed pledged shares far below their highs, and borrowers then missed EMIs."),
                 ("One-off – quarter-end posting backlog:", f"{T['timing_pp']} pp ({T['timing_pct']:.0f}%). Customers paid on time, but the September 2026 backlog delayed posting."),
                 ("Rejected:", "Silchar collections team (a product-mix illusion), the April floating-rate reset, and data artefacts."),
                 ("Coverage:", f"the driver tree explains {T['explained_pct']}% of the decline (target ≥ 80%)."),
                 ("Early warning:", f"a weekly first-EMI bounce indicator would have flagged the problem {EW['lead_weeks']:.0f} weeks before the headline drop (target ≥ 4).")])
    rep.p("Five recommendations follow, each with an owner and a measurable target (Section 10).")

    rep.h1("1. Problem Statement and Approach")
    rep.p("Headline metric – Collection Efficiency, as defined in the firm's MIS: the amount collected and posted within 5 days of the due date, divided by the "
          "amount due, for EMIs falling due in the period. Baseline = FY26 (Apr 2025 – Mar 2026); decline period = Q1 + Q2 FY27 (Apr – Sep 2026).")
    rep.p("Goal: find the real drivers of the decline, measure how much each explains, separate one-off events from structural trends, and recommend actions "
          "with an owner and a target. Success: the driver tree explains at least 80% of the decline, every rejected hypothesis is documented with evidence, "
          "and every recommendation has an owner and a measurable target.")
    rep.p("YuvaIntern's brief describes a fictional firm and supplies no data, so I generated a realistic simulated dataset that matches the brief "
          "(generate_data.py, fixed seed): loans, repayments, daily stock prices, quarterly company financial statements and customer KYC, including the stated "
          "quality problems – missing quarterly results, amounts in lakhs and rupees mixed, and duplicate KYC rows. The analysis notebook works only from these raw tables.",
          bold_lead="Data note.")
    rep.p("Order of work: the problem statement and hypotheses were committed to the GitHub repository before the data and the analysis, so the commit "
          "history shows the hypotheses were not written to fit the results.")

    rep.h1("2. Hypotheses (Written Before Touching the Data)")
    rep.table(["ID", "Raised by", "Hypothesis", "Planned test"], [
        ("H1", "Head of Lending", "Falling prices of pledged shares push LAS borrowers into missed EMIs", "Dose-response, chi-square, logistic regression"),
        ("H2", "Chief Risk Officer", "The new Insta Personal Loan brought in weak borrowers", "Same-segment comparison, first-EMI bounce, logistic regression with controls"),
        ("H3", "Regional Manager", "The Silchar collections team is underperforming", "Branch t-test, then the same comparison within products"),
        ("H4", "Head of Operations", "A quarter-end posting backlog, not customer behaviour", "Posting date vs payment date; lag t-tests"),
        ("H5", "CFO", "The April 2026 floating-rate reset caused delays", "Difference-in-differences, floating vs fixed"),
        ("H6", "Data team", "The decline is partly a data artefact (units, duplicate KYC)", "Raw vs cleaned CE over time")],
        "Pre-registered hypotheses (full log in hypothesis_log.md)", widths=[0.4, 1.2, 2.7, 2.2])

    rep.h1("3. Data Sources, Cleaning and Joining")
    rc = R["row_counts"]; k = R["kyc"]; u = R["units"]
    rep.table(["Source", "Rows", "Key issue found", "Fix"], [
        ("Customer KYC", f"{rc['customer_kyc']:,}", f"{k['dup_customers']:,} customers have two KYC rows; branch names in mixed case with stray spaces", "Keep the latest KYC row; normalise branch text"),
        ("Loans", f"{rc['loans']:,}", f"{u['loan_lakh_rows']:,} sanction amounts typed in lakhs ('Lakhs', 'L', 'lakh')", "Convert to rupees"),
        ("Repayments", f"{rc['repayments']:,}", f"{u['repay_lakh_rows']:,} rows in lakhs; {u['repay_blank_unit']:,} with a blank unit", "Convert; blank unit + amount < 100 ⇒ lakhs (rule 100% correct on known rows)"),
        ("Stock prices", f"{rc['stock_prices']:,}", "Daily closes for 120 pledged companies", "Drawdown vs 6-month (120-day) high at each due date"),
        ("Company financials", f"{rc['company_financials']:,}", f"{R['missing_fin_quarters']} company-quarters missing; one vendor reports in ₹ lakh not ₹ crore", f"Flag {R['missed_filers']} companies that missed FY26 Q4 / FY27 Q1 results; convert units")],
        "Data quality issues and fixes", widths=[1.2, 0.8, 2.6, 1.9])
    rep.p(f"Why de-duplication matters: joining loans to the raw KYC table turns {rc['loans']:,} loans into {rc['loans'] + k['naive_join_extra_rows']:,} rows – "
          f"{k['naive_join_extra_rows']:,} phantom loans, and {R['H6']['phantom_rows']:,} phantom EMI rows. All joins are checked with validate='many_to_one' and a row-count assertion.")

    rep.h1("4. Where Is the Decline Concentrated?")
    q = R["ce_by_quarter"]
    rep.table(["Quarter", "Reported CE %", "CE on payment date %", "Amount due (₹ cr)"], [(k_, v["CE_MIS_%"], v["CE_value_date_%"], f"{v['amount_due_cr']:.0f}") for k_, v in q.items()],
              "Collection efficiency by quarter", widths=[1.2, 1.5, 1.8, 1.5])
    rep.figure("headline_monthly.png", "Monthly CE – reported vs on customer payment date")
    rep.p("Each change is split into a rate effect (the group itself collected worse) and a mix effect (its share of money due changed); together they add up exactly to the total.")
    for dim, title in [("product", "product"), ("branch", "branch"), ("segment", "customer segment"), ("channel", "sales channel")]:
        rows = [(n, f"{v['share_base_%']:.1f}", f"{v['share_decl_%']:.1f}", f"{v['CE_base']:.2f}", f"{v['CE_decl']:.2f}", f"{v['rate_pp']:+.2f}", f"{v['mix_pp']:+.2f}", f"{v['share_of_drop_%']:.0f}%")
                for n, v in C[dim].items()]
        rep.table([title.capitalize(), "Share B %", "Share D %", "CE B", "CE D", "Rate pp", "Mix pp", "Share of drop"], rows,
                  f"Decline by {title} (B = baseline, D = decline period; reported CE)", widths=[1.8, 0.65, 0.65, 0.6, 0.6, 0.65, 0.65, 0.8])
    pi = C["product"]["Insta Personal Loan"]; pl = C["product"]["Loan Against Shares"]; sl = C["branch"]["Silchar"]; nt = C["segment"]["New-to-Credit"]
    rep.bullets([f"By product, Insta accounts for {pi['share_of_drop_%']:.0f}% of the reported drop, almost all of it a mix effect ({pi['mix_pp']:+.2f} pp): it went from {pi['share_base_%']:.1f}% to {pi['share_decl_%']:.1f}% of money due while collecting only ~77%.",
                 f"Loan Against Shares accounts for {pl['share_of_drop_%']:.0f}%, a rate effect: its own CE fell from {pl['CE_base']:.2f}% to {pl['CE_decl']:.2f}%.",
                 f"Silchar accounts for {sl['share_of_drop_%']:.0f}% of the branch decline (CE {sl['CE_base']:.2f}% → {sl['CE_decl']:.2f}%). Section 5 shows why this is product mix, not the team.",
                 f"New-to-Credit customers and the DSA channel stand out, both because Insta is concentrated there."])
    rep.figure("concentration.png", "Contribution to the CE change by product, branch and segment")
    rep.figure("ce_by_product.png", "CE by product over time (payment date)")

    rep.h1("5. Hypothesis Tests")
    rep.h2("H1 – Pledged-share prices (accepted, structural)")
    dose = H1["dose"]
    rep.table(["Drawdown of pledged share", "EMIs", "On time %"], [(k_, f"{v['EMIs']:,}", f"{v['on_time_pct']:.2f}") for k_, v in dose.items()], "LAS dose-response", widths=[2, 1.2, 1.2])
    rep.p(f"On-time payment falls sharply once a pledged share is more than 20% below its 6-month high, and steeply beyond 30% (χ² = {H1['chi2']:,}, p < 0.001; logistic "
          f"coefficient {H1['coef_drawdown']}, p < 0.001, controlling for segment, bureau score and company size). The same relationship existed in FY26 (coefficient "
          f"{H1['coef_drawdown_baseline']}), so the mechanism is not new; what changed is exposure. The share of LAS money due on stressed pledges rose from "
          f"{H1['stressed_share_pct']['baseline']}% to {H1['stressed_share_pct']['decline']}%. The financial statements add the reason: the {R['missed_filers']} companies "
          f"that missed FY26 Q4 / FY27 Q1 results fell {abs(H1['missed_filer_fall']):.0%} between mid-April and mid-August, against {abs(H1['other_midsmall_fall']):.0%} for "
          f"other mid/small caps (p < 0.001), while large caps rose {H1['large_fall']:.0%}.")
    rep.figure("h1_las.png", "LAS on-time rate by drawdown (left); average pledged share price by size (right)")
    rep.h2("H2 – Insta Personal Loan (accepted, top driver)")
    seg = H2["by_segment"]
    rep.table(["Segment", "Insta on time %", "Personal Loan on time %"], [(s_, seg["Insta Personal Loan"][s_], seg["Personal Loan"][s_]) for s_ in seg["Insta Personal Loan"]],
              "Same customers, different product (decline period)", widths=[2, 1.6, 1.8])
    rep.p(f"In every segment and every bureau-score band, Insta customers pay on time far less often (χ² = {H2['chi2']:,}, p < 0.001). After controlling for segment, "
          f"bureau score and branch, the odds of paying on time on Insta are {H2['odds_ratio_insta']} times those on a regular personal loan (p < 0.001). The problem is "
          f"concentrated in the first two EMIs ({H2['insta_by_emi_no']['1']}% and {H2['insta_by_emi_no']['2']}% on time, then {H2['insta_by_emi_no']['3']}%), the classic "
          f"sign of weak underwriting. The median bureau score at sanction is {H2['median_score']['Insta Personal Loan']:.0f} versus {H2['median_score']['Personal Loan']:.0f}, "
          f"and {H2['insta_dsa_share_pct']:.0f}% of Insta loans came through DSAs.")
    rep.h2("H3 – Silchar branch (rejected)")
    rep.p(f"On raw numbers Silchar looks guilty: its monthly CE gap versus other branches went from {H3['gap_base']:+.2f} pp to {H3['gap_decl']:+.2f} pp (t-test p < 0.001). "
          f"But {H3['insta_share_silchar']:.0f}% of Silchar's money due is Insta, against {H3['insta_share_others']:.0f}% elsewhere, because the main Insta DSA partner is based there. "
          f"Excluding Insta, Silchar collected {H3['ce_ex_insta']['decline_silchar']}% against {H3['ce_ex_insta']['decline_others']}% for other branches. In a logistic regression with "
          f"product, segment and bureau-score controls, the Silchar coefficient drops from {H3['coef_raw']} to {H3['coef_controlled']} (p = {H3['p_controlled']}). This is "
          "Simpson's paradox: the branch carries a riskier product mix; its team performs like everyone else.")
    rep.h2("H4 – Quarter-end posting backlog (partly accepted, one-off)")
    lag = H4["lag_qe_by_quarter"]
    rep.p(f"Payments are normally posted about {H4['lag_other_weeks']} days after the customer pays, and about 3 days in quarter-end weeks. At the end of September 2026 "
          f"the lag reached {lag['2026Q3']} days (p < 0.001 against earlier quarter-ends). The gap between payment-date CE and reported CE was 1.2–1.3 pp in every quarter "
          f"until Q2 FY27, when it reached {H4['gap_by_quarter']['FY27Q2']} pp. Customer behaviour did not cause this part: it is a one-off operational delay that reverses once payments post.")
    rep.h2("H5 – Floating-rate reset (rejected)")
    cl = H5["cells"]
    rep.table(["", "Fixed", "Floating"], [("Before Apr 2026 (on time %)", cl["before_fixed"], cl["before_floating"]), ("After Apr 2026 (on time %)", cl["after_fixed"], cl["after_floating"])],
              "Difference-in-differences (excluding Insta and stressed LAS)", widths=[2.4, 1.2, 1.2])
    rep.p(f"Floating and fixed loans moved together: the difference-in-differences is {H5['did_pp']} pp and the logistic interaction term is not significant "
          f"(coefficient {H5['coef']}, p = {H5['p']}). The reset raised EMIs but did not change payment behaviour.")
    rep.h2("H6 – Data artefact (rejected as a cause; cleaning still required)")
    cmp6 = R["H6"]["comparison"]
    rep.table(["Quarter", "Raw naive CE %", "Cleaned CE %", "Difference"], [(k_, v["raw_naive"], v["cleaned"], f"{v['difference']:+.2f}") for k_, v in cmp6.items()],
              "Raw vs cleaned CE", widths=[1.2, 1.5, 1.5, 1.2])
    rep.p("The naive calculation never differs from the cleaned one by more than 0.1 pp, and the share of rows recorded in lakhs is flat at 11–12% every quarter. "
          "The data problems are real and would corrupt any rupee totals or loan counts, but they do not create the downward trend.")

    rep.h1("6. Driver Tree")
    rep.figure("driver_tree.png", "Driver tree of the decline", width=6.5)
    rep.p("Method: sequential counterfactuals. (1) Posting backlog = change in reported CE minus change in CE on the customer's payment date. (2) Insta = change in "
          "payment-date CE with and without Insta loans. (3) LAS stress = stressed LAS EMIs given the on-time rate of unstressed LAS EMIs in the same period. "
          "(4) Residual = the rest.")
    rep.table(["Driver", "pp", "% of decline", "Type"], [("Insta Personal Loan", T["insta_pp"], f"{T['insta_pct']}%", "Structural"),
                                                         ("LAS pledged-share stress", T["las_pp"], f"{T['las_pct']}%", "Structural (market)"),
                                                         ("Quarter-end posting backlog", T["timing_pp"], f"{T['timing_pct']}%", "One-off"),
                                                         ("Residual", T["residual_pp"], f"{T['residual_pct']}%", "–"),
                                                         ("Total", T["total_pp"], "100%", "")], "Driver tree values", widths=[2.4, 0.8, 1.1, 1.6])
    alt = R["driver_tree_alt_order"]
    rep.p(f"The tree explains {T['explained_pct']}% of the decline, above the 80% target. Robustness: removing LAS before Insta gives Insta {alt['insta_pp']} pp and LAS "
          f"{alt['las_pp']} pp, so the ranking does not depend on the order. Inside the branches: {T['insta_early_emi_share']:.0%} of the Insta shortfall comes from the first two "
          f"EMIs; {T['las_deep_share']:.0%} of the LAS gap from drawdowns beyond 30%, and {T['las_missed_filer_share']:.0%} from shares of companies that missed their results.")

    rep.h1("7. One-off Events vs Structural Trends")
    rep.figure("oneoff_vs_structural.png", "Weekly CE (top) and the posting-delay gap (bottom); dotted lines = quarter ends")
    o = R["oneoff"]
    rep.p(f"The posting gap is zero in a normal week and spikes only in quarter-end weeks (up to {max(o['qe_gap_weeks'].values()):.0f} pp in the last week of September 2026), then "
          f"disappears – the signature of a one-off. The payment-date line, by contrast, falls steadily through the decline period ({o['structural_slope_pp_per_month']} pp per month, "
          f"p = {o['slope_p']}), the signature of a structural trend. Of the two structural drivers, Insta is internal and fixable; LAS stress is market-driven and will "
          "partly unwind if prices recover, but the firm's exposure to it is a policy choice.")

    rep.h1("8. Early-Warning View (Stretch Requirement)")
    rep.figure("early_warning.png", "Weekly early-warning indicators with alert thresholds (red dashed) and alert dates (red lines)", width=6.3)
    a = EW["alerts"]
    rep.p("Three leading indicators are computed weekly: first-EMI bounce rate (all products), the share of LAS money due on stressed pledges, and the share of payments "
          "posted more than 2 days late. Rule: alert when an indicator is above its baseline mean + 3 standard deviations for two weeks in a row (baseline Apr 2025 – Jan 2026). "
          "The headline is flagged when 4-week rolling CE falls below its baseline mean − 3 standard deviations.")
    rep.table(["Signal", "Week flagged"], [("First-EMI bounce rate alert", a["first_emi_bounce_%"]), ("Stressed-pledge share alert", a["stressed_pledge_%"]),
                                           ("Posting backlog alert", a["posting_backlog_%"]), ("Headline CE drop visible", EW["drop_week"])], "Alert timeline", widths=[2.6, 1.6])
    rep.p(f"The first-EMI bounce indicator would have flagged the problem {EW['lead_weeks']:.0f} weeks before the headline drop – well beyond the 4-week requirement. "
          "The weekly series is saved as early_warning_weekly.csv.")

    rep.h1("9. Why the Top Driver Is a Cause, Not Just a Correlation")
    rep.numbered([f"Timing: the gap appears with the first Insta EMIs in March 2026, before the headline decline.",
                  f"Dose-response: branches with a higher Insta share lost more CE (r = {CA['r_dose']}). With only eight branches, and Silchar the only one with a high Insta share, this is close to a two-group comparison, so on its own it is weak evidence; the placebo test below is the stronger check.",
                  f"Placebo: with Insta removed, branch declines are unrelated to Insta share (r = {CA['r_placebo']}, p = {CA['p_placebo']}).",
                  f"Comparison group: New-to-Credit customers' other loans did not deteriorate ({CA['ntc_other_loans']['baseline']}% → {CA['ntc_other_loans']['decline']}%), and the "
                  f"{CA['both_customers']:,} customers holding both an Insta and another loan kept paying the other loan ({CA['both_other_loan_rates']['baseline']}% → "
                  f"{CA['both_other_loan_rates']['decline']}%). The borrowers did not get worse in general; the problem sits with this product.",
                  f"Controls: the effect holds after controlling for segment, bureau score and branch (odds ratio {H2['odds_ratio_insta']}).",
                  "Mechanism: lower bureau cut-offs and DSA sourcing → first-payment defaults, visible at EMIs 1–2 and easing afterwards."])
    rep.figure("causation_dose.png", "Branch dose-response and placebo", width=4.6)

    rep.h1("10. Recommendations")
    rep.table(["#", "Action", "Owner", "Measurable target"], RECS, "Recommendations with owners and targets", widths=[0.3, 3.0, 1.2, 2.0])
    rep.p(f"Expected effect: cutting Insta first-payment defaults alone addresses about {abs(T['insta_pp']) * T['insta_early_emi_share']:.1f} pp of CE (the share of the Insta driver from EMIs 1–2). "
          "No action is recommended against the Silchar collections team; its performance matches other branches once product mix is accounted for.")

    rep.h1("11. Limitations")
    rep.bullets(["The firm and its data are simulated for this brief, so the specific numbers illustrate the method rather than a real company.",
                 "Driver attribution is sequential; the order was tested both ways and the ranking held, but exact shares vary by a few points.",
                 "The analysis covers 18 months of EMIs; seasonality (e.g. festival months) could not be estimated with this history.",
                 "Recommendations should be piloted (for example, a stricter cut-off on half of new DSA files) before full rollout, to measure their effect."])

    rep.h1("12. Deliverables")
    rep.table(["File", "Contents"], [("Root_Cause_Analysis.ipynb", "Analysis notebook (executed)"), ("root_cause_analysis.py", "Notebook source"),
                                     ("figures/driver_tree.png", "Driver tree diagram"), ("hypothesis_log.md", "Hypothesis log: Part A pre-registered, Part B results"),
                                     ("Root_Cause_Memo.docx", "Two-page root-cause memo for management"), ("figures/early_warning.png, early_warning_weekly.csv", "Weekly early-warning view"),
                                     ("generate_data.py, data/", "Simulated dataset and its generator"), ("results.json", "Every number in this report")], "Deliverables", widths=[2.6, 3.9])
    rep.p(f"Repository: {br.REPO}/tree/main/{FOLDER}. To reproduce: pip install -r requirements.txt, then run generate_data.py and the notebook.")
    rep.save("Project_Finance_Root_Cause_Analysis_Report.docx")


if __name__ == "__main__":
    memo(); report()
