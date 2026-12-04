import hashlib
import json

import pytest
from tools.eval import aspect_input_shadow as module


def setup(monkeypatch,tmp_path):
    cases=[{'id':str(i),'question':'Câu hỏi '+str(i),'required_facts':['SECRET GOLD'],
            'relevant_chunk_ids':['SECRET TARGET']} for i in range(90)]
    gold=tmp_path/'gold';gold.mkdir()
    for n in ('dev.yaml','validation.yaml'): (gold/n).write_text('test',encoding='utf-8')
    monkeypatch.setattr(module,'GOLD',gold)
    monkeypatch.setattr(module,'load_cases',lambda _:cases)
    root=tmp_path/'run';module.prepare(root)
    return root


def test_prepare_is_query_only_and_create_only(monkeypatch,tmp_path):
    root=setup(monkeypatch,tmp_path)
    assert len(module.read(root/'jobs.json'))==90
    assert len(module.read(root/'sentinel-jobs.json'))==10
    assert len(module.read(root/'remaining-jobs.json'))==80
    assert 'SECRET GOLD' not in (root/'jobs.json').read_text(encoding='utf-8')
    assert 'SECRET TARGET' not in (root/'inputs.json').read_text(encoding='utf-8')
    with pytest.raises(ValueError): module.prepare(root)


def test_missing_calls_count_as_original_fallback(monkeypatch,tmp_path):
    root=setup(monkeypatch,tmp_path)
    module.write(root,'sentinel-results.json',{'results':[]})
    report=module.evaluate(root,sentinel_only=True)
    assert report['planned_queries']==10 and report['valid']==0
    assert report['fallback_original']==10 and report['sentinel_gate_pass'] is False


def test_exact_valid_sentinel_and_prompt_pin(monkeypatch,tmp_path):
    root=setup(monkeypatch,tmp_path)
    jobs=module.read(root/'sentinel-jobs.json')
    inputs={c['id']:c for c in module.read(root/'inputs.json')}
    rows=[{'id':j['id'],'ok':True,'prompt_sha256':hashlib.sha256(j['prompt'].encode()).hexdigest(),
           'response':{'aspects':[{'id':'a1','origin_quote':inputs[j['id']]['question']}]}} for j in jobs]
    rows[0]['prompt_sha256']='wrong'
    module.write(root,'sentinel-results.json',{'results':rows})
    report=module.evaluate(root,sentinel_only=True)
    assert report['valid']==9 and report['fallback_original']==1
    assert report['sentinel_gate_pass'] is True and report['semantic_coverage_verified'] is False


def test_duplicate_results_not_hidden(monkeypatch,tmp_path):
    root=setup(monkeypatch,tmp_path)
    jid=module.read(root/'sentinel-jobs.json')[0]['id']
    module.write(root,'sentinel-results.json',{'results':[{'id':jid},{'id':jid}]})
    with pytest.raises(ValueError): module.evaluate(root,sentinel_only=True)
