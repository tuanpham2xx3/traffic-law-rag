import json
from pathlib import Path

import pytest

from tools.ops import run_ocr_draft_cleanup as mod
from traffic_corpus.ingestion.line_ocr_review import make_packet


def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data),encoding='utf-8')


@pytest.fixture
def task(tmp_path):
    root=tmp_path/'draft';write(root/'manifest.json',{})
    pdf=tmp_path/'source.pdf';pdf.write_bytes(b'pdf')
    md=root/'D/review-draft.md';ledger=root/'D/page-ledger.jsonl';md.parent.mkdir();md.write_text('draft');ledger.write_text('ledger')
    return dict(doc_id='D',page=1,source_pdf=str(pdf),source_sha256=mod.digest(pdf),root=str(root),
        draft_path=str(md),draft_sha256=mod.digest(md),page_ledger_path=str(ledger),page_ledger_sha256=mod.digest(ledger),
        root_manifest_sha256=mod.digest(root/'manifest.json'),current_draft_text='draft 12\n',
        current_draft_sha256=mod.text_sha('draft 12\n'),original_raw_text='raw garbage\n',
        original_raw_sha256=mod.text_sha('raw garbage\n'),reasons=['unresolved_or_blocked'])


def response(packet,confidence=.99,verdict='issues_found'):
    content=dict(doc_id='D',page=1,packet_id=packet['packet_id'],verdict=verdict,
        issues=[dict(start_line=1,end_line=1,replacement='corrected 12\n',confidence=confidence)])
    return dict(model=mod.ACTUAL,choices=[dict(message=dict(content=json.dumps(content)))])


def test_current_draft_contract_keeps_original_raw_distinct(task):
    packet=make_packet('D',1,task['current_draft_text'],b'image',task['source_sha256'])
    result=mod.build_page_result(task,packet,response(packet))
    assert result['proposed_text']=='corrected 12\n'
    assert result['original_raw_text']=='raw garbage\n'
    assert result['current_draft_text']=='draft 12\n'
    assert result['packet_text_role']=='current_draft_not_original_raw'
    assert result['train_admitted']==0 and result['manual_review_required'] and not result['clean_certified']


@pytest.mark.parametrize('confidence,verdict',[(.94,'issues_found'),(.99,'uncertain')])
def test_low_confidence_or_uncertain_not_applied(task,confidence,verdict):
    packet=make_packet('D',1,task['current_draft_text'],b'image',task['source_sha256'])
    result=mod.build_page_result(task,packet,response(packet,confidence,verdict))
    assert result['proposed_text']==task['current_draft_text']
    assert result['unresolved']>0 and result['status'].startswith('blocked')


def test_original_raw_packet_cannot_masquerade_as_current_draft(task):
    packet=make_packet('D',1,task['original_raw_text'],b'image',task['source_sha256'])
    with pytest.raises(ValueError,match='current draft'):mod.build_page_result(task,packet,response(packet))


def test_wrong_model_or_changed_hash_blocked(task):
    packet=make_packet('D',1,task['current_draft_text'],b'image',task['source_sha256'])
    value=response(packet);value['model']='other'
    with pytest.raises(ValueError,match='Model'):mod.build_page_result(task,packet,value)
    Path(task['root'],'manifest.json').write_text('changed')
    with pytest.raises(ValueError,match='hash'):mod.build_page_result(task,packet,response(packet))


def test_prior_budget_preserved_and_running_rejected(tmp_path):
    folder=tmp_path/'legacy-source-image-revalidation-v1';path=folder/'checkpoint.json'
    prior=dict(gate='PASS_LINE_BINDING_PROPOSALS_PENDING_SOURCE_REVIEW',reserved_requests=1242,
        reserved_tokens=12415225,request_limit=1500,token_reservation_limit=15000000,
        starting_reserved_requests=1205,starting_reserved_tokens=12045225,provider_consecutive_errors=0)
    write(path,prior);_,carried=mod.prior_state(path,mod.digest(path))
    assert carried['reserved_requests']==1242 and carried['reserved_tokens']==12415225
    prior['gate']='RUNNING';write(path,prior)
    with pytest.raises(ValueError,match='Final'):mod.prior_state(path,mod.digest(path))


def test_selection_rejects_numeric_only_and_accepts_real_unresolved(tmp_path,monkeypatch):
    root=tmp_path/'draft';write(root/'manifest.json',{})
    pdf=tmp_path/'source.pdf';pdf.write_bytes(b'pdf')
    (root/'D').mkdir();(root/'D/review-draft.md').write_text('draft');(root/'D/page-ledger.jsonl').write_text('ledger')
    row=dict(doc_id='D',page=1,text='draft',raw_text='raw',source_pdf=str(pdf),
             source_sha256=mod.digest(pdf),unresolved=1,status='proposal_pending_source_review')
    monkeypatch.setattr(mod,'load_drafts',lambda *a:({'outputs':{},'inputs':{}},{'D':[row]}))
    class PDF:
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def __len__(self):return 1
    monkeypatch.setattr(mod.fitz,'open',lambda *a:PDF())
    path=tmp_path/'selection.json'
    value=dict(schema_version='ocr-draft-cleanup-selection-v1',roots=[dict(root=str(root),manifest_sha256=mod.digest(root/'manifest.json'))],
               pages=[dict(doc_id='D',page=1,reasons=['ledger_numeric_protected_edit'])])
    write(path,value)
    with pytest.raises(ValueError,match='non-numeric'):mod.load_selection(path,mod.digest(path))
    value['pages'][0]['reasons']=['unresolved_or_blocked'];write(path,value)
    tasks,_=mod.load_selection(path,mod.digest(path))
    assert tasks[0]['current_draft_text']=='draft' and tasks[0]['original_raw_text']=='raw'
    value['pages']*=2;write(path,value)
    with pytest.raises(ValueError,match='Duplicate'):mod.load_selection(path,mod.digest(path))


def test_preflight_never_reads_credentials_or_calls_api(tmp_path,monkeypatch):
    selection=tmp_path/'selection';selection.write_text('{}')
    prior=tmp_path/'prior';prior.write_text('{}')
    monkeypatch.setattr(mod,'load_selection',lambda *a:([{'root':str(tmp_path/'draft')}],{}))
    monkeypatch.setattr(mod,'prior_state',lambda *a:({'gate':'PASS_LINE_BINDING_PROPOSALS_PENDING_SOURCE_REVIEW'},
        dict(reserved_requests=1242,reserved_tokens=12415225)))
    monkeypatch.setattr(mod.sqlite3,'connect',lambda *a,**k:pytest.fail('credential access'))
    monkeypatch.setattr(mod,'_json_request',lambda *a,**k:pytest.fail('provider call'))
    result=mod.run(selection,'sha',prior,'prior-sha',tmp_path/'new')
    assert result['gate']=='PREFLIGHT_ONLY_NO_API' and result['reserved_requests']==1242
    assert not (tmp_path/'new').exists()


def test_cached_raw_response_revalidated_and_wrong_binding_ignored(task,tmp_path):
    folder=tmp_path/'old';folder.mkdir()
    packet=make_packet('D',1,task['current_draft_text'],b'image',task['source_sha256'])
    write(folder/'draft-binding.json',task);write(folder/'source-packet.json',packet)
    write(folder/'attempt-1.response.json',response(packet))
    got=mod.cached_result(folder,task,packet)
    assert got[0]['proposed_text']=='corrected 12\n' and got[0]['cache_provenance']['response_sha256']
    write(folder/'page-result.json',{'qualified':True})
    write(folder/'attempt-1.response.json',{'model':mod.ACTUAL,'choices':[{'message':{'content':'bad json'}}]})
    assert mod.cached_result(folder,task,packet) is None


def test_execution_reserves_before_call_and_stops_at_tranche(task,tmp_path,monkeypatch):
    selection=tmp_path/'selection.json';selection.write_text('{}')
    prior=tmp_path/'prior.json';prior.write_text('{}')
    monkeypatch.setattr(mod,'load_selection',lambda *a:([task],{}))
    carried=dict(reserved_requests=1242,reserved_tokens=12415225,provider_consecutive_errors=0)
    monkeypatch.setattr(mod,'prior_state',lambda *a:({'gate':'PASS_LINE_BINDING_PROPOSALS_PENDING_SOURCE_REVIEW'},carried))
    monkeypatch.setattr(mod,'no_other_worker',lambda:None)
    monkeypatch.setattr(mod,'_page_png',lambda *a,**k:b'image')
    monkeypatch.setenv('APPDATA',str(tmp_path))
    class DB:
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def execute(self,*a):return self
        def fetchone(self):return ('do-not-persist-secret',)
    monkeypatch.setattr(mod.sqlite3,'connect',lambda *a,**k:DB())
    output=tmp_path/'new';calls=[]
    def provider(*a,**kw):
        checkpoint=json.loads((output/'checkpoint.json').read_text(encoding='utf-8'))
        assert checkpoint['reserved_requests']==1243
        calls.append(1)
        return dict(model=mod.ACTUAL,usage={'total_tokens':50},choices=[dict(message=dict(content='malformed'))])
    monkeypatch.setattr(mod,'_json_request',provider)
    result=mod.run(selection,mod.digest(selection),prior,mod.digest(prior),output,execute=True,max_new_requests=1)
    assert len(calls)==1 and result['gate']=='STOP_TRANCHE_LIMIT'
    assert result['reserved_requests']==1243 and result['reserved_tokens']==12425225
    assert all('do-not-persist-secret' not in p.read_text(encoding='utf-8') for p in output.rglob('*.json'))
