"""Explicit one-attempt bootstrap canary, never a general dispatch gate.

The controller injects worker execution and supplies the independently checked
actual worker SHA. No network/credentials/CLI adapter is provided. Any future
network CLI must require --allow-bootstrap-canary. Unlike prepare_stage's full
split reservation, this bounded path constructs and reserves only obligations
for the selected calibration case. Claims and failures remain durable.
"""
from copy import deepcopy
import hashlib
import math
from pathlib import Path
import re

from tools.eval import calibrated_evidence_trial_v2 as trial
from tools.eval import calibrated_evidence_transport_v2 as transport
from tools.eval.calibrated_evidence_budget_v2 import BudgetError, _usage

USAGE_KEYS = {'prompt_tokens','completion_tokens','input_tokens','output_tokens',
              'thought_tokens','cached_tokens','total_tokens'}


class CanaryError(ValueError):
    pass


def _fail(category):
    raise CanaryError('canary_'+category) from None


def _scope(loaded, case_id):
    config=loaded['manifest']['config']
    if (config.get('ai_only') is not True or config.get('formal') is not False
        or config.get('dispatch_eligible') is not False
        or config.get('may_override_guard',False) is not False
        or config.get('promoted',False) is not False
        or config.get('shadow_only',True) is not True): _fail('scope')
    selection=config.get('case_ids')
    if selection is not None and (not isinstance(selection,list) or case_id not in selection): _fail('scope')
    case=next((c for c in loaded['cases'] if c['id']==case_id),None)
    if case is None: _fail('scope')
    expected={key:config[key] for key in ('provider','model','max_output_tokens','timeout_seconds') if key in config}
    expected['schema_version']=config.get('schema_version','semantic-shadow-worker-v1')
    try: transport._config(expected)
    except transport.TransportError: _fail('scope')
    return case,expected


def _job(loaded,case,ledger):
    inputs,proposal,deps,blocked=trial._construct(case,'obligations',loaded,ledger)
    if blocked or deps: _fail('authentication')
    jid=trial._job_id('calibration',case['id'],'obligations')
    aid=trial._hash([loaded['identity']['campaign_id'],loaded['manifest']['revision_id'],jid,inputs['input_sha256']])
    job=trial._envelope(campaign_id=loaded['identity']['campaign_id'],revision_id=loaded['manifest']['revision_id'],
        attempt_id=aid,job_id=jid,case_id=case['id'],split='calibration',stage='obligations',
        input_sha256=inputs['input_sha256'],assessment_version=trial.VERSION_V2,inputs=inputs)
    return job,proposal,deps


def _usage_projection(raw,elapsed,attempt_id):
    """Preserve raw names; project only relevant counts for the existing codec."""
    try:
        for left,right in (('prompt_tokens','input_tokens'),('completion_tokens','output_tokens')):
            if isinstance(raw,dict) and left in raw and right in raw and raw[left]!=raw[right]:
                raise BudgetError('budget_usage_alias_conflict')
        _usage(dict(usage=raw,elapsed_ms=elapsed,attempt_id=attempt_id))
        if raw['total_tokens']==0:
            raise BudgetError('budget_usage_unavailable')
        validity='observed_valid'
    except BudgetError as error:
        # Some providers expose an authoritative total that includes hidden
        # reasoning/cache tokens while exposing only input/output subtotals.
        # Preserve those raw fields, but use a conservative total-only codec
        # rather than inventing the missing components or rejecting the DTO.
        if (str(error) == 'budget_total_inconsistent' and isinstance(raw,dict)
            and 'input_tokens' in raw and 'output_tokens' in raw
            and ('thought_tokens' in raw or 'cached_tokens' in raw)
            and type(raw.get('total_tokens')) is int and raw['total_tokens'] >= 0
            and raw['total_tokens'] > raw['input_tokens'] + raw['output_tokens']
            and type(elapsed) in (int,float) and math.isfinite(elapsed) and elapsed >= 0
            and isinstance(attempt_id,str) and attempt_id):
            validity='observed_total_only'
        else:
            validity=str(error)
    # Invalid or arbitrary metadata is never echoed. Recognized numeric fields
    # remain intact, including contradictory values, for observational review.
    observed={k:v for k,v in raw.items() if k in USAGE_KEYS and type(v) is int and v>=0} if isinstance(raw,dict) else None
    codec=None
    if validity in ('observed_valid','observed_total_only'):
        codec={'total_tokens':raw['total_tokens']}
        if validity == 'observed_valid':
            for dst,src in (('prompt_tokens','input_tokens'),('completion_tokens','output_tokens')):
                value=raw.get(dst,raw.get(src))
                if value is not None: codec[dst]=value
    return observed,codec,validity


def _compatible_worker_copy(batch, *, allow_legacy_success_error_class, allow_legacy_object_response):
    """Explicit DTO-only compatibility, leaving original worker data untouched."""
    copied=deepcopy(batch)
    legacy_keys={'id','prompt_sha256','ok','response','elapsed_ms','usage'}
    full_keys=legacy_keys|{'error_class'}
    for row in copied['results']:
        if not isinstance(row,dict): continue
        if (allow_legacy_success_error_class and set(row)==legacy_keys and row['ok'] is True):
            row['error_class']=None
        if (allow_legacy_object_response and set(row)==full_keys and row['ok'] is True
            and row['error_class'] is None and isinstance(row['response'],dict)):
            row['response']=trial._json(row['response'])
    return copied


def run_one_canary(root, revision, case_id, *, worker_sha256, actual_worker_sha256, execute_worker,
                   allow_legacy_success_error_class=False, allow_legacy_object_response=False):
    """Run one new claimed canary; optionally adapt the pinned legacy success DTO.

    Separate opt-ins permit only missing error_class or object-valued response
    on exact successful worker rows. They modify a codec copy, never the raw
    response or old outcome; no failed attempt is automatically retried.
    """
    if (not isinstance(worker_sha256,str) or re.fullmatch('[0-9a-f]{64}',worker_sha256) is None
        or actual_worker_sha256!=worker_sha256): _fail('worker_pin')
    if type(allow_legacy_success_error_class) is not bool or type(allow_legacy_object_response) is not bool: _fail('scope')
    if not callable(execute_worker): _fail('worker_callback')
    loaded=trial.load_revision(root,revision,'calibration')
    case,expected=_scope(loaded,case_id)
    ledger=trial._ledger(root,loaded)
    try:
        job,proposal,deps=_job(loaded,case,ledger)
        reservation=ledger.reserve(campaign_id=job['campaign_id'],revision_id=revision,job_id=job['job_id'],
            input_sha256=job['input_sha256'],stage='obligations',inputs=job['inputs'],proposal=proposal,dependency_attempt_ids=deps)
        if reservation['new_reservation'] is not True: _fail('not_new')
    finally: ledger.close()
    fresh={reservation['attempt_id']}

    def authenticate(candidate):
        current=trial.load_revision(root,revision,'calibration')
        native_case,current_config=_scope(current,case_id)
        if current_config!=expected: _fail('authentication')
        store=trial._ledger(root,current)
        try:
            rebuilt,p,d=_job(current,native_case,store)
            row=store.lookup(revision,rebuilt['job_id'])
            if (trial._json(candidate)!=trial._json(rebuilt) or not row
                or row['attempt_id']!=rebuilt['attempt_id'] or row['inputs']!=rebuilt['inputs']
                or row['proposal']!=p or row['dependency_attempt_ids']!=d or row['outcome'] is not None):
                _fail('authentication')
            return dict(job=rebuilt,newly_reserved=rebuilt['attempt_id'] in fresh,
                        trusted_context=trial._context(current,native_case,{}))
        finally: store.close()

    result={key:job[key] for key in ('version','revision_id','attempt_id','job_id','stage','input_sha256','assessment_version')}
    result.update(status='failed',payload=None,error='canary_failed')
    observed=None;elapsed=None;validity='budget_usage_unavailable';failure=None
    # Everything after reservation is terminal on ordinary exceptions. Identity
    # remains consumed even if export or the callback fails.
    try:
        wire,manifest=transport.serialize_jobs([job],authenticate_job=authenticate,expected_config=expected,
            worker_sha256=worker_sha256,codec_sha256=hashlib.sha256(Path(transport.__file__).read_bytes()).hexdigest())
        store=trial._ledger(root,loaded)
        try: store.claim_dispatch([job['attempt_id']])
        finally: store.close()
        raw=execute_worker(wire)
        batch=transport.strict_json(raw)
        codec_batch=_compatible_worker_copy(batch,
            allow_legacy_success_error_class=allow_legacy_success_error_class,
            allow_legacy_object_response=allow_legacy_object_response)
        observations=[]
        for row in codec_batch['results']:
            metadata,codec_usage,usage_validity=_usage_projection(row['usage'],row['elapsed_ms'],row['id'])
            if usage_validity in ('observed_valid','observed_total_only'):
                output=row['usage'].get('completion_tokens',row['usage'].get('output_tokens'))
                if output is not None and output>expected['max_output_tokens']:
                    usage_validity='budget_output_cap'
            observations.append((metadata,row['elapsed_ms'],usage_validity))
            row['usage']=codec_usage
        parsed=transport.parse_results(trial._json(codec_batch),manifest,authenticate_job=authenticate)
        if len(parsed['results'])!=1 or len(observations)!=1: _fail('batch')
        observed,elapsed,validity=observations[0]
        result=parsed['results'][0]
        if validity not in ('observed_valid','observed_total_only'):
            result.update(status='failed',payload=None,error='canary_usage_invalid')
        failure=result['error']
    except Exception as error:
        failure=str(error) if isinstance(error,(transport.TransportError,CanaryError)) else 'canary_execution_failed'
    trial.ingest_stage(root,revision,'obligations',[result],split='calibration')
    return dict(version='calibrated-bootstrap-canary-v2',attempt_id=job['attempt_id'],status=result['status'],
        error=failure,usage=observed,elapsed_ms=elapsed,usage_validity=validity,
        usage_independently_verified=False,shadow_only=True,may_override_guard=False,
        dispatch_eligible=False,promoted=False)
