"""Check the full live RPC body, since narrow ANN probes can have different plans."""
import json
import os
from pathlib import Path
import re
import sys

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT))
import ann
from scripts.camara.common import load_env
import psycopg


def run():
    load_env()
    corpus, conditions = ann.base.inputs()
    cache = ann.base.dense_candidates(corpus, conditions, False)
    snapshot = conditions['en']['frozen']['snapshot']
    cases = []
    for q in conditions['en']['queries']:
        scopes = [('snapshot', None, None)]
        api = q.get('target_api')
        if api in {r['api'] for r in corpus}:
            scopes.append(('api', api, None))
            scopes.extend(('api_version', api, v) for v in q.get('target_versions', [])
                          if any(r['api'] == api and r['version'] == v for r in corpus))
        for scope, api, version in scopes:
            cases.append({'query_id': q['id'], 'scope': scope, 'api': api, 'version': version,
                          'parameters': {'p_snapshot': snapshot, 'p_api': api, 'p_version': version,
                                         'p_count': 50, 'p_embedding': json.dumps(cache['results']['en/' + q['id']]['query_embedding'])}})
    with psycopg.connect(os.environ['DATABASE_URL'], connect_timeout=15,
                         options='-c default_transaction_read_only=on -c statement_timeout=30000') as db:
        db.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        db.execute('SET LOCAL search_path=public,extensions')
        source = db.execute("select p.prosrc from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname='public' and p.proname='ck_search_dense'").fetchone()[0]
        casts = {'p_snapshot': 'uuid', 'p_embedding': 'extensions.vector', 'p_api': 'text', 'p_version': 'text', 'p_count': 'integer'}
        body = re.sub(r'\b(p_snapshot|p_embedding|p_api|p_version|p_count)\b',
                      lambda m: '%(' + m[0] + ')s::' + casts[m[0]], source)
        queued = []
        with db.pipeline():
            for case in cases:
                explain = db.execute('explain (analyze,buffers,format json) ' + body, case['parameters'])
                ids = db.execute('select id::text from public.ck_search_dense(%(p_snapshot)s::uuid,%(p_embedding)s::extensions.vector,%(p_api)s::text,%(p_version)s::text,50)', case['parameters'])
                queued.append((case, explain, ids))
        records = []
        for case, explain, ids in queued:
            plan = explain.fetchone()[0][0]
            records.append({k: v for k, v in case.items() if k != 'parameters'} |
                           {'indexes': ann.indexes(plan['Plan']), 'plan': plan,
                            'rpc_ranking': [r[0] for r in ids.fetchall()]})
    ann.base.write_json(OUT / 'live-function-plans.json', records)
    print('Full live RPC checked:', len(records), 'cases; HNSW plans:',
          sum('ck_chunks_embedding' in r['indexes'] for r in records))


if __name__ == '__main__':
    run()
