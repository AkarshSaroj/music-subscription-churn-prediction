"""Embed English Play Store reviews with all-MiniLM-L6-v2 (cached for the BERTopic notebook).

    .venv/bin/python scripts/08_embed_reviews.py
Writes data/processed/review_embeddings.npy and review_embedding_index.parquet (git-ignored).
"""
import time

import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer

from _common import PROCESSED


def main():
    rv = pd.read_parquet(PROCESSED / "reviews.parquet")
    docs = rv[(rv.lang == "en") & (rv.text.str.split().str.len() >= 4)].drop_duplicates("text").reset_index()
    t = time.time()
    model = SentenceTransformer("all-MiniLM-L6-v2")
    emb = model.encode(docs.text.tolist(), batch_size=128, show_progress_bar=False, normalize_embeddings=True)
    np.save(PROCESSED / "review_embeddings.npy", emb.astype("float32"))
    docs[["index"]].rename(columns={"index": "review_row"}).to_parquet(PROCESSED / "review_embedding_index.parquet", index=False)
    print(f"Embedded {len(docs):,} reviews -> {emb.shape} in {time.time() - t:.0f}s")


if __name__ == "__main__":
    main()
