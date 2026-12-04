"""Compare immutable live evidence with Gold legal units, for diagnosis only."""
import argparse
import json
from pathlib import Path
import yaml
from traffic_rag.query_understanding.legal_evidence_profiles import legal_unit_id

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--results', type=Path, required=True)
parser.add_argument('--chunks', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
gold = {}
for split in ('dev', 'validation'):
    data = yaml.safe_load(Path('evals/gold', split + '.yaml').read_text(encoding='utf-8'))
    for case in data if isinstance(data, list) else data.get('cases', []):
        gold[case['id']] = case
chunks = [json.loads(line) for line in args.chunks.read_text(encoding='utf-8').splitlines() if line.strip()]
by_unit = {legal_unit_id(c['chunk_id']): c for c in chunks}
reports = []
for line in args.results.read_text(encoding='utf-8').splitlines():
    row = json.loads(line)
    case = gold[row['caseId']]
    diag = row.get('runtimeDiagnostics') or {}
    gate = diag.get('evidenceGate') or {}
    selection = gate.get('legal_candidate_selector') or {}
    selected = selection.get('admitted_chunk_ids') or row.get('retrievedChunkIds') or []
    pool = selection.get('candidate_pool_ids') or selected
    expected = case.get('relevant_chunk_ids', [])
    reports.append({
        'case_id': case['id'], 'question': case['question'], 'status': row['status'],
        'expected_units': [legal_unit_id(x) for x in expected],
        'expected_in_pool': [x for x in expected if legal_unit_id(x) in {legal_unit_id(y) for y in pool}],
        'expected_selected': [x for x in expected if legal_unit_id(x) in {legal_unit_id(y) for y in selected}],
        'selected_ids': selected, 'pool_size': len(pool),
        'expected_source': [{ 'id': x, 'text': (by_unit.get(legal_unit_id(x)) or {}).get('text', '') } for x in expected],
        'selected_source': [{ 'id': x, 'text': (by_unit.get(legal_unit_id(x)) or {}).get('text', '') } for x in selected],
        'claim_plan': (gate.get('legal_candidate_claim_plan') or {}),
    })
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in reports), encoding='utf-8')
for row in reports:
    print(row['case_id'], 'pool',len(row['expected_in_pool']), '/',len(row['expected_units']), 'selected',len(row['expected_selected']))
