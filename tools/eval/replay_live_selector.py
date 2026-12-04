"""Replay recorded candidate pools; Gold is used only for offline scoring."""
import argparse
import json
from pathlib import Path
import yaml
from traffic_rag.runtime.legal_candidate_selector import select_claim_aware_evidence
from traffic_rag.query_understanding.legal_evidence_profiles import legal_unit_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, required=True)
    parser.add_argument('--chunks', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    chunks = {c['chunk_id']: c for c in map(json.loads, args.chunks.read_text(encoding='utf-8').splitlines())}
    gold = {}
    for split in ('dev', 'validation'):
        data = yaml.safe_load(Path('evals/gold', split + '.yaml').read_text(encoding='utf-8'))
        gold.update({c['id']: c for c in (data if isinstance(data, list) else data['cases'])})
    reports = []
    for row in map(json.loads, args.results.read_text(encoding='utf-8').splitlines()):
        diag = row.get('runtimeDiagnostics') or {}
        old = (diag.get('evidenceGate') or {}).get('legal_candidate_selector') or {}
        ids = old.get('candidate_pool_ids') or []
        if not ids:
            continue
        pool = [chunks[x] for x in ids if x in chunks]
        query = gold[row['caseId']]['question']
        retrieval = diag.get('retrievalDiagnostics') or {}
        if 'candidate_pool' not in retrieval:
            retrieval = {**retrieval, 'candidate_pool': [{'chunk_id': x, 'rank': i, 'score': len(ids)-i} for i, x in enumerate(ids, 1)]}
        new = select_claim_aware_evidence(query, retrieval, pool, candidate_pool_chunks=pool)
        expected = {legal_unit_id(x) for x in gold[row['caseId']].get('relevant_chunk_ids', [])}
        def hits(selected):
            return len(expected & {legal_unit_id(x) for x in selected})
        reports.append({'case_id': row['caseId'], 'expected_count': len(expected),
                        'old_hits': hits(old.get('admitted_chunk_ids', [])),
                        'new_hits': hits(new.admitted_chunk_ids), 'selection': new.as_dict()})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(''.join(json.dumps(r, ensure_ascii=False)+'\n' for r in reports), encoding='utf-8')
    for r in reports:
        print(r['case_id'], f"{r['old_hits']} -> {r['new_hits']} / {r['expected_count']}")
    print('Replay only: not a generation or live quality benchmark.')


if __name__ == '__main__':
    main()
