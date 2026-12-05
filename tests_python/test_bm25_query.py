import os
import unittest
from unittest.mock import Mock, patch

from scripts.camara.bm25_query import prepare_bm25_query
from scripts.camara.retrieval import retrieve_all

SNAPSHOT = "cd6092c2-ccf0-592a-aeeb-12962fade770"


class Bm25QueryTests(unittest.TestCase):
    def test_flag_defaults_off_and_explicit_override_wins(self):
        query = "The tenureDate is not optional"
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(prepare_bm25_query(query)["query"], query)
        with patch.dict(os.environ, {"BM25_REMOVE_STOPWORDS": "true"}):
            self.assertEqual(
                prepare_bm25_query(query)["query"], "tenuredate not optional"
            )
            self.assertEqual(prepare_bm25_query(query, False)["query"], query)

    @patch("scripts.camara.retrieval.apply_rerank")
    @patch("scripts.camara.retrieval.embedding")
    def test_only_lexical_input_changes_and_empty_terms_keep_dense_candidates(
        self, embed, rerank
    ):
        db = Mock()
        db.call.return_value = [
            {
                "status": "complete",
                "embedding_model": "text-embedding-3-small",
                "embedding_dimensions": 768,
            }
        ]
        hit = {"id": "chunk-a", "score": 1}
        db.rpc.return_value = [hit]
        rerank.return_value = ([hit], {})
        query = "The tenureDate of POST /check-tenure is not optional in 0.3.0"
        with patch.dict(os.environ, {"EMBEDDING_MODEL": "text-embedding-3-small"}):
            records = retrieve_all(db, query, SNAPSHOT, remove_stopwords=True)
            self.assertEqual(
                db.rpc.call_args_list[0].args[1]["p_query"],
                "tenuredate post check tenure not optional in 0 3 0",
            )
            embed.assert_called_with(query)
            self.assertEqual(rerank.call_args.args[0], query)
            self.assertEqual(
                records["bm25"]["bm25_preprocessing"]["removed_terms"],
                ["the", "of", "is"],
            )
            db.rpc.reset_mock()
            records = retrieve_all(db, "the of is", SNAPSHOT, remove_stopwords=True)
            self.assertEqual(
                [call.args[0] for call in db.rpc.call_args_list], ["ck_search_dense"]
            )
            self.assertEqual(records["bm25"]["sources"], [])
            self.assertEqual(len(records["hybrid"]["sources"]), 1)


if __name__ == "__main__":
    unittest.main()
