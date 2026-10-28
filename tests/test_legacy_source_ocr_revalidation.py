import json

import pytest

from tools.ops import run_legacy_source_ocr_revalidation as mod


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value),encoding='utf-8')


def checkpoint(tmp_path,gate='STOP_NOT_MET_LINE_PROTOCOL'):
    path=tmp_path/'remaining-image-review-v4/checkpoint.json'
    write(path,dict(gate=gate,reserved_requests=990,reserved_tokens=9895225,starting_reserved_requests=975,
                    starting_reserved_tokens=9745225,request_limit=1500,token_reservation_limit=15000000,
                    blocked_pages=[dict(doc_id='OLD',page=54)]))
    return path


def test_protocol_stop_carries_budget_and_blocked_pages_without_calls(tmp_path,monkeypatch):
    prior=checkpoint(tmp_path)
    selection=tmp_path/'selection/selection.json';write(selection,{})
    monkeypatch.setattr(mod,'load_selection',lambda *a:[{}]*37)
    monkeypatch.setattr(mod,'_json_request',lambda *a,**k:pytest.fail('API forbidden'))
    monkeypatch.setattr(mod.sqlite3,'connect',lambda *a,**k:pytest.fail('Credentials forbidden'))
    out=tmp_path/'new-output'
    result=mod.run(selection,mod.digest(selection),prior,mod.digest(prior),out)
    assert result['prior_gate']=='STOP_NOT_MET_LINE_PROTOCOL'
    assert result['prior_blocked_pages']==[dict(doc_id='OLD',page=54)]
    assert result['aggregate_gate']=='BLOCKED_PENDING_SOURCE_REVIEW'
    assert result['reserved_requests']==990 and result['reserved_tokens']==9895225
    assert result['train_admitted']==0 and not out.exists()


@pytest.mark.parametrize('gate',['RUNNING','STOP_PROVIDER_UNAVAILABLE_QUOTA_NOT_PROVEN','STOP_MODEL_IDENTITY','STOP_REVIEW_WAVE_BUDGET'])
def test_locked_prior_gates(tmp_path,gate):
    path=checkpoint(tmp_path,gate)
    with pytest.raises(ValueError,match='final protocol'):mod.prior_state(path,mod.digest(path))


def test_selection_exact_count_and_duplicate_gate(tmp_path,monkeypatch):
    path=tmp_path/'selection.json'
    calls=[];monkeypatch.setattr(mod,'verify_task',lambda t:calls.append(t))
    tasks=[dict(doc_id='D',page=p) for p in range(1,38)]
    write(path,dict(schema_version='legacy-ocr-revalidation-selection-v1',tasks=tasks))
    assert mod.load_selection(path,mod.digest(path))==tasks and len(calls)==37
    with pytest.raises(ValueError,match='hash'):mod.load_selection(path,'0'*64)
    tasks[-1]=tasks[0];write(path,dict(schema_version='legacy-ocr-revalidation-selection-v1',tasks=tasks))
    with pytest.raises(ValueError,match='Duplicate'):mod.load_selection(path,mod.digest(path))
    write(path,dict(schema_version='legacy-ocr-revalidation-selection-v1',tasks=[]))
    with pytest.raises(ValueError,match='37-page'):mod.load_selection(path,mod.digest(path))


def test_existing_output_fails_before_preflight(tmp_path,monkeypatch):
    out=tmp_path/'out';out.mkdir()
    monkeypatch.setattr(mod,'load_selection',lambda *a:pytest.fail('No preflight allowed'))
    with pytest.raises(ValueError):mod.run(tmp_path/'s','hash',tmp_path/'p','hash',out)


def test_source_hash_fails_before_pdf_render(tmp_path):
    path=tmp_path/'raw';path.write_bytes(b'changed')
    with pytest.raises(ValueError,match='hash mismatch'):
        mod.verify_task(dict(doc_id='D',page=1,source_pdf=str(path),source_sha256='0'*64))
