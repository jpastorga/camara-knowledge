import asyncio
import math
import os
import unittest
import importlib.util
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

if any(
    importlib.util.find_spec(name) is None
    for name in ("fastapi", "ragas", "openai", "httpx")
):
    raise unittest.SkipTest(
        "Install requirements-ragas.txt to test the optional local RAGAS service"
    )
from fastapi.testclient import TestClient
from scripts.ragas_service import app, build_scorers


class RagasServiceTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(
            os.environ,
            {
                "RAGAS_SERVICE_TOKEN": "private-test-token",
                "OPENAI_API_KEY": "test-not-a-real-key",
            },
        )
        self.env.start()
        self.addCleanup(self.env.stop)
        self.client = TestClient(app)
        self.headers = {"Authorization": "Bearer private-test-token"}
        self.sample = {
            "user_input": "What is SIM swap?",
            "response": "An exchange of SIM.",
            "retrieved_contexts": ["A SIM swap exchanges a SIM."],
        }

    def test_requires_private_token_before_evaluating(self):
        with patch("scripts.ragas_service.build_scorers") as build:
            self.assertEqual(
                self.client.post("/evaluate", json=self.sample).status_code, 401
            )
            self.assertEqual(
                self.client.post(
                    "/evaluate",
                    json=self.sample,
                    headers={"Authorization": "Bearer wrong"},
                ).status_code,
                401,
            )
            build.assert_not_called()

    def test_reports_missing_configuration_without_provider_call(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            self.assertFalse(
                self.client.get("/health", headers=self.headers).json()["configured"]
            )
            self.assertEqual(
                self.client.post(
                    "/evaluate", json=self.sample, headers=self.headers
                ).status_code,
                503,
            )

    def test_scores_real_metric_interface_and_retains_provenance(self):
        scorers = {
            name: AsyncMock(return_value=SimpleNamespace(value=value))
            for name, value in [
                ("faithfulness", 0.8),
                ("answer_relevancy", 0.7),
                ("context_utilization", 1),
            ]
        }
        with patch("scripts.ragas_service.build_scorers", return_value=scorers):
            response = self.client.post(
                "/evaluate", json=self.sample, headers=self.headers
            )
        self.assertEqual(response.status_code, 200)
        report = response.json()
        self.assertEqual(report["metrics"]["faithfulness"], 0.8)
        self.assertEqual(report["errors"], {})
        self.assertTrue(report["ragas_version"])
        self.assertEqual(report["evaluator_model"], "gpt-4o-mini")
        self.assertEqual(scorers["faithfulness"].call_args.kwargs, self.sample)
        self.assertNotIn(
            "retrieved_contexts", scorers["answer_relevancy"].call_args.kwargs
        )

    def test_partial_errors_and_nan_are_null_not_zero_and_no_secrets_leak(self):
        scorers = {
            "faithfulness": AsyncMock(side_effect=RuntimeError("secret-test-key")),
            "answer_relevancy": AsyncMock(return_value=SimpleNamespace(value=math.nan)),
            "context_utilization": AsyncMock(return_value=SimpleNamespace(value=0.5)),
        }
        with patch("scripts.ragas_service.build_scorers", return_value=scorers):
            response = self.client.post(
                "/evaluate", json=self.sample, headers=self.headers
            )
        self.assertEqual(
            response.json()["metrics"],
            {
                "faithfulness": None,
                "answer_relevancy": None,
                "context_utilization": 0.5,
            },
        )
        self.assertNotIn("secret-test-key", response.text)
        self.assertEqual(len(response.json()["errors"]), 2)

    def test_timeout_preserves_other_metrics(self):
        scorers = {
            name: AsyncMock(return_value=SimpleNamespace(value=0.5))
            for name in ["faithfulness", "answer_relevancy", "context_utilization"]
        }
        scorers["faithfulness"].side_effect = asyncio.TimeoutError
        with patch("scripts.ragas_service.build_scorers", return_value=scorers):
            report = self.client.post(
                "/evaluate", json=self.sample, headers=self.headers
            ).json()
        self.assertIsNone(report["metrics"]["faithfulness"])
        self.assertEqual(report["metrics"]["answer_relevancy"], 0.5)

    def test_disconnect_cancels_active_scorer_and_skips_remaining_metrics(self):
        from fastapi import HTTPException
        from scripts.ragas_service import evaluate, EvaluationInput

        async def check():
            started = asyncio.Event()
            cancelled = asyncio.Event()

            async def slow_score(**kwargs):
                started.set()
                try:
                    await asyncio.sleep(30)
                finally:
                    cancelled.set()

            async def is_disconnected():
                await started.wait()
                return True

            remaining = AsyncMock()
            scorers = {"faithfulness": slow_score, "answer_relevancy": remaining}
            with patch("scripts.ragas_service.build_scorers", return_value=scorers):
                with self.assertRaises(HTTPException) as error:
                    await asyncio.wait_for(
                        evaluate(
                            EvaluationInput(**self.sample),
                            SimpleNamespace(is_disconnected=is_disconnected),
                        ),
                        timeout=2,
                    )
            self.assertEqual(error.exception.status_code, 499)
            self.assertTrue(cancelled.is_set())
            remaining.assert_not_called()

        asyncio.run(check())

    def test_rejects_empty_and_oversized_context(self):
        for contexts in [[], ["x"] * 11, ["x" * 50001], ["x" * 50000] * 5]:
            response = self.client.post(
                "/evaluate",
                json={**self.sample, "retrieved_contexts": contexts},
                headers=self.headers,
            )
            self.assertEqual(response.status_code, 422)

    def test_pinned_ragas_can_build_all_three_collection_scorers(self):
        # No provider calls: this catches incompatible installed constructors/imports.
        from openai import AsyncOpenAI

        async def check():
            async with AsyncOpenAI(api_key="test-not-a-real-key") as client:
                scorers = build_scorers(client)
                self.assertEqual(
                    set(scorers),
                    {"faithfulness", "answer_relevancy", "context_utilization"},
                )
                self.assertTrue(all(callable(score) for score in scorers.values()))

        asyncio.run(check())

    def test_real_ragas_scoring_through_mocked_openai_http(self):
        import httpx
        import json
        from openai import AsyncOpenAI

        schemas = []

        def provider(request):
            payload = json.loads(request.content)
            if request.url.path.endswith("/embeddings"):
                items = payload["input"]
                count = len(items) if isinstance(items, list) else 1
                return httpx.Response(
                    200,
                    json={
                        "data": [
                            {"index": i, "embedding": [1.0, 0.0], "object": "embedding"}
                            for i in range(count)
                        ],
                        "model": "text-embedding-3-small",
                        "object": "list",
                        "usage": {"prompt_tokens": 1, "total_tokens": 1},
                    },
                )
            values = {
                "StatementGeneratorOutput": {
                    "statements": ["A SIM swap exchanges a SIM."]
                },
                "NLIStatementOutput": {
                    "statements": [
                        {
                            "statement": "A SIM swap exchanges a SIM.",
                            "reason": "Supported.",
                            "verdict": 1,
                        }
                    ]
                },
                "AnswerRelevanceOutput": {
                    "question": "What is SIM swap?",
                    "noncommittal": 0,
                },
                "ContextPrecisionOutput": {"reason": "Useful.", "verdict": 1},
            }
            names = [
                "StatementGeneratorOutput",
                "NLIStatementOutput",
                "AnswerRelevanceOutput",
                "AnswerRelevanceOutput",
                "AnswerRelevanceOutput",
                "ContextPrecisionOutput",
            ]
            name = names[len(schemas)]
            schemas.append(name)
            self.assertEqual(payload["response_format"]["type"], "json_object")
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
                                "content": json.dumps(values[name]),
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

        async def check():
            async with AsyncOpenAI(
                api_key="test",
                http_client=httpx.AsyncClient(transport=httpx.MockTransport(provider)),
            ) as client:
                for name, scorer in build_scorers(client).items():
                    arguments = dict(self.sample)
                    if name == "answer_relevancy":
                        arguments.pop("retrieved_contexts")
                    value = (await scorer(**arguments)).value
                    self.assertAlmostEqual(value, 1)

        asyncio.run(check())
        self.assertIn("ContextPrecisionOutput", schemas)


if __name__ == "__main__":
    unittest.main()
