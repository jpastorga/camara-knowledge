"""Offline factorial study; production tokenization is not modified."""
from collections import Counter
from functools import lru_cache
import importlib.metadata
import importlib.util
from itertools import product
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('parameter_study', OUT.parent / 'parameter-sweep-2026-12-03/run.py')
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)


def tokenize(text, *, split=False, stem=None):
    terms = []
    for raw in re.findall(r'[A-Za-z0-9_]+', text):
        full = raw.lower()
        separated = re.sub(r'([A-Z]+)([A-Z][a-z])', r'\1 \2', raw)
        separated = re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', separated).replace('_', ' ')
        parts = separated.lower().split()
        compound = len(parts) > 1
        if split and compound:
            terms.append(full)
            terms.extend(stem(p) if stem else p for p in parts)
        else:
            terms.append(stem(full) if stem else full)
    return terms


class Index:
    def __init__(self, corpus, *, split=False, stem=None):
        self.split, self.stem = split, stem
        self.postings = {r['id']: Counter(tokenize(r['title'] + '\n' + r['content'], split=split, stem=stem)) for r in corpus}
        self.length = {cid: sum(counts.values()) for cid, counts in self.postings.items()}
        self.avgdl = sum(self.length.values()) / len(self.length)
        self.df = Counter(t for counts in self.postings.values() for t in counts)

    def rank(self, query, k1, b, remove_stopwords=False):
        if remove_stopwords:
            excluded = set(json.loads((ROOT / 'config/bm25-stopwords.json').read_text())['words'])
            # Match the existing flag: remove whole query tokens before optional expansion/stemming.
            query = ' '.join(raw for raw in re.findall(r'[A-Za-z0-9_]+', query) if raw.lower() not in excluded)
        terms = sorted(set(tokenize(query, split=self.split, stem=self.stem)))
        result = []
        for cid, counts in self.postings.items():
            score = sum(math.log(1 + (len(self.postings) - self.df[t] + .5) / (self.df[t] + .5))
                        * counts[t] * (k1 + 1) / (counts[t] + k1 * (1 - b + b * self.length[cid] / self.avgdl))
                        for t in terms if counts[t])
            if score > 0:
                result.append({'id': cid, 'score': score})
        return sorted(result, key=lambda r: (-r['score'], r['id']))[:50]


def run():
    try:
        import snowballstemmer
    except ImportError:
        sys.path.insert(0, '/tmp/camara-ir-study-deps')
        import snowballstemmer
    stemmer = snowballstemmer.stemmer('english')
    stem = lru_cache(maxsize=None)(stemmer.stemWord)
    corpus, conditions = base.inputs()
    dense_cache = base.dense_candidates(corpus, conditions, False)
    summaries, details, rankings = [], [], []
    for split, stemming in product((False, True), repeat=2):
        index = Index(corpus, split=split, stem=stem if stemming else None)
        for language, d in conditions.items():
            for setting, (k1, b, k) in {'original': (1.5, .75, 60), 'tuned_bm25_pair': (.9, .5, 30)}.items():
                for stopwords in (False, True):
                    grouped = {'bm25': [], 'rrf': []}
                    config = {'language': language, 'parameters': setting, 'split_identifiers': split,
                              'stemming': stemming, 'query_stopwords': stopwords, 'k1': k1, 'b': b, 'k_rrf': k}
                    for q in d['queries']:
                        qid = q['id']
                        lexical = index.rank(d['text'][qid], k1, b, stopwords)
                        dense = dense_cache['results'][language + '/' + qid]['ranking']
                        for method, rows in [('bm25', lexical), ('rrf', base.fuse_rrf(lexical, dense, k))]:
                            ids = [r['id'] for r in rows[:10]]
                            scores = base.metrics(ids, d['judgments'][qid])
                            scores['mrr_at_10'] = scores.pop('mrr')
                            relevant = {cid for cid, grade in d['judgments'][qid].items() if grade > 0}
                            scores['recall_at_10'] = len(set(ids) & relevant) / len(relevant) if relevant else None
                            details.append({**config, 'method': method, 'query_id': qid, **scores})
                            rankings.append({**config, 'method': method, 'query_id': qid, 'ranking': rows[:10]})
                            if relevant:
                                grouped[method].append(scores)
                    for method, scores in grouped.items():
                        summaries.append({**config, 'method': method, 'evaluated_queries': len(scores),
                                          **{key: sum(s[key] for s in scores) / len(scores) for key in scores[0]}})
    base.write_csv(OUT / 'tokenization-summary.csv', summaries)
    base.write_csv(OUT / 'tokenization-per-query.csv', details)
    base.write_json(OUT / 'tokenization-rankings.json', rankings)
    base.write_json(OUT / 'tokenization-config.json', {
        'source_sha256': base.sha(Path(__file__)), 'protocol_sha256': base.sha(OUT / 'protocol.md'),
        'corpus_sha256': base.sha(base.CORPUS), 'dense_cache_sha256': base.sha(base.OUT / 'dense-top50.json'),
        'snowballstemmer_version': importlib.metadata.version('snowballstemmer'),
        'stemmer': 'english (Snowball)', 'whole_identifiers': 'Preserved without stemming in split mode; parts are stemmed.',
        'length': 'Number of emitted index tokens, including full identifiers and their added parts.',
        'stopwords': json.loads((ROOT / 'config/bm25-stopwords.json').read_text()),
        'stopword_scope': 'Query only, before expansion/stemming; document tokens unchanged.',
        'retuning_per_variant': False, 'rerank_calls': 0, 'new_embedding_calls': 0,
        'metrics': 'Existing six definitions plus relevant top-10 / all known relevant for Recall@10.',
        'limitation': 'Exploratory, same previously used queries and incomplete judgments; no independent validation.'})
    for r in summaries:
        if r['language'] == 'en' and r['parameters'] == 'original' and r['method'] == 'bm25':
            print({k: r[k] for k in ['split_identifiers', 'stemming', 'query_stopwords', 'ndcg_at_10', 'recall_at_10']})


if __name__ == '__main__':
    run()
