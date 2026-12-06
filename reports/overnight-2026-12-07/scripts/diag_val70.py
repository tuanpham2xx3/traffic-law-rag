import json
from pathlib import Path

bundle = Path('reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5')
val = [json.loads(l) for l in (bundle / 'validation.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
roles = {r['query_id']: r for r in map(json.loads, (bundle / 'validation-roles.jsonl').read_text(encoding='utf-8').splitlines()) if r}

base_run = json.load(open('reports/train431-learning-curve-v1/anchoring-v1/colab-result-2026-12-04/extracted/anchored-runs/runs.json', encoding='utf-8'))
base_pq = {r['query_id']: r for r in base_run['baseline']['per_query']}
anch_pq = {r['query_id']: r for r in base_run['runs'][1]['metrics']['per_query']}

base_scores = {(r['query_id'], r['chunk_id']): r['score'] for r in map(json.loads, Path('reports/train431-learning-curve-v1/anchoring-v1/colab-result-2026-12-04/extracted/anchored-runs/baseline/validation-scores.jsonl').read_text(encoding='utf-8').splitlines()) if r}

print('=== Multi-fact queries in validation70 ===')
for row in val:
    qid = row['query_id']
    if len(row['required_facts']) > 1:
        cands = sorted(row['candidates'], key=lambda c: -base_scores[(qid, c['chunk_id'])])
        fact_ranks = {}
        for idx, c in enumerate(cands, 1):
            for fi in c.get('fully_supported_fact_indices', []):
                fact_ranks.setdefault(fi, idx)
        print(f"{qid} (facts={len(row['required_facts'])}): base_mrr={base_pq[qid]['mrr10']:.3f} base_ndcg={base_pq[qid]['ndcg10']:.3f} anch_all={anch_pq[qid]['all_fact_coverage10']} fact_first_ranks={fact_ranks}")

print('\n=== Queries where base MRR@10 < 1.0 ===')
low_mrr = [(qid, base_pq[qid]['mrr10'], base_pq[qid]['ndcg10'], roles[qid]['topic'], roles[qid]['difficulty'])
           for qid in base_pq if base_pq[qid]['mrr10'] < 1.0]
for item in sorted(low_mrr, key=lambda x: x[1]):
    print(f"  {item[0]}: mrr={item[1]:.3f} ndcg={item[2]:.3f} topic={item[3]} diff={item[4]}")
print(f"Total MRR < 1.0: {len(low_mrr)} / 70")
