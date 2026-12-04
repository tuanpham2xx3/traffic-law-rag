"""Offline reference-route retrieval audit, without generation or provider calls."""
import argparse
import json
from pathlib import Path
import yaml
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig
from traffic_rag.runtime.legal_candidate_selector import select_claim_aware_evidence
from traffic_rag.query_understanding.legal_evidence_profiles import legal_unit_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chunks', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--case-ids', required=True)
    args = parser.parse_args()
    selected = set(args.case_ids.split(','))
    cases = []
    for split in ('dev', 'validation'):
        data = yaml.safe_load(Path('evals/gold', split + '.yaml').read_text(encoding='utf-8'))
        cases.extend(c for c in (data if isinstance(data, list) else data['cases']) if c['id'] in selected)
    assert {c['id'] for c in cases} == selected, 'Unknown case ID'
    retriever = RuntimeRetriever(RuntimeRetrieverConfig(variant='bm25_safe_router', chunks_path=args.chunks))
    reports = []
    for case in cases:
        retrieval = retriever.retrieve(case['question'])
        pool = [retriever.chunks_by_id[x] for x in retrieval['candidate_pool_ids']]
        selection = select_claim_aware_evidence(case['question'], retrieval, pool, candidate_pool_chunks=pool)
        expected = {legal_unit_id(x) for x in case['relevant_chunk_ids']}
        pool_units = {legal_unit_id(x) for x in retrieval['candidate_pool_ids']}
        selected_units = {legal_unit_id(x) for x in selection.admitted_chunk_ids}
        report = {'case_id': case['id'], 'expected': len(expected), 'pool_hits': len(expected & pool_units),
                  'selection_hits': len(expected & selected_units), 'filters': retrieval['filters'],
                  'selection': selection.as_dict()}
        reports.append(report)
        print(case['id'], 'pool', report['pool_hits'], 'selected', report['selection_hits'], '/', len(expected))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(''.join(json.dumps(r, ensure_ascii=False)+'\n' for r in reports), encoding='utf-8')


if __name__ == '__main__':
    main()
