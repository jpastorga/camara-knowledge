import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from scripts.ingest import ingest
from scripts.camara.corpus import digest


class PinnedCacheTests(unittest.TestCase):
    def test_missing_cache_is_restored_from_exact_manifest_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            text = "# Authentication\nUse bearer tokens."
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
                        "sha": "pinned-sha",
                        "hash": digest(text),
                        "source_url": "https://github.com/camaraproject/Example/blob/pinned-sha/README.md",
                        "license": "Apache-2.0",
                        "kind": "markdown",
                        "cache": "cache/Example-pinned-sha.json",
                    }
                ],
            }
            file = root / "manifest.json"
            file.write_text(json.dumps(manifest))
            db = Mock()
            db.call.side_effect = lambda path, *a, **k: (
                [{"id": "run"}] if path == "ck_ingestion_runs" else []
            )
            github = Mock()

            def restore(repo, sha):
                self.assertEqual((repo, sha), ("Example", "pinned-sha"))
                cache = root / "cache"
                cache.mkdir(exist_ok=True)
                (cache / "Example-pinned-sha.json").write_text(
                    json.dumps({"README.md": text})
                )
                return {"README.md": text}

            github.archive.side_effect = restore
            with (
                patch("scripts.ingest.Supabase", return_value=db),
                patch("scripts.ingest.embedding", return_value=[1.0] + [0.0] * 767),
                patch("scripts.camara.discovery.GitHub", return_value=github),
            ):
                ingest(file)
            github.archive.assert_called_once_with("Example", "pinned-sha")
            github.commit.assert_not_called()
            db.rpc.assert_called_once()
