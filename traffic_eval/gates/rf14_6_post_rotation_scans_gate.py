"""RF14.6 post-rotation scan evidence gate."""
from __future__ import annotations
import argparse,json
from pathlib import Path
from typing import Any,Mapping
from traffic_eval.gates.rf14_6_common import BASE_DIR,load,save,sensitive_fields,write_decision
PASS="rf14_6_post_rotation_scans_pass"; BLOCKED="rf14_6_post_rotation_scans_blocked"
METRICS=("gitleaks_findings","trivy_secret_findings","semgrep_secret_findings","artifact_redaction_violations","git_diff_check_violations")
def decide(report:Mapping[str,Any])->tuple[str,list[str]]:
    leaks=sensitive_fields(report)
    failed=[x for x in METRICS if int(report.get(x,-1))!=0]
    if leaks: failed += [f"sensitive_artifact_field:{x}" for x in leaks]
    return (BLOCKED,failed or ["scan_evidence_missing"]) if failed or report.get("scans_completed") is not True else (PASS,["post_rotation_scans_clean"])
def build_report(out_dir:Path=BASE_DIR,initialize:bool=False):
    path=out_dir/"post_rotation_scans/post_rotation_scan_summary.json"
    if initialize and not path.exists(): save(path,{"campaign":"RF14.6.C","decision":"incomplete","scans_completed":False,"gitleaks_findings":-1,"trivy_secret_findings":-1,"semgrep_secret_findings":-1,"artifact_redaction_violations":-1,"git_diff_check_violations":-1,"reason":"Run only after real credential rotation."})
    evidence=load(path);d,r=decide(evidence);report={"campaign":"RF14.6.C","decision":d,"reasons":r,"production_enabled_by_gate":False,"evidence_path":str(path)};write_decision(out_dir/"post_rotation_scans/post_rotation_scan_decision","RF14.6 Post-rotation Scans",report);return report
def main(argv=None):
 p=argparse.ArgumentParser();p.add_argument("--out-dir",type=Path,default=BASE_DIR);p.add_argument("--initialize",action="store_true");p.add_argument("--ci",action="store_true");a=p.parse_args(argv);r=build_report(a.out_dir,a.initialize);print(json.dumps({"decision":r["decision"]}));return 0 if not a.ci or r["decision"]==PASS else 1
if __name__=="__main__":raise SystemExit(main())
