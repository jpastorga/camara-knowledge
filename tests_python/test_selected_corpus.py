import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from scripts.scope_corpus import APIS, publish, select_versions


class SelectedCorpusTests(unittest.TestCase):
    def test_keeps_only_stable_versions_and_prefers_the_current_repository_for_duplicates(
        self,
    ):
        rows = [
            {
                "api": "kyc-match",
                "version": "0.3.0",
                "repository": "KnowYourCustomer",
                "date": "2026-01-01",
                "tag": "r2.2",
            },
            {
                "api": "kyc-match",
                "version": "0.3.0",
                "repository": "KnowYourCustomerMatch",
                "date": "2025-01-01",
                "tag": "r1.2",
            },
            {
                "api": "kyc-match",
                "version": "1.0.0-rc.1",
                "repository": "KnowYourCustomerMatch",
                "date": "2026-02-01",
                "tag": "r2.1",
            },
            {
                "api": "other-api",
                "version": "1.0.0",
                "repository": "Other",
                "date": "2026-01-01",
                "tag": "r1.2",
            },
        ]
        selected = select_versions(rows, {"kyc-match"})
        self.assertEqual({row["version"] for row in selected}, {"0.3.0"})
        self.assertTrue(
            all(row["repository"] == "KnowYourCustomerMatch" for row in selected)
        )

    def test_ignores_prerelease_tags_even_when_the_api_version_looks_stable(self):
        rows = [
            {
                "api": "kyc-match",
                "version": "0.3.0",
                "repository": "KnowYourCustomer",
                "date": "2025-01-01",
                "tag": "r1.2",
            },
            {
                "api": "kyc-match",
                "version": "0.3.0",
                "repository": "KnowYourCustomerMatch",
                "date": "2026-01-01",
                "tag": "r2.1",
                "prerelease": True,
            },
            {
                "api": "kyc-match",
                "version": "1.0.0",
                "repository": "KnowYourCustomerMatch",
                "date": "2026-01-01",
                "tag": "r2.2",
                "experimental": True,
            },
        ]
        selected = select_versions(rows, {"kyc-match"})
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]["repository"], "KnowYourCustomer")

    def test_rejects_experimental_documents_before_any_database_access(self):
        documents = [
            {"api": api, "version": "1.0.0", "experimental": False} for api in APIS
        ]
        documents[0]["version"] = "1.0.0-rc.1"
        manifest = {
            "scope": "selected_apis",
            "requested_apis": list(APIS),
            "version_policy": "stable_only",
            "coverage": {"complete": True},
            "documents": documents,
            "selections": documents,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.json"
            path.write_text(json.dumps(manifest))
            with patch("scripts.scope_corpus.psycopg.connect") as connect:
                with self.assertRaisesRegex(ValueError, "stable"):
                    publish(path)
                connect.assert_not_called()

    def test_missing_requested_api_prevents_publication(self):
        with self.assertRaisesRegex(ValueError, "sim-swap"):
            select_versions([], {"sim-swap"})

    def test_unversioned_work_in_progress_is_not_a_published_version(self):
        rows = [
            {
                "api": "sim-swap",
                "version": "wip",
                "repository": "SimSwap",
                "date": "2026-01-01",
                "tag": "r5.1",
            }
        ]
        with self.assertRaises(ValueError):
            select_versions(rows, {"sim-swap"})
