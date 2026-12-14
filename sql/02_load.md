# 02 - Loading the cleaned CSVs into Oracle

Load order matters (foreign keys): dimensions -> budget -> fact.

```bash
cd sql/load
sqlldr userid=USER/PASS@DB control=dim_category.ctl     log=dim_category.log
sqlldr userid=USER/PASS@DB control=dim_payment_mode.ctl log=dim_payment_mode.log
sqlldr userid=USER/PASS@DB control=dim_date.ctl         log=dim_date.log
sqlldr userid=USER/PASS@DB control=budget.ctl           log=budget.log
sqlldr userid=USER/PASS@DB control=fact_expense.ctl     log=fact_expense.log
```
Alternative (no command line): SQL Developer -> right-click table -> Import Data -> choose the CSV in `data/clean/`
(tick "Header", set date format `YYYY-MM-DD`).

Expected row counts after load (verify with `03_queries.sql` Q0):
dim_category 13, dim_payment_mode 5, dim_date 365, budget 144, fact_expense 723.
