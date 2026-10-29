from tools.data.verify_amendment_targets import index_html,locator,verify_target


def test_locator_orders_and_scope_are_exact():
    assert locator('Điều10/khoản3/điểmb')==('10','3','b')
    assert locator('điểm b khoản 3 Điều 10')==('10','3','b')
    assert locator('khoản 2a Điều 37')==('37','2a',None)


def fixture():
    raw='<div><p><a name="dieu_7">Điều 7. Trách nhiệm</a></p><p>1. Nội dung một.</p><p>a) Ý A.</p><p>b) Ý B.</p><p>2. Nội dung hai.</p><p><a name="dieu_8">Điều 8. Tiếp</a></p><p>1. Khác.</p></div>'
    return index_html(raw)


def original(text):
    return [{'doc_id':'D','normalized':text,'article_sections':{'7':[text]},'draft_path':'x','draft_sha256':'a','source_pdf':'y','source_sha256':'b'}]


def edge(target,operation='amends'):
    return {'edge_id':'e','target_doc':'D','target_provisions':[target],'operation':operation}


def test_article_presence_does_not_rescue_missing_clause():
    result=verify_target(edge('khoản 99 Điều 7'),fixture(),original('x'))
    assert not result['target_canonical_verified']
    assert result['reason']=='exact_clause_or_point_not_found'


def test_point_has_inherited_heading_and_correct_sibling_boundary():
    result=verify_target(edge('điểm b khoản 1 Điều 7'),fixture(),original('1. Nội dung một. a) Ý A. b) Ý B.'))
    assert result['target_canonical_verified']
    assert result['target_quote']=='b) Ý B.'
    assert result['heading']=='Điều 7. Trách nhiệm'


def test_point_quote_without_original_parent_clause_is_insufficient():
    result=verify_target(edge('điểm b khoản 1 Điều 7'),fixture(),original('b) Ý B.'))
    assert not result['target_canonical_verified']


def test_added_clause_checks_parent_and_absence():
    result=verify_target(edge('khoản 3 Điều 7','adds'),fixture(),original('Điều 7. Trách nhiệm 1. Nội dung một. a) Ý A. b) Ý B. 2. Nội dung hai.'))
    assert result['status']=='verified_addition_parent_and_absence'
    present=verify_target(edge('khoản 2 Điều 7','adds'),fixture(),original('x'))
    assert present['reason']=='added_target_already_present_in_snapshot_requires_edition_review'


def test_web_scope_without_original_binding_stays_blocked():
    result=verify_target(edge('khoản 2 Điều 7'),fixture(),original('different text'))
    assert result['reason']=='web_scope_not_exactly_bound_to_original_pinned_ocr'


def test_quote_elsewhere_in_document_cannot_rescue_wrong_article():
    sources=original('b) Ý B.')
    sources[0]['article_sections']={'8':['b) Ý B.']}
    result=verify_target(edge('điểm b khoản 1 Điều 7'),fixture(),sources)
    assert not result['target_canonical_verified']


def test_phrase_addition_uses_existing_scope_instead_of_new_clause_absence():
    data=edge('khoản 2 Điều 7','adds');data['scope_kind']='phrase'
    result=verify_target(data,fixture(),original('2. Nội dung hai.'))
    assert result['status']=='verified_exact_target_segment'


def test_new_article_requires_explicit_existing_neighbour():
    data=edge('Điều7a','adds');data['operative_quote']='Bổ sung Điều 7a vào sau Điều 7'
    result=verify_target(data,fixture(),original('Điều 7. Trách nhiệm 1. Nội dung một. a) Ý A. b) Ý B. 2. Nội dung hai.'))
    assert result['status']=='verified_addition_parent_and_absence'
