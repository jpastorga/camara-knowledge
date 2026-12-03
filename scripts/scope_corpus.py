"""Publish a new immutable snapshot from the selected APIs' release catalog."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import shutil
from urllib.parse import quote

import psycopg
from psycopg.types.json import Jsonb
import yaml

from .camara.common import load_env, request, required, write_json
from .camara.corpus import digest, openapi_chunks, parse_openapi, postings, stable_id
from .ingest import PIPELINE_VERSION

APIS = {
    "sim-swap": "SimSwap",
    "device-swap": "DeviceSwap",
    "kyc-match": "KnowYourCustomerMatch",
    "kyc-fill-in": "KnowYourCustomerFill-in",
    "kyc-tenure": "Tenure",
    "location-retrieval": "DeviceLocation",
    "location-verification": "DeviceLocation",
    "number-verification": "NumberVerification",
}


def is_stable_release(row):
    return (
        not row.get("prerelease")
        and not row.get("experimental")
        and re.fullmatch(r"\d+\.\d+\.\d+(?:\+[\w.-]+)?", row["version"]) is not None
    )


def select_versions(rows, requested=None):
    requested = set(APIS if requested is None else requested)
    chosen = {}
    for row in rows:
        if row["api"] not in requested or not is_stable_release(row):
            continue
        key = (row["api"], row["version"])
        priority = (
            row["repository"] == APIS.get(row["api"]),
            row.get("date") or "",
            row["tag"],
        )
        previous = chosen.get(key)
        if previous is None or priority > previous[0]:
            chosen[key] = (priority, row)
    missing = requested - {api for api, _ in chosen}
    if missing:
        raise ValueError("Missing requested APIs: " + ", ".join(sorted(missing)))
    return [chosen[key][1] for key in sorted(chosen)]


def prepare(catalog_path, output):
    catalog_path, output = Path(catalog_path), Path(output)
    catalog = json.loads(catalog_path.read_text())
    if catalog.get("errors"):
        raise ValueError("Resolve release discovery errors before publishing")
    selected = select_versions(catalog["rows"])
    original = json.loads(Path("corpus/manifest.json").read_text())
    licenses = {row["name"]: row.get("license") for row in original["inventory"]}
    documents = []
    for row in selected:
        name = f"{row['repository']}-{row['sha']}.json"
        source = catalog_path.parent / "cache" / name
        destination = output.parent / "cache" / name
        if not source.exists():
            from .camara.discovery import GitHub

            GitHub(source.parent).archive(row["repository"], row["sha"])
        destination.parent.mkdir(parents=True, exist_ok=True)
        if source.resolve() != destination.resolve():
            shutil.copyfile(source, destination)
        files = json.loads(destination.read_text())
        text = files[row["path"]]
        spec = parse_openapi(row["path"], text)
        if spec is None or str(spec["info"]["version"]) != row["version"]:
            raise ValueError("Release catalog disagrees with pinned specification")
        experimental = bool(row.get("prerelease")) or bool(
            re.search(r"(?i)(alpha|beta|rc|dev)", row["version"])
        )
        documents.append(
            {
                "repository": row["repository"],
                "api": row["api"],
                "version": row["version"],
                "path": row["path"],
                "sha": row["sha"],
                "tag": row["tag"],
                "license": licenses.get(row["repository"]),
                "hash": digest(text),
                "source_url": f"https://github.com/camaraproject/{row['repository']}/blob/{row['sha']}/{quote(row['path'], safe='/')}",
                "experimental": experimental,
                "kind": "openapi",
                "compatibility": [],
                "cache": f"cache/{name}",
                "release_url": row["url"],
                "source_api": row.get("source_api", row["api"]),
            }
        )
    manifest = {
        "schema_version": 1,
        "organization": "camaraproject",
        "scope": "selected_apis",
        "requested_apis": sorted(APIS),
        "version_policy": "stable_only",
        "checked_at": catalog["checked_at"],
        "selections": [
            {
                key: row[key]
                for key in (
                    "repository",
                    "api",
                    "version",
                    "sha",
                    "tag",
                    "experimental",
                    "source_api",
                )
            }
            for row in documents
        ],
        "documents": documents,
        "inventory": [
            {"name": repo, "status": "included", "license": licenses.get(repo)}
            for repo in sorted({row["repository"] for row in documents})
        ],
        "coverage": {
            "complete": True,
            "scope": "selected_apis",
            "api_count": len(APIS),
            "api_version_count": len(documents),
            "errors": [],
            "missing_catalog_apis": [],
        },
    }
    write_json(output, manifest)
    print(json.dumps({"manifest": str(output), **manifest["coverage"]}), flush=True)


def cache_embeddings(chunks, root, model):
    unique = {digest(model + row["title"] + row["content"]): row for row in chunks}
    vectors = {}
    pending = []
    for key, chunk in unique.items():
        path = root / "embeddings" / f"{key}.json"
        if path.exists():
            vectors[key] = json.loads(path.read_text())
        else:
            pending.append((key, chunk))
    for offset in range(0, len(pending), 32):
        batch = pending[offset : offset + 32]
        response = request(
            "https://api.openai.com/v1/embeddings",
            method="POST",
            headers={"Authorization": "Bearer " + required("OPENAI_API_KEY")},
            data={
                "model": model,
                "input": [row["title"] + "\n" + row["content"] for _, row in batch],
                "dimensions": 768,
                "encoding_format": "float",
            },
        )
        indexed = {
            item["index"]: item["embedding"] for item in response.get("data", [])
        }
        if set(indexed) != set(range(len(batch))):
            raise ValueError("Incomplete batch embeddings")
        for index, (key, _) in enumerate(batch):
            vectors[key] = indexed[index]
        print(
            f"Embedded {min(offset + 32, len(pending))}/{len(pending)} new unique chunks",
            flush=True,
        )
    for key, vector in vectors.items():
        if len(vector) != 768 or any(
            type(v) not in (int, float) or not math.isfinite(v) for v in vector
        ):
            raise ValueError("Invalid embedding vector")
        norm = math.hypot(*vector)
        if not norm or not math.isfinite(norm):
            raise ValueError("Invalid embedding norm")
        vectors[key] = [value / norm for value in vector]
        write_json(root / "embeddings" / f"{key}.json", vectors[key])
    return vectors


def publish(manifest_path):
    path = Path(manifest_path)
    manifest = json.loads(path.read_text())
    if manifest.get("scope") != "selected_apis" or set(
        manifest.get("requested_apis", [])
    ) != set(APIS):
        raise ValueError("Unexpected corpus scope")
    documents = manifest["documents"]
    if manifest.get("version_policy") != "stable_only" or not all(
        is_stable_release(row) for row in documents + manifest["selections"]
    ):
        raise ValueError("Only stable API versions may be published")
    if not manifest["coverage"]["complete"] or {row["api"] for row in documents} != set(
        APIS
    ):
        raise ValueError("Incomplete selected corpus")
    pairs = {(row["api"], row["version"]) for row in documents}
    if pairs != {(row["api"], row["version"]) for row in manifest["selections"]} or len(
        pairs
    ) != len(documents):
        raise ValueError("Incomplete or duplicate selected versions")
    model = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
    identity = digest(
        json.dumps(
            {
                "documents": documents,
                "model": model,
                "dimensions": 768,
                "pipeline_version": PIPELINE_VERSION,
            },
            sort_keys=True,
        )
    )
    snapshot = stable_id("camara-selected-snapshot", identity)
    with psycopg.connect(required("DATABASE_URL"), connect_timeout=10) as db:
        found = db.execute(
            "select status from public.ck_snapshots where id=%s", (snapshot,)
        ).fetchone()
        if found:
            if found[0] != "complete":
                raise ValueError("Existing snapshot is not complete")
            print(
                json.dumps({"snapshot": snapshot, "already_complete": True}), flush=True
            )
            return
    chunks = []
    for item in documents:
        files = json.loads((path.parent / item["cache"]).read_text())
        if digest(files[item["path"]]) != item["hash"]:
            raise ValueError("Pinned source hash mismatch")
        spec = parse_openapi(item["path"], files[item["path"]])
        external = {}
        for name, text in files.items():
            if name.lower().endswith((".yaml", ".yml", ".json")):
                try:
                    external[name] = yaml.safe_load(text)
                except yaml.YAMLError:
                    pass
        doc_id = stable_id(snapshot, item["repository"], item["sha"], item["path"])
        item["id"] = doc_id
        produced = openapi_chunks(spec, documents=external, source_path=item["path"])
        for index, chunk in enumerate(produced):
            counts = postings(chunk["title"] + "\n" + chunk["content"])
            if counts:
                chunks.append(
                    {
                        **chunk,
                        "id": stable_id(doc_id, index, digest(chunk["content"])),
                        "document": item,
                        "counts": counts,
                        "section": index,
                    }
                )
        if not any(row["document"] is item for row in chunks):
            raise ValueError(
                "A selected API specification produced no searchable chunks"
            )
    vectors = cache_embeddings(chunks, path.parent, model)
    coverage = {
        **manifest["coverage"],
        "documents_indexed": len(documents),
        "chunks_indexed": len(chunks),
    }
    label = (
        f"CAMARA · 8 APIs · {len(documents)} versiones estables · secciones · "
        + datetime.now(timezone.utc).strftime("%Y-%m-%d")
    )
    with psycopg.connect(required("DATABASE_URL"), connect_timeout=10) as db:
        db.execute("set local statement_timeout = '60s'")
        db.execute(
            "insert into public.ck_snapshots(id,label,status,embedding_model,embedding_dimensions,manifest) values(%s,%s,'building',%s,768,%s)",
            (
                snapshot,
                label,
                model,
                Jsonb(
                    {
                        **manifest,
                        "identity": identity,
                        "pipeline_version": PIPELINE_VERSION,
                    }
                ),
            ),
        )
        for repo in manifest["inventory"]:
            db.execute(
                "insert into public.ck_repositories(snapshot_id,name,license,status,details) values(%s,%s,%s,%s,%s)",
                (snapshot, repo["name"], repo["license"], repo["status"], Jsonb(repo)),
            )
        with db.cursor().copy(
            "COPY public.ck_documents(id,snapshot_id,repository,api,version,experimental,path,sha,hash,source_url,license) FROM STDIN"
        ) as copy:
            for item in documents:
                copy.write_row(
                    [item["id"], snapshot]
                    + [
                        item[key]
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
                    ]
                )
        with db.cursor().copy(
            "COPY public.ck_chunks(id,snapshot_id,document_id,api,version,title,content,source_url,embedding,length,metadata) FROM STDIN"
        ) as copy:
            for chunk in chunks:
                item = chunk["document"]
                vector = vectors[digest(model + chunk["title"] + chunk["content"])]
                copy.write_row(
                    [
                        chunk["id"],
                        snapshot,
                        item["id"],
                        item["api"],
                        item["version"],
                        chunk["title"],
                        chunk["content"],
                        item["source_url"],
                        json.dumps(vector),
                        sum(chunk["counts"].values()),
                        json.dumps(
                            {
                                "experimental": item["experimental"],
                                "section": chunk["section"],
                                "kind": chunk.get("kind"),
                                "section_path": chunk.get("section_path"),
                            }
                        ),
                    ]
                )
        with db.cursor().copy(
            "COPY public.ck_postings(chunk_id,term,tf) FROM STDIN"
        ) as copy:
            for chunk in chunks:
                for term, count in chunk["counts"].items():
                    copy.write_row((chunk["id"], term, count))
        db.execute(
            "select public.ck_finalize_snapshot(%s,%s)", (snapshot, Jsonb(coverage))
        )
        actual = db.execute(
            "select distinct api from public.ck_chunks where snapshot_id=%s",
            (snapshot,),
        ).fetchall()
        if {row[0] for row in actual} != set(APIS):
            raise ValueError("Published data does not match the requested APIs")
    write_json(
        path.parent / "selected-ingestion-report.json",
        {"snapshot": snapshot, "label": label, **coverage},
    )
    print(json.dumps({"snapshot": snapshot, "label": label, **coverage}), flush=True)


def main():
    load_env()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "publish"])
    parser.add_argument("--catalog", default="corpus/selected-versions.json")
    parser.add_argument("--manifest", default="corpus/selected-manifest.json")
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.catalog, args.manifest)
    else:
        publish(args.manifest)


if __name__ == "__main__":
    main()
