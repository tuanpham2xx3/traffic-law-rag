"""Offline batch authentication with real coordinator dependency replay."""
from copy import deepcopy
import json

import pytest

from tests.test_calibrated_evidence_trial_v2 import campaign_v2, initial, worker, select_one
from tools.eval import calibrated_evidence_trial_v2 as trial
from tools.eval import calibrated_evidence_transport_v2 as transport


def authenticator():
    from tools.eval import dispatch_stage_batch_v2
    assert hasattr(dispatch_stage_batch_v2, 'authenticate_reserved_job'), 'coordinator authentication helper missing'
    return dispatch_stage_batch_v2.authenticate_reserved_job


def support_job(root):
    select_one(root)
    initial(root)
    return trial.prepare_stage(root,'r1','support','calibration')['jobs'][0]


def test_support_authentication_replays_verified_initial_context(campaign_v2):
    job=support_job(campaign_v2)
    loaded=trial.load_revision(campaign_v2,'r1','calibration')
    ledger=trial._ledger(campaign_v2,loaded)
    try:
        auth=authenticator()(loaded,ledger,job)
        assert auth['job']==job
        assert auth['newly_reserved'] is True
        assert set(auth['trusted_context'].prior)==set(trial.INITIAL)
        wire,manifest=transport.serialize_jobs([job],authenticate_job=lambda candidate:authenticator()(loaded,ledger,candidate),
            expected_config=dict(schema_version='semantic-shadow-worker-v1',provider='antigravity',
                model='gemini-3.7-flash-medium',max_output_tokens=3072,timeout_seconds=60),
            worker_sha256='a'*64,codec_sha256='b'*64)
        assert wire and manifest['entries'][0]['job']==job
    finally: ledger.close()


@pytest.mark.parametrize('field', ['campaign_id','revision_id','case_id','split','stage',
    'attempt_id','input_sha256','assessment_version','dispatch_eligible','promoted','may_override_guard'])
def test_candidate_identity_and_authority_drift_rejected(campaign_v2,field):
    job=support_job(campaign_v2); candidate=deepcopy(job)
    candidate[field]=True if field in ('dispatch_eligible','promoted','may_override_guard') else 'forged'
    loaded=trial.load_revision(campaign_v2,'r1','calibration');ledger=trial._ledger(campaign_v2,loaded)
    try:
        with pytest.raises(transport.TransportError):authenticator()(loaded,ledger,candidate)
    finally:ledger.close()


def test_candidate_prompt_drift_is_rejected(campaign_v2):
    job=support_job(campaign_v2);job['inputs']['prompt']+=' forged'
    loaded=trial.load_revision(campaign_v2,'r1','calibration');ledger=trial._ledger(campaign_v2,loaded)
    try:
        with pytest.raises(transport.TransportError):authenticator()(loaded,ledger,job)
    finally:ledger.close()


@pytest.mark.parametrize('fault', ['missing','failed','tampered'])
def test_unverified_initial_assessment_cannot_authenticate_support(campaign_v2,fault):
    job=support_job(campaign_v2)
    loaded=trial.load_revision(campaign_v2,'r1','calibration');ledger=trial._ledger(campaign_v2,loaded)
    try:
        aid=ledger.lookup('r1',trial._job_id('calibration',job['case_id'],'obligations'))['attempt_id']
        value=None if fault=='missing' else trial._json(dict(status='failed',assessment=None,failure='external_failure'))
        if fault=='tampered': value=trial._json(dict(status='ok',assessment={'forged':True},failure=None))
        ledger.db.execute('UPDATE attempts SET outcome=? WHERE attempt_id=?',(value,aid))
        with pytest.raises(transport.TransportError):authenticator()(loaded,ledger,job)
    finally:ledger.close()


def test_completed_or_unknown_reservation_is_rejected(campaign_v2):
    job=support_job(campaign_v2)
    trial.ingest_stage(campaign_v2,'r1','support',[worker(job)],split='calibration')
    loaded=trial.load_revision(campaign_v2,'r1','calibration');ledger=trial._ledger(campaign_v2,loaded)
    try:
        with pytest.raises(transport.TransportError):authenticator()(loaded,ledger,job)
        candidate=deepcopy(job);candidate['job_id']='unknown'
        with pytest.raises(transport.TransportError):authenticator()(loaded,ledger,candidate)
    finally:ledger.close()


def configured_support(root):
    path=root/'revisions/r1/manifest.json';manifest=json.loads(path.read_text())
    manifest['config'].update(provider='antigravity',model='gemini-3.7-flash-medium',
                              max_output_tokens=3072,timeout_seconds=60)
    manifest['manifest_sha256']=trial._manifest_hash(manifest);path.write_text(json.dumps(manifest))
    return support_job(root)


def test_preclaim_authentication_failure_leaves_pending_reservation(campaign_v2,monkeypatch):
    from tools.eval import dispatch_stage_batch_v2 as dispatch
    job=configured_support(campaign_v2)
    class Files:
        def download_file(self,_): return b'worker source'
    class Sandbox: fs=Files()
    class Client:
        def get(self,_): return Sandbox()
    monkeypatch.setattr(dispatch,'_client',lambda:Client())
    def fail_auth(*_): raise transport.TransportError('transport_authentication')
    monkeypatch.setattr(dispatch,'authenticate_reserved_job',fail_auth)
    with pytest.raises(transport.TransportError):dispatch.dispatch(campaign_v2,'r1','calibration','support')
    ledger=trial.RevisionAttemptLedger(campaign_v2/'attempts-v2.sqlite3')
    try:
        assert ledger.lookup('r1',job['job_id'])['outcome'] is None
        assert ledger.db.execute('SELECT count(*) FROM dispatch_claims').fetchone()[0]==0
    finally:ledger.close()


def test_postclaim_execution_failure_is_terminal_without_retry(campaign_v2,monkeypatch):
    from tools.eval import dispatch_stage_batch_v2 as dispatch
    job=configured_support(campaign_v2)
    class Files:
        def download_file(self,_): return b'worker source'
        def upload_file(self,*_): pass
        def delete_file(self,*_): pass
    class Process:
        def exec(self,*_,**__): raise RuntimeError('offline transport failure')
    class Sandbox: fs=Files();process=Process()
    class Client:
        def get(self,_): return Sandbox()
    monkeypatch.setattr(dispatch,'_client',lambda:Client())
    with pytest.raises(RuntimeError):dispatch.dispatch(campaign_v2,'r1','calibration','support')
    ledger=trial.RevisionAttemptLedger(campaign_v2/'attempts-v2.sqlite3')
    try:
        assert ledger.lookup('r1',job['job_id'])['outcome']['status']=='failed'
        assert ledger.db.execute('SELECT count(*) FROM dispatch_claims').fetchone()[0]==1
    finally:ledger.close()
