from traffic_corpus.ingestion.line_ocr_review import make_packet,prompt_for_packet,validate_line_review
from tools.ops.run_ocr_draft_cleanup import DEFAULT_PROMPT_VERSION


def test_new_cleanup_prompt_changes_packet_identity_preserving_old_contracts():
    packets=[make_packet('D',1,'text\n',b'image','a'*64,prompt_version='ocr-line-review-vi-v'+str(v)) for v in (1,2,3)]
    assert len({p['packet_id'] for p in packets})==3
    assert make_packet('D',1,'text\n',b'image','a'*64)==packets[1]
    assert DEFAULT_PROMPT_VERSION=='ocr-line-review-vi-v3'
    for packet in packets:
        value=dict(packet_id=packet['packet_id'],doc_id='D',page=1,verdict='clean',issues=[])
        assert validate_line_review(value,packet)['manual_review_required']


def test_v3_adds_table_list_and_form_rules_without_changing_v2_prompt():
    old=make_packet('D',1,'text\n',b'image','a'*64,prompt_version='ocr-line-review-vi-v2')
    new=make_packet('D',1,'text\n',b'image','a'*64,prompt_version='ocr-line-review-vi-v3')
    old_prompt,new_prompt=map(prompt_for_packet,(old,new))
    assert 'mọi hàng Markdown phải có cùng số ô' in new_prompt
    assert 'Không dùng tab để mô phỏng cột' in new_prompt
    assert 'mỗi nhóm thành mục riêng' in new_prompt
    assert 'trang tiếp diễn của cùng mẫu không lặp placeholder' in new_prompt
    assert 'Không thêm từ nối' in new_prompt
    assert 'mọi hàng Markdown phải có cùng số ô' not in old_prompt
