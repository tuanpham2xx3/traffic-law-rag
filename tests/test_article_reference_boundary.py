"""Regression: cross references must not become article boundaries."""
import pytest
from traffic_corpus.chunking.splitter import RE_ARTICLE
from traffic_corpus.chunking.parser import body_blocks_with_pages


@pytest.mark.parametrize('line', [
    'Điều 42, Điều 43 và Điều 44 của Nghị định này;',
    'Dieu 42, Dieu 43 va Dieu 44 cua Nghi dinh nay;',
])
def test_bare_comma_reference_is_not_heading(line):
    assert RE_ARTICLE.match(line) is None


@pytest.mark.parametrize('line', [
    '## Điều 45. Nguyên tắc xác định thẩm quyền',
    'Điều 45. Nguyên tắc xác định thẩm quyền',
    'Dieu 45. Nguyen tac xac dinh tham quyen',
    '## Điều 45, Nguyên tắc xác định thẩm quyền',
])
def test_explicit_or_period_heading_preserved(line):
    assert RE_ARTICLE.match(line).group(2) == '45'


def test_page_reference_remains_in_clause_body():
    blocks = body_blocks_with_pages('2. Thẩm quyền của chức danh quy định tại\n<!-- tc_page: 93 method: tesseract -->\nĐiều 42, Điều 43 và Điều 44 của Nghị định này.\n3. Xác định khung tiền phạt.')
    # Page break may split blocks, but reference must never start an article.
    assert all(not RE_ARTICLE.match(b.text.splitlines()[0]) for b in blocks)


def test_full_chunker_preserves_article_and_page(tmp_path):
    from traffic_corpus.chunking.splitter import chunk_markdown_file
    p = tmp_path / 'reference.md'
    p.write_text('---\ndoc_id: TEST\n---\n## Điều 45. Thẩm quyền\n'
                 '2. Chức danh quy định tại\n<!-- tc_page: 93 method: tesseract -->\n'
                 'Điều 42, Điều 43 và Điều 44 của Nghị định này.\n'
                 '3. Xác định mức phạt.\n## Điều 46. Lập biên bản\n1. Nội dung.', encoding='utf-8')
    chunks, _, count = chunk_markdown_file(p)
    assert count == 2
    refs = [c for c in chunks if 'Điều 42,' in c.text]
    assert refs and all(c.article_path.article == 'Điều 45' for c in refs)
    assert all(c.page_end == 93 for c in refs)


def test_amendment_quoted_reference_is_not_article_boundary():
    assert RE_ARTICLE.match('“Điều 42, Điều 43 của Nghị định này được sửa đổi.”') is None


def test_bare_chapter_boundary_does_not_inherit_previous_chapter(tmp_path):
    from traffic_corpus.chunking.splitter import chunk_markdown_file
    p = tmp_path / 'chapters.md'
    p.write_text('---\ndoc_id: TEST\n---\n# Chương II\n## Điều 40. Cũ\n'
                 '1. Quy định cũ.\nChương III\nTHẨM QUYỀN\n'
                 '## Điều 45. Thẩm quyền\n2. Nội dung mới.', encoding='utf-8')
    chunks, _, _ = chunk_markdown_file(p)
    assert all(c.article_path.chapter == 'Chương III' for c in chunks if c.article_path.article == 'Điều 45')


def test_new_chapter_resets_section(tmp_path):
    from traffic_corpus.chunking.splitter import chunk_markdown_file
    p = tmp_path / 'sections.md'
    p.write_text('---\ndoc_id: TEST\n---\n# Chương II\n### Mục 2\n'
                 '## Điều 40. Cũ\n1. Cũ.\nChương III\n'
                 '## Điều 45. Mới\n1. Mới.', encoding='utf-8')
    chunks, _, _ = chunk_markdown_file(p)
    assert all(c.article_path.section is None for c in chunks if c.article_path.article == 'Điều 45')


def test_marked_chapter_reference_remains_body(tmp_path):
    from traffic_corpus.chunking.splitter import chunk_markdown_file
    p = tmp_path / 'chapter_reference.md'
    p.write_text('---\ndoc_id: TEST\n---\n# Chương III\n## Điều 50. Thẩm quyền\n'
                 '1. Chức danh thuộc\n# Chương III của Nghị định này và có thẩm quyền\n'
                 '## Điều 51. Quy định\n1. Nội dung.', encoding='utf-8')
    chunks, _, _ = chunk_markdown_file(p)
    assert any('Chương III của Nghị định này' in c.text for c in chunks)
    assert all(c.article_path.chapter == 'Chương III' for c in chunks)


def test_common_word_phan_is_not_structural_heading():
    from traffic_corpus.chunking.splitter import RE_CHAPTER
    assert RE_CHAPTER.match('# phần của hệ thống quản lý giao thông thông minh') is None
    assert RE_CHAPTER.match('phần đất của đường bộ') is None
    assert RE_CHAPTER.match('# Chương III THẨM QUYỀN') is not None


def test_common_chapter_title_not_mistaken_for_reference():
    from traffic_corpus.chunking.splitter import RE_CHAPTER_REFERENCE
    assert RE_CHAPTER_REFERENCE.match('# Chương I QUY ĐỊNH CHUNG') is None
