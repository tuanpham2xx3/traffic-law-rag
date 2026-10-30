"""One smaller recovery attempt after v4's single 90s no-wire timeout."""
import hashlib,json,sys
from pathlib import Path
ROOT=Path.cwd(); V4=ROOT/"reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v4"
O=ROOT/"reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v4-retry1"
BUD=ROOT/"reports/question-pool-semantic-review-v1"; RAW=BUD/"coverage-semantic-risk-v4-retry1/raw"
def read(p):return json.loads(Path(p).read_text(encoding="utf-8-sig"))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def hb(b):return hashlib.sha256(b).hexdigest()
def main():
    if O.exists() and any(p.name not in {"run.py", "__pycache__"} for p in O.iterdir()):raise SystemExit("retry_revision_exists")
    O.mkdir(parents=True,exist_ok=True); RAW.mkdir(parents=True,exist_ok=True)
    v4=read(V4/"preflight.json"); v4attempts=(V4/"attempts.jsonl").read_text(encoding="utf-8-sig").splitlines()
    if len(v4attempts)!=1:raise SystemExit("expected_exactly_one_failed_pilot_request")
    attempt=json.loads(v4attempts[0])
    if attempt.get("request_id")!="api-598-70236af5933105e5" or attempt.get("ok") is not False:raise SystemExit("failed_pilot_receipt_mismatch")
    oldpackets=[json.loads(x) for x in (V4/"semantic-review-packets.jsonl").read_text(encoding="utf-8-sig").splitlines() if x.strip()]
    body=oldpackets[0]["bodies"][0]; prompt=(V4/"prompt.txt").read_text(encoding="utf-8")+json.dumps([body],ensure_ascii=False)
    packet={"batch":0,"kind":"single_body_retry_after_90s_no_wire","parent_failed_request":"api-598-70236af5933105e5","body_ids":[body["id"]],"bodies":[body],"packet_sha256":hb(json.dumps([body],ensure_ascii=False,sort_keys=True).encode()),"prompt_sha256":hb(prompt.encode()),"reservation":len(prompt.encode())+8024}
    (O/"prompt.txt").write_text((V4/"prompt.txt").read_text(encoding="utf-8"),encoding="utf-8")
    (O/"semantic-review-packets.jsonl").write_text(json.dumps(packet,ensure_ascii=False)+"\n",encoding="utf-8")
    # Fresh cumulative preflight after api-598; retain its original token reservation.
    reqs=[json.loads(p.read_text(encoding="utf-8-sig")) for p in BUD.rglob("*.request.json")]
    projected=len(reqs)+1; tokens=sum(x["reservation"] for x in reqs)+packet["reservation"]
    pre={"revision":"semantic-remaining-v4-retry1","parent_failed_request":attempt["request_id"],"prior_requests":len(reqs),"prior_reserved_tokens":sum(x["reservation"] for x in reqs),"planned_requests":1,"planned_reserved_tokens":packet["reservation"],"projected_requests":projected,"projected_reserved_tokens":tokens,"request_limit":700,"token_reservation_limit":15000000,"timeout_seconds":90,"smaller_payload_body_count":1,"feasible":projected<=700 and tokens<=15000000,"train_admitted":False}
    if not pre["feasible"]:raise SystemExit("recovery_preflight_not_feasible")
    (O/"preflight.json").write_text(json.dumps(pre,ensure_ascii=False,indent=2),encoding="utf-8")
    manifest={"schema":"semantic-remaining-v4-retry1-manifest-v1","parent_v4_manifest_sha256":sha(V4/"manifest-v1.json"),"failed_request_sha256":sha(RAW.parent.parent/"coverage-semantic-risk-v4/raw/api-598-70236af5933105e5.request.json"),"failed_raw_sha256":sha(RAW.parent.parent/"coverage-semantic-risk-v4/raw/api-598-70236af5933105e5.json"),"packet_sha256":hb(json.dumps(packet,ensure_ascii=False,sort_keys=True).encode()),"prompt_sha256":packet["prompt_sha256"],"train_admitted":False}
    (O/"manifest-v1.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(pre,ensure_ascii=False))
    from tools.data.question_pool_worker_route import load_config,make_client
    from tools.data.question_pool_gemini_repair_worker import provider_lock
    cfg=load_config()
    if cfg["model"]!="ag/gemini-3.8-flash-high" or "gemini-3.8-flash-n" not in cfg["actual_models"] or cfg["timeout_seconds"]!=90:raise RuntimeError("route_contract_mismatch")
    client=make_client(RAW,BUD,{"request_limit":700,"token_reservation_limit":15000000,"authorization":"Single smaller retry after no-wire timeout; cumulative history retained; no TRAIN."})
    with provider_lock(BUD): result,name=client.request(prompt)
    raw=RAW/(name+".json"); wire=RAW/(name+".wire.json")
    receipt={"request_id":name,"parent_failed_request":attempt["request_id"],"ok":result.get("ok") is True,"actual_model":result.get("actual_model"),"error":result.get("error"),"raw":str(raw),"raw_sha256":sha(raw),"wire_present":wire.exists(),"packet_sha256":packet["packet_sha256"],"prompt_sha256":packet["prompt_sha256"],"train_admitted":False}
    (O/"attempt.json").write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(receipt,ensure_ascii=False))
    if not receipt["ok"]:raise SystemExit("STOP_NOT_MET_PROVIDER_LATENCY; no further automatic retries")

if __name__=="__main__":main()
