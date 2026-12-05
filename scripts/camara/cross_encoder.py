"""Optional Cross-Encoder inference; no model imports/downloads until first use."""

from __future__ import annotations

from functools import lru_cache
import math
import os
from threading import Lock
from time import perf_counter

DEFAULT_MODEL = "BAAI/bge-reranker-v2-m3"
DEFAULT_REVISION = "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"


def load_model(model, revision, device, max_length):
    from sentence_transformers import CrossEncoder
    from torch.nn import Identity

    return CrossEncoder(
        model,
        revision=revision,
        device=device,
        max_length=max_length,
        trust_remote_code=False,
        activation_fn=Identity(),
    )


class CrossEncoderRanker:
    def __init__(
        self,
        *,
        model=DEFAULT_MODEL,
        revision=DEFAULT_REVISION,
        device="cpu",
        max_length=8192,
        batch_size=2,
    ):
        if not 8 <= max_length <= 8192 or not 1 <= batch_size <= 30:
            raise ValueError("Invalid Cross-Encoder token or batch limit")
        self.model_name = model
        self.revision = revision
        self.device = device
        self.max_length = max_length
        self.batch_size = batch_size
        self.model = None
        self.lock = Lock()

    def rank(self, query, documents):
        if not query.strip() or not 1 <= len(documents) <= 30:
            raise ValueError("Expected a query and 1–30 documents")
        if not self.lock.acquire(blocking=False):
            raise RuntimeError("Cross-Encoder is busy")
        try:
            began = perf_counter()
            if self.model is None:
                self.model = load_model(
                    self.model_name, self.revision, self.device, self.max_length
                )
            pairs = [(query, text) for text in documents]
            truncated = [
                i
                for i, (q, d) in enumerate(pairs)
                if len(
                    self.model.tokenizer(
                        q, d, truncation=False, add_special_tokens=True
                    )["input_ids"]
                )
                > self.max_length
            ]
            scores = self.model.predict(
                pairs,
                batch_size=self.batch_size,
                show_progress_bar=False,
                convert_to_numpy=False,
            )
            values = [float(x) for x in scores]
            if len(values) != len(documents) or not all(map(math.isfinite, values)):
                raise ValueError("Invalid Cross-Encoder scores")
            indices = sorted(range(len(values)), key=lambda i: (-values[i], i))[:10]
            return {
                "results": [
                    {"index": i, "relevance_score": values[i]} for i in indices
                ],
                "model": self.model_name,
                "revision": self.revision,
                "device": self.device,
                "max_length": self.max_length,
                "truncated_pairs": truncated,
                "candidate_count": len(documents),
                "inference_ms": (perf_counter() - began) * 1000,
            }
        finally:
            self.lock.release()


@lru_cache(maxsize=1)
def get_ranker():
    model = os.getenv("CROSS_ENCODER_MODEL", DEFAULT_MODEL)
    revision = os.getenv("CROSS_ENCODER_REVISION")
    if not revision:
        if model != DEFAULT_MODEL:
            raise ValueError("CROSS_ENCODER_REVISION is required for a custom model")
        revision = DEFAULT_REVISION
    return CrossEncoderRanker(
        model=model,
        revision=revision,
        device=os.getenv("CROSS_ENCODER_DEVICE", "cpu"),
        max_length=int(os.getenv("CROSS_ENCODER_MAX_LENGTH", "8192")),
        batch_size=int(os.getenv("CROSS_ENCODER_BATCH_SIZE", "2")),
    )
