-- sqlldr userid=USER/PASS@DB control=dim_date.ctl
OPTIONS (SKIP=1, ERRORS=0)
LOAD DATA
CHARACTERSET UTF8
INFILE '../../data/clean/dim_date.csv'
APPEND INTO TABLE dim_date
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' TRAILING NULLCOLS
(
  date_key, full_date DATE "YYYY-MM-DD", year, quarter, month_num, month_name,
  month_start DATE "YYYY-MM-DD", year_month, day_of_month, day_name, is_weekend, is_month_end
)
