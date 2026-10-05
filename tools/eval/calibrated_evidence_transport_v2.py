"""Pure worker codec. Trusted caller owns durable once-only dispatch claims.

No network, ledger writes, environment reads, retries, or provider clients.
``authenticate_job`` must reconstruct the whole coordinator job and return
{job, newly_reserved, trusted_context}; flags in provider/job JSON are never
authority. The caller must durably consume its export claim before export.
"""
from copy import deepcopy
import hashlib
import json
import math
import re

from traffic_rag.runtime.evidence_augmentation import canonical_json, canonical_digest
from tools.eval.calibrated_assessments import validate_stage_result_v2, VERSION_V2
from tools.eval.paired_evidence_assessments import validate_paired_stage_input_v2, validate_paired_stage_result_v2

VERSION = 'calibrated-evidence-transport-v2'
CONFIG_KEYS = ('schema_version', 'provider', 'model', 'max_output_tokens', 'timeout_seconds')
JOB_KEYS = ('version','campaign_id','revision_id','attempt_id','job_id','case_id','split','stage','input_sha256','assessment_version','inputs','shadow_only','may_override_guard','dispatch_eligible','promoted')


class TransportError(ValueError):
    """Only fixed nonsecret categories escape the adapter."""


def _fail(category):
    raise TransportError(category) from None


def _keys(value, keys):
    if not isinstance(value, dict) or set(value) != set(keys):
        _fail('transport_schema')


def _pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            _fail('transport_json')
        out[key] = value
    return out


def strict_json(raw):
    try:
        if isinstance(raw, bytes):
            raw = raw.decode('utf-8', errors='strict')
        if not isinstance(raw, str):
            _fail('transport_json')
        raw.encode('utf-8', errors='strict')
        value = json.loads(raw, object_pairs_hook=_pairs, parse_constant=lambda _: _fail('transport_json'))
        def finite(v):
            if isinstance(v, float) and not math.isfinite(v):
                _fail('transport_json')
            if isinstance(v, str):
                v.encode('utf-8', errors='strict')
            elif isinstance(v, list):
                for item in v: finite(item)
            elif isinstance(v, dict):
                for k, item in v.items(): finite(k); finite(item)
        finite(value)
        return value
    except (ValueError, TypeError, UnicodeError, RecursionError):
        _fail('transport_json')


def _sha(raw):
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def _pin(value):
    if not isinstance(value, str) or re.fullmatch('[0-9a-f]{64}', value) is None:
        _fail('transport_pin')


def _config(config):
    _keys(config, CONFIG_KEYS)
    if any(not isinstance(config[k], str) or not config[k] for k in CONFIG_KEYS[:3]):
        _fail('transport_config')
    if config['model'] != 'gemini-3.7-flash-medium' or type(config['max_output_tokens']) is not int or config['max_output_tokens'] != 3072 or type(config['timeout_seconds']) is not int or config['timeout_seconds'] != 60:
        _fail('transport_config')


def serialize_jobs(jobs, *, authenticate_job, expected_config, worker_sha256, codec_sha256, budget_proof_sha256=None):
    """Return exact worker-list bytes and a separate trusted manifest.

    Configuration literals and public snapshot digests are supplied explicitly;
    this function does not claim that synthetic pins authenticate a live worker.
    """
    _config(expected_config); _pin(worker_sha256); _pin(codec_sha256)
    if budget_proof_sha256 is not None: _pin(budget_proof_sha256)
    if not isinstance(jobs, list): _fail('transport_schema')
    wire, entries, seen = [], [], set()
    for job in jobs:
        try:
            authority = authenticate_job(deepcopy(job))
            _keys(authority, ('job','newly_reserved','trusted_context'))
            if authority['newly_reserved'] is not True or canonical_json(authority['job']) != canonical_json(job):
                _fail('transport_reservation')
            _keys(job, JOB_KEYS)
            aid = job['attempt_id']
            if not isinstance(aid, str) or not aid or aid in seen: _fail('transport_identity')
            seen.add(aid)
            if job['version'] != 'calibrated-evidence-trial-v2' or job['assessment_version'] != VERSION_V2 or job['input_sha256'] != job['inputs']['input_sha256']:
                _fail('transport_identity')
            inputs = job['inputs']
            if job['stage'] in ('support','coverage'):
                validate_paired_stage_input_v2(job['stage'], inputs, trusted_context=authority['trusted_context'])
            elif inputs['input_sha256'] != canonical_digest({k:v for k,v in inputs.items() if k != 'input_sha256'}):
                _fail('transport_identity')
            prompt = inputs['prompt']; prompt_hash = _sha(prompt)
            wire.append({'id':aid,'prompt':prompt})
            entries.append(dict(job=deepcopy(job),prompt_sha256=prompt_hash))
        except TransportError:
            raise
        except Exception:
            _fail('transport_authentication')
    manifest = dict(version=VERSION,expected_config=deepcopy(expected_config),worker_sha256=worker_sha256,codec_sha256=codec_sha256,budget_proof_sha256=budget_proof_sha256,entries=entries)
    manifest['manifest_sha256'] = canonical_digest(manifest)
    return canonical_json(wire).encode('utf-8'), manifest


def _diagnostics(row):
    elapsed = row['elapsed_ms']
    if type(elapsed) not in (int,float) or not math.isfinite(elapsed) or elapsed < 0:
        _fail('transport_diagnostics')
    usage = row['usage']
    if usage is not None:
        if not isinstance(usage, dict) or not set(usage) <= {'prompt_tokens','completion_tokens','total_tokens'} or any(type(v) is not int or v < 0 for v in usage.values()):
            _fail('transport_diagnostics')


def parse_results(raw, manifest, *, authenticate_job):
    """Authenticate entire batch before stage parsing; per-row failures atomic."""
    _keys(manifest, ('version','expected_config','worker_sha256','codec_sha256','budget_proof_sha256','entries','manifest_sha256'))
    if manifest['version'] != VERSION or manifest['manifest_sha256'] != canonical_digest({k:v for k,v in manifest.items() if k != 'manifest_sha256'}):
        _fail('transport_manifest')
    _config(manifest['expected_config']); _pin(manifest['worker_sha256']); _pin(manifest['codec_sha256'])
    if manifest['budget_proof_sha256'] is not None: _pin(manifest['budget_proof_sha256'])
    batch = strict_json(raw); _keys(batch, (*CONFIG_KEYS,'results'))
    if {k:batch[k] for k in CONFIG_KEYS} != manifest['expected_config']:
        _fail('transport_config')
    if not isinstance(batch['results'], list): _fail('transport_schema')
    if not isinstance(manifest['entries'], list): _fail('transport_schema')
    try:
        for entry in manifest['entries']:
            if not isinstance(entry, dict) or set(entry) != {'job','prompt_sha256'}:
                _fail('transport_schema')
            _keys(entry['job'], JOB_KEYS)
            _pin(entry['prompt_sha256'])
    except (KeyError, TypeError):
        _fail('transport_schema')
    entries = {e['job']['attempt_id']:e for e in manifest['entries']}
    if len(entries) != len(manifest['entries']): _fail('transport_identity')
    rows, contexts = {}, {}
    for row in batch['results']:
        _keys(row, ('id','prompt_sha256','ok','response','error_class','elapsed_ms','usage'))
        aid=row['id']
        if not isinstance(aid,str) or aid not in entries or aid in rows or type(row['ok']) is not bool:
            _fail('transport_identity')
        if row['prompt_sha256'] != entries[aid]['prompt_sha256']: _fail('transport_identity')
        _diagnostics(row)
        if row['ok'] and (not isinstance(row['response'],str) or row['error_class'] is not None): _fail('transport_schema')
        if not row['ok'] and (row['response'] is not None or not isinstance(row['error_class'],str)): _fail('transport_schema')
        rows[aid]=row
    if set(rows) != set(entries): _fail('transport_identity')
    for aid, entry in entries.items():
        try:
            auth=authenticate_job(deepcopy(entry['job']))
            if canonical_json(auth['job']) != canonical_json(entry['job']): _fail('transport_authentication')
            contexts[aid]=auth['trusted_context']
        except Exception:
            _fail('transport_authentication')
    results, diagnostics = [], []
    for aid, entry in entries.items():
        job=entry['job']; row=rows[aid]
        result={k:job[k] for k in ('version','revision_id','attempt_id','job_id','stage','input_sha256','assessment_version')}
        payload=None; error='worker_failed'
        if row['ok']:
            try:
                payload=strict_json(row['response'])
                if job['stage'] in ('support','coverage'):
                    validate_paired_stage_result_v2(job['stage'],payload,job['inputs'],trusted_context=contexts[aid])
                else: validate_stage_result_v2(job['stage'],payload,job['inputs'])
                error=None
            except Exception:
                payload=None; error='stage_payload_invalid'
        result.update(status='ok' if error is None else 'failed',payload=payload,error=error)
        results.append(result)
        diagnostics.append(dict(attempt_id=aid,elapsed_ms=row['elapsed_ms'],usage=deepcopy(row['usage'])))
    return dict(results=results,diagnostics=diagnostics,dispatch_eligible=False)


def dispatch_gate(proof):
    """Until controller pins exact tokenizer/cap evidence no proof authorizes calls."""
    return {'dispatch_eligible':False,'reason':'budget_proof_unavailable'}
