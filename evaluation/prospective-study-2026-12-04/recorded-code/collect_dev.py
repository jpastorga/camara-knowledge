"""Collect development runs only. No qrels, metrics, tuning or test execution."""

from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import time
import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0, str(ROOT))
from scripts.camara.common import load_env, request, required  # noqa: E402
from scripts.camara.retrieval import apply_rerank  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "archived_bm25", ROOT / "evaluation/parameter-sweep-2026-12-03/run.py"
)
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)


def save(path, obj):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")
    temp.replace(path)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    load_env()
    if (
        os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
        != "text-embedding-3-small"
    ):
        raise ValueError("Embedding model mismatch")
    data = json.loads((OUT / "queries.json").read_text())
    queries = [x for x in data["queries"] if x["split"] == "dev"]
    assert len(queries) == 40
    config = json.loads((OUT / "baseline-config.json").read_text())
    assert config["test_execution_allowed"] is False
    identity = {
        "queries_sha256": sha(OUT / "queries.json"),
        "corpus_sha256": sha(OUT / "corpus.json"),
        "baseline_config_sha256": sha(OUT / "baseline-config.json"),
        "split": "dev",
        "snapshot": data["snapshot"],
        "embedding_model": "text-embedding-3-small",
        "dimensions": 768,
        "rerank_model": os.getenv("RERANK_MODEL")
        or os.getenv("OPENCODE_MODEL", "gpt-6-luna"),
    }
    corpus = json.loads((OUT / "corpus.json").read_text())
    by = {x["id"]: x for x in corpus}
    index = base.BM25(corpus)
    vectors = []
    for x in corpus:
        key = hashlib.sha256(
            ("text-embedding-3-small" + x["title"] + x["content"]).encode()
        ).hexdigest()
        values = json.loads((ROOT / "corpus/embeddings" / (key + ".json")).read_text())
        assert len(values) == 768
        vec = np.asarray(values, dtype=float)
        assert np.isfinite(vec).all() and np.linalg.norm(vec) > 0
        vectors.append(vec / np.linalg.norm(vec))
    matrix = np.asarray(vectors)
    assert matrix.shape == (589, 768)
    cache = OUT / "dev-query-embeddings.private.json"
    if cache.exists():
        embeddings = json.loads(cache.read_text())
        assert embeddings["identity"] == identity
    else:
        began = time.perf_counter()
        result = request(
            "https://api.openai.com/v1/embeddings",
            method="POST",
            data={
                "model": "text-embedding-3-small",
                "dimensions": 768,
                "input": [q["query_en"] for q in queries],
                "encoding_format": "float",
            },
            headers={"Authorization": "Bearer " + required("OPENAI_API_KEY")},
            attempts=2,
        )
        vals = {x["index"]: x["embedding"] for x in result["data"]}
        assert set(vals) == set(range(40))
        embeddings = {
            "identity": identity,
            "usage": result.get("usage"),
            "batch_latency_ms": (time.perf_counter() - began) * 1000,
            "cost_usd": None,
            "queries": {q["id"]: vals[i] for i, q in enumerate(queries)},
        }
        save(cache, embeddings)
    path = OUT / "dev-runs.json"
    runs = (
        json.loads(path.read_text())
        if path.exists()
        else {
            "identity": identity,
            "collection_started_at": datetime.now(timezone.utc).isoformat(),
            "records": {},
            "cost_note": "Embedding batch token usage retained; no monetary charge assumed. Reranker cost field is provider-reported if present. Local timings omit database/network retrieval and are not production latency.",
        }
    )
    assert runs["identity"] == identity

    def one(q):
        if q["id"] in runs["records"]:
            return q["id"], runs["records"][q["id"]]
        t = time.perf_counter()
        lex = index.rank(q["query_en"], 1.5, 0.75)
        lex_ms = (time.perf_counter() - t) * 1000
        t = time.perf_counter()
        v = np.asarray(embeddings["queries"][q["id"]], dtype=float)
        assert len(v) == 768 and np.isfinite(v).all() and np.linalg.norm(v) > 0
        v = v / np.linalg.norm(v)
        similarities = matrix @ v
        dense = sorted(
            [
                {"id": x["id"], "score": float(score)}
                for x, score in zip(corpus, similarities)
            ],
            key=lambda x: (-x["score"], x["id"]),
        )[:50]
        dense_ms = (time.perf_counter() - t) * 1000
        t = time.perf_counter()
        hybrid = base.fuse_rrf(lex, dense, 60)
        fusion_ms = (time.perf_counter() - t) * 1000
        raw_es = index.rank(q["query_es"], 1.5, 0.75)
        candidates = [{**by[x["id"]], "score": x["score"]} for x in hybrid[:30]]
        t = time.perf_counter()
        try:
            reranked, usage = apply_rerank(q["query_en"], candidates)
            rerank = {
                "ranking": [{"id": x["id"], "score": x["score"]} for x in reranked],
                "applied": True,
                "usage": usage,
                "cost_usd": usage.get("cost_usd"),
                "error": None,
            }
        except (ValueError, RuntimeError, KeyError, TypeError) as exc:
            rerank = {
                "ranking": [],
                "applied": False,
                "usage": None,
                "cost_usd": None,
                "error": str(exc),
            }
        rerank_ms = (time.perf_counter() - t) * 1000
        # Save all variants for later supervised selection; no qrels are consumed here.
        grid = []
        for k1 in [0.9, 1.2, 1.5, 2.0]:
            for b in [0.3, 0.5, 0.75]:
                lr = index.rank(q["query_en"], k1, b)
                for k in [10, 30, 60]:
                    grid.append(
                        {
                            "k1": k1,
                            "b": b,
                            "rrf_k": k,
                            "bm25": lr,
                            "hybrid": base.fuse_rrf(lr, dense, k)[:50],
                        }
                    )
        record = {
            "query_id": q["id"],
            "split": "dev",
            "family_id": q["family_id"],
            "collected_at": datetime.now(timezone.utc).isoformat(),
            "bm25": lex,
            "semantic": dense,
            "hybrid": hybrid[:50],
            "rerank": rerank,
            "bm25_original_es": raw_es,
            "grid": grid,
            "timings_ms": {
                "local_bm25": lex_ms,
                "local_dense_exact": dense_ms,
                "local_rrf": fusion_ms,
                "rerank_api": rerank_ms,
            },
        }
        for ranking in [lex, dense, hybrid, raw_es, rerank["ranking"]]:
            assert len({x["id"] for x in ranking}) == len(ranking)
            assert all(x["id"] in by and math.isfinite(x["score"]) for x in ranking)
        return q["id"], record

    # Two concurrent provider calls, preserving each result for safe resumption.
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(one, q) for q in queries]
        for future in as_completed(futures):
            key, record = future.result()
            runs["records"][key] = record
            save(path, runs)
            print(
                "Collected dev",
                len(runs["records"]),
                "/40",
                "rerank_ok=" + str(record["rerank"]["applied"]),
                flush=True,
            )
    assert set(runs["records"]) == {q["id"] for q in queries}
    save(
        OUT / "dev-collection-summary.json",
        {
            "identity": identity,
            "queries": 40,
            "test_queries_executed": 0,
            "rerank_successes": sum(
                x["rerank"]["applied"] for x in runs["records"].values()
            ),
            "rerank_failures": sum(
                not x["rerank"]["applied"] for x in runs["records"].values()
            ),
            "embedding_usage": embeddings["usage"],
            "embedding_batch_latency_ms": embeddings["batch_latency_ms"],
            "metrics": None,
            "selected_parameters": None,
            "status": "development_rankings_collected_awaiting_human_qrels",
        },
    )


if __name__ == "__main__":
    main()
