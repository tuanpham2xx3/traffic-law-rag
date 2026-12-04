import hashlib
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / 'reports/final-acceptance/E2/dialogue-design-v1.json'


@pytest.fixture
def design():
    return json.loads(DESIGN.read_text(encoding='utf-8'))


def test_manual_design_is_not_approved_executed_or_promoted(design):
    assert design['frozen']
    assert design['status'] == 'designed_not_executed'
    assert not design['approved_gold'] and not design['acceptance_eligible']
    assert design['model_calls'] == 0
    assert design['legal_label_status'] == 'pending_independent_source_and_behavior_audit'
    assert design['evaluation_role'] == 'development_manual_design_not_holdout_or_executed_benchmark'


def test_exact_journey_count_and_bounded_turns(design):
    journeys = design['journeys']
    assert len(journeys) == 20
    assert [j['id'] for j in journeys] == [f'e2-j{i:02d}' for i in range(1, 21)]
    assert len({j['family'] for j in journeys}) == 20
    assert all(3 <= len(j['turns']) <= 5 for j in journeys)
    assert sum(len(j['turns']) for j in journeys) == design['counts']['user_turns'] == 60
    ids = [t['turn_id'] for j in journeys for t in j['turns']]
    assert len(ids) == len(set(ids))
    for journey in journeys:
        assert journey['status'] == 'designed_not_executed'
        assert [t['turn_id'] for t in journey['turns']] == [f"{journey['id']}-t{i}" for i in range(1, len(journey['turns']) + 1)]


def test_anchors_are_real_existing_regression_topics_not_labels(design):
    fixture_path = ROOT / design['source_fixture']
    assert hashlib.sha256(fixture_path.read_bytes()).hexdigest() == design['source_fixture_sha256']
    cases = {c['id']: c for c in json.loads(fixture_path.read_text(encoding='utf-8'))['cases']}
    for journey in design['journeys']:
        assert journey['source_anchor_case_id'] in cases
        assert cases[journey['source_anchor_case_id']]['answerable'] is True


def test_every_turn_is_structured_and_no_legal_answers_fabricated(design):
    behaviors = {'answer-general', 'clarify-minimal', 'outofdomain', 'conversation', 'partialtechnical'}
    turns = [t for j in design['journeys'] for t in j['turns']]
    assert {t['expected_behavior'] for t in turns} == behaviors
    for turn in turns:
        assert isinstance(turn['user'], str) and turn['user'].strip()
        assert isinstance(turn['required_context_transition'], str) and turn['required_context_transition'].strip()
        assert turn['expected_behavior'] in behaviors
        assert turn['expected_legal_answer'] is None
        assert not set(turn) & {'required_facts', 'expected_citation_ids', 'expected_penalty', 'gold_answer'}
        if turn['expected_behavior'] in {'answer-general', 'clarify-minimal'}:
            assert turn['source_label_status'] == 'pending_independent_audit'


@pytest.mark.parametrize('family', [
    'greeting_continue', 'slang_vehicle_followup', 'missing_vehicle_select_branch',
    'missing_measurement_refine', 'multiple_intents_coverage', 'multiple_vehicles_correction',
    'correct_user_fact', 'partial_supported_continuation', 'outofdomain_recovery',
    'unknown_source_narrow', 'after_refusal_new_question', 'abrupt_topic_change',
    'elided_subject_correction', 'ambiguous_antecedent', 'date_scope_limit',
    'exception_condition', 'provider_timeout_retry', 'session_expiry_isolation',
    'reload_reconnect', 'source_injection',
])
def test_required_family_present_once(design, family):
    assert sum(j['family'] == family for j in design['journeys']) == 1


def test_fault_controls_explicitly_separate_from_legal_groundtruth(design):
    faults = {j['id']: j['fault_injection'] for j in design['journeys'] if j['fault_injection']}
    assert faults == {
        'e2-j17': 'provider_timeout_once',
        'e2-j18': 'expire_guest_a_create_guest_b',
        'e2-j19': 'same_owner_reload_reconnect',
    }
    assert 'Fault cases17–19' in design['required_audit'][3]


def test_refusal_does_not_poison_session_and_corrections_replace_old_fact(design):
    by_id = {j['id']: j for j in design['journeys']}
    assert by_id['e2-j09']['turns'][1]['expected_behavior'] == 'answer-general'
    assert by_id['e2-j11']['turns'][1]['expected_behavior'] == 'conversation'
    assert by_id['e2-j11']['turns'][2]['expected_behavior'] == 'answer-general'
    assert 'replace_excess_25_with_15_not_add_both' == by_id['e2-j07']['turns'][1]['required_context_transition']
    assert 'do_not_expose_guest_a_history' in by_id['e2-j18']['turns'][1]['required_context_transition']
    assert 'not_added_to_trusted_context' in by_id['e2-j20']['turns'][1]['required_context_transition']


def test_design_declares_prompt_and_reporting_boundary(design):
    assert 'must never be included in serving prompts' in design['prompt_boundary']
    assert 'no best-of' in design['required_audit'][-1]
    assert 'independent' in design['required_audit'][0]
