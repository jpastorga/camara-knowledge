"""Query-only BM25 filtering; corpus postings and length statistics stay intact."""

import json
import os
from pathlib import Path

from .corpus import tokenize

STOPWORDS_PATH = Path(__file__).resolve().parents[2] / "config/bm25-stopwords.json"
STOPWORDS = json.loads(STOPWORDS_PATH.read_text())
EXCLUDED = frozenset(STOPWORDS["words"])


def prepare_bm25_query(query, enabled=None):
    if enabled is None:
        enabled = os.getenv("BM25_REMOVE_STOPWORDS") == "true"
    tokens = tokenize(query)
    return {
        "enabled": enabled,
        "version": STOPWORDS["version"],
        "query": " ".join(t for t in tokens if t not in EXCLUDED) if enabled else query,
        "removed_terms": [t for t in tokens if t in EXCLUDED] if enabled else [],
    }
