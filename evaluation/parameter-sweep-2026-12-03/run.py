"""Local calibration study. Collect dense top-50 once, then sweep without API calls.

Run from the repository root:
  .venv/bin/python evaluation/parameter-sweep-2026-12-03/run.py --collect
  .venv/bin/python evaluation/parameter-sweep-2026-12-03/run.py
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from datetime import datetime, timezone
import gzip
import hashlib
from itertools import product
import json
import math
import os
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.camara.common import Supabase, load_env
from scripts.camara.retrieval import embedding
from scripts.camara.evaluation import metrics

OUT = Path(__file__).resolve().parent
CORPUS = ROOT / 'artifacts/evaluation/selected-2026-11-29/corpus.json'
SOURCES = {'es': ROOT / 'evaluation/selected-2026-11-29',
           'en': ROOT / 'evaluation/selected-2026-11-29-en'}
GRID = {'k1': [.9, 1.2, 1.5, 2.0], 'b': [.3, .5, .75], 'k_rrf': [10, 30, 60]}
METRICS = ('precision_at_5', 'recall_at_5', 'hit_rate_at_5', 'mrr_at_10', 'map_at_10', 'ndcg_at_10')


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tokens(text):
    return re.findall(r'[a-z0-9_]+', text.lower())


class BM25:
    def __init__(self, corpus):
        self.postings = {r['id']: Counter(tokens(r['title'] + '\n' + r['content'])) for r in corpus}
        self.length = {cid: sum(c.values()) for cid, c in self.postings.items()}
        self.avgdl = sum(self.length.values()) / len(self.length)
        self.df = Counter(term for counts in self.postings.values() for term in counts)

    def rank(self, query, k1, b):
        query_terms = sorted(set(tokens(query)))
        result = []
        for cid, counts in self.postings.items():
            score = sum(math.log(1 + (len(self.postings) - self.df[t] + .5) / (self.df[t] + .5))
                        * counts[t] * (k1 + 1) / (counts[t] + k1 * (1 - b + b * self.length[cid] / self.avgdl))
                        for t in query_terms if counts[t])
            if score > 0:
                result.append({'id': cid, 'score': score})
        return sorted(result, key=lambda r: (-r['score'], r['id']))[:50]


def fuse_rrf(lexical, dense, k):
    scores = {}
    for ranking in (lexical, dense):
        for position, row in enumerate(ranking, 1):
            scores[row['id']] = scores.get(row['id'], 0) + 1 / (k + position)
    return sorted([{'id': cid, 'score': score} for cid, score in scores.items()],
                  key=lambda r: (-r['score'], r['id']))


def fuse_linear(lexical, dense, alpha):
    scores = {}
    for ranking, weight in ((lexical, alpha), (dense, 1 - alpha)):
        if not ranking:
            continue
        low = min(r['score'] for r in ranking)
        span = max(r['score'] for r in ranking) - low
        for row in ranking:
            normalized = (row['score'] - low) / span if span else 0
            scores[row['id']] = scores.get(row['id'], 0) + weight * normalized
    return sorted([{'id': cid, 'score': score} for cid, score in scores.items()],
                  key=lambda r: (-r['score'], r['id']))


def inputs():
    corpus = json.loads(CORPUS.read_text())
    conditions = {}
    for language, source in SOURCES.items():
        frozen = json.loads((source / 'frozen-inputs.json').read_text())
        queries = json.loads((source / 'queries.json').read_text())['queries']
        with gzip.open(source / 'qrels.json.gz', 'rb') as stream:
            raw = stream.read()
        assert hashlib.sha256(raw).hexdigest() == frozen['qrels_sha256']
        assert sha(CORPUS) == frozen['corpus_sha256']
        assert sha(source / 'queries.json') == frozen['queries_sha256']
        labels = json.loads(raw)
        judgments = {q['id']: {} for q in queries}
        for j in labels['judgments']:
            judgments[j['query_id']][j['chunk_id']] = j['grade']
        assert labels['snapshot'] == frozen['snapshot']
        assert all(set(g) == {r['id'] for r in corpus} for g in judgments.values())
        text = {q['id']: q['query'] for q in queries}
        if language == 'en':
            assert sha(source / 'translations.json') == frozen['translations_sha256']
            translations = json.loads((source / 'translations.json').read_text())
            text = {t['query_id']: t['retrieval_query'] for t in translations['translations']}
        assert set(text) == set(judgments)
        conditions[language] = {'queries': queries, 'text': text, 'judgments': judgments, 'frozen': frozen}
    assert conditions['es']['frozen']['snapshot'] == conditions['en']['frozen']['snapshot']
    return corpus, conditions


def dense_candidates(corpus, conditions, collect):
    path = OUT / 'dense-top50.json'
    identity = {'snapshot': conditions['en']['frozen']['snapshot'], 'model': 'text-embedding-3-small',
                'dimensions': 768, 'count': 50, 'corpus_sha256': sha(CORPUS),
                'queries': {language: d['text'] for language, d in conditions.items()}}
    cached = json.loads(path.read_text()) if path.exists() else {'identity': identity, 'results': {}}
    assert cached['identity'] == identity, 'Dense candidate cache belongs to different inputs'
    pending = [(language, qid, text) for language, d in conditions.items() for qid, text in d['text'].items()
               if language + '/' + qid not in cached['results']]
    if pending and not collect:
        raise ValueError('Dense top-50 cache incomplete; run once with --collect')
    if pending:
        load_env()
        if os.getenv('EMBEDDING_MODEL', identity['model']) != identity['model']:
            raise ValueError('Embedding model differs from the frozen snapshot')
        db = Supabase()
        snapshot = db.call('ck_snapshots?id=eq.' + identity['snapshot'] + '&select=status,embedding_model,embedding_dimensions,avgdl,chunks_count')
        assert len(snapshot) == 1 and snapshot[0]['status'] == 'complete'
        assert snapshot[0]['embedding_model'] == identity['model'] and snapshot[0]['embedding_dimensions'] == 768
        live = db.call('ck_chunks?snapshot_id=eq.' + identity['snapshot'] + '&select=id,api,version,title,content,source_url,length&order=id&limit=1000')
        index = BM25(corpus)
        assert len(live) == len(corpus) == snapshot[0]['chunks_count']
        assert math.isclose(index.avgdl, snapshot[0]['avgdl'], rel_tol=1e-12)
        assert all(r['length'] == index.length[r['id']] for r in live)
        assert sorted([{k: v for k, v in r.items() if k != 'length'} for r in live], key=lambda r: r['id']) == sorted(corpus, key=lambda r: r['id'])

        def fetch(item):
            language, qid, text = item
            started = time.perf_counter()
            vector = embedding(text)
            embedded = time.perf_counter()
            rows = db.rpc('ck_search_dense', {'p_snapshot': identity['snapshot'], 'p_embedding': vector,
                                             'p_api': None, 'p_version': None, 'p_count': 50})
            done = time.perf_counter()
            assert len(rows) == len({r['id'] for r in rows}) <= 50
            assert all(r['id'] in index.postings for r in rows)
            return language + '/' + qid, {'ranking': [{'id': r['id'], 'score': r['score']} for r in rows],
                                           'query_embedding': vector, 'embedding_ms': (embedded - started) * 1000,
                                           'dense_ms': (done - embedded) * 1000,
                                           'collected_at': datetime.now(timezone.utc).isoformat()}

        with ThreadPoolExecutor(2) as pool:
            for future in as_completed([pool.submit(fetch, item) for item in pending]):
                key, result = future.result()
                cached['results'][key] = result
                write_json(path, cached)
                print('Frozen dense top-50:', key, flush=True)
    return cached


def pick(rows, baseline):
    maximum = max(row['ndcg_at_10'] for row in rows)
    tied = [r for r in rows if abs(r['ndcg_at_10'] - maximum) <= 1e-12]
    return next((r for r in tied if all(r.get(k) == v for k, v in baseline.items())), tied[0])


def write_csv(path, rows):
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run(collect=False):
    corpus, conditions = inputs()
    cache = dense_candidates(corpus, conditions, collect)
    index = BM25(corpus)
    summary, details, rankings, selections = [], [], [], {}

    def evaluate(language, method, k1, b, k_rrf, alpha, results):
        d = conditions[language]
        config = {'condition': language, 'method': method, 'k1': k1, 'b': b, 'k_rrf': k_rrf, 'alpha': alpha}
        scored = []
        for q in d['queries']:
            ranking = results[q['id']][:10]
            score = metrics([r['id'] for r in ranking], d['judgments'][q['id']])
            score['mrr_at_10'] = score.pop('mrr')
            assert (score['ndcg_at_10'] is not None) == q['answerable']
            details.append({**config, 'query_id': q['id'], 'answerable': q['answerable'], **score})
            rankings.append({**config, 'query_id': q['id'], 'ranking': ranking})
            if q['answerable']:
                scored.append(score)
        row = {**config, 'evaluated_queries': len(scored),
               **{m: sum(r[m] for r in scored) / len(scored) for m in METRICS}}
        summary.append(row)
        return row

    validations = {}
    for language, d in conditions.items():
        dense = {qid: cache['results'][language + '/' + qid]['ranking'] for qid in d['text']}
        semantic = evaluate(language, 'semantic', None, None, None, None, dense)
        lexical, bm_rows, hybrid_rows = {}, [], []
        for k1, b in product(GRID['k1'], GRID['b']):
            lexical[k1, b] = {qid: index.rank(text, k1, b) for qid, text in d['text'].items()}
            bm_rows.append(evaluate(language, 'bm25', k1, b, None, None, lexical[k1, b]))
            for k in GRID['k_rrf']:
                fused = {qid: fuse_rrf(lexical[k1, b][qid], dense[qid], k) for qid in d['text']}
                hybrid_rows.append(evaluate(language, 'rrf', k1, b, k, None, fused))
        bm_best = pick(bm_rows, {'k1': 1.5, 'b': .75})
        rr_best = pick([r for r in hybrid_rows if r['k1'] == bm_best['k1'] and r['b'] == bm_best['b']], {'k_rrf': 60})
        linear_rows = []
        for k1, b, alpha in product(GRID['k1'], GRID['b'], [0, .25, .5, .75, 1]):
            fused = {qid: fuse_linear(lexical[k1, b][qid], dense[qid], alpha) for qid in d['text']}
            linear_rows.append(evaluate(language, 'linear_minmax', k1, b, None, alpha, fused))
        bm_base = next(r for r in bm_rows if r['k1'] == 1.5 and r['b'] == .75)
        rr_base = next(r for r in hybrid_rows if r['k1'] == 1.5 and r['b'] == .75 and r['k_rrf'] == 60)
        selections[language] = {'baseline_bm25': bm_base, 'best_bm25': bm_best,
                                'baseline_rrf': rr_base, 'best_rrf_after_bm25_tuning': rr_best,
                                'best_joint_rrf': pick(hybrid_rows, {'k1': 1.5, 'b': .75, 'k_rrf': 60}),
                                'semantic': semantic, 'best_linear_after_bm25_tuning': pick([r for r in linear_rows if r['k1'] == bm_best['k1'] and r['b'] == bm_best['b']], {'alpha': .5}),
                                'best_joint_linear': pick(linear_rows, {'k1': 1.5, 'b': .75, 'alpha': .5})}
        archived = json.loads((SOURCES[language] / 'results.json').read_text())
        old_bm = next(r for r in archived['summary'] if r['method'] == 'bm25')
        assert abs(old_bm['ndcg_at_10'] - bm_base['ndcg_at_10']) < 1e-12
        old_ranks = {r['query_id']: [x['chunk_id'] for x in r['ranking']]
                     for r in json.loads((SOURCES[language] / 'rankings.json').read_text())['rankings'] if r['method'] == 'bm25'}
        validations[language] = {'baseline_bm25_ndcg_matches_archive': True,
                                 'identical_baseline_bm25_rankings': sum([r['id'] for r in lexical[1.5, .75][qid]][:10] == old_ranks[qid] for qid in d['text']),
                                 'queries': len(d['queries']),
                                 'semantic_ndcg_delta_vs_archive': semantic['ndcg_at_10'] - next(r['ndcg_at_10'] for r in archived['summary'] if r['method'] == 'semantic'),
                                 'rrf_ndcg_delta_vs_archive': rr_base['ndcg_at_10'] - next(r['ndcg_at_10'] for r in archived['summary'] if r['method'] == 'hybrid')}

    protocol = {'snapshot': conditions['en']['frozen']['snapshot'], 'primary_condition': 'en', 'sensitivity_condition': 'es',
                'grid': GRID, 'selection_metric': 'macro nDCG@10 on the 16 answerable queries',
                'selection_rule': 'Select k1/b by BM25 nDCG, then RRF k with that fixed pair. Also report best of all 36 joint configurations.',
                'ties': 'Within 1e-12, retain literature baseline where available; otherwise use first grid order.',
                'linear_comparator': {'normalization': 'per-query min-max within each top-50 list; missing scores=0; zero span=0', 'alpha': [0, .25, .5, .75, 1], 'alpha_meaning': 'BM25 weight', 'extension': 'After the initial sequential comparison, the alpha grid was also crossed with all 12 BM25 pairs to check joint optima. This is additional exploratory analysis.'},
                'positive_grade': '>0', 'ndcg_gain': '2^grade-1', 'discount': 'log2(rank+1)', 'candidates_per_index': 50,
                'filters': None, 'stopword_filter': False, 'reranking': 'Not run: this study isolates retrieval and fusion parameters.',
                'corpus_sha256': sha(CORPUS), 'dense_cache_sha256': sha(OUT / 'dense-top50.json'),
                'source_sha256': {str(p.relative_to(ROOT)): sha(p) for p in [Path(__file__), ROOT / 'scripts/camara/evaluation.py']},
                'input_sha256': {language: {name: sha(p / name) for name in ['queries.json', 'qrels.json.gz', 'rankings.json', 'results.json'] + (['translations.json'] if language == 'en' else [])} for language, p in SOURCES.items()},
                'new_generation_calls': 0, 'new_rerank_calls': 0, 'new_judge_calls': 0,
                'dense_cache_entries': len(cache['results']), 'api_calls_in_replay': 0,
                'limitation': 'Exploratory calibration on previously used queries and judgments, without held-out validation. Relevance labels are known judgments, not an exhaustive independent assessment of all negatives.'}
    write_json(OUT / 'protocol.json', protocol)
    write_json(OUT / 'selections.json', selections)
    write_json(OUT / 'baseline-validation.json', validations)
    write_json(OUT / 'rankings.json', rankings)
    write_csv(OUT / 'grid.csv', summary)
    write_csv(OUT / 'per-query.csv', details)
    print(json.dumps(selections, ensure_ascii=False, indent=2))
    print('Validation:', json.dumps(validations, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collect', action='store_true', help='Allow missing dense candidates to be collected using OpenAI and Supabase')
    run(parser.parse_args().collect)
