"""Small analytical checks with manually derived agreement and correction values."""

import csv
from pathlib import Path
import tempfile
import unittest

import analyze


class AgreementTests(unittest.TestCase):
    def test_hand_calculated_linear_kappa(self):
        result = analyze.weighted_kappa([0, 0, 1, 1, 2, 2], [0, 1, 1, 1, 1, 2])
        self.assertAlmostEqual(result["linear_weighted_kappa"], 4 / 7)
        self.assertAlmostEqual(result["exact_agreement"], 4 / 6)
        self.assertEqual(
            result["confusion_matrix_A_rows_B_columns"],
            [[1, 1, 0], [0, 2, 0], [0, 1, 1]],
        )

    def test_degenerate_agreement_is_undefined(self):
        self.assertIsNone(
            analyze.weighted_kappa([0, 0], [0, 0])["linear_weighted_kappa"]
        )

    def test_distinct_grades_perfect_agreement(self):
        self.assertEqual(
            analyze.weighted_kappa([0, 1, 2], [0, 1, 2])["linear_weighted_kappa"], 1
        )

    def test_invalid_grades_rejected(self):
        with self.assertRaises(ValueError):
            analyze.weighted_kappa([True], [1])

    def test_holm_hand_example(self):
        actual = analyze.holm([0.04, 0.01, 0.03])
        for a, b in zip(actual, [0.06, 0.03, 0.06]):
            self.assertAlmostEqual(a, b)

    def test_exact_family_permutation(self):
        # Two equally positive independent families: 2 of 4 signs are as extreme.
        self.assertEqual(analyze.paired_p([1, 1], ["a", "b"]), 0.5)
        # The same two differences in one family have only two sign assignments.
        self.assertEqual(analyze.paired_p([1, 1], ["a", "a"]), 1)

    def test_incomplete_or_modified_form_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            fields = [
                "query_id",
                "chunk_id",
                "question_es",
                "grade",
                "annotator",
                "reviewed_at",
                "comment",
            ]
            row = dict(zip(fields, ["q1", "c1", "Question", "", "", "", ""]))

            def write(name, rows):
                target = path / name
                with target.open("w", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=fields)
                    w.writeheader()
                    w.writerows(rows)
                return target

            template = write("template.csv", [row])
            completed = {
                **row,
                "grade": "2",
                "annotator": "person",
                "reviewed_at": "2026-12-04T10:00:00+00:00",
            }
            self.assertEqual(
                len(analyze.load_form(write("valid.csv", [completed]), template)), 1
            )
            for name, rows in [
                ("missing.csv", []),
                ("duplicate.csv", [completed, completed]),
                ("blank.csv", [row]),
                ("altered.csv", [{**completed, "question_es": "Other"}]),
            ]:
                with self.subTest(name=name):
                    with self.assertRaises(ValueError):
                        analyze.load_form(write(name, rows), template)


if __name__ == "__main__":
    unittest.main()
