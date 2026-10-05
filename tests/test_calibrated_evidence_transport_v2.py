"""Pure synthetic transport boundaries; no provider imports or calls."""
import importlib.util
import pytest
import json
from copy import deepcopy


def setup_transport():
    from tests.test_paired_evidence_assessments import prepared
    from tools.eval import calibrated_evidence_transport_v2 as m
    from tools.eval.calibrated_evidence_trial_v2 import _envelope
    _, ctx, _, inp, payload = prepared()
    job = _envelope(campaign_id='fake',revision_id='fake-r',attempt_id='fake-a',job_id='fake-j',case_id='c1',split='calibration',stage='support',input_sha256=inp['input_sha256'],assessment_version='calibrated-assessments-shadow-v2',inputs=inp)
    config=dict(schema_version='semantic-shadow-worker-v1',provider='FAKE-Antigravity',model='gemini-3.7-flash-medium',max_output_tokens=3072,timeout_seconds=60)
    def auth(candidate):
        return dict(job=deepcopy(job),newly_reserved=True,trusted_context=ctx)
    wire, manifest=m.serialize_jobs([job],authenticate_job=auth,expected_config=config,worker_sha256='a'*64,codec_sha256='b'*64)
    batch=dict(config,results=[dict(id='fake-a',prompt_sha256=manifest['entries'][0]['prompt_sha256'],ok=True,response=json.dumps(payload),error_class=None,elapsed_ms=0,usage={'completion_tokens':100})])
    return m, job, auth, wire, manifest, batch


def test_native_paired_worker_roundtrip():
    m, job, auth, wire, manifest, batch=setup_transport()
    assert json.loads(wire)==[{'id':'fake-a','prompt':job['inputs']['prompt']}]
    out=m.parse_results(json.dumps(batch).encode(),manifest,authenticate_job=auth)
    assert out['results'][0]['status']=='ok'
    assert set(out['results'][0]['payload'])=={'original','augmented'}
    assert out['dispatch_eligible'] is False


@pytest.mark.parametrize('change',['foreign','missing','duplicate','hash','model','cap','elapsed','usage'])
def test_batch_drift_rejected_before_any_result(change):
    m, _, auth, _, manifest, batch=setup_transport()
    if change=='foreign':batch['results'][0]['id']='foreign'
    if change=='missing':batch['results']=[]
    if change=='duplicate':batch['results']*=2
    if change=='hash':batch['results'][0]['prompt_sha256']='c'*64
    if change=='model':batch['model']='other'
    if change=='cap':batch['max_output_tokens']=8192
    if change=='elapsed':batch['results'][0]['elapsed_ms']=-1
    if change=='usage':batch['results'][0]['usage']={'secret':'SECRET'}
    with pytest.raises(m.TransportError):m.parse_results(json.dumps(batch).encode(),manifest,authenticate_job=auth)


@pytest.mark.parametrize('response',['{"original":', '```json\n{}\n```','{} trailing','{"x":1,"x":2}'])
def test_bad_stage_document_has_fixed_failed_envelope(response):
    m, _, auth, _, manifest, batch=setup_transport()
    batch['results'][0]['response']=response
    result=m.parse_results(json.dumps(batch).encode(),manifest,authenticate_job=auth)['results'][0]
    assert result['status']=='failed' and result['payload'] is None
    assert result['error']=='stage_payload_invalid'


def test_swapped_pack_hash_and_worker_secret_fail_closed():
    m, _, auth, _, manifest, batch=setup_transport()
    payload=json.loads(batch['results'][0]['response'])
    payload['original']['pack_sha256']=payload['augmented']['pack_sha256']
    batch['results'][0]['response']=json.dumps(payload)
    assert m.parse_results(json.dumps(batch).encode(),manifest,authenticate_job=auth)['results'][0]['payload'] is None
    batch['results'][0].update(ok=False,response=None,error_class='SECRET https://password')
    assert 'SECRET' not in json.dumps(m.parse_results(json.dumps(batch).encode(),manifest,authenticate_job=auth))


def test_pending_job_cannot_be_reexported_and_forged_job_rejected():
    m, job, auth, _, _, _=setup_transport()
    def pending(candidate):
        value=auth(candidate);value['newly_reserved']=False;return value
    for callback,candidate in [(pending,job),(auth,dict(job,attempt_id='forged'))]:
        with pytest.raises(m.TransportError):m.serialize_jobs([candidate],authenticate_job=callback,expected_config=dict(schema_version='semantic-shadow-worker-v1',provider='FAKE',model='gemini-3.7-flash-medium',max_output_tokens=3072,timeout_seconds=60),worker_sha256='a'*64,codec_sha256='b'*64)


def test_malformed_manifest_is_fixed_transport_error():
    m, _, auth, _, manifest, batch = setup_transport()
    manifest['entries'] = [{}]
    with pytest.raises(m.TransportError):
        m.parse_results(json.dumps(batch), manifest, authenticate_job=auth)


def test_unpinned_budget_proof_is_rejected():
    m, _, auth, _, manifest, batch = setup_transport()
    manifest['budget_proof_sha256'] = 'not-a-sha'
    manifest['manifest_sha256'] = m.canonical_digest({k:v for k,v in manifest.items() if k != 'manifest_sha256'})
    with pytest.raises(m.TransportError):
        m.parse_results(json.dumps(batch), manifest, authenticate_job=auth)


def test_transport_available():
    assert importlib.util.find_spec('tools.eval.calibrated_evidence_transport_v2') is not None


@pytest.mark.parametrize('raw', [b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}', b'\xff', b'{} trailing', b'```json\n{}\n```'])
def test_strict_json_rejects_ambiguous_or_incomplete_documents(raw):
    from tools.eval.calibrated_evidence_transport_v2 import strict_json, TransportError
    with pytest.raises(TransportError, match='transport_json'):
        strict_json(raw)


def test_unicode_document_and_budget_unavailability():
    from tools.eval.calibrated_evidence_transport_v2 import strict_json, dispatch_gate
    assert strict_json('{"quote":"Việt Nam 😀"}'.encode()) == {'quote': 'Việt Nam 😀'}
    assert dispatch_gate(None) == {'dispatch_eligible': False, 'reason': 'budget_proof_unavailable'}
