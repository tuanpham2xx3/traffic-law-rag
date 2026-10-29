from tools.data.audit_amendment_overlaps import classify_group, replacement_payload


def edge(operation,scope,quote,**extra):
    return {'edge_id':operation+scope,'operation':operation,'scope_kind':scope,
        'operative_quote':quote,'target_provisions':['khoản 2 Điều 7'],**extra}


def test_distinct_phrase_replacements_can_coexist():
    a=edge('replaces','phrase','Thay thế cụm từ “A” bằng cụm từ “B”')
    b=edge('replaces','phrase','Thay thế cụm từ “C” bằng cụm từ “D”')
    assert classify_group([a,b])[1] is True


def test_interacting_phrase_replacements_remain_blocked():
    a=edge('replaces','phrase','Thay thế cụm từ “A” bằng cụm từ “B”')
    b=edge('replaces','phrase','Thay thế cụm từ “B” bằng cụm từ “C”')
    assert classify_group([a,b])[1] is False


def test_complete_new_body_already_renamed_is_compatible():
    a=edge('amends','provision','Sửa đổi như sau: “2. Cơ quan B thực hiện thủ tục.”')
    b=edge('replaces','phrase','Thay thế cụm từ “Cơ quan A” bằng cụm từ “Cơ quan B”')
    assert classify_group([a,b])[1] is True


def test_appendix_heading_does_not_prove_payload_composition():
    a=edge('replaces','appendix','Thay thế Phụ lục I.')
    b=edge('replaces','phrase','Thay thế cụm từ “A” bằng cụm từ “B”')
    assert classify_group([a,b])[1] is False


def test_same_quote_alone_never_clears_overlap():
    a=edge('amends','provision','Nội dung không có payload')
    b=edge('adds','provision','Nội dung không có payload')
    assert classify_group([a,b])[1] is False


def test_shared_source_quote_is_scoped_to_target_sibling():
    shared='Sửa điểm b và d: "b) Từ ngày 15 tháng 9 năm 2026, gửi trực tuyến;";\n"d) Dừng kinh doanh trong 10 ngày.".'
    item=edge('amends','provision',shared)
    item['target_provisions']=['điểm d khoản 7 Điều 21']
    assert 'Từ ngày' not in replacement_payload(item)
