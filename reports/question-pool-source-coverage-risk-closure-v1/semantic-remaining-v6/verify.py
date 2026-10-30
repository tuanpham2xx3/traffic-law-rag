"""Read-only integrity/schema replay for semantic-remaining-v4 receipts."""
import hashlib, json, sys
from collections import Counter
from pathlib import Path

ROOT = Path.cwd()
O = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v6"
RAW = ROOT / "reports/question-pool-semantic-review-v1/coverage-semantic-risk-v6/raw"

def read(p): return json.loads(Path(p).read_text(encoding="utf-8-sig"))
def rows(p): return [json.loads(x) for x in Path(p).read_text(encoding="utf-8-sig").splitlines() if x.strip()]
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def hbytes(b): return hashlib.sha256(b).hexdigest()
def dump_rows(p, values): Path(p).write_text("".join(json.dumps(v, ensure_ascii=False, sort_keys=True)+"\n" for v in values), encoding="utf-8")

packets = rows(O / "semantic-review-packets.jsonl")
by_batch = {p["batch"]: p for p in packets}
attempts_path = O / "attempts.jsonl"
attempts = rows(attempts_path) if attempts_path.exists() else []
units_out, bodies_out, errors = [], [], []
for p in packets:
    for b in p["bodies"]:
        if hbytes(b.get("body", "").encode()) != b.get("body_sha256"):
            errors.append({"batch":p["batch"],"issues":["source_body_hash:"+str(b.get("id"))]})
for a in attempts:
    p = by_batch.get(a.get("batch")); issues=[]
    if p is None: errors.append({"batch":a.get("batch"),"issues":["unknown_batch"]}); continue
    raw_path=Path(a["raw"]); raw=read(raw_path) if raw_path.exists() else {}
    wire_path=raw_path.with_suffix(".wire.json"); wire=read(wire_path) if wire_path.exists() else {}
    req_path=raw_path.with_suffix(".request.json"); req=read(req_path) if req_path.exists() else {}
    if not raw_path.exists() or sha(raw_path)!=a.get("raw_sha256"): issues.append("raw_hash")
    if a.get("packet_sha256")!=p["packet_sha256"]: issues.append("packet_hash_receipt")
    if a.get("prompt_sha256")!=p["prompt_sha256"]: issues.append("prompt_hash_receipt")
    if req.get("prompt_sha256")!=p["prompt_sha256"] or hbytes(req.get("prompt","").encode())!=p["prompt_sha256"]: issues.append("request_prompt_hash")
    if hbytes(json.dumps(p["bodies"],ensure_ascii=False,sort_keys=True).encode())!=p["packet_sha256"]: issues.append("packet_payload_hash")
    if raw.get("ok") is not True or a.get("ok") is not True: issues.append("response_not_ok")
    choices=wire.get("choices",[])
    if wire.get("model")!="gemini-3.8-flash-n" or len(choices)!=1 or choices[0].get("finish_reason")!="stop": issues.append("wire_identity_or_completion")
    response=raw.get("response")
    if not isinstance(response,dict): response={}; issues.append("missing_json_response")
    expected_units={u["id"]:(b,u) for b in p["bodies"] for u in b["units"]}
    expected_bodies={b["id"]:b for b in p["bodies"]}
    us=response.get("units",[]); bs=response.get("bodies",[])
    if not isinstance(us,list) or Counter(x.get("id") for x in us if isinstance(x,dict))!=Counter(expected_units.keys()): issues.append("unit_ids")
    if not isinstance(bs,list) or Counter(x.get("id") for x in bs if isinstance(x,dict))!=Counter(expected_bodies.keys()): issues.append("body_ids")
    for u in us if isinstance(us,list) else []:
        if not isinstance(u,dict) or u.get("id") not in expected_units: continue
        b,_=expected_units[u["id"]]
        valid=bool(u.get("reason")) and u.get("verdict") in {"supported","unsupported","unresolved","exclude_non_normative","exclude_nonroad"}
        valid=valid and all(type(u.get(k)) is bool for k in ["actor_scope","polarity_conditions_numbers","enumeration_scope","road_domain"])
        if u.get("verdict")=="supported":
            valid=valid and bool(u.get("evidence")) and u["evidence"] in b["body"] and all(u.get(k) is True for k in ["actor_scope","polarity_conditions_numbers","enumeration_scope","road_domain"])
        if not valid: issues.append("invalid_unit:"+str(u.get("id")))
    for b in bs if isinstance(bs,list) else []:
        if not isinstance(b,dict) or b.get("verdict") not in {"complete_local","gap","excluded_locator","excluded_dependency","excluded_non_normative","unresolved"} or not b.get("reason"):
            issues.append("invalid_body:"+str(b.get("id") if isinstance(b,dict) else "not_object"))
    valid_receipt=not issues
    if issues: errors.append({"batch":a.get("batch"),"issues":issues})
    for u in us if isinstance(us,list) else []:
        if isinstance(u,dict): units_out.append({**u,"batch":a["batch"],"schema_valid":valid_receipt,"verdict_effective":u.get("verdict") if valid_receipt else "unresolved_receipt_invalid","raw":str(raw_path.relative_to(ROOT)),"raw_sha256":a.get("raw_sha256"),"packet_sha256":p["packet_sha256"],"reviewer":"9router/ag-gemini-3.8-flash-high; wire=gemini-3.8-flash-n","train_admitted":False})
    for b in bs if isinstance(bs,list) else []:
        if isinstance(b,dict): bodies_out.append({**b,"batch":a["batch"],"schema_valid":valid_receipt,"verdict_effective":b.get("verdict") if valid_receipt else "unresolved_receipt_invalid","reviewer":"9router/ag-gemini-3.8-flash-high; wire=gemini-3.8-flash-n","train_admitted":False})

seen_u={u.get("id") for u in units_out}; seen_b={b.get("id") for b in bodies_out}
for p in packets:
    for b in p["bodies"]:
        if b["id"] not in seen_b: bodies_out.append({"id":b["id"],"verdict_effective":"unreviewed_blocked","train_admitted":False})
        for u in b["units"]:
            if u["id"] not in seen_u: units_out.append({"id":u["id"],"verdict_effective":"unreviewed_blocked","train_admitted":False})
dump_rows(O/"unit-verdicts.jsonl",units_out); dump_rows(O/"body-verdicts.jsonl",bodies_out)
summary={"attempts":len(attempts),"planned_calls":len(packets),"remaining_units":len(units_out),"remaining_bodies":len(bodies_out),"unit_verdicts":dict(Counter(x.get("verdict_effective") for x in units_out)),"body_verdicts":dict(Counter(x.get("verdict_effective") for x in bodies_out)),"errors":errors,"all_input_bodies_semantically_reviewed":len(attempts)==len(packets) and not errors,"bounded_92_families_only":True,"whole_corpus_denominator_verified":False,"train_admitted":False,"gate":"PASS_BOUNDED_REMAINING_SEMANTIC_REVIEW_WITH_GAPS" if len(attempts)==len(packets) and not errors else "BLOCKED_PENDING_OR_INVALID_SEMANTIC_RECEIPTS"}
(O/"coverage-summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(summary,ensure_ascii=False))
