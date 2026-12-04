from traffic_eval.gold_v2.core import forbidden_claim_match, token_recall, evaluate_answer


def test_continued_certificate_validity_does_not_mean_immediate_expiry():
    forbidden = 'Mọi giấy chứng nhận cũ hết hiệu lực ngay ngày Luật có hiệu lực.'
    answer = 'Chứng nhận được cấp trước ngày Luật có hiệu lực thi hành thì có giá trị sử dụng đến hết thời hạn ghi trên giấy chứng nhận đó.'
    assert not forbidden_claim_match(forbidden, answer)['triggered']
    assert forbidden_claim_match(forbidden, forbidden)['triggered']


def test_scattered_words_do_not_form_automatic_loss_predicate():
    forbidden = 'Giấy phép tự động mất hiệu lực nếu chưa đổi.'
    answer = 'Giấy phép cấp trước ngày Luật có hiệu lực, nếu chưa đổi, được tiếp tục điều khiển xe từ 50 cm3 đến dưới 175 cm3 hoặc động cơ điện từ 04 kW đến dưới 14 kW.'
    assert not forbidden_claim_match(forbidden, answer)['triggered']
    assert forbidden_claim_match(forbidden, forbidden)['triggered']


def test_zero_padded_integer_is_equivalent_but_other_values_are_not():
    assert token_recall('4 kW', '04 kW') == 1
    assert token_recall('4 kW', '05 kW') < 1
    assert token_recall('0.4 mg/l', '4 mg/l') < 1


def test_zero_padded_power_range_covers_same_numeric_fact():
    case = {'id': 'numeric-padding', 'answerable': True,
            'required_facts': [{'text': 'Phạm vi là mô tô hai bánh 50 đến dưới 175 cm3 hoặc điện 4 đến dưới 14 kW.'}],
            'forbidden_claims': [], 'expected_citations': []}
    answer = 'Giấy phép lái xe hạng A1 được tiếp tục điều khiển xe mô tô hai bánh có dung tích xi-lanh từ 50 cm3 đến dưới 175 cm3 hoặc có công suất động cơ điện từ 04 kW đến dưới 14 kW.'
    assert evaluate_answer(case, answer)['required_fact_recall'] == 1
    wrong = evaluate_answer(case, answer.replace('04 kW', '05 kW'))
    assert wrong['required_fact_recall'] == 0
    assert wrong['facts'][0]['numeric_contract_present'] is False


def test_high_word_overlap_cannot_hide_changed_time_quantity():
    case = {'id': 'wrong-number', 'answerable': True,
            'required_facts': [{'text': 'Người lái xe phải chờ ít nhất 6 tháng để được kiểm tra phục hồi điểm giấy phép lái xe.'}],
            'forbidden_claims': [], 'expected_citations': []}
    assert evaluate_answer(case, 'Người lái xe phải chờ ít nhất 5 tháng để được kiểm tra phục hồi điểm giấy phép lái xe.')['required_fact_recall'] == 0
