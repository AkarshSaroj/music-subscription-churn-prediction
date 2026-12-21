# Interview prep: Music subscription churn prediction with AI explanations

Every number here comes from these files:

- `outputs/data_quality_summary.md`
- `outputs/sql_insights.md`
- `outputs/survival_insights.md`
- `outputs/model_results.md`
- `outputs/explanations_insights.md`
- `outputs/review_insights.md`
- `outputs/retention_strategy.md`

If you are asked about something you did not do, say so and explain how you would do it.

**Framing line to use first:** "Tarang Music is a fictional Indian music app. The data is the real KKBox churn
dataset from Taiwan, 2015 to 2017, with amounts converted to rupees."

---

## 2-minute pitch (STAR)

**Situation.** Tarang had 1.22M paying subscribers, up 22% in a year. But revenue per user fell from Rs 148 to
Rs 124, and churn among expiring plans jumped from 6.4% in February to 9.0% in March 2017. March churners took
Rs 95.8 lakh of monthly revenue with them. The CRM team had Rs 5 lakh a month for retention offers and was
thinking about a blanket discount.

**Task.** The team needed answers to three questions:

1. Who is about to churn, and why?
2. Which offer should each person get, given the budget?
3. How do we prove the offers work before scaling them?

**Action.**

1. *Data and SQL.* I loaded 23M payments and 410M listening rows into DuckDB. The data audit found that
   95–97% of users' label-month transactions already reveal the answer, so every feature is cut at the first
   day of the label month. In SQL I found the main lever: auto-renew-off users churn at 41% against 4.5%.
2. *Survival analysis.* Kaplan-Meier and Cox models showed that risk peaks at the first renewal, and that
   auto-renew off means churning 2.5× as fast. They also gave the value of one saved subscriber: Rs 2,007.
3. *Model.* LightGBM with 55 features, trained on February and tested once on March. It reached ROC-AUC 0.870,
   and the riskiest 10% of users hold 60.5% of churners. That beats simple rules (46–49%) and logistic
   regression (58.7%).
4. *Explain.* The raw probabilities were too low because churn rose, so I recalibrated them with a prior shift.
   SHAP gives every user 3 reason codes. Clustering those explanations gave 5 personas.
5. *Voice of customer.* I scraped 51,641 Play Store reviews of Indian music apps, ran BERTopic, and had Gemini
   tag the negative reviews. The tags matched 88% of my 50 hand labels.
6. *Act.* For each user I computed expected value: probability × offer effect × Rs 2,007 − cost. I then picked
   the best users and offers up to Rs 5 lakh. I sized an A/B test, built a Streamlit copilot that explains each
   user and drafts a message, and built 3 Tableau dashboards and a deck.

**Result.** In a March backtest, the targeted plan reaches 159,096 users and nets about Rs 67 lakh in one month
(13.5× ROI), at an assumed 15% offer effect. A blanket 30% discount would lose Rs 1.14 crore. My recommendation was
an 80/20 A/B test on 16,978 users, about 5–6 weeks, before scaling. I was explicit that the offer effect is an
assumption until that test runs.

## 30-second version

Tarang is a fictional music app on the real KKBox churn data, where churn jumped to 9% and cost Rs 96 lakh a month.
I built a LightGBM model that finds 60% of churners in the riskiest 10% of users. SHAP explains each user's risk.
Expected-value targeting turns a Rs 5 lakh budget into about Rs 67 lakh of protected revenue in a backtest, while a
blanket discount loses money. The next step is an A/B test to prove the offer effect.

---

## STAR stories for behavioural questions

**1. "Tell me about a time you found a problem in your own work." (Calibration)**
- *Situation:* The model looked great on ranking: AUC 0.870 and 60% capture.
- *Task:* My PRD also required calibration within 2 points in every decile.
- *Action:* I checked predicted against actual churn by decile. The model under-predicted the top decile by 8.7
  points, because it learned February's 6.4% rate and March churned at 9.0%. I reported the failure instead of
  hiding it. Then I applied a prior-shift correction that rescales the odds to the new base rate.
- *Result:* The worst gap fell to 1.6 points with identical rankings. I documented the catch: this fix used March's
  true rate, so in production it needs a forecast churn rate and monthly recalibration.

**2. "Tell me about a time data could have misled you." (Leakage)**
- *Situation:* The transaction table contains payments made during the label month.
- *Task:* Build features that would exist at prediction time.
- *Action:* I measured the problem. Users with no transaction on or after 1 February churned 100% of the time,
  against 3.2% for those with one. So I cut every feature at the first day of the label month, then checked it:
  the smallest "days since last transaction" is 1. I also checked that no single feature was suspiciously strong
  (best AUC 0.754).
- *Result:* A slightly lower but honest score: 0.904 on February hold-out, 0.870 on March.

**3. "Tell me about a time you pushed back on an obvious solution." (Blanket discount)**
- *Situation:* A blanket 30% discount to everyone expiring is the easy answer.
- *Action:* I costed it with the same expected-value logic. It saves more people, but pays the discount to the
  91% who would have stayed anyway.
- *Result:* It loses Rs 1.14 crore a month, while the targeted plan nets about Rs 67 lakh. Even at the same
  budget, random targeting loses Rs 1.8 lakh.

**4. "Tell me about using AI responsibly." (Gemini tagging and copilot)**
- *Action:*
  - I hand-labelled 50 reviews before looking at Gemini's answers. Gemini matched 88%; a keyword-rule
    fallback matched 38%.
  - In the copilot, Gemini only sees the facts on the page.
  - Every answer is cached, and a template takes over if the API fails or runs out of quota.
- *Result:* That fallback actually happened during the build (free-tier quota errors). The app kept working, and
  tagging switched to a Flash-Lite model.

---

## 15 likely questions with model answers

### Data and modelling

**1. How did you define churn?**
I used KKBox's official definition: no new paid subscription within 30 days of the current plan's expiry. The
label months are February 2017 (train, 6.4% churn) and March 2017 (test, 9.0%). I rebuilt the labeller from raw
transactions and it agreed 97–99% where it applied. It misses users without a payment in the prior month, so I
used the official labels as ground truth.

**2. What is leakage here, and how did you prevent it?**
Leakage means using information you wouldn't have at prediction time. Here, 95–97% of users have a transaction in
the label month that reveals the answer. Every feature is built from data before the 1st of the label month. I
verified this:

- The minimum gap to the cut-off is 1 day.
- No single feature has an AUC above 0.754.
- The score distribution is stable between months (PSI 0.006).

**3. Why train on February and test on March instead of a random split?**
A random split mixes the same users and the same month into train and test, so it looks better than production
will. Out-of-time testing simulates real use: train on the past, predict the next month. It also exposed the
base-rate shift, which a random split would have hidden.

**4. Why LightGBM, and how did it compare with baselines?**
The data is tabular, with missing values and interactions; for example, payment method matters more when
auto-renew is off. Gradient boosting handles that well. I compared it with two rules and logistic regression on the
same March data:

| Model | Top-10% capture | PR-AUC |
|---|---|---|
| Rule: auto-renew off | 46.2% | 0.272 |
| Rule: off OR cancelled | 48.8% | 0.317 |
| Logistic regression | 58.7% | 0.557 |
| LightGBM | **60.5%** | **0.600** |

The honest point: at the exact cut-off where the best rule operates, the model barely beats it. Its value is the
full ranking, precision at the very top (73% in the top 5%), and probabilities for expected value.

**5. Why judge on PR-AUC and top-decile capture, not accuracy?**
Only 9% churn, so "nobody churns" is 91% accurate and useless. The business contacts a fixed number of people, so
the question is how many churners are in the top X%. PR-AUC focuses on the rare class.

**6. Explain calibration and what went wrong.**
A model is calibrated if, among users given 30%, about 30% churn. The ranking was good, but the level was too low:
the model learned February's 6.4% rate, and March churned at 9.0%. The isotonic calibrator was also fitted on
February, so it couldn't fix this.

A prior shift multiplies every user's odds by (new odds of churn) / (old odds of churn). That keeps the ranking and
moves the level, and the worst decile gap went from 8.7 to 1.6 points. Calibration matters because the
expected-value maths multiplies the probability by money. If probabilities are 20% too low, the value of every offer
is 20% too low. In production I'd use a forecast churn rate, not the actual one.

**7. What's the difference between survival analysis and classification here? Why do both?**
- **Classification** answers "will this user churn at this renewal?" It's the right tool for ranking who to
  contact this month.
- **Survival analysis** answers "how long do users stay, and when is risk highest?" It handles users who haven't
  churned yet (censoring), which a classifier can't.

Survival gave three things the classifier couldn't:

- The first renewal is the riskiest moment (11.7% leave).
- Auto-renew off means churning 2.5× as fast (hazard ratio).
- The value of a saved subscriber (Rs 2,007), from the area under the survival curve after month 2 multiplied by
  ARPPU. That number drives the whole expected-value plan.

**8. How do SHAP values work, and how did you turn them into reason codes?**
For each user, SHAP splits the prediction (in log-odds) into contributions from each feature, and they add up
exactly. I used LightGBM's built-in TreeSHAP; the additivity error was effectively zero. I mapped each feature to a
family and a plain-English sentence. Each user's reasons are the top 3 features that push risk up, one per family,
so you never get "payment method" three ways. An example: "Auto-renew was off on the last payment."

**9. How did you build the personas, and why from SHAP rather than raw features?**
I clustered the riskiest 30% on their SHAP values summed by family, using K-means, and chose k=5 by silhouette
(0.488). Clustering raw features groups people who *look* alike. Clustering explanations groups people who are at
risk *for the same reason*, which maps directly to an action. Manual renewers, for example, get an
auto-renew offer.

### Strategy and experiments

**10. Walk me through the expected-value targeting.**
For each user and each offer:

> EV = p(churn) × offer effect × value of a save (Rs 2,007) − cost

The offers are:

- **A:** 30% off next month for turning auto-renew on.
- **B:** a free month.
- **C:** a Rs 0.50 nudge.

Offer A or B costs the discount for everyone who would have renewed anyway, which is why blanket discounts lose
money. I ranked by EV per rupee and filled the Rs 5 lakh budget. That gave 159,096 users and about 3,600 saves,
for a net of Rs 67.3 lakh at a 15% effect. It still nets Rs 24 lakh at 5%. On a margin basis (30%) the ROI drops
from 13.5× to 3.3×, still positive.

**11. How would you design the A/B test?**
- **Unit:** user, randomised within the targeted list.
- **Primary metric:** 30-day renewal after expiry, the same definition as the labels.
- **Sample size:** to detect a 10% relative drop from 21.8% churn at 80% power and 5% significance, 80/20 needs
  13,582 treatment and 3,396 control users. 80/20 keeps most at-risk users treated while still giving a clean
  control.
- **Timing:** enrol for a full week to cover weekday effects, then wait 30 days: 5–6 weeks to readout.
- **Guardrails:** ARPPU no worse than −5%, complaints, unsubscribes.
- **Checks:** sample ratio mismatch (chi-square), and segment readouts by persona.
- **Decision rule:** ship only if the whole confidence interval is below zero and the guardrails hold.

The readout in the notebook is simulated, to show the analysis; it is not a real result.

**12. Why not just give everyone in the top decile a discount?**
Even in the top decile, 45% would have stayed, and you'd pay them all. The cheapest action differs by reason too.
Recent cancellers need a strong save offer at the cancel screen. Auto-renewers on a risky payment method need a
nudge to switch method, which costs almost nothing.

**13. How did you evaluate the LLM outputs?**
- **Review tagging:** a strict JSON schema with a fixed taxonomy. I hand-labelled 50 reviews (10 per app) blind,
  then compared: Gemini matched 88% on the main theme and 94% on the "leaving" flag; keyword rules matched 38%.
  Most disagreements were Spotify free-tier complaints, which I'd call price/value and Gemini split across themes.
  I also cross-checked against BERTopic clusters (58% overlap, expected since BERTopic groups by wording).
- **Copilot:** Gemini only receives the facts shown on the page, the prompt says "no made-up facts", outputs are
  cached, and a template takes over on any failure. A person still reviews messages before sending.

**14. What would you do with more time or data?**
- Add payment-failure and app-event data, to catch auto-renew-on users who are about to leave (the model's weak
  spot: only 24% of their churners reach the top 10%).
- Backtest over more months, and recalibrate monthly.
- Run the A/B test, then a second test on offer size.
- Build an uplift model once experiment data exists, to target users whom the offer *changes* rather than just
  high-risk users.

**15. What was the hardest part, and what did you learn?**
Being honest about what the numbers can claim. The model's AUC looked great, but calibration failed, the best simple
rule was close at its own cut-off, and the rupee figures depend on an assumed offer effect. I learned to show the
sensitivity range, say "backtest" and "simulated" clearly, and make the recommendation a test rather than a rollout.

---

## Numbers to remember

| Fact | Number |
|---|---|
| Expiring users in March 2017 / churn rate | 970,960 / 9.0% (Feb 6.4%) |
| Monthly revenue of March churners | Rs 95.8 lakh |
| Auto-renew off vs on, churn | 41% vs 4.5% |
| Median tenure of a new subscriber / value of a save | 15 months / Rs 2,007 |
| ROC-AUC / PR-AUC / top-10% capture | 0.870 / 0.600 / 60.5% |
| Calibration gap before / after prior shift | 8.7 / 1.6 points |
| Personas / manual renewers' share of churners | 5 / 50% |
| Reviews / Gemini agreement with hand labels | 51,641 / 88% |
| Plan: users, net, ROI | 159,096 users, Rs 67.3 lakh, 13.5× (3.3× margin) |
| Blanket 30% off | −Rs 1.14 crore |
| A/B test (80/20) | 16,978 users, 5–6 weeks |
