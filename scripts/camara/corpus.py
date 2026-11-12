from __future__ import annotations
from collections import Counter
from copy import deepcopy
import hashlib
import json
import re
import posixpath
from uuid import NAMESPACE_URL, uuid5
import yaml

METHODS = {'get','put','post','delete','patch','options','head','trace'}

def stable_id(*parts): return str(uuid5(NAMESPACE_URL, json.dumps(parts,ensure_ascii=False)))
def digest(text): return hashlib.sha256(text.encode()).hexdigest()
def tokenize(text): return re.findall(r'[a-z0-9_]+',text.lower())
def postings(text): return Counter(tokenize(text))
def api_identity(path, spec):
    # CAMARA specification file basenames are the API identifiers, stable across repo releases.
    return str(spec.get('info',{}).get('x-camara-api-name') or re.sub(r'[-_.]v?\d+(?:[._]\d+)*$', '',path.rsplit('/',1)[-1].rsplit('.',1)[0]))

def parse_openapi(path,text):
    if not path.lower().endswith(('.yaml','.yml','.json')): return None
    if not re.search(r'(?m)^\s*(?:openapi|swagger)["\']?\s*:',text) and '"openapi"' not in text and '"swagger"' not in text: return None
    try: value=yaml.safe_load(text)
    except yaml.YAMLError as exc: raise ValueError(f'Invalid OpenAPI file {path}') from exc
    return value if isinstance(value,dict) and ('openapi' in value or 'swagger' in value) and isinstance(value.get('info'),dict) else None

def resolve_refs(value, root, *, documents=None, source_path='', seen=frozenset(), depth=0):
    if depth>14: return {'$ref_note':'depth limit; consult cited source'}
    def visit(node, current_root=root, current_path=source_path, current_seen=seen):
        return resolve_refs(node,current_root,documents=documents,source_path=current_path,seen=current_seen,depth=depth+1)
    if isinstance(value,list): return [visit(x) for x in value]
    if not isinstance(value,dict): return value
    ref=value.get('$ref')
    if isinstance(ref,str) and '://' not in ref:
        filename,_,fragment=ref.partition('#')
        target_path=posixpath.normpath(posixpath.join(posixpath.dirname(source_path),filename)) if filename else source_path
        key=(target_path,fragment)
        target=root
        if filename:
            if target_path.startswith('../') or target_path.startswith('/') or not documents or target_path not in documents: return deepcopy(value)
            target=documents[target_path]
        if key not in seen:
            try:
                if fragment:
                    if not fragment.startswith('/'): return deepcopy(value)
                    for part in fragment[1:].split('/'): target=target[part.replace('~1','/').replace('~0','~')]
            except (KeyError,TypeError): return deepcopy(value)
            target_root=documents[target_path] if filename else root
            siblings={k:v for k,v in value.items() if k!='$ref'}
            resolved=visit(target,target_root,target_path,seen|{key})
            return {**resolved,**visit(siblings)} if isinstance(resolved,dict) else resolved
    return {k:visit(v) for k,v in value.items()}

def split_block(title,text,max_chars=6000):
    # Character bound keeps even technical identifiers well under embedding input limits.
    title=title[:500]
    if len(text)<=max_chars: return [{'title':title,'content':text}]
    output=[]; start=0
    while start<len(text):
        end=min(start+max_chars,len(text))
        if end<len(text):
            boundary=text.rfind('\n',start+max_chars//2,end)
            if boundary>start: end=boundary
        content=text[start:end].strip()
        if content: output.append({'title':title,'content':content})
        if end>=len(text): break
        start=max(start+1,end-200) if max_chars>600 else end
    return output

def openapi_chunks(spec, *, documents=None, source_path=''):
    info=spec.get('info',{}); output=[]
    for path,path_item in spec.get('paths',{}).items():
        if not isinstance(path_item,dict): continue
        for method,operation in path_item.items():
            if method not in METHODS or not isinstance(operation,dict): continue
            title=f'{method.upper()} {path} · {operation.get("operationId",operation.get("summary",""))}'
            data={'api':info.get('title'),'version':info.get('version'),'servers':spec.get('servers',[]),'security':operation.get('security',spec.get('security',[])), 'securitySchemes':spec.get('components',{}).get('securitySchemes',spec.get('securityDefinitions',{})), 'pathParameters':path_item.get('parameters',[]),'operation':operation}
            output.extend(split_block(title,yaml.safe_dump(resolve_refs(data,spec,documents=documents,source_path=source_path),allow_unicode=True,sort_keys=False)))
    schemas=spec.get('components',{}).get('schemas',spec.get('definitions',{}))
    for name,schema in schemas.items():
        output.extend(split_block(f'Schema {name}',yaml.safe_dump(resolve_refs(schema,spec,documents=documents,source_path=source_path),allow_unicode=True,sort_keys=False)))
    if not output: output.extend(split_block(info.get('title','API'),yaml.safe_dump(info,allow_unicode=True)))
    return output

def markdown_chunks(text,max_chars=6000):
    output=[]; title='Overview'; current=[]; headings=[]; fenced=False
    def flush():
        content='\n'.join(current).strip()
        if content: output.extend(split_block(title,content,max_chars))
    for line in text.splitlines():
        if line.lstrip().startswith(('```','~~~')): fenced=not fenced
        match=re.match(r'^(#{1,6})\s+(.+?)\s*#*$',line) if not fenced else None
        if match:
            flush();current=[];level=len(match[1]);headings=headings[:level-1]+[match[2]];title=' / '.join(headings)
        current.append(line)
    flush()
    return output

def select_releases(current_specs, release_scans):
    selected={}
    for stable in (True,False):
        for release,specs in release_scans:
            if (not release.get('prerelease',False)) != stable: continue
            for api in current_specs:
                if api in selected: continue
                source_api=next((name for name in [api,*current_specs[api].get('aliases',[])] if name in specs),None)
                if source_api: selected[api]=(release,specs[source_api])
    return selected
