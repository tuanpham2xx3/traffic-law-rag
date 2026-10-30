"""Single 3-body recovery for api-601; preserves v5's timeout evidence."""
import hashlib,json
from pathlib import Path
ROOT=Path.cwd();V5=ROOT/"reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v6";O=ROOT/"reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v6-retry1";BUD=ROOT/"reports/question-pool-semantic-review-v1";RAW=BUD/"coverage-semantic-risk-v6-retry1/raw"
def read(p):return json.loads(Path(p).read_text(encoding="utf-8-sig"))
def rows(p):return [json.loads(x) for x in Path(p).read_text(encoding="utf-8-sig").splitlines() if x.strip()]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def hb(b):return hashlib.sha256(b).hexdigest()
def main():
 if O.exists() and any(p.name not in {"run.py","__pycache__"} for p in O.iterdir()):raise SystemExit("recovery_revision_exists")
 O.mkdir(parents=True,exist_ok=True);RAW.mkdir(parents=True,exist_ok=True)
 attempts=rows(V5/"attempts.jsonl");parent=[a for a in attempts if a.get("request_id")=="api-605-e6b700f3544465c9"]
 if len(parent)!=1 or parent[0].get("ok") is not False:raise SystemExit("parent_timeout_receipt_not_verified")
 packets=rows(V5/"semantic-review-packets.jsonl");source=next(p for p in packets if p["batch"]==2);bodies=source["bodies"][:3];prefix=(V5/"prompt.txt").read_text(encoding="utf-8");prompt=prefix+json.dumps(bodies,ensure_ascii=False)
 packet={"batch":0,"kind":"single_smaller_retry_3_body","parent_request":"api-605-e6b700f3544465c9","body_ids":[b["id"] for b in bodies],"bodies":bodies,"packet_sha256":hb(json.dumps(bodies,ensure_ascii=False,sort_keys=True).encode()),"prompt_sha256":hb(prompt.encode())}
 reqs=[read(p) for p in BUD.rglob("*.request.json")]; pre={"prior_requests":len(reqs),"prior_reserved_tokens":sum(r["reservation"] for r in reqs),"planned_requests":1,"planned_reservation":len(prompt.encode())+8024,"projected_requests":len(reqs)+1,"projected_reservation":sum(r["reservation"] for r in reqs)+len(prompt.encode())+8024,"request_limit":700,"token_limit":15000000,"timeout_seconds":90,"retry_once_smaller":True,"feasible":len(reqs)+1<=700 and sum(r["reservation"] for r in reqs)+len(prompt.encode())+8024<=15000000}
 if not pre["feasible"]:raise SystemExit("retry_preflight_not_feasible")
 (O/"packet.json").write_text(json.dumps(packet,ensure_ascii=False,indent=2),encoding="utf-8");(O/"preflight.json").write_text(json.dumps(pre,ensure_ascii=False,indent=2),encoding="utf-8")
 (O/"manifest-v1.json").write_text(json.dumps({"schema":"semantic-remaining-v6-retry1-manifest-v1","parent_v5_manifest_sha256":sha(V5/"manifest-v1.json"),"parent_timeout_request_sha256":sha(RAW.parent.parent/"coverage-semantic-risk-v6/raw/api-605-e6b700f3544465c9.request.json"),"parent_timeout_raw_sha256":sha(RAW.parent.parent/"coverage-semantic-risk-v6/raw/api-605-e6b700f3544465c9.json"),"packet_sha256":hb(json.dumps(packet,ensure_ascii=False,sort_keys=True).encode()),"train_admitted":False},ensure_ascii=False,indent=2),encoding="utf-8")
 print(json.dumps(pre,ensure_ascii=False))
 from tools.data.question_pool_worker_route import load_config,make_client
 from tools.data.question_pool_gemini_repair_worker import provider_lock
 cfg=load_config()
 if cfg["model"]!="ag/gemini-3.8-flash-high" or "gemini-3.8-flash-n" not in cfg["actual_models"] or cfg["timeout_seconds"]!=90:raise RuntimeError("route_policy_mismatch")
 client=make_client(RAW,BUD,{"request_limit":700,"token_reservation_limit":15000000,"authorization":"One smaller retry after api-601 90s no-wire; cumulative request/token history retained."})
 with provider_lock(BUD):result,name=client.request(prompt)
 rp=RAW/(name+".json");wp=RAW/(name+".wire.json");entry={"request_id":name,"parent_request":"api-605-e6b700f3544465c9","ok":result.get("ok") is True,"actual_model":result.get("actual_model"),"error":result.get("error"),"raw":str(rp),"raw_sha256":sha(rp),"wire_present":wp.exists(),"packet_sha256":packet["packet_sha256"],"prompt_sha256":packet["prompt_sha256"],"train_admitted":False}
 (O/"attempt.json").write_text(json.dumps(entry,ensure_ascii=False,indent=2),encoding="utf-8");print(json.dumps(entry,ensure_ascii=False))
 if not entry["ok"]:raise SystemExit("STOP_NOT_MET_PROVIDER_LATENCY; no further automatic retry")
if __name__=="__main__":main()
