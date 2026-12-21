# Feature dictionary: churn model (step 6)

Built by `scripts/06_build_features.py`, one row per labelled user per label month.

**Cutoff** = first day of the label month: 2017-02-01 for training (`train.csv`) and 2017-03-01
for testing (`train_v2.csv`). Every feature uses only data dated **before** the cutoff:
- transactions with `transaction_date < cutoff`
- `user_month_logs` months before the cutoff
- daily `user_logs` rows with `date < cutoff`

Money is in Rs (NT$ × `inr_per_ntd` from `config/assumptions.yaml`) and uses `actual_amount_paid`.
"Last transaction" = the most recent transaction before the cutoff, ordered with KKBox's labeller
tie-break rules for same-day transactions.

## Transactions

| Feature | Definition | Window |
|---|---|---|
| `last_auto_renew` | Auto-renew flag on the last transaction (1/0) | last transaction |
| `last_is_cancel` | Last transaction was a cancellation (1/0) | last transaction |
| `last_plan_days` | Plan length in days on the last transaction | last transaction |
| `last_paid_inr` | Amount paid on the last transaction, Rs | last transaction |
| `last_list_price_inr` | List price on the last transaction, Rs (0 = not given) | last transaction |
| `last_discount` | Paid less than a non-zero list price (1/0) | last transaction |
| `last_discount_inr` | List price minus amount paid, Rs (0 if no list price) | last transaction |
| `last_payment_method` | Raw payment method ID (categorical) | last transaction |
| `payment_group` | Method 41 / method 38 / other of the top-10 methods / rare (top 10 fixed from history before 2017-02-01) | last transaction |
| `days_to_last_expiry` | Days from cutoff to the last transaction's expiry date (impossible dates → missing; negative = already expired) | last transaction |
| `days_to_max_expiry` | Days from cutoff to the latest valid expiry date on any transaction | all history |
| `tx_count_total` / `tx_count_6m` / `tx_count_12m` | Number of transactions | all / 6 / 12 months |
| `cancel_count_total` / `cancel_count_6m` / `cancel_count_12m` | Number of cancellations | all / 6 / 12 months |
| `tenure_days` | Days from the first paid transaction to the cutoff | all history |
| `distinct_plan_lengths` | Number of different plan lengths used | all history |
| `distinct_payment_methods` | Number of different payment methods used | all history |
| `price_changes` | Times the amount paid changed between consecutive non-cancel transactions | all history |
| `renewals_after_gap` | Non-cancel transactions made more than 30 days after the previous latest expiry (returning after a lapse) | all history |
| `auto_renew_share` | Share of transactions with auto-renew on | all history |
| `avg_paid_inr` | Average amount paid on paid, non-cancel transactions, Rs | all history |
| `days_since_last_tx` | Days from the last transaction to the cutoff | all history |
| `price_inr_month` | Latest paid plan's price scaled to 30 days, Rs (used for revenue at risk, not as a model input) | all history |
| `no_tx_history` | No transaction before the cutoff (1/0) | all history |

## Listening

Source: `user_month_logs` (complete calendar months before the cutoff). `1m` = the month just before
the label month; `3m` / `6m` = the last 3 / 6 months.

| Feature | Definition | Window |
|---|---|---|
| `active_days_1m` / `_3m` / `_6m` | Days with any listening | 1 / 3 / 6 months |
| `songs_1m` / `_3m` / `_6m` | Songs started | 1 / 3 / 6 months |
| `hours_1m` / `_3m` / `_6m` | Hours listened (per-day seconds clipped to 0–86,400) | 1 / 3 / 6 months |
| `unique_songs_1m` / `_3m` / `_6m` | Sum of daily unique songs | 1 / 3 / 6 months |
| `completion_1m` / `_3m` / `_6m` | Songs played to 100% ÷ songs started (missing if no songs) | 1 / 3 / 6 months |
| `skip_share_1m` / `_3m` / `_6m` | Songs stopped before 25% ÷ songs started | 1 / 3 / 6 months |
| `hours_trend` | Hours last month ÷ average monthly hours in the 3 months before it (missing if that average is 0) | months 1 vs 2–4 |
| `active_days_trend` | Active days last month minus the average of the 3 months before | months 1 vs 2–4 |
| `active_months_6m` | Months with any listening | 6 months |
| `days_since_last_active` | Days from the last listening day to the cutoff, from daily `user_logs` (999 = none in 12 months) | 12 months |
| `no_logs_6m` | No listening at all in the last 6 months (1/0) | 6 months |

## Member profile

Source: `members_v3`.

| Feature | Definition | Window |
|---|---|---|
| `city` | City ID (categorical) | static |
| `registered_via` | Registration channel ID (categorical) | static |
| `age` | Age (`bd_clean`; missing if outside 10–80) | static |
| `gender` | male / female / missing (categorical) | static |
| `days_since_registration` | Days from registration to the cutoff (missing if registered on or after the cutoff) | static |
| `missing_member` | User not in the members table (1/0) | static |

## Not features

`msno` (user ID), `is_churn` (label), `cutoff`, and `price_inr_month` (kept only to value revenue at
risk).
