"""Credential-free review of the published prospective study.

Recorded experiment sources are preserved byte-for-byte. This entry point maps
original artifact names to their curated publication and never calls providers.
"""

from __future__ import annotations
import argparse
import csv
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from scripts.camara.metrics import metrics  # noqa: E402

PRIVACY_REDACTIONS = {
    "artifacts/prospective-study-2026-12-04/annotation-authorship-correction.json": [
        "user_confirmation"
    ],
    "artifacts/prospective-study-2026-12-04/annotation-independence-confirmation.json": [
        "user_confirmation",
        "question_confirmed",
    ],
}


def raw(path):
    data = path.read_bytes()
    return gzip.decompress(data) if path.suffix == ".gz" else data


def data(path):
    return json.loads(raw(path))


def rows(path):
    return list(csv.DictReader(io.StringIO(raw(path).decode("utf-8-sig"))))


def digest(value):
    return hashlib.sha256(value).hexdigest()


def safe_path(relative):
    path = (ROOT / relative).resolve()
    if not path.is_relative_to(ROOT) or Path(relative).is_absolute():
        raise ValueError("Path outside checkout")
    return path


def resolve_original(relative):
    mapping = data(HERE / "source-map.json")["original_artifacts"]
    if relative in mapping:
        return safe_path(mapping[relative]["published_path"])
    return safe_path(relative)


def verify_source_bytes(original, mapping, encoded, expected_original=None):
    if digest(encoded) != mapping["published_sha256"]:
        raise ValueError("Published byte mismatch: " + original)
    if (
        expected_original is not None
        and mapping["original_sha256"] != expected_original
    ):
        raise ValueError("Frozen source identity mismatch: " + original)
    encoding = mapping["encoding"]
    if encoding == "redacted-json":
        fields = mapping["redacted_fields"]
        if original not in PRIVACY_REDACTIONS or fields != PRIVACY_REDACTIONS[original]:
            raise ValueError("Unauthorized redaction scope: " + original)
        record = json.loads(encoded)
        retained = {key: value for key, value in record.items() if key not in fields}
        canonical = json.dumps(
            retained, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
        if digest(canonical) != mapping["retained_fields_sha256"]:
            raise ValueError("Non-private source fields changed: " + original)
        # The original byte hash remains a historical reference, not a claim that
        # the removed private text can be independently verified from this copy.
    elif encoding in ("plain", "gzip"):
        decoded = gzip.decompress(encoded) if encoding == "gzip" else encoded
        if digest(decoded) != mapping["original_sha256"]:
            raise ValueError("Published/source byte mismatch: " + original)
    else:
        raise ValueError("Unknown source encoding: " + original)


def load_recorded(name, relative):
    spec = importlib.util.spec_from_file_location(
        name, HERE / "recorded-code" / relative
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_close(actual, expected, label):
    if actual is None or expected is None:
        if actual is not expected:
            raise ValueError(label + ": N/A mismatch")
    elif abs(float(actual) - float(expected)) > 1e-12:
        raise ValueError(label + ": numeric drift")


def verify_frozen_test():
    config = data(HERE / "test/selected-config.json")
    freeze = data(HERE / "test/freeze-manifest.json")
    for relative, expected in freeze["frozen_files"].items():
        if digest(raw(HERE / "test" / relative)) != expected:
            raise ValueError("Frozen test input changed: " + relative)
    source_map = data(HERE / "source-map.json")["original_artifacts"]
    for relative, expected in {
        **config["code_sha256"],
        **config["calibration_inputs_sha256"],
    }.items():
        if relative in source_map:
            verify_source_bytes(
                relative,
                source_map[relative],
                resolve_original(relative).read_bytes(),
                expected,
            )
        elif digest(raw(resolve_original(relative))) != expected:
            raise ValueError("Frozen code/dev input changed: " + relative)
    corpus = resolve_original("artifacts/prospective-study-2026-12-04/corpus.json")
    if digest(raw(corpus)) != config["corpus_sha256"]:
        raise ValueError("Corpus mismatch")
    qs = data(HERE / "test/test-queries.json")["queries"]
    runs = data(HERE / "test/runs.json.gz")
    if len(qs) != 72 or sum(q["answerability_proposal"] for q in qs) != 56:
        raise ValueError("Changed test membership")
    if any(q["split"] != "test" or q["test_eligible"] is False for q in qs):
        raise ValueError("Excluded/dev query in test")
    if set(runs["records"]) != {q["id"] for q in qs}:
        raise ValueError("Incomplete test runs")
    for key, path in [
        ("config_sha256", "selected-config.json"),
        ("queries_sha256", "test-queries.json"),
        ("freeze_sha256", "freeze-manifest.json"),
    ]:
        if runs["identity"][key] != digest(raw(HERE / "test" / path)):
            raise ValueError("Test run identity mismatch")
    # No vectors are necessary to verify recorded rankings. Their frozen fingerprints
    # are published, but the embedding cache itself remains outside Git.
    return config, qs


def recompute_dev():
    stats = load_recorded("published_dev_statistics", "annotation-analysis/analyze.py")
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for slot in ["A", "B"]:
            for kind in ["labels", "template"]:
                (root / f"{kind}-{slot}.csv").write_bytes(
                    raw(HERE / "dev" / f"{kind}-{slot}.csv.gz")
                )
        a = stats.load_form(root / "labels-A.csv", root / "template-A.csv")
        b = stats.load_form(root / "labels-B.csv", root / "template-B.csv")
    qs = {q["id"]: q for q in data(HERE / "queries.json")["queries"]}
    runs = data(HERE / "dev/runs.json.gz")["records"]
    rels = {qid: {} for qid in runs}
    for (qid, cid), row in a.items():
        rels[qid][cid] = row["grade"]
    answerable = [qid for qid in rels if qs[qid]["answerability_proposal"]]
    common = [qid for qid in answerable if runs[qid]["rerank"]["applied"]]
    if len(answerable) != 32 or len(common) != 31:
        raise ValueError("Changed development denominator")
    computed = {}
    for qid in answerable:
        for method in ["bm25", "semantic", "hybrid", "rerank"]:
            if method == "rerank" and not runs[qid]["rerank"]["applied"]:
                continue
            ranking = (
                runs[qid][method]["ranking"]
                if method == "rerank"
                else runs[qid][method]
            )
            score = metrics([x["id"] for x in ranking[:10]], rels[qid])
            if any(v is None for v in score.values()):
                raise ValueError("Incomplete development judgments")
            computed[qid, method] = score
    report = data(HERE / "dev/results.json")
    summary = report["summary"]
    for row in summary:
        ids = (
            common
            if row["scope"] == "common"
            else [qid for qid in answerable if (qid, row["method"]) in computed]
        )
        values = [computed[qid, row["method"]][row["metric"]] for qid in ids]
        mean = sum(values) / len(values)
        families = [qs[qid]["family_id"] for qid in ids]
        low, high = stats.interval(values, families)
        if row["queries"] != len(ids):
            raise ValueError("Changed summary denominator")
        for key, value in [("mean", mean), ("ci95_low", low), ("ci95_high", high)]:
            check_close(value, row[key], key)
    for expected in rows(HERE / "dev/per-query.csv"):
        for metric, value in computed[expected["query_id"], expected["method"]].items():
            check_close(value, expected[metric], "per-query " + metric)
    keys = sorted(b)
    agreement = stats.weighted_kappa(
        [a[k]["grade"] for k in keys], [b[k]["grade"] for k in keys]
    )
    check_close(
        agreement["linear_weighted_kappa"],
        report["agreement"]["linear_weighted_kappa"],
        "kappa",
    )
    if (
        agreement["confusion_matrix_A_rows_B_columns"]
        != report["agreement"]["confusion_matrix_A_rows_B_columns"]
    ):
        raise ValueError("Changed confusion matrix")
    # Recompute all 12 standalone BM25 and 36 hybrid calibration cells, no model calls.
    grid = {}
    for qid in answerable:
        for v in runs[qid]["grid"]:
            for method in ["bm25", "hybrid"]:
                if method == "bm25" and v["rrf_k"] != 10:
                    continue
                key = (
                    method,
                    float(v["k1"]),
                    float(v["b"]),
                    None if method == "bm25" else int(v["rrf_k"]),
                )
                score = metrics([x["id"] for x in v[method][:10]], rels[qid])
                if any(x is None for x in score.values()):
                    raise ValueError("Incomplete grid judgments")
                grid.setdefault(key, []).append(score)
    for expected in rows(HERE / "dev/parameter-grid.csv"):
        key = (
            expected["method"],
            float(expected["k1"]),
            float(expected["b"]),
            int(expected["rrf_k"]) if expected["rrf_k"] else None,
        )
        scores = grid[key]
        if len(scores) != int(expected["queries"]):
            raise ValueError("Changed grid denominator")
        for metric in scores[0]:
            check_close(
                sum(s[metric] for s in scores) / len(scores),
                expected[metric],
                "grid " + metric,
            )
    return {
        "answerable_dev": 32,
        "common_four_methods": 31,
        "paired_labels": len(keys),
        "weighted_kappa": agreement["linear_weighted_kappa"],
        "reproduced_method_query_pairs": len(computed),
        "reproduced_grid_cells": len(grid),
        "six_metrics_and_confidence_intervals_reproduced": True,
    }


def verify():
    manifest = data(HERE / "publication-manifest.json")
    for relative, expected in manifest["files"].items():
        if digest((HERE / relative).read_bytes()) != expected:
            raise ValueError("Publication changed: " + relative)
    for relative, expected in manifest["external_inputs"].items():
        if digest(safe_path(relative).read_bytes()) != expected:
            raise ValueError("Shared input changed: " + relative)
    source_map = data(HERE / "source-map.json")
    for original, mapping in source_map["original_artifacts"].items():
        path = safe_path(mapping["published_path"])
        verify_source_bytes(original, mapping, path.read_bytes())
    config, qs = verify_frozen_test()
    source_queries = data(HERE / "queries.json")["queries"]
    dev = {q["id"] for q in source_queries if q["split"] == "dev"}
    if dev & {q["id"] for q in qs}:
        raise ValueError("Test overlaps development")
    for slot in ["A", "B"]:
        template = rows(HERE / "test" / f"template-{slot}.csv.gz")
        if any(r["grade"] or r["annotator"] or r["reviewed_at"] for r in template):
            raise ValueError("Published test template contains judgments")
    reproduced = recompute_dev()
    return {
        "status": "passed",
        "published_files_checked": len(manifest["files"]),
        "source_artifacts_checked": len(source_map["original_artifacts"]),
        "privacy_redacted_records": [
            original
            for original, mapping in source_map["original_artifacts"].items()
            if mapping["encoding"] == "redacted-json"
        ],
        **reproduced,
        "frozen_test_queries": len(qs),
        "test_metrics_available": False,
        "models_called": False,
        "claims_not_established": [
            "Original private quotations in the two redacted declaration records",
            "Test relevance metrics or test annotation agreement",
            "Exhaustive relevance or judge calibration",
            "Deployment latency, deployment security, or full monetary cost",
        ],
    }


def materialize_annotations(destination):
    if destination.exists():
        raise ValueError("Output already exists; refusing to overwrite human work")
    destination.mkdir(parents=True)
    by = {
        c["id"]: c
        for c in data(ROOT / "artifacts/evaluation/selected-2026-11-29/corpus.json")
    }
    for slot in ["A", "B"]:
        target = destination / f"anotador-{slot}"
        (target / "chunks").mkdir(parents=True)
        (target / "questions").mkdir()
        template = rows(HERE / "test" / f"template-{slot}.csv.gz")
        (target / f"anotaciones-{slot}-test.csv").write_bytes(
            raw(HERE / "test" / f"template-{slot}.csv.gz")
        )
        groups = {}
        for row in template:
            groups.setdefault(row["query_id"], []).append(row)
        for qid, members in groups.items():
            text = [
                "# " + members[0]["question_es"],
                "",
                "Grade: 0 irrelevant; 1 partial; 2 direct. Blank means unjudged. Work independently; do not inspect rankings or reference answers.",
                "",
            ]
            for row in members:
                c = by[row["chunk_id"]]
                (target / row["chunk_file"]).write_text(c["content"])
                text.extend(
                    [
                        "## " + c["id"],
                        "",
                        c["title"],
                        "",
                        c["source_url"],
                        "",
                        "```yaml",
                        c["content"].rstrip(),
                        "```",
                        "",
                    ]
                )
            (target / "questions" / (qid + ".md")).write_text("\n".join(text))
        (target / "README.md").write_text(
            "Fill grade, annotator and reviewed_at with timezone in the CSV. Preserve original labels before discussing disagreements. Share only this packet with its annotator, not the publication directory. A covers all 72 needs; B covers 16. See the publication annotation policy for the 0/1/2 rubric.\n"
        )
    return {
        "output": str(destination),
        "A_pairs": 3201,
        "B_pairs": 782,
        "existing_work_overwritten": False,
    }


def analyze_test(args):
    # Bind preserved analytical code to a temporary layout, retaining original bytes.
    # No collectors, embeddings, credentials or private caches are used.
    config, queries = verify_frozen_test()
    sys.path.insert(0, str(HERE / "recorded-code/test-frozen-2026-12-04"))
    module = load_recorded(
        "published_test_analysis", "test-frozen-2026-12-04/analyze_test.py"
    )
    with tempfile.TemporaryDirectory() as directory:
        study = Path(directory)
        test = study / "test"
        (test / "templates").mkdir(parents=True)
        for name in ["selected-config.json", "freeze-manifest.json"]:
            (test / name).write_bytes(raw(HERE / "test" / name))
        (test / "test-runs.json").write_bytes(raw(HERE / "test/runs.json.gz"))
        for slot in ["A", "B"]:
            (test / "templates" / f"anotaciones-{slot}-test.csv").write_bytes(
                raw(HERE / "test" / f"template-{slot}.csv.gz")
            )
        (study / "queries-prepared.csv").write_bytes(
            (HERE / "queries.csv").read_bytes()
        )
        module.OUT = test
        module.STUDY = study
        module.load_frozen = lambda: (config, queries)
        argv = sys.argv
        sys.argv = [
            "analyze_test",
            "--a",
            str(args.a.resolve()),
            "--b",
            str(args.b.resolve()),
            "--output",
            str(args.output.resolve()),
            "--origin",
            args.origin,
        ]
        if args.adjudications:
            sys.argv.extend(["--adjudications", str(args.adjudications.resolve())])
        try:
            return module.main()
        finally:
            sys.argv = argv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("verify")
    commands.add_parser("recompute-dev")
    export = commands.add_parser("materialize-annotations")
    export.add_argument("--output", type=Path, required=True)
    analyze = commands.add_parser("analyze-test")
    analyze.add_argument("--a", type=Path, required=True)
    analyze.add_argument("--b", type=Path, required=True)
    analyze.add_argument("--output", type=Path, required=True)
    analyze.add_argument("--adjudications", type=Path)
    analyze.add_argument(
        "--origin", choices=["human", "assistant_proposed"], default="human"
    )
    args = parser.parse_args()
    if args.command == "analyze-test":
        return analyze_test(args)
    result = (
        verify()
        if args.command == "verify"
        else recompute_dev()
        if args.command == "recompute-dev"
        else materialize_annotations(args.output)
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, KeyError, OSError) as exc:
        print("Review stopped:", str(exc), file=sys.stderr)
        raise SystemExit(2)
