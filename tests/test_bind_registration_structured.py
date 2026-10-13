import hashlib
import pytest
from tools.eval.bind_registration_structured import build_events


def test_form_instruction_cannot_be_normative_evidence(tmp_path):
    path = tmp_path / 'source.pdf'
    path.write_bytes(b'source')
    record = dict(candidate_id='f', source_doc='TT51', target_doc='TT79', target_ref={'kind':'form_template','form':'X'},
        source_quote='Bỏ cụm từ trong mẫu X', physical_pages=[2], source_pdf='source.pdf',
        source_sha256=hashlib.sha256(b'source').hexdigest(), source_url='https://datafiles.chinhphu.vn/source.pdf',
        source_provision='Article1(6)', effective_from='2025-07-01')
    event = build_events({'records':[record]}, tmp_path)[0]
    assert event['evidence_role'] == 'form_instruction'
    assert not event['payload_reviewed']
    assert not event['coverage_complete']
    path.write_bytes(b'changed')
    with pytest.raises(ValueError, match='hash'):
        build_events({'records':[record]}, tmp_path)
