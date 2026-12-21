# Product analytics insights: "Tarang Music"

*(Fictional app, real KKBox data.)* SQL in `sql/`, results in `outputs/sql_results/`, charts in
`notebooks/04_product_analytics.ipynb` and `outputs/figures/04_*.png`. Money is in Rs (NT$ × 0.8) and is
based on the amount actually paid. Segment churn uses the Kaggle label months (Feb 2017 and Mar 2017),
and every segment is defined only from data dated before the label month started.

## Headline insights for the retention PM

1. **The business is growing, but each paying user is worth less.** Paying subscribers rose 22%, from
   1.00M (Jan 2016) to 1.22M (Feb 2017). Monthly revenue grew from Rs 10.6 crore to Rs 12.2 crore.
   Over the same period, revenue per paying user (ARPPU) fell from Rs 148 (Jan 2015) to Rs 124
   (−16%).
   *So what:* growth is coming from more users at lower prices. Retention offers should protect
   full-price subscribers rather than deepen discounts across the board.

2. **Auto-renew is the single biggest lever.** 12% of March-expiring users had auto-renew off. They
   churned at 41%, against 4.5% for users with auto-renew on (9× higher), and they account for
   **57% of March revenue at risk** (Rs 54.7 lakh of Rs 95.8 lakh).
   *So what:* moving manual payers to auto-renew (for example, a small incentive at checkout) is the
   cheapest retention win available.

3. **A cancellation is a near-certain exit signal.** The 12,913 users whose last action before March was
   a cancellation churned at 64% (7.1× the average).
   *So what:* trigger a save flow at the moment of cancellation. Waiting for expiry is too late.

4. **Long plans end in a cliff.** Users on plans longer than a month (32+ days, mostly 180+ day plans)
   churned at 83% when the plan expired. That's 23,656 users and Rs 19.7 lakh/month at risk.
   *So what:* send renewal reminders and a "switch to monthly auto-renew" offer 2–4 weeks before a long
   plan ends.

5. **Two payment methods carry outsized risk.** Payment method 38 and the long tail of rare methods
   ("other") cover 97,199 users who churned at 37–41%. They account for Rs 40.8 lakh/month at risk.
   Method 41 (56% of users) churns at only 3.9%.
   *So what:* these are likely manual or prepaid channels. Nudge these users to switch to the low-churn
   method.

6. **New subscribers are fragile.** Users in their first 2 months of paying churn at 14% (1.6× the
   average). Users who started listening only in the last month churn at 17.8% (2×). In the cohort
   triangle, the first real renewal (month 2) loses 12–16% of each cohort.
   *So what:* the first 60 days need an onboarding journey (playlists, reminders before the first
   renewal).

7. **How much someone listens barely predicts churn.** Across listening-hours deciles in the month
   before expiry, March churn stays between 8.4% and 9.7%. Paying users who didn't listen at all churn
   *less* (7.4%), most likely forgotten auto-renewals.
   *So what:* target on payment signals (auto-renew, cancellations, plan type), not on listening volume.
   Silent payers are a refund and reputation risk to watch, not a churn-prevention target.

8. **Young users churn most.** Users aged 10–17 churn at 28% and 18–24 at 18%, against 9% for 45+.
   Registration channels 4 and 3 churn at 23% and 17%, against 4.5% for channel 7.
   *So what:* student and youth pricing (and the channels these users sign up through) deserve their
   own offer test.

9. **Newer cohorts retain better.** 12-month retention rose from 61% (Apr–Jun 2015 cohorts) to 73–75%
   (Jul 2015 – Jun 2016 cohorts). Cohorts from Jul–Dec 2016 hold 88% at month 2 and 80% at month 6.
   *So what:* the product is getting stickier; the remaining churn is concentrated in specific
   segments rather than spread evenly.

10. **North Star: 709k Monthly Active Paid Listeners (Feb 2017), 58% of payers.** That's up 18% from
    Jan 2016, slower than the growth in payers (+22%). 20% of payers didn't listen at all in Feb 2017.
    *So what:* MAPL tracks value actually delivered, so it should be the team's headline metric
    alongside paying subscribers. The gap between payers and MAPL is the engagement opportunity.

11. **March 2017 revenue at risk: Rs 95.8 lakh/month (Rs 11.5 crore a year).** Churn rose from 6.4% in
    Feb to 9.0% in Mar. But which segments churn more is very stable across the two months (correlation
    of segment lift 0.96).
    *So what:* a churn model trained on February should carry over to March, and the CRM budget
    (Rs 5 lakh) is small next to the value at stake.

## Data caveats

- **Monthly churn rebuilt from transactions** (KKBox's own labeller logic) is about 3–4%, lower than the
  label files (6.4% Feb, 9.0% Mar). Where both cover the same user, they agree 98.8% (Feb) and 97.0%
  (Mar) of the time. But the rebuild only finds 86% of labelled users: it needs a payment in the month
  before, so it mostly captures monthly auto-renewers. The 14% it misses churn at 18% (Feb) and 32%
  (Mar). The label files are the ground truth; the rebuilt series is for trends only.
- **Partial months:** Jan–Mar 2015 (data starts Jan 2015, so existing subscribers look like new payers,
  and those cohorts include existing users) and Mar 2017 (no 30 days of follow-up after March expiries).
- **Odd early months:** the rebuilt churn rate jumps to 19% in Apr 2015, and the Mar 2015 cohort dips at
  month 2 and then recovers. Both are probably a promotion ending or a gap in the data, not real
  behaviour.
- **Month-1 retention is about 99%** only because a 30-day plan bought mid-month runs into the next month.
  Read retention from month 2.
- **Paying subscribers** count plans from payment date to expiry. A later cancellation that shortens a
  plan is not subtracted, so the count is slightly high.
- **Payment method, city and registration channel are anonymous IDs** in the source data. Names like
  "method 38" can't be mapped to real channels.

## Metric definitions

| Metric | Definition |
|---|---|
| Paying subscribers | Users with a paid (amount > 0), non-cancelled plan running in the month (payment date to expiry) |
| New payers | Users whose first-ever paid payment is in the month |
| Renewals | Paid payments by users who had paid before |
| Revenue (Rs) | Sum of `actual_amount_paid` on paid, non-cancelled payments × 0.8 |
| ARPPU (Rs) | Revenue ÷ users who paid in the month |
| Churn (label files) | Plan expires in the label month and no new subscription within 30 days of expiry (Kaggle `train.csv` = Feb 2017, `train_v2.csv` = Mar 2017) |
| Churn (rebuilt monthly) | Same rule, rebuilt from transactions with the official labeller's logic; candidates = last payment in month m−1 expires in month m |
| Lift | Segment churn rate ÷ overall churn rate in the same label month |
| Revenue at risk (Rs/month) | Sum over churners of their monthly plan price (last paid plan, scaled to 30 days) |
| Cohort retention | Share of a first-payment cohort with a paid plan running N months later |
| Active listener | Any listening log in the month |
| MAPL (North Star) | Monthly Active Paid Listeners: paid plan running in the month and 10+ active listening days |
