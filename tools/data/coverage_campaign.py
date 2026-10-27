"""Shared immutable receipts and bounded API access for the coverage campaign."""
import hashlib
import json
import threading
from pathlib import Path
from tools.data import pilot_synthetic_questions as api

ROOT=Path('reports/reranker-coverage-20261026')
BASE=Path('reports/reranker-ready-20261025/semantic-audit-v1')
TOPICS={'sanctions','registration','inspection','traffic_rules','road_infrastructure','fees','license_points'}
_LOCK=threading.Lock()
_FAILURES=0
_RESTORED=False


def digest(data):
    return hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True).encode()).hexdigest()


def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')


def lock_json(path,data):
    if path.exists() and json.loads(path.read_text(encoding='utf-8'))!=data:
        raise ValueError('Immutable input changed: '+str(path))
    write(path,data)


def validate_atom(atom,visible,known_ids):
    if not isinstance(atom,dict):return ['invalid_atom']
    errors=[]
    for field in ('fact','quote','intent','reason','subject','vehicle','conditions','exceptions'):
        if not isinstance(atom.get(field),str) or not atom[field].strip():errors.append('missing_'+field)
    if isinstance(atom.get('quote'),str) and atom['quote'] not in visible:errors.append('quote_not_visible')
    if atom.get('coverage') not in ('new','covered','uncertain'):errors.append('invalid_coverage')
    if atom.get('topic') not in TOPICS:errors.append('invalid_topic')
    if atom.get('risk') not in ('high','normal'):errors.append('invalid_risk')
    ids=atom.get('covered_by')
    if not isinstance(ids,list) or any(i not in known_ids for i in ids):errors.append('unknown_existing_question')
    if atom.get('coverage')=='covered' and not ids:errors.append('covered_without_question')
    if atom.get('coverage')=='new' and ids:errors.append('new_with_existing_question')
    return errors


def usage():
    raw=ROOT/'raw';count=len(list(raw.glob('*.request.json')));totals={};failures=0;completed=0
    for path in raw.glob('api-*.json'):
        if path.name.endswith('.request.json'):continue
        try:r=json.loads(path.read_text(encoding='utf-8'))
        except (json.JSONDecodeError,OSError):continue  # Still counted by its reserved receipt.
        completed+=1;failures+=not r.get('ok',False)
        for k,v in r.get('usage',{}).items():
            if isinstance(v,(int,float)):totals[k]=totals.get(k,0)+v
    return {'reserved_or_sent_requests':count,'failed_responses':failures,'pending_or_interrupted_requests':max(0,count-completed),'reported_usage':totals,
            'request_limit':400,'reported_token_limit':6000000}


def trailing_failures(rawdir):
    """Restart cannot reset the consecutive completed provider failures."""
    count=0
    paths=[p for p in rawdir.glob('api-*.json') if not p.name.endswith('.request.json')]
    for path in sorted(paths,key=lambda p:p.stat().st_mtime_ns,reverse=True):
        row=json.loads(path.read_text(encoding='utf-8'))
        if row.get('ok'):break
        count+=1
    return count


def request(prompt,stage,attempt=0):
    global _FAILURES,_RESTORED
    rawdir=ROOT/'raw';rawdir.mkdir(parents=True,exist_ok=True);api.ROOT=rawdir
    name='api-'+stage+'-'+hashlib.sha256(prompt.encode()).hexdigest()[:20]+f'-a{attempt}'
    cache=rawdir/(name+'.json');receipt=rawdir/(name+'.request.json')
    provenance={'raw':str(cache.relative_to(ROOT)).replace('\\','/'),
                'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'model_requested':api.MODEL}
    with _LOCK:
        if not _RESTORED:
            _FAILURES=trailing_failures(rawdir);_RESTORED=True
        lock_json(ROOT/'provider-model.json',{'model_requested':api.MODEL,'endpoint':'http://127.0.0.1:20128/v1/chat/completions','provider':'9router Antigravity'})
        if cache.exists():
            cached=json.loads(cache.read_text(encoding='utf-8'))
            if cached.get('model')!=api.MODEL:raise ValueError('Cached model changed')
            if not receipt.exists():raise ValueError('Cached request receipt missing')
            old=json.loads(receipt.read_text(encoding='utf-8'))
            if old['model']!=api.MODEL or old['prompt_sha256']!=provenance['prompt_sha256'] or old['prompt']!=prompt:raise ValueError('Cached request changed')
            return cached,provenance
        if (ROOT/'source-integrity-hold.json').exists():
            raise RuntimeError('STOP_SOURCE_INTEGRITY: frozen source/split requires a new corrected edition; cached evidence remains readable')
        if receipt.exists():return {'ok':False,'error':'interrupted_or_inflight_request','model':api.MODEL},provenance
        current=usage()
        if current['reserved_or_sent_requests']>=400 or current['reported_usage'].get('total_tokens',0)>=6000000:
            raise RuntimeError('STOP_BUDGET')
        if _FAILURES>=3:raise RuntimeError('STOP_PROVIDER: three consecutive failures')
        write(receipt,{'stage':stage,'attempt':attempt,'model':api.MODEL,'prompt':prompt,
                       'prompt_sha256':provenance['prompt_sha256'],'state':'reserved_before_send'})
    result=api.call(prompt,name,timeout_seconds=600)
    with _LOCK:
        _FAILURES=0 if result.get('ok') else _FAILURES+1
        write(ROOT/'usage.json',usage())
    return result,provenance


def probe():
    ROOT.mkdir(exist_ok=True)
    result,provenance=request('Return JSON {"ready":true}. Connectivity probe only; no legal task.','probe')
    write(ROOT/'provider-probe.json',{'ok':result.get('ok'),'model':api.MODEL,'seconds':result.get('seconds'),
                                     'error':result.get('error'),'provenance':provenance})
    print(json.dumps({'ok':result.get('ok'),'seconds':result.get('seconds'),'error':result.get('error')},ensure_ascii=False),flush=True)


if __name__=='__main__':probe()
