"""Post-hoc paired inference on frozen results; never a held-out evaluation."""
from itertools import combinations
import importlib.util
import json
from pathlib import Path
import numpy as np

OUT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('parameter_study',OUT.parent/'parameter-sweep-2026-12-03/run.py')
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
METHODS=['bm25','semantic','hybrid','rerank']
METRICS=[*base.METRICS,'recall_at_10']


def holm(p_values):
    order=sorted(range(len(p_values)),key=lambda i:p_values[i])
    result=[0.0]*len(p_values);running=0.0
    for rank,i in enumerate(order):
        running=max(running,(len(p_values)-rank)*p_values[i])
        result[i]=min(1.0,running)
    return result


def permutation_p(cluster_sums,n_queries):
    values=np.array(cluster_sums,dtype=float)
    signs=2*((np.arange(2**len(values),dtype=np.uint32)[:,None] >> np.arange(len(values),dtype=np.uint32))&1).astype(float)-1
    distribution=signs@values/n_queries
    observed=values.sum()/n_queries
    return float(np.mean(np.abs(distribution)>=abs(observed)-1e-12))


def weighted_kappa(a,b):
    if len(a)!=len(b) or not a:raise ValueError('Paired nonempty judgments required')
    if any(type(x)is not int or x not in (0,1,2) for x in [*a,*b]):raise ValueError('Grades must be integers 0,1,2')
    observed=np.zeros((3,3),dtype=float)
    for x,y in zip(a,b):observed[x,y]+=1
    observed/=len(a)
    expected=np.outer(observed.sum(axis=1),observed.sum(axis=0))
    weights=(np.arange(3)[:,None]-np.arange(3)[None,:])**2/4
    denominator=float((weights*expected).sum())
    return 1-float((weights*observed).sum())/denominator if denominator else None


def run():
    _,conditions=base.inputs()
    means=[];comparisons=[];all_per_query=[];family_manifest={}
    for language,d in conditions.items():
        archived=json.loads((base.SOURCES[language]/'rankings.json').read_text())['rankings']
        rankings={(r['query_id'],r['method']):r for r in archived}
        queries=[q for q in d['queries'] if q['answerable']]
        query_ids=[q['id'] for q in queries]
        assert len(query_ids)==16 and all((qid,m) in rankings for qid in query_ids for m in METHODS)
        if language=='en':assert all(rankings[qid,'rerank']['rerank_applied'] for qid in query_ids)
        cube=np.zeros((len(queries),len(METHODS),len(METRICS)))
        for i,q in enumerate(queries):
            relevant={cid for cid,g in d['judgments'][q['id']].items() if g>0}
            for j,method in enumerate(METHODS):
                ids=[r['chunk_id'] for r in rankings[q['id'],method]['ranking'][:10]]
                values=base.metrics(ids,d['judgments'][q['id']]);values['mrr_at_10']=values.pop('mrr')
                values['recall_at_10']=len(set(ids)&relevant)/len(relevant)
                cube[i,j]=[values[k] for k in METRICS]
                all_per_query.append({'language':language,'query_id':q['id'],'family':q.get('pair') or q['id'],'method':method,**values})
        names=list(dict.fromkeys(q.get('pair') or q['id'] for q in queries))
        groups=[[i for i,q in enumerate(queries) if (q.get('pair') or q['id'])==name] for name in names]
        family_manifest[language]=dict(zip(names,[[queries[i]['id'] for i in group] for group in groups]))
        assert len(groups)==14
        sums=np.array([cube[group].sum(axis=0) for group in groups]);sizes=np.array([len(group) for group in groups])
        rng=np.random.default_rng(20261203)
        counts=rng.multinomial(len(groups),np.full(len(groups),1/len(groups)),size=20000)
        boot=np.tensordot(counts,sums,axes=(1,0))/(counts@sizes)[:,None,None]
        independent_counts=rng.multinomial(len(queries),np.full(len(queries),1/len(queries)),size=20000)
        independent=np.tensordot(independent_counts,cube,axes=(1,0))/len(queries)
        interval=np.quantile(boot,[.025,.975],axis=0)
        ordinary_interval=np.quantile(independent,[.025,.975],axis=0)
        for j,method in enumerate(METHODS):
            for k,metric in enumerate(METRICS):
                means.append({'language':language,'method':method,'metric':metric,'queries':len(queries),'families':len(groups),
                              'mean':float(cube[:,j,k].mean()),'cluster_ci_low':float(interval[0,j,k]),'cluster_ci_high':float(interval[1,j,k]),
                              'query_ci_low':float(ordinary_interval[0,j,k]),'query_ci_high':float(ordinary_interval[1,j,k])})
        for j1,j2 in combinations(range(len(METHODS)),2):
            for k,metric in enumerate(METRICS):
                delta=cube[:,j2,k]-cube[:,j1,k]
                ci=np.quantile(boot[:,j2,k]-boot[:,j1,k],[.025,.975])
                wins=int((delta>1e-12).sum());losses=int((delta< -1e-12).sum());ties=len(delta)-wins-losses
                comparisons.append({'language':language,'metric':metric,'method_a':METHODS[j1],'method_b':METHODS[j2],
                    'queries':len(delta),'families':len(groups),'mean_delta_b_minus_a':float(delta.mean()),
                    'delta_ci_low':float(ci[0]),'delta_ci_high':float(ci[1]),'median_delta':float(np.median(delta)),
                    'b_wins':wins,'ties':ties,'b_losses':losses,'paired_win_probability':(wins+.5*ties)/len(delta),
                    'p_exact_two_sided':permutation_p(sums[:,j2,k]-sums[:,j1,k],len(queries))})
    for language in conditions:
        for metric in METRICS:
            family=[r for r in comparisons if r['language']==language and r['metric']==metric]
            assert len(family)==6
            for row,p in zip(family,holm([r['p_exact_two_sided'] for r in family])):row['p_holm_six_pairs']=p
    for row,p in zip(comparisons,holm([r['p_exact_two_sided'] for r in comparisons])):
        row['p_holm_all_84']=p
    base.write_csv(OUT/'means-confidence-intervals.csv',means)
    base.write_csv(OUT/'paired-comparisons.csv',comparisons)
    base.write_csv(OUT/'per-query.csv',all_per_query)
    base.write_json(OUT/'statistical-config.json',{'status':'post-hoc exploratory; not confirmatory',
        'queries_per_language':16,'families_per_language':14,'families':family_manifest,'bootstrap_replicates':20000,'seed':20261203,
        'confidence_interval':'95% percentile; primary family bootstrap with query-weighted means; ordinary query bootstrap as sensitivity',
        'paired_test':'Exact two-sided label swaps within query families, all 16384 sign patterns; no Monte Carlo approximation.',
        'null_assumption':'Exchangeability of method labels within independent query families under the null; families may still share API-specific dependence.',
        'multiplicity':['Holm for each metric/language family of six pairs','Sensitivity: Holm across all 84 comparisons'],
        'primary_metric':'nDCG@10 (identified as primary in earlier calibration; hypotheses for historical observations are not preregistered)',
        'effect':'Raw mean and median paired delta B-A, bootstrap CI, wins/ties/losses and paired win probability.',
        'excluded':'Four no-known-relevant queries per language; no conversion to zero.',
        'source_sha256':base.sha(Path(__file__)),'protocol_sha256':base.sha(OUT/'protocol.md'),
        'input_sha256':{str(p.relative_to(base.ROOT)):base.sha(p) for source in base.SOURCES.values() for p in [source/'rankings.json',source/'qrels.json.gz',source/'queries.json']},
        'human_kappa':None,'kappa_status':'No independent second human labels supplied; function tested, empirical agreement not computed.'})
    print('English nDCG means:',json.dumps([r for r in means if r['language']=='en' and r['metric']=='ndcg_at_10'],indent=2))
    print('English nDCG pairs:',json.dumps([r for r in comparisons if r['language']=='en' and r['metric']=='ndcg_at_10'],indent=2))


if __name__=='__main__':run()
