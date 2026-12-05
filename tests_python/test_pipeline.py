import math
import unittest
import tempfile
import json
import yaml
from pathlib import Path
from unittest.mock import patch
from scripts.camara.corpus import (
    markdown_chunks,
    openapi_chunks,
    stable_id,
    tokenize,
    select_releases,
)
from scripts.camara.retrieval import rrf, rerank_documents
from scripts.camara.metrics import metrics


class CorpusTests(unittest.TestCase):
    def test_tokenizer_preserves_identifiers(self):
        self.assertEqual(
            tokenize("POST /verify-number operationId check_sim_swap"),
            ["post", "verify", "number", "operationid", "check_sim_swap"],
        )

    def test_markdown_and_large_blocks_keep_heading(self):
        result = markdown_chunks(
            "# Auth\nHello\n## OAuth\n" + ("token " * 2000), max_chars=400
        )
        self.assertGreater(len(result), 2)
        self.assertTrue(all("OAuth" in c["title"] for c in result[1:]))
        self.assertTrue(all(len(c["content"]) <= 600 for c in result))

    def test_local_refs_and_cycles(self):
        spec = {
            "openapi": "3.0.3",
            "info": {"title": "Example", "version": "1"},
            "paths": {
                "/check": {
                    "post": {
                        "operationId": "check",
                        "responses": {"200": {"$ref": "#/components/responses/Ok"}},
                    }
                }
            },
            "components": {
                "responses": {
                    "Ok": {
                        "description": "Success",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/Node"}
                            }
                        },
                    }
                },
                "schemas": {
                    "Node": {
                        "type": "object",
                        "properties": {"child": {"$ref": "#/components/schemas/Node"}},
                    }
                },
            },
        }
        result = openapi_chunks(spec)
        response = next(chunk for chunk in result if chunk.get("kind") == "response")
        self.assertIn("Success", response["content"])
        self.assertIn("#/components/schemas/Node", response["content"])
        self.assertTrue(any(c["title"].startswith("Schema") for c in result))

    def test_fully_expanded_operation_models_are_not_duplicated_as_schema_results(self):
        spec = {
            "openapi": "3.0.3",
            "info": {"title": "SIM Swap", "version": "2.2.0"},
            "paths": {
                "/check": {
                    "post": {
                        "operationId": "checkSimSwap",
                        "requestBody": {
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "$ref": "#/components/schemas/CheckRequest"
                                    }
                                }
                            }
                        },
                        "responses": {"200": {"$ref": "#/components/responses/Ok"}},
                    }
                }
            },
            "components": {
                "responses": {
                    "Ok": {
                        "description": "SIM swap status",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/CheckResult"}
                            }
                        },
                    }
                },
                "schemas": {
                    "CheckRequest": {
                        "type": "object",
                        "properties": {
                            "maxAge": {
                                "type": "integer",
                                "maximum": 2400,
                                "description": "Hours to check",
                            }
                        },
                    },
                    "CheckResult": {
                        "type": "object",
                        "properties": {
                            "swapped": {
                                "type": "boolean",
                                "description": "Whether the SIM card was swapped",
                            }
                        },
                    },
                    "Unreferenced": {
                        "description": "An independent definition that must remain searchable",
                        "type": "string",
                    },
                },
            },
        }
        result = openapi_chunks(spec, source_path="code/API_definitions/sim-swap.yaml")
        titles = [chunk["title"] for chunk in result]
        self.assertNotIn("Schema CheckRequest", titles)
        self.assertNotIn("Schema CheckResult", titles)
        self.assertIn("Schema Unreferenced", titles)
        operation = "\n".join(
            chunk["content"]
            for chunk in result
            if chunk.get("kind") in ("overview", "request", "response")
        )
        for evidence in [
            "maxAge",
            "2400",
            "Hours to check",
            "swapped",
            "Whether the SIM card was swapped",
        ]:
            self.assertIn(evidence, operation)

    def test_external_repository_refs_and_cycles(self):
        spec = {
            "openapi": "3.0.3",
            "info": {"title": "Example", "version": "1"},
            "paths": {
                "/check": {
                    "get": {"responses": {"200": {"$ref": "../common.yaml#/Ok"}}}
                }
            },
        }
        external = {
            "code/common.yaml": {
                "Ok": {
                    "description": "Resolved external response",
                    "schema": {"$ref": "../outside.yaml"},
                }
            }
        }
        result = openapi_chunks(
            spec, documents=external, source_path="code/API_definitions/check.yaml"
        )
        response = next(chunk for chunk in result if chunk.get("kind") == "response")
        self.assertIn("Resolved external response", response["content"])
        self.assertIn("../outside.yaml", response["content"])

    def test_operation_sections_keep_request_success_and_errors_separate_with_context(
        self,
    ):
        spec = {
            "openapi": "3.0.3",
            "info": {"title": "SIM Swap", "version": "2.2.0"},
            "paths": {
                "/check": {
                    "post": {
                        "operationId": "checkSimSwap",
                        "summary": "Check whether a SIM was swapped",
                        "requestBody": {
                            "required": True,
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {
                                            "maxAge": {
                                                "type": "integer",
                                                "maximum": 2400,
                                            }
                                        },
                                    }
                                }
                            },
                        },
                        "responses": {
                            "200": {
                                "description": "Success",
                                "content": {
                                    "application/json": {
                                        "schema": {
                                            "type": "object",
                                            "properties": {
                                                "swapped": {"type": "boolean"}
                                            },
                                        }
                                    }
                                },
                            },
                            "400": {
                                "description": "Invalid request",
                                "content": {
                                    "application/json": {
                                        "example": {"code": "INVALID_ARGUMENT"}
                                    }
                                },
                            },
                        },
                    }
                }
            },
        }
        chunks = openapi_chunks(spec)
        self.assertEqual(
            {chunk.get("kind") for chunk in chunks}, {"overview", "request", "response"}
        )
        for chunk in chunks:
            parsed = yaml.safe_load(chunk["content"])
            self.assertEqual(
                (parsed["api"], parsed["version"], parsed["method"], parsed["path"]),
                ("SIM Swap", "2.2.0", "POST", "/check"),
            )
            self.assertLessEqual(len(chunk["content"]), 6000)
        request = next(chunk for chunk in chunks if chunk["kind"] == "request")
        self.assertIn("maxAge", request["content"])
        self.assertNotIn("INVALID_ARGUMENT", request["content"])
        success = next(
            chunk for chunk in chunks if chunk["section_path"] == "/responses/200"
        )
        self.assertIn("swapped", success["content"])
        self.assertNotIn("INVALID_ARGUMENT", success["content"])
        self.assertEqual(chunks, openapi_chunks(spec))

    def test_large_schema_splits_at_fields_without_losing_definitions_or_yaml_structure(
        self,
    ):
        properties = {
            f"field_{i}": {
                "type": "string",
                "description": f"Field {i} explanation " + ("details " * 40),
            }
            for i in range(80)
        }
        spec = {
            "openapi": "3.0.3",
            "info": {"title": "KYC Match", "version": "1.0.0"},
            "paths": {
                "/match": {
                    "post": {
                        "operationId": "kycMatch",
                        "requestBody": {
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "required": ["field_0"],
                                        "properties": properties,
                                    }
                                }
                            }
                        },
                        "responses": {"200": {"description": "Matched"}},
                    }
                }
            },
        }
        chunks = [
            chunk for chunk in openapi_chunks(spec) if chunk.get("kind") == "request"
        ]
        self.assertGreater(len(chunks), 1)
        found = {}
        for chunk in chunks:
            parsed = yaml.safe_load(chunk["content"])
            self.assertLessEqual(len(chunk["content"]), 6000)
            self.assertEqual(parsed["path"], "/match")
            self.assertTrue(chunk["section_path"].startswith("/requestBody"))
            if chunk["section_path"].endswith("/properties"):
                found.update(parsed["data"])
                self.assertEqual(parsed["parent_constraints"]["required"], ["field_0"])
        self.assertEqual(found, properties)

    def test_nested_schema_constraints_and_long_descriptions_survive_chunking(self):
        description = (
            "First paragraph with meaningful details.\n\nSecond paragraph with more details.\n"
            * 160
        )
        schema = {"type": "string", "description": description}
        for _ in range(18):
            schema = {
                "type": "object",
                "required": ["child"],
                "properties": {"child": schema},
            }
        spec = {
            "openapi": "3.0.3",
            "info": {"title": "Deep API", "version": "1.0.0"},
            "paths": {
                "/check": {
                    "post": {
                        "operationId": "deepCheck",
                        "requestBody": {
                            "content": {"application/json": {"schema": schema}}
                        },
                        "responses": {"200": {"description": "Success"}},
                    }
                }
            },
        }
        chunks = openapi_chunks(spec)
        self.assertTrue(all(len(chunk["content"]) <= 6000 for chunk in chunks))
        parts = []
        for chunk in chunks:
            parsed = yaml.safe_load(chunk["content"])
            self.assertNotIn("$ref_note", chunk["content"])
            if parsed["kind"] == "request" and parsed["section_path"].endswith(
                "/description"
            ):
                self.assertEqual(parsed["parent_constraints"]["type"], "string")
                parts.append((parsed["text_part"], parsed["data"]))
        self.assertGreater(len(parts), 1)
        self.assertEqual("".join(text for _, text in sorted(parts)), description)

    def test_stable_ids_and_separate_snapshots(self):
        self.assertEqual(stable_id("a", "b"), stable_id("a", "b"))
        self.assertNotEqual(stable_id("a", "b"), stable_id("a", "c"))

    def test_latest_release_per_api_keeps_api_missing_from_newest_release(self):
        scans = [
            ({"tag_name": "r2", "prerelease": False}, {"a": {"version": "2"}}),
            (
                {"tag_name": "r1", "prerelease": False},
                {"a": {"version": "1"}, "b": {"version": "1"}},
            ),
        ]
        selected = select_releases({"a": {}, "b": {}}, scans)
        self.assertEqual(selected["a"][0]["tag_name"], "r2")
        self.assertEqual(selected["b"][0]["tag_name"], "r1")


class RetrievalTests(unittest.TestCase):
    def test_rrf_deduplicates_and_uses_stable_ties(self):
        a = {"id": "a", "score": 4}
        b = {"id": "b", "score": 2}
        result = rrf([a, b], [b, a])
        self.assertEqual([r["id"] for r in result], ["a", "b"])
        self.assertAlmostEqual(result[0]["score"], 1 / 61 + 1 / 62)
        self.assertEqual(result[0]["hybrid_rank"], 1)

    def test_rerank_mapping(self):
        rows = [
            {"id": "a", "api": "A", "version": "1", "title": "T", "content": "C"},
            {"id": "b", "api": "B", "version": "2", "title": "U", "content": "D"},
        ]
        docs = rerank_documents(rows)
        self.assertEqual(docs[0], "API: A\nVersion: 1\nTitle: T\n\nC")


class EvaluationTests(unittest.TestCase):
    def test_metrics_known_ranking(self):
        result = metrics(["x", "b", "a"], {"x": 0, "a": 2, "b": 1})
        self.assertEqual(result["recall_at_5"], 1)
        self.assertEqual(result["mrr"], 0.5)
        expected = (1 / math.log2(3) + 3 / math.log2(4)) / (3 + 1 / math.log2(3))
        self.assertAlmostEqual(result["ndcg_at_10"], expected)

    def test_no_answer_excluded_from_ranking_metrics(self):
        self.assertIsNone(metrics(["a"], {})["mrr"])


class DiscoveryTests(unittest.TestCase):
    def test_github_pagination_reads_following_pages(self):
        from scripts.camara.discovery import GitHub

        gh = object.__new__(GitHub)
        calls = []

        def api(path):
            calls.append(path)
            return (
                [{"id": i} for i in range(100)] if "&page=1" in path else [{"id": 100}]
            )

        gh.api = api
        result = gh.pages("orgs/camaraproject/repos?type=public")
        self.assertEqual(len(result), 101)
        self.assertEqual(len(calls), 2)
        self.assertIn("page=2", calls[1])

    def test_specs_are_identified_by_contents(self):
        from scripts.camara.corpus import parse_openapi

        self.assertIsNotNone(
            parse_openapi(
                "unknown.yaml",
                "openapi: 3.0.3\ninfo:\n  title: Example\n  version: 1.0.0\npaths: {}",
            )
        )
        self.assertIsNone(parse_openapi("api.yaml", "name: unrelated yaml"))


class LiveCoverageRegressionTests(unittest.TestCase):
    def test_broken_fixture_does_not_poison_real_api_repository(self):
        from scripts.camara.discovery import GitHub

        gh = object.__new__(GitHub)
        gh.archive = lambda *_: {
            "tests/fixtures/broken.yaml": "openapi: [broken",
            "documentation/SupportingDocuments/broken.yaml": "openapi: [broken",
            "code/API_definitions/real.yaml": "openapi: 3.0.3\ninfo: {title: Real, version: 1}\npaths: {/real: {get: {responses: {}}}}",
        }
        self.assertEqual(list(gh.specs("Real", "sha")), ["real"])

    def test_broken_canonical_definition_still_blocks(self):
        from scripts.camara.discovery import GitHub

        gh = object.__new__(GitHub)
        gh.archive = lambda *_: {"code/API_definitions/real.yaml": "openapi: [broken"}
        with self.assertRaises(ValueError):
            gh.specs("Real", "sha")

    def test_supporting_schema_is_not_an_api(self):
        from scripts.camara.discovery import GitHub

        gh = object.__new__(GitHub)
        gh.archive = lambda *_: {
            "code/modules/shared.yaml": "openapi: 3.0.3\ninfo: {title: Shared, version: 1}\ncomponents: {schemas: {}}"
        }
        self.assertEqual(gh.specs("Real", "sha"), {})

    def test_non_api_metadata_exclusions_and_real_sandbox(self):
        from scripts.camara.discovery import repository_exclusion

        self.assertIsNotNone(
            repository_exclusion(
                {
                    "name": "project-administration",
                    "description": "Repository for project-administration tooling",
                }
            )
        )
        self.assertIsNotNone(
            repository_exclusion(
                {
                    "name": "APIBacklog",
                    "description": "Repository to maintain the API Backlog for CAMARA",
                }
            )
        )
        self.assertIsNotNone(
            repository_exclusion(
                {
                    "name": "Provider",
                    "description": "Provider Implementation of QualityOnDemand",
                }
            )
        )
        self.assertIsNotNone(
            repository_exclusion({"name": "Template", "is_template": True})
        )
        self.assertIsNotNone(
            repository_exclusion(
                {"name": "ReleaseTest"},
                {"README.md": "It is not an actual API repository."},
            )
        )
        self.assertIsNone(
            repository_exclusion(
                {"name": "Real", "description": "Sandbox API repository"}
            )
        )

    def test_renamed_main_prefers_existing_published_api(self):
        current = {"device-media-streaming-rate": {"aliases": ["media-streaming-rate"]}}
        scans = [
            (
                {"tag_name": "r1.1", "prerelease": True},
                {"media-streaming-rate": {"version": "0.1.0-alpha.1"}},
            )
        ]
        self.assertEqual(
            select_releases(current, scans)["device-media-streaming-rate"][0][
                "tag_name"
            ],
            "r1.1",
        )

    def test_shared_guidance_uses_stable_release_after_newer_prerelease(self):
        from scripts.camara.discovery import discover

        class GH:
            def __init__(self, cache):
                self.cache = Path(cache)

            def pages(self, path):
                if path.startswith("orgs/"):
                    return [
                        {
                            "name": "Commonalities",
                            "default_branch": "main",
                            "license": {"spdx_id": "Apache-2.0"},
                        }
                    ]
                return [
                    {
                        "tag_name": "r5.1",
                        "prerelease": True,
                        "published_at": "2026-11-01",
                    },
                    {
                        "tag_name": "r4.4",
                        "prerelease": False,
                        "published_at": "2026-10-01",
                    },
                ]

            def catalog(self):
                return {"apis": {}}

            def commit(self, repo, ref):
                return ref + "sha"

            def archive(self, repo, sha):
                return {"README.md": "# Common guidance"}

            def specs(self, repo, sha):
                return {}

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("scripts.camara.discovery.GitHub", GH),
        ):
            manifest = discover(Path(tmp) / "manifest.json")
        self.assertEqual(manifest["selections"][0]["tag"], "r4.4")
        self.assertFalse(manifest["selections"][0]["experimental"])

    def test_catalog_known_moves_resolved_but_unknown_missing_blocks(self):
        from scripts.camara.discovery import reconcile_catalog

        official = {
            "apis": {
                "ConnectivityInsights": ["application-profiles"],
                "QualityOnDemand": ["qos-profiles", "unexpected-api"],
                "WebRTC": ["webrtc-events"],
            }
        }
        selections = [
            {"repository": "ApplicationProfiles", "api": "application-profiles"},
            {"repository": "QoSProfiles", "api": "qos-profiles"},
            {"repository": "WebRTC", "api": "webrtc-events-subscriptions"},
        ]
        missing, resolved = reconcile_catalog(
            official,
            selections,
            {
                "ConnectivityInsights",
                "QualityOnDemand",
                "WebRTC",
                "ApplicationProfiles",
                "QoSProfiles",
            },
        )
        self.assertEqual(
            missing, [{"repository": "QualityOnDemand", "api": "unexpected-api"}]
        )
        self.assertEqual(len(resolved), 3)
        self.assertTrue(
            all(
                r["evidence_url"].startswith("https://github.com/") and r["evidence"]
                for r in resolved
            )
        )


class ResumeTests(unittest.TestCase):
    def test_empty_markdown_is_audited_without_blocking_publication(self):
        from scripts.ingest import ingest
        from scripts.camara.corpus import digest

        class DB:
            def __init__(self):
                self.documents = []
                self.coverage = None

            def call(self, path, method="GET", data=None, prefer=None):
                if path == "ck_ingestion_runs":
                    return [{"id": "run"}]
                return []

            def upsert(self, table, rows, conflict="id"):
                if table == "ck_documents":
                    self.documents.extend(rows)

            def rpc(self, name, params):
                self.coverage = params["p_coverage"]

        db = DB()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            texts = {
                "README.md": "# Authentication\nUse bearer tokens.",
                "empty.md": " \n",
            }
            (root / "cache.json").write_text(json.dumps(texts))
            docs = [
                {
                    "repository": "Example",
                    "api": "Example",
                    "version": "1",
                    "experimental": False,
                    "path": name,
                    "sha": "abc",
                    "hash": digest(text),
                    "source_url": "https://github.com/camaraproject/Example/blob/abc/"
                    + name,
                    "license": "Apache-2.0",
                    "kind": "markdown",
                    "cache": "cache.json",
                }
                for name, text in texts.items()
            ]
            path = root / "manifest.json"
            path.write_text(
                json.dumps(
                    {
                        "scope": "all",
                        "coverage": {"complete": True},
                        "inventory": [],
                        "selections": [],
                        "documents": docs,
                    }
                )
            )
            with (
                patch("scripts.ingest.Supabase", return_value=db),
                patch(
                    "scripts.ingest.embedding", return_value=[1.0] + [0.0] * 767
                ) as embed,
            ):
                ingest(path)
            self.assertEqual(embed.call_count, 1)
            self.assertEqual(len(db.documents), 2)
            self.assertTrue(db.coverage["complete"])
            self.assertEqual(db.coverage["documents_indexed"], 2)
            self.assertEqual(db.coverage["empty_documents"][0]["path"], "empty.md")
            self.assertEqual(db.coverage["index_errors"], [])

    def test_interrupted_posting_batch_repairs_without_reembedding_and_freezes_complete_snapshot(
        self,
    ):
        from scripts.ingest import ingest
        from scripts.camara.corpus import digest

        class DB:
            def __init__(self):
                self.snapshot = None
                self.chunks = {}
                self.fail = True
                self.postings = 0

            def call(self, path, method="GET", data=None, prefer=None):
                if path.startswith("ck_snapshots?"):
                    return [self.snapshot] if self.snapshot else []
                if path.startswith("ck_chunks?"):
                    return list(self.chunks.values())
                if path == "ck_ingestion_runs":
                    return [{"id": "run"}]
                return []

            def upsert(self, table, rows, conflict="id"):
                if table == "ck_snapshots":
                    self.snapshot = rows[0]
                if table == "ck_chunks":
                    self.chunks[rows[0]["id"]] = rows[0]
                if table == "ck_postings":
                    self.postings += 1
                    if self.fail:
                        self.fail = False
                        raise RuntimeError("interrupted batch")

            def rpc(self, name, params):
                self.snapshot["status"] = "complete"

        db = DB()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            text = "# Authentication\nUse bearer token."
            (root / "cache.json").write_text(json.dumps({"README.md": text}))
            manifest = {
                "scope": "all",
                "coverage": {"complete": True},
                "inventory": [],
                "selections": [],
                "documents": [
                    {
                        "repository": "Example",
                        "api": "Example",
                        "version": "1",
                        "experimental": False,
                        "path": "README.md",
                        "sha": "abc",
                        "hash": digest(text),
                        "source_url": "https://github.com/camaraproject/Example/blob/abc/README.md",
                        "license": "Apache-2.0",
                        "kind": "markdown",
                        "cache": "cache.json",
                    }
                ],
            }
            path = root / "manifest.json"
            path.write_text(json.dumps(manifest))
            with (
                patch("scripts.ingest.Supabase", return_value=db),
                patch(
                    "scripts.ingest.embedding", return_value=[1.0] + [0.0] * 767
                ) as embed,
            ):
                with self.assertRaises(ValueError):
                    ingest(path)
                self.assertEqual(db.snapshot["status"], "building")
                first = ingest(path)
                self.assertEqual(db.snapshot["status"], "complete")
                second = ingest(path)
                self.assertEqual(first, second)
                self.assertEqual(embed.call_count, 1)
                self.assertEqual(db.postings, 2)


if __name__ == "__main__":
    unittest.main()
