"""DeepEval scoring adapter for the authenticated local evaluation service."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from importlib.metadata import version
import logging
import math
import os

from fastapi import HTTPException
from openai import AsyncOpenAI, AuthenticationError

# Standalone metric calls: no Confident AI upload or telemetry.
os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] = "true"
from deepeval.metrics import (
    AnswerRelevancyMetric,
    ContextualRelevancyMetric,
    FaithfulnessMetric,
)
from deepeval.models import DeepEvalBaseLLM
from deepeval.test_case import LLMTestCase

logger = logging.getLogger(__name__)
METRICS = ("faithfulness", "answer_relevancy", "contextual_relevancy")


class OpenAIJudge(DeepEvalBaseLLM):
    """Share one bounded, explicitly closed client across all three metrics."""

    def __init__(self, client, model):
        self.client = client
        super().__init__(model)

    def load_model(self):
        return self.client

    def get_model_name(self):
        return self.name

    def generate(self, *args, **kwargs):
        raise NotImplementedError("The local evaluator uses async metrics only")

    async def a_generate(self, prompt, schema):
        result = await self.client.beta.chat.completions.parse(
            model=self.name,
            messages=[{"role": "user", "content": prompt}],
            response_format=schema,
        )
        parsed = result.choices[0].message.parsed
        if parsed is None:
            raise ValueError("The evaluator returned no structured judgment")
        return parsed


def build_metrics(client, model):
    judge = OpenAIJudge(client, model)
    options = dict(model=judge, include_reason=True, threshold=None, eval_mode="llm")
    return {
        "faithfulness": FaithfulnessMetric(**options),
        "answer_relevancy": AnswerRelevancyMetric(**options),
        "contextual_relevancy": ContextualRelevancyMetric(**options),
    }


async def score_sample(sample):
    scores = dict.fromkeys(METRICS)
    errors, reasons = {}, {}
    model = os.getenv("DEEPEVAL_EVALUATOR_MODEL", "gpt-4o-mini")
    case = LLMTestCase(
        input=sample.user_input,
        actual_output=sample.response,
        retrieval_context=sample.retrieved_contexts,
    )
    async with AsyncOpenAI(
        api_key=os.environ["OPENAI_API_KEY"], timeout=20, max_retries=1
    ) as client:
        try:
            metrics = build_metrics(client, model)
        except Exception as exc:
            logger.warning("DeepEval initialization failed (%s)", type(exc).__name__)
            raise HTTPException(
                503, "Could not initialize DeepEval evaluator"
            ) from None
        for name, metric in metrics.items():
            try:
                await asyncio.wait_for(
                    metric.a_measure(case, _show_indicator=False), timeout=60
                )
                value = float(metric.score)
                if not math.isfinite(value) or not 0 <= value <= 1:
                    raise ValueError("Invalid metric value")
                scores[name] = value
                if metric.reason:
                    reasons[name] = metric.reason
            except TimeoutError:
                errors[name] = "Tiempo de evaluación agotado."
            except Exception as exc:
                logger.warning(
                    "DeepEval metric %s failed (%s)", name, type(exc).__name__
                )
                errors[name] = (
                    "OpenAI rechazó la clave del evaluador. Configurá OPENAI_API_KEY y reiniciá los servicios."
                    if isinstance(exc, AuthenticationError)
                    else "No se pudo calcular esta métrica; revisá el proveedor evaluador."
                )
    return {
        "metrics": scores,
        "reasons": reasons,
        "errors": errors,
        "evaluator_model": model,
        "deepeval_version": version("deepeval"),
        "evaluated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
