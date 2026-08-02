from traffic_eval.gates.rf14_6_post_rotation_scans_gate import PASS,BLOCKED,decide
def clean(): return {"scans_completed":True,"gitleaks_findings":0,"trivy_secret_findings":0,"semgrep_secret_findings":0,"artifact_redaction_violations":0,"git_diff_check_violations":0}
def test_scan_passes_clean_evidence(): assert decide(clean())[0]==PASS
def test_scan_blocks_missing_or_findings(): assert decide({})[0]==BLOCKED and decide({**clean(),"gitleaks_findings":1})[0]==BLOCKED
