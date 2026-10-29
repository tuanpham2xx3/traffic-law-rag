from tools.data import amendment_review_columns as view


def test_source_document_matches_part_files_without_matching_other_symbols():
    assert view.same_source_document('ND-236-2026-PART1', 'ND-236-2026')
    assert view.same_source_document('ND-236-2026', 'ND-236-2026')
    assert not view.same_source_document('ND-236-20260-PART1', 'ND-236-2026')


def test_directive_is_not_relabelled_as_tvpl_when_snapshot_missing(monkeypatch):
    monkeypatch.setattr(view, 'saved_tvpl', lambda doc: None)
    text, note = view.tvpl_panel({'document': 'missing', 'provision': 'Mẫu số01',
                                'source_text': 'Thay thế mẫu số01', 'kind': 'appendix_payload'})
    assert text == '' and 'Chưa lưu' in note


def test_form_number_respects_appendix_context(monkeypatch):
    text = 'Phụ lục I\nMẫu số02\nwrong form\nPhụ lục II\nMẫu số02\ncorrect form\n'
    monkeypatch.setattr(view, 'saved_tvpl', lambda doc: text)
    excerpt, note = view.tvpl_panel({'document': 'doc', 'provision': 'Mẫu số02 Phụ lục II'})
    assert excerpt.startswith('Mẫu số02\ncorrect form')
    assert 'ứng viên' in note


def test_pdf_is_lazy_and_source_text_is_escaped():
    packet = {'kind': 'target_edition_difference', 'source_text': '<script>bad</script>',
              'comparison_text': 'OCR', 'document': 'doc'}
    rendered = view.render_columns(packet, [{'url': '/source.pdf#page=3', 'label': 'PDF'}])
    assert 'src="about:blank"' in rendered
    assert 'data-src="/source.pdf#page=3"' in rendered
    assert '<script>bad</script>' not in rendered
    assert '1. OCR' in rendered and '2. TVPL' in rendered and '3. Văn bản gốc' in rendered
