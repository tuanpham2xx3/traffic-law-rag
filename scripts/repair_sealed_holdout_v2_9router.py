"""Fail-closed, pre-freeze repair of sealed holdout v2 audit failures."""
from __future__ import annotations
import argparse, hashlib, json, os, shutil, sys, tempfile
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence
import yaml
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path: sys.path.insert(0, str(REPO_ROOT))
from scripts.audit_sealed_holdout_v2_9router import PROMPTS, case_citation_ids, router_request
from scripts.audit_gold_v2_9router import active_router_key
from traffic_eval.holdout_v2.validation import HOLDOUT_V2_QUOTAS

EDITABLE_FIELDS = ("question", "expected_answer", "answerable", "clarification_fields", "covered_scenarios", "required_facts", "expected_citations")
DEFAULT_MODEL = "ag/gemini-3.1-pro-low"; CACHE_SCHEMA = "sealed-holdout-v2-repair-cache-v2"
REPAIR_PROMPT = """Repair using only supplied evidence and both audit reasons; no web or memory. Return repair with exactly question, expected_answer, answerable, clarification_fields, covered_scenarios, required_facts, expected_citations, or status unresolved. Each fact cites 1-3 directly supporting supplied chunks; citations are the exact minimal union."""
VERIFY_PROMPT = """Independently verify the repair using only supplied evidence. Check entailment including negation, legal scope, subject, vehicle, procedure, conditions, dates, exceptions, question/answer alignment, and each fact-citation pair. Return verdict pass|fail, scope_supported, answer_supported, facts [{fact_index,supported,citation_ids}], and reasons."""

@dataclass
class RepairResult: candidate: dict; report: dict

def canonical_hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def audit_case_hash(case: Mapping[str, Any]) -> str:
    """Hash format emitted by audit_sealed_holdout_v2_9router._case_sha256."""
    encoded = json.dumps(case, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def normalize_direct_repair(response: Mapping[str, Any]) -> Mapping[str, Any]:
    """Remove transport metadata and derive the required citation union."""
    if not set(EDITABLE_FIELDS).issubset(response):
        return response
    fixed = {field: deepcopy(response[field]) for field in EDITABLE_FIELDS}
    facts = fixed.get("required_facts")
    if isinstance(facts, list):
        fixed["expected_citations"] = list(dict.fromkeys(
            str(cid) for fact in facts if isinstance(fact, Mapping)
            for cid in (fact.get("supported_by") or [])
        ))
    return fixed


def _quarantine_cache(path: Path) -> None:
    """Move any readable-but-invalid cache record out of the active namespace."""
    target = path.with_suffix(path.suffix + ".invalid")
    counter = 1
    while target.exists():
        target = path.with_suffix(path.suffix + f".invalid.{counter}")
        counter += 1
    try:
        os.replace(path, target)
    except OSError:
        # A cache is disposable; a quarantine race must never block repair.
        pass

def _validate_candidate(payload: Mapping[str, Any]) -> list[dict]:
    if not isinstance(payload, Mapping) or not isinstance(payload.get("cases"), list): raise ValueError("candidate must contain cases")
    cases = payload["cases"]; ids = [str(c.get("id") or "") for c in cases]
    if len(cases) != 60 or len(set(ids)) != 60 or not all(ids): raise ValueError("candidate requires exactly 60 unique IDs")
    counts = {name: 0 for name in HOLDOUT_V2_QUOTAS}
    for case in cases:
        kind = str(case.get("question_type") or "")
        if kind not in counts: raise ValueError(f"unexpected question_type: {kind}")
        counts[kind] += 1
    if counts != HOLDOUT_V2_QUOTAS: raise ValueError("candidate quotas do not match sealed holdout v2")
    return cases

def validate_audit_coverage(cases: Sequence[Mapping[str, Any]], pass_1: Sequence[Mapping[str, Any]], pass_2: Sequence[Mapping[str, Any]], merged: Mapping[str, Any], *, model: str) -> dict[str, Mapping[str, Any]]:
    ids = [str(c["id"]) for c in cases]; by_case = {str(c["id"]): c for c in cases}; expected = set(ids); indexed = []
    for number, rows in ((1, pass_1), (2, pass_2)):
        if not isinstance(rows, Sequence) or len(rows) != 60: raise ValueError(f"audit pass {number} requires exactly 60 rows")
        result = {}; prompt_hash = hashlib.sha256(PROMPTS[number].encode()).hexdigest()
        for row in rows:
            cid = str(row.get("case_id") or "")
            if cid in result or cid not in expected: raise ValueError(f"audit pass {number} duplicate/stale ID")
            if (row.get("audit_pass") != number or row.get("model_id") != model or row.get("prompt_sha256") != prompt_hash
                    or row.get("case_sha256") != audit_case_hash(by_case[cid]) or row.get("verdict") not in {"pass","risk","fail"}
                    or not isinstance(row.get("reasons"), list) or any(not isinstance(x, str) for x in row["reasons"])):
                raise ValueError(f"audit pass {number} provenance/schema mismatch: {cid}")
            result[cid] = row
        if set(result) != expected: raise ValueError(f"audit pass {number} coverage mismatch")
        indexed.append(result)
    if not isinstance(merged, Mapping) or set(map(str, merged)) != expected: raise ValueError("merged audit coverage mismatch")
    for cid in ids:
        one, two, row = indexed[0][cid], indexed[1][cid], merged[cid]
        if (row.get("case_id") != cid or row.get("pass_1_verdict") != one["verdict"] or row.get("pass_2_verdict") != two["verdict"]
                or row.get("pass_1_reasons") != one["reasons"] or row.get("pass_2_reasons") != two["reasons"]): raise ValueError(f"merged audit mismatch: {cid}")
    return dict(merged)

def validate_repair(original: Mapping[str, Any], repair: Mapping[str, Any], evidence: Mapping[str, Any]) -> None:
    if set(repair) != set(EDITABLE_FIELDS): raise ValueError("repair must contain exactly editable fields")
    if not str(repair["question"]).strip() or not str(repair["expected_answer"]).strip() or not isinstance(repair["answerable"], bool): raise ValueError("invalid question/answer schema")
    facts, citations = repair["required_facts"], [str(x) for x in repair["expected_citations"]]
    if not isinstance(facts, list) or not facts or not citations or len(citations) != len(set(citations)): raise ValueError("facts and unique citations required")
    union = []
    for fact in facts:
        sources = [str(x) for x in fact.get("supported_by") or []] if isinstance(fact, Mapping) else []
        if not isinstance(fact, Mapping) or not str(fact.get("text") or "").strip() or not 1 <= len(sources) <= 3: raise ValueError("invalid fact citation mapping")
        if any(cid not in evidence for cid in sources): raise ValueError("citation outside supplied evidence")
        union.extend(sources)
    if list(dict.fromkeys(union)) != citations: raise ValueError("expected citations must equal minimal fact-source union")
    if original.get("question_type") == "insufficient_context" and not (repair["answerable"] is False and repair["clarification_fields"] and len(set(repair["covered_scenarios"])) >= 2): raise ValueError("invalid insufficient-context schema")

def validate_verification(repair: Mapping[str, Any], verification: Mapping[str, Any]) -> None:
    facts, rows = repair["required_facts"], verification.get("facts")
    verdict = verification.get("verdict")
    if verdict is None and verification.get("pass") is True:
        verdict = "pass"
    if (verdict != "pass" or verification.get("scope_supported") is not True or verification.get("answer_supported") is not True or not isinstance(rows, list) or len(rows) != len(facts)): raise ValueError("independent evidence verifier rejected repair")
    seen = set()
    for row in rows:
        index = row.get("fact_index")
        if not isinstance(index, int) or index in seen or not 0 <= index < len(facts) or row.get("supported") is not True: raise ValueError("invalid verifier fact result")
        if [str(x) for x in row.get("citation_ids") or []] != [str(x) for x in facts[index]["supported_by"]]: raise ValueError("verifier citation mapping mismatch")
        seen.add(index)

def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True); temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, prefix=path.name+".", suffix=".tmp", delete=False) as handle:
            temporary=Path(handle.name); handle.write(text); handle.flush(); os.fsync(handle.fileno())
        os.replace(temporary, path); temporary=None
        try: fd=os.open(path.parent, os.O_RDONLY); os.fsync(fd); os.close(fd)
        except OSError: pass
    finally:
        if temporary: temporary.unlink(missing_ok=True)

def atomic_write_json(path: Path, value: Any) -> None: _atomic_write(path, json.dumps(value, ensure_ascii=False, indent=2)+"\n")

def _cache_read(path: Path, provenance: Mapping[str, Any]) -> dict | None:
    if not path.is_file(): return None
    try: record=json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        _quarantine_cache(path); return None
    response = record.get("response") if isinstance(record, dict) else None
    valid = (isinstance(record, dict) and record.get("schema") == CACHE_SCHEMA
             and record.get("provenance") == provenance and isinstance(response, dict)
             and record.get("response_sha256") == canonical_hash(response))
    if not valid:
        _quarantine_cache(path)
        return None
    return response

def _request_cached(cache_dir: Path | None, kind: str, provenance: dict, requester: Callable[..., dict], *, prompt: str, payload: dict, model: str) -> dict:
    path = cache_dir/f"{canonical_hash({'kind':kind, **provenance})}.json" if cache_dir else None
    cached = _cache_read(path, provenance) if path else None
    if cached is not None: return cached
    response=requester(prompt=prompt,payload=payload,model=model)
    if not isinstance(response,dict): raise ValueError(f"{kind} response must be object")
    if path:
        path.parent.mkdir(parents=True,exist_ok=True)
        atomic_write_json(path,{"schema":CACHE_SCHEMA,"provenance":provenance,"response":response,
                                "response_sha256":canonical_hash(response)})
    return response

def repair_candidate(payload: Mapping[str, Any], audits: Mapping[str, Mapping[str, Any]], chunks: Mapping[str, Mapping[str, Any]], *, router: Callable[..., dict], verifier: Callable[..., dict], model: str, cache_dir: Path | None=None, round_number: int = 1) -> RepairResult:
    cases=_validate_candidate(payload); expected={str(c["id"]) for c in cases}
    if set(audits)!=expected: raise ValueError("missing or extra merged audits")
    candidate=deepcopy(payload); rows=[]; unresolved=[]
    for index, original in enumerate(cases):
        cid=str(original["id"]); audit=audits[cid]
        if audit["pass_1_verdict"]==audit["pass_2_verdict"]=="pass": continue
        evidence_ids=list(case_citation_ids(original)); missing=[x for x in evidence_ids if x not in chunks]
        if missing: raise ValueError(f"{cid}: missing evidence chunks")
        evidence={x:chunks[x] for x in evidence_ids}
        provenance={"case_sha256":canonical_hash(original),"audit_sha256":canonical_hash(audit),"prompt_sha256":hashlib.sha256(REPAIR_PROMPT.encode()).hexdigest(),"model":model,"round":round_number}
        response=_request_cached(cache_dir,"repair",provenance,router,prompt=REPAIR_PROMPT,payload={"case":original,"audit":audit,"evidence":list(evidence.values())},model=model)
        # The repair prompt asks the model to return the editable fields directly.
        # Accept the legacy {"repair": {...}} envelope too, but never infer fields.
        if isinstance(response.get("repair"), Mapping):
            fixed = response["repair"]
        elif isinstance(response, Mapping):
            fixed = normalize_direct_repair(response)
        else:
            fixed = response
        failure=None
        try:
            if not isinstance(fixed,Mapping): raise ValueError(str(response.get("status") or "unresolved"))
            validate_repair(original,fixed,evidence)
            vp={"repaired_case_sha256":canonical_hash(fixed),"evidence_sha256":canonical_hash(evidence),"prompt_sha256":hashlib.sha256(VERIFY_PROMPT.encode()).hexdigest(),"model":model,"round":round_number}
            verification=_request_cached(cache_dir,"verification",vp,verifier,prompt=VERIFY_PROMPT,payload={"original_case":original,"repair":fixed,"evidence":list(evidence.values())},model=model)
            validate_verification(fixed,verification)
            updated=deepcopy(original)
            for field in EDITABLE_FIELDS: updated[field]=deepcopy(fixed[field])
            candidate["cases"][index]=updated
        except ValueError as error: failure=str(error); unresolved.append(cid)
        rows.append({"case_id":cid,"before_sha256":canonical_hash(original),"after_sha256":canonical_hash(candidate["cases"][index]),"method":"9router+independent_verifier","audit_reasons":{"pass_1":audit["pass_1_reasons"],"pass_2":audit["pass_2_reasons"]},"repair_usage":response.get("usage") or {},"unresolved":failure})
    _validate_candidate(candidate)
    if {k:v for k,v in candidate.items() if k!="cases"}!={k:v for k,v in payload.items() if k!="cases"}: raise ValueError("top-level metadata changed")
    return RepairResult(candidate,{"flagged_count":len(rows),"repaired_count":len(rows)-len(unresolved),"unresolved":unresolved,"cases":rows,"next_command":"python scripts/audit_sealed_holdout_v2_9router.py --candidate <repaired.yaml> --chunks <chunks.jsonl> --out-dir <candidate-dir>"})

def publish_transaction(*,candidate_path:Path,candidate:Mapping[str,Any],report_path:Path,report:Mapping[str,Any],active_dir:Path,round_number:int,inject:Callable[[str],None]|None=None)->list[str]:
    inject=inject or (lambda _:None); archive=active_dir/"archive"/f"round-{round_number}"; names=("audit-pass-1.jsonl","audit-pass-2.jsonl","merged-risk.json","human-review.json","review.json")
    if archive.exists(): raise FileExistsError("round archive already exists")
    stage=Path(tempfile.mkdtemp(prefix=".repair-stage-",dir=active_dir)); backup=stage/"backup"; staged_archive=stage/"archive"; backup.mkdir(); staged_archive.mkdir()
    try:
        for path,label in ((candidate_path,"candidate"),(report_path,"report")):
            if path.exists(): shutil.copy2(path,backup/label)
        for name in names:
            source=active_dir/name
            if source.exists(): shutil.copy2(source,backup/name); shutil.copy2(source,staged_archive/name)
        inject("before_commit"); atomic_write_json(report_path,report); inject("after_report")
        _atomic_write(candidate_path,yaml.safe_dump(candidate,allow_unicode=True,sort_keys=False)); inject("after_candidate")
        archive.parent.mkdir(parents=True,exist_ok=True); os.replace(staged_archive,archive); inject("after_archive")
        for name in names: (active_dir/name).unlink(missing_ok=True)
        return [name for name in names if (archive/name).exists()]
    except Exception:
        if archive.exists():
            for item in archive.iterdir(): shutil.copy2(item,active_dir/item.name)
            shutil.rmtree(archive)
        for path,label in ((candidate_path,"candidate"),(report_path,"report")):
            saved=backup/label
            if saved.exists(): shutil.copy2(saved,path)
            else: path.unlink(missing_ok=True)
        raise
    finally: shutil.rmtree(stage,ignore_errors=True)

def _read_jsonl(path:Path)->list[dict]: return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

def resolve_router_key(router_db: Path) -> str:
    """Read the active 9Router key from the local DB without exposing it."""
    key = active_router_key(router_db)
    if not key:
        raise RuntimeError("active 9Router key is empty")
    return key

def main(argv:list[str]|None=None)->int:
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("candidate","audit-pass-1","audit-pass-2","merged-risk","chunks","out"): p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--round",type=int,required=True); p.add_argument("--model",default=DEFAULT_MODEL); p.add_argument("--router-db",type=Path,default=Path(r"C:\Users\phamt\AppData\Roaming\9router\db\data.sqlite")); p.add_argument("--cache-dir",type=Path); p.add_argument("--failure-diagnostics",type=Path); p.add_argument("--retries",type=int,default=2); a=p.parse_args(argv)
    if a.round<1: raise ValueError("--round must be positive")
    payload=yaml.safe_load(a.candidate.read_text(encoding="utf-8")); cases=_validate_candidate(payload); merged=json.loads(a.merged_risk.read_text(encoding="utf-8"))
    audits=validate_audit_coverage(cases,_read_jsonl(a.audit_pass_1),_read_jsonl(a.audit_pass_2),merged,model=a.model); chunks={str(x["chunk_id"]):x for x in _read_jsonl(a.chunks)}; key=resolve_router_key(a.router_db); requester=lambda **kw:router_request(retries=a.retries,key=key,**kw)
    result=repair_candidate(payload,audits,chunks,router=requester,verifier=requester,model=a.model,cache_dir=a.cache_dir or a.out.parent/"repair-cache",round_number=a.round); result.report["round"]=a.round
    if result.report["unresolved"]: atomic_write_json(a.failure_diagnostics or a.out.parent/f"repair-round-{a.round}-failed.json",result.report); return 2
    result.report["archived"]=publish_transaction(candidate_path=a.out,candidate=result.candidate,report_path=a.out.with_suffix(".repair-report.json"),report=result.report,active_dir=a.out.parent,round_number=a.round); return 0
if __name__=="__main__": raise SystemExit(main())
