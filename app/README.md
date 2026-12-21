# Tarang Music retention copilot (Streamlit)

A small app that a retention or product manager could use before a renewal wave:

- **Overview:** plans expiring, churn rate, revenue at risk, churn by risk decile (predicted vs actual), the 5
  risk personas, and the EV-targeted plan compared with a blanket discount.
- **Subscriber lookup:** pick a high-risk subscriber (or search an ID). You see their churn probability and
  decile, persona, the model's top 3 reasons, a SHAP chart, key facts, the playbook offer with its expected
  value, and an **AI copilot** panel. The copilot gives a plain-English explanation for the PM, why that offer
  fits, and a draft retention message in **English or Hinglish**.
- **About:** how it works.

![Overview](../outputs/figures/10_app_overview.png)
![Subscriber lookup](../outputs/figures/10_app_lookup.png)

## Run it

```bash
.venv/bin/python scripts/10_build_app_data.py      # builds app/data/ (needs steps 6, 7 and 9)
.venv/bin/streamlit run app/streamlit_app.py
```

Deep links: `?page=overview`, `?page=lookup`, `?page=about`.

## AI and fallbacks

- Text comes from Google Gemini when `GEMINI_API_KEY` is set in `.env` (see `.env.example`). The wrapper
  (`scripts/llm.py`) picks the newest Flash model. If a model is overloaded or out of free-tier quota, it
  switches to the next one, ending with a Flash-Lite model.
- Gemini only sees the facts shown on the page (probability, persona, reasons, offer, price). It is told not
  to invent facts or motives, and never receives personal data.
- Every answer is cached in `outputs/llm_cache/copilot.jsonl` (git-ignored), so each user and language costs
  one call.
- **No key, or no quota?** The app shows deterministic template text built from the same facts. The page
  shows which source was used.

## Data

`app/data/` is git-ignored and rebuilt by the script above.

- `users.parquet` (~5.6 MB): the 15,000 highest-risk March 2017 users plus 10,000 random users from the
  explained set.
- `overview.json`: KPIs and summary tables.

User IDs are KKBox's anonymised hashes.

## Smoke test

```bash
.venv/bin/streamlit run app/streamlit_app.py --server.headless true --server.port 8599 &
curl -s localhost:8599/_stcore/health          # -> ok
.venv/bin/python scripts/10_screenshot_app.py  # Playwright + installed Chrome; writes outputs/figures/10_app_*.png
```
