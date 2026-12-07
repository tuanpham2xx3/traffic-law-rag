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


def test_query_reference_date_and_year_echo_are_exempted_only_as_temporal_labels():
    chunk = {
        'chunk_id': 'TT-47-2024-BGTVT::dieu_35::khoan_1::diem_d::0268',
        'official_symbol': '47/2024/TT-BGTVT',
        'text': 'Thông tư 47/2024/TT-BGTVT có hiệu lực từ ngày 01 tháng 01 năm 2025 và thay thế Thông tư số 30/2024/TT-BGTVT.',
    }
    query = 'Ngày 20/12/2024, Thông tư 47/2024 đã thay thế Thông tư 30/2024 chưa?'
    ok_report = verify_legal_candidate_answer(
        query=query,
        answer='Tính đến ngày 20/12/2024, Thông tư 47/2024/TT-BGTVT chưa thay thế Thông tư 30/2024/TT-BGTVT; việc thay thế xảy ra từ ngày 01/01/2025.',
        citations=[chunk['chunk_id']],
        admitted_chunks=[chunk],
    )
    assert ok_report['verdict'] == 'passed'

    bad_report = verify_legal_candidate_answer(
        query=query,
        answer='Ngày 20/12/2024, mức phạt là 20 triệu đồng.',
        citations=[chunk['chunk_id']],
        admitted_chunks=[chunk],
    )
    assert 'legal_candidate_number_unsupported' in {i['code'] for i in bad_report['issues']}

    year_chunk = {
        'chunk_id': 'LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_a::0624',
        'text': 'Giấy phép lái xe hạng A1 được tiếp tục điều khiển xe mô tô hai bánh có dung tích xi-lanh từ 50 cm3 đến dưới 175 cm3.',
    }
    year_report = verify_legal_candidate_answer(
        query='Bằng lái xe hạng A1 cấp từ năm 2020 chưa đổi thì sang năm 2025 chạy được xe bao nhiêu phân khối?',
        answer='GPLX hạng A1 cấp từ năm 2020 khi sang năm 2025 vẫn được tiếp tục điều khiển xe từ 50 cm3 đến dưới 175 cm3.',
        citations=[year_chunk['chunk_id']],
        admitted_chunks=[year_chunk],
    )
    assert year_report['verdict'] == 'passed'
