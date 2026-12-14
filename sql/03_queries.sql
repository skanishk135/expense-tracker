-- =====================================================================
-- 03_queries.sql   Analytical queries (Oracle).  Net spend = SUM(amount)
-- because refunds are stored as negative amounts.
-- =====================================================================

-- Q0  Row-count sanity check after load
SELECT 'dim_category' t, COUNT(*) n FROM dim_category UNION ALL
SELECT 'dim_payment_mode', COUNT(*) FROM dim_payment_mode UNION ALL
SELECT 'dim_date', COUNT(*) FROM dim_date UNION ALL
SELECT 'budget', COUNT(*) FROM budget UNION ALL
SELECT 'fact_expense', COUNT(*) FROM fact_expense;

-- Q1  Monthly net spend (RECONCILIATION QUERY - compare with data/clean/monthly_totals_python.csv)
SELECT d.year_month,
       ROUND(SUM(f.amount),2)                                          AS net_spend,
       ROUND(SUM(CASE WHEN f.txn_type='EXPENSE' THEN f.amount END),2)  AS gross_spend,
       ROUND(SUM(CASE WHEN f.txn_type='REFUND'  THEN f.amount END),2)  AS refunds,
       COUNT(*)                                                        AS txn_count
FROM   fact_expense f JOIN dim_date d ON d.date_key = f.date_key
GROUP  BY d.year_month
ORDER  BY d.year_month;

-- Q2  Spend by category with share of total (window function)
SELECT c.category_name,
       ROUND(SUM(f.amount),2) AS net_spend,
       ROUND(100*RATIO_TO_REPORT(SUM(f.amount)) OVER (),2) AS pct_of_total
FROM   fact_expense f JOIN dim_category c ON c.category_id = f.category_id
GROUP  BY c.category_name
ORDER  BY net_spend DESC;

-- Q3  Month-over-month change and running (cumulative) total
SELECT year_month, net_spend,
       net_spend - LAG(net_spend) OVER (ORDER BY year_month)                    AS mom_change,
       ROUND(100*(net_spend - LAG(net_spend) OVER (ORDER BY year_month))
                  / NULLIF(LAG(net_spend) OVER (ORDER BY year_month),0),2)      AS mom_pct,
       SUM(net_spend) OVER (ORDER BY year_month ROWS UNBOUNDED PRECEDING)       AS cumulative_spend
FROM ( SELECT d.year_month, ROUND(SUM(f.amount),2) net_spend
       FROM fact_expense f JOIN dim_date d ON d.date_key=f.date_key
       GROUP BY d.year_month )
ORDER BY year_month;

-- Q4  Budget vs actual per month & category (budget breach = actual > budget)
SELECT TO_CHAR(b.budget_month,'YYYY-MM') AS year_month,
       c.category_name,
       b.budget_amount,
       NVL(a.spent,0)                                         AS spent,
       b.budget_amount - NVL(a.spent,0)                       AS remaining,
       ROUND(100*NVL(a.spent,0)/NULLIF(b.budget_amount,0),1)  AS pct_used,
       CASE WHEN NVL(a.spent,0) >  b.budget_amount        THEN 'BREACH'
            WHEN NVL(a.spent,0) >= 0.8*b.budget_amount    THEN 'WARNING'
            ELSE 'OK' END                                     AS status
FROM   budget b
JOIN   dim_category c ON c.category_id = b.category_id
LEFT JOIN ( SELECT d.month_start, f.category_id, SUM(f.amount) spent
            FROM fact_expense f JOIN dim_date d ON d.date_key=f.date_key
            GROUP BY d.month_start, f.category_id ) a
       ON a.month_start = b.budget_month AND a.category_id = b.category_id
ORDER  BY b.budget_month, c.category_name;

-- Q5  Top 3 categories each month (RANK within month)
SELECT * FROM (
  SELECT d.year_month, c.category_name, ROUND(SUM(f.amount),2) spent,
         RANK() OVER (PARTITION BY d.year_month ORDER BY SUM(f.amount) DESC) rnk
  FROM fact_expense f
  JOIN dim_date d     ON d.date_key=f.date_key
  JOIN dim_category c ON c.category_id=f.category_id
  GROUP BY d.year_month, c.category_name )
WHERE rnk <= 3
ORDER BY year_month, rnk;

-- Q6  Top 10 merchants by net spend
SELECT * FROM (
  SELECT merchant, COUNT(*) txns, ROUND(SUM(amount),2) net_spend
  FROM fact_expense GROUP BY merchant ORDER BY net_spend DESC )
WHERE ROWNUM <= 10;

-- Q7  Weekday vs weekend pattern
SELECT d.day_name, d.is_weekend, COUNT(*) txns,
       ROUND(AVG(f.amount),2) avg_txn, ROUND(SUM(f.amount),2) net_spend
FROM fact_expense f JOIN dim_date d ON d.date_key=f.date_key
WHERE f.txn_type='EXPENSE'
GROUP BY d.day_name, d.is_weekend
ORDER BY net_spend DESC;

-- Q8  Payment-mode mix
SELECT m.payment_mode, COUNT(*) txns, ROUND(SUM(f.amount),2) net_spend,
       ROUND(100*RATIO_TO_REPORT(SUM(f.amount)) OVER (),1) pct
FROM fact_expense f JOIN dim_payment_mode m ON m.mode_id=f.mode_id
GROUP BY m.payment_mode ORDER BY net_spend DESC;

-- Q9  Month-end boundary check: transactions dated on the last day / 1st day belong to THEIR OWN month
SELECT d.full_date, d.year_month, COUNT(*) txns, ROUND(SUM(f.amount),2) amt
FROM fact_expense f JOIN dim_date d ON d.date_key=f.date_key
WHERE d.is_month_end = 1 OR d.day_of_month = 1
GROUP BY d.full_date, d.year_month
ORDER BY d.full_date;

-- Q10 Refund analysis: refunds and the original-spend they offset
SELECT c.category_name,
       COUNT(CASE WHEN f.txn_type='REFUND' THEN 1 END)            refund_count,
       ABS(ROUND(SUM(CASE WHEN f.txn_type='REFUND'  THEN f.amount END),2)) refunded,
       ROUND(SUM(CASE WHEN f.txn_type='EXPENSE' THEN f.amount END),2)      gross_spend
FROM fact_expense f JOIN dim_category c ON c.category_id=f.category_id
GROUP BY c.category_name
HAVING COUNT(CASE WHEN f.txn_type='REFUND' THEN 1 END) > 0
ORDER BY refunded DESC;

-- Q11 Uncategorised spend (data-quality KPI)
SELECT category_source, COUNT(*) txns, ROUND(SUM(amount),2) amt
FROM fact_expense GROUP BY category_source;

-- Q12 Flagged outliers (kept in analysis, shown separately)
SELECT f.txn_id, d.full_date, c.category_name, f.merchant, f.amount
FROM fact_expense f
JOIN dim_date d ON d.date_key=f.date_key
JOIN dim_category c ON c.category_id=f.category_id
WHERE f.is_outlier = 1 ORDER BY f.amount DESC;

-- Q13 Average daily spend & projected month-end for the latest month (simple run-rate)
SELECT year_month, net_spend,
       ROUND(net_spend / days_elapsed, 2)                       AS avg_daily_spend,
       ROUND(net_spend / days_elapsed * days_in_month, 2)       AS projected_month_total
FROM ( SELECT d.year_month, SUM(f.amount) net_spend,
              MAX(d.day_of_month) days_elapsed,
              TO_NUMBER(TO_CHAR(LAST_DAY(MAX(d.full_date)),'DD')) days_in_month
       FROM fact_expense f JOIN dim_date d ON d.date_key=f.date_key
       GROUP BY d.year_month )
ORDER BY year_month DESC FETCH FIRST 1 ROW ONLY;
