-- sqlldr userid=USER/PASS@DB control=fact_expense.ctl
OPTIONS (SKIP=1, ERRORS=0)
LOAD DATA
CHARACTERSET UTF8
INFILE '../../data/clean/fact_expense.csv'
APPEND INTO TABLE fact_expense
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' TRAILING NULLCOLS
(
  txn_id, date_key, category_id, mode_id, merchant, description, txn_type, amount, category_source, is_outlier
)
