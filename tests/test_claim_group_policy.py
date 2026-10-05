import importlib.util
import hashlib
from copy import deepcopy

import pytest

from tools.eval import calibrated_assessments as adapter
from traffic_rag.runtime import claim_group_policy as policy
from traffic_rag.runtime.evidence_role_pack import build_role_pack
from traffic_rag.runtime.proposition_review import validate_partition
from traffic_rag.runtime.semantic_coverage import CoverageContractError


def fixture(statuses=('supported', 'supported'), edges=((), ()), unknown=None, cross=False):
    quotes = ['Condition P applies. ', 'Actor may act except Q.'][:len(statuses)]
    source = dict(chunk_id='s1', doc_id='d1', official_symbol='S', text='Condition P applies. Actor may act except Q.', heading_chain=['Article 1'], article_path={'article': '1'})
    source.update(source_pages=[1], source_pdf=None, sha256=hashlib.sha256(source['text'].encode()).hexdigest())
    case = dict(id='c1', split='calibration', family='f', template_group='t', raw_question='May actor act?', context=[], draft=''.join(quotes), actual_citations=['s1'], original_sources=[source])
    pack = build_role_pack([source], [], [], 'a'*64)
    partition = validate_partition({'segments': [dict(quote=q, kind='factual', subject='Actor', action='act', conditions='P except Q', quantities=[]) for q in quotes]}, case['draft'])
    groups = []
    checks = []
    for i, status in enumerate(statuses, 1):
        scope = dict(actor='Actor', condition='P', exception='Q', antecedent='Actor')
        if unknown == i:
            scope['antecedent'] = None
        if cross and i == 2:
            scope['actor'] = 'Other'
        groups.append(dict(id=f'g{i}', segment_id=f'p{i}', depends_on=list(edges[i-1]), status='closed', scope=scope, bindings=[dict(chunk_id='s1', source_quote='Condition P')]))
        checks.append(dict(id=f'p{i}', status=status, bindings=[dict(chunk_id='s1', source_quote='Actor may act except Q.')] if status in ('supported', 'contradicted') else [], reason='synthetic advisory'))
    support = adapter.validate_stage_result('support', {'proposition_review': {'checks': checks}, 'dependencies': {'groups': groups}}, adapter.make_stage_input('support', case, {'partition': partition}, pack))
    coverage = adapter.validate_stage_result('coverage', {'coverage_review': None, 'raw_query_review': {'status': 'unknown', 'discrepancy_ids': []}}, adapter.make_stage_input('coverage', case, {}, pack))
    selected = policy.select_groups(partition, support, support['dependencies'], pack)
    return case, pack, selected, coverage


def test_dropped_exception_removes_dependent_conclusion():
    _, _, groups, _ = fixture(('unsupported', 'supported'), ((), ('p1',)))
    assert groups['selected_segment_ids'] == []


def test_unknown_antecedent_never_renders_this_case_claim():
    case, _, groups, coverage = fixture(edges=((), ('p1',)), unknown=1)
    proposal = policy.render_shadow(groups, case['draft'], coverage)
    assert proposal['selected_spans'] == []
    assert 'Actor may act' not in proposal['draft']


@pytest.mark.parametrize('edges,unknown,cross', [((('p2',), ('p1',)), None, False), (((), ('p1',)), 1, False), (((), ('p1',)), None, True)])
def test_cycle_unknown_or_cross_scope_group_rejected(edges, unknown, cross):
    _, _, groups, _ = fixture(edges=edges, unknown=unknown, cross=cross)
    assert 'p2' not in groups['selected_segment_ids']


def test_mixed_negative_segment_cannot_be_chopped_to_positive():
    case, _, groups, coverage = fixture(('supported', 'contradicted'))
    proposal = policy.render_shadow(groups, case['draft'], coverage)
    assert proposal['draft'] == 'Condition P applies. '
    assert proposal['selected_spans'][0]['start'] == 0
    assert proposal['selected_spans'][0]['end'] == 21
    assert proposal['actual_citations'] == ['s1']


def test_assembled_output_requires_full_review_even_if_no_new_words():
    case, pack, groups, coverage = fixture(('supported',), ((),))
    proposal = policy.render_shadow(groups, case['draft'], coverage)
    assert proposal['requires_final_review'] is True
    assert policy.finalize_shadow(proposal, {})['disposition'] == 'technical_error'
    inp = adapter.make_stage_input('assembled_review', case, {'assembled': {'draft': proposal['draft'], 'actual_citations': proposal['actual_citations']}}, pack)
    review = adapter.validate_stage_result('assembled_review', {'partition': {'segments': [{k: groups['partition']['segments'][0][k] for k in ('quote', 'kind', 'subject', 'action', 'conditions', 'quantities')}]}, 'proposition_review': {'checks': [dict(id='p1', status='supported', bindings=[dict(chunk_id='s1', source_quote='Condition P')], reason='synthetic')]}, 'dependencies': {'groups': []}, 'coverage_review': None, 'raw_query_review': {'status': 'unknown', 'discrepancy_ids': []}}, inp)
    final = policy.finalize_shadow(proposal, {'assessment': review, 'inputs': inp})
    assert final['whole_output_reviewed'] is True
    assert final['disposition'] == 'unresolved'
    assert final['promoted'] is False


def test_general_answer_does_not_persist_assumption():
    case, _, groups, coverage = fixture()
    before = deepcopy((case, groups, coverage))
    proposal = policy.render_shadow(groups, case['draft'], coverage)
    assert proposal['assumptions'] == []
    assert (case, groups, coverage) == before
    assert proposal['may_override_guard'] is False


def test_refusal_keeps_end_session_false():
    case, _, groups, coverage = fixture(('unsupported',), ((),))
    proposal = policy.render_shadow(groups, case['draft'], coverage)
    assert proposal['draft'] == 'No selected response is available.'
    assert proposal['end_session'] is False
    assert policy.finalize_shadow(proposal, {})['end_session'] is False


def test_unknown_fields_and_tampered_spans_fail_closed():
    case, _, groups, coverage = fixture()
    groups['unexpected'] = True
    with pytest.raises(CoverageContractError):
        policy.render_shadow(groups, case['draft'], coverage)


def positive_final():
    from traffic_rag.runtime.answer_completeness import validate_obligations
    case, pack, groups, coverage = fixture(('supported',), ((),))
    proposal = policy.render_shadow(groups, case['draft'], coverage)
    obligations = validate_obligations({'obligations': [dict(id='o1', kind='legal', request='May actor act?', origin_id='question', origin_quote='May actor act?')]}, case['raw_question'], [])
    raw_segment = {k: groups['partition']['segments'][0][k] for k in ('quote', 'kind', 'subject', 'action', 'conditions', 'quantities')}
    payload = {'partition': {'segments': [raw_segment]}, 'proposition_review': {'checks': [dict(id='p1', status='supported', bindings=[dict(chunk_id='s1', source_quote='Condition P')], reason='synthetic')]}, 'dependencies': {'groups': [dict(id='g1', segment_id='p1', depends_on=[], status='closed', scope=dict(actor='Actor', condition='P', exception='Q', antecedent='Actor'), bindings=[dict(chunk_id='s1', source_quote='Condition P')])]}, 'coverage_review': {'checks': [dict(obligation_id='o1', status='addressed', draft_quote=proposal['draft'], bindings=[dict(chunk_id='s1', source_quote='Condition P')], reason='synthetic')]}, 'raw_query_review': {'status': 'complete', 'discrepancy_ids': []}}
    inp = adapter.make_stage_input('assembled_review', case, {'assembled': {'draft': proposal['draft'], 'actual_citations': proposal['actual_citations']}, 'obligations': obligations}, pack)
    review = adapter.validate_stage_result('assembled_review', payload, inp)
    return proposal, review, inp, payload, case, pack, obligations


def test_whole_supported_final_output_remains_only_advisory():
    proposal, review, inp, payload, case, pack, obligations = positive_final()
    final = policy.finalize_shadow(proposal, {'assessment': review, 'inputs': inp})
    assert final['disposition'] == 'partial_advisory'
    assert final['formal_proof'] is False and final['promoted'] is False
    payload['dependencies']['groups'][0]['depends_on'] = ['p1']
    cycle_review = adapter.validate_stage_result('assembled_review', payload, inp)
    assert policy.finalize_shadow(proposal, {'assessment': cycle_review, 'inputs': inp})['disposition'] == 'unresolved'
    changed = deepcopy(inp)
    changed['actual_citations'] = []
    assert policy.finalize_shadow(proposal, {'assessment': review, 'inputs': changed})['disposition'] == 'technical_error'
    # Even a newly valid input hash cannot reuse the old review.
    changed = adapter.make_stage_input('assembled_review', case, {'assembled': {'draft': proposal['draft'], 'actual_citations': []}, 'obligations': obligations}, pack)
    assert policy.finalize_shadow(proposal, {'assessment': review, 'inputs': changed})['disposition'] == 'technical_error'


def rehash(value, key):
    import json
    value[key] = hashlib.sha256(json.dumps({k: v for k, v in value.items() if k != key}, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


@pytest.mark.parametrize('mutation', ['invented_quote', 'coverage_none', 'raw_unknown', 'empty_coverage_binding'])
def test_rehashed_nested_final_review_never_trusts_advisory_flags(mutation):
    proposal, review, inp, *_ = positive_final()
    if mutation == 'invented_quote':
        review['legacy']['checks'][0]['bindings'][0]['source_quote'] = 'NONEXISTENT SOURCE QUOTE'
    elif mutation == 'coverage_none':
        review['coverage'] = None
    elif mutation == 'raw_unknown':
        review['raw_query_review']['status'] = 'unknown'
    else:
        review['coverage']['checks'][0]['bindings'] = []
    rehash(review, 'result_sha256')
    assert policy.finalize_shadow(proposal, {'assessment': review, 'inputs': inp})['disposition'] == 'technical_error'


@pytest.mark.parametrize('mutation', ['question', 'chunks', 'context', 'obligations', 'discrepancies', 'unknown_inputs', 'structural_status'])
def test_rehashed_input_must_revalidate_native_fields(mutation):
    proposal, review, inp, *_ = positive_final()
    changes = {'question': 'Unrelated question?', 'chunks': [], 'context': [{'id': 'a1', 'role': 'assistant', 'text': 'Invented fact'}], 'obligations': None, 'discrepancies': [{'id': 'bad'}], 'unknown_inputs': ['fabricated'], 'structural_status': 'unvalidated'}
    inp[mutation] = changes[mutation]
    rehash(inp, 'input_sha256')
    review['input_sha256'] = inp['input_sha256']
    rehash(review, 'result_sha256')
    assert policy.finalize_shadow(proposal, {'assessment': review, 'inputs': inp})['disposition'] == 'technical_error'


def test_policy_available_for_dependency_safe_selection():
    assert importlib.util.find_spec('traffic_rag.runtime.claim_group_policy') is not None, 'Task5 policy must exist'
