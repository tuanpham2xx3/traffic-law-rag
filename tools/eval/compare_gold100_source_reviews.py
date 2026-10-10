"""Compare Gold preparation editions, never matched RAG performance."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


def compare(before, after):
    def index(report):
        rows = report.get('rows', [])
        ids = [row['case']['id'] for row in rows]
        if len(ids) != len(set(ids)):
            raise ValueError('duplicate_case_ids')
        return {row['case']['id']: row for row in rows}
    old, new = index(before), index(after)
    ids = sorted(set(old) | set(new))
    changes = []; transitions = Counter(); changed = Counter(); errors = []
    for cid in ids:
        a, b = old.get(cid), new.get(cid)
        if a is None or b is None:
            errors.append({'id': cid, 'error': 'missing_before' if a is None else 'missing_after'})
            changes.append({'id': cid, 'before_status': a['status'] if a else 'missing',
                            'after_status': b['status'] if b else 'missing'})
            continue
        transitions[a['status'] + ' -> ' + b['status']] += 1
        fields = []
        for field in ('question', 'expected_answer', 'required_facts'):
            if a['case'].get(field) != b['case'].get(field):
                changed[field] += 1; fields.append(field)
        old_chunk = (a['case'].get('source') or {}).get('chunk_id')
        new_chunk = (b['case'].get('source') or {}).get('chunk_id')
        if old_chunk != new_chunk:
            changed['source_chunk'] += 1; fields.append('source_chunk')
        changes.append({'id': cid, 'before_status': a['status'], 'after_status': b['status'],
                        'changed_fields': fields, 'before_chunk': old_chunk, 'after_chunk': new_chunk})
    if len(old) != 100 or len(new) != 100:
        errors.append({'error': 'incomplete100_denominator', 'before': len(old), 'after': len(new)})
    def groups(rows):
        return dict(Counter((row['case'].get('source') or {}).get('split_family') or
                            (row['case'].get('source') or {}).get('chunk_id', 'policy_control').split('::')[0]
                            for row in rows.values()))
    return {'version': 'gold100-source-review-comparison-v1', 'expected_denominator': 100,
            'before_cases': len(old), 'after_cases': len(new), 'union_cases': len(ids),
            'before_status_counts': dict(Counter(row['status'] for row in old.values())),
            'after_status_counts': dict(Counter(row['status'] for row in new.values())),
            'transitions': dict(transitions), 'changed_counts': dict(changed),
            'before_source_groups': groups(old), 'after_source_groups': groups(new),
            'rows': changes, 'errors': errors, 'matched_rag_experiment': False,
            'be_accuracy_measured': False, 'confidence_intervals': None,
            'interpretation': 'Gold source-review preparation only. Changed questions/sources/facts prohibit matched RAG improvement or BE accuracy claims; no paired CI is computed.'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--before-dir', type=Path, required=True)
    parser.add_argument('--after-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--before-report-name', default='gold100-review-report.json')
    parser.add_argument('--after-report-name', default='gold100-review-report.json')
    args = parser.parse_args()
    for name in (args.before_report_name, args.after_report_name):
        if (not name or '/' in name or '\\' in name or ':' in name or
                Path(name).name != name or not name.endswith('.json')):
            raise ValueError('invalid_report_basename')
    if args.output.exists():
        raise FileExistsError('immutable_comparison_output')
    paths = [args.before_dir / args.before_report_name, args.after_dir / args.after_report_name]
    inputs = [path.read_bytes() for path in paths]
    report = compare(*(json.loads(data) for data in inputs))
    report['input_hashes'] = {str(path): hashlib.sha256(data).hexdigest() for path, data in zip(paths, inputs)}
    with args.output.open('x', encoding='utf-8') as file:
        json.dump(report, file, ensure_ascii=False, indent=2)
    print(json.dumps({key: value for key, value in report.items() if key != 'rows'}, ensure_ascii=False))


if __name__ == '__main__':
    main()
