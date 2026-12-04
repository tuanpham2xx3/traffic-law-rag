from tools.eval.semantic_shadow_prepare import bounded_sources


def chunk(index, **extra):
    return {'chunk_id': f'ND-1::dieu_{index}', 'doc_id': 'ND-1',
            'content_hash': 'hash', 'text': 'Nội dung nguồn để đánh giá.', **extra}


def test_source_admission_and_same_budget():
    chunks = [chunk(i) for i in range(60)]
    by_id = {c['chunk_id']: c for c in chunks}
    assert len(bounded_sources(list(by_id), by_id)) == 20
    assert len(bounded_sources(list(by_id), by_id, 50)) == 50
    for invalid in (chunk(1, doc_id='external'), chunk(1, content_hash=''), chunk(1, text='x' * 20001)):
        assert bounded_sources([invalid['chunk_id']], {invalid['chunk_id']: invalid}) == []


def test_character_budget_does_not_truncate_quotes():
    chunks = [chunk(i, text='x' * 19000) for i in range(10)]
    by_id = {c['chunk_id']: c for c in chunks}
    selected = bounded_sources(list(by_id), by_id)
    assert len(selected) == 3
    assert all(len(c['text']) == 19000 for c in selected)


def test_unknown_source_not_admitted():
    assert bounded_sources(['unknown'], {}) == []
