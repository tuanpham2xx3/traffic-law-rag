from scripts.ablate_corpus_v2_structural_neighbors import expand


def test_neighbor_expansion_is_same_document_and_article_and_budgeted():
    by_id = {
        "a": {"doc_id": "doc1", "article_path": {"article": "2"}},
        "b": {"doc_id": "doc1", "article_path": {"article": "2"}},
        "c": {"doc_id": "doc1", "article_path": {"article": "2"}},
        "wrong_doc": {"doc_id": "doc2", "article_path": {"article": "2"}},
    }
    articles = {("doc1", "2"): ["a", "b", "c"], ("doc2", "2"): ["wrong_doc"]}
    assert expand("Điều 2 quy định gì?", ["b"], by_id, articles) == ["b", "a", "c"]
    assert expand("quy định gì?", ["b"], by_id, articles) == ["b"]
