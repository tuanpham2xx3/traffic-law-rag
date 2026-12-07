import json
from pathlib import Path
from collections import Counter

bundle = Path('reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5')
train = [json.loads(l) for l in (bundle / 'S431/train-pairs.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
print('TRAIN pairs:', len(train), 'queries:', len({r['query_id'] for r in train}))
print('Label counts:', Counter(r['label'] for r in train))
print('Mining kinds:', Counter(r.get('mining_kind') for r in train))
q_counts = Counter(r['query_id'] for r in train)
print('Pairs per query dist:', Counter(q_counts.values()))

val = [json.loads(l) for l in (bundle / 'validation.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
print('VAL queries:', len(val))
print('VAL facts dist:', Counter(len(r['required_facts']) for r in val))

base_scores = {(r['query_id'], r['chunk_id']): r['score'] for r in map(json.loads, (Path('reports/train431-learning-curve-v1/anchoring-v1/colab-result-2026-12-04/extracted/anchored-runs/baseline/validation-scores.jsonl')).read_text(encoding='utf-8').splitlines()) if r}
anch_scores = {(r['query_id'], r['chunk_id']): r['score'] for r in map(json.loads, (Path('reports/train431-learning-curve-v1/anchoring-v1/colab-result-2026-12-04/extracted/anchored-runs/S431-anchor-epoch2/validation-scores.jsonl')).read_text(encoding='utf-8').splitlines()) if r}

for qid in ['v3-val-007', 'v3-val-026']:
    row = next(r for r in val if r['query_id'] == qid)
    print(f'\n=== {qid} ===')
    print('Query:', row['query'])
    print('Facts:', row['required_facts'])
    cands_base = sorted(row['candidates'], key=lambda c: -base_scores[(qid, c['chunk_id'])])
    cands_anch = sorted(row['candidates'], key=lambda c: -anch_scores[(qid, c['chunk_id'])])
    print('-- Base top 12 --')
    for i, c in enumerate(cands_base[:12], 1):
        cid = c['chunk_id']
        print(f"  {i:2d}. {base_scores[(qid, cid)]:+.4f} {c['relevance_verdict']:16s} full={c.get('fully_supported_fact_indices')} {cid}")
    print('-- Anchored e2 top 12 --')
    for i, c in enumerate(cands_anch[:12], 1):
        cid = c['chunk_id']
        print(f"  {i:2d}. {anch_scores[(qid, cid)]:+.4f} {c['relevance_verdict']:16s} full={c.get('fully_supported_fact_indices')} {cid}")
