"""Post-review lexical quantity diagnostics; no semantic or serving override."""
import argparse
from pathlib import Path

from tools.eval.proposition_shadow import read, records, sha, valid_result, write
from traffic_rag.runtime.proposition_review import validate_review
from traffic_rag.runtime.scoped_numeric_audit import audit_numeric_bindings


def report(root, output_name='numeric-diagnostics.json'):
    if Path(output_name).name != output_name or not output_name.endswith('.json'):
        raise ValueError('invalid_output_name')
    manifest = read(root / 'manifest.json')
    for n, h in manifest['pins'].items():
        if sha(root / n) != h:
            raise ValueError('input_drift')
    for n, h in read(root / 'review-manifest.json')['pins'].items():
        if sha(root / n) != h:
            raise ValueError('review_input_drift')
    jobs = {j['id']: j['prompt'] for j in read(root / 'review-jobs.json')}
    results = records(root, 'review-results.json', jobs)
    partitions = {p['id']: p['partition'] for p in read(root / 'partitions.json')}
    rows = []
    for c in read(root / 'contracts.json'):
        row = {'id': c['id'], 'diagnostics': [], 'review_evaluated': False}
        try:
            p = partitions[c['id']]
            checked = validate_review(valid_result(results.get(c['id'], {}), jobs[c['id']]), c['draft'], c['cited_ids'], c['admitted_chunks'], p)
            segments = {s['id']: s for s in p['segments']}
            row['review_evaluated'] = True
            for check in checked['checks']:
                if check['status'] != 'supported':
                    continue
                row['diagnostics'].append({'proposition_id': check['id'], 'audit': audit_numeric_bindings(segments[check['id']]['quote'], [b['source_quote'] for b in check['bindings']])})
        except (ValueError, KeyError, TypeError) as exc:
            row['error_class'] = type(exc).__name__
        rows.append(row)
    paths = [root / n for n in ('contracts.json', 'partitions.json', 'review-jobs.json', 'review-results.json', 'manifest.json', 'review-manifest.json')]
    paths.extend([Path(__file__), Path('traffic_rag/runtime/scoped_numeric_audit.py')])
    result = {'shadow_only': True, 'may_override_guard': False, 'semantic_role_unverified': True,
              'input_pins': {str(p): sha(p) for p in paths}, 'rows': rows}
    write(root, output_name, result)
    return {'rows': len(rows), 'supported_propositions_audited': sum(len(r['diagnostics']) for r in rows),
            'propositions_requiring_review': sum(d['audit']['requires_review'] for r in rows for d in r['diagnostics'])}


if __name__ == '__main__':
    import json
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dir', type=Path, required=True)
    p.add_argument('--output-name', default='numeric-diagnostics.json')
    a = p.parse_args()
    print(json.dumps(report(a.dir, a.output_name)))
