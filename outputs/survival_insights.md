# Survival analysis: how long "Tarang Music" subscribers stay

*(Fictional app, real KKBox data.)* Code: `scripts/05_build_spells.py` and
`notebooks/05_survival_analysis.ipynb`. Charts: `outputs/figures/05_*.png`. Tables:
`outputs/survival_*.csv`.

**Population:** 1,100,002 users whose first paid subscription started between Apr 2015 and Mar 2017,
with each user's first subscription spell followed until churn or 1 Mar 2017. 40% churned within
the window; 60% are censored (still subscribed, or their outcome isn't known yet).

## Headline numbers

| Metric | Value (95% CI) |
|---|---|
| Median tenure of a new subscriber | **15.0 months** |
| Still subscribed after 3 months | 76.7% (76.6–76.8%) |
| after 6 months | 68.7% (68.7–68.8%) |
| after 12 months | 57.6% (57.5–57.7%) |
| after 18 months | 47.2% (47.0–47.3%) |
| Cox model concordance | 0.735 |
| Value of one saved subscriber (new) | **Rs 2,007** (range Rs 1,185 – Rs 2,615) |

## Findings and what to do about them

1. **Risk peaks at the very first renewal.** 11.7% of new subscribers churn in their first 30 days
   (at the first renewal date). The monthly hazard stays at about 6% in months 1–2, then falls to
   2–3% a month from month 7.
   Two smaller spikes follow: month 6 (5.3%, when 180-day plans end) and month 13 (7.2%, when
   annual plans end).
   *So what:* the highest-value moment to intervene is the **week before the first renewal**. After
   that, run reminders ahead of 6- and 12-month plan expiries. Someone who survives 6 months is far
   less likely to leave.

2. **Auto-renew off is the strongest risk factor.** Users who started without auto-renew keep 44%
   after 12 months, against 68% for those with it on, and their median tenure is 7.3 months. Holding
   everything else equal, they churn **2.5× as fast** (hazard ratio 2.50, 95% CI 2.43–2.57).
   *So what:* getting auto-renew turned on at signup or at the first renewal is the top retention
   lever.

3. **Payment method matters almost as much.** Users paying with method 38 keep only 34% at 12 months
   (median tenure 5.1 months). Method 41 users keep 73%. Adjusted hazard ratios against method 41:
   rare methods 1.87, other common methods 1.69, method 38 1.39.
   *So what:* offer method-38 and rare-method payers an easy switch to the low-churn method,
   ideally paired with turning auto-renew on.

4. **Cheaper and longer plans last longer.** Starting at under Rs 100 a month (HR 0.24), or on a plan
   longer than 31 days (HR 0.45), cuts hazard sharply compared with the standard Rs 119 monthly plan.
   These are probably bundle or prepaid plans.
   *So what:* the standard Rs 119 monthly plan is the riskiest place to start. Test nudging new users
   towards a 3-month or annual plan at the first renewal.

5. **Young users look risky, but it's really their payment habits.** Unadjusted, users aged 10–17
   keep 38% at 12 months, against 61% for 45+. Once payment method, auto-renew and price are
   controlled for, age has almost no effect (10–17: HR 0.90).
   *So what:* target on payment behaviour, not age. A youth discount only helps if it also moves
   these users onto auto-renew.

6. **Early listening helps once payment habits are equal.** Looking at raw curves, users with no
   listening in their first month look better at 12 months (61% vs 54%). That's because many are
   passive auto-renewers. With payment held constant, no listening in the first month raises
   hazard by 25% (HR 1.25), and every extra 10 points of days active lowers it by 8% (HR 0.92).
   *So what:* onboarding that gets people listening in their first weeks (playlists, a "first 7
   days" journey) reduces churn. Track early activity, but don't use raw listening volume on its
   own to target users.

7. **Discounts at start look protective, but there's too little evidence.** Only 1,442 users started
   on a discount. They keep 79% at 12 months, against 58% for everyone else (HR 0.76, 95% CI
   0.64–0.90).
   *So what:* this is promising but not causal, and the sample is tiny. It needs a proper A/B test
   (step 8) before discount offers are scaled.

8. **A saved subscriber is worth about Rs 2,007 in revenue.** Users who get past the first renewal
   (month 2) stay on average **16.2 more months** within a 24-month horizon. Multiplied by the current
   ARPPU of Rs 124 (Feb 2017), that's about Rs 2,007, or Rs 602 in gross margin at 30%.
   Sensitivity: Rs 1,185 (12-month horizon) to Rs 2,615 (36-month horizon). This replaces the Rs 714
   placeholder in `config/assumptions.yaml`.
   *So what:* even the Rs 119 "free month" offer pays back if it saves more than about 1 in 17
   targeted users (Rs 119 ÷ Rs 2,007 ≈ 6%) on a revenue basis, or about 1 in 5 on a margin basis.

## Top hazard ratios (Cox model; reference levels in brackets)

| Factor | Hazard ratio (95% CI) |
|---|---|
| Auto-renew off at first payment (vs on) | 2.50 (2.43–2.57) |
| Rare payment method (vs method 41) | 1.87 (1.80–1.94) |
| Other common payment methods (vs method 41) | 1.69 (1.64–1.74) |
| Method 38 (vs method 41) | 1.39 (1.33–1.45) |
| Gender male (vs not given) | 1.26 (1.23–1.30) |
| No listening in first month | 1.25 (1.22–1.29) |
| *Protective:* price under Rs 100 a month (vs Rs 119) | 0.24 (0.24–0.25) |
| *Protective:* first plan 32+ days (vs 30–31) | 0.45 (0.44–0.47) |
| *Protective:* +10 points of days active in first month | 0.92 (0.92–0.92) |

## Methods note

- **Spells.** Each user's first spell starts at their first paid transaction. A plan counts as renewed
  if a new non-cancel transaction comes within 30 days of expiry. A cancellation pulls the expiry
  date earlier. This mirrors KKBox's labeller, so a free (Rs 0) renewal also counts as a renewal.
  Churn date = the expiry with no renewal.
- **Censoring.** Data ends 31 Mar 2017, so an expiry can only be judged up to 1 Mar 2017 (30 days of
  data after it). Spells still running then are censored at 1 Mar 2017. Maximum follow-up is
  23 months.
- **Left truncation.** Data starts Jan 2015, so anyone paying in Jan–Mar 2015 may be an existing
  subscriber. I kept only users whose first payment is on or after 1 Apr 2015 and who have no earlier
  payment. That drops 690,035 of 1,790,041 paying users (39%), so these results describe **new**
  subscribers.
- **Covariates** are fixed at the start: first transaction (auto-renew, discount, plan length, price,
  payment method), member profile, and listening in the calendar month of the first payment. That
  month can be partial and can include listening before the payment.
- **Cox model:** fitted on a random sample of 400,000 users (stratified by outcome, seed 42) with a
  small ridge penalty (1e-4).
- **Proportional hazards check:** Schoenfeld residual tests on a 50,000-user subsample. With this many
  users every covariate formally fails, so the test statistic is used to rank how badly. The largest
  violation is plan length 32+ days, which is expected: long-plan users can't churn until their plan
  expires. I re-fitted the model stratified on plan length. The other hazard ratios moved by a
  median of 0.9% (auto-renew 2.50 → 2.38), so the conclusions hold.
- **Saved-subscriber value:** RMST from month 2, using the Kaplan-Meier curve divided by survival at
  month 2. Beyond month 23 the curve is extended with the average monthly hazard of months 12–21
  (2.6%).
- **Caveat:** these are associations, not causes. Payment method, price and channel are anonymous IDs,
  and the effect of any offer needs an experiment.
