"""Export an auditable comparison; missing telemetry is not zero cost."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path


METRICS = ('requiredFactRecall', 'citationRecall', 'citationPrecision',
           'successfulAnswerOrRefusalRate', 'hardFailureCount', 'latencyP95Ms')


def percentile(values, quantile):
    return sorted(values)[max(0, math.ceil(len(values)*quantile)-1)] if values else None


def telemetry(rows):
    slices = {'warm': [], 'cold': [], 'unknown': []}
    for row in rows:
        diagnostics = row.get('runtimeDiagnostics') or {}
        hit = diagnostics.get('cacheHit')
        group = 'warm' if hit is True else 'cold' if hit is False else 'unknown'
        slices[group].append(row)
    usages = [(row.get('runtimeDiagnostics') or {}).get('providerUsage')
              for row in slices['cold']]
    nonzero_usages = [usage for usage in usages if isinstance(usage, dict)
                      and isinstance(usage.get('total_tokens'), (int, float)) and usage['total_tokens'] > 0]
    totals = {field: sum(usage.get(field, 0) or 0 for usage in nonzero_usages)
              for field in ('input_tokens', 'output_tokens', 'thought_tokens', 'total_tokens')}
    return {
        'status_counts': dict(Counter(row.get('status', 'unknown') for row in rows)),
        'cache_slices': {
            group: {'count': len(items), 'p95_ms': percentile(
                [float(row['terminalMs']) for row in items
                 if isinstance(row.get('terminalMs'), (int, float))], .95)}
            for group, items in slices.items()},
        'provider_usage_observed_count': sum(
            isinstance((row.get('runtimeDiagnostics') or {}).get('providerUsage'), dict)
            for row in rows),
        'provider_attempts_observed_count': sum(
            (row.get('runtimeDiagnostics') or {}).get('providerAttempts') is not None
            for row in rows),
        'cost_measured': False,
        'uncached_nonzero_usage_records': len(nonzero_usages),
        'observed_uncached_token_totals': totals if nonzero_usages else None,
        'note': 'Cache=false is observed metadata, not a controlled cold-cache experiment. '
                'Token totals are partial API telemetry for recorded generation fields, not a complete billing ledger. '
                'Zero usage may be a placeholder. No provider cost inferred from missing token/price telemetry.',
    }


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def compare(baseline, candidate, baseline_rows, candidate_rows):
    baseline_ids = [row.get('caseId') for row in baseline_rows]
    candidate_ids = [row.get('caseId') for row in candidate_rows]
    matched = (len(set(baseline_ids)) == len(baseline_ids)
               and len(set(candidate_ids)) == len(candidate_ids)
               and set(baseline_ids) == set(candidate_ids)
               and bool(baseline_ids) and None not in baseline_ids + candidate_ids)
    return {'matched_unique_cases': matched,
            'metrics': {metric: {'baseline': baseline[metric], 'candidate': candidate[metric],
                                'delta': candidate[metric]-baseline[metric] if matched else None}
                        for metric in METRICS},
            'candidate_telemetry': telemetry(candidate_rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--baseline-results', type=Path, help='Use immutable raw answers outside the rescore directory')
    parser.add_argument('--candidate-results', type=Path)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    paths = []
    inputs = []
    for directory, supplied_raw in ((args.baseline, args.baseline_results), (args.candidate, args.candidate_results)):
        summary_path = directory/'gold-summary.json'
        raw_path = supplied_raw or directory/'gold-results.jsonl'
        paths.extend((summary_path, raw_path))
        inputs.append((json.loads(summary_path.read_text(encoding='utf-8')), read_jsonl(raw_path)))
    report = compare(inputs[0][0], inputs[1][0], inputs[0][1], inputs[1][1])
    gate_path = args.candidate/'campaign-target-gate.json'
    report['campaign_gate'] = json.loads(gate_path.read_text(encoding='utf-8')) if gate_path.exists() else None
    if gate_path.exists():
        paths.append(gate_path)
    report['artifact_sha256'] = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    report['comparison_limitations'] = [
        'Sequential observational runs; not a randomized causal experiment.',
        'Use the same evaluator revision for both summaries; retain original scores separately.',
        'Exact legal-unit citation matching does not prove semantic citation completeness.',
        'No security, load, dialogue, or unseen holdout acceptance inferred from Gold runs.',
    ]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir/'campaign-comparison.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    lines = ['# Quality campaign comparison', '',
             f"Matched unique case sets: {report['matched_unique_cases']}", '',
             '| Metric | Baseline | Candidate | Delta |', '|---|---:|---:|---:|']
    for metric, values in report['metrics'].items():
        lines.append(f"| {metric} | {values['baseline']:.4f} | {values['candidate']:.4f} | {values['delta']} |")
    lines += ['', '## Limits', ''] + ['- '+item for item in report['comparison_limitations']]
    lines += ['', 'Provider token/cost coverage and cache slices: see accompanying JSON.', '']
    (args.output_dir/'campaign-comparison.md').write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps({key: report[key] for key in ('matched_unique_cases', 'metrics', 'candidate_telemetry')}))
    return 0 if report['matched_unique_cases'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
