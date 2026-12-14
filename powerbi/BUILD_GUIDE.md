# Power BI Build Guide  -  Personal Expense Tracker & Budget Dashboard

> **Status:** the interactive `.pbix` must be authored in **Power BI Desktop** (Windows). It cannot be generated
> outside Power BI Desktop, so this guide gives every step, every DAX measure and the exact numbers the finished
> report must show. Budget ~60-90 minutes. `charts/00_dashboard_preview.png` is the target look.

## 1. Connect to the data (two options)

**Option A - CSV (fastest, no Oracle needed):** Home > Get data > Text/CSV, load all five files from `data/clean/`:
`fact_expense.csv`, `dim_date.csv`, `dim_category.csv`, `dim_payment_mode.csv`, `budget.csv`.

**Option B - Oracle (matches the project brief):** Get data > Oracle database > server/service name > Import.
Select the tables `FACT_EXPENSE, DIM_DATE, DIM_CATEGORY, DIM_PAYMENT_MODE, BUDGET` (or the views in `04_views.sql`).
Requires Oracle Client / ODP.NET on the PC.

Power Query checks (Transform data): `dim_date[full_date]` and `[month_start]` -> **Date**;
`budget[budget_month]` -> **Date**; `fact_expense[amount]`, `budget[budget_amount]` -> **Fixed decimal number**;
`txn_type, merchant, category_source` -> Text; `is_outlier, is_weekend, is_month_end` -> Whole number.

## 2. Model (Model view)
Create these **one-to-many, single-direction** relationships (dimension -> fact):

| From (1) | To (many) |
|---|---|
| `dim_date[date_key]` | `fact_expense[date_key]` |
| `dim_category[category_id]` | `fact_expense[category_id]` |
| `dim_payment_mode[mode_id]` | `fact_expense[mode_id]` |
| `dim_category[category_id]` | `budget[category_id]` |

Then: select `dim_date` > Table tools > **Mark as date table** > `full_date`.
Sort `dim_date[month_name]` by `month_num`. Hide the key columns in report view.
Do **not** relate `budget[budget_month]` to `dim_date` (month_start is not unique); the `[Budget]` measure bridges it with TREATAS.

## 3. DAX measures  (Modeling > New measure; put them in a table called `_Measures`)

```DAX
Net Spend      = SUM ( fact_expense[amount] )            -- refunds are negative, so this is NET
Gross Spend    = CALCULATE ( [Net Spend], fact_expense[txn_type] = "EXPENSE" )
Refunds        = - CALCULATE ( [Net Spend], fact_expense[txn_type] = "REFUND" )
Txn Count      = COUNTROWS ( fact_expense )
Avg Daily Spend = DIVIDE ( [Net Spend], COUNTROWS ( dim_date ) )
Net Spend excl One-offs = CALCULATE ( [Net Spend], fact_expense[is_outlier] = 0 )

Budget         = CALCULATE ( SUM ( budget[budget_amount] ),
                             TREATAS ( VALUES ( dim_date[month_start] ), budget[budget_month] ) )
Budget Used %  = DIVIDE ( [Net Spend], [Budget] )
Budget Variance = [Budget] - [Net Spend]
Budget Status  = SWITCH ( TRUE (),
                    ISBLANK ( [Budget] ) || [Budget] = 0, "n/a",
                    [Net Spend] >  [Budget],        "BREACH",
                    [Net Spend] >= 0.8 * [Budget],  "WARNING",
                    "OK" )

Breach Count   = SUMX ( CROSSJOIN ( VALUES ( dim_date[month_start] ), VALUES ( dim_category[category_name] ) ),
                        IF ( [Budget] > 0 && [Net Spend] > [Budget], 1, 0 ) )
Warning Count  = SUMX ( CROSSJOIN ( VALUES ( dim_date[month_start] ), VALUES ( dim_category[category_name] ) ),
                        IF ( [Budget] > 0 && [Net Spend] <= [Budget] && [Net Spend] >= 0.8 * [Budget], 1, 0 ) )

MoM Change     = [Net Spend] - CALCULATE ( [Net Spend], DATEADD ( dim_date[full_date], -1, MONTH ) )
Cumulative Spend = CALCULATE ( [Net Spend], FILTER ( ALL ( dim_date ), dim_date[full_date] <= MAX ( dim_date[full_date] ) ) )
Top Category   = MAXX ( TOPN ( 1, VALUES ( dim_category[category_name] ), [Net Spend] ), dim_category[category_name] )
Uncategorised % = DIVIDE ( CALCULATE ( [Net Spend], dim_category[category_name] = "Uncategorised" ), [Net Spend] )
```

## 4. Report pages
**Page 1 - Overview.** Cards: `[Net Spend]`, `[Gross Spend]`, `[Refunds]`, `[Avg Daily Spend]`, `[Breach Count]`, `[Uncategorised %]` (6 KPIs).
Line chart `dim_date[year_month]` x `[Net Spend]` + a second line `[Budget]` (trend line). Donut `dim_category[category_name]` x `[Net Spend]` (category pie).
Slicers: **Month** (`year_month`), **Category**, **Payment mode**, **Transaction type** (4 slicers).

**Page 2 - Budget vs Actual.** Matrix: rows `category_name`, columns `year_month`, values `[Budget Used %]`;
Format > Cell elements > Background colour > rules: `>1` red, `0.8-1` amber, `<0.8` green. Clustered bar `category_name` with `[Budget]` and `[Net Spend]`.
Table: `year_month, category_name, [Budget], [Net Spend], [Budget Variance], [Budget Status]` filtered to Status = BREACH.

**Page 3 - Patterns & drill-down.** Line chart with the hierarchy `dim_date[year] > quarter > month_name > full_date` (use the **drill-down arrows**).
Bar `category_name > merchant` (drill category into merchants). Column chart `day_name` x `[Net Spend excl One-offs]`. Bar payment mode. Top-10 merchants (Top N filter on `merchant` by `[Net Spend]`).

**Page 4 - Data quality.** Cards: rows removed, uncategorised rows (6), outliers (4). Table of flagged outliers (`is_outlier = 1`) and of
`category_source` counts. Paste the numbers from `docs/data_quality_report.md`.

Theme: View > Themes > Browse for themes > `powerbi/expense_theme.json`.

## 5. RECONCILIATION - the report must match these numbers exactly
Set the visual filter to *all dates* and put `year_month` and `[Net Spend]` in a table.

| Month | Net spend (INR) |
|---|---|
| 2025-12 | 28,006.38 |
| 2026-01 | 36,797.64 |
| 2026-02 | 19,452.71 |
| 2026-03 | 36,817.64 |
| 2026-04 | 28,174.83 |
| 2026-05 | 40,667.97 |
| 2026-06 | 19,613.60 |
| 2026-07 | 29,214.50 |
| 2026-08 | 91,408.86 |
| 2026-09 | 19,814.89 |
| 2026-10 | 47,712.89 |
| 2026-11 | 31,848.44 |
| **TOTAL** | **429,530.35** |

Other checkpoints: Gross Spend **435,009.83** | Refunds **5,479.48** | Transactions **723** |
Breach Count **26** | Warning Count **52** | Uncategorised amount **1,850.00** (6 rows).
If any number differs, check (a) relationships are single-direction dim -> fact, (b) `amount` was not changed to *Whole number*,
(c) no slicer is filtering the page.

## 6. Save and publish
Save as `ExpenseTracker.pbix` in `powerbi/`. Export `File > Export > PDF` for the submission pack.
