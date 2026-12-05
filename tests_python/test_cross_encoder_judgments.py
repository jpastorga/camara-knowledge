import csv
import tempfile
import unittest
from pathlib import Path
from scripts import analyze_cross_encoder_judgments as update
from scripts import evaluate_cross_encoder as study


class AdditionalJudgmentTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "judgments.csv"
        with (update.BASE / "annotation-packet/judgments.csv").open() as stream:
            reader = csv.DictReader(stream)
            self.fields = reader.fieldnames
            self.rows = list(reader)
        for row in self.rows:
            row.update(
                grade="0", annotator="reviewer", reviewed_at="2026-12-05T21:30:00+00:00"
            )

    def write(self):
        with self.path.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=self.fields)
            writer.writeheader()
            writer.writerows(self.rows)

    def test_new_positive_expands_pool_without_changing_original_labels(self):
        row = next(
            r
            for r in self.rows
            if r["query_id"] == "aligned-v2-location-retrieval-multi_step-02"
        )
        row["grade"] = "1"
        self.write()
        merged, added = update.merge_judgments(self.path)
        self.assertEqual(len(added), 7)
        self.assertEqual(sum(len(x) for x in merged.values()), 1740)
        self.assertEqual(sum(g > 0 for x in merged.values() for g in x.values()), 70)
        self.assertNotIn(row["chunk_id"], study.labels()[row["query_id"]])
        queries, runs, _ = study.inputs()
        result, _, missing = study.analyze(
            queries, runs, merged, study.read(update.BASE / "records.json")["records"]
        )
        self.assertEqual(result["fully_judged_queries"], 32)
        self.assertTrue(result["full_sample_comparison_available"])
        self.assertFalse(missing)
        self.assertTrue(all(r["queries"] == 32 for r in result["comparison"]))

    def test_incomplete_or_duplicate_pairs_are_rejected(self):
        original = list(self.rows)
        for rows in [original[:-1], original + [original[0]]]:
            self.rows = rows
            self.write()
            with self.assertRaises(ValueError):
                update.merge_judgments(self.path)

    def test_changed_question_or_document_is_rejected(self):
        for field in ["question_es", "chunk_id", "source_url"]:
            with self.subTest(field=field):
                original = self.rows[0][field]
                self.rows[0][field] = "changed"
                self.write()
                with self.assertRaises(ValueError):
                    update.merge_judgments(self.path)
                self.rows[0][field] = original

    def test_missing_metadata_and_invalid_grades_are_rejected(self):
        for field, value in [
            ("grade", ""),
            ("grade", "2.5"),
            ("annotator", ""),
            ("reviewed_at", "2026-12-05T21:30:00"),
        ]:
            with self.subTest(field=field, value=value):
                original = self.rows[0][field]
                self.rows[0][field] = value
                self.write()
                with self.assertRaises(ValueError):
                    update.merge_judgments(self.path)
                self.rows[0][field] = original


if __name__ == "__main__":
    unittest.main()
