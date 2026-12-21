"""Run the product analytics SQL files in sql/ in order and save each result as CSV.

Each file runs in one shared DuckDB session, so TEMP tables made by 00_setup.sql (and 02)
are available to later files. If a file ends with a SELECT, its result is saved to
outputs/sql_results/<file name>.csv. Rs conversion uses inr_per_ntd from config/assumptions.yaml.

    .venv/bin/python scripts/04_run_sql.py            # all files
    .venv/bin/python scripts/04_run_sql.py 04 07      # 00_setup plus files starting with 04 / 07
"""

import sys
import time

import duckdb

from _common import ROOT, connect, load_config

SQL_DIR = ROOT / "sql"
OUT = ROOT / "outputs" / "sql_results"


def last_statement_is_select(sql):
    return duckdb.extract_statements(sql)[-1].type == duckdb.StatementType.SELECT


def main(prefixes):
    OUT.mkdir(parents=True, exist_ok=True)
    con = connect(read_only=True)
    con.execute("SET enable_progress_bar=false")
    con.execute(f"SET VARIABLE inr_per_ntd = {float(load_config()['currency']['inr_per_ntd'])}")
    con.execute(f"SET VARIABLE results_dir = '{OUT.as_posix()}'")

    files = sorted(SQL_DIR.glob("*.sql"))
    if prefixes:
        files = [f for f in files if f.name.startswith("00") or f.name.startswith(tuple(prefixes))]
    t_all = time.time()
    for f in files:
        t = time.time()
        sql = f.read_text()
        result = con.execute(sql)
        if last_statement_is_select(sql):
            df = result.df()
            df.to_csv(OUT / f"{f.stem}.csv", index=False)
            print(f"{f.name:<38}{len(df):>7,} rows  {time.time() - t:6.1f}s", flush=True)
        else:
            print(f"{f.name:<38}{'setup':>12}  {time.time() - t:6.1f}s", flush=True)
    print(f"Total {time.time() - t_all:,.1f}s")


if __name__ == "__main__":
    main(sys.argv[1:])
