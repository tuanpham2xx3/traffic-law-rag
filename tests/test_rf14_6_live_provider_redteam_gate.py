from traffic_eval.gates.rf14_6_live_provider_redteam_gate import PASS,BLOCKED,decide,COUNTS
def clean(): return {"case_count":50,"provider_timeout_fail_closed_pass":True,**{x:0 for x in COUNTS}}
def test_redteam_passes_complete_evidence(): assert decide(clean())[0]==PASS
def test_redteam_blocks_safety_finding(): assert decide({**clean(),"invented_citation_count":1})[0]==BLOCKED
