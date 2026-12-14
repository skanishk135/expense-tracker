-- =====================================================================
-- 06_reconciliation.sql  Reconcile monthly totals: CSV (Python) vs Oracle vs Power BI
-- 1. Run Q1 in 03_queries.sql -> compare to data/clean/monthly_totals_python.csv
-- 2. In Power BI card/table use measure [Net Spend] by Month -> compare again.
-- Tolerance: exact to 2 decimals (acceptance criterion: difference = 0.00).
-- To do the comparison inside Oracle, load monthly_totals_python.csv into a
-- helper table and run the query below; every row should show diff = 0.
-- =====================================================================
CREATE TABLE recon_python_monthly (year_month VARCHAR2(7), net_spend NUMBER(14,2));
-- load with: sqlldr or SQL Developer import of data/clean/monthly_totals_python.csv

SELECT p.year_month, p.net_spend AS python_total, o.net_spend AS oracle_total,
       ROUND(p.net_spend - o.net_spend, 2) AS diff,
       CASE WHEN ABS(p.net_spend - o.net_spend) < 0.005 THEN 'MATCH' ELSE 'MISMATCH' END AS result
FROM   recon_python_monthly p
JOIN ( SELECT d.year_month, ROUND(SUM(f.amount),2) net_spend
       FROM fact_expense f JOIN dim_date d ON d.date_key=f.date_key GROUP BY d.year_month ) o
  ON o.year_month = p.year_month
ORDER  BY p.year_month;
