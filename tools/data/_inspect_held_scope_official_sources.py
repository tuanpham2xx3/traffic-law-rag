import json
from pathlib import Path

base = Path('data/laws/unified37/v1')
targets = {'ND-151-2024','ND-158-2024','ND-166-2024','ND-168-2024','TT-12-2025-BCA','TT-73-2024-BCA'}
docs = [json.loads(x) for x in (base/'documents.jsonl').read_text(encoding='utf-8').splitlines() if x.strip()]
sources = [json.loads(x) for x in (base/'sources.jsonl').read_text(encoding='utf-8').splitlines() if x.strip()]
result = []
for doc in docs:
    if doc.get('instrument_id') in targets:
        result.append({'instrument_id': doc.get('instrument_id'), 'metadata': doc})
for source in sources:
    if source.get('instrument_id') in targets or source.get('canonical_instrument_id') in targets:
        result.append({'source_record': source})
Path('reports/train432-pretrain-v3/_candidate_official_sources.json').write_text(
    json.dumps(result, ensure_ascii=True, indent=2), encoding='utf-8')
print('records=' + str(len(result)))
