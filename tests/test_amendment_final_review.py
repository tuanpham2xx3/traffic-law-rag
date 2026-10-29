from tools.data.run_amendment_final_review import validate


def test_duplicate_ids_cannot_hide_missing_review():
    packets = [{'id': 'a', 'source_text': 'source', 'comparison_text': ''},
               {'id': 'b', 'source_text': 'source', 'comparison_text': ''}]
    row = {'id': 'a', 'risk': 'low', 'reason': 'cosmetic', 'exact_quote': 'source'}
    _, errors = validate({'response': {'reviews': [row, row]}}, packets)
    assert 'coverage_or_duplicate' in errors


def test_quote_must_be_supplied_not_invented():
    packet = {'id': 'a', 'source_text': '120 km/h', 'comparison_text': '100 km/h'}
    row = {'id': 'a', 'risk': 'high', 'reason': 'numeric mismatch', 'exact_quote': '80 km/h'}
    _, errors = validate({'response': {'reviews': [row]}}, [packet])
    assert errors


def test_top_level_list_preserves_real_provider_envelope():
    packet = {'id': 'a', 'source_text': 'source', 'comparison_text': ''}
    row = {'id': 'a', 'risk': 'high', 'reason': 'scope uncertain', 'exact_quote': 'source'}
    reviews, errors = validate({'response': [row]}, [packet])
    assert reviews == [row] and not errors
