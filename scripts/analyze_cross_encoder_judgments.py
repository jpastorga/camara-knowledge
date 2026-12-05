"""Recompute all five methods with supplementary judgments, preserving frozen runs."""

from __future__ import annotations

import argparse
import csv
from datetime import datetime
import json
from pathlib import Path
import shutil

from scripts import evaluate_cross_encoder as study

BASE = study.ROOT / "evaluation/cross-encoder-dev"
SOURCE_FILES = (
    *study.INPUTS,
    BASE / "publication-manifest.json",
    BASE / "records.json",
    BASE / "protocol.json",
    Path(__file__),
)
EDITABLE = {"grade", "annotator", "reviewed_at", "comment"}


def csv_rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def merge_judgments(path):
    template = csv_rows(BASE / "annotation-packet/judgments.csv")
    expected = {(r["query_id"], r["chunk_id"]): r for r in template}
    additions = csv_rows(path)
    keys = [(r["query_id"], r["chunk_id"]) for r in additions]
    if len(set(keys)) != len(keys) or set(keys) != set(expected):
        raise ValueError("Supplementary pair membership changed or incomplete")
    merged = study.labels()
    queries = {q["id"]: q for q in study.inputs()[0]}
    for key, row in zip(keys, additions):
        original = expected[key]
        if set(row) != set(original) or any(
            row[k] != original[k] for k in original if k not in EDITABLE
        ):
            raise ValueError("Supplementary question/document metadata changed")
        if row["grade"] not in ("0", "1", "2") or not row["annotator"].strip():
            raise ValueError("Missing annotator or invalid grade")
        date = datetime.fromisoformat(row["reviewed_at"])
        if date.utcoffset() is None:
            raise ValueError("Judgment timestamp requires timezone")
        qid, cid = key
        if cid in merged.get(qid, {}):
            raise ValueError("Refusing to replace an existing judgment")
        grade = int(row["grade"])
        if grade > 0 and not queries[qid]["answerability_proposal"]:
            raise ValueError(
                "Positive grade for proposed negative requires answerability review"
            )
        merged.setdefault(qid, {})[cid] = grade
    return merged, additions


def calculate(directory):
    merged, additions = merge_judgments(directory / "judgments.csv")
    process = study.read(directory / "annotation-process.json")
    if process["completed_pairs"] != len(additions) or process["grade_counts"] != {
        str(g): sum(r["grade"] == str(g) for r in additions) for g in (0, 1, 2)
    }:
        raise ValueError("Annotation process/counts mismatch")
    queries, runs, _ = study.inputs()
    raw = study.read(BASE / "records.json")
    summary, rows, missing = study.analyze(queries, runs, merged, raw["records"])
    if missing or not summary["full_sample_comparison_available"]:
        raise ValueError("Supplementary judgments do not complete the comparison")
    summary.update(
        model=study.read(BASE / "protocol.json")["model"],
        warmups=raw["warmups"],
        judged_pairs=sum(len(x) for x in merged.values()),
        positive_pairs=sum(g > 0 for x in merged.values() for g in x.values()),
        supplementary_pairs=len(additions),
        supplementary_grade_counts=process["grade_counts"],
        annotation_process=process,
        interpretation="Descriptive development comparison on all 32 answerable needs with the expanded known-relevance pool. Seven supplementary judgments were supplied by one user in conversation; no independent double annotation or new kappa. Initial frozen judgments/rankings are unchanged. Unknown documents outside the pool remain unjudged. No significance or generalization established; original 31-query intervals do not apply.",
    )
    return summary, rows


def execute(output, judgments=None, process=None, verify=False):
    # Independent integrity gate for original rankings and incomplete-pool analysis.
    study.report(BASE, verify=True)
    if verify:
        manifest = study.read(output / "publication-manifest.json")
        actual = {
            str(p.relative_to(output))
            for p in output.rglob("*")
            if p.is_file() and p.name != "publication-manifest.json"
        }
        if actual != set(manifest["files_sha256"]):
            raise ValueError("Analysis file membership changed")
        for root, mapping in [
            (output, manifest["files_sha256"]),
            (study.ROOT, manifest["input_sha256"]),
        ]:
            for name, expected in mapping.items():
                path = (root / name).resolve()
                if (
                    not path.is_relative_to(root.resolve())
                    or study.sha(path) != expected
                ):
                    raise ValueError("Analysis artifact/input changed: " + name)
        summary, rows = calculate(output)
        expected_rows = [
            {k: "" if v is None else str(v) for k, v in row.items()} for row in rows
        ]
        if (
            study.read(output / "summary.json") != summary
            or csv_rows(output / "per-query.csv") != expected_rows
        ):
            raise ValueError("Expanded-pool metric drift")
        print(
            json.dumps(
                {
                    "status": "passed",
                    "answerable_queries": 32,
                    "methods": 5,
                    "judged_pairs": summary["judged_pairs"],
                    "models_called": False,
                },
                indent=2,
            )
        )
        return
    if output.exists() or judgments is None or process is None:
        raise ValueError("Choose a new output and supply judgments/process")
    # Validate before creating any output; the frozen source is never edited.
    merge_judgments(judgments)
    output.mkdir(parents=True)
    shutil.copy2(judgments, output / "judgments.csv")
    shutil.copy2(process, output / "annotation-process.json")
    summary, rows = calculate(output)
    study.save(output / "summary.json", summary)
    with (output / "per-query.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    study.save(
        output / "publication-manifest.json",
        {
            "schema_version": 1,
            "files_sha256": {
                p.name: study.sha(p) for p in sorted(output.iterdir()) if p.is_file()
            },
            "input_sha256": {
                str(p.relative_to(study.ROOT)): study.sha(p) for p in SOURCE_FILES
            },
        },
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--judgments", type=Path)
    parser.add_argument("--process", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    execute(args.output.resolve(), args.judgments, args.process, args.verify)


if __name__ == "__main__":
    main()
