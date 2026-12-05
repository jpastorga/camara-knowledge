"""Exact retrieval with 768/1536 dimensions derived from identical fresh embeddings."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import numpy as np

OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(OUT))
import api
import offline
base=offline.base


def run(collect=False):
    corpus,conditions=base.inputs();d=conditions['en']
    queries=d['queries'];texts=[r['title']+'\n'+r['content'] for r in corpus]+[d['text'][q['id']] for q in queries]
    batches=[texts[i:i+40] for i in range(0,len(texts),40)]
    def fetch(batch):
        record=api.call('dimensions-1536','https://api.openai.com/v1/embeddings',{
            'model':'text-embedding-3-small','dimensions':1536,'encoding_format':'float','input':batch},collect)
        rows=sorted(record['response']['data'],key=lambda r:r['index'])
        assert len(rows)==len(batch)
        return [r['embedding'] for r in rows]
    vectors=[]
    with ThreadPoolExecutor(3) as pool:
        for i,rows in enumerate(pool.map(fetch,batches),1):
            vectors.extend(rows);print('Dimension batch',i,'/',len(batches),flush=True)
    matrix=np.array(vectors,dtype=np.float64)
    assert matrix.shape==(len(texts),1536) and np.isfinite(matrix).all()
    lexical=base.BM25(corpus);details=[];summary=[];rankings=[]
    for dim in [768,1536]:
        normalized=matrix[:,:dim]/np.linalg.norm(matrix[:,:dim],axis=1,keepdims=True)
        doc_vectors,query_vectors=normalized[:len(corpus)],normalized[len(corpus):]
        grouped={'semantic':[],'hybrid':[]}
        for q,vector in zip(queries,query_vectors):
            scores=doc_vectors@vector
            dense=sorted([{'id':r['id'],'score':float(score)} for r,score in zip(corpus,scores)],key=lambda r:(-r['score'],r['id']))[:50]
            hybrid=base.fuse_rrf(lexical.rank(d['text'][q['id']],1.5,.75),dense,60)
            for method,rows in [('semantic',dense),('hybrid',hybrid)]:
                values=base.metrics([r['id'] for r in rows[:10]],d['judgments'][q['id']]);values['mrr_at_10']=values.pop('mrr')
                details.append({'dimensions':dim,'query_id':q['id'],'method':method,**values})
                rankings.append({'dimensions':dim,'query_id':q['id'],'method':method,'ranking':rows[:10]})
                if values['ndcg_at_10']is not None:grouped[method].append(values)
        for method,values in grouped.items():
            summary.append({'dimensions':dim,'method':method,'queries':len(values),
                **{key:sum(v[key] for v in values)/len(values) for key in base.METRICS},
                'coordinate_bytes_for_corpus':len(corpus)*dim*4})
    base.write_csv(OUT/'dimension-summary.csv',summary);base.write_csv(OUT/'dimension-per-query.csv',details)
    base.write_json(OUT/'dimension-rankings.json',rankings)
    base.write_json(OUT/'dimension-protocol.json',{'model':'text-embedding-3-small','fresh_embedding_dimensions':1536,
        'comparison':'Same fresh document and query embeddings, first 768 coordinates versus full 1536, each L2-normalized.',
        'retrieval':'Exact cosine; no database schema/index mutation, no ANN confound.',
        'qrels':'Frozen original 6000-character corpus judgments, identical across dimensions.',
        'limitation':'Exploratory on the development-used query set. Historical 768 embeddings were collected earlier; this is a separate matched-input study.',
        'source_sha256':base.sha(Path(__file__))})
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--collect',action='store_true');run(p.parse_args().collect)
