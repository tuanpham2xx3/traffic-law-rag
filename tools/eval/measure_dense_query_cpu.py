"""Create-only first30 original-question CPU profile, not live VPS/load latency."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from tools.eval import build_dense_channel_cache as builder

VERSION='dense-original-query-cpu-profile-v1'


def cache_verify(cache,preencode_sha):
    m,formatted=builder.verify(cache,preencode_sha)
    build=builder.read(cache/'build-manifest.json')
    if build.get('version')!='fresh-e5-cache-build-v1' or build.get('preencode_manifest_sha256')!=preencode_sha:
        raise ValueError('build_manifest_identity')
    if build.get('old_vector_reuse') is not False or build.get('passage_count')!=5613 or build.get('query_count')!=90:
        raise ValueError('fresh_cache_inventory')
    if set(build['output_pins'])!={'passage-vectors.npy','query-vectors.npy'}:
        raise ValueError('cache_output_identity')
    for name,pin in build['output_pins'].items():
        if builder.sha(cache/name)!=pin:raise ValueError('cache_vector_drift')
    builder.checked_vectors(np.load(cache/'passage-vectors.npy',allow_pickle=False),5613)
    builder.checked_vectors(np.load(cache/'query-vectors.npy',allow_pickle=False),90)
    return m,formatted


def prepare(cache,destination):
    if destination.exists():raise ValueError('immutable_profile_exists')
    cache=cache.resolve();pre=builder.sha(cache/'preencode-manifest.json')
    m,formatted=cache_verify(cache,pre)
    selected=m['query_rows'][:30]
    if len(selected)!=30 or len({r['id'] for r in selected})!=30:raise ValueError('first30_inventory')
    inputs=formatted[1][:30]
    if any(builder.digest(text)!=row['input_sha256'] for text,row in zip(inputs,selected)):
        raise ValueError('query_format_drift')
    request={'version':VERSION,'shadow_only':True,'promoted':False,'provider_calls':0,
        'cache_directory':str(cache),'preencode_manifest_sha256':pre,
        'input_pins':{str(cache/n):builder.sha(cache/n) for n in
            ('preencode-manifest.json','build-manifest.json','passage-vectors.npy','query-vectors.npy')},
        'code_pins':{str(p.resolve()):builder.sha(p) for p in (Path(__file__),Path(builder.__file__))},
        'model_pins':m['model_pins'],'device':'cpu','torch_threads':4,'torch_interop_threads':1,
        'warmup':{'id':selected[0]['id'],'count':1},'single_query_count':30,'retry_count':0,
        'selection_rule':'FIRST30 in frozen preencode query order; no outcome or Gold selection.',
        'query_rows':selected,'formatted_queries':inputs,
        'limits':['Local4-thread CPU is not actual Daytona4-vCPU throughput or concurrent-user load.',
            'One warmup plus30 sequential single queries; no FE/BE/network/retrieval/rerank/provider latency.',
            'No equivalence, legal support, applicability, answer quality or serving promotion claim.']}
    destination.mkdir(parents=True)
    builder.write(destination/'measurement-request.json',request)
    return {'measurement_request_sha256':builder.sha(destination/'measurement-request.json'),'planned_single_queries':30}


def request_verify(destination,request_sha):
    if builder.sha(destination/'measurement-request.json')!=request_sha:raise ValueError('measurement_request_drift')
    r=builder.read(destination/'measurement-request.json')
    if r.get('version')!=VERSION or (r['device'],r['torch_threads'],r['torch_interop_threads'],r['single_query_count'],r['retry_count'])!=('cpu',4,1,30,0):
        raise ValueError('measurement_policy_drift')
    for group in ('input_pins','code_pins','model_pins'):
        if any(builder.sha(Path(p))!=h for p,h in r[group].items()):raise ValueError(group+'_drift')
    m,formatted=cache_verify(Path(r['cache_directory']),r['preencode_manifest_sha256'])
    if r['query_rows']!=m['query_rows'][:30] or r['formatted_queries']!=formatted[1][:30]:
        raise ValueError('first30_query_identity_drift')
    if r['warmup']!={'id':r['query_rows'][0]['id'],'count':1}:raise ValueError('warmup_policy_drift')
    return r,m


def measure(destination,request_sha,model_factory=None):
    outputs=('single-query-vectors.npy','measurement-report.json')
    if any((destination/n).exists() for n in outputs):raise ValueError('immutable_measurement_outputs')
    r,m=request_verify(destination,request_sha)
    rss=builder.SampledRss();rss.start();started=time.perf_counter()
    rows=[];vectors=[]
    try:
        import torch
        torch.set_num_threads(4);torch.set_num_interop_threads(1)
        if torch.get_num_threads()!=4 or torch.get_num_interop_threads()!=1:raise ValueError('torch_thread_policy')
        if model_factory is None:
            from sentence_transformers import SentenceTransformer
            model_factory=SentenceTransformer
        model=model_factory(m['model_directory'],device='cpu',local_files_only=True,trust_remote_code=False)
        model.max_seq_length=512
        kwargs={'batch_size':1,'normalize_embeddings':True,'convert_to_numpy':True,'show_progress_bar':False}
        warm=time.perf_counter()
        builder.checked_vectors(model.encode([r['formatted_queries'][0]],**kwargs),1)
        warmup_ms=(time.perf_counter()-warm)*1000
        for row,text in zip(r['query_rows'],r['formatted_queries']):
            begin=time.perf_counter()
            vector=builder.checked_vectors(model.encode([text],**kwargs),1)
            elapsed=(time.perf_counter()-begin)*1000
            vectors.append(vector[0])
            rows.append({'id':row['id'],'question_sha256':row['question_sha256'],
                'input_sha256':row['input_sha256'],'elapsed_ms':elapsed,
                'vector_sha256':hashlib.sha256(vector.tobytes()).hexdigest()})
        request_verify(destination,request_sha)
    finally:rss.close()
    matrix=builder.checked_vectors(vectors,30)
    with (destination/'single-query-vectors.npy').open('xb') as f:np.save(f,matrix,allow_pickle=False)
    timings=[r['elapsed_ms'] for r in rows]
    report={'version':VERSION,'shadow_only':True,'promoted':False,'provider_calls':0,
        'measurement_request_sha256':request_sha,'device':'cpu','torch_threads':4,'torch_interop_threads':1,
        'single_query_count':30,'warmup_count':1,'warmup_elapsed_ms':warmup_ms,'retry_count':0,
        'total_elapsed_ms':(time.perf_counter()-started)*1000,'p50_ms':float(np.percentile(timings,50)),
        'p95_ms':float(np.percentile(timings,95)),'rss_peak_sampled_bytes':rss.peak,
        'rss_scope':'whole measurement process sampled50ms incl torch/model/warmup/sequential encodes; not guaranteed instantaneous peak',
        'latency_scope':'local warm sequential single-query CPU encode+vector contract; excludes network/BE/FE/retrieval/rerank',
        'actual_daytona_throughput_measured':False,'concurrency_measured':False,
        'output_pins':{'single-query-vectors.npy':builder.sha(destination/'single-query-vectors.npy')},
        'limits':r['limits'],'rows':rows}
    builder.write(destination/'measurement-report.json',report)
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',choices=['prepare','measure'])
    p.add_argument('--cache',type=Path,default=Path('reports/dense-channel-allocation-v1/cache-v1'))
    p.add_argument('--destination',type=Path,default=Path('reports/dense-channel-allocation-v1/cpu-query-profile-v1'))
    p.add_argument('--request-sha256');a=p.parse_args()
    if a.stage=='measure' and not a.request_sha256:p.error('measure requires independently frozen --request-sha256')
    report=prepare(a.cache,a.destination) if a.stage=='prepare' else measure(a.destination,a.request_sha256)
    print(json.dumps(report,ensure_ascii=False))
