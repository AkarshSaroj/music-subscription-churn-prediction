"""Build clean Parquet tables from the raw KKBox CSVs, plus data/kkbox.duckdb with views over them.

Outputs (data/processed):
  members.parquet       registration date parsed; bd kept raw, bd_clean NULL outside 10-80
  transactions.parquet  transactions + transactions_v2, source column, exact duplicates removed
  user_logs/            user_logs + user_logs_v2, date parsed, Parquet partitioned by month (ZSTD)
  labels.parquet        train (label_month 2017-02) + train_v2 (label_month 2017-03)

Safe to re-run: every output is rebuilt from scratch. The .duckdb file holds only views,
so the data is not stored twice.
If the raw user_logs.csv has been removed, the existing user_logs Parquet is kept.

    .venv/bin/python scripts/01_build_duckdb.py
"""

import shutil
import time

from _common import DB_PATH, PROCESSED, connect, raw_file, timed

ZSTD = "(FORMAT PARQUET, COMPRESSION ZSTD)"


LOG_COLS = ("{'msno':'VARCHAR','date':'INTEGER','num_25':'INTEGER','num_50':'INTEGER','num_75':'INTEGER',"
            "'num_985':'INTEGER','num_100':'INTEGER','num_unq':'INTEGER','total_secs':'DOUBLE'}")


def build_user_logs(con, logs_dir):
    """user_logs + user_logs_v2 -> Parquet partitioned by month. Needs the raw user_logs.csv."""
    shutil.rmtree(logs_dir, ignore_errors=True)
    con.execute(f"""
        COPY (
            SELECT msno,
                   try_strptime(date::VARCHAR, '%Y%m%d')::DATE AS date,
                   num_25, num_50, num_75, num_985, num_100, num_unq, total_secs,
                   source,
                   strftime(try_strptime(date::VARCHAR, '%Y%m%d'), '%Y-%m') AS month
            FROM (
                SELECT *, 'v1' AS source FROM read_csv('{raw_file("user_logs.csv")}', header=true, columns={LOG_COLS})
                UNION ALL
                SELECT *, 'v2' AS source FROM read_csv('{raw_file("user_logs_v2.csv")}', header=true, columns={LOG_COLS})
            )
        ) TO '{logs_dir}' (FORMAT PARQUET, COMPRESSION ZSTD, PARTITION_BY (month))
    """)


def main():
    t0 = time.time()
    PROCESSED.mkdir(parents=True, exist_ok=True)
    DB_PATH.unlink(missing_ok=True)
    con = connect()

    with timed("members"):
        con.execute(f"""
            COPY (
                SELECT msno,
                       city::INTEGER AS city,
                       bd::INTEGER AS bd,
                       CASE WHEN bd BETWEEN 10 AND 80 THEN bd::INTEGER END AS bd_clean,
                       NULLIF(gender, '') AS gender,
                       registered_via::INTEGER AS registered_via,
                       try_strptime(registration_init_time::VARCHAR, '%Y%m%d')::DATE AS registration_date
                FROM read_csv('{raw_file("members_v3.csv")}', header=true,
                              columns={{'msno':'VARCHAR','city':'INTEGER','bd':'INTEGER','gender':'VARCHAR',
                                        'registered_via':'INTEGER','registration_init_time':'INTEGER'}})
            ) TO '{PROCESSED / "members.parquet"}' {ZSTD}
        """)

    tx_cols = ("{'msno':'VARCHAR','payment_method_id':'INTEGER','payment_plan_days':'INTEGER',"
               "'plan_list_price':'INTEGER','actual_amount_paid':'INTEGER','is_auto_renew':'INTEGER',"
               "'transaction_date':'INTEGER','membership_expire_date':'INTEGER','is_cancel':'INTEGER'}")
    with timed("transactions (v1 + v2, exact duplicates removed)"):
        con.execute(f"""
            CREATE TEMP TABLE tx_raw AS
            SELECT *, 'v1' AS source FROM read_csv('{raw_file("transactions.csv")}', header=true, columns={tx_cols})
            UNION ALL
            SELECT *, 'v2' AS source FROM read_csv('{raw_file("transactions_v2.csv")}', header=true, columns={tx_cols})
        """)
        total = con.execute("SELECT count(*) FROM tx_raw").fetchone()[0]
        # An exact duplicate = same values in every column except source; keep one copy (v1 first).
        con.execute(f"""
            COPY (
                SELECT msno, payment_method_id, payment_plan_days, plan_list_price, actual_amount_paid,
                       is_auto_renew, is_cancel,
                       try_strptime(transaction_date::VARCHAR, '%Y%m%d')::DATE AS transaction_date,
                       try_strptime(membership_expire_date::VARCHAR, '%Y%m%d')::DATE AS membership_expire_date,
                       min(source) AS source,
                       count(*) AS n_copies
                FROM tx_raw
                GROUP BY ALL
            ) TO '{PROCESSED / "transactions.parquet"}' {ZSTD}
        """)
        kept = con.execute(f"SELECT count(*) FROM '{PROCESSED / 'transactions.parquet'}'").fetchone()[0]
        con.execute("DROP TABLE tx_raw")
        print(f"   {total:,} rows in, {total - kept:,} exact duplicates removed, {kept:,} kept")

    logs_dir = PROCESSED / "user_logs"
    try:
        raw_file("user_logs.csv")
        with timed("user_logs (v1 + v2 -> Parquet partitioned by month; the slow one)"):
            build_user_logs(con, logs_dir)
    except FileNotFoundError:
        if not any(logs_dir.glob("month=*/*.parquet")):
            raise
        print("-> user_logs: SKIPPED. Raw user_logs.csv is gone (moved to Trash to save 30 GB), "
              "so the existing Parquet in data/processed/user_logs is kept as is.")

    with timed("labels"):
        con.execute(f"""
            COPY (
                SELECT msno, is_churn::INTEGER AS is_churn, DATE '2017-02-01' AS label_month, 'train' AS split
                FROM read_csv('{raw_file("train.csv")}', header=true)
                UNION ALL
                SELECT msno, is_churn::INTEGER, DATE '2017-03-01', 'test'
                FROM read_csv('{raw_file("train_v2.csv")}', header=true)
            ) TO '{PROCESSED / "labels.parquet"}' {ZSTD}
        """)

    with timed("views in kkbox.duckdb"):
        con.execute(f"CREATE VIEW members AS SELECT * FROM '{PROCESSED / 'members.parquet'}'")
        con.execute(f"CREATE VIEW transactions AS SELECT * FROM '{PROCESSED / 'transactions.parquet'}'")
        con.execute(f"CREATE VIEW user_logs AS SELECT * FROM read_parquet('{logs_dir}/*/*.parquet', hive_partitioning=true)")
        con.execute(f"CREATE VIEW labels AS SELECT * FROM '{PROCESSED / 'labels.parquet'}'")
        if (PROCESSED / "user_month_logs.parquet").exists():   # made by 02_user_month_logs.py
            con.execute(f"CREATE VIEW user_month_logs AS SELECT * FROM '{PROCESSED / 'user_month_logs.parquet'}'")
        for t in ("members", "transactions", "user_logs", "labels"):
            n = con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            print(f"   {t:<14}{n:>14,} rows")

    con.close()
    print(f"Total time {time.time() - t0:,.1f}s")


if __name__ == "__main__":
    main()
