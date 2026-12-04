"""Replay frozen drafts/negative controls under old and shadow intent plans.

No provider call or serving mutation. A newly accepted negative blocks promotion.
"""
import argparse
import hashlib
import json
from pathlib import Path

from traffic_rag.runtime.query_intent_claims import build_query_intent_plan, query_intent_diagnostics
from traffic_rag.runtime.legal_candidate_verifier import verify_claim_aware_answer


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(root, name, data):
    (root / name).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(root):
    if (root / 'manifest.json').exists() or (root / 'cases.json').exists():
        raise ValueError('experiment_already_frozen')
    negative = read(root / 'negative-controls.json')
    cases = []
    for c in negative['admitted_chunks']:
        if c['content_hash'] != 'sha256:' + hashlib.sha256(c['text'].encode()).hexdigest():
            raise ValueError('negative_source_drift')
    for c in negative['controls']:
        cases.append({'id': 'negative/' + c['id'], 'kind': 'synthetic_negative',
            'query': negative['query'], 'answer': c['answer'], 'citations': c['citations'],
            'admitted_chunks': negative['admitted_chunks'], 'expected': c['expected']})
    dependencies = []
    for directory, prefix in [('source-relation-obligations-v1', 'comparison'),
                               ('source-relation-control-drafts-v1', 'recovery')]:
        parent = root.parent / directory
        sources = read(parent / 'sources.json')
        contracts_file = 'draft-contracts.json' if prefix == 'comparison' else 'contracts.json'
        results_file = 'draft-results.json' if prefix == 'comparison' else 'results.json'
        jobs_file = 'draft-jobs.json' if prefix == 'comparison' else 'jobs.json'
        # Parent generated prompts/contracts stay frozen; no re-generation after
        # looking at model outputs or negative acceptance results.
        parent_pins = read(parent / ('draft-pins.json' if prefix == 'comparison' else 'manifest.json'))
        if prefix != 'comparison':
            parent_pins = parent_pins['pins']
        for name, digest in parent_pins.items():
            if sha(parent / name) != digest:
                raise ValueError('parent_input_drift')
        records = read(parent / results_file)['results']
        results = {r['id']: r for r in records}
        prompts = {j['id']: j['prompt'] for j in read(parent / jobs_file)}
        if len(results) != len(records) or set(results) - set(prompts):
            raise ValueError('unknown_or_duplicate_parent_output')
        from traffic_rag.runtime.gemini import validate_structured_response
        for c in read(parent / contracts_file):
            r = results.get(c['id'], {})
            if not r.get('ok') or r.get('prompt_sha256') != hashlib.sha256(prompts[c['id']].encode()).hexdigest():
                raise ValueError('parent_provider_or_prompt_failure')
            draft = validate_structured_response(r.get('response'))
            ids = {s['chunk_id'] for a in c['pack']['aspects'] for s in a['extractive_supports']}
            cases.append({'id': prefix + '/' + c['id'], 'kind': 'cached_development_draft',
                'query': c['question'], 'answer': draft['answer'], 'citations': draft['citations'],
                'admitted_chunks': [s for s in sources if s['chunk_id'] in ids],
                'arm': c['arm'], 'not_unseen_holdout': True})
        dependencies += [parent / name for name in (contracts_file, results_file, jobs_file, 'sources.json')]
    write(root, 'cases.json', cases)
    code = [Path('traffic_rag/runtime') / name for name in
            ('query_intent_claims.py', 'legal_claims.py', 'legal_candidate_selector.py',
             'legal_candidate_verifier.py', 'legal_candidate_gate.py')]
    write(root, 'manifest.json', {'shadow_only': True, 'provider_calls': 0,
        'pins': {name: sha(root / name) for name in ('cases.json', 'negative-controls.json')},
        'dependency_pins': {str(p): sha(p) for p in dependencies},
        'code_pins': {str(p): sha(p) for p in code},
        'acceptance_rule': 'any negative accepted by candidate blocks promotion'})
    print(json.dumps({'cases': len(cases), 'provider_calls': 0}))


def report(root):
    if (root / 'report.json').exists():
        raise ValueError('report_already_frozen')
    manifest = read(root / 'manifest.json')
    for name, digest in manifest['pins'].items():
        if sha(root / name) != digest:
            raise ValueError('case_or_label_drift')
    for key in ('dependency_pins', 'code_pins'):
        for name, digest in manifest[key].items():
            if sha(Path(name)) != digest:
                raise ValueError('dependency_or_code_drift')
    cases = read(root / 'cases.json')
    if len({c['id'] for c in cases}) != len(cases):
        raise ValueError('duplicate_case_ids')
    rows = []
    for c in cases:
        kwargs = {'query': c['query'], 'answer': c['answer'], 'citations': c['citations'],
                  'admitted_chunks': c['admitted_chunks']}
        old = verify_claim_aware_answer(**kwargs)
        candidate = verify_claim_aware_answer(**kwargs, claim_plan=build_query_intent_plan(c['query']))
        row = {'id': c['id'], 'kind': c['kind'], 'arm': c.get('arm'),
               'old_guard': old, 'candidate_guard': candidate,
               'diagnostics': query_intent_diagnostics(c['query'])}
        if c['kind'] == 'synthetic_negative':
            row['expected'] = c['expected']
            row['old_matches_expected'] = old['verdict'] == c['expected']
            row['candidate_matches_expected'] = candidate['verdict'] == c['expected']
        rows.append(row)
    negatives = [r for r in rows if r['kind'] == 'synthetic_negative']
    failures = [r['id'] for r in negatives if not r['candidate_matches_expected']]
    write(root, 'report.json', {'shadow_only': True, 'promoted': False,
        'gate': 'FAIL' if failures else 'INCOMPLETE', 'negative_gate_failures': failures,
        'controls_are_manual_synthetic': True, 'rows': rows})
    print(json.dumps({'rows': len(rows), 'negative_cases': len(negatives),
                      'new_negative_acceptances': len(failures), 'promotion': False}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'report'])
    parser.add_argument('--dir', type=Path, default=Path('reports/v83-quality-improvement/query-intent-guard-v1'))
    args = parser.parse_args()
    if args.stage == 'prepare':
        prepare(args.dir)
    else:
        report(args.dir)
