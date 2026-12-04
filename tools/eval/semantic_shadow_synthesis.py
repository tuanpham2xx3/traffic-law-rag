"""Bounded shadow drafts with existing hard guards; Gold is loaded only after generation."""
import argparse
import hashlib
import json
from pathlib import Path
from traffic_rag.runtime.semantic_coverage import verified_support_pack, synthesis_prompt, evidence_payload, CoverageContractError
from traffic_rag.runtime.gemini import validate_structured_response, GeminiRuntimeError
from traffic_rag.runtime.legal_candidate_verifier import verify_claim_aware_answer
from traffic_eval.gold_v2.core import evaluate_answer, load_cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'report'])
    parser.add_argument('--dir', type=Path, required=True)
    parser.add_argument('--chunks', type=Path, default=Path('reports/v83-quality-improvement/production-corpus/corpus_v1_chunks.jsonl'))
    args = parser.parse_args()
    def read(name):
        return json.loads((args.dir / name).read_text(encoding='utf-8'))
    def write(name, value):
        (args.dir / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    if args.stage == 'prepare':
        results = {r['id']: r for r in read('assessor-results.json')['results']}
        questions = {q['id']: q['question'] for q in read('questions.json')}
        jobs, contracts, failures = [], [], []
        for pack in read('packs.json'):
            if pack['variant'] != 'per_aspect':
                continue
            result = results[pack['id']]
            if not result['ok']:
                continue
            try:
                support = verified_support_pack(result['response'], pack['plan'], pack['sources'])
            except CoverageContractError as exc:
                failures.append({'id': pack['id'], 'error': str(exc)})
                continue
            ids = {s['chunk_id'] for a in support['aspects'] for s in a['extractive_supports']}
            jobs.append({'id': pack['id'], 'prompt': synthesis_prompt(questions[pack['case_id']], support)})
            contracts.append({'id': pack['id'], 'case_id': pack['case_id'], 'question': questions[pack['case_id']],
                              'support_pack': support, 'admitted_chunks': [s for s in pack['sources'] if s['chunk_id'] in ids]})
        write('synthesis-jobs.json', jobs)
        write('synthesis-contracts.json', contracts)
        write('synthesis-prepare-failures.json', failures)
        return
    gold = {}
    for split in ('dev', 'validation'):
        gold.update({c['id']: c for c in load_cases([Path('evals/gold') / (split + '.yaml')])})
    if hashlib.sha256(args.chunks.read_bytes()).hexdigest() != read('corpus-manifest.json')['sha256']:
        raise ValueError('Corpus hash drift')
    by_id = {c['chunk_id']: c for c in (json.loads(line) for line in args.chunks.read_text(encoding='utf-8').splitlines() if line.strip())}
    results = {r['id']: r for r in read('synthesis-results.json')['results']}
    rows = []
    for contract in read('synthesis-contracts.json'):
        result = results.get(contract['id'], {})
        row = {'id': contract['id'], 'usage': result.get('usage'), 'elapsed_ms': result.get('elapsed_ms')}
        try:
            if not result.get('ok'):
                raise GeminiRuntimeError('provider_error')
            draft = validate_structured_response(result['response'])
            admitted = [by_id[s['chunk_id']] for s in contract['admitted_chunks']]
            if evidence_payload(admitted) != contract['admitted_chunks']:
                raise ValueError('Source body drift')
            row['draft'] = draft
            row['hard_verifier'] = verify_claim_aware_answer(query=contract['question'], answer=draft['answer'],
                citations=draft['citations'], admitted_chunks=admitted)
            row['legacy_gold_metrics'] = evaluate_answer(gold[contract['case_id']], draft['answer'], citations=draft['citations'], refused=False)
        except GeminiRuntimeError as exc:
            row['error'] = exc.error_class
        rows.append(row)
    write('synthesis-report.json', {'shadow_only': True, 'promoted': False, 'sample_is_acceptance': False, 'rows': rows})
    print(json.dumps({'drafts': len(rows), 'hard_passed': sum(r.get('hard_verifier', {}).get('verdict') == 'passed' for r in rows)}))


if __name__ == '__main__':
    main()
