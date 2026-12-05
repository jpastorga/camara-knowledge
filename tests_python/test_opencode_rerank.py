import json
import unittest
from unittest.mock import Mock, patch
from scripts.camara.retrieval import apply_rerank, retrieve_all


class OpenCodeRerankTests(unittest.TestCase):
    def response(self, indices):
        return {
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "content": [
                        {
                            "type": "output_text",
                            "text": json.dumps({"indices": indices}),
                        }
                    ],
                }
            ],
            "usage": {"input_tokens": 42},
        }

    def test_reorders_original_evidence(self):
        rows = [
            {
                "id": x,
                "api": "A",
                "version": "1",
                "title": x,
                "content": "Evidence " + x,
            }
            for x in ["a", "b"]
        ]
        with (
            patch.dict("os.environ", {"OPENCODE_API_KEY": "fixture-only"}),
            patch(
                "scripts.camara.retrieval.request", return_value=self.response([1, 0])
            ) as send,
        ):
            result, usage = apply_rerank("question", rows)
        self.assertEqual([x["id"] for x in result], ["b", "a"])
        self.assertEqual(result[0]["content"], "Evidence b")
        self.assertEqual(usage["input_tokens"], 42)
        self.assertEqual(
            send.call_args.args[0], "https://opencode.ai/inference/openai/v1/responses"
        )

    def test_invalid_indices_are_rejected(self):
        rows = [
            {"id": x, "api": "A", "version": "1", "title": x, "content": x}
            for x in ["a", "b"]
        ]
        for indices in [[1, 1], [2, 0], [True, 0], [0]]:
            with (
                self.subTest(indices=indices),
                patch.dict("os.environ", {"OPENCODE_API_KEY": "fixture-only"}),
                patch(
                    "scripts.camara.retrieval.request",
                    return_value=self.response(indices),
                ),
            ):
                with self.assertRaises(ValueError):
                    apply_rerank("question", rows)

    def test_non_object_json_excludes_reranking_without_aborting_evaluation(self):
        for text in ["[]", "null"]:
            db = Mock()
            db.call.return_value = [
                {
                    "status": "complete",
                    "embedding_model": "text-embedding-3-small",
                    "embedding_dimensions": 768,
                }
            ]
            db.rpc.return_value = [
                {
                    "id": "a",
                    "api": "A",
                    "version": "1",
                    "title": "Title",
                    "content": "Evidence",
                    "score": 1,
                }
            ]
            response = {
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "content": [{"type": "output_text", "text": text}],
                    }
                ],
            }
            with (
                self.subTest(text=text),
                patch.dict(
                    "os.environ",
                    {
                        "OPENCODE_API_KEY": "fixture-only",
                        "EMBEDDING_MODEL": "text-embedding-3-small",
                    },
                ),
                patch(
                    "scripts.camara.retrieval.embedding",
                    return_value=[1.0] + [0.0] * 767,
                ),
                patch("scripts.camara.retrieval.request", return_value=response),
            ):
                result = retrieve_all(
                    db, "question", "11111111-1111-4111-8111-111111111111"
                )
            self.assertTrue(result["rerank"]["excluded"])
            self.assertFalse(result["rerank"]["rerank_applied"])
            self.assertEqual(result["rerank"]["sources"][0]["id"], "a")
