from tools.data.prepare_source_revision_review import rebind_positive


def test_rebind_never_carries_old_negatives_or_verdict():
    old={'id':'q','query':'hoi','answer':'dap','required_facts':[{'fact':'dap','quote':'dap'}],
         'positive_chunk_id':'old','negative_ids':['n'],'judge':{'pass':True},'source_group':'oldgroup'}
    chunk={'chunk_id':'new','doc_id':'D','text':'dap','page_start':1,'page_end':1}
    row=rebind_positive(old,chunk,'g',lambda c:c['text'])
    assert row['positive_chunk_id']=='new'
    assert 'negative_ids' not in row and 'judge' not in row
    assert row['train_admitted'] is False
    assert row['source_group']=='g'


def test_rebind_marks_prior_fact_revision():
    old={'id':'q','query':'hoi','required_facts':[{'fact':'dap','quote':'dap'}],'positive_chunk_id':'old'}
    c={'chunk_id':'new','doc_id':'D','text':'dap'}
    row=rebind_positive(old,c,'g',lambda c:c['text'])
    assert row['prior_record_sha256'] and row['fact_revision_sha256']


def test_candidate_preflight_tamper_is_blocked(tmp_path):
    import json,hashlib,pytest
    from tools.data.prepare_source_revision_review import verify_outputs
    p=tmp_path/'rejudge-preflight.json';p.write_text('{"destinations":["old"]}',encoding='utf-8')
    (tmp_path/'manifest.json').write_text(json.dumps({'outputs':{p.name:hashlib.sha256(p.read_bytes()).hexdigest()}}),encoding='utf-8')
    p.write_text('{"destinations":["changed"]}',encoding='utf-8')
    with pytest.raises(ValueError,match='candidate_output_changed'):verify_outputs(tmp_path)


def test_optional_answer_has_distinct_review_protocol():
    from tools.data.run_source_revision_review import scope_prompt,BASE_SCOPE_PROMPT
    assert scope_prompt({})==BASE_SCOPE_PROMPT
    revised=scope_prompt({'optional_prose_answer':True})
    assert revised!=BASE_SCOPE_PROMPT
    assert 'do NOT reject solely for missing prose answer' in revised
    assert 'Missing source subject/conditions/exceptions still require rejection' in revised
