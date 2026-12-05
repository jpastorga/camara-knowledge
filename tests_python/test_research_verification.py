import copy
import hashlib
from pathlib import Path
import tempfile
import unittest

from scripts.verify_research import METRICS, check_hashes, compare_reports


def report():
    values = dict.fromkeys(METRICS, 1.0)
    return {
        "snapshot": "snapshot-a",
        "summary": [{"method": "bm25", "evaluated_queries": 1, **values}],
        "per_query": [{"query_id": "q1", "method": "bm25", **values}],
        "no_answer": [{"query_id": "q2", "method": "bm25", **dict.fromkeys(METRICS)}],
    }


class ResearchVerificationTests(unittest.TestCase):
    def test_detects_tampering_but_distinguishes_updated_navigation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "result.json").write_text("original")
            digest = hashlib.sha256(b"original").hexdigest()
            (root / "README.md").write_text("updated navigation")
            expected = {"result.json": digest, "README.md": digest}
            result = check_hashes(root, expected)
            self.assertEqual(result["failures"], [])
            self.assertEqual(result["changed_navigation_files"], ["README.md"])
            (root / "result.json").write_text("changed")
            self.assertEqual(len(check_hashes(root, expected)["failures"]), 1)

    def test_rejects_missing_or_escaping_manifest_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            result = check_hashes(
                Path(directory), {"missing.json": "x", "../outside": "x"}
            )
            self.assertEqual(len(result["failures"]), 2)

    def test_detects_metric_drift_and_does_not_equate_na_with_zero(self):
        expected = report()
        self.assertEqual(compare_reports(copy.deepcopy(expected), expected), [])
        actual = copy.deepcopy(expected)
        actual["per_query"][0]["ndcg_at_10"] = 0.9
        actual["no_answer"][0]["map_at_10"] = 0
        self.assertEqual(len(compare_reports(actual, expected)), 2)

    def test_detects_omitted_duplicate_runs_and_changed_denominators(self):
        expected = report()
        actual = copy.deepcopy(expected)
        actual["per_query"].append(copy.deepcopy(actual["per_query"][0]))
        actual["no_answer"] = []
        actual["summary"][0]["evaluated_queries"] = 2
        self.assertEqual(len(compare_reports(actual, expected)), 3)
