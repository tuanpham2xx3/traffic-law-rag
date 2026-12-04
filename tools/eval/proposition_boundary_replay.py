"""Zero-call boundary-only quote normalization; raw failures stay frozen."""
import argparse
import copy
from pathlib import Path

from tools.eval.proposition_shadow import read, records, sha, valid_result, write
from traffic_rag.runtime.proposition_review import validate_review


def normalize_quote_boundaries(payload, cited_ids, chunks):
    result, changes = copy.deepcopy(payload), []
    sources = {c['chunk_id']: c['text'] for c in chunks}
    if not isinstance(result, dict) or not isinstance(result.get('checks'), list):
        return result, changes
    for i, check in enumerate(result['checks']):
        if not isinstance(check, dict) or not isinstance(check.get('bindings'), list):
            continue
        for j, b in enumerate(check['bindings']):
            if not isinstance(b, dict):
                continue
            cid, quote = b.get('chunk_id'), b.get('source_quote')
            if not isinstance(cid, str) or cid not in cited_ids or cid not in sources or not isinstance(quote, str) or not quote or len(quote) > 20002:
                continue
            stripped = quote.strip()
            if quote not in sources[cid] and stripped and stripped != quote and stripped in sources[cid]:
                b['source_quote'] = stripped
                changes.append({'check_index': i, 'binding_index': j, 'chunk_id': cid,
                                'raw_quote': quote, 'exact_effective_quote': stripped})
    return result, changes


def replay(parent, output):
    if output.exists():
        raise ValueError('replay_exists')
    manifest = read(parent / 'manifest.json')
    for n, h in manifest['pins'].items():
        if sha(parent / n) != h:
            raise ValueError('parent_input_drift')
    for n, h in read(parent / 'review-manifest.json')['pins'].items():
        if sha(parent / n) != h:
            raise ValueError('parent_review_drift')
    jobs = {j['id']: j['prompt'] for j in read(parent / 'review-jobs.json')}
    results = records(parent, 'review-results.json', jobs)
    partitions = {p['id']: p['partition'] for p in read(parent / 'partitions.json')}
    originals = read(parent / 'report.json')['rows']
    failures = {r['id'] for r in originals if not r['evaluated']}
    recovered, skipped = [], []
    for c in read(parent / 'contracts.json'):
        if c['id'] not in failures:
            continue
        try:
            raw = valid_result(results.get(c['id'], {}), jobs[c['id']])
            effective, changes = normalize_quote_boundaries(raw, c['cited_ids'], c['admitted_chunks'])
            if not changes:
                raise ValueError('no_exact_boundary_recovery')
            checked = validate_review(effective, c['draft'], c['cited_ids'], c['admitted_chunks'], partitions[c['id']])
            recovered.append({'id': c['id'], 'review': checked, 'normalization': changes,
                              'raw_initial_failure': True, 'new_model_calls': 0})
        except (ValueError, KeyError, TypeError) as exc:
            skipped.append({'id': c['id'], 'error_class': type(exc).__name__})
    output.mkdir(parents=True)
    paths = [parent / n for n in ('manifest.json', 'review-manifest.json', 'contracts.json', 'review-results.json', 'partitions.json', 'review-jobs.json', 'report.json')]
    paths += [Path(__file__), Path('traffic_rag/runtime/proposition_review.py')]
    write(output, 'report.json', {'shadow_only': True, 'promoted': False, 'new_model_calls': 0,
        'parent_raw_report_unchanged': True, 'input_pins': {str(p): sha(p) for p in paths},
        'recovered': recovered, 'remaining_errors': skipped})
    return {'boundary_recovered': len(recovered), 'remaining_errors': len(skipped), 'new_model_calls': 0}


if __name__ == '__main__':
    import json
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--parent', type=Path, required=True)
    p.add_argument('--dir', type=Path, required=True)
    a = p.parse_args()
    print(json.dumps(replay(a.parent, a.dir)))
