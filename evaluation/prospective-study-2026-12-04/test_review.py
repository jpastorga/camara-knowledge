import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
import review


class PublicationReviewTests(unittest.TestCase):
    def test_na_is_not_zero(self):
        with self.assertRaises(ValueError):
            review.check_close(None, 0, "metric")
        with self.assertRaises(ValueError):
            review.check_close(0.5, 0.6, "metric")
        review.check_close(0.5, 0.5, "metric")

    def test_external_or_absolute_manifest_path_is_rejected(self):
        for path in ["../outside", "/tmp/outside"]:
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    review.safe_path(path)

    def test_publication_reproduces_metrics_and_frozen_selection(self):
        result = review.verify()
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["common_four_methods"], 31)
        self.assertEqual(result["reproduced_grid_cells"], 48)
        self.assertEqual(result["weighted_kappa"], 1)
        self.assertFalse(result["test_metrics_available"])
        self.assertFalse(result["models_called"])

    def test_annotations_materialize_without_cache_or_private_data(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "packets"
            result = review.materialize_annotations(target)
            self.assertEqual(result["A_pairs"], 3201)
            self.assertEqual(result["B_pairs"], 782)
            self.assertTrue((target / "anotador-B/questions").is_dir())
            self.assertFalse(any("private" in p.name for p in target.rglob("*")))
            with self.assertRaises(ValueError):
                review.materialize_annotations(target)

    def test_blank_test_forms_never_produce_metrics(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for slot in ["A", "B"]:
                (root / f"{slot}.csv").write_bytes(
                    review.raw(review.HERE / "test" / f"template-{slot}.csv.gz")
                )
            arguments = SimpleNamespace(
                a=root / "A.csv",
                b=root / "B.csv",
                output=root / "results",
                origin="human",
                adjudications=None,
            )
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                result = review.analyze_test(arguments)
            self.assertEqual(result, 2)
            self.assertIsNone(json.loads(stream.getvalue())["test_metrics"])
            self.assertFalse((root / "results/results.json").exists())


if __name__ == "__main__":
    unittest.main()
