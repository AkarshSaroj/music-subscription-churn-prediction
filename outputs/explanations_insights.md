# Explaining churn risk: recalibration, SHAP, reason codes and personas (step 7)

Notebook: `notebooks/07_explanations.ipynb`. Charts: `outputs/figures/07_*.png`.
Reason-code mapping: `scripts/reason_codes.py`, documented in `docs/reason_codes.md`.
Per-user output: `data/processed/user_explanations_2017_03.parquet` (git-ignored).

## 1. Recalibration fixes the "probabilities too low" problem

The step 6 model learned February's churn rate (6.4%), but March churned at 9.0%. A **prior shift**
scales every user's odds by the same factor:

odds_new = odds × [9.0% / 91.0%] ÷ [6.4% / 93.6%]

The ranking stays identical; only the level of the probabilities moves.

| | Largest gap in any decile | PRD target (≤ 2 pts) |
|---|---|---|
| Before (February-calibrated) | 8.7 pts (top decile: 45.8% predicted vs 54.4% actual) | ❌ Fail |
| After prior shift to 9.0% | **1.6 pts** (top decile: 53.0% vs 54.4%) | ✅ Pass |

**Caveat:** the demo uses March's *actual* churn rate, which is a best case. In production, the target
rate comes from a forecast (last month's rate or the step 4 monthly churn trend). With a guess of
7.5% the average prediction would be 7.2% against 9.0% actual, so the gap shrinks but does not close.
This is a monitoring task: recalibrate every month.

## 2. What drives risk (SHAP on a random 100,000 users)

SHAP values were computed with LightGBM's built-in TreeSHAP for the top 30% of users by risk
(291,288) and a random 100,000 (361,364 users in total, 3 minutes). Mean |SHAP|, i.e. the average
push away from the baseline in log-odds:

| # | Feature | Mean \|SHAP\| | Read-out |
|---|---|---|---|
| 1 | Auto-renew on last payment | 0.43 | Off → +1 to +2.7 log-odds; on → −0.3 |
| 2 | Payment method | 0.31 | Methods 38, 29, 30, 36 and 40 raise risk; 41 and 34 lower it |
| 3 | Days since last listened | 0.15 | Silent for more than ~2 weeks → about +0.2; listened yesterday → down to −1.2 |
| 4 | Days since first payment | 0.13 | **Sharp spike at 330–400 days**, the one-year anniversary (matches the month-13 hazard spike in step 5) |
| 5 | List price | 0.12 | Rs 99–119 plans are slightly risky; Rs 0 and discounted list prices lower risk |
| 6 | Last action was a cancellation | 0.10 | Rare, but +3 to +4 log-odds when present |

## 3. Reason codes

Each user gets their 3 largest *positive* SHAP contributions, at most one per reason family, written
as plain sentences with their own values. Example: "Auto-renew is OFF, so the plan ends unless they
pay again by hand · Pays with method 36, which has high churn · Last listened 13 days ago".

Main reason among the top 30% of users by risk:

| Reason family | Share |
|---|---|
| Auto-renew off | 40.1% |
| Payment method | 25.2% |
| New subscriber / tenure (the one-year mark) | 13.6% |
| Listening dropped | 10.3% |
| Price | 4.4% |
| Recently cancelled | 4.0% |
| Other | 2.4% |

## 4. Risk personas (top 30% = 291,288 users, holding 80.9% of March churners)

The users' SHAP values, summed into 9 reason families, were clustered with K-means.
Silhouette scores: k=4 0.476, **k=5 0.488**, k=6 0.369, so k=5 was chosen. Names come from each
cluster's profile.

| Persona | Users | Avg. probability | Actual churn | Churners (share of all) | Revenue at risk / month* | Expected loss / month** | Main reason |
|---|---|---|---|---|---|---|---|
| Manual renewers (auto-renew off) | 111,950 | 38.1% | 39.3% | 44,027 (50.4%) | Rs 49.5 lakh | Rs 49.8 lakh | Auto-renew off |
| Auto-renewers on risky payment/price | 125,117 | 7.5% | 8.5% | 10,608 (12.1%) | Rs 12.5 lakh | Rs 11.0 lakh | Payment method |
| Recent cancellers | 11,388 | 73.2% | 72.0% | 8,198 (9.4%) | Rs 8.5 lakh | Rs 8.7 lakh | Recently cancelled |
| Manual renewers, irregular expiry dates | 4,846 | 95.5% | 95.3% | 4,620 (5.3%) | Rs 5.2 lakh | Rs 5.2 lakh | Auto-renew off |
| 1-year-mark auto-renewers, barely listening | 37,987 | 9.2% | 8.4% | 3,173 (3.6%) | Rs 2.6 lakh | Rs 2.8 lakh | Tenure (one-year mark) |

\* Monthly plan price of users who actually churned. \*\* Σ probability × monthly price.

- **Manual renewers** are the prize: half of all March churners and half the money. The lever is
  getting them to turn auto-renew on.
- **Auto-renewers on risky payment methods** churn rarely, but there are many of them. Their risk
  looks like failed or blocked payments, which a cheap reminder to update payment details can fix.
- **Recent cancellers** and **irregular-expiry manual renewers** are almost certain to leave. Only a
  strong win-back offer has a chance, and only for the most valuable of them.
- **1-year-mark auto-renewers** sit right at the annual anniversary and listen on about 1 day a
  month. They need an engagement nudge, not a discount.

## Caveats

- SHAP explains the **model**, not the customer's real motive. "Payment method 38" is an anonymised
  pattern, not a known cause.
- Personas are built from model explanations, so they inherit the model's blind spots (no app
  events or payment-failure data).
- K-means on SHAP gives clean groups here (silhouette 0.49), but the names are a judgement made from
  the profile tables in the notebook.
