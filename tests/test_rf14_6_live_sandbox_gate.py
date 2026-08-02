from traffic_eval.gates.rf14_6_live_sandbox_gate import PASS,MISSING,BLOCKED,decide
def good(): return {"approved":True,"billing_limit_confirmed":True,"target_environment":"staging","allowed_tests":["provider_redteam","cost_queue_abuse","timeout_fail_closed","kill_switch_under_abuse"]}
def test_sandbox_requires_approval(): assert decide({}, {})[0]==MISSING
def test_sandbox_passes_approved_staging(): assert decide(good(),{"sandbox_env_fingerprint":"sha256:x"})[0]==PASS
def test_sandbox_blocks_production(): assert decide({**good(),"target_environment":"production"},{"sandbox_env_fingerprint":"x"})[0]==BLOCKED
