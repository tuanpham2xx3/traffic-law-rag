import json
import pytest
from tools.eval import answer_evidence_diagnosis as d


def setup_run(tmp_path,monkeypatch):
    base=tmp_path/'base';base.mkdir();root=tmp_path/'new'
    plan=tmp_path/'PLAN.md';plan.write_text('Frozen plan',encoding='utf-8')
    cases=[{'id':f'q{i}','question':'Xe máy thì sao?','trusted_context':[],
            'admitted_chunks':[{'chunk_id':'law','text':'SOURCE SECRET'}]} for i in range(90)]
    for name,payload in [('report.json',{'provider_output_pins':{}}),('contracts.json',cases),
                         ('drafts.json',{'secret':'DRAFT SECRET'})]:
        (base/name).write_text(json.dumps(payload),encoding='utf-8')
    monkeypatch.setattr(d,'BASE',base);monkeypatch.setattr(d,'ROOT',root);monkeypatch.setattr(d,'PLAN',plan)
    monkeypatch.setattr(d,'verify_baseline',lambda _:None)
    return root


def test_prepare_full90_extraction_never_sees_sources_or_drafts(tmp_path,monkeypatch):
    root=setup_run(tmp_path,monkeypatch);assert d.prepare()['extract_jobs']==90
    jobs=json.loads((root/'extract-jobs.json').read_text(encoding='utf-8'))
    assert len(jobs)==90 and all('SOURCE SECRET' not in j['prompt'] and 'DRAFT SECRET' not in j['prompt'] for j in jobs)
    assert json.loads((root/'manifest.json').read_text())['maximum_attempts']==179


def test_create_only_and_input_drift(tmp_path,monkeypatch):
    setup_run(tmp_path,monkeypatch);d.prepare()
    with pytest.raises(ValueError,match='immutable'):d.prepare()
    (d.BASE/'drafts.json').write_text('{}',encoding='utf-8')
    with pytest.raises(ValueError,match='drift'):d.verify()
