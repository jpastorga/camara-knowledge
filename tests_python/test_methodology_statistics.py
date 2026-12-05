import importlib.util
from pathlib import Path
import unittest

PATH=Path(__file__).resolve().parents[1]/'evaluation/methodology-2026-12-03/statistical_analysis.py'


def study():
    spec=importlib.util.spec_from_file_location('methodology_statistics',PATH)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


class StatisticalMethodsTests(unittest.TestCase):
    def test_holm_preserves_original_order_and_is_monotone(self):
        self.assertEqual(study().holm([.04,.001,.03]),[.06,.003,.06])

    def test_paired_randomization_counts_all_sign_assignments(self):
        self.assertEqual(study().permutation_p([1,1,1],3),.25)
        self.assertEqual(study().permutation_p([0,0],2),1)

    def test_weighted_kappa_does_not_invent_agreement_for_constant_ratings(self):
        m=study()
        self.assertEqual(m.weighted_kappa([0,1,2],[0,1,2]),1)
        self.assertEqual(m.weighted_kappa([0,0,2,2],[2,2,0,0]),-1)
        self.assertIsNone(m.weighted_kappa([2,2],[2,2]))


if __name__=='__main__':unittest.main()
