import unittest
from unittest.mock import patch

from scripts.evaluate_followup import (
    citation_pairs,
    collect,
    generation_payload,
    select_cases,
    summarize_repetitions,
    validate_evaluator,
)


class FollowupEvaluationTests(unittest.TestCase):
    def test_evaluator_override_cannot_silently_change_frozen_model(self):
        self.assertEqual(
            validate_evaluator("gpt-4o-mini", "gpt-4o-mini"), "gpt-4o-mini"
        )
        with self.assertRaisesRegex(ValueError, "evaluator"):
            validate_evaluator("gpt-4o-mini", "different-model")
        with (
            patch("scripts.camara.common.load_env"),
            patch.dict("os.environ", {"RAGAS_EVALUATOR_MODEL": "different-model"}),
        ):
            with self.assertRaisesRegex(ValueError, "evaluator"):
                collect(None, {"faithfulness_model": "gpt-4o-mini"})

    def test_generation_uses_frozen_instructions(self):
        payload = generation_payload(
            {
                "generation_model": "model",
                "generation_instructions": "frozen instructions",
                "generation_max_output_tokens": 1500,
            },
            "question",
            "evidence",
        )
        self.assertEqual(payload["instructions"], "frozen instructions")
        self.assertEqual(
            payload["input"][0]["content"],
            "Pregunta: question\n\nEvidencia actual:\nevidence",
        )

    def test_selection_uses_dev_only_and_is_independent_of_metric_values(self):
        rows = [
            {
                "id": "test",
                "split": "test",
                "row": 0,
                "api": "a",
                "answerability_proposal": True,
            },
            {
                "id": "a-later",
                "split": "dev",
                "row": 3,
                "api": "a",
                "answerability_proposal": True,
            },
            {
                "id": "a-first",
                "split": "dev",
                "row": 1,
                "api": "a",
                "answerability_proposal": True,
            },
            {
                "id": "negative",
                "split": "dev",
                "row": 2,
                "api": "b",
                "answerability_proposal": False,
            },
        ]
        self.assertEqual([q["id"] for q in select_cases(rows)], ["a-first", "negative"])

    def test_failed_runs_are_counted_and_not_replaced_by_zero_metrics(self):
        rows = [
            {
                "query_id": "q",
                "repeat": 0,
                "ranking": ["a"],
                "metrics": {"ndcg_at_10": 0.5},
                "elapsed_ms": 10,
                "error": None,
            },
            {
                "query_id": "q",
                "repeat": 1,
                "ranking": ["b"],
                "metrics": {"ndcg_at_10": 1},
                "elapsed_ms": 20,
                "error": None,
            },
            {
                "query_id": "q",
                "repeat": 2,
                "ranking": None,
                "metrics": None,
                "elapsed_ms": 30,
                "error": "provider_failure",
            },
        ]
        result = summarize_repetitions(rows)[0]
        self.assertEqual(result["attempted"], 3)
        self.assertEqual(result["successful"], 2)
        self.assertEqual(result["ndcg_mean"], 0.75)
        self.assertAlmostEqual(result["ndcg_sd"], 0.3535533905932738)
        self.assertEqual(result["mean_pairwise_overlap"], 0)

    def test_no_valid_metrics_remains_na(self):
        result = summarize_repetitions(
            [
                {
                    "query_id": "q",
                    "repeat": 0,
                    "ranking": ["unjudged"],
                    "metrics": None,
                    "elapsed_ms": 1,
                    "error": None,
                }
            ]
        )[0]
        self.assertIsNone(result["ndcg_mean"])
        self.assertEqual(result["successful"], 1)
        self.assertEqual(result["fully_judged_runs"], 0)

    def test_citation_pairs_keep_invalid_indices_visible(self):
        pairs = citation_pairs(
            "Field x is required. [1] [1]\nAnother claim [3].",
            [{"id": "a", "content": "x is required"}],
        )
        self.assertEqual(len(pairs), 2)
        self.assertTrue(pairs[0]["valid_index"])
        self.assertEqual(pairs[0]["source_id"], "a")
        self.assertFalse(pairs[1]["valid_index"])
        self.assertIsNone(pairs[1]["source_id"])


if __name__ == "__main__":
    unittest.main()
