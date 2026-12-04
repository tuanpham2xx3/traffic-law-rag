"""Strict general-date source provenance, never temporal legal applicability.

Reject mixed/scoped/quoted date references instead of inferring their scope.
Caller must attest the corpus edition; original source records remain untouched.
"""
from datetime import date
import hashlib
import re

from traffic_rag.runtime.full_channel_union import source_record_hash, _reject_labels

GENERAL = re.compile(
    r'(?:^|\n)\s*(?:\d+\.\s*)?(?P<kind>Luật|Nghị\s+định|Thông\s+tư)\s+này\s+'
    r'có\s+hiệu\s+lực(?:\s+thi\s+hành)?\s+(?:kể\s+)?từ\s+ngày\s+'
    r'(?P<day>\d{1,2})\s+tháng\s+(?P<month>\d{1,2})\s+năm\s+(?P<year>\d{4})', re.I)
EFFECT_PHRASE = re.compile(r'có\s+hiệu\s+lực(?:\s+thi\s+hành)?\s+(?:kể\s+)?từ\s+ngày', re.I)
HEADING = re.compile(r'hiệu\s+lực|điều\s+khoản\s+thi\s+hành', re.I)
EXCEPTION = re.compile(r'\btrừ\b|ngoại\s+lệ|chuyển\s+tiếp', re.I)


def family(doc):
    return re.sub(r'-P[12]$', '', doc) if isinstance(doc, str) and doc else None


def document_kind(symbol):
    if not isinstance(symbol, str):
        return None
    if re.fullmatch(r'\d+/\d{4}/QH\d+', symbol, re.I):
        return 'luật'
    if re.fullmatch(r'\d+/\d{4}/NĐ-CP', symbol, re.I):
        return 'nghị định'
    if re.fullmatch(r'\d+/\d{4}/TT-[A-Z]+', symbol, re.I):
        return 'thông tư'
    return None


def general_date_witness(source):
    body = source.get('text')
    if not isinstance(body, str) or any(c in body for c in ('"', '“', '”', '«', '»')):
        raise ValueError('quoted_or_missing_source_body')
    headings = source.get('heading_chain')
    if not isinstance(headings, list) or not all(isinstance(h, str) for h in headings) or not any(HEADING.search(h) for h in headings):
        raise ValueError('own_effectiveness_heading_unproven')
    matches = list(GENERAL.finditer(body))
    if len(matches) != 1 or len(EFFECT_PHRASE.findall(body)) != 1:
        raise ValueError('general_date_statement_missing_scoped_or_ambiguous')
    m = matches[0]
    kind = ' '.join(m['kind'].lower().split())
    if kind != document_kind(source.get('official_symbol')):
        raise ValueError('document_kind_mismatch_or_unknown')
    try:
        iso = date(int(m['year']), int(m['month']), int(m['day'])).isoformat()
    except ValueError as exc:
        raise ValueError('invalid_source_date') from exc
    return {'date': iso, 'quote': m.group(), 'start': m.start(), 'end': m.end(),
            'exception_text_flagged': bool(EXCEPTION.search(body)),
            'source_body_sha256': hashlib.sha256(body.encode('utf-8')).hexdigest()}


def resolve_date_provenance(seed, corpus):
    """All declared date references must agree; no selective rescue of bad links.

    Returns source witnesses, NOT a ranking or authority/applicability decision.
    Same-document parts require identical official symbols. No query/Gold input.
    """
    cid = seed.get('chunk_id')
    _reject_labels(seed)
    if cid not in corpus or source_record_hash(seed) != source_record_hash(corpus[cid]):
        raise ValueError('seed_not_exact_corpus_record')
    v = seed.get('validity')
    if not isinstance(v, dict) or v.get('effective_date_verified') is not True:
        raise ValueError('unverified_metadata')
    raw = v.get('effective_date')
    if not isinstance(raw, str):
        raise ValueError('invalid_metadata_date')
    try:
        if date.fromisoformat(raw).isoformat() != raw:
            raise ValueError('noncanonical_metadata_date')
    except ValueError as exc:
        raise ValueError('invalid_metadata_date') from exc
    if seed.get('effective_date', raw) != raw or seed.get('effective_date_verified', True) is not True:
        raise ValueError('top_level_date_conflict')
    refs = v.get('source_chunk_ids')
    if (not isinstance(refs, list) or not 1 <= len(refs) <= 4
            or any(not isinstance(x, str) or not x for x in refs) or len(set(refs)) != len(refs)):
        raise ValueError('invalid_source_references')
    official = v.get('official_source_refs')
    if not isinstance(official, list) or not official or any(not isinstance(x, str) or not x.startswith('https://') for x in official):
        raise ValueError('official_reference_missing')
    links = []
    for target in refs:
        if target not in corpus:
            raise ValueError('dangling_source_reference')
        source = corpus[target]
        _reject_labels(source)
        if (not family(seed.get('doc_id')) or family(seed.get('doc_id')) != family(source.get('doc_id'))
                or not seed.get('official_symbol') or seed['official_symbol'] != source.get('official_symbol')):
            raise ValueError('foreign_document_source')
        witness = general_date_witness(source)
        if witness['date'] != raw:
            raise ValueError('source_metadata_date_disagreement')
        links.append({'seed_id': cid, 'source_id': target, **witness,
                      'source_record_sha256': source_record_hash(source),
                      'role': 'general_effective_date_provenance_only',
                      'applicability_verified': False, 'semantic_necessity_verified': False})
    return links
