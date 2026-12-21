-- =====================================================================================
-- 05b_churn_by_engagement_decile.sql  |  Churn by listening hours in the month before the
-- label month (Jan 2017 for Feb labels, Feb 2017 for Mar labels).
--
-- Decile 1 = least listening, 10 = most, among users with any listening; users with no
-- logs that month form their own group.
-- =====================================================================================
WITH ranked AS (
    SELECT split, msno, is_churn, prev_secs, prev_days,
           CASE WHEN prev_secs > 0
                THEN ntile(10) OVER (PARTITION BY split, prev_secs > 0 ORDER BY prev_secs) END AS decile
    FROM label_feat
)
SELECT
    split,
    coalesce('decile ' || lpad(decile::VARCHAR, 2, '0'), 'no listening') AS engagement_group,
    count(*)                               AS users,
    round(avg(prev_secs) / 3600, 1)        AS avg_hours,
    round(avg(prev_days), 1)               AS avg_active_days,
    round(avg(is_churn), 4)                AS churn_rate
FROM ranked
GROUP BY split, engagement_group
ORDER BY split DESC, engagement_group;
