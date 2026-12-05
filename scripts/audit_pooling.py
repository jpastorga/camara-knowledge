"""Reconstruct dev pooling and distinguish ranking from pool exclusivity, offline."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "evaluation/prospective-study-2026-12-04"
METHODS = ("bm25", "semantic", "hybrid", "rerank")


def summarize_pool(records, grades, anchors):
    if any(
        type(grade) is not int or grade not in (0, 1, 2) for grade in grades.values()
    ):
        raise ValueError("Invalid relevance grade")
    contributors = defaultdict(set)
    top10 = {method: set() for method in METHODS}
    for qid, record in records.items():

        def add(source, ranking, depth):
            for row in ranking[:depth]:
                contributors[qid, row["id"]].add(source)

        for method in METHODS[:3]:
            add(method, record[method], 20)
            top10[method].update((qid, row["id"]) for row in record[method][:10])
        if record["rerank"]["applied"]:
            add("rerank", record["rerank"]["ranking"], 10)
            top10["rerank"].update(
                (qid, row["id"]) for row in record["rerank"]["ranking"][:10]
            )
        add("bm25_original_es", record["bm25_original_es"], 20)
        for variant in record["grid"]:
            add(f"grid-bm25-{variant['k1']}-{variant['b']}", variant["bm25"], 10)
            add(
                f"grid-hybrid-{variant['k1']}-{variant['b']}-{variant['rrf_k']}",
                variant["hybrid"],
                10,
            )
    for row in anchors:
        if row["query_id"] in records:
            contributors[row["query_id"], row["chunk_id"]].add("source_candidate")
    if set(contributors) != set(grades):
        raise ValueError("Reconstructed pool differs from supplied judgments")
    positive = {key for key, grade in grades.items() if grade > 0}
    methods = []
    for method, retrieved in top10.items():
        others = set().union(
            *(pairs for name, pairs in top10.items() if name != method)
        )
        exclusive = {
            key for key, sources in contributors.items() if sources == {method}
        }
        methods.append(
            {
                "method": method,
                "retrieved_pairs": len(retrieved),
                "unjudged_top10_pairs": len(retrieved - set(grades)),
                "known_relevant_in_top10": len(retrieved & positive),
                "relevant_exclusive_among_four_top10": len(
                    (retrieved - others) & positive
                ),
                "full_pool_exclusive_pairs": len(exclusive),
                "full_pool_exclusive_relevant_pairs": len(exclusive & positive),
            }
        )
    return {
        "queries": len(records),
        "judged_pairs": len(grades),
        "known_relevant_pairs": len(positive),
        "successful_rerank_queries": sum(
            r["rerank"]["applied"] for r in records.values()
        ),
        "pool_reconstructed_exactly": True,
        "methods": methods,
        "limitations": [
            "Counts describe known relevance; documents outside the pool remain unjudged.",
            "Top-10 exclusivity differs from exclusive contribution to the expanded annotation pool.",
            "No independent verification of annotator identities or label correctness.",
            "No test metrics or proof of absence of pooling bias.",
        ],
    }


def audit(study=STUDY):
    paths = [
        study / "dev/runs.json.gz",
        study / "dev/labels-A.csv.gz",
        study / "source-candidates.json",
    ]
    records = json.loads(gzip.decompress(paths[0].read_bytes()))["records"]
    labels = list(
        csv.DictReader(
            io.StringIO(gzip.decompress(paths[1].read_bytes()).decode("utf-8-sig"))
        )
    )
    grades = {(row["query_id"], row["chunk_id"]): int(row["grade"]) for row in labels}
    if len(grades) != len(labels):
        raise ValueError("Duplicate judgments")
    result = summarize_pool(
        records, grades, json.loads(paths[2].read_text())["candidates"]
    )
    result["input_sha256"] = {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in paths
    }
    result["scope"] = (
        "Development only; includes negative needs; successful rerank outputs only"
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    result = audit()
    if args.verify and result != json.loads(args.verify.read_text()):
        raise ValueError("Published pooling audit does not match frozen inputs")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
