"""Collect one frozen held-out test. Never load test qrels or search parameters."""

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
STUDY = OUT.parent
ROOT = STUDY.parents[1]
sys.path.insert(0, str(ROOT))
from scripts.camara.common import load_env, request, required  # noqa: E402
from scripts.camara.retrieval import apply_rerank  # noqa: E402


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    temp = path.with_suffix(".tmp")
    temp.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
    temp.replace(path)


def validate_protocol(config, queries):
    if config.get("test_tuning_allowed") is not False:
        raise ValueError("Parameter search on test is forbidden")
    if len(queries) != 72 or len({q["id"] for q in queries}) != 72:
        raise ValueError("Frozen test must have exactly 72 distinct queries")
    if any(
        q.get("split") != "test" or q.get("test_eligible") is False for q in queries
    ):
        raise ValueError("Development/excluded query in test")
    if any(not q.get("query_en", "").strip() for q in queries):
        raise ValueError("Missing English query")
    if (
        sum(q["answerability_proposal"] is True for q in queries)
        != config["expected_answerable"]
        or sum(q["answerability_proposal"] is False for q in queries)
        != config["expected_negatives"]
    ):
        raise ValueError("Frozen answerability proposal counts changed")


def load_frozen():
    manifest = json.loads((OUT / "freeze-manifest.json").read_text())
    for relative, expected in manifest["frozen_files"].items():
        if sha(OUT / relative) != expected:
            raise ValueError("Frozen input changed: " + relative)
    config = json.loads((OUT / "selected-config.json").read_text())
    queries = json.loads((OUT / "test-queries.json").read_text())["queries"]
    validate_protocol(config, queries)
    confirmation = json.loads(
        (STUDY / "annotation-independence-confirmation.json").read_text()
    )
    if confirmation["independent_blind_annotation"] != "confirmed_by_user":
        raise ValueError("Independent annotation declaration missing")
    if sha(STUDY / "corpus.json") != config["corpus_sha256"]:
        raise ValueError("Corpus changed")
    for relative, expected in config["calibration_inputs_sha256"].items():
        if sha(ROOT / relative) != expected:
            raise ValueError("Development/confirmation input changed: " + relative)
    for relative, expected in config["code_sha256"].items():
        if sha(ROOT / relative) != expected:
            raise ValueError("Collection code changed after freeze: " + relative)
    return config, queries


def main():
    config, queries = load_frozen()
    load_env()
    if (
        os.getenv("EMBEDDING_MODEL", config["embedding"]["model"])
        != config["embedding"]["model"]
    ):
        raise ValueError("Embedding model differs from frozen model")
    os.environ["RERANK_MODEL"] = config["rerank"]["model"]
    spec = importlib.util.spec_from_file_location(
        "frozen_bm25", ROOT / "evaluation/parameter-sweep-2026-12-03/run.py"
    )
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    corpus = json.loads((STUDY / "corpus.json").read_text())
    by = {x["id"]: x for x in corpus}
    index = base.BM25(corpus)
    vectors = []
    frozen_vector_hashes = json.loads((OUT / "embedding-cache-sha256.json").read_text())
    for x in corpus:
        key = hashlib.sha256(
            (config["embedding"]["model"] + x["title"] + x["content"]).encode()
        ).hexdigest()
        vector_path = ROOT / "corpus/embeddings" / (key + ".json")
        if sha(vector_path) != frozen_vector_hashes[vector_path.name]:
            raise ValueError("Cached document embedding changed after freeze")
        vector = np.asarray(json.loads(vector_path.read_text()), dtype=float)
        if (
            vector.shape != (768,)
            or not np.isfinite(vector).all()
            or np.linalg.norm(vector) == 0
        ):
            raise ValueError("Invalid cached document embedding")
        vectors.append(vector / np.linalg.norm(vector))
    matrix = np.asarray(vectors)
    identity = {
        "split": "test",
        "snapshot": config["snapshot"],
        "config_sha256": sha(OUT / "selected-config.json"),
        "queries_sha256": sha(OUT / "test-queries.json"),
        "freeze_sha256": sha(OUT / "freeze-manifest.json"),
    }
    cache_path = OUT / "query-embeddings.private.json"
    if cache_path.exists():
        embeddings = json.loads(cache_path.read_text())
        if embeddings["identity"] != identity:
            raise ValueError("Embedding cache input mismatch")
    else:
        began = time.perf_counter()
        response = request(
            "https://api.openai.com/v1/embeddings",
            method="POST",
            headers={"Authorization": "Bearer " + required("OPENAI_API_KEY")},
            data={
                "model": config["embedding"]["model"],
                "dimensions": 768,
                "input": [q["query_en"] for q in queries],
                "encoding_format": "float",
            },
            attempts=2,
        )
        values = {x["index"]: x["embedding"] for x in response["data"]}
        if set(values) != set(range(72)):
            raise ValueError("Incomplete embedding response")
        embeddings = {
            "identity": identity,
            "usage": response.get("usage"),
            "provider_model": response.get("model"),
            "batch_latency_ms": (time.perf_counter() - began) * 1000,
            "cost_usd": None,
            "queries": {q["id"]: values[i] for i, q in enumerate(queries)},
        }
        save(cache_path, embeddings)
    runs_path = OUT / "test-runs.json"
    runs = (
        json.loads(runs_path.read_text())
        if runs_path.exists()
        else {
            "identity": identity,
            "collection_started_at": datetime.now(timezone.utc).isoformat(),
            "records": {},
        }
    )
    if runs["identity"] != identity:
        raise ValueError("Run cache input mismatch")
    if not set(runs["records"]) <= {q["id"] for q in queries}:
        raise ValueError("Unknown query in saved runs")

    def one(q):
        if q["id"] in runs["records"]:
            return q["id"], runs["records"][q["id"]]
        t = time.perf_counter()
        standalone = config["methods"]["bm25"]
        lexical = index.rank(q["query_en"], standalone["k1"], standalone["b"])
        lexical_ms = (time.perf_counter() - t) * 1000
        t = time.perf_counter()
        h = config["methods"]["hybrid"]
        fusion_lexical = index.rank(q["query_en"], h["k1"], h["b"])
        fusion_lexical_ms = (time.perf_counter() - t) * 1000
        t = time.perf_counter()
        vector = np.asarray(embeddings["queries"][q["id"]], dtype=float)
        if (
            vector.shape != (768,)
            or not np.isfinite(vector).all()
            or not np.linalg.norm(vector)
        ):
            raise ValueError("Invalid query embedding")
        vector = vector / np.linalg.norm(vector)
        scores = matrix @ vector
        semantic = sorted(
            [{"id": x["id"], "score": float(s)} for x, s in zip(corpus, scores)],
            key=lambda x: (-x["score"], x["id"]),
        )[:50]
        semantic_ms = (time.perf_counter() - t) * 1000
        t = time.perf_counter()
        hybrid = base.fuse_rrf(fusion_lexical, semantic, h["rrf_k"])
        fusion_ms = (time.perf_counter() - t) * 1000
        original_es = index.rank(q["query_es"], standalone["k1"], standalone["b"])
        candidate_ids = [x["id"] for x in hybrid[:30]]
        candidates = [{**by[x["id"]], "score": x["score"]} for x in hybrid[:30]]
        t = time.perf_counter()
        try:
            result, usage = apply_rerank(q["query_en"], candidates)
            rerank = {
                "applied": True,
                "ranking": [{"id": x["id"], "score": x["score"]} for x in result],
                "usage": usage,
                "cost_usd": usage.get("cost_usd"),
                "error": None,
            }
        except (RuntimeError, ValueError, KeyError, TypeError) as exc:
            rerank = {
                "applied": False,
                "ranking": [],
                "usage": None,
                "cost_usd": None,
                "error": str(exc),
            }
        rerank_ms = (time.perf_counter() - t) * 1000
        for ranking in [lexical, semantic, hybrid, original_es, rerank["ranking"]]:
            if len({x["id"] for x in ranking}) != len(ranking) or not all(
                x["id"] in by and math.isfinite(x["score"]) for x in ranking
            ):
                raise ValueError("Invalid ranking")
        return q["id"], {
            "query_id": q["id"],
            "split": "test",
            "family_id": q["family_id"],
            "collected_at": datetime.now(timezone.utc).isoformat(),
            "bm25": lexical,
            "semantic": semantic,
            "hybrid": hybrid[:50],
            "rerank": rerank,
            "rerank_candidate_ids": candidate_ids,
            "bm25_original_es": original_es,
            "timings_ms": {
                "local_standalone_bm25": lexical_ms,
                "local_hybrid_bm25": fusion_lexical_ms,
                "local_dense_exact": semantic_ms,
                "local_rrf": fusion_ms,
                "rerank_api": rerank_ms,
            },
        }

    with ThreadPoolExecutor(max_workers=2) as pool:
        for future in as_completed([pool.submit(one, q) for q in queries]):
            qid, record = future.result()
            runs["records"][qid] = record
            save(runs_path, runs)
            print(
                f"Collected test {len(runs['records'])}/72 rerank_ok={record['rerank']['applied']}",
                flush=True,
            )
    if set(runs["records"]) != {q["id"] for q in queries}:
        raise ValueError("Incomplete test collection")
    costs = [
        r["rerank"]["cost_usd"]
        for r in runs["records"].values()
        if r["rerank"]["cost_usd"] is not None
    ]
    summary = {
        "status": "frozen_test_rankings_collected_awaiting_test_qrels",
        "identity": identity,
        "collection_finished_at": datetime.now(timezone.utc).isoformat(),
        "test_queries": 72,
        "proposed_answerable": 56,
        "proposed_negatives": 16,
        "rerank_successes": sum(
            r["rerank"]["applied"] for r in runs["records"].values()
        ),
        "rerank_failures": sum(
            not r["rerank"]["applied"] for r in runs["records"].values()
        ),
        "embedding_usage": embeddings["usage"],
        "provider_reported_rerank_cost_records": len(costs),
        "provider_reported_rerank_cost_sum_usd": sum(costs) if costs else None,
        "total_cost_usd": None,
        "test_metrics": None,
        "parameter_search_on_test": False,
        "timing_scope": "Local exact retrieval, two concurrent reranker requests; not Supabase deployment latency.",
    }
    save(OUT / "collection-summary.json", summary)


if __name__ == "__main__":
    main()
