import unittest

from scripts.audit_pooling import summarize_pool


def ranking(*ids):
    return [{"id": value, "score": 1} for value in ids]


class PoolingAuditTests(unittest.TestCase):
    def setUp(self):
        self.records = {
            "q": {
                "bm25": ranking("a", "b"),
                "semantic": ranking("b", "c"),
                "hybrid": ranking("b", "a"),
                "rerank": {"applied": True, "ranking": ranking("d", "a")},
                "bm25_original_es": ranking("d"),
                "grid": [],
            }
        }
        self.grades = {("q", "a"): 2, ("q", "b"): 0, ("q", "c"): 1, ("q", "d"): 2}

    def test_top10_exclusivity_is_not_full_pool_exclusivity(self):
        result = summarize_pool(self.records, self.grades, [])
        methods = {r["method"]: r for r in result["methods"]}
        self.assertEqual(result["known_relevant_pairs"], 3)
        self.assertEqual(methods["rerank"]["relevant_exclusive_among_four_top10"], 1)
        self.assertEqual(methods["rerank"]["full_pool_exclusive_relevant_pairs"], 0)
        self.assertEqual(methods["semantic"]["full_pool_exclusive_relevant_pairs"], 1)

    def test_unjudged_and_extra_pairs_never_become_zero_labels(self):
        for grades in [
            {k: v for k, v in self.grades.items() if k != ("q", "d")},
            {**self.grades, ("q", "extra"): 0},
        ]:
            with self.subTest(grades=grades):
                with self.assertRaisesRegex(ValueError, "pool.*judgments"):
                    summarize_pool(self.records, grades, [])

    def test_failed_rerank_does_not_contribute_a_fallback(self):
        self.records["q"]["rerank"] = {
            "applied": False,
            "ranking": ranking("fabricated"),
        }
        result = summarize_pool(self.records, self.grades, [])
        rerank = next(r for r in result["methods"] if r["method"] == "rerank")
        self.assertEqual(rerank["retrieved_pairs"], 0)
        self.assertEqual(result["successful_rerank_queries"], 0)

    def test_invalid_grades_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "grade"):
            summarize_pool(self.records, {**self.grades, ("q", "a"): 3}, [])


if __name__ == "__main__":
    unittest.main()
