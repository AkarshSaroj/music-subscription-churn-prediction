-- =====================================================================================
-- 05c_churn_by_activity_change.sql  |  Churn by change in listening: last month before the
-- label month vs the average of the 3 months before that.
-- =====================================================================================
WITH change AS (
    SELECT split, is_churn, prev_secs, avg3_secs,
        CASE
            WHEN prev_secs = 0 AND avg3_secs = 0 THEN '1 no listening in 4 months'
            WHEN avg3_secs = 0                   THEN '2 new listener (none in prior 3 months)'
            WHEN prev_secs = 0                   THEN '3 stopped (none last month)'
            WHEN prev_secs < 0.5 * avg3_secs     THEN '4 down >50%'
            WHEN prev_secs < 0.9 * avg3_secs     THEN '5 down 10-50%'
            WHEN prev_secs <= 1.1 * avg3_secs    THEN '6 stable (within 10%)'
            WHEN prev_secs <= 1.5 * avg3_secs    THEN '7 up 10-50%'
            ELSE                                      '8 up >50%'
        END AS activity_change
    FROM label_feat
)
SELECT split, activity_change, count(*) AS users, round(avg(is_churn), 4) AS churn_rate
FROM change
GROUP BY ALL
ORDER BY split DESC, activity_change;
