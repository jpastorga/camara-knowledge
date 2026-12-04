import importlib.util
from pathlib import Path
import unittest

PATH = Path(__file__).resolve().parents[1] / 'evaluation/ir-understanding-2026-12-03/tokenization.py'


def study():
    spec = importlib.util.spec_from_file_location('ir_tokenization_study', PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DomainTokenizationTests(unittest.TestCase):
    def test_complete_identifiers_and_parts_are_searchable(self):
        m = study()
        terms = m.tokenize('phoneNumber check_sim_swap OAuthToken HTTPResponse', split=True)
        self.assertTrue({'phonenumber', 'phone', 'number', 'check_sim_swap', 'check', 'sim', 'swap',
                         'oauthtoken', 'auth', 'token', 'httpresponse', 'http', 'response'} <= set(terms))

    def test_plain_words_are_not_counted_twice(self):
        self.assertEqual(study().tokenize('phone number phone', split=True), ['phone', 'number', 'phone'])

    def test_natural_language_matches_camelcase_chunk(self):
        m = study()
        corpus = [{'id': 'a', 'title': '', 'content': 'phoneNumber'},
                  {'id': 'b', 'title': '', 'content': 'emailAddress'}]
        self.assertEqual(m.Index(corpus, split=False).rank('phone number', 1.5, .75), [])
        self.assertEqual(m.Index(corpus, split=True).rank('phone number', 1.5, .75)[0]['id'], 'a')

    def test_stemming_preserves_full_domain_identifiers(self):
        m = study()
        stem = lambda token: {'numbers': 'number', 'checks': 'check'}.get(token, token)
        terms = m.tokenize('checks phoneNumbers', split=True, stem=stem)
        self.assertEqual(terms, ['check', 'phonenumbers', 'phone', 'number'])


if __name__ == '__main__':
    unittest.main()
