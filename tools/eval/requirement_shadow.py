"""Source ledger -> independent draft review -> ONE repair -> recheck. Shadow only."""
import argparse
import hashlib
import json
from pathlib import Path
from traffic_rag.runtime.requirement_ledger import (
    ledger_prompt, validate_ledger, review_prompt, validate_review, repair_prompt,
)
from traffic_rag.runtime.semantic_coverage import CoverageContractError, evidence_payload
from traffic_rag.runtime.gemini import validate_structured_response, GeminiRuntimeError
from traffic_rag.runtime.legal_candidate_verifier import verify_claim_aware_answer
from traffic_eval.gold_v2.core import evaluate_answer, load_cases


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')


def results(path):
    return {r['id']: r for r in read(path)['results']}


def checked_ledger(record, contract):
    if not record.get('ok'):
        raise CoverageContractError('ledger_provider_failed')
    return validate_ledger(record['response'], contract['support_pack'])


def checked_draft(record):
    if not record.get('ok'):
        raise GeminiRuntimeError('provider_error')
    return validate_structured_response(record['response'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['ledger', 'judge', 'repair', 'recheck', 'report'])
    parser.add_argument('--source', type=Path, default=Path('reports/v83-quality-improvement/semantic-shadow-rental-context'))
    parser.add_argument('--dir', type=Path, required=True)
    parser.add_argument('--chunks', type=Path, default=Path('reports/v83-quality-improvement/production-corpus/corpus_v1_chunks.jsonl'))
    args = parser.parse_args()
    d = args.dir
    if args.stage == 'ledger':
        contracts = read(args.source / 'synthesis-contracts.json')
        drafts = read(args.source / 'synthesis-results.json')
        unique = {}
        for c in contracts:
            unique.setdefault(c['case_id'], c)
        jobs = [{'id': case_id, 'prompt': ledger_prompt(c['question'], c['support_pack'])} for case_id, c in unique.items()]
        write(d / 'contracts.json', contracts)
        write(d / 'original-drafts.json', drafts)
        write(d / 'corpus-manifest.json', read(args.source / 'corpus-manifest.json'))
        write(d / 'ledger-jobs.json', jobs)
        return
    contracts = read(d / 'contracts.json')
    original = results(d / 'original-drafts.json')
    ledgers = results(d / 'ledger-results.json')
    jobs, failures = [], []
    if args.stage in {'judge', 'repair', 'recheck'}:
        reviews = results(d / 'judge-results.json') if args.stage == 'repair' else {}
        repairs = results(d / 'repair-results.json') if args.stage == 'recheck' else {}
        for c in contracts:
            try:
                ledger = checked_ledger(ledgers.get(c['case_id'], {}), c)
                draft = checked_draft(repairs.get(c['id'], original[c['id']]))
                if args.stage == 'repair':
                    record = reviews.get(c['id'], {})
                    if not record.get('ok'):
                        raise CoverageContractError('review_provider_failed')
                    review = validate_review(record['response'], ledger, draft['answer'])
                    if review['complete_advisory']:
                        continue
                    prompt = repair_prompt(c['question'], c['support_pack'], ledger, review, draft['answer'])
                else:
                    prompt = review_prompt(c['question'], c['support_pack'], ledger, draft['answer'])
                jobs.append({'id': c['id'], 'prompt': prompt})
            except (CoverageContractError, GeminiRuntimeError) as exc:
                failures.append({'id': c['id'], 'error': str(exc) if isinstance(exc, CoverageContractError) else exc.error_class})
        name = {'judge': 'judge', 'repair': 'repair', 'recheck': 'final-judge'}[args.stage]
        write(d / (name + '-jobs.json'), jobs)
        write(d / (name + '-prepare-failures.json'), failures)
        print(json.dumps({'stage': args.stage, 'jobs': len(jobs), 'failures': len(failures)}))
        return
    if hashlib.sha256(args.chunks.read_bytes()).hexdigest() != read(d / 'corpus-manifest.json')['sha256']:
        raise ValueError('Corpus hash drift')
    by_id = {c['chunk_id']: c for c in (json.loads(l) for l in args.chunks.read_text(encoding='utf-8').splitlines() if l.strip())}
    gold = {c['id']: c for c in load_cases([Path('evals/gold/dev.yaml'), Path('evals/gold/validation.yaml')])}
    reviews, final_reviews = results(d / 'judge-results.json'), results(d / 'final-judge-results.json')
    repairs = results(d / 'repair-results.json')
    rows = []
    for c in contracts:
        row = {'id': c['id'], 'repair_attempts': int(c['id'] in repairs)}
        try:
            ledger = checked_ledger(ledgers.get(c['case_id'], {}), c)
            row['source_coverage'] = {
                'all_aspects_supported_advisory': all(a['status'] == 'supported' for a in c['support_pack']['aspects']),
                'gap_aspect_ids': [a['aspect_id'] for a in c['support_pack']['aspects'] if a['status'] != 'supported'],
                'not_proof_of_legal_completeness': True,
            }
            admitted = [by_id[s['chunk_id']] for s in c['admitted_chunks']]
            if evidence_payload(admitted) != c['admitted_chunks']:
                raise ValueError('Source drift')
            for name, record, review_record in [('before', original[c['id']], reviews.get(c['id'], {})),
                ('after', repairs.get(c['id'], original[c['id']]), final_reviews.get(c['id'], {}))]:
                draft = checked_draft(record)
                if not review_record.get('ok'):
                    raise CoverageContractError('review_provider_failed')
                review = validate_review(review_record['response'], ledger, draft['answer'])
                row[name] = {'draft': draft, 'review': review,
                    'hard_verifier': verify_claim_aware_answer(query=c['question'], answer=draft['answer'], citations=draft['citations'], admitted_chunks=admitted),
                    'legacy_gold_metrics': evaluate_answer(gold[c['case_id']], draft['answer'], citations=draft['citations'], refused=False)}
        except (CoverageContractError, GeminiRuntimeError) as exc:
            row['error'] = str(exc) if isinstance(exc, CoverageContractError) else exc.error_class
        rows.append(row)
    write(d / 'report.json', {'shadow_only': True, 'promoted': False, 'sample_is_acceptance': False, 'rows': rows})
    print(json.dumps({'rows': len(rows), 'errors': sum('error' in r for r in rows), 'after_complete_advisory': sum(r.get('after', {}).get('review', {}).get('complete_advisory', False) for r in rows)}))


if __name__ == '__main__':
    main()
