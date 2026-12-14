-- sqlldr userid=USER/PASS@DB control=dim_category.ctl
OPTIONS (SKIP=1, ERRORS=0)
LOAD DATA
CHARACTERSET UTF8
INFILE '../../data/clean/dim_category.csv'
APPEND INTO TABLE dim_category
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' TRAILING NULLCOLS
(
  category_id, category_name, is_fixed_cost
)
