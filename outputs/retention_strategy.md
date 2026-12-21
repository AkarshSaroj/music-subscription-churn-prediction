# Retention strategy and A/B test design (step 9)

Notebook: `notebooks/09_retention_strategy.ipynb`. Charts: `outputs/figures/09_*.png`.
Tables: `outputs/retention_*.csv`, `outputs/ab_*.csv`.

**Population:** the 970,960 users whose plans expired in March 2017, scored with the step 7
recalibrated probabilities. **Budget:** Rs 5 lakh a month for CRM offers.

## 1. Persona → offer playbook

| Persona | Offer | Message idea |
|---|---|---|
| Manual renewers (auto-renew off) | **A: 30% off next month (Rs 36)** for switching auto-renew on | "Keep your music going: switch on auto-renew and get 30% off next month" |
| Manual renewers, irregular expiry dates | **B: one free month (Rs 119)**, win-back | "Your next month is on us" |
| Recent cancellers | **B: one free month**, plus a "why are you leaving?" survey | "Before you go: one month free, and tell us what to fix" |
| Auto-renewers on risky payment methods or prices | **C: nudge (Rs 0.50)** to check payment details | "Check your payment details so your music doesn't stop" |
| 1-year-mark auto-renewers, barely listening | **C: nudge** with a personalised playlist | "We made you a playlist from your favourites" |

**Assumptions (not measured, must be tested):**
- *Offer effect:* the share of would-be churners an offer saves. Base 15%, tested at 5% and 25%.
  A nudge is assumed to work at one third of that, and offer A at 80% of it.
- *Cost:* discounts cost money only when the user renews and redeems them, including users who would
  have renewed anyway. A nudge costs Rs 0.50 per message.
- *Value of a save:* Rs 2,007 of revenue, or Rs 602 of margin (step 5).

## 2. Expected-value targeting

Each user's **EV = p × effect × saved-sub value − expected offer cost**. Users with EV above zero are
picked best value-per-rupee first until the Rs 5 lakh budget runs out. Plans are **backtested on
March's actual outcomes**: saves can only come from users who really churned.

**Selected:** 159,096 users for Rs 5.0 lakh.

| Persona | Offer | Users targeted | Share of persona | Actual churn | Cost |
|---|---|---|---|---|---|
| Manual renewers (auto-renew off) | A | 16,698 | 15% | 73.5% | Rs 2.23 lakh |
| Recent cancellers | B | 6,160 | 54% | 96.3% | Rs 1.27 lakh |
| Manual renewers, irregular expiry dates | B | 4,258 | 88% | 98.1% | Rs 0.84 lakh |
| Auto-renewers on risky payment/price | C | 96,594 | 77% | 9.5% | Rs 0.48 lakh |
| 1-year-mark auto-renewers, barely listening | C | 35,386 | 93% | 8.7% | Rs 0.18 lakh |

**Comparison: revenue basis, 15% effect, one month's cohort**

| Plan | Users | Cost | Saves (backtest) | Value saved | Net | ROI |
|---|---|---|---|---|---|---|
| **EV-targeted persona plan** | 159,096 | Rs 5.0 lakh | 3,601 | Rs 72.3 lakh | **Rs 67.3 lakh** | **13.5×** |
| EV-targeted, best offer per user | 193,130 | Rs 5.0 lakh | 3,298 | Rs 66.2 lakh | Rs 61.2 lakh | 12.2× |
| Blanket 30% off to everyone expiring | 970,960 | Rs 3.25 crore | 10,480 | Rs 2.10 crore | **−Rs 1.14 crore** | −0.4× |
| Blanket 30% off, random users, same budget | 14,984 | Rs 5.0 lakh | 160 | Rs 3.2 lakh | −Rs 1.8 lakh | −0.4× |

Blanket discounts lose money because more than 90% of the discount goes to people who would have
renewed anyway. The targeted plan spends the same Rs 5 lakh on users who are likely to leave and
puts expensive offers only where churn is near certain.

The "best offer per user" variant does slightly worse than the persona plan because the greedy
value-per-rupee rule fills the budget with cheap nudges first. The persona mapping is also easier to
run and explain, so it is the recommended plan.

**Sensitivity: net value (ROI) for one month's cohort**

| Plan | Revenue, effect 5% | Revenue, 15% | Revenue, 25% | Margin, 5% | Margin, 15% | Margin, 25% |
|---|---|---|---|---|---|---|
| EV persona plan | Rs 24.1 lakh (4.8×) | Rs 67.3 lakh (13.5×) | Rs 93.7 lakh (18.7×) | Rs 3.8 lakh (1.1×) | Rs 16.7 lakh (3.3×) | Rs 24.6 lakh (4.9×) |
| Blanket 30% off to all | −Rs 2.52 crore | −Rs 1.14 crore | +Rs 23.7 lakh (0.1×) | −Rs 3.01 crore | −Rs 2.62 crore | −Rs 2.22 crore |

The targeted plan is still positive on a margin basis even at a 5% effect. The blanket plan only
breaks even on revenue at a 25% effect, and never on margin.

## 3. A/B test design

- **Unit:** the user. Assignment uses a salted hash of the user ID, made 7 days before the plan
  expires, and the user stays in that arm.
- **Arms:** treatment gets the persona offer; control is a holdout with no contact. Randomisation
  happens inside the EV-selected group, so the test measures the effect where the money is spent.
- **Primary metric:** 30-day renewal after expiry, using the same definition as the labels.
- **Secondary metrics:** revenue per eligible user over 60 days; auto-renew switch-on rate.
- **Guardrails:** ARPPU no worse than −5%. Complaints, unsubscribes and push opt-outs no worse than
  +10% relative. Refund requests.
- **Power:** the targeted group's churn rate is 21.8%. To detect a 10% relative drop (21.8% → 19.6%)
  with alpha 5% (two-sided) and 80% power:

| Split | Treatment | Control | Total | Enrolment time at 159k/month |
|---|---|---|---|---|
| 50/50 | 5,433 | 5,433 | 10,866 | 0.3 weeks |
| **80/20 (recommended)** | 13,582 | 3,396 | 16,978 | 0.5 weeks |
| 90/10 | 27,164 | 3,019 | 30,182 | 0.8 weeks |

  Traffic is not the constraint. Enrol for at least **one full week** (to cover weekday effects),
  then wait **30 days** for the renewal outcome: about **5–6 weeks** from launch to readout. A full
  month's pool at 80/20 can detect a 3.3% relative drop, enough to read the results for each persona.
- **SRM check:** a daily chi-square test of the treatment/control counts against the planned split,
  overall and per persona. If p < 0.001, stop and debug before reading any metric.
- **Analysis (fixed in advance):** a two-proportion z-test on 30-day churn with a 95% CI. Persona
  results are exploratory. Results are read once, at the planned sample size (no peeking).
- **Decision rule:** ship if the churn CI is entirely below zero, the ARPPU guardrail holds and there
  is no SRM.

## 4. ⚠️ SIMULATED readout: not a real experiment

This simulation shows what the readout would look like. Users are March's EV-selected users, split
80/20 at random. Treated users who really churned are "saved" with the assumed effect probability.
**All numbers below are simulated.**

| | Treatment | Control |
|---|---|---|
| Users | 127,293 | 31,803 |
| 30-day churn | 19.5% | 22.1% |

- Difference **−2.6 points (95% CI −3.1 to −2.1)**, a relative change of −11.9%, p ≈ 1e-25.
- SRM p = 0.92 (OK). ARPPU among renewers −2.7% (guardrail OK).
- **Decision (simulated): SHIP.**
- By persona (simulated): manual renewers −12%, recent cancellers −14% and irregular-expiry renewers
  −16% relative, all with CIs clearly below zero. The nudge personas move −6% to −8%, and the
  1-year-mark group's CI touches zero. Next test: a stronger engagement offer for that group.

## Caveats

- Offer effects and acceptance behaviour are **assumptions**. The A/B test exists to measure them.
- The backtest uses one month (March 2017). Saved-subscriber value comes from step 5's survival
  curves.
- Costs ignore message-sending fees beyond the Rs 0.50 nudge, and ignore cannibalisation of future
  full-price months beyond the redeemed discount.
