import json
from pathlib import Path
import unittest

from scripts.recompute_evaluation import recompute


class RecomputeEvaluationTests(unittest.TestCase):
    def test_reproduces_each_query_strategy_pair(self):
        for name in ('selected-2026-11-29', 'selected-2026-11-29-en'):
            with self.subTest(condition=name):
                self.check_pairs(Path(__file__).resolve().parents[1] / 'evaluation' / name)

    def check_pairs(self, directory):
        report = recompute(directory)
        expected = {
            (row['query_id'], row['method']): row
            for row in json.loads((directory / 'results.json').read_text())['per_query']
        }
        self.assertEqual(len(expected), 64)
        for row in report['per_query']:
            archived = expected[(row['query_id'], row['method'])]
            for key in ('recall_at_5', 'mrr_at_10', 'ndcg_at_10'):
                self.assertAlmostEqual(row[key], archived[key], places=12)

    def test_reproduces_all_archived_metrics_without_provider_calls(self):
        directory = Path(__file__).resolve().parents[1] / 'evaluation/selected-2026-11-29'
        report = recompute(directory)
        original = json.loads((directory / 'results.json').read_text())
        self.assertEqual(len(report['per_query']), 64)
        self.assertEqual(len(report['no_answer']), 16)
        for expected, actual in zip(original['summary'], report['summary']):
            self.assertEqual(actual['method'], expected['method'])
            self.assertEqual(actual['evaluated_queries'], 16)
            for key in ('recall_at_5', 'mrr_at_10', 'ndcg_at_10'):
                self.assertAlmostEqual(actual[key], expected[key], places=12)
        for row in report['no_answer']:
            for key in ('recall_at_5', 'mrr_at_10', 'ndcg_at_10'):
                self.assertIsNone(row[key])


if __name__ == '__main__':
    unittest.main()
