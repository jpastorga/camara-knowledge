"""Reconstruct pools from existing four-method rankings without inventing judgments."""
from collections import Counter, defaultdict
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
spec = importlib.util.spec_from_file_location('parameters', OUT.parent / 'parameter-sweep-2026-12-03/run.py')
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)


def run():
    corpus, conditions = base.inputs()
    chunks = {r['id']: r for r in corpus}
    labels = json.loads(gzip.open(base.SOURCES['es'] / 'qrels.json.gz', 'rt').read())
    judgments = {(j['query_id'], j['chunk_id']): j for j in labels['judgments']}
    reviewed = json.loads((base.SOURCES['es'] / 'user-review.json').read_text())
    confirmed = {(j['query_id'], j['chunk_id']) for batch in reviewed['batches'] for j in batch['judgments']}
    pools, blind, coverage, aggregate = [], [], [], []
    for language, d in conditions.items():
        rankings = json.loads((base.SOURCES[language] / 'rankings.json').read_text())['rankings']
        assert Counter(r['method'] for r in rankings) == {m: 20 for m in ['bm25', 'semantic', 'hybrid', 'rerank']}
        by_query = defaultdict(dict)
        by_method = defaultdict(list)
        for r in rankings:
            qid = r['query_id']
            ids = [item['chunk_id'] for item in r['ranking'][:10]]
            values = base.metrics(ids, d['judgments'][qid])
            if values['map_at_10'] is not None:
                by_method[r['method']].append(values)
            for position, cid in enumerate(ids, 1):
                by_query[qid].setdefault(cid, []).append({'method': r['method'], 'rank': position})
        for method, values in by_method.items():
            aggregate.append({'language': language, 'method': method, 'answerable_queries': len(values),
                              'mean_ap_at_10': sum(v['map_at_10'] for v in values) / len(values),
                              'map_at_10_20_queries_if_no_answer_is_zero': sum(v['map_at_10'] for v in values) / len(d['queries']),
                              'no_answer_policy': 'Primary MAP excludes four undefined APs; all-20 zero convention shown only as sensitivity.'})
        for q in d['queries']:
            qid = q['id']
            items = []
            for cid, provenance in by_query[qid].items():
                judgment = judgments.get((qid, cid))
                items.append({**chunks[cid], 'contributors': provenance,
                              'existing_grade': judgment['grade'] if judgment else None,
                              'existing_basis': judgment.get('basis') if judgment else None,
                              'positive_user_confirmed': (qid, cid) in confirmed,
                              'negative_individually_user_confirmed': False})
            known_positive = {cid for cid, grade in d['judgments'][qid].items() if grade > 0}
            coverage.append({'language': language, 'query_id': qid, 'pool_size': len(items),
                             'known_positive_total': len(known_positive),
                             'known_positive_in_pool': len(known_positive & set(by_query[qid])),
                             'existing_zero_content_review': sum(i['existing_grade'] == 0 and i['existing_basis'] == 'content_review' for i in items),
                             'existing_zero_scope_exclusion': sum(i['existing_grade'] == 0 and i['existing_basis'] == 'scope_exclusion' for i in items),
                             'formally_missing_labels': sum(i['existing_grade'] is None for i in items),
                             'negative_human_review_pending': sum(i['existing_grade'] == 0 for i in items)})
            pools.append({'language': language, 'query_id': qid, 'query': d['text'][qid], 'sources': items})
            shuffled = sorted(items, key=lambda i: hashlib.sha256(('pool-review-v1/' + qid + '/' + i['id']).encode()).hexdigest())
            blind.append({'language': language, 'query_id': qid, 'query': d['text'][qid],
                          'sources': [{k: i[k] for k in ['id', 'api', 'version', 'title', 'content', 'source_url']} for i in shuffled]})
    base.write_json(OUT / 'pool-audit.json', pools)
    base.write_json(OUT / 'pool-blind-review.json', blind)
    base.write_csv(OUT / 'pool-coverage.csv', coverage)
    base.write_csv(OUT / 'map-aggregation.csv', aggregate)
    summary = {language: {
        'query_chunk_pairs': sum(r['pool_size'] for r in coverage if r['language'] == language),
        'known_positive_in_pool': sum(r['known_positive_in_pool'] for r in coverage if r['language'] == language),
        'known_positive_total': sum(r['known_positive_total'] for r in coverage if r['language'] == language),
        'formally_missing_labels': sum(r['formally_missing_labels'] for r in coverage if r['language'] == language),
        'negative_human_review_pending': sum(r['negative_human_review_pending'] for r in coverage if r['language'] == language),
    } for language in conditions}
    summary['provenance'] = 'Reconstruction after original annotation, not evidence of a prospectively pooled original experiment.'
    summary['source_sha256'] = base.sha(Path(__file__))
    base.write_json(OUT / 'pool-summary.json', summary)
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    run()
