"""Expand a pilot pool using frozen top-50 candidates, without new model calls."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import importlib.util

OUT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('parameter_study',OUT.parent/'parameter-sweep-2026-12-03/run.py')
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)


def run():
    corpus,conditions=base.inputs();d=conditions['en'];chunks={r['id']:r for r in corpus}
    dense=base.dense_candidates(corpus,conditions,False);bm25=base.BM25(corpus)
    historical=json.loads((base.SOURCES['en']/'rankings.json').read_text())['rankings']
    old_pool=defaultdict(set);rerank={}
    for r in historical:
        old_pool[r['query_id']].update(x['chunk_id'] for x in r['ranking'][:10])
        if r['method']=='rerank':rerank[r['query_id']]=r['ranking']
    audit=[];blind=[];coverage=[];labels=[]
    for q in d['queries']:
        qid=q['id'];lexical=bm25.rank(d['text'][qid],1.5,.75);semantic=dense['results']['en/'+qid]['ranking']
        lists={'bm25_en_top20':[r['id'] for r in lexical[:20]],
               'semantic_en_top20':[r['id'] for r in semantic[:20]],
               'hybrid_en_top20':[r['id'] for r in base.fuse_rrf(lexical,semantic,60)[:20]],
               'bm25_es_top20':[r['id'] for r in bm25.rank(conditions['es']['text'][qid],1.5,.75)[:20]],
               'rerank_en_archived_top10':[r['chunk_id'] for r in rerank[qid][:10]]}
        provenance=defaultdict(list)
        for method,ids in lists.items():
            for rank,cid in enumerate(ids,1):provenance[cid].append({'run':method,'rank':rank})
        ids=sorted(provenance,key=lambda cid:hashlib.sha256(('annotation-pilot-v1/'+qid+'/'+cid).encode()).hexdigest())
        audit.append({'query_id':qid,'query':q['query'],'sources':[{**chunks[cid],'runs':provenance[cid],
                      'old_grade':d['judgments'][qid].get(cid),'new_to_original_pool':cid not in old_pool[qid]} for cid in ids]})
        blind.append({'query_id':qid,'query':q['query'],'sources':[chunks[cid] for cid in ids]})
        for cid in ids:labels.append({'query_id':qid,'chunk_id':cid,'grade':None,'annotator_id':None,
                                    'reviewed_at':None,'reason':None,'evidence_span':None})
        known={cid for cid,g in d['judgments'][qid].items() if g>0}
        coverage.append({'query_id':qid,'original_pool_size':len(old_pool[qid]),'expanded_pool_size':len(ids),
                         'new_pairs':len(set(ids)-old_pool[qid]),'known_relevant_total':len(known),
                         'known_relevant_in_expanded_pool':len(known&set(ids)),
                         'top10_formally_unjudged_fraction':sum(r['chunk_id'] not in d['judgments'][qid] for x in historical if x['query_id']==qid for r in x['ranking'][:10])/40,
                         'note':'Formal qrels completeness does not establish independent human review.'})
    base.write_json(OUT/'expanded-pilot-pool-audit.json',audit)
    base.write_json(OUT/'expanded-pilot-pool-blind.json',blind)
    base.write_csv(OUT/'pool-coverage.csv',coverage)
    for name in ['A','B']:
        path=OUT/f'annotator-{name}-template.json'
        if not path.exists():base.write_json(path,{'status':'blank; not actual judgments','snapshot':d['frozen']['snapshot'],
            'dataset_role':'historical pilot, not prospective test','annotator_slot':name,'judgments':labels})
    base.write_json(OUT/'pool-config.json',{'source_sha256':base.sha(Path(__file__)),'new_provider_calls':0,
        'depths':{'bm25_en':20,'semantic_en':20,'hybrid_en':20,'bm25_es':20,'rerank_en':10},
        'limitation':'Reranker only archived top10; no claim of top20 reranker output. This is retrospective pilot pooling, not a completed prospective annotation study.',
        'original_pairs':sum(r['original_pool_size'] for r in coverage),'expanded_pairs':sum(r['expanded_pool_size'] for r in coverage),
        'new_pairs':sum(r['new_pairs'] for r in coverage),'known_relevant_in_pool':sum(r['known_relevant_in_expanded_pool'] for r in coverage)})
    print(json.loads((OUT/'pool-config.json').read_text()))


if __name__=='__main__':run()
