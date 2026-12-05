"""Offline integrity/readiness check. Never equates prepared data with valid qrels."""

from __future__ import annotations
import csv
import hashlib
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent


def main():
    bank = list(
        csv.DictReader(
            (OUT / "queries-prepared.csv").open(encoding="utf-8-sig", newline="")
        )
    )
    original = list(
        csv.DictReader(
            (OUT / "bank-human-reviewed-input.csv").open(
                encoding="utf-8-sig", newline=""
            )
        )
    )
    assert len(bank) == 120 and len({r["intent_id"] for r in bank}) == 120
    for new, old in zip(bank, original):
        for key in [
            "question_es",
            "reference_answer_es",
            "human_review_status",
            "human_reviewer",
            "human_review_date",
            "family_id",
            "split",
        ]:
            assert new[key] == old[key], key
        assert new["question_en"] and new["reference_answer_en"]
        assert new["corpus_snapshot_id"] == "cd6092c2-ccf0-592a-aeeb-12962fade770"
        assert all(new[k] == old[k] for k in old if k.startswith("assistant_"))
    corpus = json.loads((OUT / "corpus.json").read_text())
    by = {c["id"]: c for c in corpus}
    assert len(by) == 589
    for r in bank:
        assert r["split"] in ["dev", "test"]
        for cid in json.loads(r["source_chunks"]):
            assert (
                cid in by
                and by[cid]["api"] == r["api"]
                and by[cid]["version"] in json.loads(r["target_versions"])
            )
    families = {}
    for r in bank:
        families.setdefault(r["family_id"], set()).add(r["split"])
    assert all(len(s) == 1 for s in families.values())
    gaps = json.loads((OUT / "evidence-gaps.json").read_text())
    for g in gaps:
        r = bank[g["row"] - 1]
        assert r["test_eligible"] == "False" and r["exclusion_reason"]
    runs = json.loads((OUT / "dev-runs.json").read_text())
    ids = {r["intent_id"] for r in bank if r["split"] == "dev"}
    assert set(runs["records"]) == ids and len(ids) == 40
    assert all(r["split"] == "dev" for r in runs["records"].values())
    config = json.loads((OUT / "baseline-config.json").read_text())
    assert config["test_execution_allowed"] is False
    manifest = json.loads((OUT / "manifest.json").read_text())
    assert (
        runs["identity"]["queries_sha256"]
        == hashlib.sha256((OUT / "queries.json").read_bytes()).hexdigest()
    )
    assert (
        runs["identity"]["baseline_config_sha256"]
        == hashlib.sha256((OUT / "baseline-config.json").read_bytes()).hexdigest()
    )
    assert (
        manifest["source_sha256"]
        == hashlib.sha256(
            (OUT / "bank-human-reviewed-input.csv").read_bytes()
        ).hexdigest()
    )
    pool = json.loads((OUT / "annotation-dev/pool-blind.json").read_text())
    assert {q["query_id"] for q in pool["pool"]} == ids
    blindtext = json.dumps(pool)
    for forbidden in [
        '"score":',
        '"rank":',
        '"method":',
        '"expected_answer":',
        '"answerability_proposal":',
    ]:
        assert forbidden not in blindtext
    pairs = {
        (q["query_id"], c["chunk_id"]) for q in pool["pool"] for c in q["candidates"]
    }
    a = list(
        csv.DictReader(
            (OUT / "annotation-dev/annotator-A.csv").open(
                encoding="utf-8-sig", newline=""
            )
        )
    )
    b = list(
        csv.DictReader(
            (OUT / "annotation-dev/annotator-B.csv").open(
                encoding="utf-8-sig", newline=""
            )
        )
    )
    assert {(r["query_id"], r["chunk_id"]) for r in a} == pairs and len(a) == len(pairs)
    assert len({r["query_id"] for r in b}) == 8
    assert all(r["grade"] == r["annotator"] == r["reviewed_at"] == "" for r in a + b)
    for r in a:
        assert (OUT / "annotation-dev" / r["chunk_file"]).read_text() == by[
            r["chunk_id"]
        ]["content"]
    artifact_manifest = OUT / "artifact-sha256.json"
    if artifact_manifest.exists():
        hashes = json.loads(artifact_manifest.read_text())
        for relative, expected in hashes.items():
            assert (
                hashlib.sha256((OUT / relative).read_bytes()).hexdigest() == expected
            ), relative
    report = {
        "status": "passed",
        "questions": 120,
        "bilingual_pairs": 120,
        "verified_corpus_chunks": 589,
        "source_documents_verified_by_prepare": 41,
        "source_candidate_pairs": len(
            json.loads((OUT / "source-candidates.json").read_text())["candidates"]
        ),
        "dev_queries_collected": 40,
        "test_queries_executed": 0,
        "dev_annotation_pairs": len(a),
        "double_annotator_sample_questions": 8,
        "rerank_successes": sum(
            r["rerank"]["applied"] for r in runs["records"].values()
        ),
        "rerank_failures": sum(
            not r["rerank"]["applied"] for r in runs["records"].values()
        ),
        "evidence_gap_rows": [g["row"] for g in gaps],
        "human_qrels_completed": False,
        "parameters_selected": False,
        "test_sealed": False,
        "metrics_calculated": False,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
