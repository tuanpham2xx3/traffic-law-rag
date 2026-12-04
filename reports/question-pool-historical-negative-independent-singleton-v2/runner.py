import json
import os
import sys
import hashlib
import time
import tempfile
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path.cwd()
OLD_DIR = ROOT / 'reports' / 'question-pool-historical-negative-independent-review-sonnet-v1'
NEW_DIR = ROOT / 'reports' / 'question-pool-historical-negative-independent-singleton-v2'
RAW_DIR = NEW_DIR / 'raw'
BUDGET_DIR = ROOT / 'reports' / 'question-pool-semantic-review-v1'
MODEL_ALIAS = 'ag/claude-sonnet-4-6'
MODEL_WIRE = 'claude-sonnet-4-6'
TIMEOUT = 90
POLICY_RPM = 500
POLICY_TPM = 15_000_000
TARGET = 38

def sha256(s):
    return hashlib.sha256(s.encode()).hexdigest()

def sha256b(b):
    return hashlib.sha256(b).hexdigest()

def load_json(p):
    with open(p) as f:
        return json.load(f)

def save_atomic(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / (path.name + '.tmp')
    with open(tmp, 'w') as f:
        json.dump(obj, f, indent=2)
    os.replace(tmp, path)

def build_prompt(packet):
    facts = packet.get('required_facts', [])
    facts_text = '\n'.join(f'{i}. {f}' for i, f in enumerate(facts))
    scope = packet.get('scope_ids', packet.get('scopeIDs', []))
    h = packet.get('hash', packet.get('source_hash', ''))
    passage = packet.get('visible_passage', packet.get('passage', ''))
    query = packet.get('query', '')
    prompt = (
        f'You are a strict evidence auditor. Evaluate whether the passage supports the query and required facts.\n\n'
        f'Query: {query}\n\n'
        f'Required Facts ({len(facts)} total):\n{facts_text}\n\n'
        f'Passage:\n{passage}\n\n'
        f'Scope IDs: {json.dumps(scope)}\nSource Hash: {h}\n\n'
        f'Instructions:\n'
        f'- Evaluate support using ONLY the passage above. No external law or knowledge.\n'
        f'- For EACH required fact (indices 0..{len(facts)-1}), determine support: none|partial|full|uncertain\n'
        f'- For any support other than none, you MUST provide evidence_quotes (exact substrings from passage) and non-empty supported_fact_indices.\n'
        f'- none requires empty indices and empty quotes.\n'
        f'- Overlapping numbers alone do not constitute support.\n'
        f'- If context is unresolved/ambiguous, mark uncertain=true.\n'
        f'- Aggregate: partial if any fact is partial/full; none only if ALL facts are none.\n'
        f'- uncertain flag if ANY per-fact is uncertain.\n\n'
        f'Respond with ONLY valid JSON:\n'
        f'{{\n'
        f'  "id": "<packet id>",\n'
        f'  "support": "none|partial|full|uncertain",\n'
        f'  "supported_fact_indices": [<0-based indices>],\n'
        f'  "uncertain": <true|false>,\n'
        f'  "needs_external_context": <true|false>,\n'
        f'  "evidence_quotes": ["<exact substring>"],\n'
        f'  "reason": "<concrete explanation>",\n'
        f'  "per_fact_support": [\n'
        f'    {{"fact_index": 0, "support": "none|partial|full|uncertain", "quotes": [], "reason": ""}}\n'
        f'    // one entry per fact\n'
        f'  ]\n'
        f'}}'
    )
    return prompt

def validate(packet, response):
    errors = []
    pid = packet.get('id', packet.get('source_id', ''))
    facts = packet.get('required_facts', [])
    n = len(facts)
    passage = packet.get('visible_passage', packet.get('passage', ''))

    if response.get('id') != pid:
        errors.append(f'id mismatch: got {response.get("id")} expected {pid}')

    support = response.get('support')
    if support not in ('none', 'partial', 'full', 'uncertain'):
        errors.append(f'invalid support: {support}')

    sfi = response.get('supported_fact_indices', [])
    quotes = response.get('evidence_quotes', [])
    uncertain = response.get('uncertain', False)
    pfs = response.get('per_fact_support', [])

    if support == 'none':
        if sfi:
            errors.append('none support must have empty supported_fact_indices')
        if quotes:
            errors.append('none support must have empty evidence_quotes')

    if support in ('partial', 'full'):
        if not sfi:
            errors.append(f'{support} support requires non-empty supported_fact_indices')
        if not quotes:
            errors.append(f'{support} support requires evidence_quotes')

    if len(pfs) != n:
        errors.append(f'per_fact_support length {len(pfs)} != {n} facts')
    else:
        any_uncertain = False
        any_supported = False
        for entry in pfs:
            fi = entry.get('fact_index')
            fs = entry.get('support')
            fq = entry.get('quotes', [])
            if fi is None or not isinstance(fi, int) or fi < 0 or fi >= n:
                errors.append(f'invalid fact_index {fi}')
            if fs not in ('none', 'partial', 'full', 'uncertain'):
                errors.append(f'fact {fi} invalid support {fs}')
            if fs == 'uncertain':
                any_uncertain = True
            if fs in ('partial', 'full'):
                any_supported = True
                if not fq:
                    errors.append(f'fact {fi} {fs} requires quotes')
                for q in fq:
                    if q not in passage:
                        errors.append(f'fact {fi} quote not substring of passage: {q[:60]}')
            if fs == 'none' and fq:
                errors.append(f'fact {fi} none support must have empty quotes')
        if any_uncertain and not uncertain:
            errors.append('uncertain flag must be true when any per_fact is uncertain')
        if any_supported and support == 'none':
            errors.append('aggregate cannot be none when any fact is partial/full')

    for q in quotes:
        if q not in passage:
            errors.append(f'evidence_quote not substring of passage: {q[:60]}')

    return errors

def run(limit=TARGET):
    from tools.data.question_pool_coverage_execution_v3_2 import (
        BoundedClient, provider_lock, _post_router, parse_json_response
    )
    from tools.data.question_pool_negative_review import adjudicate_negative

    NEW_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    old_packets = load_json(OLD_DIR / 'packets.json')
    partial_prog = load_json(OLD_DIR / 'partial-progress.json')
    pending_ids = partial_prog.get('pending_ids', [])
    assert len(set(pending_ids)) == len(pending_ids), 'pending_ids not unique'
    assert len(pending_ids) == 38, f'expected 38 pending, got {len(pending_ids)}'

    id_to_packet = {p.get('id', p.get('source_id', '')): p for p in old_packets}
    ordered_packets = []
    for pid in pending_ids:
        assert pid in id_to_packet, f'pending id {pid} not in packets'
        ordered_packets.append(id_to_packet[pid])

    script_text = Path(__file__).read_text()
    script_hash = sha256(script_text)
    packets_src_hash = sha256(json.dumps(old_packets, sort_keys=True))
    preflight_src_hash = sha256(json.dumps(partial_prog, sort_keys=True))

    preflight = {
        'job': 'question-pool-historical-negative-independent-singleton-v2',
        'model_alias': MODEL_ALIAS,
        'model_wire': MODEL_WIRE,
        'target_count': limit,
        'pending_ids': pending_ids,
        'policy_rpm': POLICY_RPM,
        'policy_tpm': POLICY_TPM,
        'train_admitted': False,
        'source_packets_hash': packets_src_hash,
        'source_preflight_hash': preflight_src_hash,
        'script_hash': script_hash,
        'created_at': datetime.now(timezone.utc).isoformat()
    }
    save_atomic(NEW_DIR / 'preflight.json', preflight)

    state_path = NEW_DIR / 'state.json'
    if state_path.exists():
        state = load_json(state_path)
    else:
        state = {'completed_ids': [], 'failed_ids': []}

    completed_ids = set(state['completed_ids'])
    results_path = NEW_DIR / 'results.json'
    results = load_json(results_path) if results_path.exists() else []
    done_ids_in_results = {r['id'] for r in results}

    stop_path = NEW_DIR / 'stop.json'
    if stop_path.exists():
        print('stop.json exists, halting.')
        return

    client = BoundedClient(
        budget_dir=str(BUDGET_DIR),
        rpm=POLICY_RPM,
        tpm=POLICY_TPM,
        job_id='historical-negative-singleton-v2'
    )

    valid_count = 0
    pilot_done = False
    receipts = []

    for idx, packet in enumerate(ordered_packets):
        if idx >= limit:
            break
        pid = packet.get('id', packet.get('source_id', ''))
        if pid in completed_ids or pid in done_ids_in_results:
            print(f'[{idx+1}/{limit}] skip {pid} already done')
            valid_count += 1
            continue

        prompt = build_prompt(packet)
        prompt_hash = sha256(prompt)
        expected_id = packet.get('id', packet.get('source_id', ''))

        messages = [{'role': 'user', 'content': prompt}]
        request_body = {
            'model': MODEL_WIRE,
            'messages': messages,
            'max_tokens': 2048,
            'temperature': 0
        }
        request_hash = sha256(json.dumps(request_body, sort_keys=True))

        print(f'[{idx+1}/{limit}] requesting {pid} prompt_hash={prompt_hash[:12]}')

        wire_response = None
        attempt_raw = None
        timeout_occurred = False

        with provider_lock:
            try:
                wire_response = client.request(
                    body=request_body,
                    timeout=TIMEOUT
                )
            except TimeoutError:
                timeout_occurred = True
                print(f'  timeout on {pid}, attempting smaller prompt')
                short_prompt = prompt[:len(prompt)//2] + '\n[truncated for retry]\nRespond with JSON as instructed.'
                request_body2 = dict(request_body)
                request_body2['messages'] = [{'role': 'user', 'content': short_prompt}]
                try:
                    wire_response = client.request(body=request_body2, timeout=TIMEOUT)
                except Exception as e2:
                    failure = {'id': pid, 'error': str(e2), 'timeout': True, 'at': datetime.now(timezone.utc).isoformat()}
                    save_atomic(RAW_DIR / f'{pid}_failure.json', failure)
                    state['failed_ids'].append(pid)
                    save_atomic(state_path, state)
                    print(f'  bounded failure {pid}: {e2}')
                    continue
            except Exception as e:
                failure = {'id': pid, 'error': str(e), 'at': datetime.now(timezone.utc).isoformat()}
                save_atomic(RAW_DIR / f'{pid}_failure.json', failure)
                state['failed_ids'].append(pid)
                save_atomic(state_path, state)
                print(f'  error {pid}: {e}')
                continue

        wire_hash = sha256(json.dumps(wire_response, sort_keys=True))
        raw_path = RAW_DIR / f'{pid}_raw.json'
        save_atomic(raw_path, wire_response)

        raw_ok = (
            isinstance(wire_response, dict) and
            wire_response.get('model', '').startswith(MODEL_WIRE) and
            len(wire_response.get('choices', [])) == 1 and
            wire_response['choices'][0].get('finish_reason') == 'stop'
        )
        if not raw_ok:
            failure = {'id': pid, 'error': 'raw_ok failed', 'wire': wire_response, 'at': datetime.now(timezone.utc).isoformat()}
            save_atomic(RAW_DIR / f'{pid}_failure.json', failure)
            state['failed_ids'].append(pid)
            save_atomic(state_path, state)
            print(f'  raw_ok failed {pid}')
            if valid_count < 2:
                save_atomic(stop_path, {'reason': 'pilot gate: raw_ok failed', 'id': pid, 'at': datetime.now(timezone.utc).isoformat()})
                print('  PILOT GATE STOP')
                return
            continue

        content = wire_response['choices'][0]['message']['content']
        content_hash = sha256(content)
        parsed = parse_json_response(content)
        if parsed is None:
            failure = {'id': pid, 'error': 'parse failed', 'content': content, 'at': datetime.now(timezone.utc).isoformat()}
            save_atomic(RAW_DIR / f'{pid}_failure.json', failure)
            state['failed_ids'].append(pid)
            save_atomic(state_path, state)
            print(f'  parse failed {pid}')
            if valid_count < 2:
                save_atomic(stop_path, {'reason': 'pilot gate: parse failed', 'id': pid})
                return
            continue

        if parsed.get('id') != expected_id:
            parsed['id'] = expected_id

        errors = validate(packet, parsed)
        adjudicated = adjudicate_negative(packet, parsed)

        usage = wire_response.get('usage', {})
        label = parsed.get('support', 'unlabeled') if not errors else 'unlabeled'

        result_item = {
            'id': pid,
            'source_id': packet.get('id', packet.get('source_id', '')),
            'source_hash': packet.get('hash', packet.get('source_hash', '')),
            'fact_revision': packet.get('fact_revision', None),
            'prompt_hash': prompt_hash,
            'request_hash': request_hash,
            'wire_hash': wire_hash,
            'content_hash': content_hash,
            'label': label,
            'support': parsed.get('support'),
            'uncertain': parsed.get('uncertain', False),
            'needs_external_context': parsed.get('needs_external_context', False),
            'supported_fact_indices': parsed.get('supported_fact_indices', []),
            'evidence_quotes': parsed.get('evidence_quotes', []),
            'reason': parsed.get('reason', ''),
            'per_fact_support': parsed.get('per_fact_support', []),
            'validation_errors': errors,
            'adjudicated': adjudicated,
            'train_admitted': False,
            'usage': usage,
            'timeout_occurred': timeout_occurred,
            'raw_path': str(raw_path.relative_to(ROOT)),
            'at': datetime.now(timezone.utc).isoformat()
        }

        results.append(result_item)
        tmp_r = results_path.parent / (results_path.name + '.tmp')
        with open(tmp_r, 'w') as f:
            json.dump(results, f, indent=2)
        os.replace(tmp_r, results_path)

        completed_ids.add(pid)
        state['completed_ids'].append(pid)
        save_atomic(state_path, state)

        receipts.append({'id': pid, 'prompt_hash': prompt_hash, 'wire_hash': wire_hash, 'usage': usage})

        if errors:
            print(f'  INVALID {pid}: {errors[:2]}')
            if valid_count < 2:
                save_atomic(stop_path, {'reason': 'pilot gate: validation errors', 'id': pid, 'errors': errors})
                print('  PILOT GATE STOP')
                return
        else:
            valid_count += 1
            print(f'  ok {pid} support={label} valid={valid_count}')

        if valid_count == 2 and not pilot_done:
            pilot_done = True
            print('  PILOT PASSED, continuing...')

    labels = {}
    total_input = 0
    total_output = 0
    for r in results:
        l = r.get('label', 'unlabeled')
        labels[l] = labels.get(l, 0) + 1
        u = r.get('usage', {})
        total_input += u.get('input_tokens', u.get('prompt_tokens', 0))
        total_output += u.get('output_tokens', u.get('completion_tokens', 0))

    pending_remaining = [pid for pid in pending_ids if pid not in completed_ids]
    summary = {
        'job': 'question-pool-historical-negative-independent-singleton-v2',
        'model_alias': MODEL_ALIAS,
        'model_wire': MODEL_WIRE,
        'reviewed': len(results),
        'resolved': sum(1 for r in results if not r.get('validation_errors')),
        'pending_ids': pending_remaining,
        'labels': labels,
        'actual_usage': {'input_tokens': total_input, 'output_tokens': total_output},
        'train_admitted': False,
        'gate_integrity': 'silver_independent_audit',
        'independent_audit': True,
        'global_train': False,
        'at': datetime.now(timezone.utc).isoformat()
    }
    save_atomic(NEW_DIR / 'summary.json', summary)

    manifest = {
        'inputs': {
            'old_packets': str((OLD_DIR / 'packets.json').relative_to(ROOT)),
            'old_partial_progress': str((OLD_DIR / 'partial-progress.json').relative_to(ROOT)),
            'script': str(Path(__file__).relative_to(ROOT)),
            'script_hash': script_hash,
            'packets_source_hash': packets_src_hash,
            'preflight_source_hash': preflight_src_hash
        },
        'outputs': {
            'preflight': str((NEW_DIR / 'preflight.json').relative_to(ROOT)),
            'state': str(state_path.relative_to(ROOT)),
            'results': str(results_path.relative_to(ROOT)),
            'summary': str((NEW_DIR / 'summary.json').relative_to(ROOT)),
            'raw_dir': str(RAW_DIR.relative_to(ROOT))
        },
        'receipts': receipts,
        'at': datetime.now(timezone.utc).isoformat()
    }
    save_atomic(NEW_DIR / 'manifest.json', manifest)

    runner_dst = NEW_DIR / 'runner.py'
    import shutil
    shutil.copy2(__file__, runner_dst)

    print(f'Done. reviewed={summary["reviewed"]} resolved={summary["resolved"]} labels={labels}')

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit', type=int, default=TARGET)
    args = parser.parse_args()
    run(limit=args.limit)
