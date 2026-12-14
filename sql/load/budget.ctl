-- sqlldr userid=USER/PASS@DB control=budget.ctl
OPTIONS (SKIP=1, ERRORS=0)
LOAD DATA
CHARACTERSET UTF8
INFILE '../../data/clean/budget.csv'
APPEND INTO TABLE budget
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' TRAILING NULLCOLS
(
  budget_month DATE "YYYY-MM-DD", category_id, budget_amount
)
