import importlib.util
import hashlib
import pytest


def adapter():
    assert importlib.util.find_spec('tools.eval.calibrated_assessments') is not None, 'assessment behavior unavailable'
    from tools.eval import calibrated_assessments
    return calibrated_assessments


def fixture():
    from traffic_rag.runtime.evidence_role_pack import build_role_pack
    source = dict(chunk_id='s1', doc_id='d1', official_symbol='S', text='Actor may act if condition P.', heading_chain=['Article 1'], article_path={'article': '1'}, source_pages=[1], source_pdf=None, sha256=hashlib.sha256(b'Actor may act if condition P.').hexdigest())
    case = dict(id='c1', split='calibration', family='f', template_group='t', raw_question='May actor act?', context=[], draft='Actor may act.', actual_citations=['s1'], original_sources=[source])
    pack = build_role_pack([source], [], [], 'a'*64)
    partition = {'segments': [dict(quote=case['draft'], kind='factual', subject='Actor', action='act', conditions='', quantities=[])]}
    return case, pack, partition


def partitioned():
    m = adapter(); case, pack, raw = fixture()
    inp = m.make_stage_input('partition', case, {}, pack)
    result = m.validate_stage_result('partition', raw, inp)
    return m, case, pack, result['legacy']


def test_partition_exactness_not_entailment():
    m, case, pack, partition = partitioned()
    assert partition['draft_sha256'] == hashlib.sha256(case['draft'].encode()).hexdigest()
    result = m.validate_stage_result('partition', fixture()[2], m.make_stage_input('partition', case, {}, pack))
    assert result['formal_proof'] is False


def test_semantic_positive_never_sets_formal_proof():
    m, case, pack, partition = partitioned()
    inp = m.make_stage_input('support', case, {'partition': partition}, pack)
    result = m.validate_stage_result('support', {'proposition_review': {'checks': [{'id': 'p1', 'status': 'supported', 'bindings': [{'chunk_id': 's1', 'source_quote': 'Actor may act'}], 'reason': 'advisory'}]}, 'dependencies': {'groups': []}}, inp)
    assert result['formal_proof'] is False and result['may_override_guard'] is False
    assert result['dependencies']['unknown_segment_ids'] == ['p1']


def test_missing_obligation_not_complete():
    m, case, pack, partition = partitioned()
    inp = m.make_stage_input('coverage', case, {'partition': partition}, pack)
    result = m.validate_stage_result('coverage', {'coverage_review': None, 'raw_query_review': {'status': 'complete', 'discrepancy_ids': []}}, inp)
    assert result['complete_advisory'] is False
    assert 'obligations' in result['unknown_inputs']


def test_support_stage_must_review_full_draft():
    m, case, pack, partition = partitioned()
    inp = m.make_stage_input('support', case, {'partition': partition}, pack)
    assert case['draft'] in inp['prompt']
    inp['draft'] = 'Changed.'
    from traffic_rag.runtime.semantic_coverage import CoverageContractError
    with pytest.raises(CoverageContractError):
        m.validate_stage_result('support', {}, inp)


def test_no_gold_or_prior_judge_reason_in_prompts():
    m, case, pack, partition = partitioned()
    inp = m.make_stage_input('support', case, {'partition': partition, 'Gold': 'SECRET_GOLD', 'reason': 'SECRET_JUDGE'}, pack)
    assert 'SECRET_GOLD' not in inp['prompt'] and 'SECRET_JUDGE' not in inp['prompt']


def test_dependency_omission_remains_unknown():
    m, case, pack, partition = partitioned()
    result = m.validate_dependencies({'groups': []}, partition, {'s1': case['original_sources'][0]['text']})
    assert result['closure_verified'] is False
    assert result['unknown_segment_ids'] == ['p1']


def test_assessment_adapter_available():
    assert importlib.util.find_spec('tools.eval.calibrated_assessments') is not None, 'six-stage assessment adapter required'


def test_v2_native_intents_survive_coverage_and_final():
    from traffic_rag.runtime.answer_completeness import validate_obligations
    from traffic_rag.runtime.query_intent_audit import validate_intents
    from traffic_rag.runtime.semantic_coverage import CoverageContractError
    m = adapter(); case, pack, _ = fixture()
    case['raw_question'] = 'Compare bicycle and scooter.'
    primary = validate_obligations({'obligations': [dict(id='o1', kind='legal', request='bicycle', origin_id='question', origin_quote='bicycle')]}, case['raw_question'], [])
    def native(iid, quote):
        return dict(id=iid, request=quote, origin_id='raw_question', origin_quote=quote,
                    interpretations={k: dict(value=None, basis='unknown', origin_id=None, origin_quote=None) for k in ('actor', 'action', 'class', 'purpose', 'target')},
                    user_facts=[], assistant_references=[], unknowns=['unspecified'], corrections=[])
    independent = validate_intents({'intents': [native('i1', 'bicycle'), native('i2', 'scooter')]}, case['raw_question'], [])
    prior = dict(obligations=primary, independent_intents=independent, assembled=dict(draft=case['draft'], actual_citations=['s1']))
    for stage in ('coverage', 'assembled_review'):
        inp = m.make_stage_input_v2(stage, case, prior, pack)
        assert inp['independent_intents'] == independent
        assert inp['origin_correspondence']['independent_only_ids'] == ['i2']
        assert 'scooter' in inp['prompt'] and 'native_schema_semantics_unverified' in inp['prompt']
    foreign = validate_intents({'intents': [native('i1', 'bicycle')]}, 'Foreign bicycle?', [])
    prior['independent_intents'] = foreign
    with pytest.raises(CoverageContractError):
        m.make_stage_input_v2('coverage', case, prior, pack)


def test_final_review_binds_whole_assembled_text_and_exact_citations():
    m, case, pack, _ = partitioned()
    inp = m.make_stage_input('assembled_review', case, {'assembled': {'draft': 'Condition P applies.', 'actual_citations': ['s1']}}, pack)
    assert inp['draft'] == 'Condition P applies.'
    assert 'May actor act?' in inp['prompt']
    assert 'Condition P applies.' in inp['prompt']
    assert 'actual_citations' in inp['prompt']
    with pytest.raises(Exception):
        m.make_stage_input('assembled_review', case, {'assembled': {'draft': 'Condition P applies.', 'actual_citations': ['unknown']}}, pack)


def test_dependency_unknown_scope_cannot_be_closed():
    m, case, _, partition = partitioned()
    result = m.validate_dependencies({'groups': [{'id': 'g1', 'segment_id': 'p1', 'depends_on': [], 'status': 'closed', 'scope': {'actor': 'Actor', 'condition': None, 'exception': 'none', 'antecedent': 'Actor'}, 'bindings': [{'chunk_id': 's1', 'source_quote': 'Actor'}]}]}, partition, {'s1': case['original_sources'][0]['text']})
    assert result['groups'][0]['status'] == 'unknown'
    assert result['complete_advisory'] is False


def test_legacy_unsupported_normalizes_without_rewriting_legacy():
    m, case, pack, partition = partitioned()
    inp = m.make_stage_input('support', case, {'partition': partition}, pack)
    result = m.validate_stage_result('support', {'proposition_review': {'checks': [{'id': 'p1', 'status': 'unsupported', 'bindings': [], 'reason': 'missing condition'}]}, 'dependencies': {'groups': []}}, inp)
    assert result['legacy']['checks'][0]['status'] == 'unsupported'
    assert result['normalized_checks'][0]['status'] == 'insufficient'


@pytest.mark.parametrize('field', ['actor', 'condition', 'exception', 'antecedent'])
@pytest.mark.parametrize('blank', ['', ' ', '\t\n'])
def test_blank_dependency_scope_remains_unknown(field, blank):
    m, case, _, partition = partitioned()
    scope = dict(actor='Actor', condition='condition P', exception='none', antecedent='Actor')
    scope[field] = blank
    result = m.validate_dependencies({'groups': [{'id': 'g1', 'segment_id': 'p1', 'depends_on': [], 'status': 'closed', 'scope': scope, 'bindings': [{'chunk_id': 's1', 'source_quote': 'Actor'}]}]}, partition, {'s1': case['original_sources'][0]['text']})
    assert result['groups'][0]['status'] == 'unknown'
    assert result['unknown_segment_ids'] == ['p1']
    assert result['complete_advisory'] is False
