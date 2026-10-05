"""Synthetic offline revision coordinator contracts; no real campaign reads."""
import importlib.util
import json
import hashlib
from pathlib import Path
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
import pytest
from traffic_rag.runtime.semantic_coverage import CoverageContractError


def module():
    from tools.eval import calibrated_evidence_trial_v2
    return calibrated_evidence_trial_v2


def test_v2_coordinator_available():
    assert importlib.util.find_spec('tools.eval.calibrated_evidence_trial_v2')


def identity():
    return dict(version='calibrated-evidence-trial-v2', campaign_id='synthetic', attempt_cap=500,
                planned_attempts=432, stages=6, protocol_sha256='a'*64,
                corpus_sha256='b'*64, split_identity_sha256='c'*64)


def ledger(tmp_path):
    m = module(); l = m.RevisionAttemptLedger(tmp_path/'ledger.db'); l.bind_campaign(identity())
    for rid in ('r1','r2'):
        value = dict(version=m.VERSION,campaign_id='synthetic',revision_id=rid,parent_revision_id=None if rid=='r1' else 'r1', campaign_identity_sha256=m._hash(identity()),file_sha256={},code_sha256={},config={},legacy_reference='current-parent-legacy-reference')
        value['manifest_sha256'] = m._hash(value); l.bind_revision(value)
    return l


def reserve(l, job, rid='r1', pin='a'*64):
    return l.reserve(campaign_id='synthetic',revision_id=rid,job_id=job,input_sha256=pin,
                     stage='partition', inputs={'input_sha256':pin},proposal=None,dependency_attempt_ids=[])


def test_atomic_resume_first_outcome_and_revision_identity(tmp_path):
    l=ledger(tmp_path); a=reserve(l,'x'); assert a['new_reservation']; l.close()
    l=module().RevisionAttemptLedger(tmp_path/'ledger.db')
    assert not reserve(l,'x')['new_reservation']
    assert l.lookup('r1','x')['inputs']=={'input_sha256':'a'*64}
    with pytest.raises(CoverageContractError): reserve(l,'x',pin='b'*64)
    l.record(a['attempt_id'],dict(status='failed',assessment=None,failure='SECRET'),wire=None)
    l.record(a['attempt_id'],dict(status='ok',assessment={'forged':True},failure=None),wire={})
    assert l.lookup('r1','x')['outcome']['status']=='failed'
    b=reserve(l,'x','r2'); l.supersede(a['attempt_id'],b['attempt_id'],'explicit revision')
    assert l.summary()['reserved']==2
    assert len(l.summary()['supersessions'])==1
    l.close()


def test_concurrent_revisions_share_500_cap(tmp_path):
    l=ledger(tmp_path)
    for i in range(490): reserve(l,str(i))
    l.close()
    def attempt(i):
        l=module().RevisionAttemptLedger(tmp_path/'ledger.db')
        try:
            reserve(l,str(i),'r2'); return True
        except CoverageContractError: return False
        finally: l.close()
    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(attempt,range(30)))==10
    l=module().RevisionAttemptLedger(tmp_path/'ledger.db'); assert l.summary()['reserved']==500; l.close()


@pytest.fixture
def campaign_v2(tmp_path):
    m=module();base=tmp_path/'revisions/r1';base.mkdir(parents=True)
    corpus=[];splits={};sidecars={}
    for split,count in [('calibration',24),('heldout',48)]:
        cases=[];raw={}
        for i in range(count):
            cid=f'{split}-{i}';text=f'Actor {cid} may act.'
            source=dict(chunk_id=cid,doc_id='DOC-'+cid,official_symbol='LAW-SYNTH',text=text,heading_chain=['Article 1'],article_path={'article':'1'},source_pages=[1],source_pdf=None,sha256=hashlib.sha256(text.encode()).hexdigest())
            added=deepcopy(source);added.update(chunk_id=cid+'-b',doc_id='DOC-'+cid+'-b')
            corpus.extend([source,added]);cases.append(dict(id=cid,split=split,family=cid,template_group=cid,raw_question=f'Describe {cid}.',context=[],draft=text,actual_citations=[cid],original_sources=[source]))
            raw[cid]=dict(version='evidence-augmentation-sidecar-v2',case_id=cid,corpus_sha256=None,original_sources_sha256=m._hash([source]),addition_ids=[cid+'-b'],relations=[dict(relation_id='r1',kind='references',direction='governing_to_target',governing_source=cid,governing_locator={'article':'1'},target={'source_id':cid+'-b','locator':{'article':'1'}},operative={'source_id':cid,'quote':'Actor'},provenance_status='candidate',hop=1)])
        splits[split]=cases;sidecars[split]=raw
    raw_corpus=''.join(json.dumps(s)+'\n' for s in corpus).encode();pin=hashlib.sha256(raw_corpus).hexdigest()
    for raw in sidecars.values():
        for s in raw.values():s['corpus_sha256']=pin
    from tools.eval.calibrated_evidence_protocol import LIMITS
    frozen=dict(protocol_version='calibrated-evidence-policy-v1',corpus_component='candidate5613',corpus_sha256=pin,actual_counts={'calibration':24,'heldout':48,'labels':72},expected_counts={'calibration':24,'heldout':48,'labels':72},strata={},required_strata={},missing_label_ids=[],provenance_counts={'silver':72,'adjudicated':0},overlap={},eligible_for_independent_pilot=False,human_expert_certified=False,shadow_only=True,may_override_guard=False,limits=LIMITS,stages=6,planned_attempts=432,attempt_cap=500,hashes={'calibration_sha256':m._hash(sorted(splits['calibration'],key=lambda c:c['id'])),'heldout_cases_sha256':m._hash(sorted(splits['heldout'],key=lambda c:c['id'])),'labels_sha256':'a'*64})
    frozen['hashes']['protocol_sha256']=m._hash(frozen)
    values={'protocol.json':frozen, 'calibration.json':splits['calibration'],'heldout/cases.json':splits['heldout'],'sidecars/calibration.json':sidecars['calibration'],'sidecars/heldout.json':sidecars['heldout']}
    for name,value in values.items():
        p=base/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(value),encoding='utf-8')
    p=base/'source/corpus.jsonl';p.parent.mkdir();p.write_bytes(raw_corpus)
    ident=identity();ident.update(protocol_sha256=hashlib.sha256((base/'protocol.json').read_bytes()).hexdigest(),corpus_sha256=pin,split_identity_sha256=m._hash({k:frozen['hashes'][k] for k in ('calibration_sha256','heldout_cases_sha256')}))
    (tmp_path/'campaign.json').write_text(json.dumps(ident))
    manifest=dict(version=m.VERSION,campaign_id='synthetic',revision_id='r1',parent_revision_id=None,campaign_identity_sha256=m._hash(ident),file_sha256={n:hashlib.sha256((base/n).read_bytes()).hexdigest() for n in (*values,'source/corpus.jsonl')},code_sha256={n:hashlib.sha256((m.CODE_ROOT/n).read_bytes()).hexdigest() for n in m.required_code_files()},config={'dispatch_eligible':False},legacy_reference=m.LEGACY_REFERENCE)
    manifest['manifest_sha256']=m._hash(manifest);(base/'manifest.json').write_text(json.dumps(manifest))
    return tmp_path


def worker(job):
    from tests.test_calibrated_evidence_trial import worker as v1_worker
    stage=job['stage'];inp=job['inputs']
    def native(branch):
        fake=dict(job,inputs=branch);payload=v1_worker(fake)['payload']
        if stage in ('coverage','assembled_review'):
            text=branch['draft'];cid=branch['chunks'][0]['chunk_id'];quote=branch['chunks'][0]['text']
            payload['intent_handling']={'checks':[dict(intent_id='i1',status='addressed',draft_quote=text,bindings=[dict(chunk_id=cid,source_quote=quote)],limitation_code=None,reason_provenance=[])]}
            payload['primary_handling']={'checks':[dict(obligation_id='o1',status='addressed',draft_quote=text,bindings=[dict(chunk_id=cid,source_quote=quote)],limitation_code=None,reason_provenance=[])]}
            payload['raw_query_review']['discrepancy_ids']=[d['id'] for d in branch['discrepancies']]
        return payload
    if stage in ('support','coverage'):
        payload={n:dict(pack_sha256=inp[n+'_pack_sha256'],payload=native(inp['branches'][n])) for n in ('original','augmented')}
    else:payload=native(inp)
    return dict(version=module().VERSION,revision_id=job['revision_id'],attempt_id=job['attempt_id'],job_id=job['job_id'],stage=stage,input_sha256=job['input_sha256'],assessment_version=job['assessment_version'],status='ok',payload=payload,error=None)


def test_fake_72_cases_six_stages_four_arms(campaign_v2):
    m=module();count=0
    for stage in m.STAGES:
        for split in ('calibration','heldout'):
            prepared=m.prepare_stage(campaign_v2,'r1',stage,split)
            assert prepared['dispatch_eligible'] is False
            assert not prepared['not_run'];assert len(prepared['jobs'])==(24 if split=='calibration' else 48)
            result=m.ingest_stage(campaign_v2,'r1',stage,[worker(j) for j in prepared['jobs']],split=split)
            assert result['accepted']==len(prepared['jobs']);count+=result['accepted']
            assert m.prepare_stage(campaign_v2,'r1',stage,split)['jobs']==[]
    assert count==432
    records=[m.read_case_record(campaign_v2,'r1',f'{split}-{i}') for split,n in [('calibration',24),('heldout',48)] for i in range(n)]
    assert sum(len(r['arms']) for r in records)==288
    for r in records:
        a=r['arms'];assert a['A0']['pack_sha256']!=a['A1']['pack_sha256']
        assert a['A1']['pack_sha256']==a['A2']['pack_sha256']==a['A3']['pack_sha256']
        assert a['A1']['citation_delta']==[r['case_id']+'-b']
        assert a['A3']['citations']==[r['case_id']]
        assert a['A3']['result']['whole_output_reviewed'] is True
    # Explicit revision jobs consume remaining capacity; no denominator substitution.
    import shutil
    shutil.copytree(campaign_v2/'revisions/r1',campaign_v2/'revisions/r2')
    p=campaign_v2/'revisions/r2/manifest.json';manifest=json.loads(p.read_text());manifest.update(revision_id='r2',parent_revision_id='r1');manifest['config']['case_ids']=['calibration-0'];manifest['manifest_sha256']=m._manifest_hash(manifest);p.write_text(json.dumps(manifest))
    for stage in m.STAGES:
        jobs=m.prepare_stage(campaign_v2,'r2',stage,'calibration')['jobs'];assert len(jobs)==1;m.ingest_stage(campaign_v2,'r2',stage,[worker(jobs[0])])
    l=m.RevisionAttemptLedger(campaign_v2/'attempts-v2.sqlite3');assert l.summary()['reserved']==438
    for i in range(62):
        a=reserve(l,'revision-'+str(i),'r2')
        if i%2:l.record(a['attempt_id'],dict(status='failed',assessment=None,failure='interrupted'),wire=None)
    with pytest.raises(CoverageContractError):reserve(l,'501','r2')
    assert l.summary()['reserved']==500 and l.summary()['pending']==31
    assert not reserve(l,'revision-0','r2')['new_reservation'];l.close()
    assert m.read_case_record(campaign_v2,'r1','calibration-0')==records[0]


@pytest.mark.parametrize('stage',['obligations','support','assembled_review'])
def test_sidecar_tampering_rejected_at_every_entry(campaign_v2,stage):
    m=module();p=campaign_v2/'revisions/r1/sidecars/calibration.json';p.write_text('{}')
    with pytest.raises(CoverageContractError):m.prepare_stage(campaign_v2,'r1',stage,'calibration')


def initial(root):
    m=module()
    for stage in m.INITIAL:
        jobs=m.prepare_stage(root,'r1',stage,'calibration')['jobs'];m.ingest_stage(root,'r1',stage,[worker(j) for j in jobs])


def test_retained_dependency_binding_is_cited_and_unused_addition_is_not(campaign_v2):
    m=module();initial(campaign_v2);job=m.prepare_stage(campaign_v2,'r1','support','calibration')['jobs'][0]
    wire=worker(job)['payload'];wire['augmented']['payload']['dependencies']['groups'][0]['bindings'][0]['chunk_id']=job['case_id']+'-b'
    loaded=m.load_revision(campaign_v2,'r1','calibration');case=loaded['cases'][0];l=m._ledger(campaign_v2,loaded)
    try:prior,_,_=m._prior(case,'support',loaded,l)
    finally:l.close()
    ctx=m._context(loaded,case,prior)
    paired=m.validate_paired_stage_result_v2('support',wire,job['inputs'],trusted_context=ctx)
    support=paired['branches']['augmented']['assessment'];partition=prior['partition']['legacy'];pack=loaded['augmentations'][case['id']]['augmented_pack']
    groups=m.select_groups_v2(partition,support,support['dependencies'],pack)
    assert groups['citations']==[case['id'],case['id']+'-b']
    assert m.derive_reviewed_citations(partition,support,groups['selected_segment_ids'],pack)==groups['citations']


def select_one(root):
    m=module();p=root/'revisions/r1/manifest.json';v=json.loads(p.read_text());v['config']['case_ids']=['calibration-0'];v['manifest_sha256']=m._manifest_hash(v);p.write_text(json.dumps(v))


def complete_one(root):
    m=module();select_one(root)
    for stage in m.STAGES:
        jobs=m.prepare_stage(root,'r1',stage,'calibration')['jobs'];assert len(jobs)==1
        m.ingest_stage(root,'r1',stage,[worker(jobs[0])])
    return m.read_case_record(root,'r1','calibration-0')


@pytest.mark.parametrize('mutation',['wire','assessment','input','proposal','decision','record','native_source'])
def test_paired_context_rebuilt_at_ingest_resume_and_read(campaign_v2,mutation):
    m=module();complete_one(campaign_v2);l=m.RevisionAttemptLedger(campaign_v2/'attempts-v2.sqlite3')
    row=l.lookup('r1',m._job_id('calibration','calibration-0','support'));aid=row['attempt_id']
    if mutation=='wire':
        wire=row['wire'];wire['augmented']['payload']['proposition_review']['checks'][0]['bindings'][0]['chunk_id']='foreign';l.db.execute('UPDATE attempts SET wire=? WHERE attempt_id=?',(json.dumps(wire),aid))
    if mutation=='assessment':
        out=row['outcome'];assessment=out['assessment']['branches']['augmented']['assessment'];assessment['supported_advisory']=not assessment['supported_advisory'];l.db.execute('UPDATE attempts SET outcome=? WHERE attempt_id=?',(json.dumps(out),aid))
    if mutation in ('input','native_source'):
        inp=row['inputs']
        if mutation=='input':inp['prompt']+='forged'
        else:inp['packs']['augmented']['sources'][0]['native_source']['text']='forged'
        inp['input_sha256']=m._hash({k:v for k,v in inp.items() if k!='input_sha256'});l.db.execute('UPDATE jobs SET inputs=? WHERE attempt_id=?',(json.dumps(inp),aid))
    final=l.lookup('r1',m._job_id('calibration','calibration-0','assembled_review'))
    if mutation=='proposal':
        proposal=final['proposal'];proposal['actual_citations'].append('foreign');proposal['result_sha256']=m._hash({k:v for k,v in proposal.items() if k!='result_sha256'});l.db.execute('UPDATE jobs SET proposal=? WHERE attempt_id=?',(json.dumps(proposal),final['attempt_id']))
    if mutation=='decision':l.db.execute('UPDATE final_decisions SET decision=? WHERE attempt_id=?',('{}',final['attempt_id']))
    if mutation=='record':l.db.execute("UPDATE case_records SET record='{}'")
    l.close()
    with pytest.raises(CoverageContractError):m.read_case_record(campaign_v2,'r1','calibration-0')
    if mutation in ('wire','assessment','input','native_source'):
        with pytest.raises(CoverageContractError):m.prepare_stage(campaign_v2,'r1','support','calibration')


@pytest.mark.parametrize('status',['unmapped','contradicted'])
def test_empty_selection_and_unknown_do_not_dispatch_final(campaign_v2,status):
    m=module();select_one(campaign_v2);initial(campaign_v2)
    for stage in ('support','coverage'):
        job=m.prepare_stage(campaign_v2,'r1',stage,'calibration')['jobs'][0];result=worker(job)
        if stage=='support':
            for b in result['payload'].values():b['payload']['proposition_review']['checks'][0].update(status=status,bindings=[])
        m.ingest_stage(campaign_v2,'r1',stage,[result])
    final=m.prepare_stage(campaign_v2,'r1','assembled_review','calibration')
    assert not final['jobs'] and final['not_run'][0]['reason']=='empty_selection'
    assert final['ledger']['reserved']==5
    record=m.read_case_record(campaign_v2,'r1','calibration-0');assert record['arms']['A2']['status']=='unresolved' and record['arms']['A3']['status']=='not_run'


def test_malformed_sibling_failure_persisted_and_duplicate_cannot_replace(campaign_v2):
    m=module();select_one(campaign_v2);initial(campaign_v2);job=m.prepare_stage(campaign_v2,'r1','support','calibration')['jobs'][0]
    good=worker(job);bad=deepcopy(good);bad['payload']['augmented']['payload']={}
    assert m.ingest_stage(campaign_v2,'r1','support',[bad])['accepted']==1
    assert m.ingest_stage(campaign_v2,'r1','support',[good])['duplicates']==1
    assert m.prepare_stage(campaign_v2,'r1','assembled_review','calibration')['jobs']==[]
    record=m.read_case_record(campaign_v2,'r1','calibration-0')
    assert record['stage_attempts']['support']['status']=='failed' and record['arms']['A2']['status']=='not_run'


def test_new_revision_reruns_six_jobs_with_new_upstream_ids(campaign_v2):
    import shutil
    m=module();old=complete_one(campaign_v2);base=campaign_v2/'revisions';shutil.copytree(base/'r1',base/'r2')
    p=base/'r2/manifest.json';v=json.loads(p.read_text());v.update(revision_id='r2',parent_revision_id='r1');v['manifest_sha256']=m._manifest_hash(v);p.write_text(json.dumps(v))
    for stage in m.STAGES:
        job=m.prepare_stage(campaign_v2,'r2',stage,'calibration')['jobs'][0];assert job['attempt_id']!=old['stage_attempts'][stage]['attempt_id'];m.ingest_stage(campaign_v2,'r2',stage,[worker(job)])
    new=m.read_case_record(campaign_v2,'r2','calibration-0');l=m.RevisionAttemptLedger(campaign_v2/'attempts-v2.sqlite3')
    final=l.lookup('r2',m._job_id('calibration','calibration-0','assembled_review'))
    assert final['dependency_attempt_ids']==[new['stage_attempts'][s]['attempt_id'] for s in m.STAGES[:5]]
    for stage in m.STAGES:l.supersede(old['stage_attempts'][stage]['attempt_id'],new['stage_attempts'][stage]['attempt_id'],'explicit rerun')
    assert l.summary()['reserved']==12;l.close();assert m.read_case_record(campaign_v2,'r1','calibration-0')==old


def test_missing_rows_and_loose_arm_inputs_are_explicit(campaign_v2):
    m=module();record=m.read_case_record(campaign_v2,'r1','calibration-0')
    assert record['arms']['A2']['status']==record['arms']['A3']['status']=='not_run'
    with pytest.raises(CoverageContractError):m.materialize_case_record({}, {}, {}, None, lambda *args: {})


@pytest.mark.parametrize('mutation',['missing_pin','code_drift','sidecar_ids','duplicate_native','source_body'])
def test_revision_loader_authenticates_complete_pins_and_native_sources(campaign_v2,mutation):
    m=module();base=campaign_v2/'revisions/r1';p=base/'manifest.json';v=json.loads(p.read_text())
    if mutation=='missing_pin':v['code_sha256'].pop('traffic_rag/runtime/semantic_coverage.py')
    if mutation=='code_drift':v['code_sha256']['tools/eval/calibrated_assessments.py']='a'*64
    if mutation=='sidecar_ids':
        q=base/'sidecars/calibration.json';q.write_text('{}');v['file_sha256']['sidecars/calibration.json']=hashlib.sha256(q.read_bytes()).hexdigest()
    if mutation=='duplicate_native':
        q=base/'source/corpus.jsonl';data=q.read_bytes();q.write_bytes(data+data.splitlines()[0]+b'\n');v['file_sha256']['source/corpus.jsonl']=hashlib.sha256(q.read_bytes()).hexdigest()
    if mutation=='source_body':
        q=base/'source/corpus.jsonl';rows=q.read_text().splitlines();source=json.loads(rows[0]);source['text']='forged';rows[0]=json.dumps(source);q.write_text('\n'.join(rows)+'\n');v['file_sha256']['source/corpus.jsonl']=hashlib.sha256(q.read_bytes()).hexdigest()
    v['manifest_sha256']=m._manifest_hash(v);p.write_text(json.dumps(v))
    with pytest.raises(CoverageContractError):m.load_revision(campaign_v2,'r1','calibration')


def reseal_fixture(root):
    """Test-only authoring of a new synthetic campaign before its first binding."""
    m=module();base=root/'revisions/r1';p=base/'protocol.json';f=json.loads(p.read_text());corpus_pin=hashlib.sha256((base/'source/corpus.jsonl').read_bytes()).hexdigest();f['corpus_sha256']=corpus_pin
    for split,name,key in [('calibration','calibration.json','calibration_sha256'),('heldout','heldout/cases.json','heldout_cases_sha256')]:
        f['hashes'][key]=m._hash(sorted(json.loads((base/name).read_text()),key=lambda c:c['id']))
        side=base/('sidecars/'+split+'.json');raw=json.loads(side.read_text())
        for s in raw.values():s['corpus_sha256']=corpus_pin
        side.write_text(json.dumps(raw))
    f['hashes'].pop('protocol_sha256');f['hashes']['protocol_sha256']=m._hash(f);p.write_text(json.dumps(f))
    ident=json.loads((root/'campaign.json').read_text());ident.update(corpus_sha256=corpus_pin,protocol_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),split_identity_sha256=m._hash({k:f['hashes'][k] for k in ('calibration_sha256','heldout_cases_sha256')}));(root/'campaign.json').write_text(json.dumps(ident))
    p=base/'manifest.json';v=json.loads(p.read_text());v['campaign_identity_sha256']=m._hash(ident);v['file_sha256']={n:hashlib.sha256((base/n).read_bytes()).hexdigest() for n in v['file_sha256']};v['manifest_sha256']=m._manifest_hash(v);p.write_text(json.dumps(v))


def test_a1_native_gate_improves_only_with_candidate_evidence(campaign_v2):
    m=module();base=campaign_v2/'revisions/r1';p=base/'calibration.json';cases=json.loads(p.read_text());case=cases[0]
    query='Nguoi lai xe phai mang theo giay phep lai xe?';answer='Nguoi lai xe phai mang theo giay phep lai xe.'
    original=deepcopy(case['original_sources'][0]);original.update(chunk_id='LAW-SYNTH::dieu_0',doc_id='LAW-SYNTH-0',article_path={'article':'0'})
    addition=deepcopy(original);addition.update(chunk_id='LAW-SYNTH::dieu_1',doc_id='LAW-SYNTH',article_path={'article':'1'},text=answer,sha256=hashlib.sha256(answer.encode()).hexdigest())
    case.update(raw_question=query,draft=answer,actual_citations=[original['chunk_id']],original_sources=[original]);p.write_text(json.dumps(cases))
    p=base/'source/corpus.jsonl';rows=[json.loads(s) for s in p.read_text().splitlines()];rows[:2]=[original,addition];p.write_text(''.join(json.dumps(s)+'\n' for s in rows))
    p=base/'sidecars/calibration.json';raw=json.loads(p.read_text());s=raw[case['id']];s.update(original_sources_sha256=m._hash([original]),addition_ids=[addition['chunk_id']]);r=s['relations'][0];r.update(governing_source=original['chunk_id'],governing_locator={'article':'0'},target={'source_id':addition['chunk_id'],'locator':{'article':'1'}},operative={'source_id':original['chunk_id'],'quote':'Actor'});p.write_text(json.dumps(raw));reseal_fixture(campaign_v2)
    record=m.read_case_record(campaign_v2,'r1',case['id']);assert record['arms']['A0']['status']=='failed';assert record['arms']['A1']['status']=='ok'
    assert record['arms']['A0']['answer']==record['arms']['A1']['answer']==answer
    assert record['arms']['A1']['result']['report']['verdict']=='passed'
    assert record['arms']['A1']['result']['historical_parity'] is False
    assert json.loads((base/'calibration.json').read_text())[0]==case


def test_a3_useful_partial_preserves_unanswered_request(campaign_v2):
    from traffic_rag.runtime.intent_origin_correspondence import LIMITATIONS
    m=module();base=campaign_v2/'revisions/r1';p=base/'calibration.json';cases=json.loads(p.read_text());cases[0]['raw_question']='Compare bicycle and scooter.';p.write_text(json.dumps(cases));reseal_fixture(campaign_v2);select_one(campaign_v2)
    for stage in m.STAGES:
        job=m.prepare_stage(campaign_v2,'r1',stage,'calibration')['jobs'][0];result=worker(job)
        if stage=='obligations':result['payload']['obligations'][0].update(request='bicycle',origin_quote='bicycle')
        if stage=='independent_intents':
            i1=result['payload']['intents'][0];i1.update(request='bicycle',origin_quote='bicycle');i2=deepcopy(i1);i2.update(id='i2',request='scooter',origin_quote='scooter');result['payload']['intents'].append(i2)
        if stage=='coverage':
            for b in result['payload'].values():b['payload']['intent_handling']['checks'].append(dict(intent_id='i2',status='missing',draft_quote='',bindings=[],limitation_code=None,reason_provenance=[]))
        if stage=='assembled_review':
            payload=result['payload'];claim=cases[0]['draft'];limitation=LIMITATIONS['insufficient_evidence']
            payload['partition']['segments'][0]['quote']=claim
            payload['partition']['segments'].append(dict(quote='\n\n'+limitation,kind='nonlegal',subject='',action='',conditions='',quantities=[]))
            payload['proposition_review']['checks'].append(dict(id='p2',status='nonlegal',bindings=[],reason='fixed limitation'))
            for key in ('coverage_review','intent_handling','primary_handling'):payload[key]['checks'][0]['draft_quote']=claim
            payload['intent_handling']['checks'].append(dict(intent_id='i2',status='limited',draft_quote=limitation,bindings=[],limitation_code='insufficient_evidence',reason_provenance=[dict(origin_id='raw_question',origin_quote='scooter')]))
        m.ingest_stage(campaign_v2,'r1',stage,[result])
    record=m.read_case_record(campaign_v2,'r1','calibration-0');a2=record['arms']['A2'];a3=record['arms']['A3']
    assert a2['status']=='unresolved' and not a2['evidence']['all_requests_answered']
    assert a3['status']=='ok' and a3['result']['disposition']=='partial_advisory'
    assert a3['result']['all_requests_answered'] is False
    assert a3['evidence']['assessment']['all_requests_handled'] is True


def test_a2_cannot_discard_bad_whole_claim_a3_retains_supported_span(campaign_v2):
    m=module();base=campaign_v2/'revisions/r1';p=base/'calibration.json';cases=json.loads(p.read_text());claim=cases[0]['draft'];bad=' Unsupported second assertion.';cases[0]['draft']+=bad;p.write_text(json.dumps(cases));reseal_fixture(campaign_v2);select_one(campaign_v2)
    for stage in m.STAGES:
        job=m.prepare_stage(campaign_v2,'r1',stage,'calibration')['jobs'][0];result=worker(job)
        if stage=='partition':
            row=result['payload']['segments'][0];row['quote']=claim;second=deepcopy(row);second['quote']=bad;result['payload']['segments'].append(second)
        if stage=='support':
            for b in result['payload'].values():
                payload=b['payload'];payload['proposition_review']['checks'].append(dict(id='p2',status='contradicted',bindings=[],reason='unsupported assertion'))
                g=deepcopy(payload['dependencies']['groups'][0]);g.update(id='g2',segment_id='p2',status='contradicted');payload['dependencies']['groups'].append(g)
        m.ingest_stage(campaign_v2,'r1',stage,[result])
    record=m.read_case_record(campaign_v2,'r1','calibration-0')
    assert record['arms']['A2']['answer']==claim+bad and record['arms']['A2']['result']['accepted_advisory'] is False
    assert record['arms']['A3']['answer']==claim and record['arms']['A3']['status']=='ok'


def test_pending_prepare_and_snapshot_do_not_seal_terminal_record(campaign_v2):
    m=module();select_one(campaign_v2)
    before=m.prepare_stage(campaign_v2,'r1','assembled_review','calibration')
    assert before['not_run']==[] and before['waiting'][0]['status']=='waiting'
    snapshot=m.read_case_record(campaign_v2,'r1','calibration-0')
    assert snapshot['arms']['A3']['status']=='not_run'
    l=m.RevisionAttemptLedger(campaign_v2/'attempts-v2.sqlite3')
    assert l.db.execute('SELECT count(*) FROM not_run').fetchone()[0]==0
    assert l.db.execute('SELECT count(*) FROM case_records').fetchone()[0]==0;l.close()
    for stage in m.STAGES:
        job=m.prepare_stage(campaign_v2,'r1',stage,'calibration')['jobs'][0];m.ingest_stage(campaign_v2,'r1',stage,[worker(job)])
    assert m.read_case_record(campaign_v2,'r1','calibration-0')['arms']['A3']['status']=='ok'


@pytest.mark.parametrize('initializer',['tools/__init__.py','traffic_rag/__init__.py','traffic_rag/runtime/__init__.py'])
@pytest.mark.parametrize('mutation',['missing','wrong_sha'])
def test_executable_package_initializers_are_required_pins(campaign_v2,initializer,mutation):
    m=module()
    assert initializer in m.required_code_files(), 'executed package initializer is outside authenticated code closure'
    p=campaign_v2/'revisions/r1/manifest.json';manifest=json.loads(p.read_text())
    if mutation=='missing':manifest['code_sha256'].pop(initializer)
    else:manifest['code_sha256'][initializer]='0'*64
    manifest['manifest_sha256']=m._manifest_hash(manifest);p.write_text(json.dumps(manifest))
    with pytest.raises(CoverageContractError):m.load_revision(campaign_v2,'r1','calibration')
