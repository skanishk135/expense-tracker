"""
02_clean_data.py
Cleans data/raw/expenses_raw.csv -> star-schema CSVs in data/clean/ and writes
a machine-readable data-quality log (docs/dq_log.json) used by the report.

Cleaning rules (all documented in docs/data_quality_report.md):
  R1  trim whitespace on all text columns
  R2  drop exact duplicate rows, then duplicate txn_id (keep first)
  R3  parse dates with explicit formats (day-first; NO guessing) -> date only
  R4  amount: strip 'Rs.', '₹', ',' -> float; drop rows with no amount
  R5  sign normalisation: EXPENSE => +ve, REFUND => -ve (net spend = SUM(amount))
  R6  category: normalise case/typos; blank -> infer from merchant lookup
      (merchant must map to ONE category in clean rows); else 'Uncategorised'
  R7  payment_mode blank -> 'Unknown'
  R8  outlier flag: amount > Q3 + 3*IQR within category AND >= 2x the category median
      (flag only, never drop; the median guard stops tight clusters such as electricity
      bills being flagged for a 'normal' fluctuation - found during review of v1 of this rule)
"""
import json
import re
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, CLEAN, DOCS = ROOT / "data/raw", ROOT / "data/clean", ROOT / "docs"
CLEAN.mkdir(exist_ok=True, parents=True); DOCS.mkdir(exist_ok=True, parents=True)

log = {}
df = pd.read_csv(RAW / "expenses_raw.csv", dtype=str, encoding="utf-8-sig")
log["raw_rows"] = len(df)

# R1 trim
for c in df.columns:
    df[c] = df[c].str.strip()

# R2 duplicates
n0 = len(df)
df = df.drop_duplicates()
log["exact_duplicate_rows_removed"] = n0 - len(df)
n0 = len(df)
df = df.drop_duplicates(subset="txn_id", keep="first")
log["duplicate_txn_id_removed"] = n0 - len(df)

# R3 dates
FORMATS = ["%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d %b %Y", "%Y/%m/%d"]
def parse_date(s):
    for f in FORMATS:
        try:
            return pd.to_datetime(s, format=f)
        except (ValueError, TypeError):
            continue
    return pd.NaT
raw_dates = df["txn_date"].copy()
df["txn_date"] = raw_dates.apply(parse_date)
log["non_iso_date_formats_fixed"] = int((~raw_dates.str.match(r"^\d{4}-\d{2}-\d{2}$")).sum())
log["unparseable_dates_dropped"] = int(df["txn_date"].isna().sum())
df = df.dropna(subset=["txn_date"])

# R4 amount
raw_amt = df["amount"].copy()
log["amount_text_with_symbols_fixed"] = int(raw_amt.str.contains(r"[Rs₹,]", na=False, regex=True).sum())
df["amount"] = pd.to_numeric(raw_amt.str.replace(r"(?i)rs\.?|₹|,", "", regex=True).str.strip(), errors="coerce")
log["missing_amount_dropped"] = int(df["amount"].isna().sum())
df = df.dropna(subset=["amount"])

# R5 sign normalisation
bad_sign = ((df.txn_type == "EXPENSE") & (df.amount < 0)) | ((df.txn_type == "REFUND") & (df.amount > 0))
log["sign_errors_corrected"] = int(bad_sign.sum())
df["amount"] = np.where(df.txn_type == "REFUND", -df.amount.abs(), df.amount.abs())

# R6 category
CANON = ["Rent", "Food & Dining", "Groceries", "Transport", "Utilities", "Education",
         "Entertainment", "Shopping", "Health", "Travel", "Subscriptions", "Miscellaneous"]
canon_map = {c.lower(): c for c in CANON}
canon_map.update({"grocries": "Groceries", "transprt": "Transport"})
raw_cat = df["category"].copy()
norm = raw_cat.fillna("").str.strip().str.lower().map(canon_map)
log["category_case_or_typo_fixed"] = int(((norm.notna()) & (norm != raw_cat)).sum())
df["category"] = norm
df["category_source"] = np.where(norm.notna(), "original", None)

blank_mask = df["category"].isna()
log["blank_or_uncategorised_rows"] = int(blank_mask.sum())
# merchant -> single category lookup from rows that already have a category
look = (df[~blank_mask].groupby("merchant")["category"].agg(lambda s: s.unique().tolist()))
look = {m: v[0] for m, v in look.items() if len(v) == 1}
inferred = df.loc[blank_mask, "merchant"].map(look)
df.loc[blank_mask, "category"] = inferred
df.loc[blank_mask & inferred.notna(), "category_source"] = "inferred_from_merchant"
still = df["category"].isna()
df.loc[still, "category"] = "Uncategorised"
df.loc[still, "category_source"] = "unresolved"
log["category_inferred_from_merchant"] = int((df.category_source == "inferred_from_merchant").sum())
log["category_left_uncategorised"] = int(still.sum())

# R7 payment mode
log["payment_mode_missing_filled"] = int(df.payment_mode.isna().sum())
df["payment_mode"] = df.payment_mode.fillna("Unknown")

# R8 outlier flag (per category IQR on EXPENSE rows)
df["is_outlier"] = 0
exp = df[df.txn_type == "EXPENSE"]
q = exp.groupby("category")["amount"].quantile([.25, .75]).unstack()
thr = (q[0.75] + 3 * (q[0.75] - q[0.25])).rename("thr")
med = exp.groupby("category")["amount"].median().rename("med")
df = df.merge(thr, left_on="category", right_index=True, how="left").merge(med, left_on="category", right_index=True, how="left")
df.loc[(df.txn_type == "EXPENSE") & (df.amount > df.thr) & (df.amount >= 2 * df.med) & (df.category != "Rent"), "is_outlier"] = 1
df = df.drop(columns=["thr", "med"])
log["outliers_flagged_kept"] = int(df.is_outlier.sum())

# orphan refunds: refund with no earlier expense by same merchant & category
exps = df[df.txn_type == "EXPENSE"][["merchant", "category", "txn_date"]]
def has_parent(r):
    e = exps[(exps.merchant == r.merchant) & (exps.category == r.category) & (exps.txn_date <= r.txn_date)]
    return len(e) > 0
ref = df[df.txn_type == "REFUND"]
log["refund_rows"] = len(ref)
log["orphan_refunds"] = int((~ref.apply(has_parent, axis=1)).sum()) if len(ref) else 0

df = df.sort_values(["txn_date", "txn_id"]).reset_index(drop=True)
log["clean_rows"] = len(df)
log["rows_removed_total"] = log["raw_rows"] - log["clean_rows"]

# ---------------- star-schema outputs ----------------
dim_cat = pd.DataFrame({"category_name": CANON + ["Uncategorised"]})
dim_cat.insert(0, "category_id", range(1, len(dim_cat) + 1))
dim_cat["is_fixed_cost"] = dim_cat.category_name.isin(["Rent", "Utilities", "Subscriptions"]).astype(int)

dim_mode = pd.DataFrame({"payment_mode": sorted(df.payment_mode.unique())})
dim_mode.insert(0, "mode_id", range(1, len(dim_mode) + 1))

dates = pd.date_range("2025-12-01", "2026-11-30")
dim_date = pd.DataFrame({"full_date": dates})
dim_date["date_key"] = dim_date.full_date.dt.strftime("%Y%m%d").astype(int)
dim_date["year"] = dim_date.full_date.dt.year
dim_date["quarter"] = dim_date.full_date.dt.quarter
dim_date["month_num"] = dim_date.full_date.dt.month
dim_date["month_name"] = dim_date.full_date.dt.strftime("%b")
dim_date["month_start"] = dim_date.full_date.dt.to_period("M").dt.start_time
dim_date["year_month"] = dim_date.full_date.dt.strftime("%Y-%m")
dim_date["day_of_month"] = dim_date.full_date.dt.day
dim_date["day_name"] = dim_date.full_date.dt.strftime("%a")
dim_date["is_weekend"] = (dim_date.full_date.dt.dayofweek >= 5).astype(int)
dim_date["is_month_end"] = dim_date.full_date.dt.is_month_end.astype(int)
dim_date = dim_date[["date_key", "full_date", "year", "quarter", "month_num", "month_name",
                     "month_start", "year_month", "day_of_month", "day_name", "is_weekend", "is_month_end"]]

fact = (df.merge(dim_cat[["category_id", "category_name"]], left_on="category", right_on="category_name")
          .merge(dim_mode, on="payment_mode"))
fact["date_key"] = fact.txn_date.dt.strftime("%Y%m%d").astype(int)
fact = fact[["txn_id", "date_key", "category_id", "mode_id", "merchant", "description",
             "txn_type", "amount", "category_source", "is_outlier"]].sort_values("txn_id")

bud = pd.read_csv(RAW / "budgets.csv").merge(dim_cat[["category_id", "category_name"]],
                                             left_on="category", right_on="category_name")
bud = bud[["budget_month", "category_id", "budget_amount"]]

fact.to_csv(CLEAN / "fact_expense.csv", index=False)
dim_cat.to_csv(CLEAN / "dim_category.csv", index=False)
dim_mode.to_csv(CLEAN / "dim_payment_mode.csv", index=False)
dim_date.assign(full_date=dim_date.full_date.dt.strftime("%Y-%m-%d"),
                month_start=dim_date.month_start.dt.strftime("%Y-%m-%d")).to_csv(CLEAN / "dim_date.csv", index=False)
bud.to_csv(CLEAN / "budget.csv", index=False)
# flat, Power-BI-friendly single table too
flat = df.assign(txn_date=df.txn_date.dt.strftime("%Y-%m-%d"))
flat.to_csv(CLEAN / "expenses_clean_flat.csv", index=False)

# source-of-truth monthly totals for reconciliation
monthly = (df.assign(ym=df.txn_date.dt.strftime("%Y-%m")).groupby("ym")["amount"].sum().round(2))
monthly.to_csv(CLEAN / "monthly_totals_python.csv", header=["net_spend"])
log["grand_total_net_spend"] = round(float(df.amount.sum()), 2)

json.dump(log, open(DOCS / "dq_log.json", "w"), indent=2)
print(json.dumps(log, indent=2))
