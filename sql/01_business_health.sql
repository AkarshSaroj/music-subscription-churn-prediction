-- =====================================================================================
-- 01_business_health.sql  |  Monthly business health, Jan 2015 - Mar 2017.
--
-- paying_subscribers : users with a paid, non-cancelled plan running in the month
-- paying_users       : users who made at least one paid payment in the month
-- new_payers         : users whose first-ever paid payment is in the month
-- renewals           : paid payments by users who had paid before
-- cancellations      : cancellation transactions (is_cancel = 1) in the month
-- revenue_inr        : sum of actual_amount_paid on paid, non-cancelled payments, in Rs
-- arppu_inr          : revenue_inr / paying_users (average revenue per paying user)
-- =====================================================================================
WITH paid AS (
    SELECT t.*, f.first_pay_date
    FROM tx t JOIN first_pay f USING (msno)
    WHERE t.is_cancel = 0 AND t.actual_amount_paid > 0
),
payments AS (
    SELECT date_trunc('month', transaction_date)::DATE AS month,
           count(DISTINCT msno)                                          AS paying_users,
           count(DISTINCT msno) FILTER (WHERE date_trunc('month', first_pay_date)
                                            = date_trunc('month', transaction_date)) AS new_payers,
           count(*) FILTER (WHERE transaction_date > first_pay_date)     AS renewals,
           sum(paid_inr)                                                 AS revenue_inr
    FROM paid GROUP BY 1
),
active AS (
    SELECT month, count(*) AS paying_subscribers FROM user_month_paid GROUP BY 1
),
cancels AS (
    SELECT date_trunc('month', transaction_date)::DATE AS month,
           count(*) AS cancellations, count(DISTINCT msno) AS cancelling_users
    FROM tx WHERE is_cancel = 1 GROUP BY 1
)
SELECT
    p.month,
    a.paying_subscribers,
    p.paying_users,
    p.new_payers,
    p.renewals,
    c.cancellations,
    c.cancelling_users,
    round(p.revenue_inr)                          AS revenue_inr,
    round(p.revenue_inr / p.paying_users, 1)      AS arppu_inr,
    CASE
        WHEN p.month < DATE '2015-04-01'
            THEN 'Partial: data starts Jan 2015, so existing subscribers look like new payers'
        WHEN p.month = DATE '2017-03-01'
            THEN 'Partial: March comes only from the refreshed v2 file; plans running past 31 Mar are cut'
    END                                           AS data_note
FROM payments p
LEFT JOIN active  a USING (month)
LEFT JOIN cancels c USING (month)
WHERE p.month BETWEEN DATE '2015-01-01' AND DATE '2017-03-01'
ORDER BY p.month;
