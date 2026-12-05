"""Public synthetic retrieval boundary cases; no evaluation artifacts or providers."""

import json
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.camara.corpus import tokenize
from scripts.camara.metrics import metrics
from scripts.camara.retrieval import (
    apply_rerank,
    rrf,
    rerank_documents,
    rerank_instructions,
)

FIXTURES = json.loads(
    (
        Path(__file__).resolve().parents[1] / "tests/fixtures/retrieval-parity.json"
    ).read_text()
)


class SharedContractTests(unittest.TestCase):
    def test_tokens_and_fusion_match_fixtures(self):
        for row in FIXTURES["tokens"]:
            self.assertEqual(tokenize(row["text"]), row["expected"])
        for row in FIXTURES["rrf"]:
            result = rrf(row["lexical"], row["semantic"])
            self.assertEqual([hit["id"] for hit in result], row["expected_ids"])
            for hit, expected in zip(result, row["expected_scores"], strict=True):
                self.assertAlmostEqual(hit["score"], expected)

    def test_reranking_preserves_fixture_evidence(self):
        row = FIXTURES["rerank"]
        self.assertEqual(rerank_documents(row["documents"]), row["expected_documents"])
        self.assertEqual(
            rerank_instructions(row["count"]), row["expected_instructions"]
        )
        response = {
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "content": [
                        {
                            "type": "output_text",
                            "text": json.dumps({"indices": row["indices"]}),
                        }
                    ],
                }
            ],
        }
        with (
            patch.dict("os.environ", {"OPENCODE_API_KEY": "fixture-only"}),
            patch("scripts.camara.retrieval.request", return_value=response),
        ):
            result, _ = apply_rerank("synthetic", row["documents"])
        self.assertEqual([hit["id"] for hit in result], row["expected_ids"])
        self.assertEqual(result[0]["content"], row["documents"][1]["content"])

    def test_metrics_match_hand_calculated_fixtures(self):
        for row in FIXTURES["metrics"]:
            actual = metrics(row["ranking"], row["judgments"])
            actual["mrr_at_10"] = actual.pop("mrr")
            for key, expected in row["expected"].items():
                self.assertAlmostEqual(actual[key], expected)

    def test_incomplete_or_invalid_judgments_do_not_become_zero_relevance(self):
        for ranking, judgments in [
            (["a", "b"], {"a": 2}),
            (["a"], {"a": 3}),
            (["a"], {"a": True}),
        ]:
            with self.subTest(judgments=judgments):
                self.assertTrue(
                    all(value is None for value in metrics(ranking, judgments).values())
                )
