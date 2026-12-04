import json, glob
from pathlib import Path

root = Path('data/laws/workspace_v2/review/fee_9router_review')
rows = {}
for f in glob.glob(str(root / 'cache' / '*.json')):
    x = json.loads(Path(f).read_text(encoding='utf-8'))
    rows[(x.get('doc_id'), int(x.get('page', 0)))] = x

payload = []
for x in rows.values():
    payload.append({'source_md': str(Path('data/laws/workspace_v2/review/fee_9router_input/normative') / (x['doc_id'] + '.md')), 'doc_id': x.get('doc_id'), 'page': x.get('page'), 'extract_method': x.get('extract_method'), 'deterministic_findings': [], 'review': x, 'error': None})
(root / 'page_reviews.jsonl').write_text('\n'.join(json.dumps(x, ensure_ascii=False) for x in payload) + '\n', encoding='utf-8')
queue = []
for x in rows.values():
    for i, issue in enumerate(x.get('issues') or []):
        queue.append({'source_md': str(Path('data/laws/workspace_v2/review/fee_9router_input/normative') / (x['doc_id'] + '.md')), 'doc_id': x.get('doc_id'), 'page': x.get('page'), 'issue_index': i, **issue})
(root / 'review_queue.jsonl').write_text('\n'.join(json.dumps(x, ensure_ascii=False) for x in queue) + '\n', encoding='utf-8')
manifest = {'schema_version':'ocr-9router-final-review-v1','source_files':6,'pages':len(rows),'review_queue':sum(len(x.get('issues') or []) for x in rows.values()),'auto_applied_corrections':0,'production_data_modified':False,'verdicts':{}}
for x in rows.values():
    v = x.get('verdict','unknown'); manifest['verdicts'][v] = manifest['verdicts'].get(v,0)+1
(root / 'review_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps({'pages':len(rows),'issues':manifest['review_queue']}, ensure_ascii=False))
