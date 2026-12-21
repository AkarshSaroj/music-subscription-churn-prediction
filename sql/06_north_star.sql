-- =====================================================================================
-- 06_north_star.sql  |  North Star metric: Monthly Active Paid Listeners (MAPL).
--
-- MAPL = users with a paid plan running in the month AND >= 10 active listening days.
-- Engagement ladder per month: payers -> any listening -> 10+ days -> 20+ days.
-- =====================================================================================
SELECT
    p.month,
    count(*)                                                 AS payers,
    count(u.msno)                                            AS payers_listening,
    count(*) FILTER (WHERE u.active_days >= 10)              AS mapl_10_days,
    count(*) FILTER (WHERE u.active_days >= 20)              AS payers_20_days,
    round(count(u.msno) / count(*), 4)                       AS share_listening,
    round(count(*) FILTER (WHERE u.active_days >= 10) / count(*), 4) AS mapl_share_of_payers,
    round(count(*) FILTER (WHERE u.active_days >= 20) / count(*), 4) AS share_20_days,
    p.month IN (DATE '2015-01-01', DATE '2017-03-01')        AS partial_month
FROM user_month_paid p
LEFT JOIN user_month_logs u ON u.msno = p.msno AND u.month = p.month
GROUP BY p.month
ORDER BY p.month;
