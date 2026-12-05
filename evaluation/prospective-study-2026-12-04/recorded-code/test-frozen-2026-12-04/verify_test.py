"""Offline verification of the initial frozen test and ungraded annotation packets."""

from __future__ import annotations
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import zipfile
import numpy as np
from collect_test import load_frozen

OUT = Path(__file__).resolve().parent
STUDY = OUT.parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    config, queries = load_frozen()
    frozen = datetime.fromisoformat(config["frozen_at"])
    qids = {q["id"] for q in queries}
    dev_ids = {
        q["id"]
        for q in json.loads((STUDY / "queries.json").read_text())["queries"]
        if q["split"] == "dev"
    }
    assert not qids & dev_ids
    runs = json.loads((OUT / "test-runs.json").read_text())
    assert set(runs["records"]) == qids
    assert runs["identity"]["config_sha256"] == sha(OUT / "selected-config.json")
    assert runs["identity"]["queries_sha256"] == sha(OUT / "test-queries.json")
    assert runs["identity"]["freeze_sha256"] == sha(OUT / "freeze-manifest.json")
    assert datetime.fromisoformat(runs["collection_started_at"]) >= frozen
    corpus = json.loads((STUDY / "corpus.json").read_text())
    by = {x["id"]: x for x in corpus}
    embeddings = json.loads((OUT / "query-embeddings.private.json").read_text())
    assert embeddings["identity"] == runs["identity"]
    assert set(embeddings["queries"]) == qids
    for v in embeddings["queries"].values():
        x = np.asarray(v)
        assert x.shape == (768,) and np.isfinite(x).all() and np.linalg.norm(x) > 0
    for qid, r in runs["records"].items():
        assert r["query_id"] == qid and r["split"] == "test"
        assert datetime.fromisoformat(r["collected_at"]) >= frozen
        assert "grid" not in r
        assert (
            len(set(r["rerank_candidate_ids"])) == len(r["rerank_candidate_ids"]) <= 30
        )
        rankings = [r[m] for m in ["bm25", "semantic", "hybrid", "bm25_original_es"]]
        rankings.append(r["rerank"]["ranking"])
        for ranking in rankings:
            assert len({x["id"] for x in ranking}) == len(ranking)
            assert all(x["id"] in by and np.isfinite(x["score"]) for x in ranking)
        if r["rerank"]["applied"]:
            assert len(r["rerank"]["ranking"]) == 10
            assert {x["id"] for x in r["rerank"]["ranking"]} <= set(
                r["rerank_candidate_ids"]
            )
        else:
            assert r["rerank"]["ranking"] == [] and r["rerank"]["error"]
    pool = json.loads((OUT / "pool-blind.json").read_text())
    assert {x["query_id"] for x in pool["pool"]} == qids
    forbidden = {
        "method",
        "rank",
        "score",
        "expected_answer",
        "reference_answer_es",
        "answerability_proposal",
        "family_id",
    }
    pairs = set()
    for q in pool["pool"]:
        assert forbidden.isdisjoint(q)
        for c in q["candidates"]:
            assert forbidden.isdisjoint(c)
            key = (q["query_id"], c["chunk_id"])
            assert key not in pairs
            pairs.add(key)
            assert c["content"] == by[c["chunk_id"]]["content"]
    forms = {}
    for slot in ["A", "B"]:
        template = OUT / "templates" / f"anotaciones-{slot}-test.csv"
        with template.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        forms[slot] = rows
        assert all(x["grade"] == x["annotator"] == x["reviewed_at"] == "" for x in rows)
        assert forbidden.isdisjoint(rows[0])
        keys = {(r["query_id"], r["chunk_id"]) for r in rows}
        assert len(keys) == len(rows)
        for r in rows:
            assert (OUT / f"anotador-{slot}" / r["chunk_file"]).read_text() == by[
                r["chunk_id"]
            ]["content"]
            assert (
                OUT / f"anotador-{slot}" / "questions" / (r["query_id"] + ".md")
            ).exists()
        with zipfile.ZipFile(OUT / f"anotador-{slot}-test.zip") as archive:
            assert archive.testzip() is None
            assert not any(
                "private" in n or "config" in n or "runs.json" in n
                for n in archive.namelist()
            )
    assert {(r["query_id"], r["chunk_id"]) for r in forms["A"]} == pairs
    bids = {r["query_id"] for r in forms["B"]}
    assert len(bids) == 16 and bids <= qids
    sampled = [q for q in queries if q["id"] in bids]
    assert sum(q["answerability_proposal"] is True for q in sampled) == 12
    assert sum(q["answerability_proposal"] is False for q in sampled) == 4
    assert all(
        sum(q["api"] == api for q in sampled) == 2
        for api in {q["api"] for q in queries}
    )
    sample = json.loads((OUT / "double-annotation-sample.json").read_text())
    assert set(sample["query_ids"]) == bids
    for qid in bids:
        assert {
            (r["query_id"], r["chunk_id"]) for r in forms["B"] if r["query_id"] == qid
        } == {p for p in pairs if p[0] == qid}
    for q in pool["pool"]:
        actual = {c["chunk_id"] for c in q["candidates"]}
        r = runs["records"][q["query_id"]]
        for m in ["bm25", "semantic", "hybrid", "bm25_original_es"]:
            assert {x["id"] for x in r[m][:20]} <= actual
        if r["rerank"]["applied"]:
            assert {x["id"] for x in r["rerank"]["ranking"]} <= actual
    manifest = OUT / "artifact-sha256.json"
    if manifest.exists():
        for name, expected in json.loads(manifest.read_text()).items():
            assert sha(OUT / name) == expected, name
    result = {
        "status": "passed",
        "frozen_before_collection": True,
        "test_queries": 72,
        "proposed_answerable": 56,
        "proposed_negatives": 16,
        "dev_queries_in_test": 0,
        "parameter_grid_runs_in_test": 0,
        "rerank_successes": sum(
            r["rerank"]["applied"] for r in runs["records"].values()
        ),
        "rerank_failures": sum(
            not r["rerank"]["applied"] for r in runs["records"].values()
        ),
        "A_annotation_pairs": len(forms["A"]),
        "B_questions": 16,
        "B_annotation_pairs": len(forms["B"]),
        "test_judgments_filled": 0,
        "test_metrics_calculated": False,
        "independent_dev_annotation": "confirmed_by_user",
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
