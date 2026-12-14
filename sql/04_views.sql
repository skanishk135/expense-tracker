-- =====================================================================
-- 04_views.sql   Reporting views consumed by Power BI (Import or DirectQuery)
-- =====================================================================
CREATE OR REPLACE VIEW vw_expense_detail AS
SELECT f.txn_id, d.full_date, d.year_month, d.month_start, d.day_name, d.is_weekend,
       c.category_name, c.is_fixed_cost, m.payment_mode, f.merchant, f.description,
       f.txn_type, f.amount, f.category_source, f.is_outlier
FROM   fact_expense f
JOIN   dim_date d         ON d.date_key    = f.date_key
JOIN   dim_category c     ON c.category_id = f.category_id
JOIN   dim_payment_mode m ON m.mode_id     = f.mode_id;

CREATE OR REPLACE VIEW vw_monthly_summary AS
SELECT d.year_month, d.month_start,
       SUM(f.amount)                                              AS net_spend,
       SUM(CASE WHEN f.txn_type='EXPENSE' THEN f.amount ELSE 0 END) AS gross_spend,
       SUM(CASE WHEN f.txn_type='REFUND'  THEN f.amount ELSE 0 END) AS refunds,
       COUNT(*)                                                   AS txn_count
FROM   fact_expense f JOIN dim_date d ON d.date_key = f.date_key
GROUP  BY d.year_month, d.month_start;

CREATE OR REPLACE VIEW vw_budget_vs_actual AS
SELECT b.budget_month, TO_CHAR(b.budget_month,'YYYY-MM') AS year_month,
       c.category_id, c.category_name, b.budget_amount,
       NVL(a.spent,0) AS spent,
       b.budget_amount - NVL(a.spent,0) AS remaining,
       ROUND(100*NVL(a.spent,0)/NULLIF(b.budget_amount,0),1) AS pct_used,
       CASE WHEN NVL(a.spent,0) >  b.budget_amount     THEN 'BREACH'
            WHEN NVL(a.spent,0) >= 0.8*b.budget_amount THEN 'WARNING'
            ELSE 'OK' END AS status
FROM   budget b
JOIN   dim_category c ON c.category_id = b.category_id
LEFT JOIN ( SELECT d.month_start, f.category_id, SUM(f.amount) spent
            FROM fact_expense f JOIN dim_date d ON d.date_key = f.date_key
            GROUP BY d.month_start, f.category_id ) a
       ON a.month_start = b.budget_month AND a.category_id = b.category_id;

CREATE OR REPLACE VIEW vw_category_share AS
SELECT c.category_name, SUM(f.amount) net_spend,
       ROUND(100*RATIO_TO_REPORT(SUM(f.amount)) OVER (),2) pct_of_total
FROM fact_expense f JOIN dim_category c ON c.category_id = f.category_id
GROUP BY c.category_name;

CREATE OR REPLACE VIEW vw_data_quality AS
SELECT category_source, COUNT(*) txns, SUM(amount) amount
FROM fact_expense GROUP BY category_source;
