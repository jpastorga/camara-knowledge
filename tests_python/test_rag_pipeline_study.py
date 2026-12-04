import importlib.util
from pathlib import Path
import unittest

PATH = Path(__file__).resolve().parents[1] / 'evaluation/rag-pipeline-2026-12-03/offline.py'


def study():
    spec = importlib.util.spec_from_file_location('rag_pipeline_study', PATH)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class VersionSelectionTests(unittest.TestCase):
    def test_comparison_keeps_both_named_versions(self):
        m = study()
        rows = [{'id': str(i), 'api': 'sim-swap', 'version': version,
                 'title': '', 'content': 'method: POST\npath: /check\nkind: request\nsection_path: /requestBody\n'}
                for i, version in enumerate(['1.0.0', '2.0.0', '3.0.0'])]
        self.assertEqual([r['version'] for r in m.select_versions(rows, 'Compare SIM Swap 1.0.0 and 2.0.0', rows)], ['1.0.0', '2.0.0'])

    def test_latest_retains_request_and_response_evidence(self):
        m = study()
        rows = [{'id': str(i), 'api': 'sim-swap', 'version': v, 'title': '',
                 'content': f'method: POST\npath: /check\nkind: {kind}\nsection_path: /{kind}\n'}
                for i, (v, kind) in enumerate([('1.0.0', 'request'), ('2.0.0', 'request'), ('2.0.0', 'response')])]
        result = m.select_versions(rows, 'SIM Swap check endpoint', rows)
        self.assertEqual([r['id'] for r in result], ['1', '2'])

    def test_citation_after_period_remains_attached_to_claim(self):
        import sys
        sys.path.insert(0,str(PATH.parent))
        import experiments
        self.assertEqual(experiments.citation_groups('maxAge se mide en horas. [1]\n\nDevuelve swapped. [2]'),
                         ['maxAge se mide en horas. [1]', 'Devuelve swapped. [2]'])


if __name__ == '__main__':
    unittest.main()
