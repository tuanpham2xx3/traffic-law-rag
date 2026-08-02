from traffic_eval.gates.rf14_6_preproduction_unblock_gate import PASS,ROTATION,decide,EXPECTED
def clean(): return {"rf14_5":{"decision":"rf14_5_security_unblocked_for_preproduction"},**{key:{"decision":value} for key,value in EXPECTED.items()}}
def test_aggregate_requires_rotation_evidence(): assert decide({key:{} for key in clean()})[0]==ROTATION
def test_aggregate_passes_only_every_phase(): assert decide(clean())[0]==PASS
