"""Regression checks for the new campaign's frozen pre-dispatch constraints."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def protocol():
    return json.loads((ROOT/'reports/production-candidate-20261010/P0/protocol.json').read_text(encoding='utf-8'))

def test_no_calls_before_budget_resolution():
    data = protocol()
    assert data['provider_attempts_used'] == 0
    assert not data['generation_dispatched']
    assert data['status'] == 'GOLD_REVIEW_PENDING'

def test_budget_counts_attempts_not_requests():
    data = protocol()
    rows = data['budget_request_lower_bound']
    total = sum(rows[key] for key in ('P1_two_arms_90','P3_dialogue_turns','P4_two_arms_100','P5_load_requests','P6_journeys_minimum_requests','P6_canary_requests_maximum'))
    assert total == rows['maximum_planned_requests_total']
    assert total * 2 == rows['two_attempts_per_request_without_reviews_or_retries']
    assert total * 2 <= data['provider_attempt_limit']
    assert data['provider_attempt_limit'] == 10000

def test_no_automatic_promotion_or_retries_to_pass():
    data = protocol()
    assert data['live_mutations'] == 0
    assert not data['production_pass'] and not data['semantic_best_of']
    assert data['max_transport_retries'] == 1

def test_original_recall_gate_preserved():
    text = (ROOT/'docs/plans/production-candidate-acceptance-2026-10-10.md').read_text(encoding='utf-8')
    assert 'Recall20≥99%, all-hit10≥90%' in text
