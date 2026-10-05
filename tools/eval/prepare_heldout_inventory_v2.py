"""Prepare a held-out source inventory without generating labels or opening the gate."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAL = ROOT / 'reports/calibrated-evidence-policy-v2/campaign-intake/calibration-cases-v2.jsonl'
CORPUS = ROOT / 'data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl'
OUT = ROOT / 'reports/calibrated-evidence-policy-v2/campaign-intake/heldout-source-inventory-v2.jsonl'

def main():
    calibration = [json.loads(x) for x in CAL.read_text(encoding='utf8').splitlines() if x.strip()]
    used = {c['source_chunk_id'] for c in calibration}
    corpus = [json.loads(x) for x in CORPUS.read_text(encoding='utf8').splitlines() if x.strip()]
    by_doc = {}
    for row in corpus:
        if row['chunk_id'] not in used and len(row.get('text', '')) >= 300:
            by_doc.setdefault(row.get('doc_id'), []).append(row)
    selected = []
    docs = sorted(by_doc)
    for round_no in range(100):
        for doc in docs:
            rows = by_doc[doc]
            if round_no < len(rows):
                selected.append(rows[round_no])
            if len(selected) == 48:
                break
        if len(selected) == 48:
            break
    if len(selected) != 48:
        raise SystemExit(f'heldout_inventory_count:{len(selected)}')
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(''.join(json.dumps({'heldout_id': f'heldout-source-{i+1:03d}', 'chunk_id': r['chunk_id'], 'doc_id': r['doc_id'], 'source_hash': r.get('content_hash'), 'source_text_sha256': __import__("hashlib").sha256(r['text'].encode()).hexdigest(), 'status': 'source_only_not_labeled'}, ensure_ascii=False) + '\n' for i, r in enumerate(selected)), encoding='utf8')
    print({'count': len(selected), 'docs': len({r['doc_id'] for r in selected}), 'overlap': len({r['chunk_id'] for r in selected} & used), 'status': 'source_only_not_labeled'})

if __name__ == '__main__': main()
