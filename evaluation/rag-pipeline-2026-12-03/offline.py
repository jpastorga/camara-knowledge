"""Audit archived pipeline results without external calls or production changes."""
from collections import defaultdict
from functools import lru_cache
import importlib.util
import json
from pathlib import Path
import re
import statistics
import yaml

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
spec = importlib.util.spec_from_file_location('parameter_study', OUT.parent / 'parameter-sweep-2026-12-03/run.py')
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)


@lru_cache(maxsize=None)
def metadata(content):
    return yaml.safe_load(content)


def normalized(text):
    return re.sub('[^a-z0-9]', '', text.lower())


def query_scope(query, corpus):
    apis = sorted({r['api'] for r in corpus if normalized(r['api']) in normalized(query)})
    versions = set(re.findall(r'(?<!\d)\d+\.\d+\.\d+(?!\d)', query))
    return (apis[0] if len(apis) == 1 else None), versions


def evidence_key(row):
    m = metadata(row['content'])
    return (row['api'], m.get('method'), m.get('path'), m.get('kind'), m.get('section_path'), m.get('text_part'))


def select_versions(rows, query, corpus):
    api, versions = query_scope(query, corpus)
    selected = [r for r in rows if (api is None or r['api'] == api) and
                (not versions or r['version'] in versions)]
    if versions:
        return selected
    latest = {}
    for row in selected:
        key = evidence_key(row)
        version = tuple(int(p) for p in row['version'].split('.'))
        latest[key] = max(latest.get(key, version), version)
    return [r for r in selected if tuple(int(p) for p in r['version'].split('.')) == latest[evidence_key(r)]]


def redundancy(rows):
    operations = defaultdict(set)
    for row in rows:
        m = metadata(row['content'])
        if m.get('method') and m.get('path'):
            operations[row['api'], m['method'], m['path']].add(row['version'])
    return {'sources': len(rows), 'operation_version_excess': sum(max(0, len(v)-1) for v in operations.values()),
            'max_versions_same_operation': max((len(v) for v in operations.values()), default=0),
            'operations_with_multiple_versions': sum(len(v)>1 for v in operations.values()),
            'context_chars': sum(len(r['content']) for r in rows)}


def percentile(values, p):
    values = sorted(values)
    position = (len(values)-1)*p
    low = int(position)
    return values[low] + (values[min(low+1, len(values)-1)]-values[low])*(position-low)


def run():
    corpus, conditions = base.inputs()
    chunks = {r['id']: r for r in corpus}
    detail, aggregate, latencies, costs, rewrite, selected_contexts = [], [], [], [], [], []
    for language, d in conditions.items():
        archived = json.loads((base.SOURCES[language] / 'rankings.json').read_text())['rankings']
        es_runs = json.loads((ROOT / 'artifacts/evaluation/selected-2026-11-29/runs.json').read_text())['results'] if language=='es' else None
        grouped = defaultdict(list)
        for r in archived:
            qid, method = r['query_id'], r['method']
            rows = [chunks[x['chunk_id']] for x in r['ranking'][:10]]
            selected = select_versions(rows, d['text'][qid], corpus)
            for condition, sources in [('original', rows), ('version_selection', selected)]:
                score = base.metrics([x['id'] for x in sources], d['judgments'][qid])
                score['mrr_at_10'] = score.pop('mrr')
                relevant = {cid for cid, grade in d['judgments'][qid].items() if grade>0}
                score['recall_at_10'] = len(relevant & {x['id'] for x in sources})/len(relevant) if relevant else None
                item = {'language': language, 'query_id': qid, 'method': method, 'condition': condition,
                        **redundancy(sources), **score}
                detail.append(item)
                grouped[method, condition].append(item)
            selected_contexts.append({'language':language,'query_id':qid,'method':method,
                                      'scope': {'api':query_scope(d['text'][qid],corpus)[0], 'versions':sorted(query_scope(d['text'][qid],corpus)[1])},
                                      'source_ids':[x['id'] for x in selected]})
            record = es_runs[qid]['methods'][method] if es_runs else r
            timing = record['timings']
            stages = {'bm25':['bm25_ms'], 'semantic':['embedding_ms','semantic_ms'],
                      'hybrid':['bm25_ms','embedding_ms','semantic_ms','fusion_ms'],
                      'rerank':['bm25_ms','embedding_ms','semantic_ms','fusion_ms','rerank_ms']}[method]
            latency = sum(timing.get(k,0) for k in stages)
            usage = record.get('usage',{})
            billed = usage.get('cost_usd',usage.get('cost')) if method=='rerank' else 0
            costs.append({'language':language,'query_id':qid,'method':method,'retrieval_ms':latency,
                          'rerank_ms':timing.get('rerank_ms') if method=='rerank' else None,
                          'known_llm_rerank_cost_usd':billed,'total_cost_usd':None,
                          'rerank_input_tokens':usage.get('input_tokens') if method=='rerank' else None,
                          'rerank_output_tokens':usage.get('output_tokens') if method=='rerank' else None,
                          'context_chars':sum(len(x['content']) for x in rows)})
        for (method, condition), rows in grouped.items():
            valid = [r for r in rows if r['ndcg_at_10'] is not None]
            aggregate.append({'language':language,'method':method,'condition':condition,'queries':len(rows),
                              **{k:statistics.mean(r[k] for r in rows) for k in ['sources','operation_version_excess','max_versions_same_operation','context_chars']},
                              'queries_with_multiple_versions':sum(r['operations_with_multiple_versions']>0 for r in rows),
                              **{k:statistics.mean(r[k] for r in valid) for k in [*base.METRICS,'recall_at_10']}})
        for method in ['bm25','semantic','hybrid','rerank']:
            rows=[r for r in costs if r['language']==language and r['method']==method]
            values=[r['retrieval_ms'] for r in rows]
            latencies.append({'language':language,'method':method,'queries':len(values),'p50_ms':statistics.median(values),
                              'p95_ms':percentile(values,.95),'mean_known_rerank_cost_usd':statistics.mean(r['known_llm_rerank_cost_usd'] for r in rows),
                              'total_cost_usd':None,
                              'mean_rerank_input_tokens':statistics.mean(r['rerank_input_tokens'] for r in rows) if method=='rerank' else None,
                              'p95_rerank_input_tokens':percentile([r['rerank_input_tokens'] for r in rows],.95) if method=='rerank' else None})
    for method in ['bm25','semantic','hybrid','rerank']:
        es=next(r for r in aggregate if r['language']=='es' and r['method']==method and r['condition']=='original')
        en=next(r for r in aggregate if r['language']=='en' and r['method']==method and r['condition']=='original')
        rewrite.append({'method':method,**{f'{lang}_{k}':r[k] for lang,r in [('es',es),('en',en)] for k in [*base.METRICS,'recall_at_10']},
                        'delta_ndcg_at_10':en['ndcg_at_10']-es['ndcg_at_10']})
    base.write_csv(OUT/'version-redundancy-per-query.csv',detail)
    base.write_csv(OUT/'version-redundancy-summary.csv',aggregate)
    base.write_json(OUT/'selected-contexts.json',selected_contexts)
    base.write_csv(OUT/'latency-cost-per-query.csv',costs)
    base.write_csv(OUT/'latency-cost-summary.csv',latencies)
    base.write_csv(OUT/'rewrite-ablation.csv',rewrite)
    print('English version selection:',json.dumps([r for r in aggregate if r['language']=='en'],indent=2))
    print('English costs:',json.dumps([r for r in latencies if r['language']=='en'],indent=2))


if __name__=='__main__':
    run()
