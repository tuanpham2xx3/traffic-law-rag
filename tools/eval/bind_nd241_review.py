"""Bind source-relative ND241 observations only after hash-bound second review."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def bind_part(path, verdict, root=ROOT):
    if hashlib.sha256(path.read_bytes()).hexdigest() != verdict['reviewed_artifact_sha256']:
        raise ValueError('Independent artifact hash differs')
    review = json.loads(path.read_text(encoding='utf-8'))
    records = review.get('records', review.get('articles', []))
    decisions = {row['source_article']: row['verdict'] for row in verdict.get('records', [])}
    if any(not decisions.get(row['source_article'], '').startswith('ACCEPT') for row in records):
        raise ValueError('Missing or rejected independent review')
    source = (root / review['source_pdf']).resolve()
    if not source.is_relative_to(root.resolve()) or hashlib.sha256(source.read_bytes()).hexdigest() != review['source_sha256']:
        raise ValueError('Source hash/path mismatch')
    events = []
    for record in records:
        pages = record.get('physical_pages', record.get('source_pages'))
        quote = record.get('source_quote', record.get('full_operative_quote'))
        if not pages or not isinstance(quote, str) or not quote.strip():
            raise ValueError('Missing pages or quote')
        events.append(dict(event_id=f"nd241-full-article-{record['source_article']}", kind='amend',
            source_doc='ND-241-2026', target_doc='ND-165-2024',
            source_provision=f"Article{record['source_article']}",
            target_provision='Structured targets; see target_scope', target_scope=record['targets'],
            source_quote=quote, source_page=pages[0], source_pages=pages,
            source_url=review.get('source_url', 'https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/7/241-ndcp.signed.pdf'),
            source_snapshot_sha256=review['source_sha256'], effective_from='2026-07-01',
            coverage_cutoff='2026-10-13', coverage_complete=False,
            review_status='reviewed_source_relative', independent_review_sha256=verdict['reviewed_artifact_sha256'],
            note='Compound source article observation, not an executable per-target event. Appendix payload and incoming history remain unclosed.'))
    return events
