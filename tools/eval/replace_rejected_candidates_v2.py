"""Replace rejected draft rows with substantive chunks from the same documents."""
import hashlib, json, os, importlib.util
from pathlib import Path
_spec = importlib.util.spec_from_file_location('candidate_generator', Path(__file__).with_name('generate_gold_candidates_v2.py'))
_mod = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_mod)
call = _mod.call

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / 'reports/calibrated-evidence-policy-v2/campaign-intake/candidate-cases.jsonl'
CORPUS = ROOT / 'data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl'
TARGETS = {'v2-draft-016', 'v2-draft-017', 'v2-draft-021'}

def main():
    rows = [json.loads(x) for x in CASES.read_text(encoding='utf8').splitlines() if x.strip()]
    corpus = [json.loads(x) for x in CORPUS.read_text(encoding='utf8').splitlines() if x.strip()]
    by_doc = {}
    for row in corpus:
        by_doc.setdefault(row.get('doc_id'), []).append(row)
    for row in rows:
        if row.get('case_id') not in TARGETS:
            continue
        choices = [c for c in by_doc.get(row['source_doc_id'], []) if len(c.get('text', '')) >= 300 and c['chunk_id'] != row['source_chunk_id']]
        if not choices:
            raise SystemExit(f'no_substantive_replacement:{row["case_id"]}')
        source = choices[0]
        case = call(source)
        case.update(case_id=row['case_id'], source_chunk_id=source['chunk_id'], source_doc_id=source['doc_id'], source_hash=hashlib.sha256(source['text'].encode()).hexdigest(), status='draft_ai_generated')
        row.clear(); row.update(case)
        print({'replaced': row['case_id'], 'chunk_id': source['chunk_id']})
    CASES.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows), encoding='utf8')

if __name__ == '__main__': main()
