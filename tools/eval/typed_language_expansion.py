"""Bounded extension of frozen source-oracle development cases, not live Gold."""
import argparse
from collections import Counter
from pathlib import Path

from tools.eval.proposition_shadow import read, write, sha, valid_result
from tools.eval.typed_response_trial import replay
from traffic_rag.runtime.evidence_bound_answer import generation_prompt, validate_answer
from traffic_rag.runtime import proposition_review, conservative_claim_partition
from traffic_rag.runtime import answer_completeness
from tools.eval.typed_scope_trial import corpus_and_aliases, add_document_scopes
from tools.eval.source_excerpt_trial import payload
from traffic_rag.runtime import bounded_response_policy_v2 as legacy
from traffic_rag.runtime import typed_response_policy as candidate

ROOT = Path('reports/end-flow-v1/language48-v1')
REPLAY_ROOT = Path('reports/end-flow-v1/replay-v1')
USE_SCOPE_BRIDGE = False
NL = Path('reports/unit-verification-next-v1/language60-recovered-v1')


def prepare():
    if ROOT.exists():
        raise ValueError('immutable_run_exists')
    prior = read(REPLAY_ROOT / 'report.json')
    gaps = prior['candidate_canary'].get('evidence_gap', 0)
    if gaps > 2 or prior.get('negative_control_false_accepts', 0):
        raise ValueError('canary_extension_gate_failed')
    ids = {c['id'] for c in read(NL / 'canary-cases.json')}
    cases = [c for c in read(NL / 'cases.json') if c['id'] not in ids]
    if USE_SCOPE_BRIDGE:
        corpus, _ = corpus_and_aliases()
        cases = [add_document_scopes(c, corpus) for c in cases]
    if len(cases) != 48:
        raise ValueError('frozen_sample_drift')
    jobs = [{'id': c['id'], 'prompt': generation_prompt(c['question'], c['trusted_context'],
        c['admitted_chunks'], c['ledger'])} for c in cases]
    ROOT.mkdir(parents=True)
    write(ROOT, 'cases.json', cases)
    write(ROOT, 'generation-jobs.json', jobs)
    pins = [NL / 'cases.json', NL / 'canary-cases.json', REPLAY_ROOT / 'report.json',
        Path('tools/eval/typed_language_expansion.py'), Path('traffic_rag/runtime/typed_response_policy.py'),
        Path('traffic_rag/runtime/typed_question_coverage.py'), Path('traffic_rag/runtime/exam_statement_verifier.py'),
        Path('traffic_rag/runtime/document_scope_bridge.py'), Path('traffic_rag/runtime/pinned_document_aliases.py'),
        Path('tools/eval/typed_scope_trial.py')]
    if USE_SCOPE_BRIDGE:
        from tools.eval.typed_scope_trial import CORPUS
        pins.append(CORPUS)
    write(ROOT, 'manifest.json', {'oracle_evidence': True, 'independent_holdout': False,
        'case_count': 48, 'generation_attempt_budget': 48, 'review_attempt_budget': 96,
        'automatic_retries': 0, 'unknowns_kept_in_denominator': True,
        'current_validity_certification': False, 'promotion_authority': False,
        'use_scope_bridge': USE_SCOPE_BRIDGE,
        'pins': {str(p): sha(p) for p in pins},
        'local_pins': {n: sha(ROOT / n) for n in ('cases.json', 'generation-jobs.json')}})
    print({'frozen_cases': 48, 'generation_jobs': 48, 'max_new_attempts': 144})


def check():
    m = read(ROOT / 'manifest.json')
    if any(sha(Path(p)) != h for p, h in m['pins'].items()):
        raise ValueError('frozen_code_or_input_drift')
    if any(sha(ROOT / p) != h for p, h in m['local_pins'].items()):
        raise ValueError('frozen_jobs_drift')


def review():
    check()
    jobs = {j['id']: j['prompt'] for j in read(ROOT / 'generation-jobs.json')}
    records = read(ROOT / 'generation-results.json')['results']
    raw = {r['id']: r for r in records}
    if len(raw) != len(records) or set(raw) - set(jobs):
        raise ValueError('result_identity_drift')
    rows, rjobs = [], []
    aliases = corpus_and_aliases()[1] if USE_SCOPE_BRIDGE else None
    for c in read(ROOT / 'cases.json'):
        row = {'id': c['id'], 'kind': c['kind'], 'evaluated': False}
        try:
            data = valid_result(raw.get(c['id'], {}), jobs[c['id']])
            d = validate_answer(data, c['question'], c['trusted_context'], c['admitted_chunks'], c['ledger'])
            row.update(replay(c, d, c['ledger']), evaluated=True, draft=d)
            if USE_SCOPE_BRIDGE:
                kw = dict(question=c['question'], trusted_context=c['trusted_context'],
                    chunks=c['admitted_chunks'], ledger=c['ledger'], payload=payload(d))
                decisions, _ = legacy.verify_units(**kw)
                out = candidate.compose_response(**kw, hard_unit_decisions=decisions, document_aliases=aliases)
                if out['legacy'] != row['before']:
                    raise ValueError('candidate_baseline_drift')
                row['candidate'] = out
            partition = conservative_claim_partition.partition(d['answer'])
            row['partition'] = partition
            # Explicit context goes into review as data, never assumed legal truth.
            import json
            query = json.dumps({'question': c['question'], 'prior_user_context': c['trusted_context']}, ensure_ascii=False)
            rjobs.append({'id': c['id'] + '--support', 'prompt': proposition_review.review_prompt(
                query, d['answer'], d['citations'], c['admitted_chunks'], partition)})
            rjobs.append({'id': c['id'] + '--completeness', 'prompt': answer_completeness.review_prompt(
                c['question'], c['trusted_context'], d['answer'], d['citations'], c['admitted_chunks'], c['ledger'])})
        except (ValueError, KeyError, TypeError, RecursionError) as exc:
            row.update(error='provider_or_contract_unknown', error_class=type(exc).__name__)
        rows.append(row)
    write(ROOT, 'generated.json', rows)
    write(ROOT, 'review-jobs.json', rjobs)
    write(ROOT, 'review-manifest.json', {'pins': {n: sha(ROOT / n)
        for n in ('generated.json', 'review-jobs.json', 'generation-results.json')}})
    print({'generation_denominator': 48, 'valid_contracts': sum(r['evaluated'] for r in rows),
        'advisory_review_jobs': len(rjobs)})


def report():
    check()
    if any(sha(ROOT / p) != h for p, h in read(ROOT / 'review-manifest.json')['pins'].items()):
        raise ValueError('review_scope_drift')
    jobs = {j['id']: j['prompt'] for j in read(ROOT / 'review-jobs.json')}
    records = read(ROOT / 'review-results.json')['results']
    raw = {r['id']: r for r in records}
    if len(raw) != len(records) or set(raw) - set(jobs):
        raise ValueError('review_identity_drift')
    cases = {c['id']: c for c in read(ROOT / 'cases.json')}
    rows = read(ROOT / 'generated.json')
    for row in rows:
        row.update(support_review_valid=False, completeness_review_valid=False)
        if not row['evaluated']:
            continue
        c, d = cases[row['id']], row['draft']
        for stage in ('support', 'completeness'):
            rid = row['id'] + '--' + stage
            try:
                data = valid_result(raw.get(rid, {}), jobs[rid])
                if stage == 'support':
                    result = proposition_review.validate_review(data, d['answer'], d['citations'],
                        c['admitted_chunks'], row['partition'])
                else:
                    result = answer_completeness.validate_review(data, c['question'], c['trusted_context'],
                        d['answer'], d['citations'], c['admitted_chunks'], c['ledger'])
                row[stage + '_review_valid'] = True
                row[stage + '_review'] = result
            except (ValueError, KeyError, TypeError, RecursionError):
                row[stage + '_review_error'] = 'unknown_not_passed'
    summary = {'question_denominator': 48, 'oracle_evidence': True, 'independent_holdout': False,
        'generation_valid_contracts': sum(r['evaluated'] for r in rows),
        'legacy_outcomes': dict(Counter(r['before']['disposition'] if r['evaluated'] else 'generation_unknown' for r in rows)),
        'candidate_outcomes': dict(Counter(r['candidate']['candidate_disposition'] if r['evaluated'] else 'generation_unknown' for r in rows)),
        'new_source_relative_repaired_queries': sum(bool(r['candidate']['repairs']) for r in rows if r['evaluated']),
        'support_review_valid': sum(r['support_review_valid'] for r in rows),
        'supported_advisory': sum(r.get('support_review', {}).get('supported_advisory', False) for r in rows),
        'completeness_review_valid': sum(r['completeness_review_valid'] for r in rows),
        'complete_advisory': sum(r.get('completeness_review', {}).get('complete_advisory', False) for r in rows),
        'unresolved_hard_gap_with_positive_review': sum(r['evaluated'] and r['candidate']['candidate_disposition'] == 'evidence_gap'
            and r.get('support_review', {}).get('supported_advisory', False) for r in rows),
        'source_statement_complete_query_coverage_is_separate': True,
        'completeness_of_obligation_extraction_unverified': True,
        'serving_changed': False, 'promoted': False, 'full_quality_accepted': False}
    write(ROOT, 'report.json', {**summary, 'rows': rows})
    write(ROOT, 'result-manifest.json', {'pins': {n: sha(ROOT / n) for n in
        ('report.json', 'generated.json', 'generation-results.json', 'review-results.json', 'review-jobs.json')}})
    print(summary)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('stage', choices=('prepare', 'review', 'report'))
    p.add_argument('--root', type=Path, default=ROOT)
    p.add_argument('--replay-root', type=Path, default=REPLAY_ROOT)
    p.add_argument('--scope-bridge', action='store_true')
    args = p.parse_args()
    allowed = Path('reports/end-flow-v1').resolve()
    if not args.root.resolve().is_relative_to(allowed) or not args.replay_root.resolve().is_relative_to(allowed):
        raise ValueError('trial_root_outside_scoped_reports')
    ROOT, REPLAY_ROOT, USE_SCOPE_BRIDGE = args.root, args.replay_root, args.scope_bridge
    {'prepare': prepare, 'review': review, 'report': report}[args.stage]()
