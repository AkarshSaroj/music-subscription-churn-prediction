-- =====================================================================================
-- 03_cohort_retention.sql  |  Retention triangle by first-payment month.
--
-- cohort        : month of the user's first paid payment
-- months_since  : 0 = the cohort month itself, 1 = next month, ...
-- retention     : share of the cohort with a paid plan running in that month
-- Cohorts before Apr 2015 are left-censored (data starts Jan 2015, so they include users
-- who were already subscribed) and are flagged.
-- =====================================================================================
WITH cohort AS (
    SELECT msno, date_trunc('month', first_pay_date)::DATE AS cohort
    FROM first_pay
),
sizes AS (SELECT cohort, count(*) AS cohort_users FROM cohort GROUP BY 1)
SELECT
    c.cohort,
    date_diff('month', c.cohort, p.month)              AS months_since,
    s.cohort_users,
    count(*)                                           AS retained_users,
    round(count(*) / s.cohort_users, 4)                AS retention,
    c.cohort < DATE '2015-04-01'                       AS left_censored
FROM cohort c
JOIN user_month_paid p ON p.msno = c.msno AND p.month >= c.cohort
JOIN sizes s ON s.cohort = c.cohort
GROUP BY c.cohort, months_since, s.cohort_users
ORDER BY c.cohort, months_since;
