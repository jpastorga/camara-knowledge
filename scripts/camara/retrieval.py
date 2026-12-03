from __future__ import annotations
import json
import math
import os
import time
from uuid import UUID
from .corpus import RETRIEVAL_CONTRACT
from .common import required, request
from .bm25_query import prepare_bm25_query


def embedding(text, *, document=False, title=None):
    model = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
    payload = {
        "model": model,
        "input": f"{title}\n{text}" if document and title else text,
        "dimensions": 768,
        "encoding_format": "float",
    }
    response = request(
        "https://api.openai.com/v1/embeddings",
        method="POST",
        data=payload,
        headers={"Authorization": "Bearer " + required("OPENAI_API_KEY")},
    )
    values = response.get("data", [{}])[0].get("embedding")
    if (
        not isinstance(values, list)
        or len(values) != 768
        or any(type(x) not in (int, float) or not math.isfinite(x) for x in values)
    ):
        raise ValueError("Invalid embedding vector")
    norm = math.hypot(*values)
    if not norm or not math.isfinite(norm):
        raise ValueError("Invalid embedding vector")
    return [x / norm for x in values]


def rrf(lexical, semantic):
    combined = {}
    for kind, rows in [("lexical_score", lexical), ("semantic_score", semantic)]:
        for rank, row in enumerate(rows, 1):
            if row["id"] not in combined:
                combined[row["id"]] = {**row, "score": 0.0}
            item = combined[row["id"]]
            item["score"] += 1 / (RETRIEVAL_CONTRACT["rrf_constant"] + rank)
            item[kind] = row["score"]
    output = sorted(combined.values(), key=lambda x: (-x["score"], x["id"]))
    return [{**row, "hybrid_rank": i} for i, row in enumerate(output, 1)]


def rerank_documents(rows):
    return [RETRIEVAL_CONTRACT["rerank_document"].format(**row) for row in rows]


def rerank_instructions(count):
    return RETRIEVAL_CONTRACT["rerank_instructions"].format(count=count)


def apply_rerank(query, candidates):
    if not candidates:
        return [], {}
    model = os.getenv("RERANK_MODEL") or os.getenv("OPENCODE_MODEL", "gpt-6-luna")
    count = min(10, len(candidates))
    response = request(
        "https://opencode.ai/inference/openai/v1/responses",
        method="POST",
        headers={"Authorization": "Bearer " + required("OPENCODE_API_KEY")},
        data={
            "model": model,
            "instructions": rerank_instructions(count),
            "input": json.dumps(
                {"query": query, "documents": rerank_documents(candidates)}
            ),
            "stream": False,
            "max_output_tokens": 1500,
        },
    )
    if response.get("status") != "completed":
        raise ValueError("Reranking incomplete")
    text = "".join(
        part.get("text", "")
        for item in response.get("output", [])
        if item.get("type") == "message"
        for part in item.get("content", [])
        if part.get("type") == "output_text"
    )
    ranking = json.loads(text)
    if not isinstance(ranking, dict):
        raise ValueError("Invalid rerank response")
    indices = ranking.get("indices")
    if not isinstance(indices, list) or len(indices) != count:
        raise ValueError("Incomplete rerank mapping")
    rows = []
    seen = set()
    for rank, i in enumerate(indices):
        if type(i) is not int or i < 0 or i >= len(candidates) or i in seen:
            raise ValueError("Invalid rerank mapping")
        score = 1 / (rank + 1)
        seen.add(i)
        rows.append({**candidates[i], "rerank_score": score, "score": score})
    return rows, {
        "model": model,
        **response.get("usage", {}),
        "cost_usd": response.get("usage", {}).get("cost"),
    }


def retrieve_all(db, query, snapshot, api=None, version=None, *, remove_stopwords=None):
    """Offline research runner; keep runtime retrieval changes in parity with this path."""
    snapshot = str(UUID(snapshot))
    rows = db.call(
        f"ck_snapshots?id=eq.{snapshot}&select=id,status,embedding_model,embedding_dimensions"
    )
    if (
        not isinstance(rows, list)
        or len(rows) != 1
        or rows[0].get("status") != "complete"
    ):
        raise ValueError("Evaluation requires a completed snapshot")
    if (
        rows[0].get("embedding_model")
        != os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
        or rows[0].get("embedding_dimensions") != 768
    ):
        raise ValueError("Snapshot embedding configuration does not match evaluation")
    params = {"p_snapshot": snapshot, "p_api": api, "p_version": version, "p_count": 50}
    began = time.perf_counter()
    prepared = prepare_bm25_query(query, remove_stopwords)
    lexical = (
        db.rpc("ck_search_bm25", {**params, "p_query": prepared["query"]})
        if prepared["query"]
        else []
    )
    lexical_ms = (time.perf_counter() - began) * 1000
    began = time.perf_counter()
    vector = embedding(query)
    embedding_ms = (time.perf_counter() - began) * 1000
    began = time.perf_counter()
    semantic = db.rpc("ck_search_dense", {**params, "p_embedding": vector})
    semantic_ms = (time.perf_counter() - began) * 1000
    began = time.perf_counter()
    hybrid = rrf(lexical, semantic)
    fusion_ms = (time.perf_counter() - began) * 1000
    timing = {
        "bm25_ms": lexical_ms,
        "embedding_ms": embedding_ms,
        "semantic_ms": semantic_ms,
        "fusion_ms": fusion_ms,
    }
    base = {"bm25": lexical[:10], "semantic": semantic[:10], "hybrid": hybrid[:10]}
    records = {
        name: {
            "sources": rows,
            "rerank_applied": False,
            "timings": timing,
            "usage": {},
            "cost_usd": None,
        }
        for name, rows in base.items()
    }
    began = time.perf_counter()
    try:
        rows, usage = apply_rerank(query, hybrid[:30])
        records["rerank"] = {
            "sources": rows,
            "rerank_applied": bool(hybrid),
            "timings": {**timing, "rerank_ms": (time.perf_counter() - began) * 1000},
            "usage": usage,
            "cost_usd": None,
        }
    except (RuntimeError, ValueError, KeyError) as exc:
        records["rerank"] = {
            "sources": hybrid[:10],
            "rerank_applied": False,
            "excluded": True,
            "error": str(exc),
            "timings": {**timing, "rerank_ms": (time.perf_counter() - began) * 1000},
            "usage": {},
            "cost_usd": None,
        }
    for record in records.values():
        record["bm25_preprocessing"] = prepared
    return records
