"""Validate completed annotation forms and analyze development only, offline."""

from __future__ import annotations
from collections import defaultdict
from datetime import datetime, timezone
import csv
import hashlib
from itertools import combinations, product
import json
import math
from pathlib import Path
import sys
import numpy as np

OUT = Path(__file__).resolve().parent
STUDY = OUT.parent
ROOT = STUDY.parents[1]
sys.path.insert(0, str(ROOT))
from scripts.camara.metrics import metrics  # noqa: E402

METRICS = (
    "precision_at_5",
    "recall_at_5",
    "hit_rate_at_5",
    "mrr",
    "map_at_10",
    "ndcg_at_10",
)
METHODS = ("bm25", "semantic", "hybrid", "rerank")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )


def write_csv(path, rows):
    if not rows:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def load_form(path, template_path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    with template_path.open(encoding="utf-8-sig", newline="") as stream:
        template = list(csv.DictReader(stream))
    expected = {(r["query_id"], r["chunk_id"]): r for r in template}
    result = {}
    for row in rows:
        key = (row["query_id"], row["chunk_id"])
        if key not in expected or key in result:
            raise ValueError("Unknown or duplicate annotation pair")
        for k, v in expected[key].items():
            if (
                k not in {"grade", "annotator", "reviewed_at", "comment"}
                and row[k] != v
            ):
                raise ValueError("Annotation evidence metadata changed: " + k)
        if row["grade"] not in {"0", "1", "2"}:
            raise ValueError("Missing or invalid grade")
        if not row["annotator"].strip():
            raise ValueError("Missing annotator")
        date = datetime.fromisoformat(row["reviewed_at"].replace("Z", "+00:00"))
        if date.tzinfo is None:
            raise ValueError("Annotation date needs timezone")
        result[key] = {**row, "grade": int(row["grade"])}
    if result.keys() != expected.keys():
        raise ValueError("Annotation form incomplete")
    return result


def weighted_kappa(a, b):
    if not a or len(a) != len(b):
        raise ValueError("Mismatched paired annotations")
    table = np.zeros((3, 3), dtype=int)
    for x, y in zip(a, b):
        if (
            type(x) is not int
            or type(y) is not int
            or x not in (0, 1, 2)
            or y not in (0, 1, 2)
        ):
            raise ValueError("Invalid paired grade")
        table[x, y] += 1
    weights = 1 - np.abs(np.arange(3)[:, None] - np.arange(3)[None, :]) / 2
    observed = float(np.sum(weights * table) / len(a))
    marginal = np.outer(table.sum(axis=1), table.sum(axis=0)) / len(a) ** 2
    expected = float(np.sum(weights * marginal))
    kappa = (
        (observed - expected) / (1 - expected)
        if not math.isclose(expected, 1)
        else None
    )
    return {
        "linear_weighted_kappa": kappa,
        "exact_agreement": float(np.trace(table) / len(a)),
        "weighted_agreement": observed,
        "expected_weighted_agreement": expected,
        "confusion_matrix_A_rows_B_columns": table.tolist(),
        "paired_chunks": len(a),
    }


def interval(values, families, seed=20261204):
    names = sorted(set(families))
    totals = np.array(
        [sum(x for x, f in zip(values, families) if f == name) for name in names]
    )
    counts = np.array([families.count(name) for name in names])
    rng = np.random.default_rng(seed)
    sampled = rng.integers(0, len(names), size=(20000, len(names)))
    estimates = totals[sampled].sum(axis=1) / counts[sampled].sum(axis=1)
    low, high = np.percentile(estimates, [2.5, 97.5])
    return float(low), float(high)


def paired_p(diffs, families):
    names = sorted(set(families))
    totals = [sum(x for x, f in zip(diffs, families) if f == name) for name in names]
    observed = abs(sum(diffs))
    extreme = 0
    total = 0
    for signs in product((-1, 1), repeat=len(names)):
        total += 1
        extreme += abs(sum(s * v for s, v in zip(signs, totals))) >= observed - 1e-12
    return extreme / total


def holm(pvalues):
    order = sorted(range(len(pvalues)), key=lambda i: pvalues[i])
    out = [0.0] * len(order)
    previous = 0
    for position, index in enumerate(order):
        previous = max(previous, min(1, pvalues[index] * (len(order) - position)))
        out[index] = previous
    return out


def main():
    if (OUT / "results.json").exists():
        raise ValueError("Analysis exists; use a new folder for a different label set")
    correction = json.loads(
        (STUDY / "annotation-authorship-correction.json").read_text()
    )
    assert correction["annotation_origin"] == "human_as_declared_by_user"
    ap = STUDY / "anotador-A/anotaciones-A-completado.csv"
    bp = STUDY / "anotador-B/anotaciones-B-completado.csv"
    a = load_form(ap, STUDY / "annotation-dev/annotator-A.csv")
    b = load_form(bp, STUDY / "annotation-dev/annotator-B.csv")
    assert {x["annotator"] for x in a.values()} == {"humano-A"} and {
        x["annotator"] for x in b.values()
    } == {"humano-B"}
    assert b.keys() <= a.keys()
    common = sorted(b)
    agreement = weighted_kappa(
        [a[k]["grade"] for k in common], [b[k]["grade"] for k in common]
    )
    agreement["double_annotated_questions"] = len({k[0] for k in common})
    agreement["annotation_origin"] = "human_as_declared_by_user"
    agreement["independent_blind_annotation"] = correction[
        "independent_blind_annotation"
    ]
    agreement["all_shared_fields_except_annotator_equal"] = all(
        all(a[k][f] == b[k][f] for f in a[k] if f != "annotator") for k in common
    )
    disagreements = [
        {
            "query_id": k[0],
            "chunk_id": k[1],
            "grade_A": a[k]["grade"],
            "grade_B": b[k]["grade"],
        }
        for k in common
        if a[k]["grade"] != b[k]["grade"]
    ]
    agreement["disagreements"] = len(disagreements)
    save(OUT / "agreement.json", agreement)
    write_csv(OUT / "disagreements.csv", disagreements)
    q = {
        x["id"]: x for x in json.loads((STUDY / "queries.json").read_text())["queries"]
    }
    runs = json.loads((STUDY / "dev-runs.json").read_text())["records"]
    qrels = defaultdict(dict)
    for (qid, cid), r in a.items():
        qrels[qid][cid] = r["grade"]
    assert set(qrels) == set(runs) and all(q[k]["split"] == "dev" for k in qrels)
    answerable = [k for k in qrels if q[k]["answerability_proposal"]]
    unresolved = [k for k in answerable if not any(x > 0 for x in qrels[k].values())]
    if unresolved:
        raise ValueError(
            "Answerable queries with no known positive: " + str(unresolved)
        )
    common_ids = [k for k in answerable if runs[k]["rerank"]["applied"]]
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
            values = metrics([r["id"] for r in ranking[:10]], qrels[qid])
            if any(v is None for v in values.values()):
                raise ValueError("Incomplete ranking judgments")
            per_query.append(
                {
                    "query_id": qid,
                    "row": q[qid]["row"],
                    "family_id": q[qid]["family_id"],
                    "method": method,
                    "in_common_set": qid in common_ids,
                    **values,
                }
            )
    summary = []
    for scope in ["available", "common"]:
        for method in METHODS:
            values = [
                r
                for r in per_query
                if r["method"] == method
                and (scope == "available" or r["in_common_set"])
            ]
            families = [r["family_id"] for r in values]
            for metric in METRICS:
                vals = [r[metric] for r in values]
                low, high = interval(vals, families)
                summary.append(
                    {
                        "scope": scope,
                        "method": method,
                        "metric": metric,
                        "queries": len(vals),
                        "families": len(set(families)),
                        "mean": sum(vals) / len(vals),
                        "ci95_low": low,
                        "ci95_high": high,
                    }
                )
    # Paired contrasts use the same queries for all four methods.
    lookup = {(r["query_id"], r["method"]): r for r in per_query}
    comparisons = []
    families = [q[k]["family_id"] for k in common_ids]
    for metric in METRICS:
        batch = []
        for left, right in combinations(METHODS, 2):
            diffs = [
                lookup[k, right][metric] - lookup[k, left][metric] for k in common_ids
            ]
            low, high = interval(diffs, families)
            batch.append(
                {
                    "metric": metric,
                    "method_A": left,
                    "method_B": right,
                    "queries": len(common_ids),
                    "families": len(set(families)),
                    "mean_delta_B_minus_A": sum(diffs) / len(diffs),
                    "ci95_delta_low": low,
                    "ci95_delta_high": high,
                    "p_exact_two_sided_family_sign_flip": paired_p(diffs, families),
                    "p_holm_six_pairs": 0.0,
                    "p_holm_all_36": 0.0,
                    "B_wins": sum(x > 1e-12 for x in diffs),
                    "ties": sum(abs(x) <= 1e-12 for x in diffs),
                    "B_losses": sum(x < -1e-12 for x in diffs),
                }
            )
        for row, adjusted in zip(
            batch, holm([r["p_exact_two_sided_family_sign_flip"] for r in batch])
        ):
            row["p_holm_six_pairs"] = adjusted
        comparisons.extend(batch)
    for row, adjusted in zip(
        comparisons,
        holm([r["p_exact_two_sided_family_sign_flip"] for r in comparisons]),
    ):
        row["p_holm_all_36"] = adjusted
    grid = []
    grid_details = []
    for method in ["bm25", "hybrid"]:
        cells = defaultdict(list)
        for qid in answerable:
            for variant in runs[qid]["grid"]:
                if method == "bm25" and variant["rrf_k"] != 10:
                    continue
                key = (
                    variant["k1"],
                    variant["b"],
                    None if method == "bm25" else variant["rrf_k"],
                )
                vals = metrics([x["id"] for x in variant[method][:10]], qrels[qid])
                if any(v is None for v in vals.values()):
                    raise ValueError("Calibration pool misses a ranked chunk")
                cells[key].append(vals)
                grid_details.append(
                    {
                        "query_id": qid,
                        "method": method,
                        "k1": key[0],
                        "b": key[1],
                        "rrf_k": key[2],
                        **vals,
                    }
                )
        for key, vals in sorted(cells.items(), key=lambda item: str(item[0])):
            grid.append(
                {
                    "method": method,
                    "k1": key[0],
                    "b": key[1],
                    "rrf_k": key[2],
                    "queries": len(vals),
                    **{m: sum(v[m] for v in vals) / len(vals) for m in METRICS},
                }
            )
    # Retain maxima as development candidates; do not silently change the locked configuration.
    candidates = {}
    for method in ["bm25", "hybrid"]:
        cells = [r for r in grid if r["method"] == method]
        best = max(r["ndcg_at_10"] for r in cells)
        ties = [r for r in cells if math.isclose(r["ndcg_at_10"], best, abs_tol=1e-12)]
        candidates[method] = {
            "status": "development_candidate_not_applied_or_test_validated",
            "max_ndcg_at_10": best,
            "ties": ties,
        }
    coverage = []
    for qid in qrels:
        positives = sum(x > 0 for x in qrels[qid].values())
        coverage.append(
            {
                "query_id": qid,
                "row": q[qid]["row"],
                "family_id": q[qid]["family_id"],
                "proposed_answerable": q[qid]["answerability_proposal"],
                "judged_chunks": len(qrels[qid]),
                "known_positive_chunks": positives,
                "precision_at_5_ceiling": min(5, positives) / 5 if positives else None,
                "no_answer_in_whole_corpus_confirmed": False
                if not q[qid]["answerability_proposal"]
                else None,
            }
        )
    save(
        OUT / "qrels-A.json",
        {
            "snapshot": json.loads((STUDY / "queries.json").read_text())["snapshot"],
            "split": "dev",
            "annotation_origin": "human_as_declared_by_user",
            "author_correction": str(STUDY / "annotation-authorship-correction.json"),
            "judgments": [
                {
                    "query_id": qid,
                    "chunk_id": cid,
                    "grade": row["grade"],
                    "annotator": row["annotator"],
                    "reviewed_at": row["reviewed_at"],
                    "comment": row["comment"],
                }
                for (qid, cid), row in a.items()
            ],
            "no_answer_review": [],
        },
    )
    for name, values in [
        ("per-query.csv", per_query),
        ("means-confidence-intervals.csv", summary),
        ("paired-comparisons.csv", comparisons),
        ("parameter-grid.csv", grid),
        ("parameter-grid-per-query.csv", grid_details),
        ("coverage.csv", coverage),
        ("excluded-runs.csv", excluded),
    ]:
        write_csv(OUT / name, values)
    result = {
        "status": "development_analysis_not_held_out_test",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "input_sha256": {
            "A": sha(ap),
            "B": sha(bp),
            "queries": sha(STUDY / "queries.json"),
            "runs": sha(STUDY / "dev-runs.json"),
            "authorship_correction": sha(
                STUDY / "annotation-authorship-correction.json"
            ),
        },
        "agreement": agreement,
        "query_counts": {
            "dev_total": 40,
            "answerable": 32,
            "negative_candidates": 8,
            "common_four_methods": len(common_ids),
            "test_executed": 0,
        },
        "known_positive_pairs": sum(
            v > 0 for k in answerable for v in qrels[k].values()
        ),
        "precision_at_5_ceiling_all_answerable": sum(
            min(5, sum(v > 0 for v in qrels[k].values())) / 5 for k in answerable
        )
        / len(answerable),
        "precision_at_5_ceiling_common": sum(
            min(5, sum(v > 0 for v in qrels[k].values())) / 5 for k in common_ids
        )
        / len(common_ids),
        "agreement_is_independent_human_reliability_estimate": None,
        "statistics": {
            "bootstrap_draws": 20000,
            "seed": 20261204,
            "resampling_unit": "declared question family; means weighted per query",
            "permutation": "exact two-sided paired sign flip by family",
            "multiplicity": "Holm per six pairs within metric and conservative Holm over 36 pairs",
            "limitations": [
                "Development reused for calibration; no confirmatory superiority inference.",
                "Intervals condition on frozen qrels and declared families; do not cover label error or LLM variance.",
                "Blind independence of human annotation remains pending confirmation.",
                "Pool completeness does not imply exhaustive corpus relevance.",
            ],
        },
        "dev_parameter_candidates": candidates,
        "summary": summary,
        "excluded": excluded,
        "selected_configuration_applied": False,
        "test_execution_allowed": False,
    }
    save(OUT / "results.json", result)
    print(
        json.dumps(
            {
                "A_pairs": len(a),
                "B_pairs": len(b),
                "kappa": agreement["linear_weighted_kappa"],
                "disagreements": len(disagreements),
                "answerable": 32,
                "common_four_methods": len(common_ids),
                "grid_cells": len(grid),
                "test_executed": 0,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
