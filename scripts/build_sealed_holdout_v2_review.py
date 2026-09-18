"""Build a standalone, offline review page and deterministic human-review queue."""
from __future__ import annotations
import argparse, hashlib, html, json, math, random, re, sys
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts.audit_sealed_holdout_v2_9router import case_citation_ids, merge_audits, _unique_case_ids

def _escape_text(value) -> str:
    """Escape untrusted content and remove source-only end-of-line whitespace."""
    return html.escape(re.sub(r"[ \t]+(?=\r?\n)", "", str(value)))

def resolve_pdf_paths(pdf_dir: Path, doc_ids: set[str]) -> dict[str, str]:
    result = {}
    for doc_id in sorted(doc_ids):
        part = re.fullmatch(r"(.+)-P([1-9][0-9]*)", doc_id)
        path = pdf_dir / (f"{part.group(1)}__phan{part.group(2)}.pdf" if part else f"{doc_id}.pdf")
        if not path.is_file(): raise ValueError(f"PDF mapping missing for {doc_id}: {path}")
        result[doc_id] = path.resolve().as_uri()
    return result

def load_review_inputs(candidate: Path, audit_1: Path, audit_2: Path):
    cases = yaml.safe_load(candidate.read_text(encoding="utf-8"))["cases"]
    case_ids, passes = _unique_case_ids(cases), []
    for number, path in ((1, audit_1), (2, audit_2)):
        rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
        ids = [str(x.get("case_id") or "") for x in rows]
        if len(ids) != len(set(ids)): raise ValueError(f"duplicate audit rows in pass {number}")
        if set(ids) != set(case_ids): raise ValueError(f"audit coverage mismatch in pass {number}")
        if any(x.get("audit_pass") != number or x.get("verdict") not in {"pass","risk","fail"} or not isinstance(x.get("reasons"), list) or any(not isinstance(r, str) for r in x["reasons"]) for x in rows):
            raise ValueError(f"invalid audit row schema in pass {number}")
        passes.append({x["case_id"]: x for x in rows})
    return cases, merge_audits(case_ids, *passes)

def build_review_queue(merged: dict, *, seed: int = 20260918) -> tuple[str, ...]:
    if any(not isinstance(x, dict) or x.get("case_id", cid) != cid or x.get("pass_1_verdict") not in {"pass","risk","fail"} or x.get("pass_2_verdict") not in {"pass","risk","fail"} for cid,x in merged.items()): raise ValueError("invalid merged audit schema")
    clean = [cid for cid,x in merged.items() if not x.get("needs_human_review")]
    flagged = {cid for cid,x in merged.items() if x.get("needs_human_review")}
    count = math.ceil(len(merged) * .20)
    if len(clean) < count: raise ValueError(f"both-pass pool has {len(clean)} cases; {count} required for human sample")
    return tuple(sorted(flagged | set(random.Random(seed).sample(sorted(clean), count))))

def validate_decisions(decisions: list[dict], queue: list[str] | tuple[str, ...]) -> list[str]:
    errors, seen = [], set()
    for decision in decisions:
        cid = str(decision.get("case_id") or "")
        if not cid or cid in seen or cid not in queue: errors.append(f"{cid}:invalid_case_id")
        seen.add(cid); verdict = decision.get("verdict")
        if verdict not in {"approve","risk","edit","reject"} or not str(decision.get("note") or "").strip(): errors.append(f"{cid}:invalid_decision")
        if verdict == "edit" and (not isinstance(decision.get("corrected_fields"), dict) or not decision["corrected_fields"]): errors.append(f"{cid}:missing_correction")
    errors.extend(f"{cid}:decision_missing" for cid in set(queue)-seen)
    return sorted(errors)

def render_review_html(cases: list[dict], chunks: dict, merged: dict, queue, pdf_paths: dict[str, str]) -> str:
    required, cards = set(queue), []
    for case in cases:
        cid, audit = str(case["id"]), merged[str(case["id"])]
        kind = "flagged" if audit.get("needs_human_review") else ("sample" if cid in required else "optional")
        label = {"flagged":"Audit-flagged · required","sample":"Deterministic sample · required","optional":"Optional review"}[kind]
        sources=[]
        for chunk_id in case_citation_ids(case):
            chunk=chunks.get(str(chunk_id)) or {}; path=pdf_paths.get(str(chunk.get("doc_id") or "")); page=chunk.get("page_start")
            link=f'<a href="{html.escape(path,quote=True)}#page={int(page)}" target="_blank" rel="noopener noreferrer">Open PDF — page {int(page)} ↗</a>' if path and page else "PDF unavailable"
            sources.append(f'<div class="source">{link}<code>{html.escape(str(chunk_id))}</code><details><summary>View OCR excerpt</summary><pre>{_escape_text(chunk.get("text") or "MISSING EVIDENCE")}</pre></details></div>')
        facts="".join(f"<li>{html.escape(str(x.get('text') if isinstance(x,dict) else x))}</li>" for x in case.get("required_facts") or [])
        reasons=lambda n: html.escape("; ".join(map(str,audit.get(f"pass_{n}_reasons") or [])) or "No reasons")
        cards.append(f'''<article class="case {kind}" data-id="{html.escape(cid)}" data-required="{str(cid in required).lower()}" data-review-kind="{kind}"><header><span class="id">{html.escape(cid)}</span><span class="badge">{label}</span></header><h2>{_escape_text(case.get('question') or '')}</h2><p class="answer">{_escape_text(case.get('expected_answer') or '')}</p><h3>Required facts</h3><ol>{facts}</ol><div class="audits"><p><b>Pass 1 · {html.escape(str(audit.get('pass_1_verdict')))}</b> — {reasons(1)}</p><p><b>Pass 2 · {html.escape(str(audit.get('pass_2_verdict')))}</b> — {reasons(2)}</p></div><h3>Source evidence · {len(sources)} citation(s)</h3>{''.join(sources)}<div class="review"><label>Verdict<select class="verdict"><option value="">Pending</option><option value="approve">Approve</option><option value="risk">Risk</option><option value="reject">Reject</option><option value="edit">Edit</option></select></label><label>Note<textarea class="note" rows="2"></textarea></label><label class="correction-label">Corrected fields JSON (edit only)<textarea class="corrected" rows="3">{{}}</textarea></label></div></article>''')
    ids=json.dumps(list(queue),ensure_ascii=False).replace("<","\\u003c")
    fingerprint = hashlib.sha256(json.dumps(
        {"cases": cases, "required_ids": sorted(required)},
        ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")).hexdigest()[:16]
    template='''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Sealed holdout v2 review</title><style>
:root{font-family:system-ui,Segoe UI,sans-serif;color:#18302c;background:#f3f6f4}*{box-sizing:border-box}body{margin:0}.top{position:sticky;top:0;background:#123c36;color:white;padding:14px 22px;z-index:2;display:flex;gap:12px;align-items:center;flex-wrap:wrap}.top button,.top select{padding:8px 12px;border-radius:8px;border:1px solid #b5cbc4;background:white}.top button{background:#bff1d8;color:#123c36;font-weight:700}main{max-width:1100px;margin:24px auto;padding:0 18px}.notice{background:#fff8dc;border:1px solid #e3cc75;border-radius:10px;padding:12px}.case{background:white;border:1px solid #d6e4de;border-radius:14px;margin:18px 0;padding:22px;box-shadow:0 2px 8px #163e3310}.case header{display:flex;justify-content:space-between;color:#667e74;font-size:13px}.id{font-family:monospace}.badge{font-weight:700}.flagged .badge{color:#a33c18}h2{font-size:20px;line-height:1.4}h3{font-size:14px;margin-top:22px}.answer{white-space:pre-wrap;background:#edf8f1;padding:14px;border-radius:9px}.source{border-left:3px solid #6bbaa0;padding:8px 12px;margin:8px 0;background:#f8fbf9}.source a{font-weight:700;color:#08745b}code{display:block;overflow-wrap:anywhere;font-size:12px;margin-top:5px}pre{white-space:pre-wrap;font:13px/1.5 system-ui;max-height:240px;overflow:auto}.audits{background:#f4f6f5;border-radius:8px;padding:5px 12px}.review{display:grid;grid-template-columns:160px 1fr;gap:14px;margin-top:18px;border-top:1px solid #ddd;padding-top:14px}label{display:flex;flex-direction:column;gap:5px;font-size:13px}textarea,select{padding:8px;border:1px solid #b5cbc4;border-radius:8px;font:inherit}.correction-label{grid-column:1/-1}.case:not(.is-edit) .correction-label{display:none}.hidden{display:none}@media(max-width:650px){.review{grid-template-columns:1fr}}
</style></head><body><div class="top"><strong>Sealed holdout v2 · PDF review</strong><span>60 provisional cases · 31 required reviews</span><select id="filter"><option value="all">All</option><option value="pending">Pending</option><option value="flagged">Audit-flagged</option><option value="sample">Deterministic sample</option><option value="risk">Risk decision</option><option value="reject">Rejected</option></select><button id="export">Export decisions JSON</button><span id="count"></span></div><main><p class="notice">All 60 cases are visible. Required cases must be completed before export. Edits require independent contamination and structural revalidation; rejects must be excluded.</p>__CARDS__</main>
<script>const requiredIds=__IDS__,storagePrefix='sealed-holdout-v2-review:__FINGERPRINT__:';const cards=[...document.querySelectorAll('.case')],filter=document.getElementById('filter'),count=document.getElementById('count');function state(el){return {verdict:el.querySelector('.verdict').value,note:el.querySelector('.note').value,corrected_fields_text:el.querySelector('.corrected').value}}function decisionValidity(s){if(!s.verdict)return {valid:false,message:'Select a verdict'};if(!s.note.trim())return {valid:false,message:'Add a review note'};let corrected={};try{corrected=JSON.parse(s.corrected_fields_text||'{}')}catch(e){return {valid:false,message:'Corrected fields must be valid JSON'}}if(s.verdict==='edit'&&(!corrected||Array.isArray(corrected)||!Object.keys(corrected).length))return {valid:false,message:'Edit requires corrected_fields'};return {valid:true,corrected}}function save(el){localStorage.setItem(storagePrefix+el.dataset.id,JSON.stringify(state(el)));render()}function restore(el){try{const s=JSON.parse(localStorage.getItem(storagePrefix+el.dataset.id)||'null');if(s){el.querySelector('.verdict').value=s.verdict||'';el.querySelector('.note').value=s.note||'';el.querySelector('.corrected').value=s.corrected_fields_text||'{}'}}catch(e){}}function render(){let visible=0;cards.forEach(el=>{const v=el.querySelector('.verdict').value,m=filter.value;el.classList.toggle('is-edit',v==='edit');const show=m==='all'||(m==='pending'&&!v)||(m==='flagged'&&el.dataset.reviewKind==='flagged')||(m==='sample'&&el.dataset.reviewKind==='sample')||v===m;el.classList.toggle('hidden',!show);if(show)visible++});const done=cards.filter(el=>el.dataset.required==='true'&&decisionValidity(state(el)).valid).length,invalid=requiredIds.length-done;count.textContent=`${done}/${requiredIds.length} valid · ${invalid} invalid/incomplete · ${visible} shown`}cards.forEach(el=>{restore(el);el.querySelectorAll('select,textarea').forEach(input=>input.addEventListener('input',()=>save(el)))});filter.addEventListener('change',render);render();function exportDecisions(){let rows=[];for(const id of requiredIds){const el=cards.find(x=>x.dataset.id===id),s=state(el);const check=decisionValidity(s);if(!check.valid){alert(`${id}: ${check.message}. Required reviews are incomplete.`);return}rows.push({case_id:id,verdict:s.verdict,note:s.note,corrected_fields:check.corrected,requires_revalidation:s.verdict==='edit'})}const blob=new Blob([JSON.stringify(rows,null,2)],{type:'application/json'}),a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='review-decisions.json';a.click();URL.revokeObjectURL(a.href)}document.getElementById('export').addEventListener('click',exportDecisions);</script></body></html>'''
    return template.replace("__CARDS__","".join(cards)).replace("__IDS__",ids).replace("__FINGERPRINT__",fingerprint)

def main() -> None:
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("candidate","chunks","audit-1","audit-2","pdf-dir","out"): p.add_argument(f"--{name}",type=Path,required=True)
    p.add_argument("--seed",type=int,default=20260918); args=p.parse_args()
    cases,merged=load_review_inputs(args.candidate,args.audit_1,args.audit_2)
    chunks={str(x["chunk_id"]):x for line in args.chunks.read_text(encoding="utf-8").splitlines() if line.strip() for x in [json.loads(line)]}
    if any(cid not in chunks for case in cases for cid in case_citation_ids(case)): raise ValueError("citation missing from corpus")
    pdfs=resolve_pdf_paths(args.pdf_dir,{str(chunks[cid].get("doc_id") or "") for case in cases for cid in case_citation_ids(case)})
    queue=build_review_queue(merged,seed=args.seed); args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.with_name("review-sample-ids.json").write_text(json.dumps(queue,ensure_ascii=False,indent=2),encoding="utf-8")
    args.out.write_text(render_review_html(cases,chunks,merged,queue,pdfs),encoding="utf-8")

if __name__ == "__main__": main()
