"""Additional fail-closed identity/quote/URL guards; v1 audit remains immutable."""
from urllib.parse import urlsplit

from traffic_rag.runtime.validity_provenance_links import document_kind, resolve_date_provenance


def resolve_date_provenance_v2(seed, corpus):
    doc = seed.get('doc_id')
    kind = document_kind(seed.get('official_symbol'))
    prefix = {'luật': 'LAW-', 'nghị định': 'ND-', 'thông tư': 'TT-'}.get(kind)
    if not isinstance(doc, str) or prefix is None or not doc.startswith(prefix):
        raise ValueError('document_type_namespace_unproven')
    title = seed.get('title', '')
    if not isinstance(title, str) or (kind == 'luật' and title.strip().casefold().startswith('nghị quyết')):
        raise ValueError('title_document_type_conflict')
    refs = seed.get('validity', {}).get('official_source_refs', []) if isinstance(seed.get('validity'), dict) else []
    for ref in refs:
        if not isinstance(ref, str): raise ValueError('official_url_unattested')
        url = urlsplit(ref)
        host = url.hostname or ''
        if (url.scheme != 'https' or url.username is not None or url.password is not None
                or not (host == 'chinhphu.vn' or host.endswith('.chinhphu.vn')
                        or host == 'vbpl.vn' or host.endswith('.vbpl.vn') or host.endswith('.gov.vn'))):
            raise ValueError('official_url_unattested')
    source_ids = seed.get('validity', {}).get('source_chunk_ids', []) if isinstance(seed.get('validity'), dict) else []
    if isinstance(source_ids, list):
        for cid in source_ids:
            if isinstance(cid, str) and cid in corpus:
                body = corpus[cid].get('text', '')
                if isinstance(body, str) and any(c in body for c in ("'", '‘', '’')):
                    raise ValueError('single_quoted_source_unattested')
                title = corpus[cid].get('title', '')
                if not isinstance(title, str) or (kind == 'luật' and title.strip().casefold().startswith('nghị quyết')):
                    raise ValueError('title_document_type_conflict')
    return resolve_date_provenance(seed, corpus)
