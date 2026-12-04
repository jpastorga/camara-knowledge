"""Offline test analysis; fail closed on missing labels and unresolved disagreements."""

from __future__ import annotations
import argparse
import csv
from datetime import datetime
import importlib.util
import json
from pathlib import Path
import sys
from collections import defaultdict
import numpy as np

OUT = Path(__file__).resolve().parent
STUDY = OUT.parent
ROOT = STUDY.parents[1]
sys.path.insert(0, str(ROOT))
from scripts.camara.metrics import metrics  # noqa: E402
from collect_test import load_frozen, sha, save  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "dev_statistics", STUDY / "annotation-analysis/analyze.py"
)
stats = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stats)
METHODS = ("bm25", "semantic", "hybrid", "rerank")
METRICS = (
    "precision_at_5",
    "recall_at_5",
    "hit_rate_at_5",
    "mrr",
    "map_at_10",
    "ndcg_at_10",
)


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows, fields=None):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def valid_date(text):
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).tzinfo is not None
    except (ValueError, TypeError):
        return False


def form_readiness(rows):
    result = {
        "rows": len(rows),
        "missing_grades": 0,
        "invalid_grades": 0,
        "missing_authors": 0,
        "invalid_dates": 0,
    }
    for row in rows:
        value = row.get("grade", "").strip()
        result["missing_grades"] += value == ""
        result["invalid_grades"] += value not in {"", "0", "1", "2"}
        result["missing_authors"] += not row.get("annotator", "").strip()
        result["invalid_dates"] += not valid_date(row.get("reviewed_at", ""))
    result["ready"] = bool(rows) and all(
        result[key] == 0
        for key in [
            "missing_grades",
            "invalid_grades",
            "missing_authors",
            "invalid_dates",
        ]
    )
    return result


def answerability_conflicts(queries, qrels):
    conflicts = []
    for query in queries:
        positives = sum(v > 0 for v in qrels[query["id"]].values())
        if query["answerability_proposal"] and not positives:
            conflicts.append(
                {
                    "query_id": query["id"],
                    "reason": "answerable_proposal_without_positive",
                }
            )
        elif not query["answerability_proposal"] and positives:
            conflicts.append(
                {"query_id": query["id"], "reason": "negative_proposal_with_positive"}
            )
    return conflicts


def paired_test(differences, families):
    groups = sorted(set(families))
    if len(groups) <= 16:
        return (
            stats.paired_p(differences, families),
            "exact_family_sign_flip",
            2 ** len(groups),
        )
    totals = np.asarray(
        [sum(v for v, f in zip(differences, families) if f == g) for g in groups]
    )
    observed = abs(sum(differences))
    rng = np.random.default_rng(20261204)
    signs = rng.integers(0, 2, size=(100000, len(groups)), dtype=np.int8) * 2 - 1
    extreme = int(np.count_nonzero(np.abs(signs @ totals) >= observed - 1e-12))
    return (extreme + 1) / 100001, "monte_carlo_family_sign_flip_plus_one", 100000


def apply_adjudication(disagreements, qrels, path):
    if not disagreements:
        return []
    if path is None:
        return disagreements
    expected = {(r["query_id"], r["chunk_id"]) for r in disagreements}
    seen = set()
    for row in read_csv(path):
        key = row["query_id"], row["chunk_id"]
        if (
            key not in expected
            or key in seen
            or row.get("grade") not in {"0", "1", "2"}
            or not row.get("adjudicator", "").strip()
            or not valid_date(row.get("reviewed_at", ""))
            or not row.get("reason", "").strip()
        ):
            raise ValueError("Invalid, duplicate or undocumented adjudication")
        seen.add(key)
        qrels[key[0]][key[1]] = int(row["grade"])
    return [r for r in disagreements if (r["query_id"], r["chunk_id"]) not in seen]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--a", type=Path, default=OUT / "anotador-A/anotaciones-A-test.csv"
    )
    parser.add_argument(
        "--b", type=Path, default=OUT / "anotador-B/anotaciones-B-test.csv"
    )
    parser.add_argument("--output", type=Path, default=OUT / "analysis")
    parser.add_argument("--adjudications", type=Path)
    parser.add_argument(
        "--origin", choices=["human", "assistant_proposed"], default="human"
    )
    args = parser.parse_args()
    config, queries = load_frozen()
    readiness = {
        "status": "awaiting_annotations",
        "A": form_readiness(read_csv(args.a)),
        "B": form_readiness(read_csv(args.b)),
        "test_queries": len(queries),
        "test_metrics": None,
        "test_parameters_changed": False,
    }
    if not readiness["A"]["ready"] or not readiness["B"]["ready"]:
        save(OUT / "analysis-readiness.json", readiness)
        print(json.dumps(readiness, ensure_ascii=False, indent=2))
        return 2
    # Validate evidence identities before considering any grade.
    a = stats.load_form(args.a, OUT / "templates/anotaciones-A-test.csv")
    b = stats.load_form(args.b, OUT / "templates/anotaciones-B-test.csv")
    if not b.keys() <= a.keys():
        raise ValueError("B labels not a subset of A pool")
    if args.origin == "human":
        authors_a = {r["annotator"] for r in a.values()}
        authors_b = {r["annotator"] for r in b.values()}
        if authors_a & authors_b:
            raise ValueError(
                "Two human slots have a shared annotator identifier; resolve provenance explicitly"
            )
        if any(
            name.casefold().startswith(("asistente-", "assistant-"))
            for name in authors_a | authors_b
        ):
            raise ValueError(
                "Assistant-origin labels cannot be presented as human by this analysis"
            )
    output = args.output
    if (output / "results.json").exists():
        raise ValueError("Results exist; use a new output directory for revised labels")
    output.mkdir(parents=True, exist_ok=True)
    shared = sorted(b)
    agreement = stats.weighted_kappa(
        [a[k]["grade"] for k in shared], [b[k]["grade"] for k in shared]
    )
    agreement.update(
        origin=args.origin,
        double_annotated_questions=len({k[0] for k in shared}),
        independence="Not inferred from matching grades; retain test annotation process declaration separately",
    )
    save(output / "agreement-before-adjudication.json", agreement)
    qrels = defaultdict(dict)
    for (qid, cid), r in a.items():
        qrels[qid][cid] = r["grade"]
    disagreements = [
        {
            "query_id": qid,
            "chunk_id": cid,
            "grade_A": a[qid, cid]["grade"],
            "grade_B": b[qid, cid]["grade"],
        }
        for qid, cid in shared
        if a[qid, cid]["grade"] != b[qid, cid]["grade"]
    ]
    write_csv(
        output / "disagreements.csv",
        disagreements,
        ["query_id", "chunk_id", "grade_A", "grade_B"],
    )
    unresolved = apply_adjudication(disagreements, qrels, args.adjudications)
    if unresolved:
        write_csv(
            output / "adjudication-template.csv",
            [
                {**r, "grade": "", "adjudicator": "", "reviewed_at": "", "reason": ""}
                for r in unresolved
            ],
        )
        save(
            output / "readiness.json",
            {
                "status": "awaiting_adjudication",
                "unresolved_pairs": len(unresolved),
                "test_metrics": None,
            },
        )
        print(
            "Original agreement saved; unresolved disagreements block the final ranking report."
        )
        return 2
    conflicts = answerability_conflicts(queries, qrels)
    if conflicts:
        save(output / "answerability-conflicts.json", conflicts)
        save(
            output / "readiness.json",
            {
                "status": "answerability_review_required",
                "conflicting_queries": len(conflicts),
                "test_metrics": None,
            },
        )
        print(
            "Answerability conflicts require a documented review; queries were not silently dropped."
        )
        return 2
    runs = json.loads((OUT / "test-runs.json").read_text())["records"]
    ids = {q["id"] for q in queries}
    if set(runs) != ids or set(qrels) != ids:
        raise ValueError("Run/label/query mismatch")
    lookup_q = {q["id"]: q for q in queries}
    answerable = [q["id"] for q in queries if q["answerability_proposal"]]
    common = [qid for qid in answerable if runs[qid]["rerank"]["applied"]]
    per_query = []
    excluded = []
    for qid in answerable:
        for method in METHODS:
            if method == "rerank" and not runs[qid]["rerank"]["applied"]:
                excluded.append(
                    {
                        "query_id": qid,
                        "method": method,
                        "reason": runs[qid]["rerank"]["error"],
                    }
                )
                continue
            ranking = (
                runs[qid][method]["ranking"]
                if method == "rerank"
                else runs[qid][method]
            )
            result = metrics([x["id"] for x in ranking[:10]], qrels[qid])
            if any(value is None for value in result.values()):
                raise ValueError("Ranked chunk not judged or no known relevant")
            per_query.append(
                {
                    "query_id": qid,
                    "method": method,
                    "family_id": lookup_q[qid]["family_id"],
                    "api": lookup_q[qid]["api"],
                    "in_common_set": qid in common,
                    **result,
                }
            )
    summaries = []
    for scope in ["available", "common"]:
        for method in METHODS:
            rows = [
                r
                for r in per_query
                if r["method"] == method
                and (scope == "available" or r["in_common_set"])
            ]
            if not rows:
                raise ValueError("No evaluated queries for method")
            families = [r["family_id"] for r in rows]
            for metric in METRICS:
                values = [r[metric] for r in rows]
                low, high = stats.interval(values, families)
                summaries.append(
                    {
                        "scope": scope,
                        "method": method,
                        "metric": metric,
                        "queries": len(rows),
                        "families": len(set(families)),
                        "mean": sum(values) / len(values),
                        "ci95_low": low,
                        "ci95_high": high,
                    }
                )
    from itertools import combinations

    by = {(r["query_id"], r["method"]): r for r in per_query}
    families = [lookup_q[qid]["family_id"] for qid in common]
    comparisons = []
    for metric in METRICS:
        batch = []
        for left, right in combinations(METHODS, 2):
            differences = [
                by[qid, right][metric] - by[qid, left][metric] for qid in common
            ]
            low, high = stats.interval(differences, families)
            p, mode, draws = paired_test(differences, families)
            batch.append(
                {
                    "metric": metric,
                    "method_A": left,
                    "method_B": right,
                    "queries": len(common),
                    "families": len(set(families)),
                    "mean_delta_B_minus_A": sum(differences) / len(differences),
                    "ci95_low": low,
                    "ci95_high": high,
                    "p_paired_two_sided": p,
                    "test": mode,
                    "draws": draws,
                    "p_holm_six_pairs": 0.0,
                    "p_holm_36_pairs": 0.0,
                    "B_wins": sum(x > 1e-12 for x in differences),
                    "ties": sum(abs(x) <= 1e-12 for x in differences),
                    "B_losses": sum(x < -1e-12 for x in differences),
                }
            )
        for row, p in zip(batch, stats.holm([r["p_paired_two_sided"] for r in batch])):
            row["p_holm_six_pairs"] = p
        comparisons.extend(batch)
    for row, p in zip(
        comparisons, stats.holm([r["p_paired_two_sided"] for r in comparisons])
    ):
        row["p_holm_36_pairs"] = p
    write_csv(output / "per-query.csv", per_query)
    write_csv(output / "means-confidence-intervals.csv", summaries)
    write_csv(output / "paired-comparisons.csv", comparisons)
    prepared = {r["intent_id"]: r for r in read_csv(STUDY / "queries-prepared.csv")}
    stratified = []
    for dimension in ["api", "category"]:
        groups = sorted({prepared[qid][dimension] for qid in answerable})
        for group in groups:
            for method in METHODS:
                rows = [
                    r
                    for r in per_query
                    if r["in_common_set"]
                    and r["method"] == method
                    and prepared[r["query_id"]][dimension] == group
                ]
                for metric in METRICS:
                    stratified.append(
                        {
                            "dimension": dimension,
                            "stratum": group,
                            "method": method,
                            "metric": metric,
                            "queries": len(rows),
                            "families": len({r["family_id"] for r in rows}),
                            "mean": sum(r[metric] for r in rows) / len(rows)
                            if rows
                            else None,
                            "scope": "descriptive_common_set",
                        }
                    )
    write_csv(output / "by-stratum.csv", stratified)
    ceiling = sum(
        min(5, sum(v > 0 for v in qrels[qid].values())) / 5 for qid in common
    ) / len(common)
    result = {
        "status": "test_analysis_complete"
        if args.origin == "human"
        else "exploratory_test_analysis_with_assistant_proposed_labels",
        "annotation_origin": args.origin,
        "input_sha256": {
            "A": sha(args.a),
            "B": sha(args.b),
            "configuration": sha(OUT / "selected-config.json"),
            "freeze": sha(OUT / "freeze-manifest.json"),
            "runs": sha(OUT / "test-runs.json"),
        },
        "agreement_before_adjudication": agreement,
        "adjudicated_pairs": len(disagreements),
        "answerable_queries": len(answerable),
        "common_queries": len(common),
        "negative_candidates": 16,
        "precision_at_5_ceiling_common": ceiling,
        "summary": summaries,
        "excluded": excluded,
        "bootstrap": {"unit": "declared family", "draws": 20000, "seed": 20261204},
        "paired_tests": "exact <=16 families; otherwise 100000 Monte Carlo sign flips with plus-one p correction",
        "negative_absence_in_whole_corpus_confirmed": False,
        "generation_abstention_or_citation_precision_measured": False,
        "test_parameters_changed": False,
    }
    save(output / "results.json", result)
    save(
        output / "qrels.json",
        {
            "snapshot": config["snapshot"],
            "split": "test",
            "annotation_origin": args.origin,
            "judgments": [
                {"query_id": qid, "chunk_id": cid, "grade": grade}
                for qid, rel in qrels.items()
                for cid, grade in rel.items()
            ],
            "input_labels_A": str(args.a),
            "input_labels_B": str(args.b),
            "adjudications": str(args.adjudications) if args.adjudications else None,
        },
    )
    lines = [
        "# Comparación final del test",
        "",
        f"Origen declarado de etiquetas: {args.origin}. Comparación común: {len(common)} consultas respondibles.",
        "",
        "| Método | P@5 | R@5 | Hit@5 | MRR@10 | MAP@10 | nDCG@10 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for method in METHODS:
        values = {
            r["metric"]: r["mean"]
            for r in summaries
            if r["scope"] == "common" and r["method"] == method
        }
        lines.append(
            "| "
            + method
            + " | "
            + " | ".join(f"{values[m]:.4f}" for m in METRICS)
            + " |"
        )
    lines += [
        "",
        f"Techo P@5 con relevantes conocidos: {ceiling:.5f}. No es techo del corpus completo.",
        "",
        f"Kappa ponderado antes de adjudicación: {agreement['linear_weighted_kappa']}; {agreement['paired_chunks']} pares en {agreement['double_annotated_questions']} preguntas. La independencia debe conservar su declaración de proceso.",
        "",
        "IC, contrastes, Holm, efectos y resultados por estrato se guardan en los CSV. Son condicionales a juicios/familias observados; las negativas se informan aparte. No se midió abstención ni precisión de citas del generador.",
        "",
        "La latencia/costo recogidos están en ../latency-cost-summary.json y no equivalen a latencia de Supabase desplegado. No se ajustaron parámetros con este test.",
    ]
    if args.origin == "assistant_proposed":
        lines.insert(
            2,
            "**Evaluación exploratoria con propuestas del asistente: no resuelve validación humana ni independencia del juez.**",
        )
    (output / "README.md").write_text("\n".join(lines) + "\n")
    print(
        json.dumps(
            {
                "status": result["status"],
                "common_queries": len(common),
                "report": str(output / "README.md"),
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, KeyError, OSError) as exc:
        print("Analysis stopped:", str(exc), file=sys.stderr)
        raise SystemExit(2)
