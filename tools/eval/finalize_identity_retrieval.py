"""Verify and report corrected-edition retrieval without repairing prior results."""
import hashlib
import json
from pathlib import Path

from traffic_eval.gold_v2.core import load_cases
from tools.eval.benchmark_reranker_ab import legal_unit_id
from tools.eval.next_identity_retrieval import validate_sources

ROOT = Path('reports/final-acceptance-next-v1')


def main():
    output = ROOT/'retrieval-integrated-result.json'
    if output.exists() or (ROOT/'RESULT.md').exists():
        raise ValueError('immutable_integrated_result_exists')
    status = json.loads((ROOT/'EDITION_STATUS.json').read_text(encoding='utf-8'))
    corpus_path = ROOT/'corpus/tt65-split-v1/corpus_v1_chunks.candidate.jsonl'
    validation_path = ROOT/'gold/validation.yaml'
    for path, key in ((corpus_path,'candidate_corpus_sha256'),
                      (validation_path,'candidate_validation_sha256')):
        if hashlib.sha256(path.read_bytes()).hexdigest() != status[key]:
            raise ValueError('candidate_status_pin_failed')
    if status['candidate_approval_status'] != 'pending' or status['deploy_allowed'] is not False:
        raise ValueError('wrong_candidate_approval_status')
    cases = load_cases([ROOT/'gold/dev.yaml',validation_path])
    corpus = {r['chunk_id']:r for r in map(json.loads,corpus_path.read_text(encoding='utf-8').splitlines())}
    by_case = {c['id']:c for c in cases}
    available = {legal_unit_id(cid) for cid in corpus}
    rows = {}
    lines = ['# Identity-corrected retrieval experiment — NOT release acceptance','',
      'Original corpus, Gold and historical scores remain unchanged. This new edition is pending',
      'fresh human approval; inherited YAML approval fields are historical only. Zero provider',
      'calls and no serving changes. Previously inspected development regression, not holdout.', '',
      '| Route, reranker ON | Recall20 | All-hit10 | MRR10 | nDCG10 | P95 ms |',
      '| --- | ---: | ---: | ---: | ---: | ---: |']
    for name, old_dir in (('scenario','fresh-retrieval-v1'),('bm25safe','fresh-retrieval-bm25safe-v1')):
        folder = ROOT/'retrieval'/f'{name}-v1'
        result = json.loads((folder/'result.json').read_text(encoding='utf-8'))
        packs = json.loads((folder/'generation-source-packs.json').read_text(encoding='utf-8'))
        verified = validate_sources(result,packs,cases,corpus)
        old = json.loads((Path('reports/final-acceptance/E2')/old_dir/'result.json').read_text(encoding='utf-8'))
        label = json.loads((ROOT/f'label-effect-{name}-v1.json').read_text(encoding='utf-8'))
        summary = result['summary']['onnx_candidate']
        label_summary = label['arms']['onnx_candidate']['summary']
        failures = []
        for row in result['rows']['onnx_candidate']:
            if row['metrics']['stable_all_hit_at_10'] == 1:
                continue
            expected = {legal_unit_id(cid) for cid in row['expected']}
            pool = {legal_unit_id(cid) for cid in row['pre_rerank_top50']}
            top10 = {legal_unit_id(cid) for cid in row['post_rerank'][:10]}
            failures.append({'id':row['id'],'question':by_case[row['id']]['question'],
              'missing_corpus_units':sorted(expected-available),
              'missing_pool50_units':sorted(expected-pool),'missing_top10_units':sorted(expected-top10),
              'classification':'candidate_generation' if expected-pool else 'ranking_or_top10_budget'})
        previous = old['summary']['onnx_candidate']['stable_recall_at_20']
        gates = {'recall20_at_least_99pct':summary['stable_recall_at_20']>=.99,
                 'all_hit10_at_least_90pct':summary['stable_all_hit_at_10']>=.90,
                 'no_fallback':summary['reranker_fallbacks']==0,
                 'mrr_no_drop_vs_corrected_label_baseline':summary['stable_mrr_at_10']>=label_summary['stable_mrr_at_10'],
                 'ndcg_no_drop_vs_corrected_label_baseline':summary['stable_ndcg_at_10']>=label_summary['stable_ndcg_at_10']}
        rows[name] = {'validation':verified,'summary':summary,'gates':gates,'failures':failures,
          'recall20_attribution':{'historical_original_labels':previous,
             'same_frozen_ranks_corrected_labels':label_summary['stable_recall_at_20'],
             'new_candidate_corpus_corrected_labels':summary['stable_recall_at_20'],
             'label_only_delta':label_summary['stable_recall_at_20']-previous,
             'corpus_reretrieval_delta_vs_label_only':summary['stable_recall_at_20']-label_summary['stable_recall_at_20'],
             'not_full_production_causal_improvement':True}}
        lines.append(f"| {name} | {summary['stable_recall_at_20']:.2%} | {summary['stable_all_hit_at_10']:.2%} | {summary['stable_mrr_at_10']:.4f} | {summary['stable_ndcg_at_10']:.4f} | {summary['latency_ms_p95']:.0f} |")
    data = {'version':'identity-retrieval-integrated-v1','provider_calls':0,'serving_mutations':0,
            'promoted':False,'fresh_human_approval':False,'not_full_flow_benchmark':True,'routes':rows}
    data['all_retrieval_gates_pass'] = all(all(r['gates'].values()) for r in rows.values())
    lines += ['', '## Interpretation','',
      'Raw exact-ID metrics are preserved in both result.json files. Stable locator scores do not',
      'justify global ID aliases or current-law validity claims. Dataset label effects are separately',
      'reported in retrieval-integrated-result.json; do not count them as model improvements.',
      'Each source pack has90unique IDs and every admitted record/body SHA matches candidate corpus.',
      'Both arms have87answerable cases; three refusal questions remain source-pack probes only.', '',
      'No automatic promotion. Inspect remaining candidate-generation versus ranking failures in',
      'the integrated JSON. Next direction: source-aware multi-intent allocation, then full-flow',
      'intake/support/completeness tests under a separate bounded provider protocol.', '',
      'Native PDF/mobile, dialogues, expiry/reconnect/load and validity timeline are not measured.']
    with output.open('x',encoding='utf-8') as stream:
        json.dump(data,stream,ensure_ascii=False,indent=2)
    (ROOT/'RESULT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'all_retrieval_gates_pass':data['all_retrieval_gates_pass'],
                      'promoted':False,'routes':{k:v['summary'] for k,v in rows.items()}}))


if __name__ == '__main__':
    main()
