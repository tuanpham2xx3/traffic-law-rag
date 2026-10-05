"""Measured worker-usage budget proof; estimates never authorize dispatch."""
import hashlib
import json
import math


class BudgetError(ValueError):
    pass


CONFIG_KEYS = ('schema_version', 'provider', 'model', 'max_output_tokens', 'timeout_seconds')


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _digest(value):
    return hashlib.sha256(_canonical(value).encode()).hexdigest()


def _usage(row):
    usage = row.get('usage') if isinstance(row, dict) else None
    if not isinstance(usage, dict) or not usage or set(usage) - {'prompt_tokens', 'completion_tokens', 'input_tokens', 'output_tokens', 'thought_tokens', 'cached_tokens', 'total_tokens'}:
        raise BudgetError('budget_usage_unavailable')
    # bool is an int subclass, but is never valid token usage.
    if any(type(v) is not int or v < 0 for v in usage.values()):
        raise BudgetError('budget_usage_invalid')
    if 'total_tokens' not in usage:
        raise BudgetError('budget_total_missing')
    # A worker's raw field names are evidence and must remain intact.  Where
    # both sides of a total are supplied, reject contradictory accounting.
    prompt = usage.get('prompt_tokens', usage.get('input_tokens'))
    completion = usage.get('completion_tokens', usage.get('output_tokens'))
    if prompt is not None and completion is not None and usage['total_tokens'] != prompt + completion:
        raise BudgetError('budget_total_inconsistent')
    elapsed = row.get('elapsed_ms')
    if type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0:
        raise BudgetError('budget_elapsed_invalid')
    attempt = row.get('attempt_id')
    if not isinstance(attempt, str) or not attempt:
        raise BudgetError('budget_attempt_invalid')
    return usage, elapsed, attempt


def measure_budget(rows, *, config):
    if not isinstance(rows, list) or not rows or not isinstance(config, dict) or set(config) != set(CONFIG_KEYS):
        raise BudgetError('budget_schema')
    samples = []
    for row in rows:
        usage, elapsed, attempt = _usage(row)
        samples.append({'attempt_id': attempt, 'usage': dict(usage), 'elapsed_ms': elapsed})
    if len({s['attempt_id'] for s in samples}) != len(samples):
        raise BudgetError('budget_duplicate_attempt')
    totals = sorted(s['usage']['total_tokens'] for s in samples)
    elapsed = sorted(s['elapsed_ms'] for s in samples)
    worst = max(samples, key=lambda s: (s['usage']['total_tokens'], s['elapsed_ms']))
    body = {'version': 'calibrated-evidence-budget-v2', 'config': dict(config), 'samples': len(samples), 'sample_ids': [s['attempt_id'] for s in samples], 'worst_case': {'attempt_id': worst['attempt_id'], 'total_tokens': worst['usage']['total_tokens'], 'elapsed_ms': worst['elapsed_ms'], 'usage': worst['usage']}, 'total_tokens': totals, 'elapsed_ms': elapsed}
    body['proof_sha256'] = _digest(body)
    return body


def validate_budget_proof(proof, *, expected_config, cap):
    if not isinstance(proof, dict) or proof.get('version') != 'calibrated-evidence-budget-v2' or proof.get('config') != expected_config:
        raise BudgetError('budget_proof_invalid')
    if type(cap) is not int or cap <= 0 or type(proof.get('samples')) is not int or proof['samples'] <= 0:
        raise BudgetError('budget_proof_invalid')
    if proof.get('proof_sha256') != _digest({k: v for k, v in proof.items() if k != 'proof_sha256'}):
        raise BudgetError('budget_proof_hash')
    if proof['samples'] > cap or not isinstance(proof.get('sample_ids'), list) or len(proof['sample_ids']) != proof['samples']:
        raise BudgetError('budget_cap')
    worst = proof.get('worst_case', {})
    if not isinstance(worst, dict) or not isinstance(worst.get('usage'), dict):
        raise BudgetError('budget_proof_invalid')
    usage = worst['usage']
    completion = usage.get('completion_tokens', usage.get('output_tokens'))
    if completion is not None and completion > expected_config['max_output_tokens']:
        raise BudgetError('budget_output_cap')
    if usage.get('total_tokens', -1) > expected_config['max_output_tokens']:
        raise BudgetError('budget_output_cap')
    return True


def dispatch_gate(proof):
    # A self-hashed object is only an observational integrity record.  This
    # module has no independently pinned worker/config or trusted worst-case
    # canary contract, so it can never authorize provider dispatch.
    if not isinstance(proof, dict) or proof.get('version') != 'calibrated-evidence-budget-v2' or 'proof_sha256' not in proof:
        return {'dispatch_eligible': False, 'reason': 'budget_proof_unavailable'}
    try:
        validate_budget_proof(proof, expected_config=proof.get('config'), cap=500)
    except BudgetError:
        return {'dispatch_eligible': False, 'reason': 'budget_proof_invalid'}
    return {'dispatch_eligible': False, 'reason': 'trusted_budget_contract_unavailable'}
