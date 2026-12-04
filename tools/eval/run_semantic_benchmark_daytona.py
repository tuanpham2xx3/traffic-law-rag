"""Fixed create-only staging for semantic input C/D offline retrieval."""
import json
import shlex
from pathlib import Path
from tools.deploy.daytona_fs import _client
from tools.eval.next_identity_retrieval import BASE,SANDBOX,MODEL_SHA,RETRIEVER_SHA,digest

ROOT=Path('reports/semantic-input-allocation-v1')
REMOTE=BASE+'/incoming/semantic-input-allocation-benchmark-v1'


def main():
    if (ROOT/'retrieval-request.json').exists():raise ValueError('immutable_request_no_retry')
    files={'corpus.jsonl':Path('reports/final-acceptance-next-v1/corpus/tt65-split-v1/corpus_v1_chunks.candidate.jsonl'),
      'dev.yaml':Path('reports/final-acceptance-next-v1/gold/dev.yaml'),
      'validation.yaml':Path('reports/final-acceptance-next-v1/gold/validation.yaml'),
      'plans.json':ROOT/'plans.json','aspect_allocation.py':Path('traffic_rag/runtime/aspect_allocation.py'),
      'aspect_evidence_reservation.py':Path('traffic_rag/runtime/aspect_evidence_reservation.py'),
      'semantic_query_proposals.py':Path('traffic_rag/runtime/semantic_query_proposals.py'),
      'query_aspects.py':Path('traffic_rag/runtime/query_aspects.py'),
      'benchmark_reranker_ab.py':Path('tools/eval/benchmark_reranker_ab.py'),
      'semantic_retrieval_benchmark.py':Path('tools/eval/semantic_retrieval_benchmark.py')}
    pins={n:digest(p.read_bytes()) for n,p in files.items()}
    if pins['corpus.jsonl']!='0b76514fd2987e6d5b085e8c1a6a3e025efd448e6b46295f6c9cc83069cf9f21':raise ValueError('corpus_pin')
    box=_client().get(SANDBOX)
    if box.process.exec('mkdir '+REMOTE,timeout=20).exit_code!=0:raise ValueError('remote_run_exists')
    for n,p in files.items():box.fs.upload_file(str(p.resolve()),REMOTE+'/'+n)
    checks={REMOTE+'/'+n:h for n,h in pins.items()}
    checks[BASE+'/models/legal-reranker-v2-int8/model-int8.onnx']=MODEL_SHA
    checks[BASE+'/app/current/traffic_rag/runtime/retriever.py']=RETRIEVER_SHA
    code='import hashlib;from pathlib import Path;checks='+repr(checks)+';assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in checks.items())'
    if box.process.exec('python3 -c '+shlex.quote(code),timeout=40).exit_code!=0:raise ValueError('remote_pin_failed')
    with (ROOT/'retrieval-request.json').open('x',encoding='utf-8') as f:
        json.dump({'remote_root':REMOTE,'input_pins':pins,'model_sha':MODEL_SHA,'retriever_sha':RETRIEVER_SHA,
          'provider_calls_in_retrieval':0,'serving_mutations':0,'retries':0},f,indent=2)
    argv=[BASE+'/venv/bin/python','-B',REMOTE+'/semantic_retrieval_benchmark.py','--gold',REMOTE+'/dev.yaml',
      REMOTE+'/validation.yaml','--chunks',REMOTE+'/corpus.jsonl','--model',BASE+'/models/legal-reranker-v2-int8/model-int8.onnx',
      '--plans',REMOTE+'/plans.json','--output',REMOTE+'/result.json','--sources',REMOTE+'/sources.json']
    print(json.dumps({'started':True,'planned_cases':90,'arms':3}),flush=True)
    result=box.process.exec('env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH='+BASE+'/app/current '+shlex.join(argv),timeout=1200)
    for line in str(result.result or '').splitlines():
        try:value=json.loads(line)
        except ValueError:continue
        if isinstance(value,dict) and set(value)=={'completed','total'}:print(json.dumps(value),flush=True)
    if result.exit_code!=0:
        print(json.dumps({'complete':False,'error':'semantic_retrieval_worker_failed'}));return 1
    for n in ('result.json','sources.json'):
        with (ROOT/n).open('xb') as f:f.write(box.fs.download_file(REMOTE+'/'+n))
    print(json.dumps({'complete':True,'serving_changes':0}));return 0


if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception:
        print(json.dumps({'complete':False,'error':'semantic_benchmark_transport_or_pin_failed'}));raise SystemExit(1)
