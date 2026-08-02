"""RF14.6 aggregate security-unblock and RF13.3 handoff gate."""
from __future__ import annotations
import argparse,json
from pathlib import Path
from typing import Any,Mapping
from traffic_eval.gates.rf14_6_common import BASE_DIR,load,save,sensitive_fields,write_decision
PASS="rf14_6_preproduction_security_unblocked"; ROTATION="rf14_6_blocked_rotation_incomplete"; SCAN="rf14_6_blocked_post_rotation_scan"; SANDBOX="rf14_6_blocked_live_sandbox_missing"; REDTEAM="rf14_6_blocked_live_provider_redteam"; COST="rf14_6_blocked_cost_queue_abuse"; REGRESSION="rf14_6_blocked_security_regression"
EXPECTED={"rotation":"rf14_6_rotation_evidence_pass","scans":"rf14_6_post_rotation_scans_pass","sandbox":"rf14_6_live_sandbox_approved","redteam":"rf14_6_live_provider_redteam_pass","cost":"rf14_6_cost_queue_abuse_pass"}
def decide(inputs:Mapping[str,Mapping[str,Any]])->tuple[str,list[str]]:
 leaks=sorted({x for value in inputs.values() for x in sensitive_fields(value)})
 if leaks:return REGRESSION,[f"sensitive_artifact_field:{x}" for x in leaks]
 if inputs["rf14_5"].get("decision")!="rf14_5_security_unblocked_for_preproduction" or inputs["rotation"].get("decision")!=EXPECTED["rotation"]:return ROTATION,["rf14_5_or_rotation_evidence_not_unblocked"]
 if inputs["scans"].get("decision")!=EXPECTED["scans"]:return SCAN,["post_rotation_scans_not_passing"]
 if inputs["sandbox"].get("decision")!=EXPECTED["sandbox"]:return SANDBOX,["approved_live_sandbox_missing"]
 if inputs["redteam"].get("decision")!=EXPECTED["redteam"]:return REDTEAM,["live_provider_redteam_not_passing"]
 if inputs["cost"].get("decision")!=EXPECTED["cost"]:return COST,["cost_queue_abuse_not_passing"]
 return PASS,["security_evidence_complete_limited_scope_only"]
def build_report(out_dir:Path=BASE_DIR):
 inputs={"rf14_5":load(Path("data/laws/eval/rf14/rf14.5/rf14_5_final_decision_report.json")),"rotation":load(out_dir/"rotation_evidence/rotation_evidence_decision.json"),"scans":load(out_dir/"post_rotation_scans/post_rotation_scan_decision.json"),"sandbox":load(out_dir/"sandbox_setup/live_sandbox_decision.json"),"redteam":load(out_dir/"live_provider_redteam/live_provider_redteam_decision.json"),"cost":load(out_dir/"cost_queue_abuse/cost_queue_abuse_decision.json")}
 d,r=decide(inputs);aggregate={"campaign":"RF14 aggregate unblock","decision":"rf14_preproduction_security_unblocked" if d==PASS else "rf14_preproduction_security_blocked","rf14_6_decision":d,"reasons":r,"limited_scope_only":True,"all_traffic_rollout":False,"rf11_all_traffic_enabled":False,"context_limited_caveat":True,"production_enabled_by_gate":False};save(out_dir/"aggregate_unblock/rf14_aggregate_unblock_report.json",aggregate)
 handoff={"campaign":"RF14.6 production handoff","decision":"rf14_6_handoff_to_rf13_3_ready" if d==PASS else "rf14_6_handoff_blocked","rf13_2_required_decision":"rf13_2_ready_for_owner_approval","rf14_aggregate":aggregate["decision"],"owner_approval_required":True,"rollout_window_required":True,"rollback_commands_ready":True,"monitoring_ready":True,"context_limited_caveat":True,"all_traffic_rollout":False};save(out_dir/"production_handoff/rf13_3_handoff_checklist.json",handoff);save(out_dir/"production_handoff/production_open_blockers.json",{"open_blockers":[] if d==PASS else r,"production_enabled":False})
 report={"campaign":"RF14.6","decision":d,"reasons":r,"production_enabled_by_gate":False,"limited_scope_only":True,"context_limited_caveat":True};write_decision(out_dir/"decision/rf14_6_decision", "RF14.6 Pre-production Security Unblock",report);return report
def main(argv=None):
 p=argparse.ArgumentParser();p.add_argument("--out-dir",type=Path,default=BASE_DIR);p.add_argument("--ci",action="store_true");a=p.parse_args(argv);r=build_report(a.out_dir);print(json.dumps({"decision":r["decision"]}));return 0 if not a.ci or r["decision"]==PASS else 1
if __name__=="__main__":raise SystemExit(main())
