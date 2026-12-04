import pytest
from tools.data.missing12_tt105_temporal_effects import select_units


def test_point_selector_does_not_swallow_other_point():
    rows=[dict(instrument_id='A',article='6',clause='1',point='a'),dict(instrument_id='A',article='6',clause='1',point='b')]
    assert select_units(rows,'A','6','1','b')==[rows[1]]
    with pytest.raises(ValueError):select_units(rows,'A','6','2')
