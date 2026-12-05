import copy
import gzip
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from scripts.run_stopword_evaluation import load_inputs, compare_reports, export_condition, load_retry_records, METHODS, CONDITIONS
from scripts.camara.common import write_json
from scripts.camara.bm25_query import prepare_bm25_query


class StopwordEvaluationTests(unittest.TestCase):
    def test_retry_reuses_successful_pairs_and_rejects_changed_configuration(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            self.fixture(directory)
            queries = json.loads((directory / 'queries.json').read_text())['queries']
            config = {key: 'same' for key in (
                'snapshot', 'frozen_inputs', 'stopwords_sha256', 'conditions', 'embedding_model',
                'embedding_dimensions', 'rerank_model', 'bm25_k1', 'bm25_b', 'rrf_constant',
                'candidates_per_index', 'rerank_candidates', 'top_k', 'concurrent_queries')}
            config['source_sha256'] = {'scripts/camara/retrieval.py': 'abc'}
            records = {c: {q['id']: {m: {} for m in METHODS} for q in queries} for c in CONDITIONS}
            records['with_stopword_filter']['s02']['rerank']['excluded'] = True
            write_json(directory / 'execution-config.json', config)
            write_json(directory / 'raw-records.json', records)
            restored, pending = load_retry_records(directory, config, queries)
            self.assertEqual(pending, ['s02'])
            self.assertEqual(restored['without_stopword_filter']['s01'], records['without_stopword_filter']['s01'])
            changed = {**config, 'embedding_model': 'different'}
            with self.assertRaisesRegex(ValueError, 'embedding_model'):
                load_retry_records(directory, changed, queries)

    def test_uses_frozen_translations_and_rejects_changed_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            corpus = self.fixture(directory)
            frozen, queries, english, grades = load_inputs(directory, corpus)
            self.assertEqual(len(queries), 2)
            self.assertEqual(english, {'s01': 'The tenureDate', 's02': 'The missing API'})
            self.assertEqual(sum(q['answerable'] for q in queries), 1)
            self.assertEqual(grades, {'s01': {'chunk-a': 2}, 's02': {'chunk-a': 0}})
            translations = json.loads((directory / 'translations.json').read_text())
            translations['translations'][0]['retrieval_query'] += ' changed'
            (directory / 'translations.json').write_text(json.dumps(translations))
            with self.assertRaisesRegex(ValueError, 'translations.json changed'):
                load_inputs(directory, corpus)

    def test_deltas_compare_same_query_and_method(self):
        rows = [{'query_id': 's01', 'method': method, 'precision_at_5': .2, 'hit_rate_at_5': 1, 'map_at_10': .3, 'recall_at_5': .5,
                 'mrr_at_10': .25, 'ndcg_at_10': .3, 'latency_ms': 10} for method in METHODS]
        baseline = {'summary': [{k: v for k, v in row.items() if k != 'query_id'} for row in rows],
                    'per_query': rows}
        filtered = copy.deepcopy(baseline)
        for row in filtered['summary'] + filtered['per_query']:
            row['recall_at_5'] += .1
            row['latency_ms'] += 5
        summary, changes = compare_reports({'without_stopword_filter': baseline, 'with_stopword_filter': filtered})
        self.assertEqual(len(summary), 8)
        self.assertEqual(len(changes), 4)
        for row in summary[4:] + changes:
            self.assertAlmostEqual(row['delta_recall_at_5'], .1)
            self.assertAlmostEqual(row['delta_latency_ms'], 5)
            self.assertEqual(row['delta_mrr_at_10'], 0)
            self.assertEqual(row['delta_ndcg_at_10'], 0)

    def test_export_uses_shared_qrels_and_excludes_no_answer_from_means(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            corpus = self.fixture(directory)
            frozen, queries, english, grades = load_inputs(directory, corpus)
            records = {q['id']: {method: {
                'sources': [{'id': 'chunk-a', 'api': 'kyc-tenure', 'version': '0.3.0',
                             'title': 'Request', 'source_url': 'https://example.org/spec', 'score': 1}],
                'rerank_applied': method == 'rerank', 'usage': {},
                'bm25_preprocessing': prepare_bm25_query(english[q['id']], True),
                'timings': {'bm25_ms': 10, 'embedding_ms': 20, 'semantic_ms': 30, 'fusion_ms': 1, 'rerank_ms': 100},
            } for method in METHODS} for q in queries}
            report = export_condition(directory, frozen['snapshot'], 'with_stopword_filter', queries, english, grades, records)
            self.assertEqual(len(report['per_query']), 4)
            self.assertEqual(len(report['no_answer']), 4)
            self.assertEqual([r['latency_ms'] for r in report['summary']], [10, 50, 61, 161])
            for row in report['summary']:
                self.assertEqual(row['evaluated_queries'], 1)
                self.assertEqual(row['recall_at_5'], 1)
            self.assertTrue(all(r['recall_at_5'] is None for r in report['no_answer']))
            records['s01']['rerank']['excluded'] = True
            with self.assertRaisesRegex(ValueError, 'Failed with_stopword_filter/s01/rerank'):
                export_condition(directory, frozen['snapshot'], 'with_stopword_filter', queries, english, grades, records)

    def fixture(self, directory):
        snapshot = 'cd6092c2-ccf0-592a-aeeb-12962fade770'
        queries = [{'id': 's01', 'query': 'tenureDate', 'answerable': True, 'category': 'identifier'},
                   {'id': 's02', 'query': 'API ausente', 'answerable': False, 'category': 'no_answer'}]
        write_json(directory / 'queries.json', {'policy': {'snapshot': snapshot}, 'queries': queries})
        write_json(directory / 'translations.json', {'snapshot': snapshot, 'translations': [
            {'query_id': q['id'], 'query': q['query'], 'retrieval_query': en}
            for q, en in zip(queries, ['The tenureDate', 'The missing API'])]})
        raw = json.dumps({'snapshot': snapshot, 'policy': {}, 'judgments': [
            {'query_id': 's01', 'chunk_id': 'chunk-a', 'grade': 2},
            {'query_id': 's02', 'chunk_id': 'chunk-a', 'grade': 0}]}).encode()
        (directory / 'qrels.json.gz').write_bytes(gzip.compress(raw))
        corpus = directory / 'corpus.json'
        write_json(corpus, [{'id': 'chunk-a'}])
        digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
        write_json(directory / 'frozen-inputs.json', {'snapshot': snapshot,
            'queries_sha256': digest(directory / 'queries.json'),
            'translations_sha256': digest(directory / 'translations.json'),
            'qrels_sha256': hashlib.sha256(raw).hexdigest(), 'corpus_sha256': digest(corpus)})
        return corpus


if __name__ == '__main__':
    unittest.main()
