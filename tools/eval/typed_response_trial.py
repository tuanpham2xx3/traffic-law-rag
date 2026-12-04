"""Matched immutable replay of legacy outputs and explicit typed repairs."""
from collections import Counter
from pathlib import Path

from tools.eval.proposition_shadow import read, write, sha
from tools.eval.source_excerpt_trial import payload
from tools.eval.unit_verification_trial import verifier
from traffic_rag.runtime import bounded_response_policy_v2 as legacy
from traffic_rag.runtime import typed_response_policy as candidate
from traffic_rag.runtime.date_statement_verifier import verify_date_statement
from traffic_rag.runtime.exam_statement_verifier import verify_exam_statement

ROOT = Path('reports/end-flow-v1/replay-v1')
NL = Path('reports/unit-verification-next-v1/language60-recovered-v1')


def source_proof(c, answer, ids):
    selected = [x for x in c['admitted_chunks'] if x['chunk_id'] in ids]
    kw = dict(question=c['question'], trusted_context=c.get('trusted_context', []))
    date = verify_date_statement(answer=answer, chunks=selected, **kw)
    exam = verify_exam_statement(answer, selected, **kw)
    return {'date': date, 'exam': exam}


def replay(c, draft, ledger):
    kw = dict(question=c['question'], trusted_context=c.get('trusted_context', []),
        chunks=c['admitted_chunks'], ledger=ledger, payload=payload(draft))
    decisions, reports = legacy.verify_units(**kw)
    before = legacy.compose_response(**kw, hard_unit_decisions=decisions)
    after = candidate.compose_response(**kw, hard_unit_decisions=decisions)
    if before != after['legacy']:
        raise ValueError('legacy_output_drift')
    return {'id': c['id'], 'before': before, 'candidate': after, 'legacy_unit_reports': reports,
        'original_source_proof': source_proof(c, draft['answer'], draft['citations'])}


def main():
    if ROOT.exists():
        raise ValueError('immutable_trial_exists')
    paths = [NL / 'canary-cases.json', NL / 'generated.json',
        Path('reports/answer-evidence-v1/candidate/contracts.json'),
        Path('reports/answer-evidence-v1/candidate/ledgers.json'),
        Path('reports/answer-evidence-v1/candidate/units.json'),
        Path('reports/answer-evidence-v1/recovery-v1/units.json'),
        Path('reports/answer-evidence-v1/recovery-v1/report.json'),
        Path('reports/unit-verification-next-v1/regression90/report.json'),
        Path('reports/per-claim-evidence-v1/controls.json'),
        Path('traffic_rag/runtime/typed_response_policy.py'),
        Path('traffic_rag/runtime/typed_question_coverage.py'),
        Path('traffic_rag/runtime/date_statement_verifier.py'),
        Path('traffic_rag/runtime/exam_statement_verifier.py'),
        Path('traffic_rag/runtime/typed_effective_dates.py'),
        Path('traffic_rag/runtime/typed_exam_rules.py'),
        Path('traffic_rag/runtime/bounded_response_policy_v2.py'),
        Path('tools/eval/typed_response_trial.py'),
        Path('tests/test_typed_question_coverage.py'),
        Path('tests/test_exam_statement_verifier.py'),
        Path('tests/test_typed_response_policy.py')]
    cases = {c['id']: c for c in read(paths[0])}
    canary = []
    for r in read(paths[1]):
        if not r['evaluated']:
            raise ValueError('missing_canary_result')
        c = cases[r['id']]
        row = replay(c, r['draft'], c['ledger'])
        if any(row['before'][k] != r['response'][k] for k in ('answer', 'citations', 'accepted_units', 'gap_units', 'disposition')):
            raise ValueError('canary_baseline_drift')
        canary.append(row)
    contracts = {c['id']: c for c in read(paths[2])}
    ledgers = read(paths[3])
    units, recovered = read(paths[4]), read(paths[5])
    if set(units) & set(recovered):
        raise ValueError('duplicate_recovery')
    units = {**units, **recovered}
    previous = {r['id']: r['after'] for r in read(paths[7])['rows']}
    regression = []
    for r in read(paths[6])['rows']:
        c, d = contracts[r['id']], r['draft']
        if any(units[r['id']][k] != d[k] for k in ('answer', 'citations')):
            raise ValueError('frozen_draft_drift')
        _, whole = verifier(c['question'], d['answer'], d['citations'], c['admitted_chunks'])
        if whole != previous[r['id']]:
            raise ValueError('whole_verifier_drift')
        row = replay(c, units[r['id']], ledgers[r['id']])
        row['whole_legacy_verdict'] = whole['verdict']
        regression.append(row)
    controls = []
    for c in read(paths[8])['cases']:
        p = source_proof(c, c['draft'], c['cited_ids'])
        controls.append({'id': c['id'], 'expected_supported': c['expected_supported'], 'proof': p})
    wrong = sum(not r['expected_supported'] and any(p['verdict'] == 'passed_source_relative'
        for p in r['proof'].values()) for r in controls)
    if wrong:
        raise ValueError('negative_original_prose_accepted')
    summary = {'provider_calls': 0, 'serving_changed': False, 'promoted': False,
        'legacy_hard_gate_passed_90': sum(r['whole_legacy_verdict'] == 'passed' for r in regression),
        'legacy_parity_90': len(regression),
        'legacy_canary': dict(Counter(r['before']['disposition'] for r in canary)),
        'candidate_canary': dict(Counter(r['candidate']['candidate_disposition'] for r in canary)),
        'legacy_unit_policy_90': dict(Counter(r['before']['disposition'] for r in regression)),
        'candidate_unit_policy_90': dict(Counter(r['candidate']['candidate_disposition'] for r in regression)),
        'new_repaired_queries_90': sum(bool(r['candidate']['repairs']) for r in regression),
        'canary_citation_completed_queries': sum(any(p['added_citations'] for p in r['candidate']['repairs']) for r in canary),
        'negative_control_false_accepts': wrong, 'negative_control_count': sum(not r['expected_supported'] for r in controls),
        'question_coverage_for_legacy_accepted_unverified': True,
        'current_validity_verified': False, 'independent_holdout': False,
        'full90_quality_accepted': False}
    ROOT.mkdir(parents=True)
    write(ROOT, 'report.json', {**summary, 'canary_rows': canary,
        'regression_rows': regression, 'control_rows': controls})
    write(ROOT, 'manifest.json', {'pins': {str(p): sha(p) for p in paths}})
    print(summary)


if __name__ == '__main__':
    main()
