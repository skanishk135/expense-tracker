"""
03_analysis_and_charts.py
Computes KPIs + insight tables from the cleaned data and renders the charts used
in the report and the dashboard-preview image.  Outputs: charts/*.png, docs/kpis.json
"""
import json
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parents[1]
C, CH, DOCS = ROOT / "data/clean", ROOT / "charts", ROOT / "docs"
CH.mkdir(exist_ok=True)

fact = pd.read_csv(C / "fact_expense.csv"); dcat = pd.read_csv(C / "dim_category.csv")
ddate = pd.read_csv(C / "dim_date.csv"); dmode = pd.read_csv(C / "dim_payment_mode.csv")
bud = pd.read_csv(C / "budget.csv"); bva = pd.read_csv(C / "budget_vs_actual.csv")
df = (fact.merge(ddate, on="date_key").merge(dcat, on="category_id").merge(dmode, on="mode_id"))
df["full_date"] = pd.to_datetime(df.full_date)

NAVY, TEAL, ORANGE, RED, GREY = "#1F3A5F", "#2A9D8F", "#F4A261", "#E63946", "#8D99AE"
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "axes.titlesize": 12})
inr = FuncFormatter(lambda x, _: f"₹{x/1000:.0f}k" if abs(x) >= 1000 else f"₹{x:.0f}")

# ---------------- KPIs ----------------
monthly = df.groupby("year_month").amount.sum()
gross = df[df.txn_type == "EXPENSE"].amount.sum(); refunds = df[df.txn_type == "REFUND"].amount.sum()
cat = df.groupby("category_name").amount.sum().sort_values(ascending=False)
monthly_budget = bud.groupby("budget_month").budget_amount.sum().iloc[0]
over_total = monthly[monthly > monthly_budget]
bva_ym = bva.assign(ym=bva.budget_month.str[:7])
breach = bva_ym[bva_ym.status == "BREACH"]
breach_by_cat = breach.groupby("category_name").size().sort_values(ascending=False)
wk = df[(df.txn_type == "EXPENSE") & (df.is_fixed_cost == 0) & (df.is_outlier == 0)].groupby("is_weekend").amount.agg(["sum", "count", "mean"])
mode = df.groupby("payment_mode").amount.sum().sort_values(ascending=False)
merch = df.groupby("merchant").amount.sum().sort_values(ascending=False)
disc = df[(df.is_fixed_cost == 0) & (df.txn_type.isin(["EXPENSE", "REFUND"]))]
fixed_share = df[df.is_fixed_cost == 1].amount.sum() / df.amount.sum()
exp_nonoutlier = df[(df.txn_type == "EXPENSE") & (df.is_outlier == 0)].groupby("year_month").amount.sum()

kpi = {
 "period": "2025-12-01 to 2026-11-30",
 "net_spend": round(float(df.amount.sum()), 2),
 "gross_spend": round(float(gross), 2),
 "refunds": round(float(refunds), 2),
 "transactions": int(len(df)),
 "avg_monthly_net_spend": round(float(monthly.mean()), 2),
 "highest_month": [monthly.idxmax(), round(float(monthly.max()), 2)],
 "lowest_month": [monthly.idxmin(), round(float(monthly.min()), 2)],
 "monthly_total_budget": float(monthly_budget),
 "months_over_total_budget": {k: round(float(v), 2) for k, v in over_total.items()},
 "category_net_spend": {k: round(float(v), 2) for k, v in cat.items()},
 "category_share_pct": {k: round(float(v / df.amount.sum() * 100), 1) for k, v in cat.items()},
 "budget_breaches_total": int(len(breach)), "budget_warnings_total": int((bva.status == "WARNING").sum()),
 "breaches_by_category": {k: int(v) for k, v in breach_by_cat.items()},
 "weekend_share_pct": round(float(wk.loc[1, "sum"] / wk["sum"].sum() * 100), 1),
 "avg_txn_weekday": round(float(wk.loc[0, "mean"]), 2), "avg_txn_weekend": round(float(wk.loc[1, "mean"]), 2),
 "payment_mode_share_pct": {k: round(float(v / df.amount.sum() * 100), 1) for k, v in mode.items()},
 "top5_merchants": {k: round(float(v), 2) for k, v in merch.head(5).items()},
 "fixed_cost_share_pct": round(float(fixed_share * 100), 1),
 "uncategorised_amount": round(float(df[df.category_name == "Uncategorised"].amount.sum()), 2),
 "outlier_total": round(float(df[df.is_outlier == 1].amount.sum()), 2),
 "net_spend_excl_outliers": round(float(df[df.is_outlier == 0].amount.sum()), 2),
 "refund_rate_pct_of_gross": round(float(-refunds / gross * 100), 2),
 "worst_breaches": breach.assign(over=breach.spent - breach.budget_amount).sort_values("over", ascending=False)
        .head(5)[["ym", "category_name", "budget_amount", "spent", "over"]].round(2).to_dict("records"),
}
# --- timing-adjusted view: rent paid on the last day of a month belongs to the NEXT month; exclude flagged one-offs
adj = df[df.is_outlier == 0].copy()
adj["adj_month"] = np.where((adj.category_name == "Rent") & (adj.is_month_end == 1),
                            (adj.full_date + pd.Timedelta(days=1)).dt.strftime("%Y-%m"), adj.year_month)
adj_m = adj.groupby("adj_month").amount.sum()
adj_m = adj_m[(adj_m.index >= "2025-12") & (adj_m.index <= "2026-11")]
kpi["rent_paid_on_month_end"] = [str(d.date()) for d in df[(df.category_name == "Rent") & (df.is_month_end == 1)].full_date]
kpi["adjusted_monthly_spend"] = {k: round(float(v), 2) for k, v in adj_m.items()}
kpi["adjusted_months_over_budget"] = {k: round(float(v), 2) for k, v in adj_m[adj_m > monthly_budget].items()}
kpi["adjusted_avg_monthly"] = round(float(adj_m.mean()), 2)
kpi["outlier_rows"] = df[df.is_outlier == 1][["full_date", "merchant", "category_name", "amount"]].assign(full_date=lambda d: d.full_date.dt.strftime("%Y-%m-%d")).to_dict("records")
shop = df[df.category_name == "Shopping"]
kpi["shopping_total"] = round(float(shop.amount.sum()), 2)
kpi["shopping_laptop_share_pct"] = round(float(52000 / shop.amount.sum() * 100), 1)
kpi["shopping_avg_month_excl_outliers"] = round(float(shop[shop.is_outlier == 0].amount.sum() / 12), 2)
food = df[df.category_name == "Food & Dining"]
kpi["food_avg_month"] = round(float(food.amount.sum() / 12), 2)
kpi["delivery_apps_share_of_food_pct"] = round(float(food[food.merchant.isin(["Swiggy", "Zomato"])].amount.sum() / food.amount.sum() * 100), 1)
kpi["refunds_by_category"] = {k: [int(v["count"]), round(float(v["sum"]), 2)] for k, v in df[df.txn_type == "REFUND"].groupby("category_name").amount.agg(["count", "sum"]).iterrows()}
kpi["category_avg_vs_budget_pct"] = {k: round(float(v), 0) for k, v in (bva.groupby("category_name").spent.mean() / bva.groupby("category_name").budget_amount.first() * 100).sort_values(ascending=False).items()}
json.dump(kpi, open(DOCS / "kpis.json", "w"), indent=2, default=str)

# ---------------- charts ----------------
def save(fig, name): fig.savefig(CH / name, dpi=160, bbox_inches="tight", facecolor="white"); plt.close(fig)

# 1 monthly trend (line) + budget line
fig, ax = plt.subplots(figsize=(9, 4))
x = list(monthly.index)
ax.plot(x, monthly.values, marker="o", color=NAVY, lw=2.4, label="Net spend")
ax.axhline(monthly_budget, color=RED, ls="--", lw=1.4, label=f"Total monthly budget (₹{monthly_budget:,.0f})")
ax.fill_between(x, monthly.values, monthly_budget, where=monthly.values > monthly_budget, color=RED, alpha=.15)
for xi, v in zip(x, monthly.values): ax.annotate(f"{v/1000:.1f}k", (xi, v), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=7.5)
ax.yaxis.set_major_formatter(inr); ax.set_title("Monthly net spend vs total budget"); ax.legend(frameon=False)
plt.xticks(rotation=45, ha="right"); save(fig, "01_monthly_trend.png")

# 2 category donut
fig, ax = plt.subplots(figsize=(6, 5))
cols = plt.cm.tab20(np.linspace(0, 1, len(cat)))
w, _ = ax.pie(cat.values, colors=cols, startangle=90, wedgeprops=dict(width=.42, edgecolor="white"))
ax.legend(w, [f"{k} ({v/cat.sum()*100:.1f}%)" for k, v in cat.items()], loc="center left", bbox_to_anchor=(1, .5), frameon=False, fontsize=8)
ax.text(0, 0, f"₹{cat.sum()/1000:,.0f}k\nnet spend", ha="center", va="center", fontsize=11, fontweight="bold")
ax.set_title("Spend by category"); save(fig, "02_category_donut.png")

# 3 budget-vs-actual heatmap (% used)
piv = bva_ym.pivot(index="category_name", columns="ym", values="pct_used").reindex(cat.index.drop("Uncategorised", errors="ignore"))
fig, ax = plt.subplots(figsize=(10, 4.6))
im = ax.imshow(piv.values, cmap="RdYlGn_r", vmin=0, vmax=200, aspect="auto")
ax.set_xticks(range(piv.shape[1])); ax.set_xticklabels(piv.columns, rotation=45, ha="right", fontsize=8)
ax.set_yticks(range(piv.shape[0])); ax.set_yticklabels(piv.index, fontsize=8)
for i in range(piv.shape[0]):
    for j in range(piv.shape[1]):
        v = piv.values[i, j]; ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=7, color="white" if v > 140 or v < 25 else "black")
ax.set_title("Budget used (%) by category and month  -  >100 = breach"); fig.colorbar(im, ax=ax, shrink=.8, label="% of budget")
for s in ax.spines.values(): s.set_visible(False)
save(fig, "03_budget_heatmap.png")

# 4 breaches by category
fig, ax = plt.subplots(figsize=(6.5, 4))
b = breach_by_cat.sort_values()
ax.barh(b.index, b.values, color=RED); ax.set_title("Months in breach by category (of 12)")
for i, v in enumerate(b.values): ax.text(v + .1, i, str(v), va="center", fontsize=9)
save(fig, "04_breaches_by_category.png")

# 5 weekday pattern
order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
wd = df[(df.txn_type == "EXPENSE") & (df.is_fixed_cost == 0) & (df.is_outlier == 0)].groupby("day_name").amount.sum().reindex(order)
fig, ax = plt.subplots(figsize=(6.5, 4))
ax.bar(wd.index, wd.values, color=[TEAL] * 5 + [ORANGE] * 2); ax.yaxis.set_major_formatter(inr)
ax.set_title("Variable spend by day of week (excl. one-off outliers)"); save(fig, "05_weekday.png")

# 6 top merchants
fig, ax = plt.subplots(figsize=(6.5, 4))
t = merch.head(8).sort_values(); ax.barh(t.index, t.values, color=NAVY); ax.xaxis.set_major_formatter(inr)
ax.set_title("Top 8 merchants by net spend"); save(fig, "06_top_merchants.png")

# 7 cumulative spend vs cumulative budget
daily = df.groupby("full_date").amount.sum().reindex(pd.date_range("2025-12-01", "2026-11-30"), fill_value=0)
cum = daily.cumsum(); cumb = pd.Series(np.arange(1, 366) * monthly_budget * 12 / 365, index=daily.index)
fig, ax = plt.subplots(figsize=(9, 3.8))
ax.plot(cum.index, cum.values, color=NAVY, lw=2.2, label="Cumulative net spend")
ax.plot(cumb.index, cumb.values, color=RED, ls="--", lw=1.4, label="Cumulative budget (pro-rata)")
ax.yaxis.set_major_formatter(inr); ax.legend(frameon=False); ax.set_title("Cumulative spend vs pro-rata budget"); save(fig, "07_cumulative.png")

# 8 payment mode
fig, ax = plt.subplots(figsize=(5.5, 4))
ax.bar(mode.index, mode.values, color=[NAVY, TEAL, ORANGE, GREY, "#BBB"][:len(mode)]); ax.yaxis.set_major_formatter(inr)
ax.set_title("Net spend by payment mode"); plt.xticks(rotation=20); save(fig, "08_payment_mode.png")

# 9 data-quality chart
dq = json.load(open(DOCS / "dq_log.json"))
items = {"Non-ISO date formats": dq["non_iso_date_formats_fixed"], "Blank/uncategorised": dq["blank_or_uncategorised_rows"],
         "Category case/typo": dq["category_case_or_typo_fixed"], "Amount text (₹/Rs/,)": dq["amount_text_with_symbols_fixed"],
         "Duplicate rows": dq["exact_duplicate_rows_removed"], "Missing payment mode": dq["payment_mode_missing_filled"],
         "Sign errors": dq["sign_errors_corrected"], "Missing amount": dq["missing_amount_dropped"]}
fig, ax = plt.subplots(figsize=(7, 4)); s = pd.Series(items).sort_values()
ax.barh(s.index, s.values, color=ORANGE); ax.set_title(f"Data-quality issues found in {dq['raw_rows']} raw rows")
for i, v in enumerate(s.values): ax.text(v + 2, i, str(v), va="center", fontsize=9)
save(fig, "09_data_quality.png")

# ---------------- dashboard preview (single-page composite) ----------------
fig = plt.figure(figsize=(16, 9.6), facecolor="#F4F6FA")
gs = fig.add_gridspec(4, 6, hspace=.7, wspace=.6, left=.09, right=.97, top=.89, bottom=.06)
fig.text(.09, .94, "Personal Expense Tracker & Budget Dashboard", fontsize=20, fontweight="bold", color=NAVY)
fig.text(.09, .91, "Dec 2025 - Nov 2026  |  amounts in INR  |  PREVIEW rendered from the cleaned data (the interactive .pbix is built from powerbi/BUILD_GUIDE.md)", fontsize=9, color=GREY)
cards = [("Net spend", f"₹{kpi['net_spend']:,.0f}"), ("Avg / month", f"₹{kpi['avg_monthly_net_spend']:,.0f}"),
         ("Refunds", f"₹{-kpi['refunds']:,.0f}"), ("Budget breaches", f"{kpi['budget_breaches_total']}"),
         ("Warnings (≥80%)", f"{kpi['budget_warnings_total']}"), ("Top category", f"{cat.index[0]} {cat.iloc[0]/cat.sum()*100:.0f}%")]
for i, (t_, v) in enumerate(cards):
    a = fig.add_subplot(gs[0, i]); a.axis("off"); a.set_facecolor("white")
    a.add_patch(plt.Rectangle((0, 0), 1, 1, transform=a.transAxes, color="white", ec="#D9DEE8"))
    a.text(.5, .62, v, ha="center", va="center", fontsize=17 if len(v) < 12 else 13, fontweight="bold", color=RED if "breach" in t_.lower() else NAVY, transform=a.transAxes)
    a.text(.5, .22, t_, ha="center", va="center", fontsize=9, color=GREY, transform=a.transAxes)
a = fig.add_subplot(gs[1:3, 0:3]); a.plot(x, monthly.values, marker="o", color=NAVY, lw=2.2); a.axhline(monthly_budget, color=RED, ls="--")
a.set_title("Monthly net spend vs budget", fontsize=10); a.yaxis.set_major_formatter(inr); a.tick_params(axis="x", rotation=45, labelsize=7)
a = fig.add_subplot(gs[1:3, 3:6]); a.pie(cat.values, colors=cols, startangle=90, wedgeprops=dict(width=.42, edgecolor="white"))
a.set_title("Category split", fontsize=10); a.legend(cat.index, loc="center left", bbox_to_anchor=(.95, .5), fontsize=6.5, frameon=False)
a = fig.add_subplot(gs[3, 0:3]); im = a.imshow(piv.values, cmap="RdYlGn_r", vmin=0, vmax=200, aspect="auto")
a.set_yticks(range(piv.shape[0])); a.set_yticklabels(piv.index, fontsize=6); a.set_xticks(range(piv.shape[1])); a.set_xticklabels([c[2:] for c in piv.columns], fontsize=6)
a.set_title("Budget used % (red = breach)", fontsize=10)
a = fig.add_subplot(gs[3, 3:6]); a.bar(wd.index, wd.values, color=[TEAL] * 5 + [ORANGE] * 2); a.set_title("Variable spend by weekday (excl. one-offs)", fontsize=10); a.yaxis.set_major_formatter(inr); a.tick_params(labelsize=7)
fig.savefig(CH / "00_dashboard_preview.png", dpi=150, facecolor=fig.get_facecolor()); plt.close(fig)

print(json.dumps({k: kpi[k] for k in ["net_spend", "gross_spend", "refunds", "avg_monthly_net_spend", "highest_month", "lowest_month",
      "months_over_total_budget", "budget_breaches_total", "budget_warnings_total", "breaches_by_category", "weekend_share_pct",
      "avg_txn_weekday", "avg_txn_weekend", "payment_mode_share_pct", "top5_merchants", "fixed_cost_share_pct", "worst_breaches",
      "category_share_pct", "outlier_total", "refund_rate_pct_of_gross"]}, indent=1, default=str))
