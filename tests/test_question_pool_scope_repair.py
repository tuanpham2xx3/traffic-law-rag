import pytest
from tools.data.question_pool_scope_repair import verified_parent_assembly


def test_parent_assembly_verifies_actual_article_not_old_heading_metadata():
    md='## Điều 22. Trách nhiệm của Cục Đăng kiểm Việt Nam\n1. first\n2. duty text\n## Điều 23. Other\n3. wrong'
    result=verified_parent_assembly(md,'Điều 22','2. duty text')
    assert result['passage']=='## Điều 22. Trách nhiệm của Cục Đăng kiểm Việt Nam\n\n2. duty text'
    assert result['source_spans'][0]['text']=='## Điều 22. Trách nhiệm của Cục Đăng kiểm Việt Nam'
    assert all(md[s['start']:s['end']]==s['text'] for s in result['source_spans'])


def test_body_cannot_be_borrowed_from_other_article():
    md='## Điều 22. Cục Đăng kiểm\n2. duty\n## Điều 24. Sở Giao thông vận tải\n3. different duty'
    with pytest.raises(ValueError,match='body_span_not_in_canonical_article'):
        verified_parent_assembly(md,'Điều 22','3. different duty')


def test_noncontiguous_clause_and_point_spans_are_individually_verified():
    md='## Điều 24. Sở Giao thông vận tải\n3. Intro:\na) separate item;\nb) required item.'
    result=verified_parent_assembly(md,'Điều 24','3. Intro:\n\nb) required item.')
    assert len(result['source_spans'])==3
    assert 'separate item' not in result['passage']
