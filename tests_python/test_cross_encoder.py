import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from scripts.camara.cross_encoder import CrossEncoderRanker, get_ranker
from scripts.cross_encoder_service import app


class FakeTokenizer:
    def __call__(self, query, document, **kwargs):
        return {
            "input_ids": list(range(len(query.split()) + len(document.split()) + 3))
        }


class FakeModel:
    tokenizer = FakeTokenizer()

    def predict(self, pairs, **kwargs):
        return [-2.5, 3.0, 3.0][: len(pairs)]


class CrossEncoderTests(unittest.TestCase):
    def tearDown(self):
        get_ranker.cache_clear()

    def test_real_scores_stable_ties_and_truncation(self):
        with patch(
            "scripts.camara.cross_encoder.load_model", return_value=FakeModel()
        ) as load:
            ranker = CrossEncoderRanker(model="fixture", revision="abc", max_length=8)
            result = ranker.rank("query", ["short", " ".join(["long"] * 20), "other"])
        self.assertEqual([r["index"] for r in result["results"]], [1, 2, 0])
        self.assertEqual(
            [r["relevance_score"] for r in result["results"]], [3.0, 3.0, -2.5]
        )
        self.assertEqual(result["truncated_pairs"], [1])
        self.assertEqual(result["revision"], "abc")
        self.assertEqual(result["max_length"], 8)
        load.assert_called_once()

    def test_load_once_per_ranker(self):
        with patch(
            "scripts.camara.cross_encoder.load_model", return_value=FakeModel()
        ) as load:
            r = CrossEncoderRanker(model="fixture", revision="abc")
            r.rank("q", ["a"])
            r.rank("q", ["b"])
        self.assertEqual(load.call_count, 1)

    def test_invalid_scores_and_missing_scores_are_rejected(self):
        for scores in [[float("nan")], [float("inf")], []]:
            model = FakeModel()
            model.predict = lambda *args, **kwargs: scores
            with (
                self.subTest(scores=scores),
                patch("scripts.camara.cross_encoder.load_model", return_value=model),
            ):
                with self.assertRaises(ValueError):
                    CrossEncoderRanker(model="fixture", revision="abc").rank("q", ["a"])

    def test_busy_model_rejects_parallel_inference(self):
        r = CrossEncoderRanker(model="fixture", revision="abc")
        with r.lock:
            with self.assertRaises(RuntimeError):
                r.rank("q", ["a"])

    def test_service_rejects_busy_work_before_constructing_a_second_ranker(self):
        from scripts.cross_encoder_service import inference_slot

        with patch.dict(os.environ, {"CROSS_ENCODER_SERVICE_TOKEN": "fixture-secret"}):
            with (
                inference_slot,
                patch("scripts.cross_encoder_service.get_ranker") as get,
            ):
                response = TestClient(app).post(
                    "/rerank",
                    headers={"Authorization": "Bearer fixture-secret"},
                    json={"query": "q", "documents": ["a"]},
                )
                self.assertEqual(response.status_code, 503)
                get.assert_not_called()

    def test_singleton(self):
        self.assertIs(get_ranker(), get_ranker())

    def test_service_authorization_and_bounds(self):
        with patch.dict(os.environ, {"CROSS_ENCODER_SERVICE_TOKEN": "fixture-secret"}):
            client = TestClient(app)
            self.assertEqual(
                client.post(
                    "/rerank", json={"query": "q", "documents": ["a"]}
                ).status_code,
                401,
            )
            headers = {"Authorization": "Bearer fixture-secret"}
            for documents in [[], ["x"] * 31, ["x" * 9001]]:
                self.assertEqual(
                    client.post(
                        "/rerank",
                        headers=headers,
                        json={"query": "q", "documents": documents},
                    ).status_code,
                    422,
                )
            self.assertEqual(
                client.post(
                    "/rerank",
                    headers=headers,
                    json={"query": " " * 3, "documents": ["a"]},
                ).status_code,
                422,
            )

    def test_service_success_and_failure_do_not_leak_details(self):
        with patch.dict(os.environ, {"CROSS_ENCODER_SERVICE_TOKEN": "fixture-secret"}):
            client = TestClient(app)
            headers = {"Authorization": "Bearer fixture-secret"}
            with patch("scripts.cross_encoder_service.get_ranker") as get:
                get.return_value.rank.return_value = {
                    "results": [{"index": 0, "relevance_score": -1.0}],
                    "model": "fixture",
                }
                response = client.post(
                    "/rerank", headers=headers, json={"query": "q", "documents": ["a"]}
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["results"][0]["relevance_score"], -1.0)
                get.return_value.rank.side_effect = RuntimeError(
                    "private model path or credential"
                )
                response = client.post(
                    "/rerank", headers=headers, json={"query": "q", "documents": ["a"]}
                )
                self.assertEqual(response.status_code, 503)
                self.assertNotIn("private", response.text)
