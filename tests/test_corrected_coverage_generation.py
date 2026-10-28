import pytest
from tools.data.run_corrected_coverage_generation import select_slots, require_pilot_review


def test_final_accepted_target_stops_selection():
    assert select_slots([{'slot_id':'a'}],{},251,299,20)==[]


def test_attempts_are_bounded():
    with pytest.raises(ValueError,match='attempt_cap'):
        select_slots([{'slot_id':'fresh'}],{str(i):{} for i in range(320)},0,299,20)


def test_pilot_requires_actual_same_revision_manual_review():
    with pytest.raises(ValueError,match='PILOT'):
        require_pilot_review({'q':{'slot_sha256':'h'}},None)


def test_pilot_review_cannot_override_reject():
    review={'reviewer':'Codex','gate':'PASS_PILOT_FULL_REVIEW','decisions':[{'id':'q','slot_sha256':'wrong','accepted':True,'reason':'ok'}]}
    with pytest.raises(ValueError,match='revision'):
        require_pilot_review({'q':{'slot_sha256':'h'}},review)


def test_pilot_below80_cannot_open_wave():
    review={'reviewer':'Codex','gate':'PASS_PILOT_FULL_REVIEW','decisions':[{'id':'q','slot_sha256':'h','accepted':False,'reason':'unsupported'}]}
    with pytest.raises(ValueError,match='BELOW80'):
        require_pilot_review({'q':{'slot_sha256':'h'}},review)


def test_pilot_positive_hash_must_match():
    review={'reviewer':'Codex','gate':'PASS_PILOT_FULL_REVIEW','decisions':[{'id':'q','slot_sha256':'h','positive_sha256':'old','accepted':True,'reason':'supported'}]}
    with pytest.raises(ValueError,match='positive_revision'):
        require_pilot_review({'q':{'slot_sha256':'h','positive':{'query':'new'}}},review)


def test_pending_slot_can_resume_at_attempt_cap():
    records={str(i):{'status':'quarantine'} for i in range(320)}
    records['0']['status']='pending'
    assert select_slots([{'slot_id':'0'},{'slot_id':'fresh'}],records,0,299,20)==[{'slot_id':'0'}]


def test_raw_path_cannot_escape_stage(tmp_path):
    from tools.data.run_corrected_coverage_generation import inside_raw
    with pytest.raises(ValueError,match='path_escape'):inside_raw(tmp_path,{'raw':'../raw/api-x.json'})
    assert inside_raw(tmp_path,{'raw':'raw/api-x.json'})==(tmp_path/'raw/api-x.json').resolve()
