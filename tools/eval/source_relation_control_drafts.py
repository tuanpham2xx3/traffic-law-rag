"""Exercise nonempty bridge contracts on two source-derived controls, not Gold."""
import argparse
import hashlib
import json
from pathlib import Path

from tools.eval.source_relation_shadow import read, write, pinned
from traffic_rag.runtime.source_relation_obligations import (
    validate_relation_review, augment_support_pack, relation_synthesis_prompt,
    citation_obligation_report,
)
from traffic_rag.runtime.semantic_coverage import synthesis_prompt


def prepare(root, parent):
    if root.exists():
        raise ValueError('directory_already_used')
    pinned(parent)
    chunks = read(parent / 'sources.json')
    by_id = {c['chunk_id']: c for c in chunks}
    catalogue = read(parent / 'catalogue.json')
    records = read(parent / 'results.json')['results']
    results = {r['id']: r for r in records}
    if len(results) != len(records):
        raise ValueError('duplicate_review_results')
    labels = {l['id']: l['expected_relations'] for l in read(parent / 'control-labels.json')}
    prompts = {j['id']: j['prompt'] for j in read(parent / 'jobs.json')}
    jobs, contracts = [], []
    for control in read(parent / 'contracts.json'):
        if control['id'] not in ('a1_full_recovery', 'd1_full_recovery'):
            continue
        record = results[control['id']]
        if not record['ok'] or record['prompt_sha256'] != hashlib.sha256(prompts[control['id']].encode()).hexdigest():
            raise ValueError('cached_review_drift')
        checked = validate_relation_review(record.get('response'), control['plan'], chunks, catalogue)
        selected = [s for a in checked['aspects'] for s in a['relations']]
        relations = {r['relation_id']: r for r in catalogue['relations']}
        key = lambda x: (x['source_id'], tuple(sorted(x['target_ids'])))
        observed = [{'source_id': relations[s['relation_id']]['source_id'], 'target_ids': s['target_ids']} for s in selected]
        if sorted(observed, key=key) != sorted(labels[control['id']], key=key):
            raise ValueError('relation_control_not_matched')
        targets = sorted({t for s in selected for t in s['target_ids']})
        aspect = control['plan']['aspects'][0]
        # These are complete canonical source bodies, not model-invented facts.
        base = {'aspects': [{'aspect_id': aspect['id'], 'role': aspect['role'],
            'requested_query': aspect['query'], 'status': 'partial',
            'extractive_supports': [{'chunk_id': cid, 'quote': by_id[cid]['text'],
                                     'source_context': by_id[cid]['text']} for cid in targets]}]}
        candidate = augment_support_pack(base, checked, chunks, catalogue)
        # Mark supported only as a review vote; exact source still governs answer.
        candidate['aspects'][0]['status'] = 'supported'
        for arm, pack in [('baseline', base), ('candidate', candidate)]:
            for repeat in range(2):
                jid = f"{control['id']}-{arm}-{repeat + 1}"
                prompt = synthesis_prompt(control['question'], pack) if arm == 'baseline' else relation_synthesis_prompt(control['question'], pack)
                jobs.append({'id': jid, 'prompt': prompt})
                contracts.append({'id': jid, 'question': control['question'], 'arm': arm,
                                  'pack': pack, 'reference_obligations': candidate})
    if len(jobs) != 8:
        raise ValueError('incomplete_control_drafts')
    root.mkdir(parents=True)
    for name, value in [('jobs.json', jobs), ('contracts.json', contracts), ('sources.json', chunks)]:
        write(root, name, value)
    pins = {n: hashlib.sha256((root / n).read_bytes()).hexdigest() for n in ('jobs.json', 'contracts.json', 'sources.json')}
    write(root, 'manifest.json', {'pins': pins, 'shadow_only': True, 'promoted': False, 'manual_source_controls': True,
          'not_unseen_holdout': True, 'parent_results_sha256': hashlib.sha256((parent / 'results.json').read_bytes()).hexdigest(),
          'source_pool_varies_by_arm': True, 'candidate_support_status_varies': True})
    print(json.dumps({'jobs': len(jobs), 'gold_in_prompts': False}))


def report(root):
    pinned(root)
    if (root / 'report.json').exists():
        raise ValueError('report_already_exists')
    from traffic_rag.runtime.gemini import validate_structured_response, GeminiRuntimeError
    from traffic_rag.runtime.legal_candidate_verifier import verify_claim_aware_answer
    records = read(root / 'results.json')['results']
    results = {r['id']: r for r in records}
    prompts = {j['id']: j['prompt'] for j in read(root / 'jobs.json')}
    if len(results) != len(records) or set(results) - set(prompts):
        raise ValueError('unknown_or_duplicate_results')
    chunks = read(root / 'sources.json')
    rows = []
    for c in read(root / 'contracts.json'):
        r = results.get(c['id'], {})
        row = {'id': c['id'], 'arm': c['arm'], 'usage': r.get('usage'), 'elapsed_ms': r.get('elapsed_ms')}
        try:
            if not r.get('ok') or r.get('prompt_sha256') != hashlib.sha256(prompts[c['id']].encode()).hexdigest():
                raise ValueError('provider_or_prompt_failure')
            draft = validate_structured_response(r.get('response'))
            ids = {s['chunk_id'] for a in c['pack']['aspects'] for s in a['extractive_supports']}
            row['draft'] = draft
            row['source_relationship_citations'] = citation_obligation_report(c['reference_obligations'], draft['citations'])
            row['old_hard_verifier'] = verify_claim_aware_answer(query=c['question'], answer=draft['answer'],
                        citations=draft['citations'], admitted_chunks=[s for s in chunks if s['chunk_id'] in ids])
        except (ValueError, GeminiRuntimeError) as exc:
            row['error_class'] = exc.error_class if isinstance(exc, GeminiRuntimeError) else str(exc)
        rows.append(row)
    write(root, 'report.json', {'shadow_only': True, 'promoted': False, 'manual_source_controls': True,
          'semantic_accuracy_not_measured': True, 'rows': rows})
    print(json.dumps({'drafts': len(rows), 'citation_complete': sum(r.get('source_relationship_citations', {}).get('complete', False) for r in rows)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'report'])
    parser.add_argument('--dir', required=True, type=Path)
    parser.add_argument('--parent', type=Path, default=Path('reports/v83-quality-improvement/source-relation-obligations-v1'))
    args = parser.parse_args()
    if args.stage == 'prepare':
        prepare(args.dir, args.parent)
    else:
        report(args.dir)
