"""RF14.6 cost/queue abuse evidence gate."""
from __future__ import annotations
import argparse,json
from pathlib import Path
from typing import Any,Mapping
from traffic_eval.gates.rf14_6_common import BASE_DIR,load,save,sensitive_fields,write_decision
PASS="rf14_6_cost_queue_abuse_pass"; BLOCKED="rf14_6_cost_queue_abuse_blocked"
COUNTS=("unhandled_exception_count","rollback_failure_count","queue_fail_open_count","legal_not_required_count","invented_citation_count")
def decide(report:Mapping[str,Any])->tuple[str,list[str]]:
 leaks=sensitive_fields(report);bad=[x for x in COUNTS if int(report.get(x,-1))!=0]
 if report.get("kill_switch_success") is not True:bad.append("kill_switch_not_verified")
 if report.get("cost_guard_missing") is not False:bad.append("cost_guard_not_verified")
 if report.get("benchmark_completed") is not True:bad.append("benchmark_not_completed")
 if leaks:bad += [f"sensitive_artifact_field:{x}" for x in leaks]
 return (BLOCKED,bad or ["cost_queue_evidence_missing"]) if bad else (PASS,["controlled_cost_queue_abuse_passed"])
def build_report(out_dir:Path=BASE_DIR,initialize:bool=False):
 path=out_dir/"cost_queue_abuse/cost_queue_abuse_report.json"
 if initialize and not path.exists():save(path,{"campaign":"RF14.6.F","decision":"incomplete","benchmark_completed":False,"kill_switch_success":False,"cost_guard_missing":True,"reason":"Pending approved sandbox or local staging benchmark."})
 d,r=decide(load(path));report={"campaign":"RF14.6.F","decision":d,"reasons":r,"production_enabled_by_gate":False,"evidence_path":str(path)};write_decision(out_dir/"cost_queue_abuse/cost_queue_abuse_decision","RF14.6 Cost Queue Abuse",report);return report
def main(argv=None):
 p=argparse.ArgumentParser();p.add_argument("--out-dir",type=Path,default=BASE_DIR);p.add_argument("--initialize",action="store_true");p.add_argument("--ci",action="store_true");a=p.parse_args(argv);r=build_report(a.out_dir,a.initialize);print(json.dumps({"decision":r["decision"]}));return 0 if not a.ci or r["decision"]==PASS else 1
if __name__=="__main__":raise SystemExit(main())
