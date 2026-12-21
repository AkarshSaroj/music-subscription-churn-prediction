-- =====================================================================================
-- 00_setup.sql  |  Shared building blocks for the product analytics queries (01-07).
--
-- Runs first, creates TEMP tables/views only (nothing is written to disk).
-- Business framing: "Tarang Music" (fictional), using the real KKBox data.
-- Money: NT$ -> Rs with getvariable('inr_per_ntd') (set by scripts/04_run_sql.py from
--        config/assumptions.yaml). Price = actual_amount_paid (list price is 0 on 6.6% of rows).
-- Data ends 2017-03-31.
-- =====================================================================================

-- 1. Transactions with clean dates, Rs amounts and the tie-break "signature" used by
--    KKBox's official churn labeller (data/raw/WSDMChurnLabeller.scala) to order
--    several transactions on the same day.
CREATE OR REPLACE TEMP VIEW tx AS
SELECT
    msno, payment_method_id, payment_plan_days, plan_list_price, actual_amount_paid,
    is_auto_renew, is_cancel, transaction_date,
    membership_expire_date,                                         -- raw, used by the labeller logic
    CASE WHEN membership_expire_date BETWEEN DATE '2015-01-01' AND DATE '2020-01-01'
         THEN membership_expire_date END                    AS expire_date,   -- impossible dates -> NULL
    actual_amount_paid * getvariable('inr_per_ntd')::DOUBLE AS paid_inr,
    plan_list_price::VARCHAR || payment_plan_days::VARCHAR || payment_method_id::VARCHAR AS sig
FROM transactions;

-- 2. Paid months: one row per user per calendar month in which the user had a paid,
--    non-cancelled plan running (transaction month .. expiry month, capped at data end).
--    Approximation: a later cancellation that shortens the plan is not subtracted.
CREATE OR REPLACE TEMP TABLE user_month_paid AS
SELECT DISTINCT msno, month::DATE AS month
FROM (
    SELECT msno,
           unnest(generate_series(date_trunc('month', transaction_date),
                                  date_trunc('month', least(expire_date, DATE '2017-03-31')),
                                  INTERVAL 1 MONTH)) AS month
    FROM tx
    WHERE is_cancel = 0 AND actual_amount_paid > 0 AND expire_date >= transaction_date
);

-- 3. First paid transaction per user (for new payers, cohorts and tenure).
CREATE OR REPLACE TEMP TABLE first_pay AS
SELECT msno, min(transaction_date) AS first_pay_date
FROM tx
WHERE is_cancel = 0 AND actual_amount_paid > 0
GROUP BY msno;

-- 4. One row per labelled user (Feb 2017 = train, Mar 2017 = test) with segment attributes.
--    LEAKAGE RULE: everything is computed from data dated BEFORE the label month starts.
CREATE OR REPLACE TEMP TABLE label_feat AS
WITH hist AS (          -- transactions before the label month, newest first (labeller's order, reversed)
    SELECT l.split, l.label_month, l.is_churn, t.*,
           row_number() OVER (
               PARTITION BY l.split, t.msno
               ORDER BY t.transaction_date DESC, t.sig ASC, t.is_cancel DESC,
                        CASE WHEN t.is_cancel = 0 THEN t.membership_expire_date END DESC,
                        CASE WHEN t.is_cancel = 1 THEN t.membership_expire_date END ASC) AS rn
    FROM labels l
    JOIN tx t ON t.msno = l.msno AND t.transaction_date < l.label_month
),
last_tx AS (SELECT * FROM hist WHERE rn = 1),
last_paid AS (          -- latest paid plan, for the monthly price (scaled to 30 days)
    SELECT split, msno,
           arg_max(CASE WHEN payment_plan_days >= 30 THEN paid_inr * 30.0 / payment_plan_days
                        ELSE paid_inr END, transaction_date) AS price_inr_month
    FROM hist WHERE is_cancel = 0 AND actual_amount_paid > 0
    GROUP BY ALL
),
logs AS (               -- listening in the 4 months before the label month
    SELECT l.split, l.msno,
           sum(u.total_secs) FILTER (WHERE u.month = l.label_month - INTERVAL 1 MONTH) AS prev_secs,
           sum(u.active_days) FILTER (WHERE u.month = l.label_month - INTERVAL 1 MONTH) AS prev_days,
           sum(u.total_secs) FILTER (WHERE u.month BETWEEN l.label_month - INTERVAL 4 MONTH
                                                     AND l.label_month - INTERVAL 2 MONTH) / 3.0 AS avg3_secs
    FROM labels l
    JOIN user_month_logs u ON u.msno = l.msno
     AND u.month >= l.label_month - INTERVAL 4 MONTH AND u.month < l.label_month
    GROUP BY ALL
)
SELECT
    l.split, l.label_month, l.msno, l.is_churn,
    coalesce(p.price_inr_month, 0)                        AS price_inr_month,
    t.is_auto_renew, t.is_cancel AS last_is_cancel, t.payment_method_id, t.payment_plan_days,
    (t.actual_amount_paid < t.plan_list_price AND t.plan_list_price > 0) AS discounted,
    date_diff('month', f.first_pay_date, l.label_month)   AS tenure_months,
    m.city, m.registered_via, m.bd_clean, m.gender,
    coalesce(g.prev_secs, 0)                              AS prev_secs,
    coalesce(g.prev_days, 0)                              AS prev_days,
    coalesce(g.avg3_secs, 0)                              AS avg3_secs
FROM labels l
LEFT JOIN last_tx   t ON t.msno = l.msno AND t.split = l.split
LEFT JOIN last_paid p ON p.msno = l.msno AND p.split = l.split
LEFT JOIN first_pay f ON f.msno = l.msno AND f.first_pay_date < l.label_month
LEFT JOIN members   m ON m.msno = l.msno
LEFT JOIN logs      g ON g.msno = l.msno AND g.split = l.split;
