import hashlib
import json

import pytest

from tools.data.audit_ocr_draft_residuals import audit_drafts,scan_text


def test_unicode_garbage_and_page_span():
    text='<!-- tc_page: 3 method: ocr -->\n\ue001\ufffd\x01 \u00c3\u00a9\n123\n!!!!!!!!\n'
    flags=scan_text(text,'draft.md')
    reasons={r['reason'] for r in flags}
    assert {'unicode_private_use','unicode_replacement_character','unicode_control_or_format','possible_mojibake','standalone_number_possible_page_furniture','repeated_character_possible_garbage'}<=reasons
    assert all(r['page']==3 and 0<=r['start']<r['end']<=len(text) for r in flags)


def test_tables_and_placeholders_page_scope():
    text='<!-- tc_page: 1 method: ocr -->\n[Cần điền thông tin]\n[Cần điền thông tin]\n| a | b |\n| --- | --- |\n| c |\n<!-- tc_page: 2 method: ocr -->\n[Cần điền thông tin]\n'
    flags=scan_text(text,'draft.md')
    assert len([f for f in flags if f['reason']=='repeated_placeholder_page_review_required'])==1
    assert len([f for f in flags if f['reason']=='table_inconsistent_cell_count'])==1


def test_clean_law_is_never_certified_and_inputs_immutable(tmp_path):
    root=tmp_path/'draft';root.mkdir()
    md=root/'review-draft.md';md.write_text('<!-- tc_page: 1 method: ocr -->\nĐiều 1. Nội dung.\n',encoding='utf-8')
    before=hashlib.sha256(md.read_bytes()).hexdigest()
    out=tmp_path/'report'
    result=audit_drafts(root,out)
    assert result['findings']==0 and result['clean_certified'] is False
    assert result['train_admitted']==0 and result['manual_review_required'] is True
    assert hashlib.sha256(md.read_bytes()).hexdigest()==before
    assert result['inputs'][str(md.resolve())]==before
    with pytest.raises(ValueError):audit_drafts(root,out)
    with pytest.raises(ValueError):audit_drafts(root,root/'report')


def test_ledger_flags_keep_identity_without_full_context(tmp_path):
    root=tmp_path/'draft';root.mkdir()
    row=dict(doc_id='D',page=8,unresolved=1,raw_text='SECRET CONTEXT',issues=[dict(start=2,end=5,numeric_change=True,status='unresolved')])
    (root/'page-ledger.jsonl').write_text(json.dumps(row)+'\n',encoding='utf-8')
    out=tmp_path/'report';audit_drafts(root,out)
    text=(out/'findings.jsonl').read_text(encoding='utf-8')
    flags=[json.loads(line) for line in text.splitlines()]
    assert len(flags)==3 and all(f['page']==8 and f['doc_id']=='D' for f in flags)
    assert 'SECRET CONTEXT' not in text


def test_natural_vietnamese_uppercase_not_mojibake():
    text='CỘNG HÒA XÃ HỘI\nĐẤU GIÁ\nBẢO HIỂM\nÂM THANH'
    assert not [f for f in scan_text(text,'draft.md') if f['reason']=='possible_mojibake']
    broken='Tr\u00c6\u00b0\u00e1\u00bb\u009dng \u00c3\u00a0'
    assert [f for f in scan_text(broken,'draft.md') if f['reason']=='possible_mojibake']
