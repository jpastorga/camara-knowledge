"""Recompute retrieval metrics from archived rankings; no credentials or API calls."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path

from .camara.evaluation import metrics

METHODS = ('bm25', 'semantic', 'hybrid', 'rerank')
METRICS = ('precision_at_5', 'recall_at_5', 'hit_rate_at_5', 'mrr_at_10', 'map_at_10', 'ndcg_at_10')


def recompute(directory: Path):
    queries = json.loads((directory / 'queries.json').read_text())
    rankings = json.loads((directory / 'rankings.json').read_text())
    with gzip.open(directory / 'qrels.json.gz', 'rt') as stream:
        labels = json.load(stream)
    if not (queries['policy']['snapshot'] == rankings['snapshot'] == labels['snapshot']):
        raise ValueError('Snapshot mismatch')
    qrels = {}
    for judgment in labels['judgments']:
        values = qrels.setdefault(judgment['query_id'], {})
        chunk_id, grade = judgment['chunk_id'], judgment['grade']
        if chunk_id in values or type(grade) is not int or grade not in (0, 1, 2):
            raise ValueError('Duplicate or invalid relevance judgment')
        values[chunk_id] = grade
    runs = {}
    for run in rankings['rankings']:
        key = (run['query_id'], run['method'])
        if key in runs or run['method'] not in METHODS:
            raise ValueError('Duplicate or unknown strategy run')
        runs[key] = run
    rows, no_answer = [], []
    ids = [q['id'] for q in queries['queries']]
    if len(ids) != len(set(ids)) or set(runs) != {(qid, m) for qid in ids for m in METHODS}:
        raise ValueError('Each query must have exactly the four strategy runs')
    for query in queries['queries']:
        grades = qrels[query['id']]
        if bool(any(g > 0 for g in grades.values())) != query['answerable']:
            raise ValueError('Answerability disagrees with relevance judgments')
        for method in METHODS:
            ranking = runs[(query['id'], method)]['ranking']
            chunk_ids = [r['chunk_id'] for r in ranking]
            if len(chunk_ids) > 10 or len(chunk_ids) != len(set(chunk_ids)):
                raise ValueError('Ranking must contain at most ten unique passages')
            if [r['rank'] for r in ranking] != list(range(1, len(ranking) + 1)):
                raise ValueError('Ranking positions must be consecutive')
            if any(cid not in grades for cid in chunk_ids):
                raise ValueError('Ranking contains unjudged passages')
            score = metrics(chunk_ids, grades)
            row = {'query_id': query['id'], 'method': method,
                   'precision_at_5': score['precision_at_5'], 'hit_rate_at_5': score['hit_rate_at_5'],
                   'map_at_10': score['map_at_10'],
                   'recall_at_5': score['recall_at_5'],
                   'mrr_at_10': score['mrr'], 'ndcg_at_10': score['ndcg_at_10']}
            (rows if query['answerable'] else no_answer).append(row)
    summary = []
    for method in METHODS:
        selected = [r for r in rows if r['method'] == method]
        summary.append({'method': method, 'evaluated_queries': len(selected),
                        **{key: sum(r[key] for r in selected) / len(selected)
                           if selected else None for key in METRICS}})
    review_path = directory / 'user-review.json'
    return {'snapshot': labels['snapshot'], 'annotation_policy': labels['policy'],
            'metric_policy': {
                'binary_relevance': 'grade > 0', 'precision_at_5_denominator': 5,
                'hit_rate_at_5': 'at least one relevant chunk in top 5',
                'map_at_10': 'per-query AP@10: sum P@i at relevant ranks through 10 / all known relevant chunks; aggregate is macro MAP@10',
                'no_answer': 'all six metrics N/A; excluded from macro means',
            },
            'user_review': json.loads(review_path.read_text()) if review_path.exists() else None,
            'summary': summary, 'per_query': rows, 'no_answer': no_answer,
            'api_calls': 0}


def export_recomputed(directory, output):
    directory, output = Path(directory), Path(output)
    if directory.resolve() == output.resolve():
        raise ValueError('Recomputed metrics must use a separate output directory')
    report = recompute(directory)
    report['provenance'] = {'source_directory': str(directory), 'sha256': {
        name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
        for name in ('rankings.json', 'queries.json', 'qrels.json.gz')}}
    results_path = directory / 'results.json'
    if results_path.exists():
        archived = json.loads(results_path.read_text())
        previous = {(r['query_id'], r['method']): r for r in archived['per_query']}
        for row in report['per_query']:
            row['latency_ms'] = previous[row['query_id'], row['method']].get('latency_ms')
        for row in report['summary']:
            times = [r['latency_ms'] for r in report['per_query'] if r['method'] == row['method']]
            row['latency_ms'] = sum(times) / len(times) if times and all(t is not None for t in times) else None
        report['provenance']['sha256']['results.json'] = hashlib.sha256(results_path.read_bytes()).hexdigest()
    output.mkdir(parents=True, exist_ok=True)
    (output / 'metrics.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    for filename, rows in [('comparativa.csv', report['summary']),
                           ('por-consulta.csv', report['per_query']),
                           ('sin-respuesta.csv', report['no_answer'])]:
        if rows:
            with (output / filename).open('w', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=Path('evaluation/selected-2026-11-29'))
    parser.add_argument('--output', type=Path, default=Path('artifacts/evaluation/recomputed'))
    args = parser.parse_args()
    report = export_recomputed(args.directory, args.output)
    print('Método       Consultas  Precision@5 Recall@5 HitRate@5 MRR@10 MAP@10 nDCG@10')
    for row in report['summary']:
        print(f"{row['method']:12} {row['evaluated_queries']:9}  "
              + '   '.join(f'{row[k]:.6f}' if row[k] is not None else 'N/A' for k in METRICS))
    print(f'Resultados: {args.output}. Llamadas a APIs: 0.')


if __name__ == '__main__':
    main()
