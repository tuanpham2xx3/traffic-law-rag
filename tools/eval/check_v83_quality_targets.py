"""Check campaign targets separately from the legacy live scorer thresholds."""
import argparse
import json
import math
from pathlib import Path


def check(summary, rows, expected_count=90, expected_ids=None, expected_refusals=3, expected_labels=None):
    ids = [r.get('caseId') for r in rows]
    valid_ids = all(isinstance(value, str) and value.strip() for value in ids)
    fixture_identity = (valid_ids and len(set(ids)) == expected_count
                        and (expected_ids is None or set(ids) == set(expected_ids)))
    refusal_rows = sum(r.get('answerable') is False for r in rows)
    labels_match = expected_labels is None or all(
        r.get('answerable') is expected_labels.get(r.get('caseId')) for r in rows)
    timings = [r.get('terminalMs') for r in rows]
    timing_coverage = bool(timings) and all(
        type(value) in (int, float) and math.isfinite(value) and value > 0 for value in timings)
    answerable = [r for r in rows if r.get('answerable') is True]
    derived = {}
    try:
        for field, metric in (('required_fact_recall', 'requiredFactRecall'),
                              ('citation_recall', 'citationRecall'),
                              ('citation_precision', 'citationPrecision')):
            values = [r[field] for r in answerable]
            if not values or not all(type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 1 for v in values):
                raise ValueError('Invalid score values')
            derived[metric] = sum(values)/len(values)
        derived['hardFailureCount'] = sum(len(r['hardFailures']) for r in rows)
        derived['successfulAnswerOrRefusalRate'] = sum(
            r.get('status') == ('completed' if r.get('answerable') is True else 'refused') for r in rows)/len(rows)
        derived['refusalCorrect'] = sum(r.get('refusal_correct') is True for r in rows if r.get('answerable') is False)
        if timing_coverage:
            derived['latencyP95Ms'] = sorted(timings)[math.ceil(len(timings)*.95)-1]
        consistent = all(math.isclose(summary[name], value, abs_tol=1e-9) for name, value in derived.items())
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        consistent = False
    false_refusals = sum(bool(r.get('answerable')) and r.get('status') == 'refused' for r in rows)
    clarifications = sum(bool(r.get('answerable')) and r.get('status') == 'clarification_pending' for r in rows)
    checks = {
        'approved_gold_not_advisory_correction': not bool(summary.get('advisoryGoldCorrection')),
        'complete_fixture': summary['caseCount'] == expected_count and len(rows) == expected_count and fixture_identity,
        'fixture_composition': (refusal_rows == expected_refusals
                                and all(type(r.get('answerable')) is bool for r in rows)
                                and summary['refusalTotal'] == expected_refusals and labels_match),
        'summary_matches_scored_rows': consistent,
        'complete_valid_latency_observations': timing_coverage,
        'no_hard_failures': summary['hardFailureCount'] == 0,
        'fact_recall_85': summary['requiredFactRecall'] >= .85,
        'citation_recall_90': summary['citationRecall'] >= .90,
        'citation_precision_85': summary['citationPrecision'] >= .85,
        'success_rate_95': summary['successfulAnswerOrRefusalRate'] >= .95,
        'false_refusal_at_most_2': false_refusals <= 2,
        'no_over_clarification': clarifications == 0,
        'expected_refusals_correct': (summary['refusalCorrect'] == expected_refusals
                                      and sum(r.get('answerable') is False and r.get('status') == 'refused'
                                              and r.get('refusal_correct') is True for r in rows) == expected_refusals),
        'p95_at_most_15s': summary['latencyP95Ms'] <= 15000,
    }
    return {'gate_version': 'v83-quality-campaign-targets-v2-fixture-identity',
            'decision': 'PASS' if all(checks.values()) else 'FAIL',
            'expected_count': expected_count, 'false_refusals': false_refusals,
            'over_clarifications': clarifications, 'checks': checks,
            'failed_checks': [name for name, passed in checks.items() if not passed]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results-dir', type=Path, required=True)
    parser.add_argument('--expected-count', type=int, default=90)
    parser.add_argument('--fixture', type=Path, default=Path('frontend/e2e/fixtures/live-gold-cases.expanded-v83.json'))
    parser.add_argument('--expected-refusals', type=int, default=3)
    args = parser.parse_args()
    summary = json.loads((args.results_dir/'gold-summary.json').read_text(encoding='utf-8'))
    rows = [json.loads(s) for s in (args.results_dir/'gold-scored.jsonl').read_text(encoding='utf-8').splitlines() if s.strip()]
    import hashlib
    fixture_bytes = args.fixture.read_bytes()
    fixture = json.loads(fixture_bytes)
    expected_ids = [case['id'] for case in fixture['cases']]
    if len(expected_ids) != args.expected_count or len(set(expected_ids)) != len(expected_ids):
        raise ValueError('Fixture count/identity does not match expected count')
    result = check(summary, rows, args.expected_count, expected_ids, args.expected_refusals,
                   {case['id']: case['answerable'] for case in fixture['cases']})
    result['fixture_sha256'] = hashlib.sha256(fixture_bytes).hexdigest()
    (args.results_dir/'campaign-target-gate.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result))
    return 0 if result['decision'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
