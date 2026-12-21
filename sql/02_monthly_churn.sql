-- =====================================================================================
-- 02_monthly_churn.sql  |  Monthly churn rate rebuilt from transactions.
--
-- Follows KKBox's official labeller (data/raw/WSDMChurnLabeller.scala), for every month m:
--   1. Candidates: take each user's LAST transaction dated in month m-1; the user is a
--      candidate if that transaction's expiry date falls in month m.
--   2. Look at the user's transactions from the start of month m onward, in labeller order.
--      Cancellations before the first renewal can pull the expiry date earlier.
--   3. Churn = no renewal (non-cancel transaction) at all, or the first renewal comes
--      30+ days after the (possibly earlier) expiry date.
-- A month needs 30 days of data after its last expiry: full window only up to Feb 2017
-- (data ends 31 Mar 2017). March 2017 is shown but flagged.
-- Per-user results are kept in TEMP TABLE churn_users (used by 02b to validate against labels).
-- =====================================================================================
CREATE OR REPLACE TEMP TABLE churn_users AS
WITH ordered AS (
    SELECT *,
           date_trunc('month', transaction_date)::DATE + INTERVAL 1 MONTH AS label_month,
           row_number() OVER (
               PARTITION BY msno, date_trunc('month', transaction_date)
               ORDER BY transaction_date DESC, sig ASC, is_cancel DESC,
                        CASE WHEN is_cancel = 0 THEN membership_expire_date END DESC,
                        CASE WHEN is_cancel = 1 THEN membership_expire_date END ASC) AS rn
    FROM tx
),
candidates AS (                 -- step 1
    SELECT msno, label_month::DATE AS label_month, membership_expire_date AS last_expire
    FROM ordered
    WHERE rn = 1
      AND date_trunc('month', membership_expire_date) = label_month
      AND label_month BETWEEN DATE '2015-02-01' AND DATE '2017-03-01'
),
future AS (                     -- step 2: only transactions that can still change the answer
    SELECT c.msno, c.label_month, c.last_expire,
           t.transaction_date, t.is_cancel, t.membership_expire_date,
           row_number() OVER (
               PARTITION BY c.msno, c.label_month
               ORDER BY t.transaction_date, t.sig DESC, t.is_cancel,
                        CASE WHEN t.is_cancel = 0 THEN t.membership_expire_date END,
                        CASE WHEN t.is_cancel = 1 THEN t.membership_expire_date END DESC) AS seq
    FROM candidates c
    JOIN tx t ON t.msno = c.msno
             AND t.transaction_date >= c.label_month
             AND t.transaction_date <  c.last_expire + INTERVAL 30 DAY   -- later renewals = churn anyway
),
first_renewal AS (
    SELECT msno, label_month, min(seq) AS renew_seq
    FROM future WHERE is_cancel = 0 GROUP BY ALL
),
user_result AS (                -- step 3
    SELECT c.msno, c.label_month,
           max(f.transaction_date) FILTER (WHERE f.seq = r.renew_seq)                   AS renew_date,
           least(c.last_expire,
                 coalesce(min(f.membership_expire_date) FILTER (WHERE f.is_cancel = 1 AND f.seq < r.renew_seq),
                          c.last_expire)) AS effective_expire
    FROM candidates c
    LEFT JOIN first_renewal r USING (msno, label_month)
    LEFT JOIN future f USING (msno, label_month)
    GROUP BY c.msno, c.label_month, c.last_expire
),
labelled AS (
    SELECT *, (renew_date IS NULL OR date_diff('day', effective_expire, renew_date) >= 30)::INT AS is_churn
    FROM user_result
)
SELECT * FROM labelled;

SELECT label_month AS month,
       count(*)                AS expiring_users,
       sum(is_churn)           AS churners,
       round(avg(is_churn), 4) AS churn_rate,
       (label_month <= DATE '2017-02-01') AS full_30_day_window
FROM churn_users
GROUP BY label_month
ORDER BY label_month;
