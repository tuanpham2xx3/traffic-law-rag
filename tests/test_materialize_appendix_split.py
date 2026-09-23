from scripts.materialize_appendix_split import normalize_normative_structure, set_normative_approval, split_document


def test_split_document_keeps_form_pages_out_of_normative() -> None:
    text = "---\ndoc_id: D\n---\n\n<!-- tc_page: 1 method: ocr -->\nLaw\n\n<!-- tc_page: 2 method: ocr -->\nForm\n"
    normative, forms, pages = split_document(text, {2})
    assert pages == [1, 2]
    assert "Law" in normative and "Form" not in normative
    assert "Form" in forms and "Law" not in forms
    assert "doc_id: D" in normative and "doc_id: D" in forms


def test_bold_article_heading_is_normalized_for_legal_parser() -> None:
    assert normalize_normative_structure("**Điều 27. Điều khoản chuyển tiếp**\n") == "## Điều 27. Điều khoản chuyển tiếp\n"


def test_normative_approval_is_explicit_frontmatter_field() -> None:
    assert "allowed_for_normative_index: true" in set_normative_approval("---\ndoc_id: D\n---\nBody\n", True)
