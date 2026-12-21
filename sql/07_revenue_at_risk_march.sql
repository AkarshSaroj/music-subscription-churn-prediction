-- =====================================================================================
-- 07_revenue_at_risk_march.sql  |  Revenue at risk, March 2017 label month (test set), Rs.
--
-- monthly revenue at risk = sum of churners' monthly plan price (30-day equivalent)
-- annualised             = monthly x 12 (if each churner would otherwise have stayed a year)
-- Top 5 segments come from 04_churn_by_segment (segments of 5,000 users up to half of all
-- users, so 'majority' groups like 'gender: missing' don't crowd the list), ranked two ways:
-- by revenue at risk (where the money is) and by lift (where churn is most concentrated).
-- =====================================================================================
WITH overall AS (
    SELECT 'overall' AS ranking, 'all March-expiring users' AS segment,
           count(*) AS users, avg(is_churn) AS churn_rate, 1.0 AS lift,
           sum(is_churn * price_inr_month) AS revenue_at_risk_inr
    FROM label_feat WHERE split = 'test'
),
seg AS (
    SELECT segment_type || ': ' || segment AS segment, users, churn_rate, lift, revenue_at_risk_inr
    FROM read_csv(getvariable('results_dir') || '/04_churn_by_segment.csv')
    WHERE split = 'test' AND users >= 5000
      AND users <= 0.5 * (SELECT users FROM overall)      -- skip 'everyone else' segments
),
by_money AS (SELECT 'top 5 by revenue at risk' AS ranking, * FROM seg ORDER BY revenue_at_risk_inr DESC LIMIT 5),
by_lift  AS (SELECT 'top 5 by lift' AS ranking, * FROM seg ORDER BY lift DESC LIMIT 5)
SELECT ranking, segment, users,
       round(churn_rate, 4)                                         AS churn_rate,
       round(lift, 2)                                               AS lift,
       round(revenue_at_risk_inr)                                   AS revenue_at_risk_inr,
       round(revenue_at_risk_inr * 12)                              AS annualised_inr,
       round(revenue_at_risk_inr / (SELECT revenue_at_risk_inr FROM overall), 4) AS share_of_total
FROM (SELECT * FROM overall UNION ALL SELECT * FROM by_money UNION ALL SELECT * FROM by_lift);
