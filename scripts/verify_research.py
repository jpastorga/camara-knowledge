"""Verify published artifacts and replay archived metrics without provider calls."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

METRICS = (
    "precision_at_5",
    "recall_at_5",
    "hit_rate_at_5",
    "mrr_at_10",
    "map_at_10",
    "ndcg_at_10",
)
MUTABLE_DOCUMENTATION = {".gitignore", "README.md", "evaluation/README.md"}
CONDITIONS = {
    "original-es": "selected-2026-11-29",
    "translated-en": "selected-2026-11-29-en",
    "stopwords-off": "selected-2026-11-29-stopwords-v4/without_stopword_filter",
    "stopwords-on": "selected-2026-11-29-stopwords-v4/with_stopword_filter",
}


def check_hashes(root: Path, expected: dict[str, str]) -> dict:
    """Navigation docs may evolve; frozen research files must match publication."""
    root = root.resolve()
    checked, failures, changed_documentation = 0, [], []
    for name, digest in expected.items():
        path = (root / name).resolve()
        if Path(name).is_absolute() or not path.is_relative_to(root):
            failures.append(f"Invalid manifest path: {name}")
            continue
        if not path.is_file():
            failures.append(f"Missing published file: {name}")
            continue
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if name in MUTABLE_DOCUMENTATION:
            if actual != digest:
                changed_documentation.append(name)
            continue
        checked += 1
        if actual != digest:
            failures.append(f"Publication hash mismatch: {name}")
    return {
        "frozen_files_checked": checked,
        "changed_navigation_files": changed_documentation,
        "failures": failures,
    }


def compare_reports(actual: dict, expected: dict) -> list[str]:
    """Check every metric per query and in macro means, including N/A values."""
    failures = []
    if actual["snapshot"] != expected["snapshot"]:
        failures.append("Snapshot mismatch")
    for section, fields in (
        ("summary", ("method",)),
        ("per_query", ("query_id", "method")),
        ("no_answer", ("query_id", "method")),
    ):
        tables = []
        for report in (actual, expected):
            table = {}
            for row in report[section]:
                key = tuple(row[field] for field in fields)
                if key in table:
                    failures.append(f"Duplicate {section} key: {key}")
                table[key] = row
            tables.append(table)
        left, right = tables
        if left.keys() != right.keys():
            failures.append(f"Different {section} query/method coverage")
        for key in sorted(left.keys() & right.keys()):
            if (
                section == "summary"
                and left[key]["evaluated_queries"] != right[key]["evaluated_queries"]
            ):
                failures.append(f"Different query denominator: {key}")
            for metric in METRICS:
                a, b = left[key][metric], right[key][metric]
                if a is None or b is None:
                    equal = a is None and b is None
                else:
                    equal = (
                        type(a) in (int, float)
                        and type(b) in (int, float)
                        and math.isfinite(a)
                        and math.isfinite(b)
                        and math.isclose(a, b, rel_tol=0, abs_tol=1e-12)
                    )
                if not equal:
                    failures.append(f"Metric mismatch: {section}/{key}/{metric}")
    return failures


def verify(root: Path) -> dict:
    manifest = json.loads((root / "evaluation/publication-manifest.json").read_text())
    report = {
        "status": "failed",
        "scope": "artifact integrity and archived metric reproduction",
        "not_validated": [
            "Independent human relevance judgments or annotation agreement",
            "Generalization to a sealed test set",
            "Live retrieval, generation, provider credentials or deployed RLS",
        ],
        "publication_commit": "ac38f0cb9c7f7283b2c36db1566fd39796c57605",
        "integrity": check_hashes(root, manifest["files_sha256"]),
        "conditions": [],
        "failures": [],
    }
    report["failures"].extend(report["integrity"]["failures"])
    if report["failures"]:
        return report

    # Lazy import keeps hash-only failures independent of optional Python packages.
    from .recompute_evaluation import recompute

    for condition, source in CONDITIONS.items():
        actual = recompute(root / "evaluation" / source)
        expected = json.loads(
            (
                root / "evaluation/six-metrics-2026-11-30" / condition / "metrics.json"
            ).read_text()
        )
        failures = compare_reports(actual, expected)
        report["failures"].extend(f"{condition}: {message}" for message in failures)
        report["conditions"].append(
            {
                "name": condition,
                "answerable_method_query_pairs": len(actual["per_query"]),
                "no_answer_method_query_pairs": len(actual["no_answer"]),
                "summary": actual["summary"],
            }
        )
    report["archived_method_query_pairs_checked"] = sum(
        row["answerable_method_query_pairs"] + row["no_answer_method_query_pairs"]
        for row in report["conditions"]
    )
    report["status"] = "passed" if not report["failures"] else "failed"
    return report


def main() -> int:
    try:
        report = verify(Path(__file__).resolve().parents[1])
    except (OSError, ValueError, KeyError, ImportError) as error:
        report = {"status": "failed", "error": str(error)}
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
