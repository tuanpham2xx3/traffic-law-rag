"""Recompute all scores/source proofs; never turn source admission into support."""
import hashlib
import json
from pathlib import Path

from traffic_eval.gold_v2.core import load_cases
from tools.eval.benchmark_reranker_ab import _summarize,score_ranking,legal_unit_id
from tools.eval.next_identity_retrieval import validate_sources

ROOT=Path('reports/multi-intent-allocation-v1')


def main():
    if (ROOT/'verification.json').exists() or (ROOT/'RESULT.md').exists():raise ValueError('immutable_result_exists')
    result=json.loads((ROOT/'result.json').read_text(encoding='utf-8'))
    sources=json.loads((ROOT/'sources.json').read_text(encoding='utf-8'))
    usage=json.loads((ROOT/'provider-usage.json').read_text(encoding='utf-8'))
    request=json.loads((ROOT/'retrieval-request.json').read_text(encoding='utf-8'))
    paths={'corpus.jsonl':Path('reports/final-acceptance-next-v1/corpus/tt65-split-v1/corpus_v1_chunks.candidate.jsonl'),
      'dev.yaml':Path('reports/final-acceptance-next-v1/gold/dev.yaml'),
      'validation.yaml':Path('reports/final-acceptance-next-v1/gold/validation.yaml'),
      'plans.json':ROOT/'extraction/plans.json',
      'aspect_allocation.py':Path('traffic_rag/runtime/aspect_allocation.py'),
      'benchmark_reranker_ab.py':Path('tools/eval/benchmark_reranker_ab.py'),
      'aspect_retrieval_benchmark.py':Path('tools/eval/aspect_retrieval_benchmark.py')}
    if any(hashlib.sha256(p.read_bytes()).hexdigest()!=request['input_pins'][n] for n,p in paths.items()):
        raise ValueError('experiment_source_drift')
    if usage['attempts']!=90 or any(r['ok']!=r['attempts'] for r in usage['runs']):raise ValueError('provider_budget_or_completeness')
    cases=load_cases([paths['dev.yaml'],paths['validation.yaml']])
    corpus={r['chunk_id']:r for r in map(json.loads,paths['corpus.jsonl'].read_text(encoding='utf-8').splitlines())}
    unit_inventory={legal_unit_id(cid) for cid in corpus}
    validations={};gates={};misses={}
    base=result['summary']['baseline']
    for arm,rows in result['rows'].items():
        validations[arm]=validate_sources({'planned_gold_cases':90,'planned_answerable_with_relevant_ids':87,
            'rows':{arm:rows}},sources['arms'][arm],cases,corpus)
        for row in rows:
            if row['metrics']!=score_ranking(row['expected'],row['post_rerank']):raise ValueError('metric_mismatch')
            if row['candidate_pool_metrics']!=score_ranking(row['expected'],row['pre_rerank_top50'],cutoffs=(10,20,50)):
                raise ValueError('pool_metric_mismatch')
        summary=_summarize(rows)
        if summary!=result['summary'][arm]:raise ValueError('summary_mismatch')
        gates[arm]={'recall20_ge_99pct':summary['stable_recall_at_20']>=.99,
          'allhit10_ge_90pct':summary['stable_all_hit_at_10']>=.90,
          'mrr_no_drop':summary['stable_mrr_at_10']>=base['stable_mrr_at_10'],
          'ndcg_no_drop':summary['stable_ndcg_at_10']>=base['stable_ndcg_at_10'],
          'no_reranker_fallback':summary['reranker_fallbacks']==0}
        misses[arm]=[]
        for r in rows:
            if r['metrics']['stable_all_hit_at_10']==1:continue
            expected={legal_unit_id(cid) for cid in r['expected']}
            pool={legal_unit_id(cid) for cid in r['pre_rerank_top50']}
            final={legal_unit_id(cid) for cid in r['post_rerank'][:10]}
            misses[arm].append({'id':r['id'],'missing_corpus':sorted(expected-unit_inventory),
                'missing_pool50':sorted(expected-pool),'missing_top10':sorted(expected-final)})
    verification={'provider_attempts':90,'retries':0,'serving_changes':0,'promoted':False,
      'fresh_human_approval':False,'semantic_coverage_verified':False,'not_full_flow':True,
      'validations':validations,'gates':gates,'misses':misses,
      'eligible_retrieval_candidates':[a for a in ('candidate_a','candidate_b') if all(gates[a].values())],
      'artifact_pins':{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in
            ('result.json','sources.json','retrieval-request.json','provider-usage.json')}}
    with (ROOT/'verification.json').open('x',encoding='utf-8') as f:json.dump(verification,f,ensure_ascii=False,indent=2)
    lines=['# Multi-intent allocation experiment — shadow only','',
      'Same pending5613corpus and corrected Gold edition,90input queries/87answerable, three arms.',
      '90Antigravity extraction attempts,90valid span contracts,zero retries. Contract validity is',
      'NOT intent completeness or legal accuracy. No answer generation/serving changes.', '',
      '| Arm | Recall20 | All-hit10 | MRR10 | nDCG10 | P95 ms | Fallback |',
      '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for a,s in result['summary'].items():
        lines.append(f"| {a} | {s['stable_recall_at_20']:.2%} | {s['stable_all_hit_at_10']:.2%} | {s['stable_mrr_at_10']:.4f} | {s['stable_ndcg_at_10']:.4f} | {s['latency_ms_p95']:.0f} | {s['reranker_fallbacks']} |")
    lines+=['','## Decision','',
      'Retrieval candidates meeting every gate: '+str(verification['eligible_retrieval_candidates'])+'.',
      'No deployment approval from retrieval alone. Exact-ID metrics remain in raw result.json.',
      'All admitted rows/body hashes and all per-case/rank metrics were independently recomputed.', '',
      '## Limits','',
      'Fixed baseline→A→B execution and shared warmed index/model confound latency ordering.',
      'These times exclude prior Gemini extraction and are NOT chat end-to-end latency.',
      'RRF is provenance-aware fusion, not guaranteed semantic coverage of each intent.',
      'Parent/sibling proximity and date-signature equality do not establish applicability.',
      'Existing BM25 fallback date propagation and384token truncation remain limitations.',
      'Inspected development/validation regression is not unseen holdout. Gold/corpus not rewritten.',
      'Full-flow support, independent completeness, false-refusal/context and load/PDF remain unmeasured.']
    with (ROOT/'RESULT.md').open('x',encoding='utf-8') as f:f.write('\n'.join(lines)+'\n')
    print(json.dumps({'verified':True,'eligible_retrieval_candidates':verification['eligible_retrieval_candidates'],
                      'promoted':False,'summary':result['summary']}))


if __name__=='__main__':main()
