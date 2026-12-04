import json
from pathlib import Path

import numpy as np
import pytest

from tools.eval import build_dense_channel_cache as mod


def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')


@pytest.fixture
def inputs(tmp_path,monkeypatch):
    root=tmp_path/'source';root.mkdir()
    chunks=[{'chunk_id':f'c{i}','text':f'Body {i}.','enriched_text':f'Enriched {i}.',
        'heading_chain':['Heading'],'article_path':{'article':'Điều 1'}} for i in range(5613)]
    p=root/mod.CORPUS;p.parent.mkdir(parents=True)
    p.write_text('\n'.join(json.dumps(r,ensure_ascii=False) for r in chunks),encoding='utf-8')
    questions=[{'id':f'q{i}','question':f'Question {i}?','as_of_date':'2026-06-24',
        'expected_answer':'GOLD_ANSWER','relevant_chunk_ids':['GOLD_TARGET']} for i in range(90)]
    save(root/mod.FIXTURE,{'cases':questions})
    for n,subset in zip(list(mod.BASE_PINS)[2:],(questions[:45],questions[45:])):
        save(root/n,{'cases':subset})
    path=root/mod.PROTOCOL;path.parent.mkdir(parents=True);path.write_text('Frozen protocol test.')
    model=root/mod.MODEL_REL
    for n in ('model.safetensors','config.json','tokenizer.json','tokenizer_config.json',
        'sentencepiece.bpe.model','special_tokens_map.json','modules.json','sentence_bert_config.json','1_Pooling/config.json'):
        save(model/n,{'hidden_size':768} if n=='config.json' else {'test':n})
    monkeypatch.setattr(mod,'WEIGHT_SHA',mod.sha(model/'model.safetensors'))
    monkeypatch.setattr(mod,'BASE_PINS',{n:mod.sha(root/n) for n in mod.BASE_PINS})
    calls=[]
    class FakeModel:
        def __init__(self,*args,**kwargs):calls.append(('load',args,kwargs))
        def tokenizer(self,text,**kwargs):
            calls.append(('tokenize',text,kwargs))
            return {'input_ids':list(range(513 if text.startswith('passage:') else 9))}
        def encode(self,texts,**kwargs):
            calls.append(('encode',list(texts),kwargs))
            matrix=np.zeros((len(texts),768),dtype=np.float32);matrix[:,0]=1
            return matrix
    return root,tmp_path/'cache',chunks,questions,FakeModel,calls


def prepared(inputs):
    root,dest,*_=inputs
    result=mod.prepare(root,dest)
    return result['preencode_manifest_sha256']


def test_prepare_freezes_full_input_model_code_hashes_before_any_encoding(inputs):
    root,dest,chunks,questions,_,calls=inputs
    pin=prepared(inputs);m=mod.read(dest/'preencode-manifest.json')
    assert mod.sha(dest/'preencode-manifest.json')==pin and calls==[]
    assert len(m['passage_rows'])==5613 and len(m['query_rows'])==90
    assert len(m['model_pins'])==9 and m['provider_calls']==0 and m['old_vector_reuse'] is False
    assert all(set(r)=={'id','question','as_of_date','question_sha256','input_sha256'} for r in m['query_rows'])
    assert 'GOLD_' not in repr(m['query_rows'])
    assert m['passage_rows'][0]['body_sha256']==mod.digest(chunks[0]['text'])
    assert m['passage_rows'][0]['passage_sha256']==mod.digest(mod.format_e5_passage_text(chunks[0]))
    assert m['query_rows'][0]['input_sha256']==mod.digest('query: '+questions[0]['question'])
    with pytest.raises(ValueError,match='immutable_cache'):mod.prepare(root,dest)


def test_full_fresh_matrix_and_original_queries_offline_local_only(inputs):
    root,dest,_,questions,factory,calls=inputs;pin=prepared(inputs)
    result=mod.encode(dest,pin,model_factory=factory)
    assert calls[0][2]=={'local_files_only':True,'trust_remote_code':False,'device':'cpu'}
    enc=[c for c in calls if c[0]=='encode']
    assert [len(c[1]) for c in enc]==[5613,90]
    assert enc[1][1]==['query: '+c['question'] for c in questions]
    assert all(c[2]=={'batch_size':4,'normalize_embeddings':True,'convert_to_numpy':True,'show_progress_bar':True} for c in enc)
    assert np.load(dest/'passage-vectors.npy',allow_pickle=False).shape==(5613,768)
    assert np.load(dest/'query-vectors.npy',allow_pickle=False).dtype==np.float32
    assert result['truncation']['passages']=={'measured':True,'truncated_inputs':5613,'max_tokens':513,'input_count':5613}
    assert result['truncation']['queries']['truncated_inputs']==0 and result['query_batch_encode_ms']>=0
    assert all(mod.sha(dest/n)==h for n,h in result['output_pins'].items())
    assert result['promoted'] is False and result['encoding_processes']==1
    with pytest.raises(ValueError,match='immutable_encoding'):mod.encode(dest,pin,model_factory=factory)


@pytest.mark.parametrize('where',['protocol','model','corpus','manifest'])
def test_hash_drift_rejected_before_model_load(inputs,where):
    root,dest,_,_,factory,calls=inputs;pin=prepared(inputs)
    p={'protocol':root/mod.PROTOCOL,'model':root/mod.MODEL_REL/'tokenizer.json',
        'corpus':root/mod.CORPUS,'manifest':dest/'preencode-manifest.json'}[where]
    p.write_text('drift')
    with pytest.raises(ValueError,match='drift'):mod.encode(dest,pin,model_factory=factory)
    assert calls==[] and not (dest/'passage-vectors.npy').exists()


@pytest.mark.parametrize('kind',['shape','nan','inf','zero','nonunit'])
def test_invalid_vectors_never_publish_outputs(inputs,kind):
    _,dest,_,_,factory,calls=inputs;pin=prepared(inputs)
    class Bad(factory):
        def encode(self,texts,**kwargs):
            values=np.zeros((len(texts),767 if kind=='shape' else 768),dtype=np.float32)
            values[:,0]={'nan':np.nan,'inf':np.inf,'zero':0,'nonunit':2,'shape':1}[kind]
            return values
    with pytest.raises(ValueError,match='vector_shape|nonfinite|nonunit'):mod.encode(dest,pin,model_factory=Bad)
    assert not any((dest/n).exists() for n in ('passage-vectors.npy','query-vectors.npy','build-manifest.json'))


def test_mid_encode_source_change_is_not_published(inputs):
    root,dest,_,_,factory,calls=inputs;pin=prepared(inputs)
    class Drift(factory):
        def encode(self,texts,**kwargs):
            (root/mod.PROTOCOL).write_text('drift during inference')
            return super().encode(texts,**kwargs)
    with pytest.raises(ValueError,match='input_pins_drift'):mod.encode(dest,pin,model_factory=Drift)
    assert not (dest/'build-manifest.json').exists() and not (dest/'passage-vectors.npy').exists()


@pytest.mark.parametrize('inventory',['chunks','queries'])
def test_duplicate_ids_rejected_before_cache_creation(inputs,inventory,monkeypatch):
    root,dest,chunks,questions,_,_=inputs
    if inventory=='chunks':
        chunks[-1]['chunk_id']=chunks[0]['chunk_id']
        (root/mod.CORPUS).write_text('\n'.join(json.dumps(r) for r in chunks),encoding='utf-8');name=mod.CORPUS
    else:
        questions[-1]['id']=questions[0]['id'];save(root/mod.FIXTURE,{'cases':questions});name=mod.FIXTURE
    monkeypatch.setattr(mod,'BASE_PINS',{**mod.BASE_PINS,name:mod.sha(root/name)})
    with pytest.raises(ValueError,match='inventory'):mod.prepare(root,dest)
    assert not dest.exists()


def test_wrong_batch_or_device_never_invokes_model(inputs):
    _,dest,_,_,factory,calls=inputs;pin=prepared(inputs)
    for device,batch in [('cpu',8),('other',4),('cpu',True)]:
        with pytest.raises(ValueError,match='frozen_device_batch'):mod.encode(dest,pin,device,batch,model_factory=factory)
    assert calls==[]


def test_absent_tokenizer_is_explicitly_unknown_not_zero(inputs):
    _,dest,_,_,factory,_=inputs;pin=prepared(inputs)
    class NoTokenizer(factory):tokenizer=None
    result=mod.encode(dest,pin,model_factory=NoTokenizer)
    assert result['truncation']['passages']=={'measured':False,'truncated_inputs':None,'max_tokens':None}


def test_gold_question_date_mismatch_blocks_before_encoding(inputs,monkeypatch):
    root,dest,_,questions,_,calls=inputs
    name='reports/final-acceptance-next-v1/gold/dev.yaml'
    changed=json.loads((root/name).read_text(encoding='utf-8'))
    changed['cases'][0]['as_of_date']='2025-01-01';save(root/name,changed)
    monkeypatch.setattr(mod,'BASE_PINS',{**mod.BASE_PINS,name:mod.sha(root/name)})
    with pytest.raises(ValueError,match='gold_question_identity_drift'):mod.prepare(root,dest)
    assert calls==[] and not dest.exists()
