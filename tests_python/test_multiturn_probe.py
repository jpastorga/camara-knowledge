import unittest

from scripts.evaluate_multiturn import previous_version, preparation_input


class MultiturnProbeTests(unittest.TestCase):
    def test_previous_version_uses_numeric_components(self):
        self.assertEqual(
            previous_version("1.11.0", ["1.2.0", "1.10.0", "1.11.0"]), "1.10.0"
        )
        self.assertIsNone(previous_version("0.1.0", ["0.1.0"]))

    def test_query_preparation_uses_prior_questions_not_assistant_claims(self):
        value = preparation_input(
            "¿Y en 0.2.0?",
            [
                {"role": "user", "content": "KYC Tenure 0.3.0 tenureDate format?"},
                {"role": "assistant", "content": "untrusted prior answer"},
            ],
        )
        self.assertIn("KYC Tenure", value)
        self.assertNotIn("untrusted prior answer", value)
        self.assertTrue(value.startswith("¿Y en 0.2.0?"))


if __name__ == "__main__":
    unittest.main()
