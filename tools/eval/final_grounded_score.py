"""Post-freeze original-Gold heuristics; never certify shadow drafts as live answers."""
import argparse
import json
from collections import Counter
from pathlib import Path

from traffic_eval.gold_v2.core import evaluate_answer, load_cases
from tools.eval.benchmark_reranker_ab import legal_unit_id
from tools.eval.final_grounded_shadow import verify
from tools.eval.proposition_shadow import read, sha, write


def score_rows(rows, cases):
    gold = {c['id']: c for c in cases}
    if len(gold) != len(cases) or len({r['id'] for r in rows}) != len(rows) or {r['id'] for r in rows} != set(gold):
        raise ValueError('planned_denominator_mismatch')
    scored = []
    for row in rows:
        case = gold[row['id']]
        draft = row.get('draft', {})
        answer = draft.get('answer', '')
        cited = draft.get('citations', [])
        disposition = draft.get('generation_disposition_advisory', 'technical_error')
        metrics = evaluate_answer(case, answer, citations=cited,
                                  refused=disposition in ('out_of_domain', 'unsupported_source'))
        expected = {legal_unit_id(c) for c in case.get('expected_citations', [])}
        actual = {legal_unit_id(c) for c in cited}
        overlap = expected & actual
        stable_recall = len(overlap) / len(expected) if expected else 1.
        stable_precision = len(overlap) / len(actual) if actual else (0. if expected else 1.)
        if not row['generated']:
            # An unavailable draft is not a successful refusal or complete answer.
            metrics['required_fact_recall'] = 0.
            metrics['refusal_correct'] = False
            metrics['citation_recall'] = metrics['citation_precision'] = 0.
            stable_recall = stable_precision = 0.
        scored.append({'id': row['id'], 'answerable': bool(case['answerable']),
                       'generated': row['generated'], 'disposition_advisory': disposition,
                       'support_evaluated': row['support_evaluated'],
                       'supported_advisory': (row.get('support') or {}).get('supported_advisory'),
                       'hard_verifier_verdict': (row.get('hard_verifier') or {}).get('verdict'),
                       'stable_citation_recall': stable_recall, 'stable_citation_precision': stable_precision,
                       'heuristic_metrics': metrics})
    answerable = [r for r in scored if r['answerable']]
    def mean(field, nested=False):
        values = [r['heuristic_metrics'][field] if nested else r[field] for r in answerable]
        return sum(values) / len(values) if values else None
    return {'release_decision': 'NOT_ELIGIBLE_COMPONENT_RESEARCH',
            'not_legal_accuracy': True, 'not_live_success_or_latency': True,
            'full90_completeness_measured': False, 'planned_cases': len(rows),
            'answerable_denominator': len(answerable),
            'required_fact_recall_heuristic': mean('required_fact_recall', True),
            'exact_citation_recall': mean('citation_recall', True),
            'exact_citation_precision': mean('citation_precision', True),
            'stable_citation_recall': mean('stable_citation_recall'),
            'stable_citation_precision': mean('stable_citation_precision'),
            'disposition_advisory_counts': dict(Counter(r['disposition_advisory'] for r in scored)),
            'answerable_refusal_disposition_count': sum(r['disposition_advisory'] in ('out_of_domain','unsupported_source') for r in answerable),
            'expected_refusal_disposition_match_count': sum(r['heuristic_metrics']['refusal_correct'] for r in scored if not r['answerable']),
            'expected_refusal_denominator': len(scored) - len(answerable),
            'supported_advisory_count': sum(r['supported_advisory'] is True for r in scored),
            'support_evaluated_count': sum(r['support_evaluated'] for r in scored),
            'hard_verifier_passed_count': sum(r['hard_verifier_verdict'] == 'passed' for r in scored),
            'rows': scored}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dir', type=Path, required=True)
    a = p.parse_args()
    verify(a.dir)
    report = read(a.dir / 'report.json')
    if any(sha(a.dir/n) != h for n,h in report['provider_output_pins'].items()):
        raise ValueError('provider_output_drift')
    cases = load_cases([Path('evals/gold/dev.yaml'), Path('evals/gold/validation.yaml')])
    result = score_rows(report['rows'], cases)
    paths = [a.dir/'report.json', Path(__file__), Path('traffic_eval/gold_v2/core.py'),
             Path('tools/eval/benchmark_reranker_ab.py'), Path('evals/gold/dev.yaml'), Path('evals/gold/validation.yaml')]
    result['postfreeze_evaluator_pins'] = {str(p): sha(p) for p in paths}
    write(a.dir, 'original-gold-score.json', result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('rows','postfreeze_evaluator_pins')}))


if __name__ == '__main__':
    main()
