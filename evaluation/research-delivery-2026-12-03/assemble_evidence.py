"""Consolidate existing measured evidence; no new rankings or human judgments."""
from collections import defaultdict,Counter
import importlib.util
import json
from pathlib import Path
import statistics
import sys
import numpy as np

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
spec=importlib.util.spec_from_file_location('statistical_analysis',ROOT/'evaluation/methodology-2026-12-03/statistical_analysis.py')
stats=importlib.util.module_from_spec(spec);spec.loader.exec_module(stats)
base=stats.base


def run():
    corpus,conditions=base.inputs();lookup={r['id']:r for r in corpus}
    legacy=json.loads((ROOT/'evaluation/legacy/queries-global-100.json').read_text())['queries']
    within={'Number Verification','SIM Swap','Location Verification','Location Retrieval','Know Your Customer','Device Swap'}
    crosscut={'Commonalities','Identity and Consent','Cross API'}
    classified=[]
    for q in legacy:
        topic=q['topic']
        role=('topic_in_selected_scope_needs_content_review' if topic in within else
              'crosscutting_needs_chunk_review' if topic in crosscut else
              'no_answer_candidate_needs_validation' if topic=='No answer' else 'api_not_selected_out_of_scope_candidate')
        classified.append({**q,'legacy_id':q['id'],'intent_id':q['id'].rsplit('-',1)[0],
            'scope_review_status':role,'answerable':None,'scope_reviewer':None,
            'note':'Topic mapping is triage, not a verified no-answer judgment.'})
    base.write_json(OUT/'legacy-query-triage.json',{'status':'triage_not_human_annotations','queries':classified})
    base.write_csv(OUT/'legacy-query-triage.csv',[{k:q[k] for k in ['legacy_id','intent_id','language','topic','query','scope_review_status','answerable']} for q in classified])
    base.write_json(OUT/'legacy-query-counts.json',{'texts':len(classified),'intents':len({q['intent_id'] for q in classified}),
        'text_counts':dict(Counter(q['scope_review_status'] for q in classified)),
        'intents_per_role':{role:len({q['intent_id'] for q in classified if q['scope_review_status']==role}) for role in set(q['scope_review_status'] for q in classified)}})
    strata=[];all_rankings={}
    for language,d in conditions.items():
        archive=json.loads((base.SOURCES[language]/'rankings.json').read_text())['rankings']
        index={(r['query_id'],r['method']):r for r in archive};all_rankings[language]=index
        records=[]
        for q in d['queries']:
            if not q['answerable']:continue
            for method in stats.METHODS:
                ids=[r['chunk_id'] for r in index[q['id'],method]['ranking'][:10]]
                values=base.metrics(ids,d['judgments'][q['id']]);values['mrr_at_10']=values.pop('mrr')
                relevant={cid for cid,g in d['judgments'][q['id']].items() if g>0}
                values['recall_at_10']=len(set(ids)&relevant)/len(relevant)
                records.append({'api':q['target_api'],'category':q['category'],'family':q.get('pair')or q['id'],
                                'method':method,**values})
        for dimension in ['api','category']:
            for value in sorted({r[dimension] for r in records}):
                for method in stats.METHODS:
                    rows=[r for r in records if r[dimension]==value and r['method']==method]
                    families=list(dict.fromkeys(r['family'] for r in rows));n=len(rows)
                    if len(families)>1:
                        sums=np.array([[sum(r[k] for r in rows if r['family']==f) for k in stats.METRICS] for f in families])
                        sizes=np.array([sum(r['family']==f for r in rows) for f in families])
                        counts=np.random.default_rng(20261203).multinomial(len(families),np.full(len(families),1/len(families)),20000)
                        boot=counts@sums/(counts@sizes)[:,None];ci=np.quantile(boot,[.025,.975],axis=0)
                    else:ci=None
                    for k,metric in enumerate(stats.METRICS):
                        strata.append({'language':language,'stratum':dimension,'value':value,'method':method,'metric':metric,
                            'queries':n,'families':len(families),'mean':statistics.mean(r[metric] for r in rows),
                            'ci_low':float(ci[0,k]) if ci is not None else None,'ci_high':float(ci[1,k]) if ci is not None else None,
                            'ci_note':'Exploratory percentile cluster bootstrap' if ci is not None else 'Not estimable: fewer than two query families'})
    base.write_csv(OUT/'results-by-stratum.csv',strata)
    cases=[]
    for language,method,qid,diagnosis in [
        ('es','rerank','s06','El reranker omitió positivos que sí estaban en sus 30 candidatos; contrastar candidate-diagnostic.json.'),
        ('es','semantic','s02','El top-5 no reunió los chunks necesarios de operación, entrada y salida; medir cobertura, no solo primera coincidencia.'),
        ('es','semantic','s03','Los dos positivos de la comparación están en top-5, pero otras versiones quedan antes; nDCG=0,5013 pese a Recall@5=1.'),
        ('es','semantic','s14','La paráfrasis comparte qrels con s13 y desplaza el relevante fuera de top-5; no inferir invariancia semántica.'),
        ('en','bm25','s07','El ranking sin filtros incluye versiones incompatibles y otras APIs; el top-10 no contiene el positivo del alcance pedido.'),
        ('en','bm25','s13','El chunk con la regla pedida queda fuera de top-5; los resultados anteriores no bastan para las unidades y ausencia/cero.'),
        ('en','semantic','s14','La reformulación pierde posiciones del mismo positivo conocido, incluso usando embeddings.'),
        ('en','bm25','s15','El ranking léxico sin filtro no recuperó el positivo de la versión nombrada en top-10.')]:
        q=next(q for q in conditions[language]['queries'] if q['id']==qid)
        ranked=all_rankings[language][qid,method]['ranking'];positive={cid:g for cid,g in conditions[language]['judgments'][qid].items() if g>0}
        ids=[r['chunk_id'] for r in ranked];score=base.metrics(ids,conditions[language]['judgments'][qid])
        assert score['ndcg_at_10']<1,(language,method,qid)
        cases.append({'id':f'E{len(cases)+1:02}','condition':language,'query_id':qid,'method':method,'query':q['query'],
            'observed_metrics':score,'positive_positions':{cid:ids.index(cid)+1 if cid in ids else None for cid in positive},
            'retrieved':[{'rank':i+1,**lookup[cid]} for i,cid in enumerate(ids)],'expected_sources':[lookup[cid] for cid in positive],
            'diagnosis':diagnosis,'causality':'Observed failure and source compatibility; no claim of an isolated causal mechanism unless an ablation is cited.',
            'evidence_file':str((base.SOURCES[language]/'rankings.json').relative_to(ROOT))})
    # Controlled or directly logged failures from the completed studies.
    extra=[
        ('camelcase','s08','bm25','La expansión de identificadores por sí sola empeoró s08: nDCG@10 0,2943→0 y Recall@10 0,5→0, con los demás parámetros fijos.',
         'evaluation/ir-understanding-2026-12-03/tokenization-per-query.csv'),
        ('gate','s18','hybrid','El gate aceptó evidencia parcial de un contrato para una pregunta por eventos reales de un abonado; su propia razón reconoce que no tiene esos eventos.',
         'evaluation/rag-pipeline-2026-12-03/evidence-gate.json'),
        ('position','s07','rerank','Con los candidatos en reverso, el proveedor agotó 1500 tokens de salida y no completó el ranking; el fallo no se contó como éxito.',
         'evaluation/rag-pipeline-2026-12-03/position-sensitivity.json'),
        ('version_selection','s11','hybrid','La selección sin filtro de versión introduce varias versiones de una operación; la medición por consulta cuantifica los lugares ocupados.',
         'evaluation/rag-pipeline-2026-12-03/version-redundancy-per-query.csv')]
    for condition,qid,method,diagnosis,path in extra:
        cases.append({'id':f'E{len(cases)+1:02}','condition':condition,'query_id':qid,'method':method,
                      'diagnosis':diagnosis,'evidence_file':path,'causality':'Controlled comparison or provider/logged classification; inspect raw record.'})
    base.write_json(OUT/'error-cases.json',cases)
    base.write_csv(OUT/'error-cases.csv',[{k:r[k] for k in ['id','condition','query_id','method','diagnosis','evidence_file']} for r in cases])
    trec=OUT/'trec-runs';trec.mkdir(exist_ok=True)
    for language,index in all_rankings.items():
        for method in stats.METHODS:
            lines=[]
            for q in conditions[language]['queries']:
                for i,r in enumerate(index[q['id'],method]['ranking'][:10],1):
                    lines.append(f"{q['id']} Q0 {r['chunk_id']} {i} {r['score']:.17g} {method}_{language}")
            (trec/(language+'-'+method+'.run')).write_text('\n'.join(lines)+'\n')
    print('Legacy triage:',json.loads((OUT/'legacy-query-counts.json').read_text()))
    print('Stratum rows:',len(strata),'real error cases:',len(cases),'TREC runs:',len(list(trec.glob('*.run'))))


if __name__=='__main__':run()
