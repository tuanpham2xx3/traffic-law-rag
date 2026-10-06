"""One-canary controller contracts against a real temporary coordinator."""
import hashlib
import importlib
import json

import pytest

from tests.test_calibrated_evidence_trial_v2 import campaign_v2, worker

PIN = 'a'*64


def runner():
    spec = importlib.util.find_spec('tools.eval.run_calibrated_canary_v2')
    assert spec is not None, 'one-canary runner is missing'
    return importlib.import_module(spec.name)


def scope(root):
    from tools.eval import calibrated_evidence_trial_v2 as trial
    path = root/'revisions/r1/manifest.json'
    manifest = json.loads(path.read_text())
    manifest['config'].update(case_ids=['calibration-0'], ai_only=True, formal=False,
        provider='antigravity', model='gemini-3.7-flash-medium', max_output_tokens=3072,
        timeout_seconds=60, dispatch_eligible=False)
    manifest['manifest_sha256'] = trial._manifest_hash(manifest)
    path.write_text(json.dumps(manifest))


def callback(root, *, usage=None, mode='ok'):
    def execute(wire):
        from tools.eval import calibrated_evidence_trial_v2 as trial
        jobs = json.loads(wire); assert len(jobs) == 1
        ledger = trial.RevisionAttemptLedger(root/'attempts-v2.sqlite3')
        try:
            claim = ledger.db.execute('SELECT claim FROM dispatch_claims WHERE attempt_id=?', (jobs[0]['id'],)).fetchone()
            assert claim is not None, 'provider must see an already committed claim'
            loaded = trial.load_revision(root, 'r1', 'calibration')
            case = loaded['cases'][0]
            inputs, _, _, _ = trial._construct(case, 'obligations', loaded, ledger)
            job = trial._envelope(campaign_id=loaded['identity']['campaign_id'], revision_id='r1',
                attempt_id=jobs[0]['id'], job_id=trial._job_id('calibration',case['id'],'obligations'),
                case_id=case['id'],split='calibration',stage='obligations',input_sha256=inputs['input_sha256'],
                assessment_version=trial.VERSION_V2,inputs=inputs)
            response = json.dumps(worker(job)['payload'])
        finally: ledger.close()
        row = dict(id=jobs[0]['id'], prompt_sha256=hashlib.sha256(jobs[0]['prompt'].encode()).hexdigest(),
            ok=True,response=response,error_class=None,elapsed_ms=12,usage=usage)
        if mode == 'bad_identity': row['id'] = 'forged'
        if mode in ('legacy_success','legacy_failure','legacy_unknown','legacy_missing_usage'):
            del row['error_class']
        if mode == 'legacy_failure': row.update(ok=False,response=None)
        if mode == 'legacy_unknown': row['unrecognized']='unexpected'
        if mode == 'legacy_missing_usage': del row['usage']
        if mode.startswith('object_'): row['response']=json.loads(response)
        if mode == 'object_unknown': row['unrecognized']='unexpected'
        if mode == 'object_failure': row.update(ok=False,error_class='worker_failure')
        if mode == 'object_list': row['response']=[row['response']]
        rows = [] if mode == 'missing_result' else [row]
        return json.dumps(dict(schema_version='semantic-shadow-worker-v1',provider='antigravity',
            model='gemini-3.7-flash-medium',max_output_tokens=3072,timeout_seconds=60,results=rows))
    return execute


def call(root, execute, **kwargs):
    return runner().run_one_canary(root, 'r1', 'calibration-0', worker_sha256=PIN,
        actual_worker_sha256=kwargs.get('actual_pin', PIN), execute_worker=execute,
        **({'allow_legacy_success_error_class':kwargs['allow_legacy']} if 'allow_legacy' in kwargs else {}),
        **({'allow_legacy_object_response':kwargs['allow_object']} if 'allow_object' in kwargs else {}))


def ledger_counts(root):
    from tools.eval import calibrated_evidence_trial_v2 as trial
    ledger = trial.RevisionAttemptLedger(root/'attempts-v2.sqlite3')
    try: return ledger.summary(), ledger.db.execute('SELECT count(*) FROM dispatch_claims').fetchone()[0]
    finally: ledger.close()


def test_one_reserved_claimed_ingested_and_raw_usage_preserved(campaign_v2):
    scope(campaign_v2)
    usage = dict(input_tokens=10,output_tokens=5,thought_tokens=0,cached_tokens=0,total_tokens=15)
    result = call(campaign_v2, callback(campaign_v2, usage=usage))
    assert result['status'] == 'ok'
    assert result['usage'] == usage
    assert result['usage_validity'] == 'observed_valid'
    assert result['elapsed_ms'] == 12
    assert result['dispatch_eligible'] is False and result['promoted'] is False
    summary, claims = ledger_counts(campaign_v2)
    assert summary['reserved'] == summary['completed'] == claims == 1
    assert summary['remaining'] == 499


def test_worker_pin_mismatch_is_rejected_without_reservation_or_callback(campaign_v2):
    scope(campaign_v2)
    def must_not_run(_): pytest.fail('unverified worker executed')
    with pytest.raises(ValueError, match='worker_pin'):
        call(campaign_v2, must_not_run, actual_pin='b'*64)
    assert not (campaign_v2/'attempts-v2.sqlite3').exists()


def test_callback_crash_is_terminal_and_cannot_redispatch(campaign_v2):
    scope(campaign_v2)
    calls = []
    def crash(_): calls.append(1); raise RuntimeError('SECRET_PROVIDER_DETAIL')
    result = call(campaign_v2, crash)
    assert result['status'] == 'failed'
    assert 'SECRET' not in json.dumps(result)
    assert ledger_counts(campaign_v2)[0]['completed'] == 1
    with pytest.raises(ValueError, match='not_new'):
        call(campaign_v2, crash)
    assert calls == [1]


@pytest.mark.parametrize('mode', ['missing_result','bad_identity'])
def test_batch_identity_failure_records_failed_attempt(campaign_v2, mode):
    scope(campaign_v2)
    result = call(campaign_v2, callback(campaign_v2, usage={'total_tokens':15},mode=mode))
    assert result['status'] == 'failed'
    assert result['usage'] is None
    assert ledger_counts(campaign_v2)[0]['revisions']['r1']['failed'] == 1


@pytest.mark.parametrize('usage,validity', [(None,'budget_usage_unavailable'),
    ({'prompt_tokens':10,'completion_tokens':5,'total_tokens':99},'budget_total_inconsistent'),
    ({'total_tokens':True},'budget_usage_invalid')])
def test_invalid_usage_cannot_produce_success(campaign_v2, usage, validity):
    scope(campaign_v2)
    result = call(campaign_v2,callback(campaign_v2,usage=usage))
    assert result['status'] == 'failed'
    assert result['usage_validity'] == validity
    assert result['dispatch_eligible'] is False
    assert ledger_counts(campaign_v2)[0]['revisions']['r1']['failed'] == 1


@pytest.mark.parametrize('change', [dict(dispatch_eligible=True),dict(ai_only=False),dict(formal=True),
    dict(case_ids=['calibration-1']),dict(may_override_guard=True),dict(promoted=True)])
def test_unsafe_or_unbounded_revision_configuration_rejected_before_reserve(campaign_v2,change):
    from tools.eval import calibrated_evidence_trial_v2 as trial
    scope(campaign_v2); path=campaign_v2/'revisions/r1/manifest.json'
    manifest=json.loads(path.read_text());manifest['config'].update(change)
    manifest['manifest_sha256']=trial._manifest_hash(manifest);path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError,match='scope'):
        call(campaign_v2,lambda _:pytest.fail('unsafe config executed'))
    assert ledger_counts(campaign_v2)[0]['reserved'] == 0


def test_canary_reserves_one_without_restricting_revision_case_selection(campaign_v2):
    from tools.eval import calibrated_evidence_trial_v2 as trial
    scope(campaign_v2); path=campaign_v2/'revisions/r1/manifest.json'
    manifest=json.loads(path.read_text());del manifest['config']['case_ids']
    manifest['manifest_sha256']=trial._manifest_hash(manifest);path.write_text(json.dumps(manifest))
    result=call(campaign_v2,callback(campaign_v2,usage={'total_tokens':15}))
    assert result['status']=='ok'
    assert ledger_counts(campaign_v2)[0]['reserved']==1


def test_conflicting_aliases_cannot_hide_invalid_accounting(campaign_v2):
    scope(campaign_v2)
    usage=dict(prompt_tokens=10,input_tokens=99,completion_tokens=5,output_tokens=5,total_tokens=15)
    result=call(campaign_v2,callback(campaign_v2,usage=usage))
    assert result['status']=='failed'
    assert result['usage']==usage
    assert result['usage_validity']=='budget_usage_alias_conflict'


def test_reported_usage_over_configured_cap_is_failed_observation(campaign_v2):
    scope(campaign_v2)
    result=call(campaign_v2,callback(campaign_v2,usage=dict(input_tokens=10,output_tokens=3073,total_tokens=3083)))
    assert result['status']=='failed'
    assert result['usage_validity']=='budget_output_cap'


def test_input_heavy_total_does_not_violate_output_only_cap(campaign_v2):
    scope(campaign_v2)
    usage=dict(input_tokens=8900,output_tokens=100,total_tokens=9000)
    result=call(campaign_v2,callback(campaign_v2,usage=usage))
    assert result['status']=='ok'
    assert result['usage']==usage
    assert result['usage_validity']=='observed_valid'


@pytest.mark.parametrize('allow,status', [(False,'failed'),(True,'ok')])
def test_legacy_success_missing_error_class_requires_explicit_opt_in(campaign_v2,allow,status):
    scope(campaign_v2)
    result=call(campaign_v2,callback(campaign_v2,usage={'total_tokens':15},mode='legacy_success'),allow_legacy=allow)
    assert result['status']==status
    assert ledger_counts(campaign_v2)[0]['completed']==1


@pytest.mark.parametrize('mode', ['legacy_failure','legacy_unknown','legacy_missing_usage'])
def test_legacy_opt_in_does_not_invent_other_worker_metadata(campaign_v2,mode):
    scope(campaign_v2)
    result=call(campaign_v2,callback(campaign_v2,usage={'total_tokens':15},mode=mode),allow_legacy=True)
    assert result['status']=='failed'
    assert result['error'] in ('transport_schema','canary_execution_failed')
    assert ledger_counts(campaign_v2)[0]['revisions']['r1']['failed']==1


def test_legacy_opt_in_does_not_retry_previous_failed_attempt(campaign_v2):
    scope(campaign_v2)
    execute=callback(campaign_v2,usage={'total_tokens':15},mode='legacy_success')
    assert call(campaign_v2,execute)['status']=='failed'
    with pytest.raises(ValueError,match='not_new'):
        call(campaign_v2,execute,allow_legacy=True)
    summary,claims=ledger_counts(campaign_v2)
    assert summary['reserved']==summary['completed']==claims==1


def test_zero_usage_projection_is_unavailable_not_free_usage(campaign_v2):
    scope(campaign_v2)
    usage=dict(input_tokens=0,output_tokens=0,thought_tokens=0,cached_tokens=0,total_tokens=0)
    result=call(campaign_v2,callback(campaign_v2,usage=usage))
    assert result['status']=='failed'
    assert result['usage']==usage
    assert result['usage_validity']=='budget_usage_unavailable'


def test_provider_total_with_hidden_reasoning_is_total_only_not_rejected(campaign_v2):
    scope(campaign_v2)
    usage=dict(input_tokens=260,output_tokens=221,thought_tokens=0,cached_tokens=0,total_tokens=1465)
    result=call(campaign_v2,callback(campaign_v2,usage=usage))
    assert result['status']=='ok'
    assert result['usage']==usage
    assert result['usage_validity']=='observed_total_only'


@pytest.mark.parametrize('usage', [
    dict(input_tokens=10,output_tokens=3073,thought_tokens=0,total_tokens=4000),
    dict(input_tokens=10,output_tokens=20,thought_tokens=0,total_tokens=1),
    dict(input_tokens=10,prompt_tokens=11,output_tokens=20,thought_tokens=0,total_tokens=100),
])
def test_total_only_never_bypasses_output_cap_or_contradictory_counts(campaign_v2,usage):
    scope(campaign_v2)
    result=call(campaign_v2,callback(campaign_v2,usage=usage))
    assert result['status']=='failed'


@pytest.mark.parametrize('allow,status', [(False,'failed'),(True,'ok')])
def test_exact_object_success_response_requires_separate_opt_in(campaign_v2,allow,status):
    scope(campaign_v2)
    result=call(campaign_v2,callback(campaign_v2,usage={'total_tokens':15},mode='object_success'),allow_object=allow)
    assert result['status']==status
    assert ledger_counts(campaign_v2)[0]['completed']==1


@pytest.mark.parametrize('mode', ['object_unknown','object_failure','object_list'])
def test_object_response_opt_in_does_not_coerce_other_worker_shapes(campaign_v2,mode):
    scope(campaign_v2)
    result=call(campaign_v2,callback(campaign_v2,usage={'total_tokens':15},mode=mode),allow_object=True)
    assert result['status']=='failed'
    assert result['error']=='transport_schema'


def test_object_compatibility_canonicalizes_copy_without_mutating_original_dictionary():
    from copy import deepcopy
    batch={'results':[dict(id='a',prompt_sha256='b',ok=True,response={'z':1,'a':['source']},
        error_class=None,elapsed_ms=1,usage={'total_tokens':1})]}
    original=deepcopy(batch)
    adapted=runner()._compatible_worker_copy(batch,allow_legacy_success_error_class=False,
                                              allow_legacy_object_response=True)
    assert adapted['results'][0]['response']=='{"a":["source"],"z":1}'
    assert batch==original
