import hashlib
import json

import fitz
import pytest

from tools.ops.run_remaining_source_ocr_wave import build_tasks, provider_failure, resume_budget, cached_review


def setup_sources(tmp_path):
    ledger=tmp_path/'discovery'/'source-ledger.json'; ledger.parent.mkdir()
    runs=tmp_path/'runs'; sources=[]
    for index in range(13):
        pdf=ledger.parent/'raw'/f'{index}.pdf'; pdf.parent.mkdir(exist_ok=True)
        doc=fitz.open(); doc.new_page(); doc.save(pdf); doc.close()
        sha=hashlib.sha256(pdf.read_bytes()).hexdigest()
        sources.append({'attachments':[{'relative_path':f'raw/{index}.pdf','sha256':sha}]})
        run=runs/f'run{index}'; raw=run/'raw_candidates'/f'doc{index}'; raw.mkdir(parents=True)
        (raw/'0001.json').write_text(json.dumps(dict(doc_id=f'doc{index}',page=1,text='OCR')))
        (run/'run_manifest.json').write_text(json.dumps(dict(status='complete',documents=[dict(doc_id=f'doc{index}',source_sha256=sha,pages=1,reviewed_pages=0)])))
    ledger.write_text(json.dumps(dict(physical_pdf_count=13,sources=sources)))
    unrelated=runs/'unrelated'; unrelated.mkdir(); (unrelated/'run_manifest.json').write_text(json.dumps(dict(status='complete',documents=[dict(source_sha256='unrelated')])))
    return ledger,runs


def test_exact_ledger_selection(tmp_path):
    ledger,runs=setup_sources(tmp_path)
    tasks=build_tasks(ledger,runs)
    assert len(tasks)==13
    assert {t['doc_id'] for t in tasks}=={f'doc{i}' for i in range(13)}
    assert all(t['raw_sha256'] and t['manifest_sha256'] and t['ledger_sha256'] for t in tasks)


@pytest.mark.parametrize('change',['pdf','doc','bool','missing','duplicate','escape'])
def test_bad_source_binding(tmp_path,change):
    ledger,runs=setup_sources(tmp_path); raw=runs/'run0/raw_candidates/doc0/0001.json'
    if change=='pdf': (ledger.parent/'raw/0.pdf').write_bytes(b'changed')
    elif change=='missing': raw.unlink()
    elif change=='duplicate': raw.with_name('duplicate.json').write_bytes(raw.read_bytes())
    elif change=='escape':
        data=json.loads(ledger.read_text()); data['sources'][0]['attachments'][0]['relative_path']='../outside.pdf'; ledger.write_text(json.dumps(data))
    else:
        data=json.loads(raw.read_text()); data['doc_id' if change=='doc' else 'page']='wrong' if change=='doc' else True; raw.write_text(json.dumps(data))
    with pytest.raises(ValueError): build_tasks(ledger,runs)


def test_provider_circuit_classification():
    import urllib.error
    assert provider_failure(TimeoutError())
    assert provider_failure(urllib.error.HTTPError('local',429,'',{},None))
    assert not provider_failure(ValueError('invalid protocol'))


def test_resume_budget_preserves_snapshot_and_pending(tmp_path):
    prior=dict(reserved_requests=300,reserved_tokens=2990000,provider_consecutive_errors=2)
    folder=tmp_path/'doc/p0001'; folder.mkdir(parents=True)
    (folder/'attempt-1.request.json').write_text('{}')
    result=resume_budget(tmp_path,prior)
    assert result['reserved_requests']==300 and result['reserved_tokens']==2990000
    assert result['provider_consecutive_errors']==2
    assert result['pending_receipt_calls']==1


def test_cache_revalidates_packet_and_binding(tmp_path):
    from traffic_corpus.ingestion.line_ocr_review import make_packet
    p=make_packet('doc',1,'text',b'png','a'*64)
    task=dict(doc_id='doc',page=1,source_sha256='a'*64,raw_sha256='b'*64)
    folder=tmp_path/'doc/p0001'; folder.mkdir(parents=True)
    for name,data in [('source-binding.json',task),('source-packet.json',p),('attempt-1.response.json',dict(model='gemini-3.8-flash-n',choices=[dict(message=dict(content=json.dumps(dict(packet_id=p['packet_id'],doc_id='doc',page=1,verdict='clean',issues=[]))))]))]:
        (folder/name).write_text(json.dumps(data))
    assert cached_review(tmp_path,task,p)[0]['manual_review_required']
    changed=dict(p,text='different')
    assert cached_review(tmp_path,task,changed) is None
    (folder/'source-binding.json').write_text(json.dumps(dict(task,source_sha256='c'*64)))
    with pytest.raises(ValueError): cached_review(tmp_path,task,p)


def test_missing_or_invalid_cache_falls_back(tmp_path):
    assert cached_review(tmp_path,dict(doc_id='doc',page=1),{}) is None


def test_atomic_checkpoint_retries_access_then_publishes(tmp_path,monkeypatch):
    from tools.ops import run_remaining_source_ocr_wave as module
    target=tmp_path/'checkpoint.json'; target.write_text('{"old":true}')
    original=module.os.replace; calls=[]
    def replace(source,destination):
        calls.append(source)
        assert json.loads(target.read_text())=={'old':True}
        if len(calls)<3: raise PermissionError(13,'sharing violation')
        original(source,destination)
    monkeypatch.setattr(module.os,'replace',replace)
    monkeypatch.setattr(module.time,'sleep',lambda _:None)
    module.atomic_checkpoint(target,{'new':True})
    assert len(calls)==3 and json.loads(target.read_text())=={'new':True}
    assert not list(tmp_path.glob('*.tmp'))


@pytest.mark.parametrize('error,expected_calls',[(PermissionError(13,'denied'),5),(OSError(28,'disk full'),1)])
def test_atomic_checkpoint_preserves_previous_on_failure(tmp_path,monkeypatch,error,expected_calls):
    from tools.ops import run_remaining_source_ocr_wave as module
    target=tmp_path/'checkpoint.json'; target.write_bytes(b'previous')
    calls=[]
    def replace(source,destination):
        calls.append(source); raise error
    monkeypatch.setattr(module.os,'replace',replace)
    monkeypatch.setattr(module.time,'sleep',lambda _:None)
    with pytest.raises(OSError): module.atomic_checkpoint(target,{'new':True})
    assert len(calls)==expected_calls
    assert target.read_bytes()==b'previous'
    assert len(list(tmp_path.glob('*.tmp')))==1


def test_atomic_checkpoint_retries_windows_sharing_oserror(tmp_path,monkeypatch):
    from tools.ops import run_remaining_source_ocr_wave as module
    original=module.os.replace; calls=[]
    def replace(source,destination):
        calls.append(source)
        if len(calls)==1:
            error=OSError('sharing violation'); error.winerror=32; raise error
        original(source,destination)
    monkeypatch.setattr(module.os,'replace',replace)
    monkeypatch.setattr(module.time,'sleep',lambda _:None)
    target=tmp_path/'checkpoint.json'; module.atomic_checkpoint(target,{'safe':True})
    assert len(calls)==2 and json.loads(target.read_text())=={'safe':True}
