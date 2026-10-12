import json
from pathlib import Path
import pytest
from tools.eval.prepare_temporal_gold import build_cases, bind_authored, summarize_reviews, write_once, DATE_RE, PRIORITY, review_report, partition, merge, render_review_html
import hashlib


def source(doc='TT-11-2024-BGTVT'):
    return {'doc_id': doc, 'chunk_id': doc+'::dieu_9', 'text': 'Điều 9. Hiệu lực thi hành\nThông tư này có hiệu lực thi hành kể từ ngày 01 tháng 01 năm 2025.', 'effective_date': '2025-01-01', 'source_quote': 'Thông tư này có hiệu lực thi hành kể từ ngày 01 tháng 01 năm 2025.', 'page_start': 8, 'page_end': 8}


def test_boundary_dates_are_start_only_and_unknown_remains_unknown():
    cases=build_cases([source(str(i)) for i in range(8)])
    assert len(cases)==30
    assert [x['expected_status'] for x in cases[:3]]==['not_yet_started','starts_by_date','starts_by_date']
    assert cases[0]['as_of']=='2024-12-31'
    assert sum(x['expected_status']=='unknown_applicability' for x in cases)==8
    assert all(not x['approved'] for x in cases)


def test_quote_must_match_and_status_cannot_be_upgraded():
    slot=build_cases([source(str(i)) for i in range(8)])[0]
    authored={'id':slot['id'],'question':'Đã bắt đầu hiệu lực chưa?', 'expected_answer':'Chưa bắt đầu.', 'expected_status':'active','required_facts':[{'text':'Chưa bắt đầu', 'source_quote':'fabricated'}]}
    bound=bind_authored(slot,authored)
    assert 'status_changed' in bound['issues']
    assert 'inexact_fact_source_quote' in bound['issues']
    assert bound['expected_status']=='not_yet_started'


def test_full_exact_quote_gets_offsets():
    slot=build_cases([source(str(i)) for i in range(8)])[0]
    authored={'id':slot['id'],'question':'Theo nguồn, trước ngày hiệu lực đã bắt đầu chưa?', 'expected_answer':'Chưa.', 'expected_status':slot['expected_status'], 'required_facts':[{'text':'Ngày bắt đầu là 01/01/2025','source_quote':slot['source']['source_quote']}]}
    bound=bind_authored(slot,authored)
    fact=bound['required_facts'][0]
    assert slot['source']['text'][fact['source_start']:fact['source_end']]==fact['source_quote']
    assert bound['issues']==[]


def test_pass_without_reason_or_mechanical_issue_cannot_approve():
    rows=[{'id':'a','issues':[]},{'id':'b','issues':['bad']},{'id':'c','issues':[]}]
    reviews=[{'id':'a','verdict':'pass','reasons':[],'missing_conditions':[]},{'id':'b','verdict':'pass','reasons':['checked'],'missing_conditions':[]},{'id':'c','verdict':'pass','reasons':['checked'],'missing_conditions':[]}]
    report=summarize_reviews(rows,reviews)
    assert report['accepted']==1
    assert report['gate']=='STOP_NOT_MET'
    assert report['human_certified'] is False


def test_outputs_are_immutable(tmp_path):
    path=tmp_path/'one.json'
    write_once(path,{'x':1})
    with pytest.raises(FileExistsError):write_once(path,{'x':2})
    assert json.loads(path.read_text())=={'x':1}


def test_real_nd166_clause_retains_both_general_and_exception_dates():
    text='1. Nghị định này có hiệu lực thi hành kể từ ngày 01 tháng 01 năm 2025, trừ điểm đ khoản 1 Điều 16 của Nghị định này có hiệu lực thi hành kể từ ngày 01 tháng 01 năm 2026.'
    matches=list(DATE_RE.finditer(text))
    assert [m[3] for m in matches]==['2025','2026']
    assert PRIORITY[2:5]==('TT-238-2016-TT-BTC','TT-55-2022-TT-BTC','TT-40-2025-BXD')


def test_review_result_with_changed_prompt_is_rejected(tmp_path):
    write_once(tmp_path/'provisional-temporal-gold.json',[{'id':'temporal_001','issues':[]}])
    write_once(tmp_path/'review-jobs.json',[{'id':'temporal_review_01','prompt':'actual prompt'}])
    write_once(tmp_path/'result.json',{'results':[{'id':'temporal_review_01','prompt_sha256':'tampered','ok':True,'response':{'reviews':[]}}]})
    with pytest.raises(ValueError,match='review_prompt_changed'):review_report(tmp_path,tmp_path/'result.json')


def test_partition_merge_preserves_failure_and_missing_job(tmp_path):
    jobs=[{'id':f'temporal_author_{i:02}','prompt':str(i)} for i in range(1,7)]
    write_once(tmp_path/'author-jobs.json',jobs)
    workers=partition(tmp_path,'author')
    assert [w['jobs'] for w in workers]==[2,2,2]
    for index,worker in enumerate(workers):
        subset=json.loads((Path(worker['directory'])/'author-jobs.json').read_text())
        results=[{'id':j['id'],'ok':index!=1,'error_class':None if index!=1 else 'TimeoutError','prompt_sha256':hashlib.sha256(j['prompt'].encode()).hexdigest()} for j in subset]
        if index==2:results=results[:1]
        write_once(Path(worker['directory'])/'author-local-38-high-results.json',{'model':'test','provider':'test','results':results})
    summary=merge(tmp_path,'author','author-local-38-high-results.json')
    assert summary=={'merged':6,'ok':3}
    result=json.loads((tmp_path/'author-local-38-high-results.json').read_text())
    assert sum(r.get('error_class')=='TimeoutError' for r in result['results'])==2
    assert sum(r.get('error_class')=='MissingResult' for r in result['results'])==1


def test_vbhn_unknown_source_is_not_assigned_own_start_date():
    vbhn={'doc_id':'08-VBHN-BTC-2023','chunk_id':'vbhn','text':'Văn bản này không thay thế 02 Thông tư trên.'}
    sources=[source(str(i)) for i in range(8)]
    cases=build_cases(sources,unknown_sources=[vbhn])
    assert all(r['expected_status']=='unknown_applicability' and r['source']['chunk_id']=='vbhn' for r in cases[22:])


def test_review_html_escapes_source_and_rejects_script_urls():
    row={'id':'evil','question':'<script>alert(1)</script>','expected_answer':'<img onerror=oops>','source':{'chunk_id':'s'},'required_facts':[{'text':'safe','source_quote':'<svg onload=oops>'}],'pdf_evidence':{'pdf_url':'javascript:alert(1)','page_start':7}}
    result=render_review_html([row],{'accepted':1,'decisions':[]},{'findings':['<script>bad</script>']})
    assert '<script>' not in result and '<img onerror' not in result and 'javascript:' not in result
    assert '&lt;script&gt;' in result
    row['pdf_evidence']={'pdf_url':'https://example.com/actual.pdf#page=94','page_start':7}
    result=render_review_html([row],{'accepted':1,'decisions':[]},{})
    assert 'actual.pdf#page=7' in result and '#page=94' not in result
