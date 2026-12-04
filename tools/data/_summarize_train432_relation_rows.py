import json
from collections import Counter, defaultdict
from pathlib import Path

docs = {'ND-151-2024','ND-158-2024','ND-166-2024','ND-168-2024','TT-12-2025-BCA','TT-73-2024-BCA'}
root = Path('.')
files = [root/'data/laws/unified37/v1/relationships/legal-effects.jsonl',
         root/'data/laws/unified37/v1/relationships/declared-document-relations.jsonl']
for path in files:
    edges = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
    print(path.name, 'total', len(edges))
    for doc in sorted(docs):
        target = [e for e in edges if e.get('target_doc') == doc]
        miss = [e for e in target if not e.get('target_provision') and not e.get('target_provisions')]
        print(doc, 'target', len(target), 'missing_locator', len(miss))
        for e in miss:
            print(' ', e.get('record_id') or e.get('edge_id'), e.get('source_doc'), e.get('operation'), e.get('scope_kind'), e.get('status'), e.get('review_state'))
            print('   evidence=', json.dumps(e.get('evidence'), ensure_ascii=False))
            print('   metadata=', json.dumps(e.get('source_document_metadata'), ensure_ascii=False))
