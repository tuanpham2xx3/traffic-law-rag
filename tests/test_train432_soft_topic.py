from tools.data.build_train432_soft_topic_pools import ambiguous_sanction


def test_plate_word_does_not_hard_lock_a_sanction_question():
    assert ambiguous_sanction('Người lái xe biển số nước ngoài không có giấy phép chịu khung phạt nào?')


def test_explicit_document_and_nonsanction_queries_keep_their_scope():
    assert not ambiguous_sanction('Theo Thông tư 79/2024/TT-BCA, biển số xe bị phạt thế nào?')
    assert not ambiguous_sanction('Đăng ký biển số xe cần giấy tờ gì?')
