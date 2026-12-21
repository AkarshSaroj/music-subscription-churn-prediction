# Resume bullets: Music subscription churn prediction with AI explanations

Every number below comes from the project outputs: `outputs/model_results.md`, `explanations_insights.md`,
`review_insights.md`, `retention_strategy.md` and `survival_insights.md`.

The app ("Tarang Music") is fictional; the data is the real KKBox dataset. In an interview, say so in one
sentence: "a fictional Indian music app built on the real KKBox churn dataset". Rupee amounts are converted from
NT$ at 0.8.

## Project title (one line)

**Subscription Churn Prediction & Retention Strategy | KKBox (970K subscribers, 410M listening logs) | Python, SQL, LightGBM, SHAP, Gemini, Streamlit, Tableau**

## Full version (4 bullets, for a projects section)

- **Built** an out-of-time LightGBM churn model (trained on Feb 2017, tested on Mar 2017) on 970,960 subscribers
  using DuckDB SQL, with 55 leak-free payment and listening features. It reached **ROC-AUC 0.870** and found
  **60.5% of churners in the riskiest 10% of users** (lift 6.05; simple rules found 46–49%).
- **Explained** every prediction with SHAP reason codes. I fixed a base-rate shift with a prior-shift
  recalibration (worst decile gap from 8.7 to **1.6 points**). Clustering the explanations gave 5 risk personas;
  one of them, manual renewers, holds **50% of churners and Rs 49.8 lakh a month** of expected loss.
- **Designed** an expected-value retention plan backed by a survival analysis (Kaplan-Meier, Cox; one saved
  subscriber is worth Rs 2,007). In a March backtest it **nets about Rs 67 lakh a month from a Rs 5 lakh budget
  (13.5× ROI)**, where a blanket 30% discount loses Rs 1.14 crore. I also designed an 80/20 A/B test:
  16,978 users, 5–6 weeks, with guardrails and an SRM check.
- **Shipped** a Streamlit retention copilot in which Gemini explains each subscriber's risk and drafts English or
  Hinglish win-back messages, with a template fallback. I also analysed 51,641 Play Store reviews with BERTopic and
  Gemini tagging; the tags agreed with **88% of my hand labels**. Results went into 3 Tableau dashboards and a
  12-slide leadership deck.

## Short version (one-page resume, 2 bullets)

- Built a LightGBM churn model with SHAP reason codes for 970K music subscribers (Python, SQL). It finds 60.5% of
  churners in the top 10% of users (ROC-AUC 0.870, out-of-time test).
- Turned the scores into an expected-value retention plan, a Rs 5 lakh budget netting about Rs 67 lakh a month in a
  backtest, with an A/B test design, a Gemini-powered Streamlit copilot and Tableau dashboards.

## Product-analyst angle (swap in when the role is product-focused)

- Defined a North Star metric (Monthly Active Paid Listeners: 709K, or 58% of payers) and ran 10 SQL analyses of
  cohorts, segments and revenue at risk. These showed that auto-renew-off users churn at 41% versus 4.5%, and hold
  57% of revenue at risk.

## Keywords for ATS (pick what matches the job description)

Churn prediction, customer retention, subscription analytics, product analytics, SQL, Python, pandas, DuckDB,
LightGBM, machine learning, classification, SHAP, explainable AI, model calibration, survival analysis, Kaplan-Meier,
Cox regression, cohort analysis, North Star metric, A/B testing, experiment design, power analysis, customer
segmentation, K-means, NLP, topic modelling, BERTopic, GenAI, LLM, Gemini API, prompt engineering, LLM evaluation,
Streamlit, Tableau, dashboarding, KPI design, CRM, expected value, ROI, stakeholder communication.

## LinkedIn post draft

> **Which music subscribers are about to leave, and what would it take to keep them?**
>
> For my latest portfolio project, I built a churn-prevention system for "Tarang Music", a fictional Indian music
> app built on the real KKBox dataset (970K subscribers, 410M listening logs).
>
> What I built:
> 📊 SQL product analytics: users without auto-renew churn at 41%, against 4.5% for everyone else.
> 🤖 A LightGBM model that finds 60.5% of churners in the riskiest 10% of users (tested on a later month it never saw).
> 🔍 SHAP reason codes and 5 risk personas, so the CRM team knows *why* each person is at risk.
> 💬 51,641 Play Store reviews of Indian music apps, topic-modelled and tagged with Gemini (88% agreement with my
> hand labels). Payment and autopay complaints are the ones most tied to "I'm leaving".
> 💰 An expected-value plan: in a backtest, Rs 5 lakh of targeted offers nets about Rs 67 lakh a month, while a
> blanket discount loses money. Plus an A/B test design to prove it.
> 🧠 A Streamlit copilot where Gemini explains each subscriber and drafts a win-back message in English or Hinglish.
>
> The biggest lesson: the model's probabilities were off when churn jumped from 6.4% to 9%. The ranking held up;
> the level did not. Checking calibration, not just AUC, changed how much I trusted the rupee numbers.
>
> Dashboard: https://public.tableau.com/app/profile/akarsh.saroj/viz/Tarang_dashboards/Subscriberhealth
>
> Code: https://github.com/AkarshSaroj/music-subscription-churn-prediction
>
> #ProductAnalytics #ChurnPrediction #DataAnalytics #MachineLearning #GenAI #Tableau #SQL #Python
