"""Prepare versioned research inputs; never infer relevance grades or human approval."""

from __future__ import annotations
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import yaml

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
SOURCE = Path("/tmp/camara_v6_revision.csv")
SNAPSHOT = "cd6092c2-ccf0-592a-aeeb-12962fade770"
CORPUS = ROOT / "artifacts/evaluation/selected-2026-11-29/corpus.json"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n")


def pointer_value(value, pointer):
    for token in pointer.strip("/").split("/"):
        token = token.replace("~1", "/").replace("~0", "~")
        value = value[int(token)] if isinstance(value, list) else value[token]
    return value


# selectors are source-candidate locators, not relevance labels.
# kind, operation path (or None), HTTP code(s), keyword (or None)
SELECTORS = {
    1: ("response", "/retrieve-date", "200", "latestDeviceChange"),
    2: ("response", "/check", "404", None),
    3: ("request", "/retrieve-date", None, None),
    4: ("request", "/retrieve-date", None, None),
    5: ("overview", "/check", None, None),
    6: ("response", "/check", "400", None),
    7: ("response", "/retrieve-date", "200", "monitoredPeriod"),
    8: ("response", "/check", "404|422", None),
    9: ("response", "/retrieve-date", "200", "latestDeviceChange"),
    10: ("overview", "/retrieve-date", None, None),
    11: ("overview", "/check", None, None),
    12: (None, "/retrieve-date", None, None),
    16: ("request", "/fill-in", None, "phoneNumber"),
    17: ("response", "/fill-in", "200", "idDocumentType"),
    18: ("response", "/fill-in", "200", "nationality"),
    19: ("response", "/fill-in", "200", None),
    20: ("overview", "/fill-in", None, None),
    21: ("request", "/fill-in", None, None),
    22: ("response", "/fill-in", "200", "nationality"),
    23: ("request", "/fill-in", None, "phoneNumber"),
    24: ("response", "/fill-in", "200", None),
    25: (None, "/fill-in", None, None),
    26: ("response", "/fill-in", "404", None),
    27: ("response", "/fill-in", "422", None),
    31: ("request", "/match", None, None),
    32: ("response", "/match", "401", None),
    33: ("response", "/match", "404", None),
    34: ("response", "/match", "200", None),
    35: ("request", "/match", None, "bankAccountNumber"),
    36: ("overview", "/match", None, None),
    37: ("response", "/match", "200", None),
    38: ("response", "/match", "200", "emailMatch"),
    39: ("request", "/match", None, None),
    40: ("response", "/match", "400", None),
    41: ("response", "/match", "422", None),
    42: ("response", "/match", "200", "idDocumentMatch"),
    46: ("request", "/check-tenure", None, "tenureDate"),
    47: ("response", "/check-tenure", "403", None),
    48: ("response", "/check-tenure", "200", None),
    49: ("response", "/check-tenure", "400", None),
    50: ("response", "/check-tenure", "200", None),
    51: ("request", "/check-tenure", None, None),
    52: ("request", "/check-tenure", None, "tenureDate"),
    53: ("response", "/check-tenure", "422", None),
    54: ("response", "/check-tenure", "404", None),
    55: (None, "/check-tenure", None, None),
    56: ("response", "/check-tenure", "200", None),
    57: ("response", "/check-tenure", "400", None),
    61: ("response", "/retrieve", "200", "required"),
    62: ("response", "/retrieve", "200", "lastLocationTime"),
    63: ("response", "/retrieve", "200", "areaType"),
    64: ("response", "/retrieve", "200", "discriminator"),
    65: ("response", "/retrieve", "200", "area"),
    66: ("response", "/retrieve", "200", "areaType"),
    67: ("response", "/retrieve", "200", "areaType"),
    68: ("response", "/retrieve", "200", "required"),
    69: ("response", "/retrieve", "200", "lastLocationTime"),
    70: (None, "/retrieve", None, None),
    71: ("request", "/retrieve", None, None),
    72: ("response", "/retrieve", "200", None),
    76: ("request", "/verify", None, None),
    77: ("response", "/verify", "200", "verificationResult"),
    78: ("overview", "/verify", None, None),
    79: ("response", "/verify", "200", "required"),
    80: ("request", "/verify", None, "radius"),
    81: ("response", "/verify", "401", None),
    82: ("request", "/verify", None, "latitude"),
    83: ("request", "/verify", None, "radius"),
    84: ("response", "/verify", "200", "verificationResult"),
    85: ("response", "/verify", "422", None),
    86: ("response", "/verify", "200", "matchRate"),
    87: ("response", "/verify", "422", None),
    91: ("request", "/verify", None, "hashedPhoneNumber"),
    92: ("response", "/verify", "200", None),
    93: ("overview", "/verify", None, None),
    94: ("response", "/device-phone-number", "400", None),
    95: ("response", "/verify", "403", None),
    96: ("response", "/device-phone-number", "200", None),
    97: ("request", "/verify", None, "hashedPhoneNumber"),
    98: ("response", "/verify", "401", None),
    99: ("response", "/verify", "400", None),
    100: (None, "/verify", None, None),
    101: (None, "/device-phone-number", None, None),
    102: ("response", "/verify", "403", None),
    106: ("overview", "/check", None, None),
    107: ("overview", "/retrieve-date", None, None),
    108: ("request", "/check", None, "maxAge"),
    109: ("response", "/retrieve-date", "200", None),
    110: ("response", None, "429", None),
    111: ("response", "/retrieve-date", "200", None),
    112: ("overview", "/retrieve-date", None, None),
    113: ("overview", "/check", None, None),
    114: ("response", "/retrieve-date", "200", "latestSimChange"),
    115: ("overview", None, None, None),
    116: (None, "/retrieve-date", None, None),
    117: ("response", "/retrieve-date", "422", None),
}
# These questions explicitly require names/rules absent from the structural chunks.
GAPS = {
    19: ("KycFillinResponse",),
    24: ("KycFillinResponse", "KYC_FillinResponse"),
    34: ("KycMatchResponse",),
    37: ("KycMatchResponse", "KYC_MatchResponse"),
    98: ("Generic401", "Unauthenticated401"),
    99: ("Generic400", "BadRequest400"),
    111: ("SimSwapInfo",),
}


def main():
    destination = OUT / "queries-prepared.csv"
    if destination.exists():
        raise ValueError("Prepared output exists; use a new directory for a revision")
    raw = SOURCE.read_bytes()
    (OUT / "bank-human-reviewed-input.csv").write_bytes(raw)
    rows = list(csv.DictReader(SOURCE.open(encoding="utf-8-sig", newline="")))
    assert len(rows) == 120 and len({x["intent_id"] for x in rows}) == 120
    translations = {}
    for line in (OUT / "translations.tsv").read_text().splitlines():
        n, q, a = line.split("\t")
        assert int(n) not in translations
        translations[int(n)] = (q, a)
    assert set(translations) == set(range(1, 121))
    corpus = json.loads(CORPUS.read_text())
    assert len(corpus) == 589
    parsed = {x["id"]: yaml.safe_load(x["content"]) for x in corpus}
    manifest = json.loads((ROOT / "corpus/selected-manifest.json").read_text())
    documents = manifest["documents"]
    source_index = {}
    yaml_docs = {}
    # Verify all 41 source documents, not just the 16 used by questions.
    for d in documents:
        text = json.loads((ROOT / "corpus" / d["cache"]).read_text())[d["path"]]
        assert digest(text.encode()) == d["hash"]
        spec = yaml.safe_load(text)
        assert str(spec["info"]["version"]) == d["version"]
        yaml_docs[d["api"], d["version"]] = spec
        source_index[d["api"], d["version"]] = d
    # Create a non-sensitive local artifact: frozen public chunks, no vectors/secrets.
    write_json(OUT / "corpus.json", corpus)
    before_by_id = {x["intent_id"]: dict(x) for x in rows}
    audits = []
    runner_queries = []
    gaps = []
    decisions = []
    for n, x in enumerate(rows, 1):
        q, a = translations[n]
        if not x["question_en"]:
            x["question_en"] = q
        if not x["reference_answer_en"]:
            x["reference_answer_en"] = a
        # Never replace Spanish text already reviewed by the user in this step.
        x["translation_origin"] = "assistant_translation_or_preexisting_draft"
        x["translation_review_status"] = "pending_human_equivalence_check"
        x["reviewed_spanish_sha256"] = digest(
            (x["question_es"] + "\n" + x["reference_answer_es"]).encode()
        )
        x["corpus_snapshot_id"] = SNAPSHOT
        current = source_index[x["api"], x["version"]]
        prior_url = x["source_previous_yaml"]
        versions = [x["version"]]
        x["source_yaml"] = current["source_url"]
        if prior_url:
            match = next(
                d
                for d in documents
                if d["api"] == x["api"] and ("/blob/" + d["tag"] + "/") in prior_url
            )
            x["source_previous_yaml"] = match["source_url"]
            versions.append(match["version"])
        x["target_versions"] = json.dumps(versions)
        scope = [c for c in corpus if c["api"] == x["api"] and c["version"] in versions]
        candidates = []
        source_paths = []
        if x["answerable"] == "True":
            kind, path, codes, needle = SELECTORS[n]
            for c in scope:
                d = parsed[c["id"]]
                if kind and d.get("kind") != kind:
                    continue
                if path and d.get("path") != path:
                    continue
                if codes and str(d.get("response_code")) not in codes.split("|"):
                    continue
                if needle and needle not in c["content"]:
                    continue
                candidates.append(c)
            assert candidates, (n, "No source candidates")
            assert set(versions) == {c["version"] for c in candidates}, (
                n,
                "A comparison lacks a version",
            )
            for version in versions:
                spec = yaml_docs[x["api"], version]
                for c in candidates:
                    if c["version"] != version:
                        continue
                    d = parsed[c["id"]]
                    op_path = d.get("path")
                    method = d.get("method", "POST").lower()
                    # Original operation pointer is broad but guaranteed valid; exact expanded chunk section is recorded separately.
                    p = (
                        "/paths/"
                        + op_path.replace("~", "~0").replace("/", "~1")
                        + "/"
                        + method
                    )
                    if d["kind"] == "request":
                        p += "/requestBody"
                    elif d["kind"] == "response":
                        p += "/responses/" + str(d["response_code"])
                    pointer_value(spec, p)
                    source_paths.append(
                        {
                            "version": version,
                            "yaml_pointer": p,
                            "chunk_section": d["section_path"],
                            "chunk_id": c["id"],
                        }
                    )
            coverage = "assistant_verified_candidate_locations_pending_relevance"
            gap_reason = None
            if n in GAPS:
                absent = [
                    t for t in GAPS[n] if not any(t in c["content"] for c in scope)
                ]
                if absent:
                    gap_reason = (
                        "Original component/reference names absent from indexed text: "
                        + ", ".join(absent)
                    )
            if n == 20:
                text = "\n".join(c["content"] for c in scope)
                if "does not include" not in text and "does not contain" not in text:
                    gap_reason = "Scope names indexed, but the proposed set-all/phoneNumber exception is in omitted info.description; complete support not found."
            if gap_reason:
                coverage = "partial_source_evidence_gap"
                x["answerable_in_snapshot"] = ""
                x["test_eligible"] = "False"
                x["exclusion_reason"] = gap_reason
                gaps.append(
                    {"row": n, "intent_id": x["intent_id"], "reason": gap_reason}
                )
            else:
                x["answerable_in_snapshot"] = (
                    ""  # candidates are not semantic/human certification
                )
            x["source_chunks"] = json.dumps([c["id"] for c in candidates])
        else:
            coverage = "negative_candidate_requires_human_absence_review"
            x["answerable_in_snapshot"] = ""
            x["source_chunks"] = "[]"
            source_paths = [
                {
                    "version": v,
                    "yaml_pointer": "/paths",
                    "purpose": "operation inventory for absence review, not a relevant chunk",
                }
                for v in versions
            ]
        x["evidence_status"] = coverage
        x["source_sections"] = json.dumps(source_paths, ensure_ascii=False)
        x["source_verification"] = "pinned_source_hashes_and_candidate_metadata_checked"
        x["release_status"] = "prepared_pending_dev_qrels_and_test_configuration"
        x["technical_screening_status"] = "screened_not_human_qrels"
        for c in candidates:
            assert c["api"] == x["api"] and c["version"] in versions
            audits.append(
                {
                    "query_id": x["intent_id"],
                    "row": n,
                    "chunk_id": c["id"],
                    "api": c["api"],
                    "version": c["version"],
                    "section": parsed[c["id"]]["section_path"],
                    "source_url": c["source_url"],
                    "kind": parsed[c["id"]]["kind"],
                    "content_sha256": digest(c["content"].encode()),
                    "status": "ungraded_source_candidate",
                }
            )
        if n in [93, 100, 109, 111, 116]:
            decisions.append(
                {
                    "row": n,
                    "query_id": x["intent_id"],
                    "decision": "Retain different atomic needs; no automatic merging merely for shared operation/chunk. Do not add exact scope to dev answer 100. Row 111 excluded separately for missing schema name.",
                }
            )
        runner_queries.append(
            {
                "id": x["intent_id"],
                "row": n,
                "split": x["split"],
                "family_id": x["family_id"],
                "query_es": x["question_es"],
                "query_en": x["question_en"],
                "api": x["api"],
                "target_versions": versions,
                "answerability_proposal": x["answerable"] == "True",
                "human_bank_review": {
                    "status": x["human_review_status"],
                    "reviewer": x.get("human_reviewer"),
                    "date": x.get("human_review_date"),
                },
                "test_eligible": False if x["test_eligible"] == "False" else None,
            }
        )
    assert all(x["human_review_status"] == "reviewed" for x in rows)
    # Preserve assistant notes and human declarations, never manufacture decisions.
    for x in rows:
        original = before_by_id[x["intent_id"]]
        for key in [
            "question_es",
            "reference_answer_es",
            "split",
            "family_id",
            "human_review_status",
            "human_reviewer",
            "human_review_date",
        ]:
            assert x[key] == original[key], (x["intent_id"], key)
        for key in original:
            if key.startswith("assistant_"):
                assert x[key] == original[key]
    fields = list(rows[0])
    with destination.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    write_json(
        OUT / "queries.json",
        {
            "snapshot": SNAPSHOT,
            "status": "prepared_not_sealed",
            "queries": runner_queries,
        },
    )
    write_json(
        OUT / "source-candidates.json",
        {"snapshot": SNAPSHOT, "not_qrels": True, "candidates": audits},
    )
    write_json(OUT / "evidence-gaps.json", gaps)
    write_json(
        OUT / "family-decisions.json",
        {
            "decisions": decisions,
            "policy": "Question wording and families preserved; 50 nominal families are not claimed statistically independent. Human relevance judgments remain pending.",
        },
    )
    config = {
        "snapshot": SNAPSHOT,
        "corpus_sha256": digest(CORPUS.read_bytes()),
        "bm25_k1": 1.5,
        "bm25_b": 0.75,
        "rrf_k": 60,
        "tokenizer": "[a-z0-9_]+ lowercase; no stemming or stopword removal",
        "embedding_model": "text-embedding-3-small",
        "embedding_dimensions": 768,
        "semantic_search": "local exact cosine against 589 cached document embeddings",
        "candidates_per_index": 50,
        "rerank_candidates": 30,
        "rerank_output": 10,
        "query_preparation": "frozen assistant-prepared English; no runtime rewriting",
        "primary_metric": "nDCG@10",
        "selection": "Only after human dev judgments; no automatic optimum from historical data",
        "grid": {
            "k1": [0.9, 1.2, 1.5, 2.0],
            "b": [0.3, 0.5, 0.75],
            "rrf_k": [10, 30, 60],
        },
        "test_execution_allowed": False,
        "test_unlock_requirements": [
            "Independent dev qrels complete",
            "Development parameter selection recorded",
            "Final selected configuration hash frozen",
            "Eligible test set resolved",
        ],
    }
    write_json(OUT / "baseline-config.json", config)
    git = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    info = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "code_commit": git,
        "source_file": str(SOURCE),
        "source_sha256": digest(raw),
        "human_review": "User declared all questions reviewed on 2026-12-04; assistant changes are separate",
        "snapshot": SNAPSHOT,
        "verified_source_documents": len(documents),
        "chunks": len(corpus),
        "question_count": len(rows),
        "spanish_texts_unchanged": True,
        "missing_translations": sum(
            not x["question_en"] or not x["reference_answer_en"] for x in rows
        ),
        "answerable_source_candidate_count": len(audits),
        "evidence_gap_rows": [x["row"] for x in gaps],
        "proposed_test_answerable_remaining": sum(
            x["split"] == "test"
            and x["answerable"] == "True"
            and x["test_eligible"] != "False"
            for x in rows
        ),
        "status": "prepared_not_confirmatory_results",
        "artifacts": {
            p.name: digest(p.read_bytes())
            for p in OUT.iterdir()
            if p.is_file() and p.name != "manifest.json"
        },
    }
    write_json(OUT / "manifest.json", info)
    print(
        json.dumps(
            {
                k: info[k]
                for k in [
                    "question_count",
                    "verified_source_documents",
                    "missing_translations",
                    "answerable_source_candidate_count",
                    "evidence_gap_rows",
                    "proposed_test_answerable_remaining",
                ]
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
