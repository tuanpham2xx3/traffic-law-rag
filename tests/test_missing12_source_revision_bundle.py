import pytest
from tools.data.missing12_source_revision_bundle import replace_source_rows


def test_replacement_is_by_source_part_not_whole_instrument():
    old=[dict(source_id='TT13-P1',unit_id='old1'),dict(source_id='TT13-P2',unit_id='keep2')]
    revised=[dict(source_id='TT13-P1',unit_id='new1')]
    assert replace_source_rows(old,{'TT13-P1':revised})==[old[1],revised[0]]


def test_unknown_original_source_is_rejected():
    with pytest.raises(ValueError):replace_source_rows([],{'absent':[]})
