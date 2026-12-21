"""Build one feature row per labelled user for a label month, using ONLY data from before it.

    .venv/bin/python scripts/06_build_features.py            # both months
    .venv/bin/python scripts/06_build_features.py 2017-03-01 # one month

Cutoff = first day of the label month (2017-02-01 for train.csv, 2017-03-01 for train_v2.csv).
Transactions: transaction_date < cutoff. Listening: months < cutoff (user_month_logs) and
daily logs with date < cutoff. Nothing dated in or after the label month is read.

Output: data/processed/features_YYYY_MM.parquet. Every feature is described in
docs/feature_dictionary.md.
"""

import sys
import time

from _common import PROCESSED, connect, load_config

# Payment-method groups are fixed from history before the FIRST cutoff, so both months use the
# same definition (method 41, method 38, the other 8 of the top 10, everything else = rare).
GROUP_CUTOFF = "2017-02-01"


def build(con, cutoff):
    t0 = time.time()
    inr = float(load_config()["currency"]["inr_per_ntd"])
    c = f"DATE '{cutoff}'"
    logs_from = con.execute(f"SELECT strftime({c} - INTERVAL 12 MONTH, '%Y-%m')").fetchone()[0]
    logs_to = con.execute(f"SELECT strftime({c} - INTERVAL 1 MONTH, '%Y-%m')").fetchone()[0]

    df = con.execute(f"""
    WITH lab AS (
        SELECT msno, is_churn FROM labels WHERE label_month = {c}
    ),
    top_pay AS (
        SELECT payment_method_id FROM transactions WHERE transaction_date < DATE '{GROUP_CUTOFF}'
        GROUP BY 1 ORDER BY count(*) DESC LIMIT 10
    ),
    tx AS (                                   -- history strictly before the cutoff
        SELECT t.*,
               CASE WHEN membership_expire_date BETWEEN DATE '2015-01-01' AND DATE '2020-01-01'
                    THEN membership_expire_date END AS expire_date,
               row_number() OVER (
                   PARTITION BY t.msno
                   ORDER BY transaction_date DESC,
                            plan_list_price::VARCHAR || payment_plan_days::VARCHAR || payment_method_id::VARCHAR ASC,
                            is_cancel DESC,
                            CASE WHEN is_cancel = 0 THEN membership_expire_date END DESC,
                            CASE WHEN is_cancel = 1 THEN membership_expire_date END ASC) AS rn_last
        FROM transactions t JOIN lab USING (msno)
        WHERE t.transaction_date < {c}
    ),
    paid_seq AS (                             -- paid plans in time order, for gaps and price changes
        SELECT msno, transaction_date, actual_amount_paid, expire_date,
               lag(actual_amount_paid) OVER w AS prev_paid,
               max(expire_date) OVER (PARTITION BY msno ORDER BY transaction_date
                                      ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prev_max_expire
        FROM tx WHERE is_cancel = 0
        WINDOW w AS (PARTITION BY msno ORDER BY transaction_date)
    ),
    tx_agg AS (
        SELECT msno,
            count(*)                                                                   AS tx_count_total,
            count(*) FILTER (WHERE transaction_date >= {c} - INTERVAL 6 MONTH)         AS tx_count_6m,
            count(*) FILTER (WHERE transaction_date >= {c} - INTERVAL 12 MONTH)        AS tx_count_12m,
            count(*) FILTER (WHERE is_cancel = 1)                                      AS cancel_count_total,
            count(*) FILTER (WHERE is_cancel = 1 AND transaction_date >= {c} - INTERVAL 6 MONTH)  AS cancel_count_6m,
            count(*) FILTER (WHERE is_cancel = 1 AND transaction_date >= {c} - INTERVAL 12 MONTH) AS cancel_count_12m,
            date_diff('day', min(transaction_date) FILTER (WHERE is_cancel = 0 AND actual_amount_paid > 0), {c})
                                                                                       AS tenure_days,
            count(DISTINCT payment_plan_days)                                          AS distinct_plan_lengths,
            avg(is_auto_renew)                                                         AS auto_renew_share,
            avg(actual_amount_paid) FILTER (WHERE is_cancel = 0 AND actual_amount_paid > 0) * {inr}
                                                                                       AS avg_paid_inr,
            date_diff('day', max(transaction_date), {c})                               AS days_since_last_tx,
            date_diff('day', {c}, max(expire_date))                                    AS days_to_max_expiry,
            count(DISTINCT payment_method_id)                                          AS distinct_payment_methods
        FROM tx GROUP BY msno
    ),
    seq_agg AS (
        SELECT msno,
            count(*) FILTER (WHERE prev_paid IS NOT NULL AND actual_amount_paid <> prev_paid) AS price_changes,
            count(*) FILTER (WHERE date_diff('day', prev_max_expire, transaction_date) > 30)  AS renewals_after_gap
        FROM paid_seq GROUP BY msno
    ),
    last_tx AS (
        SELECT msno,
            is_auto_renew                                    AS last_auto_renew,
            is_cancel                                        AS last_is_cancel,
            payment_plan_days                                AS last_plan_days,
            actual_amount_paid * {inr}                       AS last_paid_inr,
            plan_list_price * {inr}                          AS last_list_price_inr,
            (actual_amount_paid < plan_list_price AND plan_list_price > 0)::INT AS last_discount,
            CASE WHEN plan_list_price > 0 THEN greatest(plan_list_price - actual_amount_paid, 0) * {inr} ELSE 0 END
                                                             AS last_discount_inr,
            payment_method_id                                AS last_payment_method,
            CASE WHEN payment_method_id = 41 THEN 'method 41'
                 WHEN payment_method_id = 38 THEN 'method 38'
                 WHEN payment_method_id IN (SELECT payment_method_id FROM top_pay) THEN 'other common'
                 ELSE 'rare' END                             AS payment_group,
            date_diff('day', {c}, expire_date)               AS days_to_last_expiry
        FROM tx WHERE rn_last = 1
    ),
    last_paid AS (                                           -- monthly price of the latest paid plan
        SELECT msno,
            arg_max(CASE WHEN payment_plan_days >= 30 THEN actual_amount_paid * 30.0 / payment_plan_days
                         ELSE actual_amount_paid END, transaction_date) * {inr} AS price_inr_month
        FROM tx WHERE is_cancel = 0 AND actual_amount_paid > 0 GROUP BY msno
    ),
    um AS (                                                  -- complete months before the cutoff
        SELECT u.*, date_diff('month', u.month, {c}) AS months_back
        FROM user_month_logs u JOIN lab USING (msno)
        WHERE u.month < {c} AND u.month >= {c} - INTERVAL 6 MONTH
    ),
    log_agg AS (
        SELECT msno,
            sum(active_days) FILTER (WHERE months_back = 1)  AS active_days_1m,
            sum(active_days) FILTER (WHERE months_back <= 3) AS active_days_3m,
            sum(active_days)                                 AS active_days_6m,
            sum(total_songs) FILTER (WHERE months_back = 1)  AS songs_1m,
            sum(total_songs) FILTER (WHERE months_back <= 3) AS songs_3m,
            sum(total_songs)                                 AS songs_6m,
            sum(total_secs) FILTER (WHERE months_back = 1) / 3600  AS hours_1m,
            sum(total_secs) FILTER (WHERE months_back <= 3) / 3600 AS hours_3m,
            sum(total_secs) / 3600                           AS hours_6m,
            sum(num_unq) FILTER (WHERE months_back = 1)      AS unique_songs_1m,
            sum(num_unq) FILTER (WHERE months_back <= 3)     AS unique_songs_3m,
            sum(num_unq)                                     AS unique_songs_6m,
            sum(num_100) FILTER (WHERE months_back = 1) / nullif(sum(total_songs) FILTER (WHERE months_back = 1), 0)   AS completion_1m,
            sum(num_100) FILTER (WHERE months_back <= 3) / nullif(sum(total_songs) FILTER (WHERE months_back <= 3), 0) AS completion_3m,
            sum(num_100) / nullif(sum(total_songs), 0)       AS completion_6m,
            sum(num_25) FILTER (WHERE months_back = 1) / nullif(sum(total_songs) FILTER (WHERE months_back = 1), 0)    AS skip_share_1m,
            sum(num_25) FILTER (WHERE months_back <= 3) / nullif(sum(total_songs) FILTER (WHERE months_back <= 3), 0)  AS skip_share_3m,
            sum(num_25) / nullif(sum(total_songs), 0)        AS skip_share_6m,
            coalesce(sum(total_secs) FILTER (WHERE months_back BETWEEN 2 AND 4), 0) / 3 / 3600 AS hours_prior3_avg,
            coalesce(sum(active_days) FILTER (WHERE months_back BETWEEN 2 AND 4), 0) / 3      AS active_days_prior3_avg,
            count(*)                                         AS active_months_6m
        FROM um GROUP BY msno
    ),
    last_active AS (                                         -- daily logs, last 12 months before cutoff
        SELECT msno, date_diff('day', max(date), {c}) AS days_since_last_active
        FROM read_parquet('{(PROCESSED / "user_logs").as_posix()}/*/*.parquet', hive_partitioning = true)
        WHERE month BETWEEN '{logs_from}' AND '{logs_to}' AND date < {c}
          AND msno IN (SELECT msno FROM lab)
        GROUP BY msno
    )
    SELECT
        l.msno, l.is_churn, {c} AS cutoff,
        -- transactions
        lt.last_auto_renew, lt.last_is_cancel, lt.last_plan_days, lt.last_paid_inr, lt.last_list_price_inr,
        lt.last_discount, lt.last_discount_inr, lt.last_payment_method, lt.payment_group,
        lt.days_to_last_expiry, ta.days_to_max_expiry,
        ta.tx_count_total, ta.tx_count_6m, ta.tx_count_12m,
        ta.cancel_count_total, ta.cancel_count_6m, ta.cancel_count_12m,
        ta.tenure_days, ta.distinct_plan_lengths, ta.distinct_payment_methods,
        coalesce(sa.price_changes, 0) AS price_changes, coalesce(sa.renewals_after_gap, 0) AS renewals_after_gap,
        ta.auto_renew_share, ta.avg_paid_inr, ta.days_since_last_tx,
        coalesce(lp.price_inr_month, 0) AS price_inr_month,
        (ta.msno IS NULL)::INT AS no_tx_history,
        -- listening
        coalesce(la.active_days_1m, 0) AS active_days_1m, coalesce(la.active_days_3m, 0) AS active_days_3m,
        coalesce(la.active_days_6m, 0) AS active_days_6m,
        coalesce(la.songs_1m, 0) AS songs_1m, coalesce(la.songs_3m, 0) AS songs_3m, coalesce(la.songs_6m, 0) AS songs_6m,
        coalesce(la.hours_1m, 0) AS hours_1m, coalesce(la.hours_3m, 0) AS hours_3m, coalesce(la.hours_6m, 0) AS hours_6m,
        coalesce(la.unique_songs_1m, 0) AS unique_songs_1m, coalesce(la.unique_songs_3m, 0) AS unique_songs_3m,
        coalesce(la.unique_songs_6m, 0) AS unique_songs_6m,
        la.completion_1m, la.completion_3m, la.completion_6m,
        la.skip_share_1m, la.skip_share_3m, la.skip_share_6m,
        coalesce(la.hours_1m, 0) / nullif(la.hours_prior3_avg, 0)             AS hours_trend,
        coalesce(la.active_days_1m, 0) - coalesce(la.active_days_prior3_avg, 0) AS active_days_trend,
        coalesce(la.active_months_6m, 0) AS active_months_6m,
        least(coalesce(ld.days_since_last_active, 999), 999) AS days_since_last_active,
        (la.msno IS NULL)::INT AS no_logs_6m,
        -- members
        m.city, m.registered_via, m.bd_clean AS age, coalesce(m.gender, 'missing') AS gender,
        CASE WHEN m.registration_date < {c} THEN date_diff('day', m.registration_date, {c}) END AS days_since_registration,
        (m.msno IS NULL)::INT AS missing_member
    FROM lab l
    LEFT JOIN last_tx   lt ON lt.msno = l.msno
    LEFT JOIN tx_agg    ta ON ta.msno = l.msno
    LEFT JOIN seq_agg   sa ON sa.msno = l.msno
    LEFT JOIN last_paid lp ON lp.msno = l.msno
    LEFT JOIN log_agg   la ON la.msno = l.msno
    LEFT JOIN last_active ld ON ld.msno = l.msno
    LEFT JOIN members   m  ON m.msno = l.msno
    """).df()

    out = PROCESSED / f"features_{cutoff[:4]}_{cutoff[5:7]}.parquet"
    df.to_parquet(out, index=False)
    print(f"{cutoff}: {len(df):,} users x {df.shape[1] - 3} features, churn {df.is_churn.mean():.2%} "
          f"-> {out.name} ({time.time() - t0:.0f}s)", flush=True)
    return df


def main(cutoffs):
    con = connect(read_only=True)
    con.execute("SET enable_progress_bar=false")
    for c in cutoffs or ["2017-02-01", "2017-03-01"]:
        build(con, c)


if __name__ == "__main__":
    main(sys.argv[1:])
