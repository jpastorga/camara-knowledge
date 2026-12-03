import asyncio
import importlib.util
import json
import math
import os
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

if any(
    importlib.util.find_spec(name) is None
    for name in ("deepeval", "fastapi", "httpx", "openai")
):
    raise unittest.SkipTest("Install requirements-ragas.txt to test DeepEval")

import httpx
from fastapi.testclient import TestClient
from openai import AsyncOpenAI
from scripts.ragas_service import app
from scripts.deepeval_service import score_sample


class DeepEvalServiceTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(
            os.environ,
            {
                "OPENAI_API_KEY": "test-not-a-real-key",
                "RAGAS_SERVICE_TOKEN": "private-test-token",
                "DEEPEVAL_EVALUATOR_MODEL": "gpt-4o-mini",
            },
        )
        env.start()
        self.addCleanup(env.stop)
        self.sample = {
            "framework": "deepeval",
            "user_input": "What is SIM swap?",
            "response": "It exchanges a SIM. It is free.",
            "retrieved_contexts": ["A SIM swap exchanges a SIM."],
        }

    def test_real_deepeval_metrics_through_mocked_openai_http(self):
        schemas = []

        def provider(request):
            payload = json.loads(request.content)
            name = payload["response_format"]["json_schema"]["name"]
            schemas.append(name)
            values = {
                "Truths": {"truths": ["A SIM swap exchanges a SIM."]},
                "Claims": {"claims": ["It exchanges a SIM.", "It is free."]},
                "Statements": {"statements": ["It exchanges a SIM.", "It is free."]},
                "Verdicts": {
                    "verdicts": [
                        {"verdict": "yes", "reason": "Relevant."},
                        {"verdict": "no", "reason": "Unsupported or unrelated."},
                    ]
                },
                "ContextualRelevancyVerdicts": {
                    "verdicts": [
                        {
                            "statement": "SIM exchange",
                            "verdict": "yes",
                            "reason": "Relevant.",
                        },
                        {
                            "statement": "Other statement",
                            "verdict": "no",
                            "reason": "Unrelated.",
                        },
                    ]
                },
            }
            value = values.get(
                name, {"reason": "One of two statements met the criterion."}
            )
            return httpx.Response(
                200,
                json={
                    "id": "test",
                    "created": 0,
                    "model": "gpt-4o-mini",
                    "object": "chat.completion",
                    "choices": [
                        {
                            "index": 0,
                            "finish_reason": "stop",
                            "message": {
                                "role": "assistant",
                                "content": json.dumps(value),
                            },
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 1,
                        "completion_tokens": 1,
                        "total_tokens": 2,
                    },
                },
            )

        def client(**kwargs):
            return AsyncOpenAI(
                **kwargs,
                http_client=httpx.AsyncClient(transport=httpx.MockTransport(provider)),
            )

        with patch("scripts.deepeval_service.AsyncOpenAI", side_effect=client):
            response = TestClient(app).post(
                "/evaluate",
                json=self.sample,
                headers={"Authorization": "Bearer private-test-token"},
            )
        self.assertEqual(response.status_code, 200, response.text)
        report = response.json()
        self.assertEqual(report["errors"], {})
        self.assertEqual(
            report["metrics"],
            {"faithfulness": 0.5, "answer_relevancy": 0.5, "contextual_relevancy": 0.5},
        )
        self.assertEqual(len(report["reasons"]), 3)
        self.assertEqual(report["deepeval_version"], "4.3.5")
        self.assertEqual(report["evaluator_model"], "gpt-4o-mini")
        self.assertIn("ContextualRelevancyVerdicts", schemas)

    def test_failed_or_invalid_metrics_preserve_other_scores_and_hide_provider_errors(
        self,
    ):
        metrics = {
            "faithfulness": SimpleNamespace(
                a_measure=AsyncMock(side_effect=RuntimeError("secret-key"))
            ),
            "answer_relevancy": SimpleNamespace(a_measure=AsyncMock(), score=math.nan),
            "contextual_relevancy": SimpleNamespace(
                a_measure=AsyncMock(), score=0.7, reason="Useful."
            ),
        }
        with patch("scripts.deepeval_service.build_metrics", return_value=metrics):
            report = asyncio.run(score_sample(SimpleNamespace(**self.sample)))
        self.assertEqual(
            report["metrics"],
            {
                "faithfulness": None,
                "answer_relevancy": None,
                "contextual_relevancy": 0.7,
            },
        )
        self.assertEqual(len(report["errors"]), 2)
        self.assertEqual(report["reasons"], {"contextual_relevancy": "Useful."})
        self.assertNotIn("secret-key", json.dumps(report))

    def test_timeout_and_cancellation(self):
        async def check():
            remaining = SimpleNamespace(
                a_measure=AsyncMock(), score=0.5, reason="Useful."
            )
            metrics = {
                "faithfulness": SimpleNamespace(
                    a_measure=AsyncMock(side_effect=TimeoutError)
                ),
                "answer_relevancy": remaining,
            }
            with patch("scripts.deepeval_service.build_metrics", return_value=metrics):
                report = await score_sample(SimpleNamespace(**self.sample))
            self.assertIsNone(report["metrics"]["faithfulness"])
            self.assertEqual(report["metrics"]["answer_relevancy"], 0.5)
            metrics["faithfulness"].a_measure.side_effect = asyncio.CancelledError
            remaining.a_measure.reset_mock()
            with patch("scripts.deepeval_service.build_metrics", return_value=metrics):
                with self.assertRaises(asyncio.CancelledError):
                    await score_sample(SimpleNamespace(**self.sample))
            remaining.a_measure.assert_not_called()

        asyncio.run(check())

    def test_private_token_and_framework_validation(self):
        client = TestClient(app)
        self.assertEqual(client.post("/evaluate", json=self.sample).status_code, 401)
        self.assertEqual(
            client.post(
                "/evaluate",
                json={**self.sample, "framework": "other"},
                headers={"Authorization": "Bearer private-test-token"},
            ).status_code,
            422,
        )
