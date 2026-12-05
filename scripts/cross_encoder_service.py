"""Optional authenticated reranking service. Start with uvicorn or --warmup."""

from __future__ import annotations

from importlib.util import find_spec
import logging
import os
import secrets
from threading import Lock
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from .camara.common import load_env
from .camara.cross_encoder import DEFAULT_MODEL, get_ranker

load_env()
app = FastAPI(
    title="CAMARA Cross-Encoder", docs_url=None, redoc_url=None, openapi_url=None
)
logger = logging.getLogger(__name__)
inference_slot = Lock()


class RerankInput(BaseModel):
    query: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]
    documents: Annotated[
        list[Annotated[str, Field(min_length=1, max_length=9000)]],
        Field(min_length=1, max_length=30),
    ]


def authorize(authorization: Annotated[str | None, Header()] = None):
    token = os.getenv("CROSS_ENCODER_SERVICE_TOKEN", "")
    if not token:
        raise HTTPException(503, "Cross-Encoder service token is not configured")
    if not secrets.compare_digest(
        (authorization or "").encode(), f"Bearer {token}".encode()
    ):
        raise HTTPException(401, "Invalid service token")


@app.get("/health", dependencies=[Depends(authorize)])
def health():
    return {
        "configured": find_spec("sentence_transformers") is not None,
        "model": os.getenv("CROSS_ENCODER_MODEL", DEFAULT_MODEL),
    }


@app.post("/rerank", dependencies=[Depends(authorize)])
def rerank(sample: RerankInput):
    if not inference_slot.acquire(blocking=False):
        raise HTTPException(503, "Cross-Encoder is busy")
    try:
        return get_ranker().rank(sample.query, sample.documents)
    except Exception as exc:
        logger.warning("Cross-Encoder inference failed (%s)", type(exc).__name__)
        raise HTTPException(503, "Cross-Encoder inference is unavailable") from None
    finally:
        inference_slot.release()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--warmup", action="store_true", required=True)
    parser.parse_args()
    result = get_ranker().rank("CAMARA", ["CAMARA API specifications"])
    print(
        {
            key: result[key]
            for key in ["model", "revision", "device", "max_length", "inference_ms"]
        }
    )
