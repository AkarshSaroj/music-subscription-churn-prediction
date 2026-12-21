"""Scrape recent Google Play reviews of Indian music-streaming apps (public data, for "voice of customer").

    .venv/bin/python scripts/08_scrape_reviews.py            # ~9,000 newest English reviews per app
    .venv/bin/python scripts/08_scrape_reviews.py 3000       # a smaller pull

Country 'in', language 'en' (plus a small Hindi pull). Kept: app, rating, date, text, thumbs-up count,
app version, whether the developer replied. Dropped: reviewer name, profile image and review ID
(personal or linkable fields). The review ID is used only in memory to remove duplicates.
Output: data/processed/reviews.parquet (git-ignored).
"""
import os
import sys
import time

import certifi

# python.org builds of Python on macOS ship without CA certificates; use certifi's bundle.
os.environ.setdefault("SSL_CERT_FILE", certifi.where())

import pandas as pd
from google_play_scraper import Sort, app, reviews

from _common import PROCESSED

APPS = {                      # display name -> Google Play package id
    "JioSaavn": "com.jio.media.jiobeats",
    "Spotify": "com.spotify.music",
    "Gaana": "com.gaana",
    "Wynk Music": "com.bsbportal.music",
    "Amazon Music": "com.amazon.mp3",
}


def pull(pkg, lang, n):
    out, token = [], None
    while len(out) < n:
        for attempt in range(4):
            try:
                batch, token = reviews(pkg, lang=lang, country="in", sort=Sort.NEWEST,
                                       count=min(200, n - len(out)), continuation_token=token)
                break
            except Exception as e:                      # transient network errors: back off and retry
                if attempt == 3:
                    print(f"    giving up after error: {type(e).__name__}", flush=True)
                    return out
                time.sleep(5 * (attempt + 1))
        if not batch:
            break
        out.extend(batch)
        if token is None or getattr(token, "token", None) is None:
            break
        time.sleep(0.5)
    return out


def main(n_en=9000, n_hi=1500):
    rows = []
    for name, pkg in APPS.items():
        info = app(pkg, lang="en", country="in")
        print(f"{name}: {info['title']} ({pkg}), {info.get('ratings') or 0:,} ratings, score {info.get('score') or 0:.2f}", flush=True)
        for lang, n in (("en", n_en), ("hi", n_hi)):
            t = time.time()
            got = pull(pkg, lang, n)
            print(f"  {lang}: {len(got):,} reviews in {time.time() - t:.0f}s", flush=True)
            for r in got:
                rows.append({"review_key": r["reviewId"], "app": name, "lang": lang, "rating": r["score"],
                             "date": r["at"], "text": r["content"], "thumbs_up": r.get("thumbsUpCount", 0),
                             "app_version": r.get("reviewCreatedVersion") or r.get("appVersion"),
                             "has_reply": r.get("replyContent") is not None})
    df = pd.DataFrame(rows)
    n0 = len(df)
    df = df.drop_duplicates("review_key").drop(columns="review_key")      # drop the linkable ID
    df = df[df.text.fillna("").str.strip().str.len() > 0].reset_index(drop=True)
    df["date"] = pd.to_datetime(df.date)
    df.to_parquet(PROCESSED / "reviews.parquet", index=False)
    print(f"Saved {len(df):,} reviews ({n0 - len(df):,} duplicates/empty removed), "
          f"{df.date.min():%Y-%m-%d} to {df.date.max():%Y-%m-%d}")
    print(df.groupby(["app", "lang"]).size().unstack(fill_value=0))


if __name__ == "__main__":
    main(*(int(a) for a in sys.argv[1:]))
