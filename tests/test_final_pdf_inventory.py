import pytest

from tools.eval.final_pdf_inventory import select_document_samples


def test_document_sampling_preserves_separate_docs_and_highest_page():
    rows = [{'doc_id': 'A', 'chunk_id': 'a1', 'page_start': 1, 'page_end': 2},
            {'doc_id': 'A', 'chunk_id': 'a2', 'page_start': 9, 'page_end': 10},
            {'doc_id': 'B', 'chunk_id': 'b', 'page_start': 3, 'page_end': 3}]
    selected = select_document_samples(rows)
    assert [r['citationIds'] for r in selected] == [['a2'], ['b']]


def test_invalid_page_not_silently_excluded():
    with pytest.raises(ValueError, match='invalid_corpus_page'):
        select_document_samples([{'doc_id': 'A', 'chunk_id': 'a', 'page_start': None}])
