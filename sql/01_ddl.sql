-- =====================================================================
-- 01_ddl.sql   Personal Expense Tracker & Budget Dashboard  (Oracle 12c+)
-- Star schema: 1 fact + 3 dimensions + budget + alert log
-- Run as the project schema owner:  @01_ddl.sql
-- =====================================================================
-- Re-runnable: drop in reverse dependency order, ignore "does not exist"
BEGIN
  FOR t IN (SELECT column_value tn FROM TABLE(sys.odcivarchar2list(
              'BUDGET_ALERT','FACT_EXPENSE','BUDGET','DIM_PAYMENT_MODE','DIM_CATEGORY','DIM_DATE'))) LOOP
    BEGIN EXECUTE IMMEDIATE 'DROP TABLE '||t.tn||' CASCADE CONSTRAINTS PURGE';
    EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;
  END LOOP;
END;
/

CREATE TABLE dim_category (
  category_id    NUMBER(3)      CONSTRAINT pk_dim_category PRIMARY KEY,
  category_name  VARCHAR2(40)   NOT NULL CONSTRAINT uq_category_name UNIQUE,
  is_fixed_cost  NUMBER(1)      DEFAULT 0 NOT NULL CONSTRAINT ck_fixed CHECK (is_fixed_cost IN (0,1))
);

CREATE TABLE dim_payment_mode (
  mode_id        NUMBER(2)      CONSTRAINT pk_dim_mode PRIMARY KEY,
  payment_mode   VARCHAR2(20)   NOT NULL CONSTRAINT uq_payment_mode UNIQUE
);

CREATE TABLE dim_date (
  date_key       NUMBER(8)      CONSTRAINT pk_dim_date PRIMARY KEY,   -- YYYYMMDD
  full_date      DATE           NOT NULL CONSTRAINT uq_full_date UNIQUE,
  year           NUMBER(4)      NOT NULL,
  quarter        NUMBER(1)      NOT NULL,
  month_num      NUMBER(2)      NOT NULL,
  month_name     VARCHAR2(3)    NOT NULL,
  month_start    DATE           NOT NULL,
  year_month     VARCHAR2(7)    NOT NULL,                            -- 'YYYY-MM'
  day_of_month   NUMBER(2)      NOT NULL,
  day_name       VARCHAR2(3)    NOT NULL,
  is_weekend     NUMBER(1)      NOT NULL,
  is_month_end   NUMBER(1)      NOT NULL
);

CREATE TABLE budget (
  budget_month   DATE           NOT NULL,                            -- 1st of month
  category_id    NUMBER(3)      NOT NULL,
  budget_amount  NUMBER(10,2)   NOT NULL CONSTRAINT ck_budget_pos CHECK (budget_amount >= 0),
  CONSTRAINT pk_budget PRIMARY KEY (budget_month, category_id),
  CONSTRAINT fk_budget_cat FOREIGN KEY (category_id) REFERENCES dim_category(category_id)
);

CREATE TABLE fact_expense (
  txn_id          VARCHAR2(10)   CONSTRAINT pk_fact_expense PRIMARY KEY,
  date_key        NUMBER(8)      NOT NULL,
  category_id     NUMBER(3)      NOT NULL,
  mode_id         NUMBER(2)      NOT NULL,
  merchant        VARCHAR2(60),
  description     VARCHAR2(120),
  txn_type        VARCHAR2(10)   NOT NULL CONSTRAINT ck_txn_type CHECK (txn_type IN ('EXPENSE','REFUND')),
  amount          NUMBER(12,2)   NOT NULL,                           -- signed: refunds are negative
  category_source VARCHAR2(30),                                      -- original / inferred_from_merchant / unresolved
  is_outlier      NUMBER(1)      DEFAULT 0 NOT NULL,
  CONSTRAINT fk_fact_date FOREIGN KEY (date_key)    REFERENCES dim_date(date_key),
  CONSTRAINT fk_fact_cat  FOREIGN KEY (category_id) REFERENCES dim_category(category_id),
  CONSTRAINT fk_fact_mode FOREIGN KEY (mode_id)     REFERENCES dim_payment_mode(mode_id),
  -- sign rule enforced in the database as well as in Python
  CONSTRAINT ck_sign CHECK ( (txn_type='EXPENSE' AND amount > 0) OR (txn_type='REFUND' AND amount < 0) )
);
CREATE INDEX ix_fact_date ON fact_expense(date_key);
CREATE INDEX ix_fact_cat  ON fact_expense(category_id);

CREATE TABLE budget_alert (
  alert_id       NUMBER GENERATED ALWAYS AS IDENTITY CONSTRAINT pk_budget_alert PRIMARY KEY,
  budget_month   DATE           NOT NULL,
  category_id    NUMBER(3)      NOT NULL,
  budget_amount  NUMBER(10,2)   NOT NULL,
  spent_amount   NUMBER(12,2)   NOT NULL,
  pct_used       NUMBER(7,2),
  status         VARCHAR2(10)   NOT NULL CONSTRAINT ck_alert_status CHECK (status IN ('OK','WARNING','BREACH')),
  checked_on     TIMESTAMP      DEFAULT SYSTIMESTAMP NOT NULL,
  CONSTRAINT fk_alert_cat FOREIGN KEY (category_id) REFERENCES dim_category(category_id)
);
