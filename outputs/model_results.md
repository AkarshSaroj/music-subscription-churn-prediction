# Churn model results: "Tarang Music"

*(Fictional app, real KKBox data.)* Code: `scripts/06_build_features.py` and
`notebooks/06_churn_model.ipynb`. Feature definitions: `docs/feature_dictionary.md`. Charts:
`outputs/figures/06_*.png`. Saved artefacts: `models/lgbm_churn.txt`,
`models/isotonic_calibrator.pkl` and `data/processed/predictions_2017_03.parquet`.

## Setup in one paragraph

The model is trained on the **February 2017** label month (992,931 users, 6.4% churn) and tested
once on **March 2017** (970,960 users, 9.0% churn). This is an out-of-time test: the model never
saw March while it was being built or tuned. Each month's features use only data from before the
1st of that month: payments, cancellations, plan and price history, listening in the last 1, 3 and
6 months, and member profile (55 features). LightGBM settings were picked with 20 random trials,
judged on a 20% hold-out slice of February.

## Model vs baselines (March 2017, out of time)

| Model | Log loss | ROC-AUC | PR-AUC | Brier | Top 5% capture | Top 10% capture | Top 20% capture | Lift @10% |
|---|---|---|---|---|---|---|---|---|
| Rule (a): auto-renew off | 0.249 | 0.740 | 0.272 | 0.069 | 23.1% | 46.2% | 59.7% | 4.6 |
| Rule (b): auto-renew off OR cancelled | 0.232 | 0.785 | 0.317 | 0.064 | 24.4% | 48.8% | 67.8% | 4.9 |
| Logistic regression | 0.216 | 0.830 | 0.557 | 0.057 | 40.0% | 58.7% | 71.2% | 5.9 |
| **LightGBM** | **0.202** | **0.870** | **0.600** | **0.054** | **40.8%** | **60.5%** | **74.2%** | **6.05** |
| LightGBM + isotonic | 0.203 | 0.870 | 0.593 | 0.054 | 40.8% | 60.5% | 74.2% | 6.05 |

*Capture = share of all March churners found in the top-scored X% of users.*

**In plain English:** if Tarang contacts the 10% of users the model ranks riskiest, it reaches
60.5% of everyone who will churn, 6 times better than picking users at random. The model's ranking
is also much sharper than the simple rules: among the top 5% it is right 73% of the time, where the
auto-renew rule's flagged group is right about 42% of the time.

**Honest note:** at the exact point the "auto-renew off OR cancelled" rule operates (flagging about
13% of users), the model catches only slightly more churners (the gain chart shows the rule sitting
just under the model's curve). The model's real advantage is (1) a ranking, so the budget can go to
the riskiest 5% first, (2) much higher precision at the top, and (3) a probability for every user,
which is needed for the expected-value targeting in step 7.

## PRD targets

| Target | Result | Pass? |
|---|---|---|
| Top-decile capture ≥ 50% | 60.5% | ✅ Pass |
| PR-AUC ≥ 20% better than rule (a) | 0.600 vs 0.272 (+121%) | ✅ Pass |
| Calibration within 2 points in every decile | Largest gap 8.7 points (top decile: predicted 45.8%, actual 54.4%) | ❌ Fail |

**Why calibration fails, and what to do.** Churn rose from 6.4% in February to 9.0% in March. A
model trained on February predicts February-level churn, so it under-predicts in every March decile.
The isotonic calibrator was fitted on February data and can't know about the shift either. As a
diagnostic only, shifting the predictions to March's true churn rate brings the largest gap down to
2.3 points. So the **ranking is right; the overall level is off**.
For step 7: use the scores to rank users and treat the probabilities as conservative (too low). In
production, re-calibrate each month on the latest labelled month, or adjust the intercept to the
expected churn rate (for example, from the rebuilt monthly churn trend).

## Targeting table (March 2017, calibrated scores)

Total in March: 87,330 churners and Rs 95.8 lakh/month of revenue at risk.

| Target the top… | Users | Churners caught | Precision | Share of churners | Revenue at risk captured (Rs/month) | Share of revenue at risk |
|---|---|---|---|---|---|---|
| 5% | 48,548 | 35,616 | 73.4% | 40.8% | Rs 37.9 lakh | 39.5% |
| 10% | 97,096 | 52,874 | 54.5% | 60.5% | Rs 57.5 lakh | 60.0% |
| 20% | 194,192 | 64,839 | 33.4% | 74.2% | Rs 71.5 lakh | 74.6% |
| 30% | 291,288 | 70,614 | 24.2% | 80.9% | Rs 78.2 lakh | 81.6% |

## What drives the predictions (top 10 features by gain)

| # | Feature | Share of gain | What it captures |
|---|---|---|---|
| 1 | `last_auto_renew` | 28.6% | Auto-renew on the last payment |
| 2 | `last_is_cancel` | 16.0% | Last action was a cancellation |
| 3 | `last_payment_method` | 9.6% | Payment method ID |
| 4 | `auto_renew_share` | 8.1% | Share of past payments on auto-renew |
| 5 | `days_to_last_expiry` | 4.3% | Days from the 1st of the month to the current plan's expiry |
| 6 | `days_to_max_expiry` | 3.7% | Days to the furthest expiry on record |
| 7 | `tx_count_6m` | 3.5% | Payments in the last 6 months |
| 8 | `days_since_last_active` | 3.0% | Days since the user last listened |
| 9 | `tenure_days` | 2.3% | Days since the first payment |
| 10 | `tx_count_12m` | 1.9% | Payments in the last 12 months |

Payment behaviour dominates. The first listening feature ranks 8th, which matches the step 4 and
step 5 finding that listening volume adds little once payment habits are known.

## Leakage checks (all passed)

- **Cut-off respected:** in both months, the smallest "days since last transaction" and "days since
  last listening" are 1. Nothing from the label month is used.
- **No suspiciously strong feature:** the best single feature (auto-renew share) has an AUC of 0.754
  on its own, well below the 0.97 warning level.
- **Stable scores:** the score distribution barely moves between February validation and March
  (PSI 0.006; the mean score is 0.064 in Feb and 0.065 in Mar).
- **Out-of-time gap is normal:** February hold-out ROC-AUC 0.904 drops to 0.870 on March, the
  expected cost of predicting a later month.

## Does it work for every segment? (March)

| Segment | Users | Churn rate | ROC-AUC | Share of segment's churners in the global top 10% |
|---|---|---|---|---|
| New (< 2 months tenure) | 61,290 | 16.9% | 0.911 | 89.0% |
| Established (2+ months) | 909,670 | 8.5% | 0.860 | 56.7% |
| Auto-renew on | 854,162 | 4.5% | 0.772 | 24.1% |
| Auto-renew off / no history | 116,798 | 41.7% | 0.782 | 89.5% |

The model separates churners well among new subscribers. Its weak spot is the **auto-renew-on**
majority: they churn rarely (4.5%), but because there are so many of them they hold 44% of all
March churners, and only 24% of those churners make the top 10%. Spotting the users who are about
to turn auto-renew off needs better signals (for example, app events or payment failures), which
this dataset doesn't have.

## Caveats

- **Base-rate shift:** churn rose from 6.4% to 9.0% between the two months, so probabilities are
  too low for March. Use them for ranking, or re-calibrate them each month.
- **One test month:** results rest on a single out-of-time month. A rolling back-test would need more
  label months than this dataset provides.
- **Anonymous IDs:** payment method, city and registration channel are anonymous, so features like
  "method 38" can't be explained in business terms.
- **Correlation, not cause:** high risk doesn't mean an offer will change the outcome. Measuring the
  effect of an offer needs the A/B test (step 8).
- **Runtime:** feature build 27 s (both months); the model notebook takes 2.5 minutes including 20
  tuning trials. The LightGBM model file is 2.8 MB.
