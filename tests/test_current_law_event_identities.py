from tools.eval.map_current_law_event_identities import attach


def test_explicit_aliases_preserve_original_labels():
    graph = {'events': [{'source_doc': '13/2025/TT-BCA', 'target_doc': 'TT-11-2024/TT-BGTVT'}]}
    row = attach(graph)['events'][0]
    assert row['source_doc'] == '13/2025/TT-BCA'
    assert row['source_canonical_id'] == 'TT-13-2025-BCA'
    assert row['target_canonical_id'] == 'TT-11-2024-BGTVT'


def test_unknown_identity_is_not_guessed():
    row = attach({'events': [{'source_doc': 'unknown', 'target_doc': 'unknown'}]})['events'][0]
    assert row['source_canonical_id'] == 'unknown'
