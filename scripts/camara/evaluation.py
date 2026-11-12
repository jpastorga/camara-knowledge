from __future__ import annotations
import csv
from datetime import datetime, timezone
import json
import math
import os
import subprocess
from pathlib import Path
from .common import write_json
from .retrieval import retrieve_all

def metrics(ranking,qrels):
    relevant={k:v for k,v in qrels.items() if v>0}
    if not relevant: return {'recall_at_5':None,'mrr':None,'ndcg_at_10':None}
    unique=list(dict.fromkeys(ranking))
    recall=sum(x in relevant for x in unique[:5])/len(relevant)
    reciprocal=next((1/i for i,x in enumerate(unique,1) if x in relevant),0)
    dcg=sum((2**qrels.get(x,0)-1)/math.log2(i+1) for i,x in enumerate(unique[:10],1))
    ideal=sum((2**v-1)/math.log2(i+1) for i,v in enumerate(sorted(relevant.values(),reverse=True)[:10],1))
    return {'recall_at_5':recall,'mrr':reciprocal,'ndcg_at_10':dcg/ideal}

def validate_judgments(rows):
    seen=set()
    for row in rows:
        if not row.get('annotator') or not row.get('reviewed_at'): raise ValueError('Every relevance judgment must identify human annotator and review date')
        if row.get('grade') not in (0,1,2): raise ValueError('Relevance grade must be 0, 1, or 2')
        key=(row.get('query_id'),row.get('chunk_id'))
        if not all(key) or key in seen: raise ValueError('Missing or duplicate relevance judgment')
        seen.add(key)

def query_rows(path):
    data=json.loads(Path(path).read_text())
    rows=data['queries'] if isinstance(data,dict) else data
    if len({x['id'] for x in rows})!=len(rows): raise ValueError('Duplicate query identifiers')
    return rows

def pool(db,queries,snapshot,output,split='adjust'):
    output=Path(output);rankings=[];candidates=[]
    commit=subprocess.run(['git','rev-parse','HEAD'],capture_output=True,text=True).stdout.strip()
    config={'code_commit':commit,'embedding_model':os.getenv('EMBEDDING_MODEL','gemini-embedding-001'),'embedding_dimensions':768,'rerank_model':os.getenv('RERANK_MODEL','rerank-v5.0-pro'),'bm25_k1':1.5,'bm25_b':0.75,'rrf_constant':60,'candidates_per_index':50,'rerank_candidates':30,'top_k':10,'query_translation':False}
    for q in query_rows(queries):
        if q['split']!=split: continue
        print('Pooling',q['id'],flush=True)
        records=retrieve_all(db,q['query'],snapshot,q.get('api'),q.get('version'))
        unique={}
        for method,record in records.items():
            rankings.append({'query_id':q['id'],'method':method,**record})
            for row in record['sources']: unique[row['id']]=row
        candidates.append({'query_id':q['id'],'query':q['query'],'answerable':q.get('answerable'),'sources':list(unique.values())})
        write_json(output,{'snapshot':snapshot,'split':split,'config':config,'rankings':rankings,'pool':candidates})
    return candidates

def annotate(pool_path,qrels_path,annotator):
    data=json.loads(Path(pool_path).read_text());path=Path(qrels_path)
    result=json.loads(path.read_text()) if path.exists() else {'snapshot':data['snapshot'],'judgments':[],'no_answer_review':[]}
    if result['snapshot']!=data['snapshot']: raise ValueError('Annotation snapshot mismatch')
    done={(r['query_id'],r['chunk_id']) for r in result['judgments']}
    for q in data['pool']:
        print('\n'+q['query_id']+': '+q['query'])
        for source in q['sources']:
            if (q['query_id'],source['id']) in done: continue
            print('\n'+source['title']+'\n'+source['source_url']+'\n'+source['content'])
            while True:
                answer=input('Relevance 0=irrelevant 1=partial 2=direct, s=skip, q=quit: ').strip()
                if answer in {'0','1','2','s','q'}: break
            if answer=='q': write_json(path,result);return
            if answer=='s': continue
            result['judgments'].append({'query_id':q['query_id'],'chunk_id':source['id'],'grade':int(answer),'annotator':annotator,'reviewed_at':datetime.now(timezone.utc).isoformat()})
            write_json(path,result)
        if q.get('answerable') is False and not any(r['query_id']==q['query_id'] for r in result['no_answer_review']):
            answer=input('Confirmed no answer in this corpus snapshot? y/n: ').strip().lower()
            result['no_answer_review'].append({'query_id':q['query_id'],'confirmed':answer=='y','annotator':annotator,'reviewed_at':datetime.now(timezone.utc).isoformat()})
            write_json(path,result)

def evaluate(pool_path,qrels_path,queries_path,output,*,split='test'):
    data=json.loads(Path(pool_path).read_text());labels=json.loads(Path(qrels_path).read_text());queries={q['id']:q for q in query_rows(queries_path)}
    if data['snapshot']!=labels['snapshot']: raise ValueError('Snapshot mismatch')
    if data['split']!=split: raise ValueError('Pool split does not match evaluation split')
    judgments=labels['judgments'];validate_judgments(judgments)
    qrels={}
    for r in judgments: qrels.setdefault(r['query_id'],{})[r['chunk_id']]=r['grade']
    all_rows=[];no_answer=[];unjudged=[];excluded=[]
    for record in data['rankings']:
        query=queries[record['query_id']]
        if query['split']!=split: continue
        if record.get('excluded') or (record['method']=='rerank' and not record['rerank_applied']): excluded.append({'query_id':query['id'],'method':record['method'],'reason':record.get('error','no reranking candidates')});continue
        ids=[x['id'] for x in record['sources']]
        if query.get('answerable') is False:
            confirmed=any(r['query_id']==query['id'] and r.get('confirmed') for r in labels.get('no_answer_review',[]))
            no_answer.append({'query_id':query['id'],'method':record['method'],'confirmed':confirmed,'retrieved_count':len(ids)});continue
        relevance=qrels.get(query['id'],{})
        missing=[x for x in ids if x not in relevance]
        if missing or not any(v>0 for v in relevance.values()):
            unjudged.append({'query_id':query['id'],'method':record['method'],'missing':missing,'reason':'Incomplete judgments or no relevant passage identified'});continue
        timing=record['timings'];method=record['method']
        latency=timing.get('bm25_ms',0) if method=='bm25' else timing.get('embedding_ms',0)+timing.get('semantic_ms',0)
        if method in ('hybrid','rerank'): latency+=timing.get('bm25_ms',0)+timing.get('fusion_ms',0)
        if method=='rerank': latency+=timing.get('rerank_ms',0)
        all_rows.append({'query_id':query['id'],'method':method,**metrics(ids,relevance),'latency_ms':latency,'rerank_ms':timing.get('rerank_ms') if method=='rerank' else None,'cost_usd':record.get('cost_usd')})
    summary={}
    for method in ('bm25','semantic','hybrid','rerank'):
        values=[r for r in all_rows if r['method']==method]
        summary[method]={'evaluated_queries':len(values),**{key:sum(r[key] for r in values)/len(values) if values else None for key in ('recall_at_5','mrr','ndcg_at_10','latency_ms')}}
    paired_ids=set(r['query_id'] for r in all_rows if r['method']=='hybrid') & set(r['query_id'] for r in all_rows if r['method']=='rerank')
    paired={m:{key:sum(r[key] for r in all_rows if r['method']==m and r['query_id'] in paired_ids)/len(paired_ids) if paired_ids else None for key in ('recall_at_5','mrr','ndcg_at_10')} for m in ('hybrid','rerank')}
    report={'snapshot':data['snapshot'],'split':split,'config':data.get('config',{}),'judgment_policy':'human; 0 irrelevant, 1 partial, 2 direct; Recall denominator is known relevant passages, pooling may miss others','summary':summary,'paired_hybrid_rerank':{'query_count':len(paired_ids),'metrics':paired},'per_query':all_rows,'no_answer':no_answer,'incomplete_judgments':unjudged,'excluded':excluded,'cost_note':'Provider billing units retained in pool; USD costs remain null unless measured externally. Do not treat null as zero.'}
    output=Path(output);output.mkdir(parents=True,exist_ok=True);write_json(output/'metrics.json',report)
    with (output/'metrics.csv').open('w',newline='') as handle:
        fields=['query_id','method','recall_at_5','mrr','ndcg_at_10','latency_ms','rerank_ms','cost_usd'];writer=csv.DictWriter(handle,fieldnames=fields);writer.writeheader();writer.writerows(all_rows)
    return report
