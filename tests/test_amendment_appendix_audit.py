import hashlib
from pathlib import Path

import pytest

from tools.data.audit_amendment_appendices import replacement_payload, verify_evidence


def edge(doc,target,operation='replaces'):
    return {'source_doc':doc,'target_provisions':[target],'operation':operation}


def test_tt17_addition_and_replacement_use_distinct_new_appendix_ids():
    assert replacement_payload(edge('TT-17-2026-BXD','Phụ lục XXVIII','adds'))=='Phụ lục I'
    assert replacement_payload(edge('TT-17-2026-BXD','Phụ lục I'))=='Phụ lục III'
    assert replacement_payload(edge('TT-17-2026-BXD','Mẫu số 2 Phụ lục XXII'))=='Phụ lục VIII'


def test_forms_keep_number_and_change_only_the_source_stated_appendix():
    assert replacement_payload(edge('ND-218-2026','Mẫu số 10 Phụ lục XI'))=='Mẫu số 10 Phụ lục VI'
    assert replacement_payload(edge('TT-13-2025-BCA','Mẫu01'))=='Mẫu số 01/73'


def test_repeal_does_not_invent_a_replacement_payload():
    assert replacement_payload(edge('ND-218-2026','Mẫu số 9 Phụ lục IX','repeals')) is None


def test_unreviewed_mapping_fails_closed():
    with pytest.raises(KeyError):
        replacement_payload(edge('TT-17-2026-BXD','Phụ lục XXX'))


def test_source_quote_must_be_contained_and_hash_bound(tmp_path:Path):
    source=tmp_path/'source.txt';source.write_text('Thay thế Phụ lục I bằng Phụ lục III.',encoding='utf-8')
    data=source.read_bytes();sha=hashlib.sha256(data).hexdigest()
    value={'edge_id':'e','operative_quote':'invented','operative_quote_sha256':hashlib.sha256(b'invented').hexdigest(),
        'evidence':{'mode':'text_snapshot','snapshot_path':str(source),'snapshot_sha256':sha,
            'text_path':str(source),'text_sha256':sha}}
    with pytest.raises(ValueError,match='quote_source_mismatch'):
        verify_evidence(value)
