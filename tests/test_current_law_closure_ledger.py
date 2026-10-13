from tools.eval.current_law_closure_ledger import assess


def test_source_presence_and_model_flags_do_not_certify_closure():
    inventory = [{'canonical_legal_id': 'X', 'physical_doc_ids': ['X'], 'coverage_complete': True}]
    snapshots = {'sources': [{'canonical_legal_id': 'X', 'source_content_status': 'PASS', 'coverage_complete': True}]}
    graph = {'events': [{'event_id': 'e', 'source_canonical_id': 'X', 'target_canonical_id': 'X', 'coverage_complete': True}]}
    result = assess(inventory, snapshots, graph)
    assert result['identities_with_snapshots'] == 1
    assert result['closed_identity_count'] == 0
    assert result['allowlist'] == []
    assert not result['execution_stop']
    assert result['documents'][0]['current_applicability'] == 'unknown'
