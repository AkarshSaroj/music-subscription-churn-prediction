"""Tag negative (1-2 star) Play Store reviews with a churn-reason taxonomy, using Gemini and a keyword fallback.

    .venv/bin/python scripts/08_tag_reviews.py          # ~2,500 reviews, 500 per app
    .venv/bin/python scripts/08_tag_reviews.py 100      # 100 per app

Sample: English 1-2 star reviews with at least 6 words, stratified by app (seed 42).
Gemini gets 25 reviews per call and must answer in strict JSON. Set GEMINI_MODEL in .env or the
environment to pin a model (the run in this repo used gemini-3.5-flash-lite after the free-tier quota
of the larger Flash models ran out; the first 275 reviews were tagged by gemini-3.6/3.7-flash). Answers are cached in
outputs/llm_cache/review_tags.jsonl (keyed by a hash of the text), so re-runs cost nothing.
Without a key, or for any review Gemini fails on, a keyword-rule tagger is used and the row is
marked source = "rules".
Output: data/processed/review_tags.parquet (git-ignored; it holds review text).
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from pathlib import Path

import pandas as pd

from _common import PROCESSED, ROOT

CACHE = ROOT / "outputs" / "llm_cache" / "review_tags.jsonl"
CATEGORIES = {
    "price_value": "Price or value for money: too expensive, price rise, not worth it, wants free",
    "ads": "Ads: too many ads, ads between songs, ads even after paying",
    "payment_autorenew": "Payment or auto-renew problems: charged twice, money deducted but no premium, can't cancel, refund, unwanted renewal, payment failed",
    "bugs_performance": "App bugs or performance: crashes, stops playing, slow, battery, update broke it, lyrics/UI glitches",
    "catalogue_content": "Catalogue or content: songs missing or removed, regional/old songs unavailable, podcasts",
    "downloads_offline": "Downloads or offline play: downloads vanish, offline not working, download limits",
    "recommendations": "Recommendations or discovery: bad suggestions, repetitive autoplay, personalisation",
    "login_account": "Login or account: can't log in, OTP, account lost, subscription not linked",
    "switching_competitor": "Switching to a competitor: says they moved or will move to another app",
    "other": "Anything else, or too vague to tell",
}
SYSTEM = (
    "You label app-store reviews of music-streaming apps for a churn analysis. For each review return "
    "a JSON object with: id (copy it), primary (one category key), secondary (list of 0-2 other "
    "category keys that also clearly apply), sentiment (one of very_negative, negative, mixed, neutral, "
    "positive), mentions_leaving (true only if the reviewer says they cancelled, uninstalled, stopped "
    "paying, or are switching or will switch apps), competitor (name of another music app mentioned as "
    "an alternative, else null). Category keys and meanings:\n"
    + "\n".join(f"- {k}: {v}" for k, v in CATEGORIES.items())
    + '\nAnswer with {"results": [ ... ]} and nothing else. Reviews may be in Hinglish; judge the meaning.'
)

RULES = [  # keyword fallback, checked in order; also used to sanity-check the LLM
    ("payment_autorenew", r"\b(deduct|debited|charged|refund|auto ?renew|auto-?pay|cancel (my )?subscription|payment|upi|money (was )?(taken|cut)|paid but|subscription (not|isn)|billing)"),
    ("ads", r"\b(ads?|advert|advertisement)s?\b"),
    ("price_value", r"\b(price|expensive|costly|hike|increase|worth|overpriced|cheap|rs\.?|₹|rupees|premium is)"),
    ("downloads_offline", r"\b(download|offline)"),
    ("login_account", r"\b(login|log in|sign ?in|otp|account|password|logged out)"),
    ("catalogue_content", r"\b(song(s)? (not|isn|are not|missing|removed|unavailable)|not available|no songs|removed|catalog|collection|library)"),
    ("recommendations", r"\b(recommend|suggestion|algorithm|autoplay|discover|same songs|repeat)"),
    ("switching_competitor", r"\b(switch|moving to|shifted to|better than|go(ing)? (back )?to (spotify|youtube|gaana|wynk|jiosaavn|saavn|amazon))"),
    ("bugs_performance", r"\b(crash|bug|lag|slow|stuck|not working|doesn.?t work|stops?|glitch|error|update|battery|hang|freez|buffer|loading|close)"),
]
LEAVE = r"\b(uninstall|cancel+ed|cancelling|unsubscrib|switch(ed|ing)? to|moving to|shifted to|deleting|deleted the app|never (pay|buy)|leaving)"
COMPETITORS = ["spotify", "youtube music", "youtube", "gaana", "wynk", "jiosaavn", "saavn", "amazon music", "apple music", "resso", "hungama"]


def rule_tag(text: str) -> dict:
    t = text.lower()
    hits = [k for k, rx in RULES if re.search(rx, t)]
    comp = next((c for c in COMPETITORS if c in t), None)
    return {"primary": hits[0] if hits else "other", "secondary": hits[1:3], "sentiment": "negative",
            "mentions_leaving": bool(re.search(LEAVE, t)), "competitor": comp}


def key(text: str) -> str:
    return hashlib.sha1(text.strip().encode()).hexdigest()[:16]


def load_cache() -> dict:
    if not CACHE.exists():
        return {}
    out = {}
    for line in CACHE.read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            out[r["key"]] = r
    return out


def sample(per_app: int) -> pd.DataFrame:
    rv = pd.read_parquet(PROCESSED / "reviews.parquet")
    neg = rv[(rv.lang == "en") & (rv.rating <= 2) & (rv.text.str.split().str.len() >= 6)].copy()
    neg = neg.drop_duplicates("text")
    s = neg.groupby("app", group_keys=False).apply(lambda g: g.sample(min(per_app, len(g)), random_state=42))
    s["key"] = s.text.map(key)
    return s.reset_index(drop=True)


def valid(r: dict) -> bool:
    return (r.get("primary") in CATEGORIES and isinstance(r.get("secondary", []), list)
            and r.get("sentiment") in {"very_negative", "negative", "mixed", "neutral", "positive"})


def main(per_app: int = 500, batch: int = 25):
    s = sample(per_app)
    cache = load_cache()
    todo = s[~s.key.isin(cache)].sample(frac=1, random_state=42)   # shuffled, so a partial run stays mixed across apps
    print(f"{len(s):,} reviews sampled ({s.app.value_counts().to_dict()}); {len(todo):,} not yet tagged", flush=True)
    llm = None
    if len(todo):
        try:
            sys.path.insert(0, str(Path(__file__).parent))
            from llm import LLMUnavailable, get_llm
            llm = get_llm(min_interval_s=4.0, temperature=0.0)
            print(f"Gemini model: {llm.model}", flush=True)
        except Exception as e:
            print(f"LLM unavailable ({type(e).__name__}); using keyword rules for all reviews", flush=True)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    t0, done = time.time(), 0
    if llm is not None:
        with CACHE.open("a") as fh:
            for i in range(0, len(todo), batch):
                chunk = todo.iloc[i:i + batch]
                items = [{"id": j, "app": r.app, "rating": int(r.rating), "text": r.text[:1200]}
                         for j, r in enumerate(chunk.itertuples())]
                try:
                    res = llm.generate_json(SYSTEM, json.dumps(items, ensure_ascii=False))
                    res = res.get("results", res if isinstance(res, list) else [])
                except Exception as e:
                    print(f"  batch {i // batch}: failed ({e}); will use rules for it", flush=True)
                    continue
                by_id = {r.get("id"): r for r in res if isinstance(r, dict)}
                for j, r in enumerate(chunk.itertuples()):
                    out = by_id.get(j)
                    if out and valid(out):
                        rec = {"key": r.key, "primary": out["primary"],
                               "secondary": [c for c in out.get("secondary", []) if c in CATEGORIES and c != out["primary"]][:2],
                               "sentiment": out["sentiment"], "mentions_leaving": bool(out.get("mentions_leaving")),
                               "competitor": out.get("competitor"), "model": llm.model}
                        fh.write(json.dumps(rec) + "\n")
                        cache[r.key] = rec
                fh.flush()
                done += len(chunk)
                if (i // batch) % 10 == 0:
                    print(f"  {done:,}/{len(todo):,} tagged ({time.time() - t0:.0f}s)", flush=True)
    rows = []
    for r in s.itertuples():
        rule = rule_tag(r.text)
        c = cache.get(r.key)
        base = {"app": r.app, "rating": r.rating, "date": r.date, "text": r.text, "thumbs_up": r.thumbs_up,
                "rule_primary": rule["primary"], "rule_leaving": rule["mentions_leaving"]}
        if c:
            rows.append({**base, "source": "gemini", "primary": c["primary"], "secondary": c["secondary"],
                         "sentiment": c["sentiment"], "mentions_leaving": c["mentions_leaving"], "competitor": c["competitor"]})
        else:
            rows.append({**base, "source": "rules", **rule})
    out = pd.DataFrame(rows)
    out.to_parquet(PROCESSED / "review_tags.parquet", index=False)
    print(f"Saved {len(out):,} tagged reviews: {out.source.value_counts().to_dict()}; "
          f"LLM-vs-rules primary agreement {(out.primary == out.rule_primary)[out.source == 'gemini'].mean():.1%}")
    print(out.primary.value_counts(normalize=True).round(3).to_string())


if __name__ == "__main__":
    main(*(int(a) for a in sys.argv[1:]))
