"""Create a reviewable failure inventory without inventing root causes."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results-dir', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--trace-results', type=Path, action='append', default=[])
    parser.add_argument('--include-soft', action='store_true', help='Also inventory incomplete facts/citations, not only hard failures')
    args = parser.parse_args()
    fixture = json.loads(args.fixture.read_text(encoding='utf-8'))
    cases = {case['id']: case for case in fixture['cases']}
    rows = [json.loads(line) for line in (args.results_dir / 'gold-scored.jsonl').read_text(encoding='utf-8').splitlines() if line.strip()]
    traces = {}
    for path in args.trace_results:
        for line in path.read_text(encoding='utf-8').splitlines():
            if line.strip():
                trace = json.loads(line)
                traces[trace['caseId']] = trace
    audit = []
    for row in rows:
        reasons = row.get('hardFailures') or []
        non_answer = row.get('answerable') and row.get('status') != 'completed'
        soft = bool(row.get('answerable')) and any(
            row.get(metric, 1) < 1 for metric in ('required_fact_recall', 'citation_recall', 'citation_precision'))
        if not reasons and not non_answer and not (args.include_soft and soft):
            continue
        case = cases[row['caseId']]
        trace = traces.get(row['caseId'], {})
        diagnostics = trace.get('runtimeDiagnostics') or row.get('runtimeDiagnostics') or {}
        audit.append({
            'case_id': row['caseId'], 'domain': case['domain'],
            'question': case['question'], 'split': case['split'],
            'status': row.get('status'), 'hard_failures': reasons,
            'soft_quality_miss': soft,
            'quality_metrics': {key: row.get(key) for key in ('required_fact_recall', 'citation_recall', 'citation_precision')},
            'answer': row.get('answer', ''), 'facts': row.get('facts', []),
            'forbidden_claims': row.get('forbidden_claims', []),
            'candidate_ids_observed': row.get('retrievedChunkIds', []),
            'retrieved_ids_scope': 'Recorded prompt/evidence IDs; not a verified complete candidate pool',
            'citation_ids': row.get('citationIds', []),
            'diagnostics': diagnostics or row.get('runtimeDiagnostics'),
            'observed_failure_layer': (
                'scope_policy' if diagnostics.get('sourceVerdict') == 'unsupported_scope' else
                'source_verification' if diagnostics.get('sourceVerdict') == 'source_verification_failed' else
                'single_leaf_policy' if (diagnostics.get('rf15') or {}).get('plan_decision') == 'single_leaf_clarify' else
                'evaluator_stop_button_selector' if 'request_controls_stuck' in reasons and trace.get('uiSettled') is True else
                'unknown'
            ),
            'root_cause': 'unknown',
            'next_check': ('trace_scope_planner_and_evidence' if non_answer else
                           'reprobe_ui_completion' if 'request_controls_stuck' in reasons else
                           'compare_claims_with_gold_and_source'),
        })
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / 'failure-audit.jsonl').write_text(''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in audit), encoding='utf-8')
    counts = Counter(row['next_check'] for row in audit)
    lines = ['# Audit lỗi live Gold', '',
             'Root cause chưa được xác nhận; next_check chỉ là bước điều tra.', '',
             '| Case | Domain | Status | Hard failures | Next check |',
             '|---|---|---|---|---|']
    for row in audit:
        lines.append('| ' + ' | '.join(str(row[key]) for key in ('case_id', 'domain', 'status', 'hard_failures', 'next_check')) + ' |')
    (args.output_dir / 'failure-audit.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(json.dumps({'case_count': len(audit), 'next_checks': counts}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
