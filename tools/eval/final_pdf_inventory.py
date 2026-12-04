"""Baseline PDF document coverage, distinct from all-citation/visual correctness."""
import argparse
import hashlib
import json
from pathlib import Path

from tools.eval.audit_live_citations_pdf import audit, write_report


def select_document_samples(rows):
    selected = {}
    for row in rows:
        doc = row['doc_id']
        page = row.get('page_end') or row.get('page_start')
        if type(page) is not int or page < 1:
            raise ValueError('invalid_corpus_page')
        previous = selected.get(doc)
        if previous is None or page > (previous.get('page_end') or previous['page_start']):
            selected[doc] = row
    return [{'doc_id': doc, 'citationIds': [row['chunk_id']],
             'corpus_page_start': row['page_start'], 'corpus_page_end': row['page_end']}
            for doc, row in sorted(selected.items())]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--corpus', type=Path, required=True)
    p.add_argument('--dir', type=Path, required=True)
    p.add_argument('--api-origin', default='https://apipl.tuanpq.com')
    a = p.parse_args()
    if a.dir.exists():
        raise ValueError('immutable_run_exists')
    rows = [json.loads(line) for line in a.corpus.read_text(encoding='utf-8').splitlines() if line.strip()]
    samples = select_document_samples(rows)
    a.dir.mkdir(parents=True)
    path = a.dir / 'document-samples.jsonl'
    path.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in samples), encoding='utf-8')
    manifest = {'corpus_sha256': hashlib.sha256(a.corpus.read_bytes()).hexdigest(),
                'corpus_chunks': len(rows), 'documents': len(samples),
                'sampling': 'max-page-per-document; not exhaustive citation semantics or PDF text comparison',
                'sample_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (a.dir / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    result = audit(path, a.api_origin)
    result['scope'] = 'baseline document URL/page-bound probes; not final candidate acceptance'
    write_report(result, a.dir)
    print(json.dumps({k: result[k] for k in ('decision','unique_citation_count','unique_pdf_count','failure_count','failures_by_type')}))


if __name__ == '__main__':
    main()
