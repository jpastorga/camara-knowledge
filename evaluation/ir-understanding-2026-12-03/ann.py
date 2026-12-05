"""Measure live pgvector plans and recall in a read-only transaction."""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import psycopg
from scripts.camara.common import load_env
spec = importlib.util.spec_from_file_location('parameters', OUT.parent / 'parameter-sweep-2026-12-03/run.py')
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)


def indexes(plan):
    found = [plan['Index Name']] if 'Index Name' in plan else []
    return found + [name for child in plan.get('Plans', []) for name in indexes(child)]


def collect():
    load_env()
    corpus, conditions = base.inputs()
    frozen = base.dense_candidates(corpus, conditions, False)
    snapshot = conditions['en']['frozen']['snapshot']
    configurations = [('actual_default', None, False), ('hnsw_40', 40, False),
                      ('hnsw_100', 100, False), ('hnsw_200', 200, False),
                      ('hnsw_100_iterative', 100, True)]
    records = []
    with psycopg.connect(os.environ['DATABASE_URL'], connect_timeout=15,
                         options='-c default_transaction_read_only=on -c statement_timeout=30000') as db:
        db.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        # Load the extension so its custom settings are registered in this connection.
        db.execute("select '[1,0]'::extensions.vector <=> '[1,0]'::extensions.vector")
        version = db.execute("select extversion from pg_extension where extname='vector'").fetchone()[0]
        assert tuple(int(n) for n in version.split('.')[:2]) >= (0, 8)
        defaults = db.execute("select current_setting('hnsw.ef_search'),current_setting('hnsw.iterative_scan')").fetchone()
        table_indexes = db.execute("select indexname,indexdef from pg_indexes where schemaname='public' and tablename='ck_chunks'").fetchall()
        function = db.execute("select pg_get_functiondef(p.oid) from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname='public' and p.proname='ck_search_dense'").fetchone()[0]
        live = db.execute('select id::text,api,version,title,content,source_url from public.ck_chunks where snapshot_id=%s order by id', (snapshot,)).fetchall()
        keys = ('id', 'api', 'version', 'title', 'content', 'source_url')
        assert [dict(zip(keys, r)) for r in live] == sorted(corpus, key=lambda r: r['id'])
        counts = db.execute('select snapshot_id::text,count(*) from public.ck_chunks group by snapshot_id').fetchall()

        def search(vector, api, version_filter, mode, ef=None, iterative=False):
            exact = mode == 'exact'
            forced = mode.startswith('hnsw')
            settings = {
                'enable_indexscan': 'off' if exact else 'on',
                'enable_bitmapscan': 'off' if forced else 'on',
                'enable_seqscan': 'off' if forced else 'on',
                'enable_sort': 'off' if forced else 'on',
                'hnsw.ef_search': str(ef or defaults[0]),
                'hnsw.iterative_scan': 'strict_order' if iterative else defaults[1],
            }
            db.execute('select ' + ','.join(['set_config(%s,%s,true)'] * len(settings)),
                       tuple(v for pair in settings.items() for v in pair)).fetchone()
            clauses = ['c.snapshot_id=%s']
            params = [vector, snapshot]
            if api is not None:
                clauses.append('c.api=%s')
                params.append(api)
            if version_filter is not None:
                clauses.append('c.version=%s')
                params.append(version_filter)
            # Native ANN uses distance only; default/exact retain the RPC's deterministic id tie-break.
            query = ('select c.id::text,c.embedding <=> %s::extensions.vector as distance '
                     'from public.ck_chunks c where ' + ' and '.join(clauses) +
                     (' order by distance' if forced else ' order by distance,c.id') + ' limit 50')
            plan = db.execute('explain (analyze,buffers,format json) ' + query, params).fetchone()[0][0]
            rows = db.execute(query, params).fetchall()
            used = indexes(plan['Plan'])
            if forced:
                assert 'ck_chunks_embedding' in used, (mode, used)
            if exact:
                assert 'ck_chunks_embedding' not in used
            return {'ranking': [{'id': cid, 'distance': distance} for cid, distance in sorted(rows, key=lambda r: (r[1], r[0]))],
                    'execution_ms': plan['Execution Time'], 'plan': plan, 'indexes': used}

        for q in conditions['en']['queries']:
            qid = q['id']
            scopes = [('snapshot', None, None)]
            api = q.get('target_api')
            if api in {r['api'] for r in corpus}:
                scopes.append(('api', api, None))
                scopes += [('api_version', api, v) for v in q.get('target_versions', [])
                           if any(r['api'] == api and r['version'] == v for r in corpus)]
            vector = json.dumps(frozen['results']['en/' + qid]['query_embedding'])
            for scope, api, version_filter in scopes:
                exact = search(vector, api, version_filter, 'exact')
                n = min(50, sum((api is None or r['api'] == api) and
                                (version_filter is None or r['version'] == version_filter) for r in corpus))
                assert len(exact['ranking']) == n and n > 0
                records.append({'query_id': qid, 'scope': scope, 'api': api, 'version': version_filter,
                                'mode': 'exact', 'expected_count': n, **exact})
                for mode, ef, iterative in configurations:
                    result = search(vector, api, version_filter, mode, ef, iterative)
                    records.append({'query_id': qid, 'scope': scope, 'api': api, 'version': version_filter,
                                    'mode': mode, 'expected_count': n, **result})
            base.write_json(OUT / 'ann-raw.json', records)
            print('ANN frozen:', qid, flush=True)
        base.write_json(OUT / 'ann-environment.json', {
            'collected_at': datetime.now(timezone.utc).isoformat(), 'snapshot': snapshot,
            'vector_version': version, 'defaults': {'ef_search': defaults[0], 'iterative_scan': defaults[1]},
            'table_indexes': table_indexes, 'snapshot_counts': counts, 'dense_function_definition': function,
            'transaction': 'REPEATABLE READ READ ONLY', 'persistent_changes': False,
            'source_sha256': base.sha(Path(__file__)), 'corpus_sha256': base.sha(base.CORPUS),
            'dense_cache_sha256': base.sha(base.OUT / 'dense-top50.json'),
            'timing': 'One EXPLAIN ANALYZE per case, followed by a SELECT to obtain ids; server time, no network. Not a repeated load benchmark.'})


def summarize():
    records = json.loads((OUT / 'ann-raw.json').read_text())
    identity = lambda r: (r['query_id'], r['scope'], r['api'], r['version'])
    exact = {identity(r): r for r in records if r['mode'] == 'exact'}
    details = []
    for r in records:
        reference = exact[identity(r)]
        row = {k: r[k] for k in ['query_id', 'scope', 'api', 'version', 'mode', 'expected_count', 'execution_ms']}
        row.update(returned_count=len(r['ranking']), uses_hnsw='ck_chunks_embedding' in r['indexes'])
        for k in (10, 50):
            gold = reference['ranking'][:k]
            ids = {item['id'] for item in gold}
            got = r['ranking'][:k]
            row[f'ann_recall_at_{k}'] = len(ids & {item['id'] for item in got}) / len(ids)
            cutoff = gold[-1]['distance']
            row[f'tie_aware_recall_at_{k}'] = sum(item['distance'] <= cutoff + 1e-7 for item in got) / len(ids)
        details.append(row)
    groups = defaultdict(list)
    for row in details:
        groups[row['scope'], row['mode']].append(row)
    summary = []
    for (scope, mode), rows in groups.items():
        summary.append({'scope': scope, 'mode': mode, 'cases': len(rows),
                        'hnsw_plan_cases': sum(r['uses_hnsw'] for r in rows),
                        'short_results': sum(r['returned_count'] < r['expected_count'] for r in rows),
                        **{key: statistics.mean(r[key] for r in rows) for key in
                           ['ann_recall_at_10', 'ann_recall_at_50', 'tie_aware_recall_at_10', 'tie_aware_recall_at_50']},
                        'median_server_ms': statistics.median(r['execution_ms'] for r in rows)})
    base.write_csv(OUT / 'ann-per-query.csv', details)
    base.write_csv(OUT / 'ann-summary.csv', summary)
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collect', action='store_true')
    args = parser.parse_args()
    if args.collect:
        collect()
    summarize()
