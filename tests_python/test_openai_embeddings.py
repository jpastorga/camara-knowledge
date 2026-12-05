import unittest
from unittest.mock import patch
from scripts.camara.retrieval import embedding


class OpenAIEmbeddingTests(unittest.TestCase):
    def test_document_and_query_use_same_model_and_dimensions(self):
        for document in [False, True]:
            with (
                self.subTest(document=document),
                patch.dict(
                    "os.environ",
                    {
                        "OPENAI_API_KEY": "fixture-only",
                        "EMBEDDING_MODEL": "text-embedding-3-small",
                    },
                ),
                patch(
                    "scripts.camara.retrieval.request",
                    return_value={"data": [{"embedding": [3, 4] + [0] * 766}]},
                ) as send,
            ):
                result = embedding("body", document=document, title="Title")
                self.assertEqual(result[:2], [0.6, 0.8])
                self.assertEqual(
                    send.call_args.args[0], "https://api.openai.com/v1/embeddings"
                )
                self.assertEqual(
                    send.call_args.kwargs["data"],
                    {
                        "model": "text-embedding-3-small",
                        "input": "Title\nbody" if document else "body",
                        "dimensions": 768,
                        "encoding_format": "float",
                    },
                )

    def test_invalid_vectors_are_rejected(self):
        for vector in [[1, 2], [0] * 768, [float("nan")] * 768, ["bad"] + [0] * 767]:
            with (
                self.subTest(vector_type=type(vector[0]).__name__),
                patch.dict("os.environ", {"OPENAI_API_KEY": "fixture-only"}),
                patch(
                    "scripts.camara.retrieval.request",
                    return_value={"data": [{"embedding": vector}]},
                ),
            ):
                with self.assertRaises(ValueError):
                    embedding("query")
