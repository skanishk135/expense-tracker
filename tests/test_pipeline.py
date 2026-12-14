"""
tests/test_pipeline.py
End-to-end verification of the pipeline.  Oracle is not available in the build
environment, so the SQL layer is verified by loading the SAME star schema into
SQLite and running portable equivalents of the Oracle queries
(TO_CHAR/TRUNC/RATIO_TO_REPORT swapped for strftime/SUM() OVER).
The Oracle scripts themselves are in /sql and must be run in Oracle for the
live demo; this file proves the LOGIC and the NUMBERS.

Run:  python tests/test_pipeline.py
"""
import csv, re, sqlite3, sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, CLEAN = ROOT / "data/raw", ROOT / "data/clean"
results = []

def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))

fact = pd.read_csv(CLEAN / "fact_expense.csv")
dcat = pd.read_csv(CLEAN / "dim_category.csv")
dmode = pd.read_csv(CLEAN / "dim_payment_mode.csv")
ddate = pd.read_csv(CLEAN / "dim_date.csv")
bud = pd.read_csv(CLEAN / "budget.csv")
truth = pd.read_csv(ROOT / "tests/ground_truth.csv")
py_month = pd.read_csv(CLEAN / "monthly_totals_python.csv").set_index("ym")["net_spend"]

# ---------- load into SQLite with the same star schema ----------
con = sqlite3.connect(":memory:")
for name, d in [("fact_expense", fact), ("dim_category", dcat), ("dim_payment_mode", dmode),
                ("dim_date", ddate), ("budget", bud)]:
    d.to_sql(name, con, index=False)

# ---------- T1 monthly totals SQL == Python (acceptance: monthly totals match source) ----------
sql_month = pd.read_sql("""
  SELECT d.year_month ym, ROUND(SUM(f.amount),2) net_spend
  FROM fact_expense f JOIN dim_date d ON d.date_key=f.date_key GROUP BY d.year_month ORDER BY 1""", con).set_index("ym")["net_spend"]
diff = (sql_month - py_month).abs().max()
check("T1  SQL monthly net spend == Python monthly net spend (12 months)", len(sql_month) == 12 and diff < 0.005, f"max diff = {diff:.4f}")

# ---------- T2 independent hand-roll from RAW file (stdlib csv, no pandas pipeline) ----------
def hand_total(ym_wanted):
    seen, tot = set(), 0.0
    with open(RAW / "expenses_raw.csv", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            key = tuple(r.values())
            if key in seen: continue
            seen.add(key)
            a = re.sub(r"(?i)rs\.?|₹|,|\s", "", r["amount"] or "")
            if not a: continue
            a = abs(float(a)); a = -a if r["txn_type"].strip() == "REFUND" else a
            s = r["txn_date"].strip()
            for f, rx in [("%Y-%m-%d", r"(\d{4})-(\d\d)-(\d\d)"), ("%d-%m-%Y", r"(\d\d)-(\d\d)-(\d{4})"),
                          ("%d/%m/%Y", r"(\d\d)/(\d\d)/(\d{4})"), ("%Y/%m/%d", r"(\d{4})/(\d\d)/(\d\d)")]:
                m = re.fullmatch(rx, s)
                if m:
                    g = m.groups()
                    y, mo = (g[0], g[1]) if f.startswith("%Y") else (g[2], g[1])
                    break
            else:
                d = pd.to_datetime(s, format="%d %b %Y"); y, mo = str(d.year), f"{d.month:02d}"
            if f"{y}-{mo}" == ym_wanted: tot += a
    return round(tot, 2)
hand = {ym: hand_total(ym) for ym in ["2026-02", "2026-06", "2026-11"]}
ok = all(abs(hand[k] - py_month[k]) < 0.005 for k in hand)
check("T2  Independent hand-rolled recompute (3 sample months) == pipeline", ok, str(hand))

# ---------- T3 duplicates ----------
check("T3  No duplicate txn_id in clean fact table", fact.txn_id.is_unique, f"{len(fact)} unique ids")

# ---------- T4 uncategorised ----------
unres = fact[fact.category_source == "unresolved"]
uncat_id = int(dcat.loc[dcat.category_name == "Uncategorised", "category_id"].iloc[0])
check("T4  Unresolvable rows are labelled 'Uncategorised' (none NULL)",
      fact.category_id.notna().all() and (unres.category_id == uncat_id).all() and len(unres) == 6, f"{len(unres)} unresolved rows")
check("T4b Blank categories recovered from merchant lookup", (fact.category_source == "inferred_from_merchant").sum() == 31,
      f"{(fact.category_source=='inferred_from_merchant').sum()} inferred")

# ---------- T5 refunds & sign rules ----------
exp, ref = fact[fact.txn_type == "EXPENSE"], fact[fact.txn_type == "REFUND"]
check("T5  EXPENSE > 0 and REFUND < 0 for every row", (exp.amount > 0).all() and (ref.amount < 0).all(), f"{len(exp)} exp / {len(ref)} refunds")
check("T5b Net = Gross + Refunds", abs(fact.amount.sum() - (exp.amount.sum() + ref.amount.sum())) < 0.005,
      f"net {fact.amount.sum():.2f} = {exp.amount.sum():.2f} + ({ref.amount.sum():.2f})")

# ---------- T6 month-end boundaries ----------
b = pd.read_sql("""SELECT f.txn_id, d.full_date, d.year_month FROM fact_expense f
                   JOIN dim_date d ON d.date_key=f.date_key WHERE f.description LIKE 'Zomato - late night order'""", con)
ok = all(r.full_date[:7] == r.year_month for r in b.itertuples()) and len(b) == 12
check("T6  Month-end (last-day) transactions stay in their own month", ok, f"{len(b)} month-end orders checked")
firsts = pd.read_sql("""SELECT d.full_date, d.year_month FROM fact_expense f JOIN dim_date d ON d.date_key=f.date_key
                        WHERE f.description='Swiggy - 1st of month'""", con)
check("T6b 1st-of-month transactions land in the new month", all(r.full_date[:7] == r.year_month and r.full_date.endswith("-01") for r in firsts.itertuples()) and len(firsts) == 11, f"{len(firsts)} rows")
rent_jan = pd.read_sql("""SELECT SUM(f.amount) s FROM fact_expense f JOIN dim_date d ON d.date_key=f.date_key
                          JOIN dim_category c ON c.category_id=f.category_id
                          WHERE c.category_name='Rent' AND d.year_month='2026-01'""", con).s[0]
check("T6c Rent paid on 31-Jan for Feb is counted in January (cash-basis rule)", rent_jan == 18000, f"Jan rent = {rent_jan}")

# ---------- T7 cleaned data vs generator ground truth ----------
t = truth.copy(); t["txn_date"] = pd.to_datetime(t.txn_date)
c = fact.merge(ddate[["date_key", "full_date"]], on="date_key"); c["full_date"] = pd.to_datetime(c.full_date)
m = t.merge(c[["txn_id", "full_date", "amount"]], on="txn_id", how="left", suffixes=("_t", "_c"))
lost = m[m.amount_c.isna()]
matched = m.dropna(subset=["amount_c"])
check("T7a Every surviving row has the TRUE date", (matched.txn_date == matched.full_date).all(), f"{len(matched)} rows compared")
dd = (matched.amount_t - matched.amount_c).abs()
exact = dd < 0.005
rounded_ok = (~exact) & ((matched.amount_t.round(0) - matched.amount_c).abs() < 0.005)   # source text was whole-rupee e.g. "₹349"
check("T7b Surviving amounts equal truth (sign + symbol repair); only source-rounded rows differ",
      (exact | rounded_ok).all(),
      f"{exact.sum()} exact, {rounded_ok.sum()} differ only because the raw export was rounded to whole rupees (total drift Rs {(matched.amount_t-matched.amount_c)[rounded_ok].sum():+.2f})")
check("T7c Only the 3 rows with missing amounts are unrecoverable", len(lost) == 3, f"lost value = {lost.amount_t.sum():.2f}")
tc = t.merge(dcat, left_on="category", right_on="category_name", how="left")
cc = fact.merge(dcat, on="category_id")
mm = tc.merge(cc[["txn_id", "category_name"]], on="txn_id", suffixes=("_t", "_c"))
rate = (mm.category == mm.category_name_c).mean()
wrong = mm[mm.category != mm.category_name_c]
check("T7d Category accuracy vs truth", rate >= 0.99, f"{rate*100:.2f}% ({len(wrong)} wrong of {len(mm)})")

# ---------- T8 referential integrity & dimensions ----------
fk_ok = (fact.date_key.isin(ddate.date_key).all() and fact.category_id.isin(dcat.category_id).all()
         and fact.mode_id.isin(dmode.mode_id).all() and bud.category_id.isin(dcat.category_id).all())
check("T8  All foreign keys resolve", fk_ok)
check("T8b dim_date covers 365 consecutive days", len(ddate) == 365 and ddate.full_date.is_unique)
check("T8c Expected Oracle load counts (13 / 5 / 365 / 144 / 723)",
      (len(dcat), len(dmode), len(ddate), len(bud), len(fact)) == (13, 5, 365, 144, 723),
      f"{(len(dcat), len(dmode), len(ddate), len(bud), len(fact))}")

# ---------- T9 budget-breach logic (mirror of PL/SQL sp_budget_check) ----------
def plsql_status(spent, budget):          # identical thresholds to 05_plsql_budget_check.sql
    return "BREACH" if spent > budget else ("WARNING" if spent >= 0.8 * budget else "OK")
ba = pd.read_sql("""
 SELECT b.budget_month, c.category_name, b.budget_amount, COALESCE(a.spent,0) spent
 FROM budget b JOIN dim_category c ON c.category_id=b.category_id
 LEFT JOIN (SELECT d.month_start ms, f.category_id cid, SUM(f.amount) spent FROM fact_expense f
            JOIN dim_date d ON d.date_key=f.date_key GROUP BY d.month_start, f.category_id) a
   ON a.ms=b.budget_month AND a.cid=b.category_id""", con)
ba["status"] = [plsql_status(s, b_) for s, b_ in zip(ba.spent, ba.budget_amount)]
# independent expectation straight from pandas
fx = fact.merge(ddate[["date_key", "month_start"]], on="date_key").groupby(["month_start", "category_id"]).amount.sum()
bb = bud.copy(); bb["spent"] = [fx.get((r.budget_month, r.category_id), 0.0) for r in bb.itertuples()]
bb["exp_status"] = [plsql_status(s, b_) for s, b_ in zip(bb.spent, bb.budget_amount)]
check("T9  Budget status (SQL path) == independent pandas path for all 144 month-category pairs",
      (ba.sort_values(["budget_month", "category_name"]).status.values ==
       bb.merge(dcat, on="category_id").sort_values(["budget_month", "category_name"]).exp_status.values).all())
nb = (ba.status == "BREACH").sum()
check("T9b At least one BREACH is flagged (budget alerting works)", nb > 0, f"{nb} breaches, {(ba.status=='WARNING').sum()} warnings")
ba["spent"] = ba.spent.round(2)
ba["remaining"] = (ba.budget_amount - ba.spent).round(2)
ba["pct_used"] = (100 * ba.spent / ba.budget_amount).round(1)
ba["year_month"] = ba.budget_month.str[:7]
ba.to_csv(CLEAN / "budget_vs_actual.csv", index=False)   # mirrors Oracle view vw_budget_vs_actual

# ---------- T10 outliers kept but flagged ----------
big = fact[fact.is_outlier == 1]
check("T10 Large genuine purchases are flagged AND retained", (big.amount.max() == 52000) and len(big) >= 3, f"{len(big)} flagged, max {big.amount.max():.0f}")
elec = fact.merge(dcat, on="category_id"); elec = elec[(elec.merchant == "Electricity Board") & (elec.is_outlier == 1)]
check("T10b Normal fluctuating bills (electricity) are NOT flagged as outliers", len(elec) == 0, f"{len(elec)} false positives")

# ---------- report ----------
w = max(len(r[0]) for r in results)
print(f"\n{'TEST':<{w}}  RESULT  DETAIL"); print("-" * (w + 40))
for n, ok, d in results:
    print(f"{n:<{w}}  {'PASS' if ok else 'FAIL'}    {d}")
failed = [r for r in results if not r[1]]
print(f"\n{len(results)-len(failed)}/{len(results)} passed")
pd.DataFrame(results, columns=["test", "passed", "detail"]).to_csv(ROOT / "docs/test_results.csv", index=False)
sys.exit(1 if failed else 0)
