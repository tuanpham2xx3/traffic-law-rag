from tools.eval.map_current_law_provisions import match_target


def test_exact_point_mapping_never_falls_back_to_neighbor_or_form():
    chunks = [dict(chunk_id='exact', doc_id='X', article_path={'article':'Điều 20','clause':'6','point':'đ'}),
              dict(chunk_id='neighbor', doc_id='X', article_path={'article':'Điều 20','clause':'6','point':'d'}),
              dict(chunk_id='form', doc_id='X', article_path={'article':'Điều 20','clause':'6','point':'đ','appendix':'I'})]
    assert match_target(chunks, 'X', 'Article20(6)(đ)') == ['exact']
    assert match_target(chunks, 'X', 'Article20(6)(l)') == []


def test_unsupported_target_is_not_guessed():
    assert match_target([], 'X', 'all except provision85') is None
