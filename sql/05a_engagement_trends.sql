-- =====================================================================================
-- 05a_engagement_trends.sql  |  Monthly listening per active user, Jan 2015 - Mar 2017.
--
-- active user     : any listening log in the month
-- completion_rate : songs played to 100% / all songs started (pooled over users)
-- skip_share      : songs stopped before 25% / all songs started (pooled over users)
-- =====================================================================================
SELECT
    month,
    count(*)                                         AS active_users,
    round(avg(active_days), 2)                       AS avg_active_days,
    round(avg(total_songs), 1)                       AS avg_songs,
    round(avg(total_secs) / 3600, 2)                 AS avg_hours,
    round(sum(num_100) / sum(total_songs), 4)        AS completion_rate,
    round(sum(num_25) / sum(total_songs), 4)         AS skip_share
FROM user_month_logs
GROUP BY month
ORDER BY month;
