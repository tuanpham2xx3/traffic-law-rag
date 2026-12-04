from tools.data.verify_missing12_tt105_effects import temporal_contract_errors


def test_no_blanket_2026_start_for_deferred_clauses():
    rows=[dict(operation='deferred_commencement',effective_from='2027-07-01',
               target=dict(instrument_id='TT-105-2026-BCA',article='1',clause=str(c),point=None)) for c in (1,2,3)]
    assert temporal_contract_errors(rows)==[]
    rows[0]['effective_from']='2026-07-01'
    assert 'wrong_deferred_date:1' in temporal_contract_errors(rows)
    rows.pop()
    assert 'deferred_clause_set_incomplete' in temporal_contract_errors(rows)
