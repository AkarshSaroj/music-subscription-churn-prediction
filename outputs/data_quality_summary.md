# Data quality summary: KKBox data for "Tarang Music"

Source: `notebooks/03_data_quality.ipynb` (full tables and charts), built on the Parquet files from
`scripts/01_build_duckdb.py` and `scripts/02_user_month_logs.py`. Issue counts are also in
`outputs/data_quality_issues.csv`.

## In plain English

- **The data is complete and joins well.** Almost every labelled user has a transaction history (99.7–99.8%),
  88% are in the members table, and 78% have listening logs in the month before their label month.
  No user appears twice in members or in either label file.
- **Churn is rare: 6.4% in Feb 2017 and 9.0% in Mar 2017.** The model will need class weighting or
  threshold tuning, and should be judged on precision/recall rather than accuracy.
- **Most users are on auto-renew (88% at their last payment).** Typical plan: 30 days for NT$149
  (about Rs 119).
- **The biggest risk is leakage, not dirty data.** For 95–97% of labelled users, the transaction
  table already shows what happened in the label month. In the Feb label month, users with **no**
  transaction on or after 1 Feb churned 100% of the time, against 3.2% for those with one. Any feature
  that looks past the start of the label month gives the answer away. Rule: every feature is cut at
  the label month start.
- **Listening activity alone barely separates churners.** Churners and stayers have nearly the same
  spread of active days in the month before the label month. Payment behaviour (auto-renew,
  cancellations, plan type, discounts) is likely to carry more signal.
- **Members' demographics are mostly missing.** Age is unusable for 67% of members (mostly 0) and
  gender is missing for 65%. Both are kept, with a "missing" flag.
- **Listening logs have a few corrupt values.** 61,493 rows have negative `total_secs` and 147,193
  rows have more than a day's worth, with extremes of ±9.2×10¹⁵ (an integer overflow in the source).
  These were clipped to 0–86,400 seconds. That is 0.05% of rows.

## Key numbers

| Metric | Value |
|---|---|
| Labelled users, Feb 2017 (train) | 992,931 |
| Labelled users, Mar 2017 (test) | 970,960 |
| Churn rate, Feb 2017 | 6.39% (63,471 churners) |
| Churn rate, Mar 2017 | 8.99% (87,330 churners) |
| Users in both label months | 881,701 (94.8% keep the same label) |
| Auto-renew share, all transactions | 84.8% |
| Auto-renew share, last payment before label month | 88.7% (Feb), 88.2% (Mar) |
| Typical 30-day plan price (mode and median) | NT$149 = Rs 119 |
| 30/31-day plans, share of transactions | 91.1% |
| Cancellation rate (is_cancel), all transactions | 3.9% |
| Labelled users with logs in the previous month | 78.2% (Feb), 77.8% (Mar) |
| Listening logs | 410.5M rows, Jan 2015 – Mar 2017, 5.34M users |

## Issues and how each is handled

| Area | Issue | Count | Handling |
|---|---|---:|---|
| Leakage | Feb-labelled users with transactions on/after 1 Feb 2017 | 960,310 | Cut every feature at label month start (`transaction_date < label_month`) |
| Leakage | Mar-labelled users with transactions on/after 1 Mar 2017 | 926,306 | Same cut-off |
| Leakage | Feb-labelled users with logs on/after 1 Feb 2017 | 785,499 | Use logs only from months before the label month |
| Leakage | Mar-labelled users with logs on/after 1 Mar 2017 | 754,551 | Same |
| Members | Age (bd) is 0, negative or outside 10–80 (range −7,168 to 2,016) | 4,550,558 | `bd_clean` = NULL, plus an "age missing" flag |
| Members | Gender missing | 4,429,505 | Own category "unknown" |
| Labels | Labelled users with no row in members | 225,763 | Keep; member features NULL + flag |
| Members | Labelled users registered on/after their label month start | 2,032 | Keep; tenure clipped at 0 |
| Transactions | Exact duplicate rows | 3,339 | Removed in build (one copy kept) |
| Transactions | `plan_list_price` = 0 | 1,516,937 | Treat as missing list price; exclude from price stats |
| Transactions | Paid more than list price (only 202 of these have a list price above 0) | 859,683 | Use `actual_amount_paid` as the price |
| Transactions | `payment_plan_days` = 0 | 872,339 | Keep; flag "plan length unknown" |
| Transactions | Several transactions for one user on one day | 613,078 rows | Keep all; features aggregate per user |
| Transactions | Expiry date earlier than transaction date | 158,503 | Keep (mostly cancellations); never infer renewal from expiry alone |
| Transactions | Expiry before 2015 (e.g. 1970-01-01) or after 2020 | 12,688 | Set to NULL in features |
| User logs | `total_secs` negative | 61,493 rows | Clipped to 0 |
| User logs | `total_secs` above 86,400 in one row | 147,193 rows | Clipped to 86,400 |
| User logs | Same user-day in both v1 and v2 files | 0 | None needed (v2 would win) |
| User logs | Several rows for one user-day | 0 | None needed |
| User logs | `num_unq` larger than total songs | 0 | None needed |

## What this means for the next step

1. Build features as of the **first day of the label month**: Feb-labelled users use data up to
   31 Jan 2017, Mar-labelled users up to 28 Feb 2017.
2. Train on Feb 2017 and test on Mar 2017 (out of time). The churn rate rises from 6.4% to 9.0%, so
   check that the model stays calibrated.
3. Lead with payment features (auto-renew, cancellations, plan length, discount, days to expiry), then
   add listening trends (change in activity over the last 1–3 months), not just activity levels.

## Pipeline runtimes (MacBook Air, DuckDB 8 GB memory limit, 6 threads)

| Step | Time |
|---|---|
| `01_build_duckdb.py` (all CSVs → Parquet) | 264 s |
| `02_user_month_logs.py` (410.5M rows → 27.9M user-months, every row checked) | 308 s |
| `03_data_quality.ipynb` | under 1 min |
