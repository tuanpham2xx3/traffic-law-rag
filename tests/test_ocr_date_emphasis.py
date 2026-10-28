from traffic_corpus.ingestion.clean import clean_text


def test_reused_ocr_date_does_not_accumulate_markdown_stars():
    once = clean_text('Hà Nội, ngày 30 tháng 12 năm 2024')
    assert clean_text(once) == once
    assert '****' not in clean_text(once)


def test_existing_doubled_date_emphasis_is_normalized():
    assert clean_text('****ngày 30 tháng 12 năm 2024****') == '**ngày 30 tháng 12 năm 2024**'
