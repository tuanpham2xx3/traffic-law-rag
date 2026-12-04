"""Separate Gold-label effects from retrieval: never modify original rankings."""
import argparse
import hashlib
import json
from pathlib import Path

from traffic_eval.gold_v2.core import load_cases
from tools.eval.benchmark_reranker_ab import score_ranking, _summarize


def rescore(result, cases):
    by_id = {str(c['id']): c for c in cases}
    output = {}
    changed = set()
    for arm, rows in result['rows'].items():
        rescored = []
        for row in rows:
            case = by_id[row['id']]
            targets = case['relevant_chunk_ids']
            if row['expected'] != targets:
                changed.add(row['id'])
            rescored.append({**row, 'expected': targets,
                'metrics': score_ranking(targets, row['post_rerank']),
                'candidate_pool_metrics': score_ranking(targets, row['pre_rerank_top50'],cutoffs=(10,20,50))})
        output[arm] = {'summary': _summarize(rescored), 'rows': rescored}
    return {'dataset_effect_only': True, 'retrieval_rerun': False,
            'original_result_unchanged': True, 'changed_target_case_ids': sorted(changed), 'arms': output}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--result', type=Path, required=True)
    p.add_argument('--gold', nargs='+', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    if a.output.exists():
        raise ValueError('immutable_output_exists')
    result = rescore(json.loads(a.result.read_text(encoding='utf-8')), load_cases(a.gold))
    result['input_pins'] = {str(f): hashlib.sha256(f.read_bytes()).hexdigest() for f in [a.result,*a.gold]}
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print(json.dumps({'changed_target_case_ids':result['changed_target_case_ids'],
                      'dataset_effect_only':True}))


if __name__ == '__main__':
    main()
