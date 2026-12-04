import importlib.util
from pathlib import Path
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'evaluation/parameter-sweep-2026-12-03/run.py'
spec = importlib.util.spec_from_file_location('parameter_sweep', SCRIPT)
sweep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sweep)


class ParameterSweepTests(unittest.TestCase):
    def test_k_controls_head_preference_versus_agreement(self):
        lexical = [{'id': 'a', 'score': 20}] + [{'id': f'x{i}', 'score': 1} for i in range(18)] + [{'id': 'b', 'score': .1}]
        semantic = [{'id': f'y{i}', 'score': .5} for i in range(19)] + [{'id': 'b', 'score': .1}]
        self.assertEqual(sweep.fuse_rrf(lexical, semantic, 10)[0]['id'], 'a')
        self.assertEqual(sweep.fuse_rrf(lexical, semantic, 60)[0]['id'], 'b')
        self.assertEqual(len(sweep.fuse_rrf(lexical, semantic, 60)), 39)

    def test_normalized_linear_fusion_is_invariant_to_positive_affine_rescaling(self):
        lexical = [{'id': 'a', 'score': 20}, {'id': 'b', 'score': 10}]
        semantic = [{'id': 'b', 'score': .95}, {'id': 'a', 'score': .3}]
        scaled = [{'id': r['id'], 'score': r['score'] * 100 + 7} for r in lexical]
        a = sweep.fuse_linear(lexical, semantic, .25)
        b = sweep.fuse_linear(scaled, semantic, .25)
        self.assertEqual(a, b)
        self.assertEqual(a[0]['id'], 'b')

    def test_bm25_uses_chunk_lengths_and_term_frequency(self):
        corpus = [{'id': 'a', 'title': '', 'content': 'maxAge maxAge'},
                  {'id': 'b', 'title': '', 'content': 'maxAge other other other'}]
        index = sweep.BM25(corpus)
        rows = index.rank('maxAge maxAge', 1.5, .75)
        self.assertEqual(rows[0]['id'], 'a')
        self.assertEqual(rows, index.rank('maxAge', 1.5, .75))
        self.assertEqual(index.rank('missing', 1.5, .75), [])
