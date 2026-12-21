"""Check the KKBox churn data in data/raw.

Unzips the Kaggle download (kkbox-churn-prediction-challenge.zip) and any
.7z archives if the matching CSV is missing, then prints each CSV's size
and row count. Row counts use DuckDB, which streams the file (low RAM).

Run from the project folder:
    .venv/bin/python scripts/check_data.py
"""

import zipfile
from pathlib import Path

import duckdb
import py7zr

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"

EXPECTED = [
    "train.csv",
    "train_v2.csv",
    "members_v3.csv",
    "transactions.csv",
    "transactions_v2.csv",
    "user_logs.csv",
    "user_logs_v2.csv",
    "sample_submission_v2.csv",
]


def find_csv(name):
    """Return the path of a CSV anywhere under data/raw (archives may nest folders)."""
    hits = sorted(RAW.rglob(name))
    return hits[0] if hits else None


def unzip_kaggle_zips():
    for zp in RAW.glob("*.zip"):
        print(f"Unzipping {zp.name} ...")
        with zipfile.ZipFile(zp) as z:
            for member in z.namelist():
                if not (RAW / member).exists():
                    z.extract(member, RAW)


def extract_7z_archives():
    for arch in sorted(RAW.rglob("*.7z")):
        # e.g. user_logs.csv.7z -> user_logs.csv ; members_v3.7z -> members_v3.csv
        stem = arch.name[:-3]
        csv_name = stem if stem.endswith(".csv") else stem + ".csv"
        if find_csv(csv_name):
            continue
        print(f"Extracting {arch.relative_to(RAW)} (this can take a while for user_logs) ...")
        with py7zr.SevenZipFile(arch, mode="r") as z:
            z.extractall(path=arch.parent)


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    missing = [n for n in EXPECTED if not find_csv(n)]
    if missing:
        unzip_kaggle_zips()
        extract_7z_archives()

    con = duckdb.connect()
    print(f"\n{'file':<28}{'size (GB)':>12}{'rows':>16}")
    print("-" * 56)
    for name in EXPECTED:
        path = find_csv(name)
        if path is None:
            print(f"{name:<28}{'MISSING':>12}")
            continue
        gb = path.stat().st_size / 1e9
        rows = con.execute(
            "SELECT count(*) FROM read_csv(?, header=true, all_varchar=true)", [str(path)]
        ).fetchone()[0]
        print(f"{name:<28}{gb:>12.2f}{rows:>16,}")


if __name__ == "__main__":
    main()
