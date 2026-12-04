import json
from pathlib import Path

p = Path('data/laws/unified37/v1/relationships/legal-effects.jsonl')
ids = {
    'bca_47f58d579fe6ba08205694fe',
    'bca_f212329310af2ac1473345b1',
    'ndrel_b3f784a0b34f3391e183eb92',
    'bca_eebecf3a9fe4cd28f517888b',
}
keys = ['edge_id', 'source_doc', 'source_provision', 'target_doc', 'target_provisions',
        'source_group', 'operative_quote', 'integration_parent', 'target_verification']
result = []
for line in p.read_text(encoding='utf-8').splitlines():
    edge = json.loads(line)
    if edge.get('edge_id') in ids:
        result.append({key: edge.get(key) for key in keys})
Path('reports/train432-pretrain-v3/_relation_examples.json').write_text(
    json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
