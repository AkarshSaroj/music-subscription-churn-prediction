-- =====================================================================================
-- 04_churn_by_segment.sql  |  Churn rate by segment, Feb 2017 (train) and Mar 2017 (test).
--
-- Segment attributes come from label_feat (00_setup.sql): all measured BEFORE the label
-- month starts, so nothing here leaks the outcome.
-- lift                = segment churn rate / overall churn rate for that month
-- revenue_at_risk_inr = sum over churners of their monthly plan price (Rs, 30-day equivalent)
-- =====================================================================================
WITH top_pay AS (       -- 10 most common payment methods per month; the rest -> 'other'
    SELECT split, payment_method_id FROM (
        SELECT split, payment_method_id,
               row_number() OVER (PARTITION BY split ORDER BY count(*) DESC) AS r
        FROM label_feat WHERE payment_method_id IS NOT NULL GROUP BY split, payment_method_id) WHERE r <= 10
),
top_city AS (           -- 10 most common cities per month
    SELECT split, city FROM (
        SELECT split, city, row_number() OVER (PARTITION BY split ORDER BY count(*) DESC) AS r
        FROM label_feat WHERE city IS NOT NULL GROUP BY split, city) WHERE r <= 10
),
seg AS (                -- every segment attribute as text, one column each
    SELECT f.split, f.msno, f.is_churn, f.price_inr_month,
        CASE f.is_auto_renew WHEN 1 THEN 'on' WHEN 0 THEN 'off' ELSE 'no history' END     AS auto_renew,
        CASE f.last_is_cancel WHEN 1 THEN 'yes' WHEN 0 THEN 'no' ELSE 'no history' END     AS last_tx_cancelled,
        CASE WHEN f.payment_method_id IS NULL THEN 'no history'
             WHEN tp.payment_method_id IS NOT NULL THEN 'method ' || f.payment_method_id
             ELSE 'other' END                                                            AS payment_method,
        CASE WHEN f.payment_plan_days IS NULL THEN 'no history'
             WHEN f.payment_plan_days = 0 THEN '0 (unknown)'
             WHEN f.payment_plan_days < 30 THEN '1-29 days'
             WHEN f.payment_plan_days <= 31 THEN '30-31 days'
             WHEN f.payment_plan_days < 180 THEN '32-179 days'
             ELSE '180+ days' END                                                        AS plan_length,
        CASE WHEN f.discounted IS NULL THEN 'no history'
             WHEN f.discounted THEN 'yes' ELSE 'no' END                                  AS discounted,
        CASE WHEN f.price_inr_month = 0 THEN 'Rs 0 (free / no paid plan)'
             WHEN f.price_inr_month < 100 THEN 'Rs 1-99'
             WHEN f.price_inr_month < 119 THEN 'Rs 100-118'
             WHEN f.price_inr_month < 120 THEN 'Rs 119 (standard)'
             ELSE 'Rs 120+' END                                                          AS price_paid,
        CASE WHEN f.tenure_months IS NULL THEN 'never paid'
             WHEN f.tenure_months < 3 THEN '0-2 months'
             WHEN f.tenure_months < 6 THEN '3-5 months'
             WHEN f.tenure_months < 12 THEN '6-11 months'
             WHEN f.tenure_months < 24 THEN '12-23 months'
             ELSE '24+ months' END                                                       AS tenure,
        coalesce('via ' || f.registered_via, 'not in members')                           AS registered_via,
        CASE WHEN f.city IS NULL THEN 'not in members'
             WHEN tc.city IS NOT NULL THEN 'city ' || f.city ELSE 'other' END            AS city,
        CASE WHEN f.bd_clean IS NULL THEN 'missing'
             WHEN f.bd_clean < 18 THEN '10-17' WHEN f.bd_clean < 25 THEN '18-24'
             WHEN f.bd_clean < 35 THEN '25-34' WHEN f.bd_clean < 45 THEN '35-44'
             ELSE '45+' END                                                              AS age,
        coalesce(f.gender, 'missing')                                                    AS gender
    FROM label_feat f
    LEFT JOIN top_pay  tp ON tp.split = f.split AND tp.payment_method_id = f.payment_method_id
    LEFT JOIN top_city tc ON tc.split = f.split AND tc.city = f.city
),
long AS (               -- one row per user per segment type
    UNPIVOT seg
    ON auto_renew, last_tx_cancelled, payment_method, plan_length, discounted, price_paid,
       tenure, registered_via, city, age, gender
    INTO NAME segment_type VALUE segment
),
overall AS (SELECT split, avg(is_churn) AS base_rate FROM label_feat GROUP BY 1)
SELECT
    l.split,
    l.segment_type,
    l.segment,
    count(*)                                        AS users,
    sum(l.is_churn)                                 AS churners,
    round(avg(l.is_churn), 4)                       AS churn_rate,
    round(avg(l.is_churn) / o.base_rate, 2)         AS lift,
    round(sum(l.is_churn * l.price_inr_month))      AS revenue_at_risk_inr
FROM long l JOIN overall o USING (split)
GROUP BY l.split, l.segment_type, l.segment, o.base_rate
ORDER BY l.split DESC, l.segment_type, churn_rate DESC;
