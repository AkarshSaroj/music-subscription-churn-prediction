# Tableau Public: open and publish the Tarang Music dashboards

The workbook is generated, not hand-built:

```bash
.venv/bin/python scripts/11_tableau_extracts.py        # outputs/tableau/*.csv (12 tidy extracts)
.venv/bin/python scripts/11_build_tableau_workbook.py  # outputs/tableau/Tarang_dashboards.twbx
```

`Tarang_dashboards.twbx` is a packaged workbook: the CSVs and Hyper extracts are inside it, so it opens on
any Mac or PC with Tableau Public. It has 3 dashboards at 1366 × 768:

| Dashboard | What it shows | Selectors |
|---|---|---|
| **Subscriber health** | 4 headline tiles; subscribers, revenue and churn by month; cohort retention heatmap; March churn by segment | Segment type |
| **Churn risk & drivers** | 4 model tiles; predicted vs actual churn by risk decile; model vs simple rules; SHAP drivers; persona expected loss; 12-month retention by group | Grouping |
| **Retention plan & voice of customer** | 4 plan tiles; net value of each plan; who the Rs 5 lakh plan contacts; complaint themes in Play Store reviews by app | Basis, Offer effect |

## Publish (about 5 minutes, needs your Tableau Public login)

Publishing needs your own account, so it is left for you to do.

1. Double-click `outputs/tableau/Tarang_dashboards.twbx` (or in Tableau Public: **File ▸ Open…**).
2. Click through the three dashboard tabs at the bottom (**Subscriber health**, **Churn risk & drivers**,
   **Retention plan & voice of customer**) and check that every chart shows data.
3. Optional: in each dashboard's left panel set **Size ▸ Fixed size ▸ 1366 × 768** if it is not already set.
4. Choose **File ▸ Save to Tableau Public As…**. Sign in with the account you used for the M5 dashboard
   (profile `akarsh.saroj`).
5. Name it **Music subscription churn prediction (Tarang Music)** and click **Save**. Tableau uploads it and
   opens the page in your browser.
6. On that web page, click **Edit Details**. Paste this description, then save:
   > Churn prediction and retention plan for a fictional Indian music app ("Tarang Music") using the real
   > KKBox churn dataset (Taiwan, 2015–17, amounts in Rs). LightGBM + SHAP, survival analysis,
   > EV-targeted offers and Play Store review themes. Code: github.com/AkarshSaroj/music-subscription-churn-prediction
7. Under the viz, open **Settings** (gear icon). Turn **Show Viz on Profile** on, and set **Tabs** to show all
   three dashboards.
8. Copy the page URL. Paste it into `README.md` (the "Live dashboard" line) and into `docs/resume_bullets.md`.

Plain **File ▸ Save** (⌘S) only saves a local copy. Publishing is **Save to Tableau Public As…**.

## If something looks wrong

- **"Data source not found"** when opening the `.twb` instead of the `.twbx`: open the `.twbx`. The `.twb`
  reads the CSVs from `outputs/tableau/` on the machine that built it.
- **A chart is empty:** re-run the two scripts above, then reopen the file. Every chart reads only the CSVs
  in `outputs/tableau/`.
- **Review themes heatmap missing:** `review_themes.csv` comes from step 8
  (`notebooks/08_review_intelligence.ipynb`). Run that first, then the two scripts.
