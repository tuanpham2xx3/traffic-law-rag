"""Export the two validation regressions without training or model loading."""
import argparse
import hashlib
import json
from pathlib import Path


def export(bundle: Path, run: Path) -> dict:
    ids = {'v3-val-007', 'v3-val-026'}
    pools = {r['query_id']: r for r in map(json.loads, (bundle / 'validation.jsonl').read_text(encoding='utf-8').splitlines()) if r['query_id'] in ids}
    result = {'schema': 'train431-two-query-diagnostic-v1', 'locked_test_read': False, 'optimizer_steps': 0, 'queries': {}}
    for name in ('baseline', 'S431-epoch2'):
        path = run / name / 'validation-scores.jsonl'
        scores = {(r['query_id'], r['chunk_id']): float(r['score']) for r in map(json.loads, path.read_text(encoding='utf-8').splitlines()) if r['query_id'] in ids}
        result[name + '_scores_sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
        for qid, pool in pools.items():
            ranked = sorted(pool['candidates'], key=lambda c: (-scores[qid, c['chunk_id']], int(c.get('rank', 10**9)), c['chunk_id']))
            rows = [{'rank': i, 'chunk_id': c['chunk_id'], 'score': scores[qid, c['chunk_id']], 'verdict': c['relevance_verdict'], 'fully_supported_fact_indices': c['fully_supported_fact_indices']} for i, c in enumerate(ranked, 1)]
            result['queries'].setdefault(qid, {})[name] = {'top20': rows[:20], 'evidence_ranks': [r for r in rows if r['fully_supported_fact_indices']]}
    result['validation_sha256'] = hashlib.sha256((bundle / 'validation.jsonl').read_bytes()).hexdigest()
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--bundle', type=Path, default=Path('/content/train431-bundle-v5'))
    p.add_argument('--run', type=Path, default=Path('/content/train431-results/20261106T035526_101220Z/training-runs'))
    args = p.parse_args()
    print(json.dumps(export(args.bundle, args.run), ensure_ascii=False, indent=2))
