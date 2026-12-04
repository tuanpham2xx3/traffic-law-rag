from tools.eval.answer_evidence_score_audit import without_citation_notation


def test_strip_only_actual_exact_bracketed_citation():
    assert without_citation_notation('Phạt 4 triệu [D::dieu_1::0004].',['D::dieu_1::0004'])=='Phạt 4 triệu .'


def test_keep_substantive_numbers_and_unknown_citation():
    text='Năm2025,30 ngày,4 triệu,[1],[D::dieu_1::0004].'
    assert without_citation_notation(text,['D::dieu_2::0005'])==text


def test_escape_literal_regex_metacharacters():
    assert without_citation_notation('[D.1] [Dx1]',['D.1'])==' [Dx1]'
