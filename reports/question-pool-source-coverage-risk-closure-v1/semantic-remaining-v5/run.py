"""Serial, checkpointed Gemini semantic review. Calls only when explicitly invoked."""
import hashlib, json, sys, time
from pathlib import Path

ROOT=Path.cwd()
O=ROOT/"reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v5"
BUD=ROOT/"reports/question-pool-semantic-review-v1"
RAW=BUD/"coverage-semantic-risk-v5/raw"

def read(p): return json.loads(Path(p).read_text(encoding="utf-8-sig"))
def rows(p): return [json.loads(x) for x in Path(p).read_text(encoding="utf-8-sig").splitlines() if x.strip()]
def dump_rows(p, xs): Path(p).write_text("".join(json.dumps(x,ensure_ascii=False,sort_keys=True)+"\n" for x in xs),encoding="utf-8")
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def verify_preflight():
    manifest=read(O/"manifest-v1.json")
    for rel, expected in manifest["inputs"].items():
        if sha(ROOT/rel)!=expected: raise RuntimeError("pinned_input_changed:"+rel)
    for rel, expected in manifest["outputs"].items():
        if sha(O/rel)!=expected: raise RuntimeError("prepared_output_changed:"+rel)
    pre=read(O/"preflight.json")
    request_files=list(BUD.rglob("*.request.json"))
    attempts_path=O/"attempts.jsonl"
    attempts=rows(attempts_path) if attempts_path.exists() else []
    own_ids={a.get("request_id") for a in attempts}
    own_files={p.name.removesuffix(".request.json") for p in request_files if p.name.removesuffix(".request.json") in own_ids}
    prior_files=[p for p in request_files if p.name.removesuffix(".request.json") not in own_ids]
    prior=[read(p) for p in prior_files]
    own=[read(p) for p in request_files if p.name.removesuffix(".request.json") in own_ids]
    if len(prior)!=pre["prior_requests"] or sum(r["reservation"] for r in prior)!=pre["prior_reserved_tokens"]:
        raise RuntimeError("shared_prior_budget_changed_rebuild_preflight")
    if len(own)!=len(attempts) or len(own_files)!=len(attempts):
        raise RuntimeError("checkpoint_request_count_does_not_match_attempt_ledger")
    if len(request_files)>pre["request_limit"] or sum(r["reservation"] for r in prior+own)>pre["token_reservation_limit"]:
        raise RuntimeError("cumulative_budget_limit_reached")
    if not pre["feasible"] or pre["projected_requests"]>700 or pre["projected_reserved_tokens"]>15_000_000:
        raise RuntimeError("cumulative_preflight_not_feasible")
    from tools.data.question_pool_worker_route import load_config
    cfg=load_config()
    if cfg["model"]!="ag/gemini-3.8-flash-high" or "gemini-3.8-flash-n" not in cfg["actual_models"] or cfg["timeout_seconds"]!=90:
        raise RuntimeError("worker_route_does_not_match_pinned_policy")
    return pre,cfg

def main():
    mode=sys.argv[1] if len(sys.argv)>1 else ""
    if mode not in {"--pilot","--all"}: raise SystemExit("usage: run.py --pilot | --all")
    pre,cfg=verify_preflight()
    packets=rows(O/"semantic-review-packets.jsonl")
    attempts_path=O/"attempts.jsonl"
    attempts=rows(attempts_path) if attempts_path.exists() else []
    if mode=="--all":
        gate=O/"semantic-pilot-root-gate-v1.json"
        if not gate.exists() or read(gate).get("gate")!="PASS_PILOT_SCHEMA_AND_SOURCE_REVIEW":
            raise RuntimeError("root_semantic_pilot_gate_required_before_bulk")
    selected=[packets[0]] if mode=="--pilot" else packets[1:]
    done={a["batch"] for a in attempts if a.get("ok") is True}
    if mode=="--all": selected=[p for p in selected if p["batch"] not in done]
    if mode=="--pilot" and 0 in done: raise RuntimeError("pilot_already_checkpointed")
    from tools.data.question_pool_worker_route import make_client
    from tools.data.question_pool_gemini_repair_worker import provider_lock
    client=make_client(RAW,BUD,{"request_limit":700,"token_reservation_limit":15_000_000,"authorization":"Risk-closure cap 700 cumulative, prior reservations retained; source-relative Silver only; no training."})
    prompt_prefix=(O/"prompt.txt").read_text(encoding="utf-8")
    for p in selected:
        prompt=prompt_prefix+json.dumps(p["bodies"],ensure_ascii=False)
        if hashlib.sha256(prompt.encode()).hexdigest()!=p["prompt_sha256"]:
            raise RuntimeError("prompt_hash_mismatch_before_send")
        # Persist/checkpoint one provider response before scheduling the next request.
        with provider_lock(BUD):
            result,name=client.request(prompt)
        raw_path=RAW/(name+".json")
        entry={"batch":p["batch"],"kind":p["kind"],"packet_sha256":p["packet_sha256"],"prompt_sha256":p["prompt_sha256"],"raw":str(raw_path),"raw_sha256":sha(raw_path),"request_id":name,"ok":result.get("ok") is True,"actual_model":result.get("actual_model"),"error":result.get("error")}
        attempts.append(entry);dump_rows(attempts_path,attempts)
        import subprocess
        checked=subprocess.run([sys.executable,str(O/"verify.py")],capture_output=True,text=True,encoding="utf-8")
        if checked.returncode: raise RuntimeError("checkpoint_verifier_failed:"+checked.stderr[:300])
        summary=read(O/"coverage-summary.json")
        print(json.dumps({"request_id":name,"batch":p["batch"],"ok":entry["ok"],"actual_model":entry["actual_model"],"errors":summary["errors"]},ensure_ascii=False),flush=True)
        if not entry["ok"] or summary["errors"]:
            raise RuntimeError("STOP_THIS_REVISION_ON_UNVERIFIED_OR_INVALID_RESPONSE; preserve reservation/raw/wire")
        if mode=="--pilot": break
        time.sleep(1.0)

if __name__=="__main__": main()
