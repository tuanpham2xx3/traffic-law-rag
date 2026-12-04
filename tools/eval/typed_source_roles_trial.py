"""Offline, immutable role-fact replay. No provider calls, no pass inflation."""
from pathlib import Path
from copy import deepcopy

from tools.eval.proposition_shadow import read, write, sha
from traffic_rag.runtime.typed_effective_dates import extract_date_facts, check_date_claims, render_date_source_summary
from traffic_rag.runtime.typed_exam_rules import extract_exam_rule, compare_score_under_assumptions

ROOT = Path('reports/typed-source-roles-v3')
CANARY = Path('reports/unit-verification-next-v1/language60-recovered-v1')


def main():
    if ROOT.exists():
        raise ValueError('immutable_run_exists')
    cases = {c['id']: c for c in read(CANARY / 'canary-cases.json')}
    cached = read(CANARY / 'generated.json')
    fields = ('document', 'role', 'target', 'date', 'exception', 'chunk_id', 'source_sha256')
    date_rows = []
    for cid in ('pack3-n11', 'pack3-n16'):
        chunks = cases[cid]['admitted_chunks']
        facts = extract_date_facts(chunks)
        correct = [{k: f[k] for k in fields} for f in facts['facts']]
        if len(correct) != 2:
            raise ValueError('date_fixture_drift')
        wrong = deepcopy(correct)
        wrong[0]['date'], wrong[1]['date'] = wrong[1]['date'], wrong[0]['date']
        date_rows.append({'id': cid, 'facts': facts,
                          'server_fact_self_check': check_date_claims(correct, chunks),
                          'adversarial_swapped_roles': check_date_claims(wrong, chunks),
                          'bounded_source_summary': render_date_source_summary(chunks),
                          'cached_model_answer_approved': False})
    exam_rows = []
    for cid in ('pack2-n11', 'pack2-n16'):
        chunks = cases[cid]['admitted_chunks']
        if len(chunks) != 1:
            raise ValueError('exam_fixture_drift')
        rule = extract_exam_rule(chunks[0])
        if rule['status'] != 'source_rule':
            raise ValueError('exam_grammar_unresolved')
        row = {'id': cid, 'source_rule': rule, 'cached_model_answer_approved': False}
        if cid == 'pack2-n16':
            # These are EXPLICIT developer-authored arithmetic test inputs, not
            # automatically extracted/verified user facts. No hidden NLP claim.
            row['arithmetic_control'] = compare_score_under_assumptions(
                chunks[0], licence_class='A1', numerator=22, denominator=25, wrong_fatal_question=True)
        exam_rows.append(row)
    summary = {'provider_calls': 0, 'promoted': False, 'serving_changed': False,
               'full_trial_expanded': False, 'may_override_guard': False,
               'unchanged_frozen_canary': {'count': len(cached), 'new_hard_approvals': 0},
               'date_cases_with_bounded_source_excerpts': sum(
                   r['bounded_source_summary']['status'] == 'source_excerpt' for r in date_rows),
               'swapped_date_controls_inconsistent': sum(
                   all(x['status'] == 'inconsistent' for x in r['adversarial_swapped_roles']['rows'])
                   for r in date_rows),
               'exam_source_rules_extracted': len(exam_rows),
               'interpretation_or_full_prose_coverage_certified': False,
               'independent_gold': False, 'current_validity_certified': False}
    ROOT.mkdir(parents=True)
    write(ROOT, 'report.json', {**summary, 'date_rows': date_rows, 'exam_rows': exam_rows})
    pins = [CANARY / 'canary-cases.json', CANARY / 'generated.json',
            Path('traffic_rag/runtime/typed_effective_dates.py'), Path('traffic_rag/runtime/typed_exam_rules.py'),
            Path('tests/test_typed_source_roles.py'), Path(__file__)]
    write(ROOT, 'manifest.json', {'pins': {str(p): sha(p) for p in pins}})
    print(summary)


if __name__ == '__main__':
    main()
