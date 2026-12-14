# Demo video script (target 5-6 minutes, screen recording + voice)

| Time | Show | Say |
|---|---|---|
| 0:00 | Title slide / README | Name, roll no., project 9: Personal Expense Tracker and Budget Dashboard. The problem: messy expense exports, no clear view of budget breaches. |
| 0:30 | `data/raw/expenses_raw.csv` in Excel | This is the raw export: mixed date formats, "Rs." amounts, blank categories, duplicates. 740 rows. |
| 1:15 | Run `bash run_all.sh` in terminal | One command regenerates data, cleans it and runs 21 tests - all pass. Show `docs/data_quality_report.md`. |
| 2:00 | `charts/` + ER diagram | Star schema: one fact, three dimensions, budget and alert tables. Refunds are negative so net spend is a SUM. |
| 2:45 | SQL Developer: run `01_ddl.sql`, load, then Q1 | Row counts 13/5/365/144/723. Q1 monthly totals match the Python file - difference 0.00. |
| 3:30 | Run `sp_budget_check_all`, then the breach summary | PL/SQL flags 26 breaches and 52 warnings; show one breach row, e.g. Aug-2026 Shopping. |
| 4:15 | Power BI report, click slicers, drill from month to day, category to merchant | Overview, budget heat-matrix, drill-down, data-quality page. Totals reconcile with the guide's table. |
| 5:15 | `docs/insights.md` | Key insight: much of the "overspend" is rent timing and one-off purchases; Food & Dining is the real recurring overrun. Limitations: synthetic data, 3 unrecoverable rows. |
