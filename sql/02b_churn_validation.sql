-- =====================================================================================
-- 02b_churn_validation.sql  |  Does our transaction-based churn match Kaggle's label files?
--
-- Compares churn_users (from 02) with labels for Feb 2017 (train.csv) and Mar 2017 (train_v2.csv):
-- how many labelled users we also find as candidates, how often the labels agree, and the
-- churn rate in each population.
-- =====================================================================================
SELECT
    l.split,
    l.label_month,
    count(*)                                                   AS labelled_users,
    round(avg(l.is_churn), 4)                                  AS label_churn_rate,
    count(c.msno)                                              AS found_as_candidates,
    round(count(c.msno) / count(*), 4)                         AS share_found,
    round(avg((c.is_churn = l.is_churn)::INT) FILTER (WHERE c.msno IS NOT NULL), 4) AS agreement_where_found,
    round(avg(c.is_churn) FILTER (WHERE c.msno IS NOT NULL), 4) AS our_churn_rate_same_users,
    round(avg(l.is_churn) FILTER (WHERE c.msno IS NULL), 4)    AS label_churn_rate_not_found,
    (SELECT count(*) FROM churn_users u WHERE u.label_month = l.label_month)            AS our_candidates_total,
    (SELECT round(avg(is_churn), 4) FROM churn_users u WHERE u.label_month = l.label_month) AS our_churn_rate_all
FROM labels l
LEFT JOIN churn_users c ON c.msno = l.msno AND c.label_month = l.label_month
GROUP BY l.split, l.label_month
ORDER BY l.label_month;
