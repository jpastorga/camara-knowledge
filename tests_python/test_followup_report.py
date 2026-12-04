import unittest

from scripts.report_followup import (
    generation_summary,
    metric_columns,
    validate_membership,
)


class FollowupReportTests(unittest.TestCase):
    def test_export_names_mrr_at_10_without_changing_its_value(self):
        calculated = {
            "precision_at_5": 0.2,
            "recall_at_5": 1,
            "hit_rate_at_5": 1,
            "mrr": 1,
            "map_at_10": 1,
            "ndcg_at_10": 1,
        }
        self.assertEqual(
            metric_columns(calculated),
            {
                "precision_at_5": 0.2,
                "recall_at_5": 1,
                "hit_rate_at_5": 1,
                "mrr_at_10": 1,
                "map_at_10": 1,
                "ndcg_at_10": 1,
            },
        )

    def test_failures_and_missing_costs_are_visible(self):
        rows = [
            {
                "condition": "api_all",
                "answerability_proposal": True,
                "error": None,
                "faithfulness": 1.0,
                "cost_usd": 0.1,
                "elapsed_ms": 100,
                "context_chars": 10,
                "citation_pairs": [],
                "citation_assessment": None,
            },
            {
                "condition": "api_all",
                "answerability_proposal": True,
                "error": "failure",
                "faithfulness": None,
                "cost_usd": None,
                "context_chars": 20,
                "citation_pairs": [],
                "citation_assessment": None,
            },
        ]
        result = generation_summary(rows)[0]
        self.assertEqual(result["attempts"], 2)
        self.assertEqual(result["successful"], 1)
        self.assertEqual(result["faithfulness_n"], 1)
        self.assertEqual(result["faithfulness_mean"], 1)
        self.assertIsNone(result["complete_generation_cost_usd"])
        self.assertEqual(result["known_generation_cost_usd"], 0.1)

    def test_no_judged_citations_is_not_perfect_precision(self):
        result = generation_summary(
            [
                {
                    "condition": "api_hybrid",
                    "answerability_proposal": False,
                    "error": None,
                    "faithfulness": None,
                    "cost_usd": None,
                    "context_chars": 0,
                    "citation_pairs": [],
                    "citation_assessment": {"pairs": [], "abstains": True},
                }
            ]
        )[0]
        self.assertIsNone(result["citation_support_rate"])
        self.assertIsNone(result["faithfulness_mean"])
        self.assertEqual(result["negative_candidate_abstention_rate"], 1)

    def test_duplicate_or_test_queries_are_rejected(self):
        protocol = {
            "cases": [{"id": "dev", "split": "dev", "answerability_proposal": True}],
            "repetitions": 1,
        }
        good = {"query_id": "dev", "repeat": 0}
        for rows in [[good, good], [{"query_id": "test", "repeat": 0}], []]:
            with self.subTest(rows=rows):
                with self.assertRaises(ValueError):
                    validate_membership(
                        protocol,
                        {
                            "rerank_repetitions": rows,
                            "api_rerank": [],
                            "generations": [],
                        },
                    )


if __name__ == "__main__":
    unittest.main()
