from tools.data.missing12_scoped_partition import overlaps, target_touches_family


def test_intervals_and_typed_appendix_namespaces():
    assert not overlaps(0,10,10,20)
    assert overlaps(0,11,10,20)
    target=dict(instrument_id='A',kind='form_or_appendix')
    assert not target_touches_family(target,'A::dieu_2')
    assert target_touches_family(target,'A::phu_luc_II')
    assert not target_touches_family(target,'B::phu_luc_II')
    assert target_touches_family(dict(instrument_id='A',kind='whole_instrument'),'A::dieu_2')
