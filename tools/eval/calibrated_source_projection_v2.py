"""Project pinned corpus rows into the protocol's exact native source schema.

Raw corpus bytes remain the authority and are never rewritten. content_hash
belongs to the release's other representation; only sha256 authenticates text.
"""
from copy import deepcopy
import hashlib

from tools.eval.calibrated_evidence_protocol import validate_case

NATIVE_FIELDS = ('chunk_id', 'doc_id', 'official_symbol', 'text', 'heading_chain',
                 'article_path', 'source_pages', 'source_pdf', 'sha256')


def project_native_source(source):
    """Return a validated copy, without inferring missing source locators."""
    if not isinstance(source, dict):
        raise ValueError('source_projection_schema')
    required = NATIVE_FIELDS[:6]
    if any(key not in source for key in required):
        raise ValueError('source_projection_schema')
    native = {key: deepcopy(source[key]) for key in required}
    if not isinstance(native['text'], str):
        raise ValueError('source_projection_text')
    digest = hashlib.sha256(native['text'].encode('utf-8')).hexdigest()
    if 'sha256' in source and source['sha256'] != digest:
        raise ValueError('source_projection_hash')
    if 'source_pages' in source:
        pages = deepcopy(source['source_pages'])
        if not isinstance(pages, list) or not pages:
            raise ValueError('source_projection_pages')
        if 'source_pdf' not in source:
            raise ValueError('source_projection_locator')
        pdf = source['source_pdf']
    else:
        start, end = source.get('page_start'), source.get('page_end')
        if type(start) is not int or type(end) is not int or not 1 <= start <= end or end-start >= 1000:
            raise ValueError('source_projection_pages')
        pages = list(range(start, end+1))
        pdf = source.get('source_pdf')
    native.update(source_pages=pages, source_pdf=deepcopy(pdf), sha256=digest)
    # Reuse the actual protocol schema, rather than a looser parallel validator.
    validate_case(dict(id='source-projection', split='calibration', family='projection',
        template_group='projection', raw_question='Validate native source.', context=[],
        draft='Validation only.', actual_citations=[native['chunk_id']], original_sources=[native]))
    return native
