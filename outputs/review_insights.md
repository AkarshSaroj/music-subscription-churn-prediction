# Review intelligence: what Indian music-app users complain about (step 8)

Notebook: `notebooks/08_review_intelligence.ipynb`. Scripts: `scripts/08_scrape_reviews.py`,
`08_embed_reviews.py` and `08_tag_reviews.py`. Charts: `outputs/figures/08_*.png`.
Tables: `outputs/review_*.csv`.

## Data

I collected **51,641 public Google Play reviews** (country India): the newest ~9,000 English reviews per app
plus a small Hindi pull, for JioSaavn, Spotify, Gaana, Wynk Music and Amazon Music. Reviewer names, images
and review IDs were dropped.

| App | Avg rating (newest reviews) | 1–2 star share | Reviews span |
|---|---|---|---|
| JioSaavn | 4.53 | 7% | Apr–Dec 2026 |
| Spotify | 3.96 | 22% | May 2025–Dec 2026 |
| Amazon Music | 3.85 | 24% | 2018–2026 |
| Gaana | 2.38 | 65% | 2022–2026 |
| Wynk Music | 2.32 | 66% | 2024–2026 |

**Caveat:** these are other apps' users in 2018–2026, not KKBox's 2015–17 subscribers. They show what
music-subscription customers in India complain about. They do **not** prove why a given KKBox user churned.

## Themes found without labels (BERTopic)

- **Setup:** 24,168 English reviews (4+ words, de-duplicated), all-MiniLM-L6-v2 embeddings, UMAP + HDBSCAN,
  minimum topic size 80.
- **Result:** 51 topics; 18% of reviews were left as outliers. Gemini named each topic from its keywords and
  example reviews.
- **Largest complaint topics:**
  - Unauthorized money deduction / autopay (514 reviews, 96% 1–2 star, mostly Gaana)
  - Forced subscription charges (280)
  - App slow and lags (596)
  - Playlist shuffle problems (536)
  - Missing Hindi and regional songs (475)
  - Too many ads (415 + 414 + 283 across three ad topics)
  - New songs not available (361)
  - Wynk's hello-tune / caller-tune issues (about 1,000 across 4 topics)

## Churn-reason tagging with Gemini (2,197 one- and two-star reviews)

- **Sample:** stratified, 500 per app (JioSaavn has only 197 such reviews).
- **Output:** strict JSON per review: primary theme, up to 2 secondary themes, sentiment, a "mentions leaving"
  flag and any competitor named.
- **Models:** gemini-3.5-flash-lite tagged most reviews. The first 275 were tagged by gemini-3.6/3.7-flash
  before their free-tier quota ran out. Every answer is cached.

| Main complaint | All apps | Gaana | Wynk | Spotify | Amazon | JioSaavn | Of these, say they're leaving |
|---|---|---|---|---|---|---|---|
| Bugs / performance | **22%** | 6% | 16% | 25% | **43%** | 19% | 8% |
| Catalogue / content | 16% | 4% | **51%** | 4% | 5% | 17% | 6% |
| Price / value | 16% | 21% | 6% | 23% | 15% | 12% | 12% |
| Ads | 14% | 19% | 2% | **26%** | 4% | **25%** | 14% |
| Payment & auto-renew | 9% | **29%** | 2% | 1% | 4% | 10% | **19%** |
| Recommendations | 6% | 2% | 1% | 10% | 10% | 4% | 8% |
| Downloads / offline | 3% | | | | | | 11% |
| Login / account | 2% | | | | | | 10% |
| Switching to competitor | 2% | | | | | | 86% |
| Other / vague | 10% | | | | | | 5% |

- **11.7%** of negative reviews say the person cancelled, uninstalled or is switching. Payment and
  auto-renew complaints have the highest "leaving" share of any real product theme (19%).
- **Competitors named:** Spotify 84 times, YouTube / YouTube Music 36, JioSaavn 15, Jio/Airtel 15,
  Apple Music 4.

## Validation

| Check | Result |
|---|---|
| Gemini primary theme vs my hand labels (50 reviews, 10 per app, labelled before looking at Gemini's answer) | **88% agree** (44/50) |
| Keyword-rule fallback vs hand labels | 38% agree. The rules work as a safety net, not as a replacement. |
| Gemini "mentions leaving" flag vs hand labels | 94% agree |
| Gemini theme vs its BERTopic topic's majority Gemini theme (1,676 reviews) | 58% match. BERTopic clusters by wording and app (e.g. "Wynk app issues"), while the taxonomy groups by reason, so partial overlap is expected. |

Disagreements were mostly free-tier restrictions on Spotify ("can't pick songs", "forced to subscribe"). I
labelled these **price/value** (a paywall complaint); Gemini split them across ads, catalogue and
recommendations. Hand labels: `outputs/review_manual_labels.csv` (review hashes only, no text).

## Link to the churn model

| Review theme | Negative reviews | Matching churn-model driver | Persona | What to do |
|---|---|---|---|---|
| Payment & auto-renew | 9% (29% at Gaana), 19% say leaving | Auto-renew off (#1 SHAP driver), payment method (#2), last action was a cancellation | Manual renewers; auto-renewers on risky payment methods; recent cancellers | Trustworthy autopay: reminders before charges, one-tap UPI autopay, instant fix for failed payments. Never surprise-charge. |
| Price / value | 16% | List price / amount paid; discounts lower risk (Cox HR 0.76) | Manual renewers | Offer A (30% off for switching auto-renew on), annual-plan discount |
| Ads | 14% | Not observable (KKBox data covers paying users only) | Free users deciding whether to pay | Lead win-back messages with "no ads" |
| Bugs / performance | 22% | Listening dropped (days since last listened #3) | 1-year-mark auto-renewers, barely listening | Watch crash rates for at-risk users; engagement nudges |
| Catalogue / content | 16% | Unique songs, completion, skips | Disengaged listeners | Personalised and regional playlists |
| Switching to competitor | 2%, 86% say leaving | Not observable | Recent cancellers | Exit survey and free-month win-back (offer B) |

**So what:** the model and the reviews agree that **payment and renewal friction** is where churn starts.
It is the top driver in the model, and the complaint most often paired with "I'm leaving" in reviews. Fixing
autopay trust is cheaper than discounting.
