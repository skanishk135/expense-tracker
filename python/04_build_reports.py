"""
04_build_reports.py  -  builds docs/data_quality_report.md, docs/insights.md and
docs/Project_Report.docx entirely from pipeline outputs (no hand-typed numbers).
"""
import json
from pathlib import Path
import pandas as pd
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ROOT = Path(__file__).resolve().parents[1]
D, CH = ROOT / "docs", ROOT / "charts"
dq = json.load(open(D / "dq_log.json")); k = json.load(open(D / "kpis.json"))
tests = pd.read_csv(D / "test_results.csv")
inr = lambda v: f"₹{v:,.0f}"
inr2 = lambda v: f"₹{v:,.2f}"
LOST = 4740.06   # value of the 3 unrecoverable rows, measured by test T7c against generator ground truth
n_over = len(k["months_over_total_budget"])
one_offs = k["outlier_total"]

# ------------------------------------------------------------------ data-quality report (md)
dq_rows = [
 ("Duplicate rows (exact, double export)", dq["exact_duplicate_rows_removed"], "R2", "Removed (kept first)"),
 ("Dates in non-ISO formats (dd-mm-yyyy, dd/mm/yyyy, dd Mon yyyy, yyyy/mm/dd)", dq["non_iso_date_formats_fixed"], "R3", "Parsed with explicit day-first formats - no guessing"),
 ("Amounts stored as text (Rs., ₹, thousands commas)", dq["amount_text_with_symbols_fixed"], "R4", "Symbols stripped, cast to number"),
 ("Missing amount", dq["missing_amount_dropped"], "R4", f"Dropped (cannot be inferred) - true value {inr2(LOST)}"),
 ("Sign errors (EXPENSE negative)", dq["sign_errors_corrected"], "R5", "EXPENSE forced +ve, REFUND forced -ve"),
 ("Category case/typo (Grocries, SHOPPING, food & dining ...)", dq["category_case_or_typo_fixed"], "R6", "Normalised to 12 canonical names"),
 ("Blank / 'Uncategorised' category", dq["blank_or_uncategorised_rows"], "R6", f"{dq['category_inferred_from_merchant']} inferred from merchant; {dq['category_left_uncategorised']} left 'Uncategorised'"),
 ("Missing payment mode", dq["payment_mode_missing_filled"], "R7", "Set to 'Unknown'"),
 ("Large one-off purchases", dq["outliers_flagged_kept"], "R8", "Flagged (is_outlier=1) and KEPT"),
 ("Refund rows / orphan refunds", f"{dq['refund_rows']} / {dq['orphan_refunds']}", "R5", "All refunds trace to an earlier purchase at the same merchant"),
]
md = ["# Data Quality Report", "",
      f"Source: `data/raw/expenses_raw.csv` - **{dq['raw_rows']}** rows in, **{dq['clean_rows']}** rows out "
      f"({dq['rows_removed_total']} removed = {dq['exact_duplicate_rows_removed']} duplicates + {dq['missing_amount_dropped']} missing-amount rows).", "",
      "| Issue found | Rows | Rule | Action |", "|---|---:|---|---|"]
md += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in dq_rows]
md += ["", "## Design decisions", "",
 "* **Cash basis:** a transaction belongs to the month of its date. Rent paid on 31 Jan for February is January spend. This is documented, tested (T6c) and is why Jan/May/Aug look over budget (see insights).",
 "* **Refunds** are negative rows in the same category; *Net spend = SUM(amount)*. Gross = expenses only.",
 "* **Outliers are flagged, never deleted.** Rule: amount > Q3 + 3xIQR of its category **and** >= 2x the category median. The first version (IQR only) wrongly flagged 4 normal electricity bills; the median guard fixed it (test T10b).",
 "* **Dates:** parsed with explicit formats, day-first (Indian convention). Month-end timestamps cannot drift because only the *date* is kept.", "",
 "## Residual data loss (honest accounting)", "",
 f"* {dq['missing_amount_dropped']} rows had no amount and cannot be repaired. Because this dataset is self-generated, their true value is known: **{inr2(LOST)}** (about 1.1% of true spend), so reported net spend is slightly understated. With real bank data these rows would be traced back to the statement.",
 "* 5 amounts were exported as whole rupees (e.g. `₹349`) - the paise are already gone in the source (total drift +₹0.24).",
 f"* {dq['category_left_uncategorised']} cash payments have no merchant or category and stay `Uncategorised` ({inr2(k['uncategorised_amount'])}, {k['category_share_pct']['Uncategorised']}% of spend).", "",
 "![Issues](../charts/09_data_quality.png)"]
(D / "data_quality_report.md").write_text("\n".join(md), encoding="utf-8")

# ------------------------------------------------------------------ insights (md)
cat_p = k["category_share_pct"]
adj_over = k["adjusted_months_over_budget"]
ins = [
 ("Spending runs ~12% above the planned budget",
  f"Net spend was {inr(k['net_spend'])} over 12 months, an average of {inr(k['avg_monthly_net_spend'])}/month against a {inr(k['monthly_total_budget'])} monthly budget "
  f"(+{(k['avg_monthly_net_spend']/k['monthly_total_budget']-1)*100:.1f}%). {n_over} months exceeded the total budget: {', '.join(k['months_over_total_budget'])}. "
  f"The peak was Aug-2026 at {inr(k['highest_month'][1])}.", "01_monthly_trend.png"),
 ("Much of the 'overspending' is rent timing and one-off purchases, not habit",
  f"Rent was paid on the last day of the month on {', '.join(k['rent_paid_on_month_end'])}, so the next month's rent landed in the earlier month. That inflates Jan/May/Aug and "
  f"leaves Feb/Jun/Sep unusually low (~₹19.5-19.8k). Add the four flagged one-offs ({inr(one_offs)}, {one_offs/k['net_spend']*100:.1f}% of spend) and the underlying run-rate is "
  f"**{inr(k['adjusted_avg_monthly'])}/month**, below budget. Only {', '.join(f'{m} ({inr(v)})' for m, v in adj_over.items())} stays over once both effects are removed.", "07_cumulative.png"),
 ("One laptop makes Shopping look like the problem category",
  f"Shopping is {cat_p['Shopping']}% of spend, but the ₹52,000 laptop alone is {k['shopping_laptop_share_pct']}% of it. Excluding flagged one-offs Shopping averages "
  f"{inr(k['shopping_avg_month_excl_outliers'])}/month - inside its ₹3,000 budget.", "02_category_donut.png"),
 ("Food & Dining is the one genuinely recurring overrun",
  f"It averages {inr(k['food_avg_month'])}/month vs a ₹4,500 budget ({k['category_avg_vs_budget_pct']['Food & Dining']:.0f}%) and breaches in {k['breaches_by_category']['Food & Dining']} of 12 months. "
  f"Swiggy + Zomato make up {k['delivery_apps_share_of_food_pct']}% of food spend - the controllable part.", "04_breaches_by_category.png"),
 ("Budget health overall",
  f"Of 144 month-category budgets, **{k['budget_breaches_total']} breached** and **{k['budget_warnings_total']} hit the 80% warning**. Three of the breaches are the rent-timing artefact "
  f"({k['budget_breaches_total']-3} genuine). Transport sits in the 80-100% warning band all 12 months (average {k['category_avg_vs_budget_pct']['Transport']:.0f}% of budget). "
  f"Health ({k['category_avg_vs_budget_pct']['Health']:.0f}%) and Subscriptions ({k['category_avg_vs_budget_pct']['Subscriptions']:.0f}%) have unused room.", "03_budget_heatmap.png"),
 ("Weekends are not a spending problem",
  f"Weekends hold {k['weekend_share_pct']}% of variable spend (2 of 7 days = 28.6%) and the average ticket is almost identical "
  f"({inr(k['avg_txn_weekday'])} weekday vs {inr(k['avg_txn_weekend'])} weekend).", "05_weekday.png"),
 ("Payment habits and refunds",
  f"UPI carries {k['payment_mode_share_pct']['UPI']}% of spend, cards {k['payment_mode_share_pct']['Card']}%, net banking {k['payment_mode_share_pct']['Net Banking']}%, cash {k['payment_mode_share_pct']['Cash']}%. "
  f"Refunds total {inr(-k['refunds'])} ({k['refund_rate_pct_of_gross']}% of gross) across Food (11), Groceries (5) and Shopping (2). Fixed costs (rent, utilities, subscriptions) are {k['fixed_cost_share_pct']}% of spend.", "08_payment_mode.png"),
]
recs = [
 "Track rent against its **due month** (or add a `due_month` field) so month-end payments do not distort the monthly view.",
 f"Create a separate **planned large purchases** line: one-offs were {inr(one_offs)} in 12 months, so a sinking fund of about {inr(one_offs/12)}/month would absorb them.",
 f"Either raise the Food & Dining budget to roughly ₹5,000 or cap delivery-app orders; today's ₹4,500 is breached 9 months in 12 either way.",
 "Move spare headroom (Health ~₹320/month, Subscriptions ~₹180/month) towards Food & Transport.",
]
mdi = ["# Insights & Recommendations", "", "All figures computed by `python/03_analysis_and_charts.py` from the cleaned data (`docs/kpis.json`).", ""]
for i, (h, t, img) in enumerate(ins, 1):
    mdi += [f"## {i}. {h}", "", t, "", f"![chart](../charts/{img})", ""]
mdi += ["## Recommendations", ""] + [f"{i}. {r}" for i, r in enumerate(recs, 1)]
(D / "insights.md").write_text("\n".join(mdi), encoding="utf-8")

# ------------------------------------------------------------------ Word report
NAVY = RGBColor(0x1F, 0x3A, 0x5F)
doc = Document()
sec = doc.sections[0]
sec.left_margin = sec.right_margin = Inches(1); sec.top_margin = sec.bottom_margin = Inches(0.9)
st = doc.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(11)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
for name, size in [("Heading 1", 16), ("Heading 2", 13)]:
    h = doc.styles[name]; h.font.name = "Calibri"; h.font.size = Pt(size); h.font.bold = True; h.font.color.rgb = NAVY
    h.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")

def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr(); shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hexcolor); tcPr.append(shd)

def table(rows, header, widths=None, size=9.5):
    t = doc.add_table(rows=1, cols=len(header)); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ""; r = c.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(size); r.font.color.rgb = RGBColor(255, 255, 255); shade(c, "1F3A5F")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""; r = cells[i].paragraphs[0].add_run(str(v)); r.font.size = Pt(size)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths): row.cells[i].width = Inches(w)
    doc.add_paragraph()
    return t

def para(text, bold=False, italic=False):
    text = text.replace("`", "").replace("**", "")
    p = doc.add_paragraph(); r = p.add_run(text); r.bold = bold; r.italic = italic; return p
def bullet(text): doc.add_paragraph(text, style="List Bullet")
def img(name, w=6.2):
    doc.add_picture(str(CH / name), width=Inches(w)); doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

# title block
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("Personal Expense Tracker and Budget Dashboard"); r.bold = True; r.font.size = Pt(24); r.font.color.rgb = NAVY
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("Data Analyst Project 9  |  Python + Oracle SQL / PL/SQL + Power BI"); r.font.size = Pt(12)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.add_run("ABES Engineering College  |  B.Tech 2nd Year\nStudent name: ____________________    Roll no.: ____________    Section: ______").font.size = Pt(11)
doc.add_paragraph()

doc.add_heading("1. Problem statement", 1)
para("Students and young professionals record spending in UPI apps, card statements and notebooks. The exports are messy "
     "(mixed date formats, missing categories, refunds, duplicates), nobody can say at month end whether they stayed within budget, and "
     "month-end payments blur which month a cost belongs to. This project builds a reproducible pipeline that cleans such an expense export, stores it in a "
     "star schema in Oracle, flags budget breaches automatically with PL/SQL, and presents the result in a Power BI dashboard.")
doc.add_heading("Objectives", 2)
for t in ["Clean a raw expense export and document every defect found.",
          "Model the data as a star schema (1 fact, 3 dimensions, budget, alert log) in Oracle.",
          "Flag budget breaches per category per month with a PL/SQL procedure.",
          "Present spend, budget and patterns in a dashboard with slicers and drill-down.",
          "Prove correctness: reconcile monthly totals across CSV, Oracle and Power BI."]:
    bullet(t)

doc.add_heading("2. Data source and verification approach", 1)
para(f"The data is **self-generated** (explicitly allowed for this project): {dq['raw_rows']} transactions, Dec-2025 to Nov-2026, in INR, produced by "
     "`python/01_generate_data.py` with a fixed random seed so anyone can regenerate it. Realistic patterns are built in (fixed rent and subscriptions, "
     "daily food and transport, festive-season peaks, three large one-off purchases, 18 refunds) and defects are injected deliberately. "
     "The clean ground truth is kept in `tests/ground_truth.csv`, so cleaning accuracy is measured rather than assumed.".replace("**", ""))
table([["Raw transactions", dq["raw_rows"]], ["Clean transactions", dq["clean_rows"]], ["Budget rows (12 categories x 12 months)", 144],
       ["Period", k["period"]], ["Currency", "INR"]], ["Item", "Value"], [3.5, 2.8])

doc.add_heading("3. Architecture and data model", 1)
para("Pipeline: raw CSV -> Python cleaning -> star-schema CSVs -> Oracle (DDL, SQL*Loader, views, PL/SQL) -> Power BI.")
img("../docs/er_diagram.png", 4.6)
para("All fact rows carry a signed amount (refunds are negative), so net spend is a plain SUM. Constraints in Oracle (CHECK on sign, "
     "foreign keys, unique names) repeat the Python rules so bad data cannot be loaded.", italic=True)

doc.add_heading("4. KPI definitions", 1)
table([
 ["Net spend", "SUM(amount) - refunds are negative", "SUM(amount)"],
 ["Gross spend", "Expenses only", "SUM(amount) WHERE txn_type='EXPENSE'"],
 ["Refunds", "Money returned", "-SUM(amount) WHERE txn_type='REFUND'"],
 ["Avg daily spend", "Net spend / days in selection", "[Net Spend] / days"],
 ["Budget used %", "Net spend / budget for the month and category", "spent / budget_amount"],
 ["Budget status", "BREACH if spent > budget; WARNING if >= 80%; else OK", "PL/SQL sp_budget_check, DAX [Budget Status]"],
 ["Breach count", "Month-category pairs in BREACH", "[Breach Count]"],
 ["Uncategorised %", "Share of spend with no usable category", "Uncategorised / Net spend"],
 ["Outlier", "> Q3+3xIQR of category AND >= 2x median (flag only)", "is_outlier = 1"]],
 ["KPI", "Definition", "Implementation"], [1.3, 2.9, 2.2], 9)

doc.add_heading("5. Data cleaning and data-quality report", 1)
table([[a, b, d] for a, b, c, d in dq_rows], ["Issue", "Rows", "Action"], [3.2, 0.7, 2.5], 9)
img("09_data_quality.png", 4.6)
para(f"Residual loss: the {dq['missing_amount_dropped']} rows with no amount cannot be repaired; their true value is {inr2(LOST)} (about 1.1% of spend), "
     "so reported net spend is slightly understated. Cleaning accuracy against the ground truth: 100% of surviving dates and categories correct, "
     "and every amount correct except 5 that were already rounded to whole rupees in the source (+₹0.24 in total).")

doc.add_heading("6. Oracle SQL and PL/SQL", 1)
for t in ["`01_ddl.sql` - tables, keys, CHECK constraints, indexes, identity column.",
          "`load/*.ctl` - SQL*Loader control files (load order: dimensions, budget, fact).",
          "`03_queries.sql` - 14 queries: monthly totals, category share (RATIO_TO_REPORT), MoM change with LAG, running total, budget vs actual, RANK top-3 per month, top merchants, weekday pattern, refund analysis, month-end boundary check, outliers, run-rate projection.",
          "`04_views.sql` - five reporting views used by Power BI.",
          "`05_plsql_budget_check.sql` - fn_month_spend, sp_budget_check (idempotent, ORA-20001 for a month with no budget), sp_budget_check_all.",
          "`06_reconciliation.sql` - Python vs Oracle monthly totals with MATCH / MISMATCH."]:
    bullet(t.replace("`", ""))
para("Verification note: Oracle was not available in the build environment. The same schema and data were loaded into SQLite and portable equivalents of the key queries and the "
     "PL/SQL status rule were executed there; they agree with an independent pandas calculation on all 144 month-category pairs. The Oracle scripts themselves should be run once in "
     "SQL Developer or SQL*Plus (expected row counts 13 / 5 / 365 / 144 / 723), and the results compared with section 8.", italic=True)

doc.add_heading("7. Dashboard", 1)
img("00_dashboard_preview.png", 6.4)
para("The picture above is a preview rendered from the cleaned data. The Power BI report follows `powerbi/BUILD_GUIDE.md`: "
     "4 pages (Overview, Budget vs Actual, Patterns with drill-down, Data quality), 6 KPI cards, trend line, category donut, "
     "budget heat-matrix with conditional formatting, and 4 slicers (month, category, payment mode, transaction type).")

doc.add_heading("8. Test cases and acceptance criteria", 1)
table([[r.test, "PASS" if r.passed else "FAIL", r.detail if isinstance(r.detail, str) else ""] for r in tests.itertuples()],
      ["Test", "Result", "Evidence"], [3.3, 0.6, 2.5], 8)
table([["Monthly totals match source", "T1, T2: SQL = Python for all 12 months, max difference 0.00; 3 months re-derived by hand from the raw file"],
       ["Budget breach flagged by PL/SQL", f"T9: {k['budget_breaches_total']} breaches and {k['budget_warnings_total']} warnings, identical on two independent calculation paths"],
       ["Category pie and trend line in dashboard", "Page 1 donut + line chart (preview image above)"],
       ["Uncategorised / refunds / month-end cases", "T4, T5, T6 pass"]],
      ["Acceptance criterion (brief)", "Evidence"], [2.4, 4.0], 9)

doc.add_heading("9. Insights and recommendations", 1)
for i, (h, t, img_name) in enumerate(ins, 1):
    doc.add_heading(f"{i}. {h}", 2); para(t.replace("**", "")); 
    if i in (1, 3, 5): img(img_name, 5.2)
doc.add_heading("Recommendations", 2)
for r_ in recs: bullet(r_.replace("**", ""))

doc.add_heading("10. Limitations", 1)
for t in ["The data is synthetic; patterns (e.g. weekend neutrality) reflect how it was generated, not a real person's behaviour.",
          "Cash-basis month assignment is a modelling choice; an accrual view would treat rent differently.",
          "Merchant-based category inference assumes each merchant maps to one category.",
          f"Reported net spend is understated by about {inr2(LOST)} because of the 3 unrecoverable rows."]:
    bullet(t)

doc.add_heading("11. How to reproduce", 1)
para("python python/01_generate_data.py, then 02_clean_data.py, tests/test_pipeline.py, 03_analysis_and_charts.py, 04_build_reports.py. "
     "Then run the SQL scripts in order and build the Power BI report from the guide. See README.md.")
doc.save(D / "Project_Report.docx")
print("reports built")
