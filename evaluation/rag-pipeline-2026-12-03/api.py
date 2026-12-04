"""Cached public-document experiments; credentials are never serialized."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import time
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from scripts.camara.common import request, load_env

OUT=Path(__file__).resolve().parent


def call(tag,url,payload,collect=False):
    key=hashlib.sha256(json.dumps([tag,url,payload],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    path=OUT/'provider-cache'/(key+'.json')
    if path.exists():return json.loads(path.read_text())
    if not collect:raise ValueError('Missing frozen provider response for '+tag)
    load_env()
    credential='OPENAI_API_KEY' if url.startswith('https://api.openai.com/') else 'OPENCODE_API_KEY'
    began=time.perf_counter()
    response=request(url,method='POST',data=payload,headers={'Authorization':'Bearer '+os.environ[credential]})
    result={'tag':tag,'url':url,'payload':payload,'response':response,'elapsed_ms':(time.perf_counter()-began)*1000,
            'collected_at':datetime.now(timezone.utc).isoformat()}
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(result,ensure_ascii=False)+'\n')
    return result


def judge(tag,instructions,data,collect=False):
    response=call(tag,'https://api.openai.com/v1/chat/completions',{
        'model':'gpt-4o-mini','temperature':0,'response_format':{'type':'json_object'},
        'messages':[{'role':'system','content':instructions},{'role':'user','content':json.dumps(data,ensure_ascii=False)}]},collect)
    return json.loads(response['response']['choices'][0]['message']['content']),response


def generate(tag,query,sources,collect=False):
    instructions=json.loads((ROOT/'evaluation/selected-2026-11-29-en/generation-evaluation.json').read_text())['config']['generation_instructions']
    from scripts.camara.retrieval import rerank_documents
    context='\n\n---\n\n'.join(f'[{i}] {text}' for i,text in enumerate(rerank_documents(sources),1))
    result=call(tag,'https://opencode.ai/inference/openai/v1/responses',{
        'model':'gpt-6-luna','instructions':instructions,
        'input':[{'role':'user','content':f'Pregunta: {query}\n\nEvidencia actual:\n{context}'}],
        'stream':False,'max_output_tokens':1500},collect)
    assert result['response'].get('status')=='completed'
    text=''.join(part.get('text','') for item in result['response'].get('output',[]) if item.get('type')=='message'
                 for part in item.get('content',[]) if part.get('type')=='output_text')
    assert text.strip()
    return text,result
