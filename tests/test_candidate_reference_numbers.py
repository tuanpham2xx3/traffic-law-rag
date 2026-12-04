from traffic_rag.runtime.legal_candidate_gate import verify_legal_candidate_answer


def _report(answer):
    chunk = {'chunk_id': 'TT-79-2024-BCA::dieu_6::khoan_3::0045',
             'official_symbol': '79/2024/TT-BCA',
             'text': 'Chủ xe phải đưa xe đến cơ quan đăng ký xe để kiểm tra thực tế.'}
    return verify_legal_candidate_answer(answer=answer, citations=[chunk['chunk_id']], admitted_chunks=[chunk])


def test_labelled_verified_document_number_is_not_an_invented_threshold():
    report = _report('Theo Thông tư 79/2024/TT-BCA, chủ xe phải đưa xe đến cơ quan đăng ký xe để kiểm tra thực tế.')
    assert 'legal_candidate_number_unsupported' not in {i['code'] for i in report['issues']}


def test_same_digits_in_an_invented_penalty_still_fail():
    report = _report('Theo Thông tư 79/2024/TT-BCA, chủ xe phải đưa xe đến cơ quan đăng ký xe để kiểm tra thực tế. Phạt 79 triệu đồng.')
    assert 'legal_candidate_number_unsupported' in {i['code'] for i in report['issues']}


def test_unknown_document_reference_is_not_exempted():
    report = _report('Theo Thông tư 99/2026/TT-BCA, chủ xe phải đưa xe đến cơ quan đăng ký xe để kiểm tra thực tế.')
    assert 'legal_candidate_number_unsupported' in {i['code'] for i in report['issues']}


def test_verified_article_reference_is_not_a_threshold():
    report = _report('Theo Điều 6 khoản 3 Thông tư 79/2024/TT-BCA, chủ xe phải đưa xe đến cơ quan đăng ký xe để kiểm tra thực tế.')
    assert 'legal_candidate_number_unsupported' not in {i['code'] for i in report['issues']}


def test_article_number_cannot_be_reused_as_an_invented_fine():
    report = _report('Theo Điều 6 khoản 3 Thông tư 79/2024/TT-BCA, chủ xe phải đưa xe đến cơ quan đăng ký xe để kiểm tra thực tế. Phạt 6 triệu đồng.')
    assert 'legal_candidate_number_unsupported' in {i['code'] for i in report['issues']}


def test_zero_padded_template_number_matches_its_integer_rendering():
    chunk = {'chunk_id': 'TT-47-2024-BGTVT::dieu_27::khoan_3::0045',
             'text': 'Chứng nhận kiểm định khí thải theo mẫu số 04.'}
    report = verify_legal_candidate_answer(answer='Chứng nhận kiểm định khí thải theo mẫu số 4.', citations=[chunk['chunk_id']], admitted_chunks=[chunk])
    assert report['verdict'] == 'passed'
