import unittest
import analyze_test


class TestAnnotationGate(unittest.TestCase):
    def test_blank_forms_remain_pending(self):
        rows = [
            {
                "query_id": "q",
                "chunk_id": "c",
                "grade": "",
                "annotator": "",
                "reviewed_at": "",
            }
        ]
        report = analyze_test.form_readiness(rows)
        self.assertEqual(report["missing_grades"], 1)
        self.assertFalse(report["ready"])

    def test_zero_is_a_valid_grade_not_pending(self):
        rows = [
            {
                "query_id": "q",
                "chunk_id": "c",
                "grade": "0",
                "annotator": "human-A",
                "reviewed_at": "2026-12-04T20:00:00+00:00",
            }
        ]
        self.assertTrue(analyze_test.form_readiness(rows)["ready"])

    def test_invalid_or_partial_metadata_blocks(self):
        for grade, author, date in [
            ("3", "a", "2026-12-04T20:00:00+00:00"),
            ("2", "", "2026-12-04T20:00:00+00:00"),
            ("1", "a", "not-a-date"),
            ("2", "a", "2026-12-04T20:00:00"),
        ]:
            with self.subTest(grade=grade, author=author, date=date):
                report = analyze_test.form_readiness(
                    [
                        {
                            "query_id": "q",
                            "chunk_id": "c",
                            "grade": grade,
                            "annotator": author,
                            "reviewed_at": date,
                        }
                    ]
                )
                self.assertFalse(report["ready"])

    def test_relevance_conflict_is_not_silently_excluded(self):
        queries = [{"id": "q", "answerability_proposal": True}]
        self.assertEqual(
            analyze_test.answerability_conflicts(queries, {"q": {"c": 0}})[0]["reason"],
            "answerable_proposal_without_positive",
        )
        queries[0]["answerability_proposal"] = False
        self.assertEqual(
            analyze_test.answerability_conflicts(queries, {"q": {"c": 2}})[0]["reason"],
            "negative_proposal_with_positive",
        )

    def test_correct_zeros_for_negative_are_not_conflict(self):
        self.assertEqual(
            analyze_test.answerability_conflicts(
                [{"id": "q", "answerability_proposal": False}], {"q": {"c": 0}}
            ),
            [],
        )


if __name__ == "__main__":
    unittest.main()
