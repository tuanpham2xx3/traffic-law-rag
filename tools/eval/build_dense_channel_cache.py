"""Create-only prefreeze then fresh offline E5 passage/query encoding. No serving."""
import argparse
import hashlib
from importlib import metadata
import json
from pathlib import Path
import platform
import threading
import time

import numpy as np
import yaml

from traffic_eval.retrieval.embedding_vector_ablation import format_e5_passage_text,format_e5_query_text

MODEL_REL='.cache/huggingface/models--intfloat--multilingual-e5-base/snapshots/d128750597153bb5987e10b1c3493a34e5a4502a'
WEIGHT_SHA='a18a44fad1d0b46ded15928144138cff1135d5cc8233bdd90be5f18822de09a7'
DIMENSION=768
CORPUS='reports/final-acceptance-next-v1/corpus/tt65-split-v1/corpus_v1_chunks.candidate.jsonl'
FIXTURE='reports/final-acceptance-next-v1/gold/live-gold-cases.expanded-v83.locator-edition-v1.json'
PROTOCOL='reports/dense-channel-allocation-v1/PROTOCOL.md'
BASE_PINS={CORPUS:'0b76514fd2987e6d5b085e8c1a6a3e025efd448e6b46295f6c9cc83069cf9f21',
    FIXTURE:'edf5ee7722d1ec14accf4197b689961ee53cc2adff288f542a2898fa4e3465c9',
    'reports/final-acceptance-next-v1/gold/dev.yaml':'881fa38cdbb55bbd3c7a45e1d3c9ac44b1ee1bfdbc31781c10641b2f55a82cea',
    'reports/final-acceptance-next-v1/gold/validation.yaml':'deec90742469b56a0e0ff89d0aa8d5bcc1bab4a36117a587d97a12455a824569'}
CODE=[Path(__file__),Path('traffic_eval/retrieval/embedding_vector_ablation.py'),
    Path('traffic_corpus/chunking/bm25.py')]


def digest(text):return hashlib.sha256(text.encode('utf-8')).hexdigest()


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def read(path):return json.loads(path.read_text(encoding='utf-8'))


def write(path,data):
    with path.open('x',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,indent=2)


def versions():
    result={'python':platform.python_version()}
    for name in ('numpy','torch','sentence-transformers','transformers','PyYAML'):
        try:result[name]=metadata.version(name)
        except metadata.PackageNotFoundError:result[name]=None
    return result


def formatted(root):
    chunks=[json.loads(l) for l in (root/CORPUS).read_text(encoding='utf-8').splitlines() if l.strip()]
    inputs=read(root/FIXTURE)['cases']
    if len(chunks)!=5613 or len({r['chunk_id'] for r in chunks})!=5613:raise ValueError('passage_inventory')
    if len(inputs)!=90 or len({r['id'] for r in inputs})!=90:raise ValueError('query_inventory')
    if any(not isinstance(r.get('text'),str) or not r['text'].strip() for r in chunks):raise ValueError('source_body_schema')
    if any(not isinstance(r.get('question'),str) or not r['question'].strip() for r in inputs):raise ValueError('query_schema')
    # Labels/answers are never formatted or encoded. Verify only allowlisted
    # question identity/text/date against the two pinned original-split editions.
    gold=[]
    for name in ('dev.yaml','validation.yaml'):
        document=yaml.safe_load((root/'reports/final-acceptance-next-v1/gold'/name).read_bytes())
        gold.extend({k:c.get(k) for k in ('id','question','as_of_date')} for c in document['cases'])
    qfields=lambda rows:{r['id']:{k:r.get(k) for k in ('id','question','as_of_date')} for r in rows}
    if len(gold)!=90 or len(qfields(gold))!=90 or qfields(gold)!=qfields(inputs):raise ValueError('gold_question_identity_drift')
    passages=[format_e5_passage_text(c) for c in chunks]
    queries=[format_e5_query_text(c['question']) for c in inputs]
    rows=[{'chunk_id':c['chunk_id'],'body_sha256':digest(c['text']),'passage_sha256':digest(p)} for c,p in zip(chunks,passages)]
    qrows=[{'id':c['id'],'question':c['question'],'as_of_date':c.get('as_of_date'),
        'question_sha256':digest(c['question']),'input_sha256':digest(q)} for c,q in zip(inputs,queries)]
    return passages,queries,rows,qrows


def prepare(root,destination):
    root=root.resolve()
    if destination.exists():raise ValueError('immutable_cache_exists')
    for name,pin in BASE_PINS.items():
        if sha(root/name)!=pin:raise ValueError('source_hash_drift')
    model=root/MODEL_REL
    if sha(model/'model.safetensors')!=WEIGHT_SHA:raise ValueError('model_weight_drift')
    for name in ('config.json','tokenizer.json','tokenizer_config.json','sentencepiece.bpe.model',
        'special_tokens_map.json','modules.json','sentence_bert_config.json','1_Pooling/config.json'):
        if not (model/name).is_file():raise ValueError('incomplete_local_snapshot')
    if read(model/'config.json').get('hidden_size')!=DIMENSION:raise ValueError('model_dimension')
    _,_,rows,qrows=formatted(root)
    pins={str((root/name).resolve()):pin for name,pin in BASE_PINS.items()}
    pins[str((root/PROTOCOL).resolve())]=sha(root/PROTOCOL)
    model_pins={str(p.resolve()):sha(p) for p in model.rglob('*') if p.is_file()}
    manifest={'version':'fresh-e5-cache-preencode-v1','shadow_only':True,'promoted':False,'provider_calls':0,
        'source_root':str(root),'input_pins':pins,'model_pins':model_pins,
        'code_pins':{str(p.resolve()):sha(p) for p in CODE},'environment_versions':versions(),
        'model_directory':str(model.resolve()),'model_revision':'d128750597153bb5987e10b1c3493a34e5a4502a',
        'dimension':DIMENSION,'max_seq_length':512,'query_prefix':'query: ','passage_prefix':'passage: ',
        'dtype':'float32','normalize_embeddings':True,'passage_rows':rows,'query_rows':qrows,
        'old_vector_reuse':False,'labels_used_for_encoding':False}
    destination.mkdir(parents=True)
    write(destination/'preencode-manifest.json',manifest)
    return {'passages':len(rows),'queries':len(qrows),'preencode_manifest_sha256':sha(destination/'preencode-manifest.json')}


def verify(destination,expected_manifest_sha256):
    if sha(destination/'preencode-manifest.json')!=expected_manifest_sha256:raise ValueError('preencode_manifest_drift')
    m=read(destination/'preencode-manifest.json')
    for group in ('input_pins','model_pins','code_pins'):
        if any(sha(Path(p))!=h for p,h in m[group].items()):raise ValueError(group+'_drift')
    if versions()!=m['environment_versions']:raise ValueError('environment_drift')
    formatted_inputs=formatted(Path(m['source_root']))
    if formatted_inputs[2]!=m['passage_rows'] or formatted_inputs[3]!=m['query_rows']:raise ValueError('formatted_input_drift')
    return m,formatted_inputs


def checked_vectors(values,count):
    matrix=np.asarray(values,dtype=np.float32)
    if matrix.shape!=(count,DIMENSION):raise ValueError('vector_shape')
    if not np.isfinite(matrix).all():raise ValueError('nonfinite_vectors')
    norms=np.linalg.norm(matrix,axis=1)
    if not np.all(np.abs(norms-1.0)<=1e-3):raise ValueError('nonunit_vectors')
    return matrix


class SampledRss:
    def __init__(self):
        self.peak=None;self.stop=threading.Event();self.thread=None
        try:
            import psutil
            self.process=psutil.Process()
        except ImportError:self.process=None
    def sample(self):
        if self.process is not None:
            value=self.process.memory_info().rss;self.peak=max(self.peak or 0,value)
    def start(self):
        self.sample()
        if self.process is None:return
        def loop():
            while not self.stop.wait(.05):self.sample()
        self.thread=threading.Thread(target=loop,daemon=True);self.thread.start()
    def close(self):
        self.stop.set()
        if self.thread:self.thread.join()
        self.sample()


def truncation(model,texts):
    tokenizer=getattr(model,'tokenizer',None)
    if tokenizer is None:return {'measured':False,'truncated_inputs':None,'max_tokens':None}
    lengths=[len(tokenizer(t,add_special_tokens=True,truncation=False,return_attention_mask=False,verbose=False)['input_ids']) for t in texts]
    return {'measured':True,'truncated_inputs':sum(n>512 for n in lengths),'max_tokens':max(lengths),'input_count':len(lengths)}


def encode(destination,expected_manifest_sha256,device='cpu',batch_size=4,model_factory=None):
    if device not in ('cpu','cuda') or type(batch_size) is not int or batch_size!=4:raise ValueError('frozen_device_batch_policy')
    outputs=('passage-vectors.npy','query-vectors.npy','build-manifest.json')
    if any((destination/n).exists() for n in outputs):raise ValueError('immutable_encoding_outputs')
    m,(passages,queries,_,_)=verify(destination,expected_manifest_sha256)
    if model_factory is None:
        if device=='cuda':
            import torch
            if not torch.cuda.is_available():raise ValueError('cuda_unavailable_no_fallback')
        from sentence_transformers import SentenceTransformer
        model_factory=SentenceTransformer
    rss=SampledRss();rss.start();started=time.perf_counter()
    try:
        model=model_factory(m['model_directory'],local_files_only=True,trust_remote_code=False,device=device)
        model.max_seq_length=512
        trunc={'passages':truncation(model,passages),'queries':truncation(model,queries)}
        begin=time.perf_counter()
        p=checked_vectors(model.encode(passages,batch_size=4,normalize_embeddings=True,convert_to_numpy=True,
            show_progress_bar=True),5613)
        passage_ms=(time.perf_counter()-begin)*1000
        begin=time.perf_counter()
        q=checked_vectors(model.encode(queries,batch_size=4,normalize_embeddings=True,convert_to_numpy=True,
            show_progress_bar=True),90)
        query_ms=(time.perf_counter()-begin)*1000
        # Drift during model load/tokenization/inference must not publish vectors.
        verify(destination,expected_manifest_sha256)
    finally:rss.close()
    for name,matrix in (('passage-vectors.npy',p),('query-vectors.npy',q)):
        with (destination/name).open('xb') as f:np.save(f,matrix,allow_pickle=False)
    report={'version':'fresh-e5-cache-build-v1','shadow_only':True,'promoted':False,'provider_calls':0,
        'preencode_manifest_sha256':expected_manifest_sha256,'dimension':DIMENSION,'passage_count':5613,'query_count':90,
        'device':device,'batch_size':4,'encoding_processes':1,'local_files_only':True,'old_vector_reuse':False,
        'output_pins':{n:sha(destination/n) for n in outputs[:2]},'source_manifest':'preencode-manifest.json',
        'passage_encode_ms':passage_ms,'query_batch_encode_ms':query_ms,'total_build_ms':(time.perf_counter()-started)*1000,
        'rss_peak_sampled_bytes':rss.peak,'rss_scope':'whole process sampled every50ms incl model/tokenization/encoding; not guaranteed instantaneous peak',
        'truncation':trunc,'latency_scope':'offline batch build; query_batch_encode_ms/90 is NOT live single-query P95',
        'semantic_relevance_verified':False,'legal_validity_verified':False}
    write(destination/'build-manifest.json',report)
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',choices=['prepare','encode'])
    p.add_argument('--root',type=Path,default=Path.cwd())
    p.add_argument('--destination',type=Path,default=Path('reports/dense-channel-allocation-v1/cache-v1'))
    p.add_argument('--manifest-sha256');p.add_argument('--device',choices=['cpu','cuda'],default='cpu')
    p.add_argument('--batch-size',type=int,default=4);a=p.parse_args()
    if a.stage=='encode' and not a.manifest_sha256:p.error('encode requires independently frozen --manifest-sha256')
    result=prepare(a.root,a.destination) if a.stage=='prepare' else encode(a.destination,a.manifest_sha256,a.device,a.batch_size)
    print(json.dumps(result,ensure_ascii=False))
