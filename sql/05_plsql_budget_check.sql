-- =====================================================================
-- 05_plsql_budget_check.sql   PL/SQL budget-breach checker
--   fn_month_spend(month, category)   -> net spend
--   sp_budget_check(month)            -> writes OK / WARNING / BREACH rows to budget_alert
--   sp_budget_check_all               -> runs for every month that has a budget
-- Rules (documented KPI definitions):
--   BREACH  : spent  >  budget
--   WARNING : spent  >= 80% of budget and <= budget
--   OK      : otherwise
-- =====================================================================
SET SERVEROUTPUT ON

CREATE OR REPLACE FUNCTION fn_month_spend (
  p_month    IN DATE,
  p_category IN NUMBER
) RETURN NUMBER IS
  v_spent NUMBER;
BEGIN
  SELECT NVL(SUM(f.amount),0)
    INTO v_spent
    FROM fact_expense f
    JOIN dim_date d ON d.date_key = f.date_key
   WHERE d.month_start = TRUNC(p_month,'MM')   -- month-end days stay in their own month
     AND f.category_id = p_category;
  RETURN v_spent;
END fn_month_spend;
/

CREATE OR REPLACE PROCEDURE sp_budget_check (p_month IN DATE) IS
  c_warn_pct CONSTANT NUMBER := 0.8;
  v_month    DATE := TRUNC(p_month,'MM');
  v_spent    NUMBER;
  v_status   VARCHAR2(10);
  v_pct      NUMBER;
  v_breaches PLS_INTEGER := 0;
  v_rows     PLS_INTEGER := 0;
BEGIN
  -- idempotent: clear earlier results for this month
  DELETE FROM budget_alert WHERE budget_month = v_month;

  FOR r IN (SELECT b.category_id, b.budget_amount, c.category_name
              FROM budget b JOIN dim_category c ON c.category_id = b.category_id
             WHERE b.budget_month = v_month) LOOP
    v_spent := fn_month_spend(v_month, r.category_id);
    v_pct   := CASE WHEN r.budget_amount = 0 THEN NULL
                    ELSE ROUND(100 * v_spent / r.budget_amount, 2) END;
    v_status := CASE WHEN v_spent >  r.budget_amount            THEN 'BREACH'
                     WHEN v_spent >= c_warn_pct*r.budget_amount THEN 'WARNING'
                     ELSE 'OK' END;
    INSERT INTO budget_alert (budget_month, category_id, budget_amount, spent_amount, pct_used, status)
    VALUES (v_month, r.category_id, r.budget_amount, v_spent, v_pct, v_status);
    v_rows := v_rows + 1;
    IF v_status = 'BREACH' THEN
      v_breaches := v_breaches + 1;
      DBMS_OUTPUT.PUT_LINE('BREACH  '||TO_CHAR(v_month,'YYYY-MM')||'  '||RPAD(r.category_name,15)||
                           ' budget='||r.budget_amount||' spent='||v_spent||' ('||v_pct||'%)');
    END IF;
  END LOOP;

  IF v_rows = 0 THEN
    RAISE_APPLICATION_ERROR(-20001, 'No budget defined for month '||TO_CHAR(v_month,'YYYY-MM'));
  END IF;
  COMMIT;
  DBMS_OUTPUT.PUT_LINE(TO_CHAR(v_month,'YYYY-MM')||': '||v_breaches||' breach(es) in '||v_rows||' categories');
EXCEPTION
  WHEN OTHERS THEN ROLLBACK; RAISE;
END sp_budget_check;
/

CREATE OR REPLACE PROCEDURE sp_budget_check_all IS
BEGIN
  FOR m IN (SELECT DISTINCT budget_month FROM budget ORDER BY 1) LOOP
    sp_budget_check(m.budget_month);
  END LOOP;
END sp_budget_check_all;
/

-- ---------------------------- TEST BLOCK ------------------------------
BEGIN
  sp_budget_check_all;
END;
/
-- Breach summary by month (this is the "budget breach flagged by PL/SQL" acceptance check)
SELECT TO_CHAR(budget_month,'YYYY-MM') AS month, status, COUNT(*) AS categories
FROM   budget_alert GROUP BY budget_month, status ORDER BY budget_month, status;

-- Negative test: month with no budget must raise ORA-20001
-- BEGIN sp_budget_check(DATE '2030-01-01'); END;
