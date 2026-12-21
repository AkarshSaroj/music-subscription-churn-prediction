# Setup notes

## Environment
- Python 3.12, virtual environment in `.venv` (`python3.12 -m venv .venv`, then `pip install -r requirements.txt`)
- Jupyter kernel: `churn-venv`

## LightGBM on a Mac without Homebrew
LightGBM's macOS wheel expects `libomp.dylib` (OpenMP) in Homebrew's folder
(`/opt/homebrew/opt/libomp/lib`). This Mac has no Homebrew, so `import lightgbm` failed with
`Library not loaded: @rpath/libomp.dylib`.

Fix (no sudo needed): scikit-learn's wheel already bundles libomp at
`.venv/lib/python3.12/site-packages/sklearn/.dylibs/libomp.dylib`.
`scripts/fix_lightgbm_libomp.sh` rewrites LightGBM's reference to point at that file with
`install_name_tool -change`, then re-signs the library with `codesign --force --sign -`.
Pointing at sklearn's exact file (rather than copying it) means one OpenMP runtime is shared,
which avoids "multiple OpenMP runtimes" crashes.

Verified: LightGBM trains, and LightGBM + scikit-learn + SHAP (+ torch) work in one process.

Re-run the script whenever lightgbm is reinstalled:

    sh scripts/fix_lightgbm_libomp.sh

The standard alternative is installing Homebrew and running `brew install libomp`.

## Data
KKBox data comes from Kaggle (competition `kkbox-churn-prediction-challenge`; rules must be
accepted first). Put the downloaded zip in `data/raw/`, then run:

    .venv/bin/python scripts/check_data.py

## Raw user_logs.csv removed to save space
After the Parquet copy was verified (392,106,543 v1 rows + 18,396,362 v2 rows), the raw
`user_logs.csv` (30.5 GB) was moved to the macOS Trash (folder `kkbox-archives-2026-12-22`).
`scripts/01_build_duckdb.py` now skips the user_logs step when that CSV is missing and keeps the
existing Parquet in `data/processed/user_logs`. To rebuild user_logs from scratch, put the CSV back
(or re-download it from Kaggle).

## Product analytics SQL
    .venv/bin/python scripts/04_run_sql.py          # runs sql/00..07, saves outputs/sql_results/*.csv (~30 s)
