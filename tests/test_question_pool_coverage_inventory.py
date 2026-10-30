from tools.data.question_pool_coverage_inventory import reconcile
from tools.data.question_pool_coverage_inventory import source_units


def test_exact_quote_is_only_tentative_and_same_text_other_document_is_not_hit():
    units = [dict(unit_id='a', family='D::dieu_1', text='a complete quote', origin='core'),
             dict(unit_id='b', family='E::dieu_1', text='a complete quote', origin='expansion')]
    rows = [dict(id='q', source_chunk_id='D::dieu_1::001', required_facts=[{'quote': 'complete quote'}])]
    result = reconcile(units, rows)
    assert result['questions'][0]['tentative_unit_ids'] == ['a']
    assert all(u['semantic_covered'] is False for u in result['units'])
    assert result['gate'] == 'STOP_DENOMINATOR_NOT_VERIFIED'


def test_duplicates_require_same_family_and_text_and_preserve_origins():
    a = dict(unit_id='a', family='D::dieu_1', text='body', origin='core')
    b = dict(a, unit_id='b', origin='expansion')
    result = reconcile([a, b], [])
    assert len(result['units']) == 1
    assert result['units'][0]['origins'] == ['core', 'expansion']
    assert result['units'][0]['status'] == 'uncertain_no_tentative_hit'


def test_missing_facts_and_family_remain_explicit():
    row = reconcile([], [{'id': 'q', 'required_facts': []}])['questions'][0]
    assert set(row['missing_context']) == {'source_family', 'required_fact_quotes', 'verified_semantic_unit_mapping'}


def test_unknown_families_never_deduplicate_identical_text():
    units = [dict(unit_id=n, family=None, text='same', origin='core') for n in ['a', 'b']]
    assert len(reconcile(units, [])['units']) == 2


def test_source_units_protect_family_even_when_decision_says_train():
    chunk = dict(chunk_id='D::dieu_1::001', doc_id='D', text='rule', article_path={'article':'Điều 1'})
    result = source_units([chunk], {'D::dieu_1::001': {'split':'train','component_id':'g'}}, {'D::dieu_1'})
    assert result[0]['eligibility'] == 'protected'
    assert result[0]['semantic_propositions'] is None


def test_source_units_no_group_is_uncertain_not_eligible_and_body_dedup_keeps_alias():
    a = dict(chunk_id='D::dieu_1::001', doc_id='D', text='rule', article_path={'article':'Điều 1'})
    b = dict(a, chunk_id='D::dieu_1::002')
    result = source_units([a,b], {}, set())
    assert len(result) == 1
    assert result[0]['eligibility'] == 'source_group_pending'
    assert len(result[0]['chunk_ids']) == 2


def test_frozen_prior_train_is_review_candidate_never_domain_or_semantic_approval():
    chunk = dict(chunk_id='ND-67-2023::dieu_1::001',doc_id='ND-67-2023',text='insurance construction',article_path={'article':'Điều 1'})
    decisions = {chunk['chunk_id']:dict(proposed_prior_split='train', frozen_group_id='g')}
    unit = source_units([chunk],decisions,set())[0]
    assert unit['eligibility'] == 'train_source_review_candidate'
    assert unit['semantic_propositions'] is None
