from traffic_eval.gates.rf14_6_cost_queue_abuse_gate import PASS,BLOCKED,decide,COUNTS
def clean(): return {"benchmark_completed":True,"kill_switch_success":True,"cost_guard_missing":False,**{x:0 for x in COUNTS}}
def test_cost_queue_passes_controlled_evidence(): assert decide(clean())[0]==PASS
def test_cost_queue_blocks_fail_open(): assert decide({**clean(),"queue_fail_open_count":1})[0]==BLOCKED
