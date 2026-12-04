"""Three contract controls before full coverage extraction; no semantic PASS."""
import json
from pathlib import Path
from tools.data.question_pool_campaign import digest, sha
from tools.data.question_pool_semantic_review import BoundedClient, write
from tools.data.question_pool_proposition_pilot_v2 import safe_sender
from tools.data.question_pool_coverage_execution_v2 import POLICY, projection, project_prompt, validation, derive_body_quotes, provider_lock


def run():
    budget = Path('reports/question-pool-semantic-review-v1').resolve()
    source = budget / 'coverage-full92-v6'
    out = budget / 'coverage-contract-controls-sonnet-v1'
    if out.exists():
        raise FileExistsError(out)
    packets = json.loads((source / 'packets.json').read_text(encoding='utf-8'))
    selected = [next(p for p in packets if p['canonical_family'] == f) for f in ('LAW-DUONGBO-2024::dieu_39', 'LAW-DUONGBO-2024::dieu_40', 'TT-17-2026-BXD::dieu_8')]
    out.mkdir()
    write(out / 'packets.json', selected)
    client = BoundedClient(out / 'raw', 'ag/claude-sonnet-4-6', budget_root=budget, policy=POLICY, send=safe_sender(out / 'raw', 'ag/claude-sonnet-4-6'))
    results = []
    for p in selected:
        prompt = project_prompt(p)
        with provider_lock(budget):
            raw, name = client.request(prompt)
        errors = validation(projection(p), raw)
        results.append({
            'id': p['id'],
            'packet_sha256': digest(p),
            'projection': projection(p),
            'raw': str(out / 'raw' / (name + '.json')),
            'raw_sha256': sha(out / 'raw' / (name + '.json')),
            'validation_errors': errors,
            'derived_response': derive_body_quotes(projection(p), raw.get('response')),
            'root_independent_review_pending': True
        })
        write(out / 'results.json', results)
    summary = {
        'controls': len(results),
        'valid_schema': sum(not r['validation_errors'] for r in results),
        'units': sum(len((r['derived_response'] or {}).get('units', [])) for r in results),
        'root_independent_review_pending': True,
        'full_run_unlocked': False
    }
    write(out / 'summary.json', summary)
    write(out / 'manifest.json', {
        'inputs': {str(source / 'packets.json'): sha(source / 'packets.json')},
        'outputs': {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file()}
    })
    print(json.dumps(summary))


if __name__ == '__main__':
    run()
