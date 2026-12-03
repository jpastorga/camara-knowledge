from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import yaml
from .camara.common import Supabase, load_env, write_json
from .camara.corpus import (
    digest,
    markdown_chunks,
    openapi_chunks,
    parse_openapi,
    postings,
    stable_id,
)
from .camara.discovery import discover
from .camara.retrieval import embedding

# Bump whenever chunking, reference expansion, tokenizer or embedding input changes.
PIPELINE_VERSION = "structural-openai-v4-semantic-sections"


def ingest(manifest_path, label=None):
    path = Path(manifest_path)
    manifest = json.loads(path.read_text())
    model = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
    if manifest["scope"] != "all" or not manifest["coverage"]["complete"]:
        raise ValueError(
            "Corpus coverage is incomplete; resolve manifest errors and missing APIs before publishing"
        )
    identity = digest(
        json.dumps(
            {
                "documents": manifest["documents"],
                "selections": manifest["selections"],
                "model": model,
                "dimensions": 768,
                "pipeline_version": PIPELINE_VERSION,
            },
            sort_keys=True,
        )
    )
    snapshot = stable_id("camara-snapshot", identity)
    db = Supabase()
    current = db.call(f"ck_snapshots?id=eq.{snapshot}&select=id,status,manifest")
    if current and current[0]["status"] == "complete":
        print("Snapshot already complete:", snapshot)
        return snapshot
    if current and current[0]["manifest"].get("identity") != identity:
        raise ValueError("Snapshot identity mismatch")
    if not current:
        db.upsert(
            "ck_snapshots",
            [
                {
                    "id": snapshot,
                    "label": label
                    or "CAMARA " + datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                    "status": "building",
                    "embedding_model": model,
                    "manifest": {
                        **manifest,
                        "identity": identity,
                        "pipeline_version": PIPELINE_VERSION,
                    },
                }
            ],
        )
    run = db.call(
        "ck_ingestion_runs",
        "POST",
        {"snapshot_id": snapshot, "status": "running"},
        prefer="return=representation",
    )[0]
    errors = []
    empty_documents = []
    chunk_count = 0
    document_count = 0
    deduplicated = 0
    seen_content = set()
    github = None
    try:
        for repo in manifest["inventory"]:
            db.upsert(
                "ck_repositories",
                [
                    {
                        "snapshot_id": snapshot,
                        "name": repo["name"],
                        "sha": repo.get("sha"),
                        "license": repo.get("license"),
                        "status": repo["status"],
                        "details": repo,
                    }
                ],
                conflict="snapshot_id,name",
            )
        for item in manifest["documents"]:
            try:
                cache_path = path.parent / item["cache"]
                if not cache_path.exists():
                    from .camara.discovery import GitHub

                    if github is None:
                        github = GitHub(path.parent / "cache")
                    github.archive(item["repository"], item["sha"])
                cache = json.loads(cache_path.read_text())
                text = cache[item["path"]]
                if digest(text) != item["hash"]:
                    raise ValueError("Source hash does not match pinned manifest")
                doc_id = stable_id(
                    snapshot, item["repository"], item["sha"], item["path"]
                )
                document = {
                    key: item[key]
                    for key in (
                        "repository",
                        "api",
                        "version",
                        "experimental",
                        "path",
                        "sha",
                        "hash",
                        "source_url",
                        "license",
                    )
                }
                db.upsert(
                    "ck_documents",
                    [{"id": doc_id, "snapshot_id": snapshot, **document}],
                )
                if item["kind"] == "markdown" and not text.strip():
                    empty_documents.append(
                        {
                            "repository": item["repository"],
                            "path": item["path"],
                            "sha": item["sha"],
                            "version": item["version"],
                            "reason": "Source document is empty",
                        }
                    )
                    document_count += 1
                    print(
                        "Empty source recorded:",
                        item["repository"],
                        item["path"],
                        flush=True,
                    )
                    continue
                content_key = (item["hash"], item["api"], item["version"])
                if content_key in seen_content:
                    document_count += 1
                    deduplicated += 1
                    continue
                spec = (
                    parse_openapi(item["path"], text)
                    if item["kind"] == "openapi"
                    else None
                )
                external = {}
                if spec:
                    for local_path, local_text in cache.items():
                        if local_path.lower().endswith((".yaml", ".yml", ".json")):
                            try:
                                external[local_path] = yaml.safe_load(local_text)
                            except yaml.YAMLError:
                                pass
                chunks = (
                    openapi_chunks(spec, documents=external, source_path=item["path"])
                    if spec
                    else markdown_chunks(text)
                )
                if not chunks:
                    raise ValueError("Document produced no chunks")
                for index, chunk in enumerate(chunks):
                    counts = postings(chunk["title"] + "\n" + chunk["content"])
                    if not counts:
                        continue
                    chunk_id = stable_id(doc_id, index, digest(chunk["content"]))
                    existing = db.call(f"ck_chunks?id=eq.{chunk_id}&select=id")
                    if not existing:
                        vector_cache = (
                            path.parent
                            / "embeddings"
                            / f"{digest(model + chunk['title'] + chunk['content'])}.json"
                        )
                        if vector_cache.exists():
                            vector = json.loads(vector_cache.read_text())
                        else:
                            vector = embedding(
                                chunk["content"], document=True, title=chunk["title"]
                            )
                            write_json(vector_cache, vector)
                        db.upsert(
                            "ck_chunks",
                            [
                                {
                                    "id": chunk_id,
                                    "snapshot_id": snapshot,
                                    "document_id": doc_id,
                                    "api": item["api"],
                                    "version": item["version"],
                                    "title": chunk["title"],
                                    "content": chunk["content"],
                                    "source_url": item["source_url"],
                                    "embedding": vector,
                                    "length": sum(counts.values()),
                                    "metadata": {
                                        "experimental": item["experimental"],
                                        "section": index,
                                        "kind": chunk.get("kind", item["kind"]),
                                        "section_path": chunk.get("section_path"),
                                        "compatibility": item.get("compatibility", []),
                                    },
                                }
                            ],
                        )
                    rows = [
                        {"chunk_id": chunk_id, "term": term, "tf": tf}
                        for term, tf in counts.items()
                    ]
                    for start in range(0, len(rows), 250):
                        db.upsert(
                            "ck_postings",
                            rows[start : start + 250],
                            conflict="chunk_id,term",
                        )
                    chunk_count += 1
                seen_content.add(content_key)
                document_count += 1
                print(
                    f"Indexed {document_count}/{len(manifest['documents'])} documents; {chunk_count} chunks",
                    flush=True,
                )
            except Exception as exc:
                errors.append(
                    {
                        "repository": item["repository"],
                        "path": item["path"],
                        "error": str(exc),
                    }
                )
                print(
                    "Document failed:",
                    item["repository"],
                    item["path"],
                    type(exc).__name__,
                    flush=True,
                )
        report = {
            **manifest["coverage"],
            "documents_indexed": document_count,
            "chunks_indexed": chunk_count,
            "duplicate_documents": deduplicated,
            "empty_documents": empty_documents,
            "index_errors": errors,
            "complete": not errors and chunk_count > 0,
        }
        write_json(
            path.parent / "ingestion-report.json", {"snapshot": snapshot, **report}
        )
        if errors or chunk_count == 0:
            raise ValueError(
                "Indexing incomplete; snapshot remains unpublished and may be resumed"
            )
        db.rpc("ck_finalize_snapshot", {"p_snapshot": snapshot, "p_coverage": report})
        db.call(
            f"ck_ingestion_runs?id=eq.{run['id']}",
            "PATCH",
            {
                "finished_at": datetime.now(timezone.utc).isoformat(),
                "status": "complete",
                "report": report,
            },
        )
        print("Published immutable snapshot:", snapshot)
        return snapshot
    except Exception:
        db.call(
            f"ck_ingestion_runs?id=eq.{run['id']}",
            "PATCH",
            {
                "finished_at": datetime.now(timezone.utc).isoformat(),
                "status": "failed",
                "report": {
                    "errors": errors,
                    "documents_indexed": document_count,
                    "chunks_indexed": chunk_count,
                },
            },
        )
        raise


def main():
    load_env()
    parser = argparse.ArgumentParser(
        description="Discover and index pinned CAMARA documentation"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    d = sub.add_parser("discover")
    d.add_argument("--output", default="artifacts/corpus/manifest.json")
    d.add_argument(
        "--repositories",
        nargs="+",
        help="Subset smoke check only; never publishable as full coverage",
    )
    i = sub.add_parser("index")
    i.add_argument("--manifest", default="artifacts/corpus/manifest.json")
    i.add_argument("--label")
    args = parser.parse_args()
    try:
        if args.command == "discover":
            report = discover(
                args.output,
                repositories=set(args.repositories) if args.repositories else None,
            )
            print(json.dumps(report["coverage"], indent=2))
            return (
                0
                if not report["coverage"]["errors"]
                and not report["coverage"]["missing_catalog_apis"]
                else 1
            )
        ingest(args.manifest, args.label)
        return 0
    except (ValueError, RuntimeError, KeyError, OSError) as exc:
        print("Ingestion stopped:", str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
