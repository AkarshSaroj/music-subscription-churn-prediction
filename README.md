# Music subscription churn prediction with AI explanations

**This project combines a churn model, SHAP reason codes and expected-value targeting. In a March 2017 backtest, a Rs 5 lakh monthly retention budget protects about Rs 67 lakh of revenue a month. The app ("Tarang Music") is fictional; the data is the real KKBox churn dataset.**

- **Live dashboard:** [Tableau Public: Subscriber health, Churn risk & drivers, Retention plan & voice of customer](https://public.tableau.com/app/profile/akarsh.saroj/viz/Tarang_dashboards/Subscriberhealth). The workbook is [`outputs/tableau/Tarang_dashboards.twbx`](outputs/tableau/Tarang_dashboards.twbx); rebuild steps are in [`docs/tableau_publish.md`](docs/tableau_publish.md).
- **Leadership deck:** [`docs/Tarang_Music_churn_deck.pptx`](docs/Tarang_Music_churn_deck.pptx), 12 slides with speaker notes.
- **Code:** [github.com/AkarshSaroj/music-subscription-churn-prediction](https://github.com/AkarshSaroj/music-subscription-churn-prediction)

> **Framing note.**
> - **The app is fictional.** "Tarang Music" is a made-up Indian music-streaming app.
> - **The subscriber data is real.** It is the [KKBox churn dataset](https://www.kaggle.com/competitions/kkbox-churn-prediction-challenge) from Taiwan, covering 2015–2017.
> - **Amounts are converted.** NT$ 1 = Rs 0.8, so the standard NT$149 plan shows as Rs 119.
> - **The reviews are real, but from other apps.** They are 2018–2026 Google Play reviews of Indian music apps (JioSaavn, Spotify, Gaana, Wynk, Amazon Music). They give market context. They do not explain why any KKBox user churned.

## The business problem

Tarang has 1.22M paying subscribers (Feb 2017), up 22% in 13 months. Two things are going wrong:

- **Each user is worth less.** Revenue per paying user fell from Rs 148 to Rs 124.
- **Churn is rising.** Among expiring plans, churn went from 6.4% in February to **9.0% in March 2017**. March churners took **Rs 95.8 lakh of monthly revenue** with them, about Rs 11.5 crore a year.

The CRM team has Rs 5 lakh a month for retention offers. The project answers three questions:

1. Who is about to churn, and why?
2. Which offer should each person get?
3. How do we prove an offer works before scaling it?

## Headline results

| Question | Answer |
|---|---|
| Can we find churners early? | Yes. LightGBM, trained on February and tested once on March (out of time), scores **ROC-AUC 0.870 and PR-AUC 0.600**. The riskiest 10% of users hold **60.5% of churners** (lift 6.05). Simple rules find 46–49%; logistic regression finds 58.7%. |
| Are the probabilities trustworthy? | Not at first. The raw model was 8.7 points too low in the top decile, because churn rose from 6.4% to 9.0%. A prior-shift recalibration cuts the worst decile gap to **1.6 points**. |
| Why are users at risk? | Payment behaviour dominates. The top SHAP drivers are auto-renew, payment method, days since last listened, tenure (with a spike near 1 year) and list price. Every user gets 3 plain-English reason codes. Five SHAP-based personas cover the riskiest 30%. **Manual renewers alone hold 50% of churners**, with Rs 49.8 lakh a month of expected loss. |
| What do customers complain about? | I collected 51,641 Play Store reviews, found 51 BERTopic topics and had Gemini tag 2,197 negative reviews. Gemini agreed with **88% of 50 hand labels**; keyword rules agreed with 38%. Of the product complaint themes, payment and auto-renew is the one most often paired with "I'm leaving" (19%). |
| What should we do? | Choose offers by expected value. The plan reaches 159,096 users within Rs 5 lakh and saves about 3,600 subscribers. It nets **Rs 67.3 lakh in one month: ROI 13.5×**, or 3.3× on a margin basis. A blanket 30% discount would **lose Rs 1.14 crore**. |
| How do we prove it? | Run an 80/20 A/B test on **16,978 targeted users**. That is enough to detect a 10% relative drop from 21.8% churn at 80% power. It takes about **5–6 weeks**, including the 30-day renewal window. Guardrails cover ARPPU, complaints and opt-outs, and a sample-ratio-mismatch (SRM) check confirms the 80/20 split held. |

The offer effect (5%, 15% or 25%) is an assumption until the A/B test runs. Every rupee figure above uses 15%. At 5%, the plan still nets Rs 24 lakh.

## Screenshots

| Retention copilot (Streamlit) | Who gets which offer |
|---|---|
| ![Subscriber lookup](outputs/figures/10_app_lookup.png) | ![Plan comparison](outputs/figures/09_plan_comparison.png) |

| Why users are at risk (SHAP) | Complaint themes by app |
|---|---|
| ![SHAP](outputs/figures/07_shap_beeswarm.png) | ![Themes](outputs/figures/08_themes_by_app.png) |

## Architecture

```mermaid
flowchart LR
    A[Kaggle KKBox CSVs<br/>members, 23M payments,<br/>410M listening rows] --> B[01-02 DuckDB + Parquet<br/>user-month listening table]
    B --> C[03 Data quality<br/>leakage audit]
    B --> D[04 SQL product analytics<br/>cohorts, North Star, revenue at risk]
    B --> E[05 Survival analysis<br/>Kaplan-Meier, Cox, value of a save]
    B --> F[06 Features + LightGBM<br/>train Feb, test Mar]
    F --> G[07 Recalibration, SHAP,<br/>reason codes, personas]
    P[Google Play reviews<br/>5 Indian music apps] --> H[08 BERTopic + Gemini tags<br/>hand-validated]
    E --> I[09 EV targeting + A/B design]
    G --> I
    H --> I
    G --> J[10 Streamlit copilot<br/>Gemini + template fallback]
    I --> J
    I --> K[11 Tableau Public<br/>3 dashboards]
    D --> K
    H --> K
    I --> L[12 Deck]
```

## Tech stack

| Area | Tools |
|---|---|
| Data and SQL | Python 3.12, DuckDB, Parquet (PyArrow), pandas |
| Statistics | lifelines (Kaplan-Meier, Cox), statsmodels (power analysis, proportion tests) |
| Machine learning | LightGBM, scikit-learn (logistic regression, isotonic calibration, K-means), TreeSHAP values |
| NLP and GenAI | google-play-scraper, sentence-transformers, BERTopic (UMAP + HDBSCAN), Google Gemini (`google-genai`) with caching and model fallback |
| Apps and BI | Streamlit + Plotly, Tableau Public (Hyper extracts, generated workbook), python-pptx |

## How to run

1. **Get the data.**
   - On Kaggle, accept the rules of the competition `kkbox-churn-prediction-challenge`, then download it.
   - Put the archives in `data/raw/`. See [`docs/setup_notes.md`](docs/setup_notes.md) for details.
   - The data is about 30 GB unpacked. The scripts convert it to Parquet.
2. **Create the environment** (Python 3.12):
   ```bash
   python3.12 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   sh scripts/fix_lightgbm_libomp.sh      # only on a Mac without Homebrew's libomp
   .venv/bin/python -m ipykernel install --user --name churn-venv
   ```
3. **Optional: turn on the AI features.**
   - Copy `.env.example` to `.env` and add your own `GEMINI_API_KEY`. Never commit `.env`.
   - Without a key, review tagging falls back to keyword rules and the copilot falls back to templates.
4. **Run the steps in order** from the project folder. Open the notebooks in JupyterLab, or run them with `jupyter nbconvert --execute`.

   | Step | Run | Output |
   |---|---|---|
   | 1–2 | `scripts/01_build_duckdb.py`, `scripts/02_user_month_logs.py` | Parquet tables (about 10 min) |
   | 3 | `notebooks/03_data_quality.ipynb` | `outputs/data_quality_summary.md` |
   | 4 | `scripts/04_run_sql.py`, `notebooks/04_product_analytics.ipynb` | `outputs/sql_insights.md` |
   | 5 | `scripts/05_build_spells.py`, `notebooks/05_survival_analysis.ipynb` | `outputs/survival_insights.md` |
   | 6 | `scripts/06_build_features.py`, `notebooks/06_churn_model.ipynb` | `outputs/model_results.md` |
   | 7 | `notebooks/07_explanations.ipynb` | `outputs/explanations_insights.md` |
   | 8 | `scripts/08_scrape_reviews.py`, `08_embed_reviews.py`, `08_tag_reviews.py`, `notebooks/08_review_intelligence.ipynb` | `outputs/review_insights.md` |
   | 9 | `notebooks/09_retention_strategy.ipynb` | `outputs/retention_strategy.md` |
   | 10 | `scripts/10_build_app_data.py`, then `.venv/bin/streamlit run app/streamlit_app.py` | the copilot app |
   | 11 | `scripts/11_tableau_extracts.py`, `scripts/11_build_tableau_workbook.py` | `outputs/tableau/Tarang_dashboards.twbx` |
   | 12 | `scripts/12_build_deck.py` | `docs/Tarang_Music_churn_deck.pptx` |

   Tested on a 16 GB Apple Silicon MacBook Air. The model notebook takes about 2.5 minutes. Gemini tagging takes about 10 minutes on the free tier.

## Repository map

```
├── README.md, requirements.txt, .env.example
├── config/assumptions.yaml      # PRD numbers: margin, offer costs, budget, value of a saved subscriber
├── sql/                         # 10 product-analytics queries + setup
├── scripts/                     # numbered pipeline steps + shared helpers
│   ├── llm.py                   # Gemini wrapper: caching, retries, model fallback
│   ├── reason_codes.py          # SHAP feature -> plain-English reason
│   └── retention.py             # offers, costs, expected value
├── notebooks/                   # steps 03-09, executed, with outputs
├── app/                         # Streamlit retention copilot (+ app/README.md)
├── outputs/
│   ├── *_insights.md, model_results.md, retention_strategy.md   # written findings per step
│   ├── figures/                 # charts used in the notebooks, README and deck
│   ├── tableau/                 # tidy CSV extracts + generated workbook
│   └── llm_cache/               # cached Gemini review tags (hash keys, no review text) and topic labels
├── docs/
│   ├── Tarang_Music_churn_deck.pptx, tableau_publish.md
│   ├── feature_dictionary.md, reason_codes.md, setup_notes.md
│   └── resume_bullets.md, interview_prep.md
├── data/                        # raw + processed data (git-ignored)
└── models/                      # trained LightGBM model, isotonic calibrator, metadata
```

## Limitations

- **Fictional framing.** The data is from Taiwan (2015–17). Rupee figures are a currency conversion, not Indian prices. Payment method, city and registration channel are anonymous IDs, so "method 38" can't be named.
- **Calibration.** The model learned February's 6.4% churn rate and under-predicted March (9.0%) by up to 8.7 points in the top decile. The prior-shift fix uses March's actual churn rate, which you would not know in advance. In production you would plug in a forecast churn rate (for example, from the rebuilt monthly trend) and recalibrate every month on the latest labelled month. Rankings, and so targeting, are not affected.
- **One out-of-time month.** Results rest on a single test month. The dataset has only two label months, so a rolling backtest isn't possible.
- **Correlation, not causation.** A high churn score doesn't mean an offer will change the outcome. Offer effects (5–25%) are assumptions. The A/B readout in the notebook is **simulated** to show the analysis; it is not a real result.
- **Weak spot.** Auto-renew-on users churn rarely (4.5%), yet they hold 44% of churners. Only 24% of those churners reach the top 10%. Better signals, such as payment failures or app events, aren't in the data.
- **Reviews.** These are public reviews of other apps, collected newest first, so recent and negative opinions are over-represented. Gemini's tags were checked against only 50 hand-labelled reviews (88% agreement).
- **LLM output.** The copilot only sees the facts shown on the page and falls back to templates. A person should still review any message before it is sent to a customer.

## Author

**Akarsh Saroj** · Product / business analyst portfolio project · Data: [WSDM KKBox churn prediction (Kaggle)](https://www.kaggle.com/competitions/kkbox-churn-prediction-challenge), used for non-commercial learning.
