import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import scripts.ingest as module
from scripts.camara.corpus import digest


class VersionedPipelineTests(unittest.TestCase):
    def test_completed_and_interrupted_snapshots_are_isolated_when_pipeline_changes(
        self,
    ):
        class DB:
            def __init__(self):
                self.snapshots = {}
                self.chunks = {}
                self.fail = False

            def call(self, path, method="GET", data=None, prefer=None):
                if path.startswith("ck_snapshots?"):
                    row = self.snapshots.get(path.split("id=eq.")[1].split("&")[0])
                    return [row] if row else []
                if path.startswith("ck_chunks?"):
                    row = self.chunks.get(path.split("id=eq.")[1].split("&")[0])
                    return [row] if row else []
                if path == "ck_ingestion_runs":
                    return [{"id": "run"}]
                return []

            def upsert(self, table, rows, conflict="id"):
                if table == "ck_snapshots":
                    self.snapshots[rows[0]["id"]] = rows[0]
                if table == "ck_chunks":
                    self.chunks[rows[0]["id"]] = rows[0]
                if table == "ck_postings" and self.fail:
                    self.fail = False
                    raise RuntimeError("interrupted")

            def rpc(self, name, params):
                self.snapshots[params["p_snapshot"]]["status"] = "complete"

        for interrupted in [False, True]:
            with (
                self.subTest(interrupted=interrupted),
                tempfile.TemporaryDirectory() as tmp,
            ):
                root = Path(tmp)
                text = "# Authentication\nUse bearer tokens."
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
                db = DB()
                db.fail = interrupted
                with (
                    patch("scripts.ingest.Supabase", return_value=db),
                    patch("scripts.ingest.embedding", return_value=[1.0] + [0.0] * 767),
                ):
                    with patch.object(
                        module, "PIPELINE_VERSION", "test-v1", create=True
                    ):
                        if interrupted:
                            with self.assertRaises(ValueError):
                                module.ingest(path)
                        else:
                            module.ingest(path)
                    old_id = next(iter(db.snapshots))
                    with patch.object(
                        module, "PIPELINE_VERSION", "test-v2", create=True
                    ):
                        new_id = module.ingest(path)
                    self.assertNotEqual(old_id, new_id)
                    self.assertEqual(
                        db.snapshots[old_id]["status"],
                        "building" if interrupted else "complete",
                    )
                    self.assertEqual(
                        db.snapshots[new_id]["manifest"]["pipeline_version"], "test-v2"
                    )
