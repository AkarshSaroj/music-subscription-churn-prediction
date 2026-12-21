"""Aggregate daily user_logs to one row per user per month.

Cleaning, in this order:
  1. Each row's total_secs is clipped to [0, 86400] (the raw data has huge negative values).
  2. Rows are summed to one row per user-day. If both v1 and v2 have the same user-day,
     the v2 row is kept (v2 is Kaggle's refreshed extract), so nothing is double counted.
     Each month is checked: every input row and user-day must be accounted for.
  3. Each day's total_secs is clipped to [0, 86400] again (a day has 86,400 seconds).

Output: data/processed/user_month_logs.parquet with
  msno, month, active_days, num_25, num_50, num_75, num_985, num_100, total_songs,
  num_unq, total_secs, completion_rate, share_skips
and data/processed/user_month_logs_cleaning.csv with counts of what was clipped.

Months are processed one at a time so memory stays well under the 8 GB limit.

    .venv/bin/python scripts/02_user_month_logs.py
"""

import shutil
import time

from _common import PROCESSED, connect, timed


def main():
    t0 = time.time()
    logs = (PROCESSED / "user_logs").as_posix()
    parts = PROCESSED / "_user_month_parts"
    shutil.rmtree(parts, ignore_errors=True)
    parts.mkdir(parents=True)
    con = connect()

    months = [r[0] for r in con.execute(
        f"SELECT DISTINCT month FROM read_parquet('{logs}/*/*.parquet', hive_partitioning=true) ORDER BY 1"
    ).fetchall()]
    print(f"{len(months)} months: {months[0]} .. {months[-1]}")

    flags = []
    for m in months:
        src = f"read_parquet('{logs}/month={m}/*.parquet')"
        with timed(m):
            # Plain GROUP BYs (no window functions): per user-day-source, then per user-day,
            # where arg_max(..., source) picks the v2 row when both sources have that day.
            con.execute(f"""
                CREATE OR REPLACE TEMP TABLE day AS
                WITH per_source AS (
                    SELECT msno, date, source,
                           {{'num_25': sum(num_25), 'num_50': sum(num_50), 'num_75': sum(num_75),
                            'num_985': sum(num_985), 'num_100': sum(num_100), 'num_unq': sum(num_unq),
                            'secs_raw': sum(least(greatest(total_secs, 0), 86400)),
                            'n_rows': count(*),
                            'n_neg': count(*) FILTER (WHERE total_secs < 0),
                            'n_huge': count(*) FILTER (WHERE total_secs > 86400)}} AS v,
                           count(*) AS n_rows_src
                    FROM {src}
                    GROUP BY msno, date, source
                ),
                per_day AS (
                    SELECT msno, date, arg_max(v, source) AS v,
                           count(*) AS n_sources, sum(n_rows_src) AS n_rows_all
                    FROM per_source GROUP BY msno, date
                )
                SELECT msno, date, v.num_25, v.num_50, v.num_75, v.num_985, v.num_100, v.num_unq,
                       v.secs_raw, least(v.secs_raw, 86400) AS total_secs,
                       v.n_rows, v.n_neg, v.n_huge, n_sources, n_rows_all
                FROM per_day
            """)
            n_in, n_days_in = con.execute(
                f"SELECT count(*), count(DISTINCT (msno, date)) FROM {src}").fetchone()
            n_all, n_days = con.execute("SELECT sum(n_rows_all), count(*) FROM day").fetchone()
            if n_all != n_in or n_days != n_days_in:
                raise RuntimeError(f"{m}: row check failed ({n_in} rows/{n_days_in} days in, "
                                   f"{n_all} rows/{n_days} days aggregated)")
            flags.append(con.execute(f"""
                SELECT '{m}' AS month, {n_in} AS rows_in, sum(n_rows) AS rows_kept,
                       sum(n_rows_all - n_rows) AS rows_dropped_v1_overlap,
                       sum(n_neg) AS rows_neg_secs,
                       sum(n_huge) AS rows_over_86400_secs,
                       count(*) FILTER (WHERE secs_raw > 86400) AS days_clipped_to_86400,
                       count(*) FILTER (WHERE n_rows > 1) AS days_with_multiple_rows,
                       count(*) FILTER (WHERE n_sources > 1) AS days_in_both_v1_v2
                FROM day
            """).df())
            con.execute(f"""
                COPY (
                    SELECT msno, DATE '{m}-01' AS month,
                           count(*) AS active_days,
                           sum(num_25) AS num_25, sum(num_50) AS num_50, sum(num_75) AS num_75,
                           sum(num_985) AS num_985, sum(num_100) AS num_100,
                           sum(num_25 + num_50 + num_75 + num_985 + num_100) AS total_songs,
                           sum(num_unq) AS num_unq,
                           sum(total_secs) AS total_secs,
                           sum(num_100) / nullif(sum(num_25 + num_50 + num_75 + num_985 + num_100), 0) AS completion_rate,
                           sum(num_25) / nullif(sum(num_25 + num_50 + num_75 + num_985 + num_100), 0) AS share_skips
                    FROM day GROUP BY msno
                ) TO '{parts / (m + ".parquet")}' (FORMAT PARQUET, COMPRESSION ZSTD)
            """)

    with timed("combine months"):
        out = PROCESSED / "user_month_logs.parquet"
        con.execute(f"COPY (SELECT * FROM '{parts}/*.parquet') TO '{out}' (FORMAT PARQUET, COMPRESSION ZSTD)")
        con.execute(f"CREATE OR REPLACE VIEW user_month_logs AS SELECT * FROM '{out}'")
        shutil.rmtree(parts)

    import pandas as pd
    f = pd.concat(flags, ignore_index=True)
    f.to_csv(PROCESSED / "user_month_logs_cleaning.csv", index=False)
    totals = f.drop(columns="month").sum()
    print("Cleaning totals:")
    print(totals.to_string())
    n = con.execute("SELECT count(*), count(DISTINCT msno) FROM user_month_logs").fetchone()
    print(f"user_month_logs: {n[0]:,} user-months, {n[1]:,} users")
    con.close()
    print(f"Total time {time.time() - t0:,.1f}s")


if __name__ == "__main__":
    main()
