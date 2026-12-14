-- sqlldr userid=USER/PASS@DB control=dim_payment_mode.ctl
OPTIONS (SKIP=1, ERRORS=0)
LOAD DATA
CHARACTERSET UTF8
INFILE '../../data/clean/dim_payment_mode.csv'
APPEND INTO TABLE dim_payment_mode
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' TRAILING NULLCOLS
(
  mode_id, payment_mode
)
