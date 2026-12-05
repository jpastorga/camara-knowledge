"""Local RAGAS HTTP boundary. Run with the combined dev launcher or uvicorn."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from importlib.metadata import version
from importlib.util import find_spec
import logging
import math
import os
import secrets
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from openai import AsyncOpenAI, AuthenticationError
from pydantic import BaseModel, Field, field_validator

from .camara.common import load_env

load_env()
# Evaluation data and prompts stay out of RAGAS analytics.
os.environ.setdefault("RAGAS_DO_NOT_TRACK", "true")
app = FastAPI(title="CAMARA local RAGAS", docs_url=None, redoc_url=None)
logger = logging.getLogger(__name__)
METRICS = ("faithfulness", "answer_relevancy", "context_utilization")


class EvaluationInput(BaseModel):
    framework: Literal["ragas", "deepeval"] = "ragas"
    user_input: Annotated[str, Field(min_length=1, max_length=2000)]
    response: Annotated[str, Field(min_length=1, max_length=24000)]
    retrieved_contexts: Annotated[
        list[Annotated[str, Field(min_length=1, max_length=50000)]],
        Field(min_length=1, max_length=10),
    ]

    @field_validator("retrieved_contexts")
    @classmethod
    def bounded_contexts(cls, contexts):
        if sum(map(len, contexts)) > 200000:
            raise ValueError("Combined context exceeds 200000 characters")
        return contexts


async def authorize(authorization: Annotated[str | None, Header()] = None):
    token = os.getenv("RAGAS_SERVICE_TOKEN", "")
    if not token:
        raise HTTPException(503, "RAGAS_SERVICE_TOKEN is not configured")
    if not secrets.compare_digest(
        (authorization or "").encode(), f"Bearer {token}".encode()
    ):
        raise HTTPException(401, "Invalid service token")


@app.get("/health", dependencies=[Depends(authorize)])
async def health():
    return {
        "configured": bool(os.getenv("OPENAI_API_KEY")),
        "evaluators": [
            name for name in ("ragas", "deepeval") if find_spec(name) is not None
        ],
    }


def build_scorers(client):
    # Lazy import keeps startup/health fast and constructs real collection metrics.
    from ragas.embeddings import OpenAIEmbeddings
    from ragas.llms import llm_factory
    from ragas.metrics.collections import (
        AnswerRelevancy,
        ContextUtilization,
        Faithfulness,
    )

    llm = llm_factory(os.getenv("RAGAS_EVALUATOR_MODEL", "gpt-4o-mini"), client=client)
    embeddings = OpenAIEmbeddings(
        model=os.getenv("RAGAS_EMBEDDING_MODEL", "text-embedding-3-small"),
        client=client,
    )
    return {
        "faithfulness": Faithfulness(llm=llm).ascore,
        "answer_relevancy": AnswerRelevancy(llm=llm, embeddings=embeddings).ascore,
        "context_utilization": ContextUtilization(llm=llm).ascore,
    }


@app.post("/evaluate", dependencies=[Depends(authorize)])
async def evaluate(sample: EvaluationInput, request: Request):
    if not os.getenv("OPENAI_API_KEY"):
        raise HTTPException(503, "OPENAI_API_KEY is not configured")

    async def wait_for_disconnect():
        while not await request.is_disconnected():
            await asyncio.sleep(0.25)

    scoring = asyncio.create_task(score_sample(sample))
    disconnected = asyncio.create_task(wait_for_disconnect())
    try:
        done, _ = await asyncio.wait(
            {scoring, disconnected}, return_when=asyncio.FIRST_COMPLETED
        )
        if disconnected in done:
            raise HTTPException(499, "Evaluation cancelled")
        return await scoring
    finally:
        for task in (scoring, disconnected):
            if not task.done():
                task.cancel()
        await asyncio.gather(scoring, disconnected, return_exceptions=True)


async def score_sample(sample: EvaluationInput):
    if sample.framework == "deepeval":
        from .deepeval_service import score_sample as score_deepeval

        return await score_deepeval(sample)
    scores = dict.fromkeys(METRICS)
    errors = {}
    # Provider timeout + bounded retries fit inside a 60s budget per metric.
    async with AsyncOpenAI(
        api_key=os.environ["OPENAI_API_KEY"], timeout=20, max_retries=1
    ) as client:
        try:
            scorers = build_scorers(client)
        except Exception as exc:
            logger.warning("RAGAS initialization failed (%s)", type(exc).__name__)
            raise HTTPException(503, "Could not initialize RAGAS evaluator") from None
        for name, scorer in scorers.items():
            arguments = sample.model_dump(exclude={"framework"})
            if name == "answer_relevancy":
                arguments.pop("retrieved_contexts")
            try:
                result = await asyncio.wait_for(scorer(**arguments), timeout=60)
                value = float(result.value)
                lower = -1 if name == "answer_relevancy" else 0
                if not math.isfinite(value) or not lower <= value <= 1:
                    raise ValueError("Invalid metric value")
                scores[name] = value
            except TimeoutError:
                errors[name] = "Tiempo de evaluación agotado."
            except Exception as exc:
                logger.warning("RAGAS metric %s failed (%s)", name, type(exc).__name__)
                errors[name] = (
                    "OpenAI rechazó la clave del evaluador. Configurá OPENAI_API_KEY y reiniciá los servicios."
                    if isinstance(exc, AuthenticationError)
                    else "No se pudo calcular esta métrica; revisá el proveedor evaluador."
                )
    return {
        "metrics": scores,
        "errors": errors,
        "evaluator_model": os.getenv("RAGAS_EVALUATOR_MODEL", "gpt-4o-mini"),
        "embedding_model": os.getenv("RAGAS_EMBEDDING_MODEL", "text-embedding-3-small"),
        "ragas_version": version("ragas"),
        "evaluated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
