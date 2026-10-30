"""Prepare the remaining source-relative semantic review; no provider calls."""
import hashlib,json
from pathlib import Path
ROOT=Path.cwd(); O=ROOT/"reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v5"; BUD=ROOT/"reports/question-pool-semantic-review-v1"
V2=ROOT/"reports/question-pool-source-coverage-risk-closure-v1/semantic-smaller-v2"; V3=ROOT/"reports/question-pool-source-coverage-risk-closure-v1/semantic-retry3-v3"; V4=ROOT/"reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v4"; REC=ROOT/"reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v4-retry1"; LED=ROOT/"reports/question-pool-coverage-receipt-ledger-v1"
def sha_b(b):return hashlib.sha256(b).hexdigest()
def sha(p):return sha_b(Path(p).read_bytes())
def read(p):return json.loads(Path(p).read_text(encoding="utf-8-sig"))
def rows(p):return [json.loads(x) for x in Path(p).read_text(encoding="utf-8-sig").splitlines() if x.strip()]
def write_rows(p,x):Path(p).write_text("".join(json.dumps(y,ensure_ascii=False)+"\n" for y in x),encoding="utf-8")
def main():
    if O.exists() and any(p.name not in {"prepare.py","run.py","verify.py","__pycache__"} for p in O.iterdir()):raise SystemExit("immutable_revision_already_exists")
    O.mkdir(parents=True,exist_ok=True)
    all_bodies=[b for p in rows(V4/"semantic-review-packets.jsonl") for b in p["bodies"]]
    if len(all_bodies)!=546 or len({b["id"] for b in all_bodies})!=546:raise SystemExit("v4_scope_mismatch")
    complete={}
    for rev in (V2,V3):
        for x in rows(rev/"body-verdicts.jsonl"):
            if x.get("verdict_effective")=="complete_local" and x.get("schema_valid") is True:complete[x["id"]]=rev.name
    carry=read(REC/"semantic-pilot-root-gate-v1.json")
    if carry.get("gate")!="PASS_PILOT_SCHEMA_AND_SOURCE_REVIEW" or carry.get("request_id")!="api-599-e23f79aa3d5bf477":raise SystemExit("retry1_root_gate_missing")
    complete[carry["body_id"]]="semantic-remaining-v4-retry1"
    remaining=[b for b in all_bodies if b["id"] not in complete]
    if len(complete)!=10 or len(remaining)!=545:raise SystemExit("remaining_body_count_mismatch")
    prompt=read(V2/"prompt.json")["prompt"]
    groups=[remaining[:2]]+[remaining[i:i+6] for i in range(2,len(remaining),6)]
    packets=[]
    for i,bs in enumerate(groups):
        ser=json.dumps(bs,ensure_ascii=False)
        packets.append({"batch":i,"kind":"pilot_2_body" if i==0 else "bulk_max_6_body","body_ids":[b["id"] for b in bs],"bodies":bs,"packet_sha256":sha_b(json.dumps(bs,ensure_ascii=False,sort_keys=True).encode()),"prompt_sha256":sha_b((prompt+ser).encode()),"reservation":len((prompt+ser).encode())+8024})
    if len(packets)!=92 or sum(len(p["bodies"]) for p in packets)!=545:raise SystemExit("batch_math_mismatch")
    reqs=[read(p) for p in BUD.rglob("*.request.json")];prior_t=sum(x["reservation"] for x in reqs);planned_t=sum(x["reservation"] for x in packets)
    pre={"revision":"semantic-remaining-v5","scope":"545 unreviewed bodies / 599 unreviewed units from bounded source-relative 92-family Silver","carryover_complete_bodies":10,"planned_bodies":545,"planned_units":sum(len(b["units"]) for b in remaining),"batches":len(packets),"pilot_bodies":2,"max_bulk_bodies":6,"prior_requests":len(reqs),"prior_reserved_tokens":prior_t,"planned_requests":len(packets),"planned_reserved_tokens":planned_t,"projected_requests":len(reqs)+len(packets),"projected_reserved_tokens":prior_t+planned_t,"retry_slots_reserved":700-len(reqs)-len(packets),"request_limit":700,"token_reservation_limit":15000000,"timeout_seconds":90,"actual_model_required":"gemini-3.8-flash-n","feasible":len(reqs)+len(packets)<=700 and prior_t+planned_t<=15000000,"train_admitted":False,"whole_corpus_denominator_verified":False}
    if not pre["feasible"]:raise SystemExit("budget_preflight_failed")
    input_paths=[V2/"semantic-review-packets.jsonl",V2/"body-verdicts.jsonl",V2/"coverage-summary.json",V2/"prompt.json",V3/"body-verdicts.jsonl",V3/"coverage-summary.json",V4/"semantic-review-packets.jsonl",V4/"attempts.jsonl",REC/"semantic-pilot-root-gate-v1.json",LED/"units.silver.jsonl",LED/"body-dispositions.jsonl"]
    inputs={str(p.relative_to(ROOT)):sha(p) for p in input_paths}
    write_rows(O/"semantic-review-packets.jsonl",packets);write_rows(O/"completed-body-carryover.jsonl",[{"id":k,"revision":v,"train_admitted":False} for k,v in sorted(complete.items())])
    (O/"prompt.txt").write_text(prompt,encoding="utf-8");(O/"preflight.json").write_text(json.dumps(pre,ensure_ascii=False,indent=2),encoding="utf-8");(O/"input-hashes.json").write_text(json.dumps(inputs,ensure_ascii=False,indent=2),encoding="utf-8")
    outs=["semantic-review-packets.jsonl","completed-body-carryover.jsonl","prompt.txt","preflight.json","input-hashes.json"]
    (O/"manifest-v1.json").write_text(json.dumps({"schema":"semantic-remaining-v5-manifest-v1","inputs":inputs,"outputs":{n:sha(O/n) for n in outs},"immutable_inputs_preserved":True,"train_admitted":False},ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(pre,ensure_ascii=False))
if __name__=="__main__":main()
