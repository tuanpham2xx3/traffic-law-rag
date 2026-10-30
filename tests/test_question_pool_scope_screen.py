from tools.data.question_pool_scope_screen import screen

def test_missing_specific_authority_cannot_be_inferred_from_query():
    p={'id':'x','query':'Sở Giao thông vận tải căn cứ vào đâu?','facts':[{'fact':'Kiểm tra theo nghị định','quote':'kiểm tra theo nghị định'}],'positive_visible':'3. Thực hiện kiểm tra theo nghị định.'}
    assert 'named_authority_not_visible' in screen(p)['flags']

def test_visible_authority_does_not_get_flagged():
    p={'id':'x','query':'Sở Giao thông vận tải làm gì?','facts':[{'fact':'Kiểm tra','quote':'kiểm tra'}],'positive_visible':'Sở Giao thông vận tải thực hiện kiểm tra.'}
    assert 'named_authority_not_visible' not in screen(p)['flags']

def test_generic_fact_is_review_job_not_automatic_rejection():
    p={'id':'x','query':'Hàng cần xếp thế nào?','facts':[{'fact':'Quy cách và yêu cầu bảo đảm an toàn khi vận chuyển hàng hóa','quote':'xếp gọn gàng'}],'positive_visible':'Hàng phải xếp gọn gàng.'}
    r=screen(p)
    assert 'topic_description_fact' in r['flags']
    assert r['semantic_verdict'] is None
