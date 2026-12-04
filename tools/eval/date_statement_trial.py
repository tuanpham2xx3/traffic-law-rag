"""Frozen source-relative date proof; never overrides the serving gate."""
from collections import Counter
from pathlib import Path

from tools.eval.proposition_shadow import read, write, sha
from tools.eval.unit_verification_trial import verifier
from traffic_rag.runtime.date_statement_verifier import verify_date_statement, render_date_statement

ROOT = Path('reports/date-proof-next-v1')
NL = Path('reports/unit-verification-next-v1/language60-recovered-v1')


def proof(c, d):
    ids = d['citations']
    selected = [x for x in c['admitted_chunks'] if x['chunk_id'] in ids]
    if len(selected) != len(set(ids)) or len(ids) != len(set(ids)):
        raise ValueError('citation_identity_failure')
    return verify_date_statement(answer=d['answer'], question=c['question'],
        trusted_context=c.get('trusted_context', []), chunks=selected)


def mutations(c, d, selected):
    """Unchanged evidence, hostile answer changes. All must fail closed."""
    changes = {
        'swap_dates': d['answer'].replace('2025', 'TEMP').replace('2026', '2025').replace('TEMP', '2026'),
        'wrong_document_year': d['answer'].replace('2024', '2023'),
        'wrong_target': d['answer'].replace('khoản 3 Điều 10', 'khoản 4 Điều 10'),
        'extra_unsupported_conclusion': d['answer'] + ' Mọi hành vi đều không bị xử phạt.',
    }
    rows = []
    for name, answer in changes.items():
        if answer == d['answer']:
            continue
        result = verify_date_statement(answer=answer, question=c['question'],
            trusted_context=c.get('trusted_context', []), chunks=selected)
        rows.append({'id': c['id'], 'mutation': name, 'proof': result})
    return rows


def main():
    if ROOT.exists():
        raise ValueError('immutable_run_exists')
    paths = [NL / 'canary-cases.json', NL / 'generated.json',
        Path('reports/answer-evidence-v1/candidate/contracts.json'),
        Path('reports/answer-evidence-v1/recovery-v1/report.json'),
        Path('reports/unit-verification-next-v1/regression90/report.json'),
        Path('reports/per-claim-evidence-v1/controls.json'),
        Path('tools/eval/date_statement_trial.py'),
        Path('traffic_rag/runtime/date_statement_verifier.py'),
        Path('traffic_rag/runtime/typed_effective_dates.py'),
        Path('tests/test_date_statement_verifier.py')]
    cases = {c['id']: c for c in read(paths[0])}
    canary, generated, negative = [], [], []
    for r in read(paths[1]):
        if not r['evaluated']:
            continue
        c, d = cases[r['id']], r['draft']
        canary.append({'id': c['id'], 'original_citations': d['citations'], 'proof': proof(c, d)})
        # Separate server-rendered candidate may add a missing baseline citation.
        # It is NOT counted as proof that the original model answer was valid.
        rendered = render_date_statement(c['admitted_chunks'])
        if rendered.get('status') == 'source_relative_generated_statement':
            generated.append({'id': c['id'], 'candidate': rendered,
                'added_citations': sorted(set(rendered['citations']) - set(d['citations']))})
            # Relative answer is checked unchanged but with newly explicit sources.
            repaired = dict(d, citations=rendered['citations'])
            repaired_proof = proof(c, repaired)
            generated[-1]['original_prose_with_completed_citations'] = repaired_proof
            if repaired_proof['verdict'] == 'passed_source_relative':
                negative.extend(mutations(c, repaired, c['admitted_chunks']))

    contracts = {c['id']: c for c in read(paths[2])}
    previous = {r['id']: r['after'] for r in read(paths[4])['rows']}
    regression = []
    for r in read(paths[3])['rows']:
        c, d = contracts[r['id']], r['draft']
        _, old = verifier(c['question'], d['answer'], d['citations'], c['admitted_chunks'])
        if old != previous[r['id']]:
            raise ValueError('legacy_guard_drift')
        result = proof(c, d)
        regression.append({'id': c['id'], 'legacy_verdict': old['verdict'], 'proof': result})
        if result['verdict'] == 'passed_source_relative':
            selected = [x for x in c['admitted_chunks'] if x['chunk_id'] in d['citations']]
            negative.extend(mutations(c, d, selected))

    controls = []
    for c in read(paths[5])['cases']:
        controls.append({'id': c['id'], 'expected_supported': c['expected_supported'],
            'proof': proof(c, {'answer': c['draft'], 'citations': c['cited_ids']})})
    false_accepts = sum(r['proof']['verdict'] == 'passed_source_relative' for r in negative)
    false_controls = sum(not r['expected_supported'] and r['proof']['verdict'] == 'passed_source_relative'
        for r in controls)
    if false_accepts or false_controls:
        raise ValueError('negative_false_accept')
    summary = {'provider_calls': 0, 'serving_changed': False, 'promoted': False,
        'legacy_hard_gate_passed_90': sum(r['legacy_verdict'] == 'passed' for r in regression),
        'legacy_parity_90': len(regression),
        'additional_source_relative_proofs_90': sum(r['legacy_verdict'] != 'passed'
            and r['proof']['verdict'] == 'passed_source_relative' for r in regression),
        'original_canary_proofs': dict(Counter(r['proof']['verdict'] for r in canary)),
        'server_rendered_candidates': len(generated),
        'completed_citation_proofs': sum(r['original_prose_with_completed_citations']['verdict']
            == 'passed_source_relative' for r in generated),
        'mutation_controls': len(negative), 'mutation_false_accepts': false_accepts,
        'negative_controls': sum(not r['expected_supported'] for r in controls),
        'negative_control_false_accepts': false_controls,
        'question_coverage_verified': False, 'current_validity_verified': False,
        'independent_holdout': False}
    ROOT.mkdir(parents=True)
    write(ROOT, 'report.json', {**summary, 'canary_rows': canary,
        'generated_candidates': generated, 'regression_rows': regression,
        'mutation_rows': negative, 'control_rows': controls})
    write(ROOT, 'manifest.json', {'pins': {str(p): sha(p) for p in paths}})
    print(summary)


if __name__ == '__main__':
    main()
