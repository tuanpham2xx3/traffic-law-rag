import pytest
from tools.data.all33_carry_aliases import carry_aliases


def fixture():
    cs = [{'component_id': 'a', 'families': ['A::1'], 'instruments': ['A'], 'candidate_units': 1, 'disposition': 'candidate', 'semantic_duplicate_closure_reviewed': True},
          {'component_id': 'b', 'families': ['B::2'], 'instruments': ['B'], 'candidate_units': 0, 'disposition': 'excluded'}]
    us = [{'unit_id': 'u1', 'family': 'A::1', 'quote_sha256': 'h1'}, {'unit_id': 'u2', 'family': 'B::2', 'quote_sha256': 'h2'}]
    ms = [{'unit_id': 'u1', 'component_id': 'a'}, {'unit_id': 'u2', 'component_id': 'b'}]
    receipt = {'left_unit_id': 'u1', 'left_family': 'A::1', 'left_quote_sha256': 'h1', 'right_unit_id': 'u2', 'right_family': 'B::2', 'right_quote_sha256': 'h2'}
    return cs, ms, us, [receipt]


def test_protected_alias_quarantines_the_other_side_even_if_protected_unit_excluded():
    cs, ms = carry_aliases(*fixture(), protected={'B'})
    assert len(cs) == 1
    assert cs[0]['disposition'] == 'quarantined'
    assert len({r['component_id'] for r in ms}) == 1


def test_stale_exact_alias_receipt_fails():
    cs, ms, us, receipts = fixture()
    receipts[0]['right_quote_sha256'] = 'stale'
    with pytest.raises(ValueError, match='stale_alias_witness'):
        carry_aliases(cs, ms, us, receipts, protected=set())
