import unittest
import collect_test


def fixture():
    config = {
        "snapshot": "snapshot",
        "methods": {
            "bm25": {"k1": 0.9, "b": 0.5},
            "hybrid": {"k1": 0.9, "b": 0.3, "rrf_k": 60},
        },
        "expected_answerable": 56,
        "expected_negatives": 16,
        "test_tuning_allowed": False,
    }
    queries = [
        {
            "id": f"q{i}",
            "split": "test",
            "query_en": "Question",
            "answerability_proposal": i < 56,
            "test_eligible": None,
        }
        for i in range(72)
    ]
    return config, queries


class FrozenProtocolTests(unittest.TestCase):
    def test_expected_frozen_membership(self):
        config, queries = fixture()
        collect_test.validate_protocol(config, queries)

    def test_reject_dev_query(self):
        config, queries = fixture()
        queries[0]["split"] = "dev"
        with self.assertRaises(ValueError):
            collect_test.validate_protocol(config, queries)

    def test_reject_excluded_or_duplicate_queries(self):
        for mutation in ["excluded", "duplicate"]:
            with self.subTest(mutation=mutation):
                config, queries = fixture()
                if mutation == "excluded":
                    queries[0]["test_eligible"] = False
                else:
                    queries[1]["id"] = queries[0]["id"]
                with self.assertRaises(ValueError):
                    collect_test.validate_protocol(config, queries)

    def test_reject_untranslated_or_miscounted_queries(self):
        config, queries = fixture()
        queries[0]["query_en"] = ""
        with self.assertRaises(ValueError):
            collect_test.validate_protocol(config, queries)
        config, queries = fixture()
        queries.pop()
        with self.assertRaises(ValueError):
            collect_test.validate_protocol(config, queries)

    def test_test_parameter_search_forbidden(self):
        config, queries = fixture()
        config["test_tuning_allowed"] = True
        with self.assertRaises(ValueError):
            collect_test.validate_protocol(config, queries)


if __name__ == "__main__":
    unittest.main()
