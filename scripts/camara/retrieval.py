from __future__ import annotations
import math
import os
import time
from uuid import UUID
from .common import required, request

def embedding(text, *, document=False, title=None):
    model=os.getenv('EMBEDDING_MODEL','gemini-embedding-001')
    payload={'model':'models/'+model,'content':{'parts':[{'text':text}]},'outputDimensionality':768,'taskType':'RETRIEVAL_DOCUMENT' if document else 'RETRIEVAL_QUERY'}
    if document and title: payload['title']=title
    response=request(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:embedContent',method='POST',data=payload,headers={'x-goog-api-key':required('GEMINI_API_KEY')})
    values=response['embedding']['values']
    norm=math.sqrt(sum(x*x for x in values))
    if len(values)!=768 or not norm or not all(math.isfinite(x) for x in values): raise ValueError('Invalid embedding vector')
    return [x/norm for x in values]

def rrf(lexical,semantic):
    combined={}
    for kind,rows in [('lexical_score',lexical),('semantic_score',semantic)]:
        for rank,row in enumerate(rows,1):
            if row['id'] not in combined: combined[row['id']]={**row,'score':0.0}
            item=combined[row['id']];item['score']+=1/(60+rank);item[kind]=row['score']
    output=sorted(combined.values(),key=lambda x:(-x['score'],x['id']))
    return [{**row,'hybrid_rank':i} for i,row in enumerate(output,1)]

def rerank_documents(rows): return [f'API: {r["api"]}\nVersion: {r["version"]}\nTitle: {r["title"]}\n\n{r["content"]}' for r in rows]

def apply_rerank(query,candidates):
    if not candidates: return [],{}
    response=request('https://api.cohere.com/v2/rerank',method='POST',headers={'Authorization':'Bearer '+required('COHERE_API_KEY')},data={'model':os.getenv('RERANK_MODEL','rerank-v5.0-pro'),'query':query,'documents':rerank_documents(candidates),'top_n':min(10,len(candidates))})
    rows=[];seen=set()
    for value in response['results']:
        i=value['index'];score=value['relevance_score']
        if not isinstance(i,int) or i<0 or i>=len(candidates) or i in seen or not isinstance(score,(float,int)) or not math.isfinite(score): raise ValueError('Invalid rerank mapping')
        seen.add(i);rows.append({**candidates[i],'rerank_score':score,'score':score})
    if len(rows)!=min(10,len(candidates)): raise ValueError('Incomplete rerank mapping')
    return rows,response.get('meta',{})

def retrieve_all(db,query,snapshot,api=None,version=None):
    snapshot=str(UUID(snapshot))
    rows=db.call(f'ck_snapshots?id=eq.{snapshot}&select=id,status,embedding_model,embedding_dimensions')
    if not isinstance(rows,list) or len(rows)!=1 or rows[0].get('status')!='complete': raise ValueError('Evaluation requires a completed snapshot')
    if rows[0].get('embedding_model')!=os.getenv('EMBEDDING_MODEL','gemini-embedding-001') or rows[0].get('embedding_dimensions')!=768: raise ValueError('Snapshot embedding configuration does not match evaluation')
    params={'p_snapshot':snapshot,'p_api':api,'p_version':version,'p_count':50}
    began=time.perf_counter();lexical=db.rpc('ck_search_bm25',{**params,'p_query':query});lexical_ms=(time.perf_counter()-began)*1000
    began=time.perf_counter();vector=embedding(query);embedding_ms=(time.perf_counter()-began)*1000
    began=time.perf_counter();semantic=db.rpc('ck_search_dense',{**params,'p_embedding':vector});semantic_ms=(time.perf_counter()-began)*1000
    began=time.perf_counter();hybrid=rrf(lexical,semantic);fusion_ms=(time.perf_counter()-began)*1000
    timing={'bm25_ms':lexical_ms,'embedding_ms':embedding_ms,'semantic_ms':semantic_ms,'fusion_ms':fusion_ms}
    base={'bm25':lexical[:10],'semantic':semantic[:10],'hybrid':hybrid[:10]}
    records={name:{'sources':rows,'rerank_applied':False,'timings':timing,'usage':{},'cost_usd':None} for name,rows in base.items()}
    began=time.perf_counter()
    try:
        rows,usage=apply_rerank(query,hybrid[:30])
        records['rerank']={'sources':rows,'rerank_applied':bool(hybrid),'timings':{**timing,'rerank_ms':(time.perf_counter()-began)*1000},'usage':usage,'cost_usd':None}
    except (RuntimeError,ValueError,KeyError) as exc:
        records['rerank']={'sources':hybrid[:10],'rerank_applied':False,'excluded':True,'error':str(exc),'timings':{**timing,'rerank_ms':(time.perf_counter()-began)*1000},'usage':{},'cost_usd':None}
    return records
