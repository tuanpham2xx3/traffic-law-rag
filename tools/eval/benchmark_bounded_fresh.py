"""Fresh query-only bounded retrieval diagnostic, using established metrics."""
import json
import statistics
import argparse
from pathlib import Path
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig
from tools.eval.benchmark_reranker_ab import score_ranking

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model',type=Path)
    args = parser.parse_args()
    base = Path('reports/current-law-v1/gold60-bounded-demo')
    cases = json.loads((base/'cases.json').read_text(encoding='utf-8'))
    retriever = RuntimeRetriever(RuntimeRetrieverConfig(
        chunks_path=Path('reports/production-candidate-20261010/P4/source-corpus.jsonl'),
        top_k=20, candidate_k=50, reranker_enabled=bool(args.model),
        reranker_model_path=args.model, reranker_max_latency_ms=120000))
    rows = []
    for case in cases:
        result = retriever.retrieve(case['question'])
        expected = case.get('relevant_chunk_ids') or case.get('expected_citation_ids') or case.get('expected_citations')
        rows.append({'id':case['id'], 'expected':expected,
            'reranker':result.get('reranker'),
            'ranked':result['retrieved_chunk_ids'], 'latency_ms':result['latency_ms'],
            'metrics':score_ranking(expected, result['retrieved_chunk_ids'])})
    names = rows[0]['metrics'].keys()
    report = {'cases':len(rows), 'fresh_run':True, 'reranker_enabled':False,
        'provider_calls':0, 'release_gate':'DIAGNOSTIC_ONLY',
        'metrics':{k:statistics.fmean(r['metrics'][k] for r in rows) for k in names},
        'rows':rows}
    report['reranker_enabled'] = bool(args.model)
    report['model'] = str(args.model) if args.model else None
    name = 'fresh-reranked.json' if args.model else 'fresh-retrieval.json'
    (base/name).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))

if __name__ == '__main__':
    main()
