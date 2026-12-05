"""Recompute the follow-up report offline; never create human judgments."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import statistics

from .evaluate_followup import (
    CORPUS,
    METRICS,
    ROOT,
    STUDY,
    citation_pairs,
    frozen_input_path,
    qrels,
    read,
    save,
    score_ranking,
    summarize_repetitions,
)


def mean(values):
    return statistics.mean(values) if values else None


def metric_columns(score):
    return {key: score["mrr" if key == "mrr_at_10" else key] for key in METRICS}


def percentile(values, p):
    return (
        statistics.quantiles(values, n=100, method="inclusive")[int(p) - 1]
        if len(values) > 1
        else values[0]
        if values
        else None
    )


def generation_summary(records):
    conditions = sorted({r["condition"] for r in records})
    common = (
        set.intersection(
            *[
                {
                    r["query_id"]
                    for r in records
                    if r["condition"] == condition
                    and r["answerability_proposal"]
                    and r.get("error") is None
                    and r.get("faithfulness") is not None
                }
                for condition in conditions
            ]
        )
        if conditions and all("query_id" in r for r in records)
        else set()
    )
    result = []
    for condition in conditions:
        rows = [r for r in records if r["condition"] == condition]
        good = [r for r in rows if r.get("error") is None]
        positive = [r for r in good if r["answerability_proposal"]]
        faith = [
            r["faithfulness"] for r in positive if r.get("faithfulness") is not None
        ]
        paired_faith = [
            r["faithfulness"] for r in positive if r.get("query_id") in common
        ]
        assessed = [r for r in good if r.get("citation_assessment") is not None]
        citation_count = sum(len(r["citation_pairs"]) for r in assessed)
        supported = sum(
            pair["supported"]
            for r in assessed
            for pair in r["citation_assessment"]["pairs"]
        )
        negative = [r for r in assessed if not r["answerability_proposal"]]
        costs = [r["cost_usd"] for r in rows if r.get("cost_usd") is not None]
        latencies = [r["elapsed_ms"] for r in good if r.get("elapsed_ms") is not None]
        result.append(
            {
                "condition": condition,
                "attempts": len(rows),
                "successful": len(good),
                "answerable_successes": len(positive),
                "faithfulness_n": len(faith),
                "faithfulness_mean": mean(faith),
                "common_faithfulness_n": len(paired_faith),
                "common_faithfulness_mean": mean(paired_faith),
                "citation_judged_responses": len(assessed),
                "citation_pairs": citation_count,
                "citation_supported_pairs": supported,
                "citation_support_rate": supported / citation_count
                if citation_count
                else None,
                "negative_candidates_judged": len(negative),
                "negative_candidate_abstention_rate": mean(
                    [int(r["citation_assessment"]["abstains"]) for r in negative]
                ),
                "answerable_candidate_abstention_rate": mean(
                    [
                        int(r["citation_assessment"]["abstains"])
                        for r in assessed
                        if r["answerability_proposal"]
                    ]
                ),
                "generation_latency_p50_ms": percentile(latencies, 50),
                "generation_latency_p95_ms": percentile(latencies, 95),
                "mean_context_chars": mean([r["context_chars"] for r in rows]),
                "generation_cost_coverage": len(costs),
                "known_generation_cost_usd": sum(costs),
                "complete_generation_cost_usd": sum(costs)
                if len(costs) == len(rows)
                else None,
                "mean_generation_cost_usd": mean(costs)
                if len(costs) == len(rows)
                else None,
                "judge_cost_usd": None,
            }
        )
    return result


def validate_membership(protocol, records):
    cases = {q["id"]: q for q in protocol["cases"]}
    if len(cases) != len(protocol["cases"]) or any(
        q["split"] != "dev" for q in cases.values()
    ):
        raise ValueError("Invalid dev membership")
    expected = {
        (qid, n)
        for qid, q in cases.items()
        if q["answerability_proposal"]
        for n in range(protocol["repetitions"])
    }
    actual = [(r["query_id"], r["repeat"]) for r in records["rerank_repetitions"]]
    if len(actual) != len(set(actual)) or set(actual) != expected:
        raise ValueError("Missing, duplicated or non-dev repetitions")
    api_rows = records["api_rerank"]
    if len(api_rows) != len(cases) or {r["query_id"] for r in api_rows} != set(cases):
        raise ValueError("Missing or duplicate API rerank attempts")
    valid_api = {r["query_id"] for r in api_rows if r["error"] is None}
    expected_generation = {
        (qid, condition)
        for qid in cases
        for condition in protocol["generation_conditions"]
        if condition != "api_rerank" or qid in valid_api
    }
    actual_generation = [
        (r["query_id"], r["condition"]) for r in records["generations"]
    ]
    if (
        len(actual_generation) != len(set(actual_generation))
        or set(actual_generation) != expected_generation
    ):
        raise ValueError("Missing, duplicate or unexpected generation attempts")


def verify_multiturn(directory, corpus, generation_records):
    protocol_path = directory / "multiturn-protocol.json"
    if not protocol_path.exists():
        return None
    protocol = read(protocol_path)
    records = read(directory / "multiturn-records.json")
    collector = directory / "recorded-evaluate_multiturn.py"
    if not collector.exists():
        collector = ROOT / "scripts/evaluate_multiturn.py"
    if (
        hashlib.sha256(collector.read_bytes()).hexdigest()
        != protocol["collector_sha256"]
    ):
        raise ValueError("Multiturn collector changed")
    cases = {c["query_id"]: c for c in protocol["cases"]}
    if len(records) != len(cases) or {r["query_id"] for r in records} != set(cases):
        raise ValueError("Multiturn membership changed")
    prior = {
        r["query_id"]: r for r in generation_records if r["condition"] == "api_rerank"
    }
    for row in records:
        case = cases[row["query_id"]]
        if any(row[key] != value for key, value in case.items()):
            raise ValueError("Multiturn case changed")
        first = prior[row["query_id"]]
        if row["history"] != [
            {"role": "user", "content": first["question"]},
            {"role": "assistant", "content": first["response"]},
        ]:
            raise ValueError("Multiturn history changed")
        if row["error"] is None:
            sources = [corpus[cid] for cid in row["source_ids"]]
            pairs = citation_pairs(row["response"], sources)
            versions = [
                corpus[p["source_id"]]["version"] if p["valid_index"] else None
                for p in pairs
            ]
            if (
                pairs != row["citation_pairs"]
                or versions != row["cited_versions"]
                or row["prepared_mentions_expected_version"]
                != (case["expected_version"] in row["prepared_query"])
            ):
                raise ValueError("Multiturn citation/version diagnostics changed")
    return {
        "attempted": len(records),
        "completed": sum(r["error"] is None for r in records),
        "prepared_queries_containing_requested_version": sum(
            r.get("prepared_mentions_expected_version", False) for r in records
        ),
        "human_answer_correctness_available": False,
        "deployed_auth_or_streaming_evaluated": False,
    }


def report(directory):
    from .camara.retrieval import rerank_documents

    protocol, records = (
        read(directory / "protocol.json"),
        read(directory / "records.json"),
    )
    validate_membership(protocol, records)
    for name, expected in protocol["input_sha256"].items():
        if (
            hashlib.sha256(frozen_input_path(directory, name).read_bytes()).hexdigest()
            != expected
        ):
            raise ValueError("Changed collection input: " + name)
    corpus = {c["id"]: c for c in read(CORPUS)}
    labels = qrels()
    cases = {q["id"]: q for q in protocol["cases"]}
    for section, candidates in [
        ("rerank_repetitions", "global_candidates"),
        ("api_rerank", "api_candidates"),
    ]:
        for row in records[section]:
            if row["candidates"] != cases[row["query_id"]][candidates]:
                raise ValueError("Candidate ordering changed")
            if row["error"] is None:
                ids = row["ranking"]
                if (
                    len(ids) != min(10, len(row["candidates"]))
                    or len(ids) != len(set(ids))
                    or not set(ids) <= set(row["candidates"])
                ):
                    raise ValueError("Invalid rerank output")
                score, unknown = score_ranking(ids, labels[row["query_id"]])
                if score != row["metrics"] or unknown != row["unjudged_ids"]:
                    raise ValueError("Metric or judgment-coverage drift")
    api_rankings = {r["query_id"]: r["ranking"] for r in records["api_rerank"]}
    generation_instructions = (
        protocol.get("generation_instructions")
        or read(ROOT / "evaluation/selected-2026-11-29-en/generation-evaluation.json")[
            "config"
        ]["generation_instructions"]
    )
    for row in records["generations"]:
        case = cases[row["query_id"]]
        expected = (
            api_rankings[row["query_id"]]
            if row["condition"] == "api_rerank"
            else case[row["condition"]]
        )
        if (
            row["source_ids"] != expected
            or row["answerability_proposal"] != case["answerability_proposal"]
        ):
            raise ValueError("Generation evidence changed")
        sources = [corpus[cid] for cid in row["source_ids"]]
        context = "\n\n---\n\n".join(
            f"[{i}] {text}" for i, text in enumerate(rerank_documents(sources), 1)
        )
        if len(context) != row["context_chars"]:
            raise ValueError("Context size drift")
        if (
            row["error"] is None
            and citation_pairs(row["response"], sources) != row["citation_pairs"]
        ):
            raise ValueError("Citation population drift")
        if (
            row["error"] is None
            and row["provider_response"].get("instructions") != generation_instructions
        ):
            raise ValueError(
                "Recorded generation instructions differ from the declared prompt"
            )
    runs = read(STUDY / "dev/runs.json.gz")["records"]
    selected = [qid for qid, q in cases.items() if q["answerability_proposal"]]
    repeated = {}
    for row in records["rerank_repetitions"]:
        if row["error"] is None and row["metrics"] is not None:
            repeated.setdefault(row["query_id"], []).append(
                metric_columns(row["metrics"])
            )
    comparable = [
        qid for qid in selected if len(repeated.get(qid, [])) == protocol["repetitions"]
    ]
    retrieval = []
    for method in ["bm25", "semantic", "hybrid", "rerank"]:
        per_query = []
        for qid in comparable:
            if method == "rerank":
                per_query.append(
                    {key: mean([r[key] for r in repeated[qid]]) for key in METRICS}
                )
            else:
                score, unknown = score_ranking(
                    [r["id"] for r in runs[qid][method][:10]], labels[qid]
                )
                if unknown or score is None:
                    raise ValueError("Unjudged deterministic comparison")
                per_query.append(metric_columns(score))
        retrieval.append(
            {
                "method": method,
                "common_queries": len(comparable),
                **{key: mean([r[key] for r in per_query]) for key in METRICS},
            }
        )
    generation = generation_summary(records["generations"])
    api_attempts = {r["query_id"]: r for r in records["api_rerank"]}
    for condition in generation:
        rows = [
            r
            for r in records["generations"]
            if r["condition"] == condition["condition"]
        ]
        costs, times = [], []
        for row in rows:
            upstream = (
                api_attempts[row["query_id"]]
                if row["condition"] == "api_rerank"
                else None
            )
            if row.get("cost_usd") is not None and (
                upstream is None or upstream.get("cost_usd") is not None
            ):
                costs.append(
                    row["cost_usd"] + (upstream["cost_usd"] if upstream else 0)
                )
            if (
                row.get("elapsed_ms") is not None
                and row["error"] is None
                and (upstream is None or upstream["error"] is None)
            ):
                times.append(
                    row["elapsed_ms"] + (upstream["elapsed_ms"] if upstream else 0)
                )
        condition.update(
            known_model_component_cost_coverage=len(costs),
            known_model_component_mean_cost_usd=mean(costs)
            if len(costs) == len(rows)
            else None,
            known_model_component_latency_coverage=len(times),
            known_model_component_latency_p50_ms=percentile(times, 50),
            known_model_component_latency_p95_ms=percentile(times, 95),
        )
    return {
        "scope": "Exploratory dev follow-up; no test or production-quality claims",
        "rerank_repetitions": summarize_repetitions(records["rerank_repetitions"]),
        "four_methods": retrieval,
        "generation": generation,
        "controlled_multiturn": verify_multiturn(
            directory, corpus, records["generations"]
        ),
        "human_test_labels_created": False,
        "human_citation_precision_available": False,
        "end_to_end_multiturn_evaluated": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    manifest_path = args.directory / "publication-manifest.json"
    if manifest_path.exists():
        manifest = read(manifest_path)
        for base, entries in [
            (args.directory, manifest["files_sha256"]),
            (ROOT, manifest["external_inputs_sha256"]),
        ]:
            for name, expected in entries.items():
                candidate = (base / name).resolve()
                if Path(name).is_absolute() or not candidate.is_relative_to(
                    base.resolve()
                ):
                    raise ValueError("Manifest path outside its root")
                if hashlib.sha256(candidate.read_bytes()).hexdigest() != expected:
                    raise ValueError("Publication hash mismatch: " + name)
    result = report(args.directory)
    path = args.directory / "summary.json"
    if args.write:
        save(path, result)
        corpus = {c["id"]: c for c in read(CORPUS)}
        rows = []
        for generation in read(args.directory / "records.json")["generations"]:
            for pair in generation.get("citation_pairs", []):
                source = corpus.get(pair["source_id"], {})
                rows.append(
                    {
                        "query_id": generation["query_id"],
                        "condition": generation["condition"],
                        "question": generation["question"],
                        "span": pair["span"],
                        "index": pair["index"],
                        "source_id": pair["source_id"],
                        "source_url": source.get("source_url"),
                        "source_text": source.get("content"),
                        "human_support": "",
                        "annotator": "",
                        "reviewed_at": "",
                        "comment": "",
                    }
                )
        manual = args.directory / "citation-review.csv"
        if rows and not manual.exists():
            with manual.open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
    elif read(path) != result:
        raise ValueError("Published follow-up summary drift")
    print(
        json.dumps(
            result
            if args.write
            else {
                "status": "passed",
                "four_methods_recomputed": len(result["four_methods"]),
                "rerank_queries": len(result["rerank_repetitions"]),
                "generation_conditions": len(result["generation"]),
                "controlled_multiturn": result["controlled_multiturn"],
                "human_test_labels_created": False,
                "models_called": False,
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
