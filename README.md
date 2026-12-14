# Personal Expense Tracker and Budget Dashboard
**ABES B.Tech 2nd Year - Data Analyst Project 9** | Python + Oracle SQL / PL/SQL + Power BI

Cleans a messy personal expense export, models it as a star schema in Oracle, flags budget breaches with a PL/SQL procedure
and presents spend vs budget in a Power BI dashboard.

![dashboard preview](charts/00_dashboard_preview.png)

## Headline results (Dec 2025 - Nov 2026, INR)
* **₹4,29,530** net spend, ₹35,794/month vs a ₹32,000 budget; 723 clean transactions.
* **26 budget breaches / 52 warnings** across 144 month-category budgets (PL/SQL-flagged).
* Rent timing (3 payments made on the 31st) and four one-off purchases explain most of the overrun; **Food & Dining** is the real recurring overrun (9 of 12 months).
* 21/21 verification tests pass; monthly totals reconcile SQL = Python = hand calculation (difference 0.00).

## Folder map
| Path | What |
|---|---|
| `python/01_generate_data.py` | Self-generated dataset (seeded) with injected defects -> `data/raw/` |
| `python/02_clean_data.py` | Cleaning rules R1-R8 -> star-schema CSVs in `data/clean/` + `docs/dq_log.json` |
| `python/03_analysis_and_charts.py` | KPIs, insights tables, charts, dashboard preview |
| `python/04_build_reports.py` | Builds the data-quality report, insights and Word report from outputs |
| `sql/` | `01_ddl` `02_load` (+`load/*.ctl`) `03_queries` `04_views` `05_plsql_budget_check` `06_reconciliation` |
| `powerbi/` | `BUILD_GUIDE.md` (model, DAX, pages, expected numbers) + `expense_theme.json` |
| `tests/test_pipeline.py` | 21 checks incl. SQL-vs-Python reconciliation and ground-truth comparison |
| `docs/` | `Project_Report.docx`, `data_quality_report.md`, `insights.md`, ER diagram, demo script, checklist |

## Run it
```bash
pip install -r requirements.txt
bash run_all.sh            # generate -> clean -> test -> analyse -> reports
```
Oracle: run `sql/01_ddl.sql`, load with the `sql/load/*.ctl` files (see `sql/02_load.md`), then `03`-`06`.
Power BI: follow `powerbi/BUILD_GUIDE.md`; the finished report must show the numbers in its section 5.

## Honest notes
* Data is synthetic (permitted by the project brief), seeded for reproducibility.
* The Oracle scripts were authored to Oracle 12c+ syntax but the build environment had no Oracle server: the logic was verified by running the same schema and portable equivalents in SQLite. Run the scripts once in Oracle and compare with the test output.
* 3 raw rows had no amount and are dropped (about ₹4,740, 1.1% of true spend) - see `docs/data_quality_report.md`.

## Push to GitHub
```bash
git init && git add . && git commit -m "Expense tracker: Python + Oracle + Power BI"
git branch -M main
git remote add origin https://github.com/<your-username>/expense-tracker-dashboard.git
git push -u origin main
```
