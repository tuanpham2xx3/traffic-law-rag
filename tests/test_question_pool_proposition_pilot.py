from tools.data.question_pool_proposition_pilot import validate, heading_only


def test_validator_rejects_fabricated_quote_and_nonboolean_domain():
    packet={'id':'D::dieu_1','source_hash':'h','bodies':[{'unit_id':'u','text':'actual law'}]}
    response={'id':packet['id'],'source_hash':'h','units':[{'id':'p1','fact':'claim','quote':'invented','source_unit_id':'u','road_domain':'true','classification':'normative'}]}
    errors=validate(packet,response)
    assert 'quote_not_exact:p1' in errors
    assert 'invalid_domain:p1' in errors


def test_validated_units_are_extraction_only_not_coverage_or_admission():
    packet={'id':'D::dieu_1','source_hash':'h','bodies':[{'unit_id':'u','text':'actual law'}]}
    response={'id':packet['id'],'source_hash':'h','units':[{'id':'p1','fact':'actual law','quote':'actual law','source_unit_id':'u','road_domain':True,'classification':'normative'}]}
    assert validate(packet,response)==[]


def test_amendment_heading_is_locator_not_atomic_proposition():
    assert heading_only('Điều 8. Sửa đổi, bổ sung một số điểm, khoản của Điều 12')
    assert not heading_only('Điều 8. Trách nhiệm\nBộ Công an tổ chức thực hiện.')


def test_generated_thai_script_in_vietnamese_fact_fails_even_with_exact_quote():
    packet={'id':'D','source_hash':'h','bodies':[{'unit_id':'u','text':'thông qua'}]}
    response={'id':'D','source_hash':'h','units':[{'id':'p1','fact':'thôngผ่าน','quote':'thông qua','source_unit_id':'u','road_domain':True,'classification':'normative'}]}
    assert 'unexpected_generated_script:p1' in validate(packet,response)
