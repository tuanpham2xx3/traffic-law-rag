"""Compact complete paired judgments with authenticated codepoint citations."""
import importlib.util
from copy import deepcopy
import pytest


def test_compact_available():
    assert importlib.util.find_spec('tools.eval.calibrated_evidence_compact_v2') is not None


def complete_support():
    from tests.test_paired_evidence_assessments import prepared
    _,ctx,_,inp,payload=prepared()
    for branch in payload.values():
        branch['payload']['dependencies']['groups']=[dict(id='g1',segment_id='p1',depends_on=[],status='unknown',scope={k:None for k in ('actor','condition','exception','antecedent')},bindings=[])]
    return ctx,inp,payload


def test_support_lossless_deterministic_roundtrip_and_bounds():
    from tools.eval import calibrated_evidence_compact_v2 as m
    ctx,inp,payload=complete_support()
    wire=m.compact_payload(payload,inp,trusted_context=ctx)
    native=m.expand_payload(wire,inp,trusted_context=ctx)
    assert native==payload
    assert m.compact_payload(native,inp,trusted_context=ctx)==wire
    plan=m.budget_plan(inp,trusted_context=ctx)
    assert plan['dispatch_eligible'] is False
    assert plan['character_ceiling']>=len(m.canonical_json(wire))
    assert plan['utf8_byte_ceiling']>=len(m.canonical_json(wire).encode())


@pytest.mark.parametrize('change',['missing_branch','missing_row','duplicate_row','bad_arity','swapped_pin','bad_offset','index_digest','reason_overflow'])
def test_compact_omissions_or_foreign_quotes_are_atomic(change):
    from tools.eval import calibrated_evidence_compact_v2 as m
    ctx,inp,payload=complete_support();wire=m.compact_payload(payload,inp,trusted_context=ctx)
    if change=='missing_branch':del wire['branches']['augmented']
    if change=='missing_row':wire['branches']['original'][1][0]=[]
    if change=='duplicate_row':wire['branches']['original'][1][0]*=2
    if change=='bad_arity':wire['branches']['original'][1][0][0].append(None)
    if change=='swapped_pin':wire['branches']['original'][0]=wire['branches']['augmented'][0]
    if change=='bad_offset':wire['branches']['original'][1][0][0][2][0][2]=999999
    if change=='index_digest':wire['index_sha256']='f'*64
    if change=='reason_overflow':wire['branches']['original'][1][0][0][3]='x'*129
    with pytest.raises(ValueError):m.expand_payload(wire,inp,trusted_context=ctx)


def test_empty_dependency_groups_cannot_omit_independent_judgments():
    from tools.eval import calibrated_evidence_compact_v2 as m
    ctx,inp,payload=complete_support();payload['original']['payload']['dependencies']['groups']=[]
    with pytest.raises(ValueError):m.compact_payload(payload,inp,trusted_context=ctx)
