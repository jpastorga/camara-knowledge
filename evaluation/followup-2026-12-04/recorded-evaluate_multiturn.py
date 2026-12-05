"""Three controlled follow-ups; not a deployed chat or human correctness test."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from .evaluate_followup import CORPUS, ROOT, citation_pairs, load_module, read, save


def previous_version(current, versions):
    key = lambda version: tuple(int(value) for value in version.split("."))
    older = [version for version in versions if key(version) < key(current)]
    return max(older, key=key) if older else None


def preparation_input(question, history):
    previous = "\n".join(
        row["content"][:400]
        for row in [r for r in history if r["role"] == "user"][-3:][::-1]
    )
    separator = "\n\nPrevious questions for context:\n"
    budget = 2000 - len(question) - len(separator)
    return (
        question + separator + previous[:budget]
        if previous and budget > 0
        else question
    )


def response_text(response):
    if response.get("status") != "completed":
        raise ValueError("Incomplete response")
    text = "".join(
        p.get("text", "")
        for item in response.get("output", [])
        if item.get("type") == "message"
        for p in item.get("content", [])
        if p.get("type") == "output_text"
    )
    if not text.strip():
        raise ValueError("Empty response")
    return text


def collect(directory):
    import numpy as np
    from .camara.common import load_env, request, required
    from .camara.retrieval import apply_rerank, rerank_documents

    load_env()
    protocol = read(directory / "protocol.json")
    corpus = read(CORPUS)
    first = {
        (r["query_id"], r["condition"]): r
        for r in read(directory / "records.json")["generations"]
    }
    api = load_module(
        "multiturn_calls", ROOT / "evaluation/rag-pipeline-2026-12-03/api.py"
    )
    api.OUT = directory / "raw-multiturn-calls"
    base = load_module(
        "multiturn_bm25", ROOT / "evaluation/parameter-sweep-2026-12-03/run.py"
    )
    instructions = read(
        ROOT / "evaluation/selected-2026-11-29-en/generation-evaluation.json"
    )["config"]["generation_instructions"]
    translation_instructions = read(
        ROOT / "evaluation/selected-2026-11-29-en/translations.json"
    )["translation_instructions"]
    cases = []
    for case in protocol["cases"]:
        if not case["answerability_proposal"] or len(case["target_versions"]) != 1:
            continue
        versions = {c["version"] for c in corpus if c["api"] == case["api"]}
        older = previous_version(case["target_versions"][0], versions)
        if older and len(cases) < 3:
            cases.append(
                {
                    "query_id": case["id"],
                    "api": case["api"],
                    "current_version": case["target_versions"][0],
                    "expected_version": older,
                    "followup": f"¿Y en {older}?",
                }
            )
    frozen = {
        "cases": cases,
        "scope": "Explicit previous version with implicit API/field; oracle API filter, local exact retrieval, live preparation, reranking and non-stream generation; no database, session or HTTP chat exercise",
        "collector_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    plan = directory / "multiturn-protocol.json"
    if plan.exists() and read(plan) != frozen:
        raise ValueError("Multiturn protocol changed")
    save(plan, frozen)
    path = directory / "multiturn-records.json"
    records = read(path) if path.exists() else []
    for case in cases:
        if any(r["query_id"] == case["query_id"] for r in records):
            continue
        prior = first[case["query_id"], "api_rerank"]
        history = [
            {"role": "user", "content": prior["question"]},
            {"role": "assistant", "content": prior["response"]},
        ]
        result = {**case, "history": history, "error": None, "embedding_cost_usd": None}
        try:
            raw = api.call(
                "multiturn-prepare/" + case["query_id"],
                "https://opencode.ai/inference/openai/v1/responses",
                {
                    "model": protocol["generation_model"],
                    "instructions": translation_instructions,
                    "input": preparation_input(case["followup"], history),
                    "stream": False,
                    "max_output_tokens": 1000,
                },
                True,
            )
            prepared = response_text(raw["response"]).strip()
            if len(prepared) > 2000:
                raise ValueError("Prepared query too long")
            result.update(
                prepared_query=prepared,
                preparation_usage=raw["response"].get("usage", {}),
                preparation_ms=raw["elapsed_ms"],
            )
            embedded = request(
                "https://api.openai.com/v1/embeddings",
                method="POST",
                headers={"Authorization": "Bearer " + required("OPENAI_API_KEY")},
                data={
                    "model": "text-embedding-3-small",
                    "dimensions": 768,
                    "input": prepared,
                    "encoding_format": "float",
                },
                attempts=1,
            )
            vector = np.asarray(embedded["data"][0]["embedding"], dtype=float)
            if (
                vector.shape != (768,)
                or not np.isfinite(vector).all()
                or np.linalg.norm(vector) == 0
            ):
                raise ValueError("Invalid query embedding")
            vector /= np.linalg.norm(vector)
            result["embedding_usage"] = embedded.get("usage")
            chunks = [c for c in corpus if c["api"] == case["api"]]
            dense = []
            for chunk in chunks:
                key = hashlib.sha256(
                    (
                        "text-embedding-3-small" + chunk["title"] + chunk["content"]
                    ).encode()
                ).hexdigest()
                values = np.asarray(
                    read(ROOT / "corpus/embeddings" / (key + ".json")), dtype=float
                )
                dense.append(
                    {
                        "id": chunk["id"],
                        "score": float((values / np.linalg.norm(values)) @ vector),
                    }
                )
            dense = sorted(dense, key=lambda row: (-row["score"], row["id"]))[:50]
            fused = base.fuse_rrf(
                base.BM25(chunks).rank(prepared, 1.5, 0.75), dense, 60
            )
            by_id = {c["id"]: c for c in chunks}
            sources, usage = apply_rerank(
                prepared, [by_id[r["id"]] for r in fused[:30]]
            )
            result.update(source_ids=[c["id"] for c in sources], rerank_usage=usage)
            context = "\n\n---\n\n".join(
                f"[{i}] {text}" for i, text in enumerate(rerank_documents(sources), 1)
            )
            raw = api.call(
                "multiturn-generation/" + case["query_id"],
                "https://opencode.ai/inference/openai/v1/responses",
                {
                    "model": protocol["generation_model"],
                    "instructions": instructions,
                    "input": history
                    + [
                        {
                            "role": "user",
                            "content": f"Pregunta: {case['followup']}\n\nEvidencia actual:\n{context}",
                        }
                    ],
                    "stream": False,
                    "max_output_tokens": 1500,
                },
                True,
            )
            answer = response_text(raw["response"])
            pairs = citation_pairs(answer, sources)
            result.update(
                response=answer,
                generation_usage=raw["response"].get("usage", {}),
                generation_ms=raw["elapsed_ms"],
                citation_pairs=pairs,
                prepared_mentions_expected_version=case["expected_version"] in prepared,
                cited_versions=[
                    by_id[p["source_id"]]["version"] if p["valid_index"] else None
                    for p in pairs
                ],
                semantic_correctness_human_reviewed=False,
            )
        except (RuntimeError, ValueError, KeyError, TypeError) as exc:
            result["error"] = type(exc).__name__
        records.append(result)
        save(path, records)
        print("multiturn", case["query_id"], result["error"] or "ok", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--collect", action="store_true")
    args = parser.parse_args()
    if not args.collect:
        raise ValueError(
            "Use --collect only for authorized provider calls; review the published artifacts offline"
        )
    collect(args.directory)


if __name__ == "__main__":
    main()
