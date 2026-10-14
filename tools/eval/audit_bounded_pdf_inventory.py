"""Read-only local PDF/source mapping audit; emits generated evidence."""
import ast
import hashlib
import json
from pathlib import Path
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]

def main():
    corpus_path = ROOT / 'reports/production-candidate-20261010/P4/source-corpus.jsonl'
    records = [json.loads(x) for x in corpus_path.read_text(encoding='utf8').splitlines() if x.strip()]
    tree = ast.parse((ROOT / 'traffic_rag/runtime/citations.py').read_text(encoding='utf8'))
    mapping = next(ast.literal_eval(n.value) for n in ast.walk(tree) if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == '_PDF_KEYS' for t in n.targets))
    rows, errors = [], []
    for doc in sorted({r['doc_id'] for r in records}):
        subset = [r for r in records if r['doc_id'] == doc]
        key = mapping.get(doc)
        path = ROOT / 'data/laws/raw' / key if key else None
        if path and not path.exists():
            alternative = ROOT.parent / 'GP-corpus-clean-v2/data/laws/raw' / key
            if alternative.exists():
                path = alternative
        if not path or not path.exists():
            errors.append({'doc_id': doc, 'reason': 'missing_local_pdf', 'mapped_key': key})
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        pages = len(PdfReader(path).pages)
        maxpage = max((r.get('page_end') or r.get('page_start') or 0) for r in subset)
        rows.append({'doc_id': doc, 'mapped_key': key, 'path': str(path), 'sha256': digest, 'bytes': path.stat().st_size, 'page_count': pages, 'corpus_max_page': maxpage, 'page_bounds_valid': maxpage <= pages, 'chunk_count': len(subset)})
        if maxpage > pages:
            errors.append({'doc_id': doc, 'reason': 'corpus_page_out_of_bounds', 'max_page': maxpage, 'pdf_pages': pages})
    unique = {}
    for row in rows:
        unique.setdefault(row['sha256'], {'sha256': row['sha256'], 'path': row['path'], 'page_count': row['page_count'], 'doc_ids': []})['doc_ids'].append(row['doc_id'])
    result = {'schema': 'bounded_demo_pdf_inventory_v1', 'corpus_path': str(corpus_path), 'corpus_sha256': hashlib.sha256(corpus_path.read_bytes()).hexdigest(), 'corpus_doc_ids': len({r['doc_id'] for r in records}), 'mapped_doc_ids': len(rows), 'unique_physical_pdf_hashes': len(unique), 'claimed_pdf_count': 19, 'count_matches_claim': len(unique) == 19, 'documents': rows, 'physical_pdfs': list(unique.values()), 'errors': errors, 'gate': 'PASS_EXACT_19_PDF_INVENTORY' if not errors and len(unique) == 19 else 'NOT_MET_EXACT_19_PDF_INVENTORY', 'scope': 'local mapping/hash/page integrity only; not remote R2 parity or legal content review'}
    out = ROOT / 'reports/current-law-v1/bounded-demo-pdf-inventory.json'
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps({k: result[k] for k in ('corpus_doc_ids', 'mapped_doc_ids', 'unique_physical_pdf_hashes', 'count_matches_claim', 'errors', 'gate')}))

if __name__ == '__main__':
    main()
