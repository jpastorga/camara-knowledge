"""Reproducible Cross-Encoder evaluation on frozen development candidates."""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import platform
from statistics import mean
from time import perf_counter

from scripts.camara.cross_encoder import DEFAULT_MODEL, DEFAULT_REVISION
from scripts.camara.metrics import metrics
from scripts.camara.retrieval import rerank_documents

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "evaluation/prospective-study-2026-12-04"
CORPUS = ROOT / "artifacts/evaluation/selected-2026-11-29/corpus.json"
METHODS = ("bm25", "semantic", "hybrid", "rerank", "cross_encoder")
METRICS = (
    "precision_at_5",
    "recall_at_5",
    "hit_rate_at_5",
    "mrr",
    "map_at_10",
    "ndcg_at_10",
)
MODEL = {
    "model": DEFAULT_MODEL,
    "revision": DEFAULT_REVISION,
    "device": "cpu",
    "max_length": 8192,
    "batch_size": 2,
}
INPUTS = (
    STUDY / "queries.json",
    STUDY / "dev/runs.json.gz",
    STUDY / "dev/labels-A.csv.gz",
    CORPUS,
    ROOT / "config/retrieval-contract.json",
    Path(__file__),
    ROOT / "scripts/camara/cross_encoder.py",
    ROOT / "scripts/camara/metrics.py",
    ROOT / "scripts/camara/retrieval.py",
)


def read(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)


def save(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    temporary.replace(path)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs():
    queries = [
        q for q in read(STUDY / "queries.json")["queries"] if q["split"] == "dev"
    ]
    if (
        len(queries) != 40
        or sum(bool(q["answerability_proposal"]) for q in queries) != 32
    ):
        raise ValueError("Development membership changed")
    runs = read(STUDY / "dev/runs.json.gz")["records"]
    if set(runs) != {q["id"] for q in queries}:
        raise ValueError("Development run membership changed")
    return queries, runs, {c["id"]: c for c in read(CORPUS)}


def input_hashes():
    return {str(p.relative_to(ROOT)): sha(p) for p in INPUTS}


def check_protocol(protocol):
    if protocol["input_sha256"] != input_hashes():
        raise ValueError("Protocol input/code hashes changed")
    device = protocol["model"].get("device")
    if (
        device not in ("cpu", "cuda")
        or protocol["model"] != {**MODEL, "device": device}
        or protocol["split"] != "dev"
    ):
        raise ValueError("Protocol model/split changed")
    queries, _, _ = inputs()
    if protocol["query_ids"] != [q["id"] for q in queries]:
        raise ValueError("Protocol query membership changed")


def runtime_versions():
    from importlib.metadata import version

    return {
        **{
            p: version(p)
            for p in (
                "torch",
                "transformers",
                "sentence-transformers",
                "huggingface-hub",
            )
        },
        "python": platform.python_version(),
        "platform": platform.platform(),
    }


def check_runtime(protocol, hardware=None):
    if protocol["versions"] != runtime_versions() or protocol["torch_threads"] != 4:
        raise ValueError("Inference runtime changed; choose a new output")
    if hardware is not None and protocol["hardware"] != hardware:
        raise ValueError("Inference hardware changed; choose a new output")


def candidate_ids(run):
    return [r["id"] for r in run["hybrid"][:30]]


def validate_ranking(ranking, candidates):
    if len(ranking) != min(10, len(candidates)) or len(set(ranking)) != len(ranking):
        raise ValueError("Incomplete or duplicate ranking")
    if not set(ranking).issubset(candidates):
        raise ValueError("Ranking contains non-candidates")


def labels():
    raw = gzip.decompress((STUDY / "dev/labels-A.csv.gz").read_bytes())
    result = {}
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        if row["grade"] != "":
            result.setdefault(row["query_id"], {})[row["chunk_id"]] = int(row["grade"])
    return result


def analyze(queries, runs, qrels, records):
    if set(records) != {q["id"] for q in queries}:
        raise ValueError("Incomplete or unexpected collection")
    rows, missing, complete_ids = [], set(), []
    missing_answerable = set()
    answerable = [q for q in queries if q["answerability_proposal"]]
    for query in queries:
        qid = query["id"]
        record, run = records[qid], runs[qid]
        candidates, ranking = candidate_ids(run), record["ranking"]
        validate_ranking(ranking, candidates)
        if not record["applied"] and ranking != candidates[:10]:
            raise ValueError("Failed inference must preserve hybrid fallback")
        if not math.isfinite(record["elapsed_ms"]) or record["elapsed_ms"] < 0:
            raise ValueError("Invalid inference timing")
        unknown = {(qid, cid) for cid in ranking if cid not in qrels.get(qid, {})}
        missing.update(unknown)
        if not query["answerability_proposal"]:
            continue
        missing_answerable.update(unknown)
        rankings = {m: [r["id"] for r in run[m][:10]] for m in METHODS[:3]}
        rankings["rerank"] = (
            [r["id"] for r in run["rerank"]["ranking"][:10]]
            if run["rerank"]["applied"]
            else rankings["hybrid"]
        )
        rankings["cross_encoder"] = ranking
        complete = True
        for method, ids in rankings.items():
            score = metrics(ids, qrels.get(qid, {}))
            if any(v is None for v in score.values()):
                complete = False
            rows.append(
                {
                    "query_id": qid,
                    "family_id": query["family_id"],
                    "method": method,
                    **score,
                }
            )
        if complete:
            complete_ids.append(qid)
    comparison = []
    for method in METHODS:
        selected = [
            r for r in rows if r["method"] == method and r["query_id"] in complete_ids
        ]
        comparison.append(
            {
                "method": method,
                "queries": len(selected),
                **{
                    m: mean(r[m] for r in selected) if selected else None
                    for m in METRICS
                },
            }
        )
    timings = sorted(r["elapsed_ms"] for r in records.values() if r["applied"])

    def percentile(fraction):
        if not timings:
            return None
        index = (len(timings) - 1) * fraction
        low = int(index)
        return timings[low] + (
            timings[min(low + 1, len(timings) - 1)] - timings[low]
        ) * (index - low)

    result = {
        "scope": "Exploratory development; existing incomplete relevance pool; no test metrics",
        "answerable_queries": len(answerable),
        "negative_queries": len(queries) - len(answerable),
        "fully_judged_queries": len(complete_ids),
        "fully_judged_query_ids": complete_ids,
        "full_sample_comparison_available": len(complete_ids) == len(answerable),
        "answerable_fallbacks": sum(
            not records[q["id"]]["applied"] for q in answerable
        ),
        "all_dev_fallbacks": sum(not r["applied"] for r in records.values()),
        "missing_top10_pairs": len(missing_answerable),
        "missing_top10_pairs_all_dev": len(missing),
        "unjudged_top30_pairs_all_dev": sum(
            cid not in qrels.get(q["id"], {})
            for q in queries
            for cid in candidate_ids(runs[q["id"]])
        ),
        "queries_with_truncation": sum(
            bool((r.get("usage") or {}).get("truncated_pairs"))
            for r in records.values()
        ),
        "truncated_pairs": sum(
            len((r.get("usage") or {}).get("truncated_pairs", []))
            for r in records.values()
        ),
        "successful_inference_latency_ms": {
            "count": len(timings),
            "p50": percentile(0.5),
            "p95": percentile(0.95),
        },
        "comparison": comparison,
        "interpretation": "Common-subset scores are conditional on judged top10 and may be selected. Recall, MAP and nDCG use existing known positives; newly judged positives require recomputing all five methods. Local inference times exclude model load and are not HTTP/deployment latency. No significance or generalization established.",
    }
    return result, rows, missing


def annotation_packet(output, missing, queries, corpus):
    if output.exists():
        raise ValueError("Annotation packet exists; refusing to overwrite judgments")
    output.mkdir(parents=True)
    (output / "chunks").mkdir()
    by_query = {q["id"]: q for q in queries}
    fields = [
        "query_id",
        "question_es",
        "chunk_id",
        "source_title",
        "source_url",
        "chunk_file",
        "grade",
        "annotator",
        "reviewed_at",
        "comment",
    ]
    with (output / "judgments.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for qid, cid in sorted(missing):
            chunk = corpus[cid]
            name = "chunks/" + hashlib.sha256(cid.encode()).hexdigest() + ".yaml"
            (output / name).write_text(chunk["content"])
            writer.writerow(
                {
                    "query_id": qid,
                    "question_es": by_query[qid]["query_es"],
                    "chunk_id": cid,
                    "source_title": chunk["title"],
                    "source_url": chunk["source_url"],
                    "chunk_file": name,
                    "grade": "",
                    "annotator": "",
                    "reviewed_at": "",
                    "comment": "",
                }
            )
    (output / "README.md").write_text(
        "# Anotación de evidencia\n\nTrabajar sin consultar rankings, métodos, puntuaciones, referencias propuestas ni etiquetas previas. Juzgar la evidencia según la API y versión pedidas: 0 irrelevante; 1 parcial; 2 evidencia directa para al menos un componente solicitado. Completar grado, anotador y fecha con zona horaria; un blanco significa no juzgado. Conservar el original y anotar sobre una copia. Para doble anotación, entregar copias independientes y calcular acuerdo antes de adjudicar.\n"
    )


def collect(output, resume=False, device="cpu"):
    import torch
    from scripts.camara.cross_encoder import CrossEncoderRanker, load_model

    if device == "cuda" and not torch.cuda.is_available():
        raise ValueError("CUDA requested but unavailable")
    hardware = {
        "device": device,
        "gpu_name": torch.cuda.get_device_name(0) if device == "cuda" else None,
        "cuda_runtime": torch.version.cuda if device == "cuda" else None,
        "float32_matmul_precision": "highest",
    }
    queries, runs, corpus = inputs()
    if output.exists() and not resume:
        raise ValueError("Output exists; use --resume for the identical protocol")
    if (output / "publication-manifest.json").exists():
        raise ValueError("Published collection sealed; choose a new output")
    if resume:
        protocol = read(output / "protocol.json")
        check_protocol(protocol)
        check_runtime(protocol, hardware)
        if protocol["model"]["device"] != device:
            raise ValueError("Resume device changed")
        collected = read(output / "records.json")
    else:
        output.mkdir(parents=True)
        protocol = {
            "schema_version": 1,
            "frozen_at": datetime.now(timezone.utc).isoformat(),
            "split": "dev",
            "query_ids": [q["id"] for q in queries],
            "model": {**MODEL, "device": device},
            "hardware": hardware,
            "candidate_policy": "Frozen baseline hybrid top30, same order; frozen English query; application rerank_document serialization; top10 output; hybrid top10 on inference failure",
            "judgment_policy": "Existing A labels; unknown is unjudged, never zero; five methods on identical fully judged answerable subset; missing top10 judgments exported blind",
            "input_sha256": input_hashes(),
            "versions": runtime_versions(),
            "torch_threads": 4,
            "no_test_execution": True,
        }
        save(output / "protocol.json", protocol)
        collected = {
            "protocol_sha256": sha(output / "protocol.json"),
            "warmups": [],
            "records": {},
        }
        save(output / "records.json", collected)
    if collected["protocol_sha256"] != sha(output / "protocol.json"):
        raise ValueError("Collection protocol identity changed")
    if not set(collected["records"]).issubset(protocol["query_ids"]):
        raise ValueError("Unexpected collected query")
    if len(collected["records"]) == len(queries):
        print("Collection already complete", flush=True)
        return
    torch.set_num_threads(protocol["torch_threads"])
    torch.set_float32_matmul_precision("highest")
    ranker = CrossEncoderRanker(**protocol["model"])
    began = perf_counter()
    # Loading failure is fatal, not forty artificial fallback observations.
    ranker.model = load_model(
        ranker.model_name, ranker.revision, ranker.device, ranker.max_length
    )
    collected["warmups"].append(
        {
            "loaded_at": datetime.now(timezone.utc).isoformat(),
            "model_load_ms": (perf_counter() - began) * 1000,
        }
    )
    save(output / "records.json", collected)
    for query in queries:
        qid = query["id"]
        if qid in collected["records"]:
            continue
        candidates = candidate_ids(runs[qid])
        documents = rerank_documents([corpus[c] for c in candidates])
        began = perf_counter()
        usage, error, applied, scores = None, None, False, None
        try:
            usage = ranker.rank(query["query_en"], documents)
            if any(
                usage[k] != protocol["model"][k]
                for k in ("model", "revision", "device", "max_length")
            ):
                raise ValueError("Returned model identity mismatch")
            ranking = [candidates[row["index"]] for row in usage["results"]]
            scores = [row["relevance_score"] for row in usage["results"]]
            validate_ranking(ranking, candidates)
            applied = True
        except (ValueError, RuntimeError, IndexError, KeyError, TypeError) as exc:
            error = type(exc).__name__ + ": " + str(exc)
            ranking, usage, scores = candidates[:10], None, None
        collected["records"][qid] = {
            "query_id": qid,
            "collected_at": datetime.now(timezone.utc).isoformat(),
            "candidate_ids": candidates,
            "ranking": ranking,
            "scores": scores,
            "applied": applied,
            "error": error,
            "usage": usage,
            "elapsed_ms": (perf_counter() - began) * 1000,
        }
        save(output / "records.json", collected)
        print(
            f"Collected {len(collected['records'])}/40; applied={applied}; {qid}",
            flush=True,
        )


def report(directory, verify=False):
    protocol = read(directory / "protocol.json")
    check_protocol(protocol)
    collected = read(directory / "records.json")
    if collected["protocol_sha256"] != sha(directory / "protocol.json"):
        raise ValueError("Protocol identity mismatch")
    queries, runs, corpus = inputs()
    for query in queries:
        qid = query["id"]
        record = collected["records"][qid]
        if record["query_id"] != qid or record["candidate_ids"] != candidate_ids(
            runs[qid]
        ):
            raise ValueError("Collected candidates changed")
        if record["applied"]:
            usage, scores = record["usage"], record["scores"]
            if any(
                usage[k] != protocol["model"][k]
                for k in ("model", "revision", "device", "max_length")
            ):
                raise ValueError("Model identity changed")
            indices = [r["index"] for r in usage["results"]]
            if any(
                type(i) is not int or not 0 <= i < len(record["candidate_ids"])
                for i in indices
            ):
                raise ValueError("Invalid candidate index")
            if (
                len(scores) != 10
                or not all(math.isfinite(s) for s in scores)
                or scores != sorted(scores, reverse=True)
            ):
                raise ValueError("Invalid Cross-Encoder scores")
            if record["ranking"] != [
                record["candidate_ids"][i] for i in indices
            ] or scores != [r["relevance_score"] for r in usage["results"]]:
                raise ValueError("Ranking/score mapping changed")
            if (
                usage["candidate_count"] != len(record["candidate_ids"])
                or len(set(usage["truncated_pairs"])) != len(usage["truncated_pairs"])
                or any(
                    type(i) is not int or not 0 <= i < len(record["candidate_ids"])
                    for i in usage["truncated_pairs"]
                )
            ):
                raise ValueError("Invalid candidate/truncation metadata")
    summary, rows, missing = analyze(queries, runs, labels(), collected["records"])
    summary["model"], summary["warmups"] = protocol["model"], collected["warmups"]
    manifest_path = directory / "publication-manifest.json"
    if verify:
        manifest = read(manifest_path)
        actual_files = {
            str(p.relative_to(directory))
            for p in directory.rglob("*")
            if p.is_file() and p != manifest_path
        }
        if actual_files != set(manifest["files_sha256"]):
            raise ValueError("Published file membership changed")
        for name, expected in manifest["files_sha256"].items():
            path = (directory / name).resolve()
            if not path.is_relative_to(directory.resolve()) or sha(path) != expected:
                raise ValueError("Published artifact changed: " + name)
        if read(directory / "summary.json") != summary:
            raise ValueError("Summary drift")
        with (directory / "per-query.csv").open() as stream:
            saved = list(csv.DictReader(stream))
        expected = [
            {k: "" if v is None else str(v) for k, v in row.items()} for row in rows
        ]
        if saved != expected:
            raise ValueError("Per-query metrics drift")
    else:
        if manifest_path.exists():
            raise ValueError("Publication sealed; use verify or choose a new directory")
        annotation_packet(directory / "annotation-packet", missing, queries, corpus)
        save(directory / "summary.json", summary)
        with (directory / "per-query.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        files = {
            str(p.relative_to(directory)): sha(p)
            for p in sorted(directory.rglob("*"))
            if p.is_file()
        }
        save(manifest_path, {"schema_version": 1, "files_sha256": files})
    print(
        json.dumps(
            summary
            if not verify
            else {
                "status": "passed",
                "fully_judged_queries": summary["fully_judged_queries"],
                "answerable_queries": summary["answerable_queries"],
                "models_called": False,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("collect", "report", "verify"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    args = parser.parse_args()
    output = args.output.resolve()
    if output == STUDY.resolve() or output.is_relative_to(STUDY.resolve()):
        raise ValueError("Choose a new directory outside frozen study")
    if args.command == "collect":
        collect(output, args.resume, args.device)
    else:
        report(output, verify=args.command == "verify")


if __name__ == "__main__":
    main()
