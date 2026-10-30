"""Prepare the next immutable remaining-body wave after audited retries."""
import hashlib,json
from pathlib import Path
ROOT=Path.cwd();O=ROOT/"reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v6";BUD=ROOT/"reports/question-pool-semantic-review-v1";V2=ROOT/"reports/question-pool-source-coverage-risk-closure-v1/semantic-smaller-v2";V3=ROOT/"reports/question-pool-source-coverage-risk-closure-v1/semantic-retry3-v3";V5=ROOT/"reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v5";R5=ROOT/"reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v5-retry1";LED=ROOT/"reports/question-pool-coverage-receipt-ledger-v1"
def hb(b):return hashlib.sha256(b).hexdigest()
def sha(p):return hb(Path(p).read_bytes())
def read(p):return json.loads(Path(p).read_text(encoding="utf-8-sig"))
def rows(p):return [json.loads(x) for x in Path(p).read_text(encoding="utf-8-sig").splitlines() if x.strip()]
def write_rows(p,x):Path(p).write_text("".join(json.dumps(y,ensure_ascii=False)+"\n" for y in x),encoding="utf-8")
def main():
 if O.exists() and any(p.name not in {"prepare.py","run.py","verify.py","__pycache__"} for p in O.iterdir()):raise SystemExit("immutable_revision_already_exists")
 O.mkdir(parents=True,exist_ok=True)
 bodies=[b for p in rows(V5/"semantic-review-packets.jsonl") for b in p["bodies"]]; prior=rows(V5/"completed-body-carryover.jsonl")
 v5gate=read(V5/"semantic-pilot-root-gate-v1.json"); recovery=read(R5/"root-source-review-v1.json"); recpacket=read(R5/"packet.json")
 if v5gate.get("gate")!="PASS_PILOT_SCHEMA_AND_SOURCE_REVIEW" or recovery.get("gate")!="PASS_SOURCE_AND_DISPOSITION_REVIEW":raise SystemExit("pilot_or_recovery_gate_missing")
 done={x["id"]:x["revision"] for x in prior};done.update({x:"semantic-remaining-v5" for x in v5gate["body_ids"]});done.update({x:"semantic-remaining-v5-retry1" for x in recovery["body_dispositions"] for x in [x["body_id"]]})
 remaining=[b for b in bodies if b["id"] not in done]
 if len(bodies)!=545 or len(done)!=15 or len(remaining)!=540:raise SystemExit(f"body_counts_mismatch:{len(bodies)}/{len(done)}/{len(remaining)}")
 prompt=read(V2/"prompt.json")["prompt"];packets=[]
 for i in range(0,len(remaining),6):
  bs=remaining[i:i+6];ser=json.dumps(bs,ensure_ascii=False)
  packets.append({"batch":len(packets),"kind":"bulk_max_6_body","body_ids":[b["id"] for b in bs],"bodies":bs,"packet_sha256":hb(json.dumps(bs,ensure_ascii=False,sort_keys=True).encode()),"prompt_sha256":hb((prompt+ser).encode()),"reservation":len((prompt+ser).encode())+8024})
 if len(packets)!=90 or sum(len(x["bodies"]) for x in packets)!=540:raise SystemExit("batch_plan_count_mismatch")
 reqs=[read(p) for p in BUD.rglob("*.request.json")];prior_tokens=sum(x["reservation"] for x in reqs);planned_tokens=sum(x["reservation"] for x in packets)
 pre={"revision":"semantic-remaining-v6","scope":"540 remaining bodies; 594 remaining units; bounded 92-family source-relative Silver only","prior_completed_bodies":15,"planned_bodies":540,"planned_units":sum(len(b["units"]) for b in remaining),"batches":len(packets),"max_bodies_per_batch":6,"prior_requests":len(reqs),"prior_reserved_tokens":prior_tokens,"planned_requests":len(packets),"planned_reserved_tokens":planned_tokens,"projected_requests":len(reqs)+len(packets),"projected_reserved_tokens":prior_tokens+planned_tokens,"retry_slots_reserved":700-len(reqs)-len(packets),"request_limit":700,"token_reservation_limit":15000000,"timeout_seconds":90,"actual_model_required":"gemini-3.8-flash-n","pilot_gates_passed":True,"feasible":len(reqs)+len(packets)<=700 and prior_tokens+planned_tokens<=15000000,"train_admitted":False,"whole_corpus_denominator_verified":False}
 if not pre["feasible"]:raise SystemExit("budget_preflight_failed")
 gates={"schema":"semantic-remaining-v6-pilot-gates-v1","gate":"PASS_PILOT_SCHEMA_AND_SOURCE_REVIEW","pilot_gate_sha256":sha(V5/"semantic-pilot-root-gate-v1.json"),"smaller_retry_root_review_sha256":sha(R5/"root-source-review-v1.json"),"retry_wire_actual_model":recovery["actual_wire_model"],"retry_dispositions":recovery["body_dispositions"],"train_admitted":False}
 inputs=[V2/"semantic-review-packets.jsonl",V2/"body-verdicts.jsonl",V2/"coverage-summary.json",V2/"prompt.json",V3/"body-verdicts.jsonl",V3/"coverage-summary.json",V5/"manifest-v1.json",V5/"attempts.jsonl",V5/"semantic-pilot-root-gate-v1.json",R5/"manifest-v1.json",R5/"attempt.json",R5/"root-source-review-v1.json",LED/"units.silver.jsonl",LED/"body-dispositions.jsonl"]
 input_hashes={str(p.relative_to(ROOT)):sha(p) for p in inputs};write_rows(O/"semantic-review-packets.jsonl",packets);write_rows(O/"completed-body-carryover.jsonl",[{"id":k,"revision":v,"train_admitted":False} for k,v in sorted(done.items())]);(O/"prompt.txt").write_text(prompt,encoding="utf-8");(O/"preflight.json").write_text(json.dumps(pre,ensure_ascii=False,indent=2),encoding="utf-8");(O/"input-hashes.json").write_text(json.dumps(input_hashes,ensure_ascii=False,indent=2),encoding="utf-8");(O/"semantic-pilot-root-gate-v1.json").write_text(json.dumps(gates,ensure_ascii=False,indent=2),encoding="utf-8")
 outs=["semantic-review-packets.jsonl","completed-body-carryover.jsonl","prompt.txt","preflight.json","input-hashes.json","semantic-pilot-root-gate-v1.json"]
 (O/"manifest-v1.json").write_text(json.dumps({"schema":"semantic-remaining-v6-manifest-v1","inputs":input_hashes,"outputs":{n:sha(O/n) for n in outs},"immutable_inputs_preserved":True,"train_admitted":False},ensure_ascii=False,indent=2),encoding="utf-8")
 print(json.dumps(pre,ensure_ascii=False))
if __name__=="__main__":main()
