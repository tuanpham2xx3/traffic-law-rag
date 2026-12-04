import json
from pathlib import Path
import pytest
from tools.eval import per_claim_audit90 as tool


def setup_run(tmp_path,monkeypatch,gate=True):
    root=tmp_path/'audit90'
    inputs={}
    cases=[{'id':f'c{i}','question':'Câu hỏi','admitted_chunks':[{'chunk_id':'source','text':'Luật nguồn'}]} for i in range(90)]
    rows=[{'id':f'c{i}','draft':{'answer':'Luật nguồn.','citations':['source']}} for i in range(90)]
    for name,data in [('contracts',cases),('report',{'rows':rows}),('control',{'calibration_gate_passed':gate})]:
        p=tmp_path/(name+'.json');p.write_text(json.dumps(data),encoding='utf-8');inputs[name]=p
    (tmp_path/'AUDIT90_PROTOCOL.md').write_text('frozen',encoding='utf-8')
    monkeypatch.setattr(tool,'ROOT',root)
    monkeypatch.setattr(tool,'CONTRACTS',inputs['contracts'])
    monkeypatch.setattr(tool,'REPORT',inputs['report'])
    monkeypatch.setattr(tool,'CONTROL',inputs['control'])
    return root


def test_prepare_all90_no_gold_or_regeneration(tmp_path,monkeypatch):
    root=setup_run(tmp_path,monkeypatch)
    assert tool.prepare()=={'review_jobs':90,'unchanged_answers':90,'new_generation_calls':0}
    manifest=json.loads((root/'manifest.json').read_text())
    assert manifest['calls_max']==90 and not manifest['gold_in_prompts']
    with pytest.raises(ValueError,match='immutable_run_exists'):tool.prepare()


def test_calibration_failure_blocks_audit(tmp_path,monkeypatch):
    root=setup_run(tmp_path,monkeypatch,False)
    with pytest.raises(ValueError,match='calibration_failed'):tool.prepare()
    assert not root.exists()


def test_report_rejects_source_or_code_drift(tmp_path,monkeypatch):
    setup_run(tmp_path,monkeypatch);tool.prepare()
    tool.CONTRACTS.write_text('[]',encoding='utf-8')
    with pytest.raises(ValueError,match='frozen_input_drift'):tool.report()
