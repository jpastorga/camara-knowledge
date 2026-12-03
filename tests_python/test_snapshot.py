import unittest
from unittest.mock import Mock, patch
from scripts.camara.retrieval import retrieve_all


class SnapshotValidationTests(unittest.TestCase):
    def test_unpublished_or_incompatible_snapshot_never_requests_embeddings(self):
        cases = [
            [],
            [
                {
                    "status": "building",
                    "embedding_model": "text-embedding-3-small",
                    "embedding_dimensions": 768,
                }
            ],
            [
                {
                    "status": "complete",
                    "embedding_model": "another-model",
                    "embedding_dimensions": 768,
                }
            ],
            [
                {
                    "status": "complete",
                    "embedding_model": "text-embedding-3-small",
                    "embedding_dimensions": 1536,
                }
            ],
        ]
        for metadata in cases:
            with self.subTest(metadata=metadata):
                db = Mock()
                db.call.return_value = metadata
                db.rpc.return_value = []
                with (
                    patch(
                        "scripts.camara.retrieval.embedding", return_value=[1.0] * 768
                    ) as embed,
                    patch(
                        "scripts.camara.retrieval.apply_rerank", return_value=([], {})
                    ),
                ):
                    with self.assertRaises(ValueError):
                        retrieve_all(
                            db, "SIM Swap", "11111111-1111-4111-8111-111111111111"
                        )
                    embed.assert_not_called()
