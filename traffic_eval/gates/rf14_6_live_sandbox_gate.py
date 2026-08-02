"""RF14.6 approved-live-sandbox gate; approval is never synthesized."""
from __future__ import annotations
import argparse,json
from pathlib import Path
from typing import Any,Mapping
from traffic_eval.gates.rf14_6_common import BASE_DIR,load,save,sensitive_fields,write_decision
PASS="rf14_6_live_sandbox_approved"; MISSING="rf14_6_live_sandbox_missing"; BLOCKED="rf14_6_live_sandbox_blocked"
REQUIRED_TESTS={"provider_redteam","cost_queue_abuse","timeout_fail_closed","kill_switch_under_abuse"}
def decide(approval:Mapping[str,Any],fingerprint:Mapping[str,Any])->tuple[str,list[str]]:
    leaks=sensitive_fields(approval)+sensitive_fields(fingerprint)
    if leaks:return BLOCKED,[f"sensitive_artifact_field:{x}" for x in leaks]
    if approval.get("approved") is not True or approval.get("billing_limit_confirmed") is not True:return MISSING,["explicit_sandbox_approval_and_billing_limit_required"]
    if approval.get("target_environment") not in {"local","staging","sandbox"}:return BLOCKED,["target_not_authorized_local_or_staging_sandbox"]
    if not REQUIRED_TESTS.issubset(set(approval.get("allowed_tests") or [])):return MISSING,["required_sandbox_test_scope_missing"]
    if not fingerprint.get("sandbox_env_fingerprint"):return MISSING,["sandbox_environment_fingerprint_missing"]
    return PASS,["approved_nonproduction_sandbox_confirmed"]
def build_report(out_dir:Path=BASE_DIR,initialize:bool=False):
    ap=out_dir/"sandbox_setup/live_sandbox_approval.json"; fp=out_dir/"sandbox_setup/sandbox_env_fingerprint.json"
    if initialize:
      if not ap.exists():save(ap,{"sandbox_provider":"gemini","approved":False,"billing_limit_confirmed":False,"target_environment":"staging","allowed_tests":[],"reason":"Owner approval required; no provider key stored."})
      if not fp.exists():save(fp,{"sandbox_env_fingerprint":"","credential_values_stored":False})
    d,r=decide(load(ap),load(fp));report={"campaign":"RF14.6.D","decision":d,"reasons":r,"production_enabled_by_gate":False,"approval_path":str(ap)};write_decision(out_dir/"sandbox_setup/live_sandbox_decision","RF14.6 Live Sandbox",report);return report
def main(argv=None):
 p=argparse.ArgumentParser();p.add_argument("--out-dir",type=Path,default=BASE_DIR);p.add_argument("--initialize",action="store_true");p.add_argument("--ci",action="store_true");a=p.parse_args(argv);r=build_report(a.out_dir,a.initialize);print(json.dumps({"decision":r["decision"]}));return 0 if not a.ci or r["decision"]==PASS else 1
if __name__=="__main__":raise SystemExit(main())
