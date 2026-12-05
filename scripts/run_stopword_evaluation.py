"""Paired English retrieval experiment; never translates, generates, or changes the corpus."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil

from .camara.bm25_query import STOPWORDS, STOPWORDS_PATH, prepare_bm25_query
from .camara.common import ROOT, Supabase, load_env, write_json
from .camara.retrieval import retrieve_all
from .recompute_evaluation import METHODS, METRICS, recompute
from .run_translated_evaluation import check_corpus, latency, sha256, summarize

CONDITIONS = {'without_stopword_filter': False, 'with_stopword_filter': True}


def write_csv(path, rows):
    if not rows:
        return
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load_inputs(source, corpus):
    """Validate frozen inputs before any paid requests or output creation."""
    frozen = json.loads((source / 'frozen-inputs.json').read_text())
    queries = json.loads((source / 'queries.json').read_text())
    translations = json.loads((source / 'translations.json').read_text())
    with gzip.open(source / 'qrels.json.gz', 'rb') as stream:
        raw_labels = stream.read()
    labels = json.loads(raw_labels)
    for filename, expected in (('queries.json', frozen['queries_sha256']),
                               ('translations.json', frozen['translations_sha256'])):
        if sha256(source / filename) != expected:
            raise ValueError(f'Frozen {filename} changed')
    if hashlib.sha256(raw_labels).hexdigest() != frozen['qrels_sha256'] or sha256(corpus) != frozen['corpus_sha256']:
        raise ValueError('Frozen qrels or corpus changed')
    if not (frozen['snapshot'] == translations['snapshot'] == labels['snapshot'] == queries['policy']['snapshot']):
        raise ValueError('Snapshot mismatch')
    ids = [q['id'] for q in queries['queries']]
    translated = translations['translations']
    if len(ids) != len(set(ids)) or len(translated) != len(ids) or {t['query_id'] for t in translated} != set(ids):
        raise ValueError('Translations must cover each query exactly once')
    original = {q['id']: q['query'] for q in queries['queries']}
    if any(t['query'] != original[t['query_id']] or not t['retrieval_query'].strip() for t in translated):
        raise ValueError('Translations do not match the original queries')
    grades = {}
    for label in labels['judgments']:
        grades.setdefault(label['query_id'], {})[label['chunk_id']] = label['grade']
    return frozen, queries['queries'], {t['query_id']: t['retrieval_query'] for t in translated}, grades


def export_condition(directory, snapshot, condition, queries, english, grades, records):
    rankings = []
    for query in queries:
        for method in METHODS:
            record = records[query['id']][method]
            if record.get('excluded'):
                raise ValueError(f"Failed {condition}/{query['id']}/{method}; raw error preserved")
            rankings.append({
                'query_id': query['id'], 'method': method, 'retrieval_query': english[query['id']],
                'bm25_preprocessing': record['bm25_preprocessing'],
                'rerank_applied': record['rerank_applied'], 'timings': record['timings'], 'usage': record['usage'],
                'ranking': [{'rank': i, 'chunk_id': row['id'], 'grade': grades[query['id']][row['id']],
                             **{k: row[k] for k in ('api', 'version', 'title', 'source_url', 'score')}}
                            for i, row in enumerate(record['sources'], 1)]})
    write_json(directory / 'rankings.json', {'snapshot': snapshot, 'condition': condition, 'rankings': rankings})
    report = recompute(directory)
    by_query = {q['id']: q for q in queries}
    times = {(r['query_id'], r['method']): latency(r['method'], r['timings']) for r in rankings}
    for group in ('per_query', 'no_answer'):
        for row in report[group]:
            row.update(category=by_query[row['query_id']]['category'],
                       latency_ms=times[row['query_id'], row['method']])
    report['summary'] = summarize(report['per_query'])
    report['condition'] = condition
    # recompute's api_calls=0 describes metric calculation, not this retrieval experiment.
    report.pop('api_calls')
    write_json(directory / 'results.json', report)
    for name, rows in (('comparativa.csv', report['summary']), ('por-consulta.csv', report['per_query']),
                       ('sin-respuesta.csv', report['no_answer'])):
        write_csv(directory / name, rows)
    return report


def compare_reports(reports):
    baseline = {r['method']: r for r in reports['without_stopword_filter']['summary']}
    comparison = [{ 'condition': condition, **row,
                    **{f'delta_{key}': row[key] - baseline[row['method']][key]
                       for key in (*METRICS, 'latency_ms')}}
                  for condition, report in reports.items() for row in report['summary']]
    base_rows = {(r['query_id'], r['method']): r for r in reports['without_stopword_filter']['per_query']}
    changes = [{**row, **{f'delta_{key}': row[key] - base_rows[row['query_id'], row['method']][key]
                         for key in (*METRICS, 'latency_ms')}}
               for row in reports['with_stopword_filter']['per_query']]
    return comparison, changes


def load_retry_records(directory, config, queries):
    previous = json.loads((directory / 'execution-config.json').read_text())
    for key in ('snapshot', 'frozen_inputs', 'stopwords_sha256', 'conditions', 'embedding_model',
                'embedding_dimensions', 'rerank_model', 'bm25_k1', 'bm25_b', 'rrf_constant',
                'candidates_per_index', 'rerank_candidates', 'top_k', 'concurrent_queries'):
        if previous[key] != config[key]:
            raise ValueError(f'Retry configuration mismatch: {key}')
    for path, digest in previous['source_sha256'].items():
        if path != 'scripts/run_stopword_evaluation.py' and config['source_sha256'][path] != digest:
            raise ValueError(f'Retry retrieval/metric code changed: {path}')
    records = json.loads((directory / 'raw-records.json').read_text())
    expected = {q['id'] for q in queries}
    if set(records) != set(CONDITIONS) or any(set(runs) - expected for runs in records.values()):
        raise ValueError('Invalid retry query/condition coverage')
    pending = [q['id'] for q in queries if any(q['id'] not in records[c] or
               set(records[c][q['id']]) != set(METHODS) or
               any(r.get('excluded') for r in records[c][q['id']].values()) for c in CONDITIONS)]
    return records, pending


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=ROOT / 'evaluation/selected-2026-11-29-en')
    parser.add_argument('--corpus', type=Path, default=ROOT / 'artifacts/evaluation/selected-2026-11-29/corpus.json')
    parser.add_argument('--output', type=Path, default=ROOT / 'evaluation/selected-2026-11-29-stopwords')
    parser.add_argument('--retry-from', type=Path, help='Reuse successful query pairs from an earlier attempt; always write to a new output directory')
    args = parser.parse_args()
    frozen, queries, english, grades = load_inputs(args.source, args.corpus)
    load_env()
    db = Supabase()
    check_corpus(db, frozen['snapshot'], args.corpus)
    # A fresh directory is required: old results and partial failed runs are never overwritten.
    args.output.mkdir(parents=True, exist_ok=False)
    config = {
        'started_at': datetime.now(timezone.utc).isoformat(), 'snapshot': frozen['snapshot'],
        'frozen_inputs': frozen, 'stopwords': STOPWORDS, 'stopwords_sha256': sha256(STOPWORDS_PATH),
        'source': str(args.source), 'conditions': CONDITIONS, 'concurrent_queries': 2,
        'embedding_model': os.getenv('EMBEDDING_MODEL', 'text-embedding-3-small'), 'embedding_dimensions': 768,
        'rerank_model': os.getenv('RERANK_MODEL') or os.getenv('OPENCODE_MODEL', 'gpt-6-luna'),
        'bm25_k1': 1.5, 'bm25_b': 0.75, 'rrf_constant': 60,
        'candidates_per_index': 50, 'rerank_candidates': 30, 'top_k': 10,
        'translation_calls': 0, 'generation_calls': 0, 'judge_calls': 0,
        'order': 'Query pairs; condition order alternates by query. Two query pairs in flight.',
        'source_sha256': {p: sha256(ROOT / p) for p in (
            'scripts/camara/retrieval.py', 'scripts/camara/bm25_query.py',
            'scripts/run_stopword_evaluation.py', 'scripts/camara/evaluation.py',
            'scripts/recompute_evaluation.py')},
        'limitations': [
            'Muestra exploratoria: mismos juicios y consultas usados durante el desarrollo, sin test reservado.',
            'Los juicios positivos confirmados no implican revisión exhaustiva de los negativos.',
            'Una ejecución por condición; el reranker LLM puede variar aun con candidatos idénticos.',
            'Tiempos del pipeline Python secuencial; excluyen resolución del snapshot, traducción y generación.',
            'Los costos disponibles corresponden solo al reranker; embeddings y base de datos no están cuantificados.'],
    }
    records = {condition: {} for condition in CONDITIONS}
    pending = [q['id'] for q in queries]
    if args.retry_from:
        records, pending = load_retry_records(args.retry_from, config, queries)
        config.update(retry_from=str(args.retry_from), retried_query_ids=pending,
                      reused_query_pairs=len(queries) - len(pending))
        for name in ('execution-config.json', 'raw-records.json'):
            shutil.copy2(args.retry_from / name, args.output / ('initial-' + name))
        config['limitations'].append('Los pares fallidos se repiten completos; el intento inicial queda archivado por separado.')
    write_json(args.output / 'execution-config.json', config)
    shutil.copy2(args.source / 'translations.json', args.output / 'translations.json')
    write_json(args.output / 'query-preprocessing.json', [
        {'query_id': q['id'], 'query': q['query'], 'retrieval_query': english[q['id']],
         **{condition: prepare_bm25_query(english[q['id']], enabled) for condition, enabled in CONDITIONS.items()}}
        for q in queries])
    for condition in CONDITIONS:
        directory = args.output / condition
        directory.mkdir()
        for name in ('queries.json', 'qrels.json.gz', 'user-review.json'):
            shutil.copy2(args.source / name, directory / name)

    def run_pair(index, query):
        order = list(CONDITIONS)
        if index % 2:
            order.reverse()
        pair = {}
        for condition in order:
            pair[condition] = retrieve_all(db, english[query['id']], frozen['snapshot'],
                                           remove_stopwords=CONDITIONS[condition])
        return query['id'], pair

    with ThreadPoolExecutor(2) as pool:
        futures = [pool.submit(run_pair, i, query) for i, query in enumerate(queries) if query['id'] in pending]
        for future in as_completed(futures):
            qid, pair = future.result()
            for condition, record in pair.items():
                records[condition][qid] = record
            write_json(args.output / 'raw-records.json', records)
            print(f'{qid}: ambas condiciones guardadas', flush=True)

    check_corpus(db, frozen['snapshot'], args.corpus)
    reports = {condition: export_condition(args.output / condition, frozen['snapshot'], condition,
                                          queries, english, grades, records[condition])
               for condition in CONDITIONS}
    comparison, changes = compare_reports(reports)
    write_csv(args.output / 'comparativa.csv', comparison)
    write_csv(args.output / 'cambios-por-consulta.csv', changes)
    write_json(args.output / 'comparison.json', {'summary': comparison, 'per_query_changes': changes})
    write_json(args.output / 'costs.json', {
        'rerank_usd': sum(r['rerank']['usage'].get('cost_usd') or 0 for runs in records.values() for r in runs.values()),
        'embeddings_usd': None, 'database_usd': None, 'translation_calls': 0, 'generation_calls': 0, 'judge_calls': 0})
    config.update(finished_at=datetime.now(timezone.utc).isoformat(), corpus_unchanged_after_execution=True,
                  successful_strategy_runs=len(queries) * len(METHODS) * len(CONDITIONS))
    write_json(args.output / 'execution-config.json', config)
    print('Condición / método                 Precision@5 Recall@5 HitRate@5 MRR@10 MAP@10 nDCG@10 tiempo (s)')
    for row in comparison:
        print(f"{row['condition']}/{row['method']:8} " + ' '.join(f'{row[k]:.4f}' for k in METRICS)
              + f" {row['latency_ms']/1000:.3f}")
    print(f'Resultados: {args.output}')


if __name__ == '__main__':
    main()
