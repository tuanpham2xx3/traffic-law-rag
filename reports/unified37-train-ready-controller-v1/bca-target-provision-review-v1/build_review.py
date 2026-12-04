from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from tools.data.unified37_bca_quote_rebind import key_offsets

SOURCE_INDEX=ROOT/"data/laws/unified37/v1/sources.jsonl"
PRIOR=ROOT/"data/laws/unified37/v1/relationships/current-bindings-v1/bindings.jsonl"
QUEUE=ROOT/"reports/unified37-train-ready-controller-v1/bca-target-quote-audit-v1/target-bindings.jsonl"


def sha(data): return hashlib.sha256(data).hexdigest()
def rows(path): return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def pages_for(text,start,end):
    markers=[(m.end(),int(m[1])) for m in re.finditer(r"<!--\s*tc_page:\s*(\d+)[^>]*-->",text)]
    pages={n for at,n in markers if start<at<end}
    prior=[n for at,n in markers if at<=start]
    if prior: pages.add(prior[-1])
    return sorted(pages)


def witness(source,text,start,end,scope):
    raw=text[start:end]
    return {"source_id":source["source_id"],"instrument_id":source["instrument_id"],"markdown_path":"data/laws/unified37/v1/"+source["markdown_path"],"markdown_sha256":source["markdown_sha256"],"scope":scope,"character_start":start,"character_end":end,"raw_quote":raw,"raw_quote_sha256":sha(raw.encode()),"physical_pages_from_selected_markdown":pages_for(text,start,end),"pdf_bindings":source["pdf_bindings"],"edition":"selected_original_source; no silent consolidation"}


def article_scope(text,number):
    headings=list(re.finditer(r"(?m)^\s*(?:#{1,6}\s*)?Điều\s+(\d+[a-z]?)\.\s",text))
    selected=[(i,h) for i,h in enumerate(headings) if h[1]==number]
    if len(selected)!=1: return None, [h[1] for h in headings]
    i,h=selected[0]
    end=headings[i+1].start() if i+1<len(headings) else len(text)
    appendix=re.search(r"(?m)^Phụ lục\s+[IVXLCDM]+\s*$",text[h.start():end])
    if appendix: end=h.start()+appendix.start()
    return (h.start(),end),[x[1] for x in headings]


def nested_scope(text,start,end,clause,point):
    body=text[start:end]
    clauses=list(re.finditer(r"(?m)^(\d+)\.\s",body))
    selected=[(i,c) for i,c in enumerate(clauses) if c[1]==clause]
    if len(selected)!=1: return None, [c[1] for c in clauses]
    i,c=selected[0]; cstart=start+c.start(); cend=start+(clauses[i+1].start() if i+1<len(clauses) else len(body))
    if not point: return (cstart,cend),[c[1] for c in clauses]
    points=list(re.finditer(r"(?m)^([a-zđ])\)\s",text[cstart:cend]))
    matches=[(j,p) for j,p in enumerate(points) if p[1]==point]
    if len(matches)!=1:return None,[p[1] for p in points]
    j,p=matches[0]
    return (cstart+p.start(),cstart+(points[j+1].start() if j+1<len(points) else cend-cstart)),[p[1] for p in points]


def prepare():
    prior={r["edge_id"]:r for r in rows(PRIOR)}
    queue=[r for r in rows(QUEUE) if r["status"] in ("BLOCKED_TARGET_QUOTE_NOT_UNIQUE_IN_PINNED_TEXT","ADDITION_TARGET_PAYLOAD_BINDING_REQUIRED")]
    sources={r["instrument_id"]:r for r in rows(SOURCE_INDEX) if r["instrument_id"] in ("ND-151-2024","ND-184-2025")}
    inputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in (SOURCE_INDEX,PRIOR,QUEUE)}
    output=[]
    for row in queue:
        source=sources[row["target_doc"]]
        path=ROOT/"data/laws/unified37/v1"/source["markdown_path"]
        data=path.read_bytes(); assert sha(data)==source["markdown_sha256"]
        inputs[path.relative_to(ROOT).as_posix()]=sha(data)
        for pdf in source["pdf_bindings"]:
            pdfpath=ROOT/"data/laws/unified37/v1"/pdf["path"]
            assert sha(pdfpath.read_bytes())==pdf["sha256"]
            inputs[pdfpath.relative_to(ROOT).as_posix()]=pdf["sha256"]
        text=data.decode("utf-8"); target=row["target_provisions"][0]
        result={k:row[k] for k in ("edge_id","source_doc","source_provision","operation","target_doc","target_provisions")}
        result.update(prior_status=row["status"],reviewer="Codex /root/bca_remaining_review",provider_calls=0,evidence=[],target_edition_fully_reconciled=False,relation_closure_complete=False,train_admitted=False,appendix_table_fidelity_certified=False)
        if target.startswith("Phụ lục"):
            number=target.split()[-1]
            headings=list(re.finditer(r"(?m)^Phụ lục\s+([IVXLCDM]+)\s*$",text))
            selected=[(i,h) for i,h in enumerate(headings) if h[1]==number]
            assert len(selected)==1,(target,selected)
            i,h=selected[0]; start=h.start(); end=headings[i+1].start() if i+1<len(headings) else len(text)
            result["evidence"].append(witness(source,text,start,end,target))
            result.update(status="BOUND_ORIGINAL_APPENDIX_TARGET",reason="Original target appendix payload exists and is scoped by standalone appendix headings. Historical audit special status called this addition-required, but operation is replaces; no absence inference. Source replacement appendix/table fidelity remains a separate gate.")
        else:
            match=re.fullmatch(r"Điều(\d+[a-z]?)(?:/khoản(\d+))?(?:/điểm([a-zđ]))?",target)
            assert match,target
            article,clause,point=match.groups()
            scope,article_inventory=article_scope(text,article)
            result["original_article_inventory"]=article_inventory
            if scope is None:
                assert row["operation"]=="adds" and article[-1].isalpha()
                parent=article[:-1]
                scope,_=article_scope(text,parent); assert scope
                result["evidence"].append(witness(source,text,*scope,"complete predecessor Article"+parent))
                following,_=article_scope(text,str(int(parent)+1)); assert following
                result["evidence"].append(witness(source,text,following[0], min(following[1],text.find("\n",following[0]+2)+1),"next original Article heading"))
                result.update(status="ABSENT_ADDED_ARTICLE_IN_ORIGINAL_TARGET",reason="Complete original article-heading inventory plus predecessor/next-heading boundary confirms added article does not exist in the pinned original. This does not establish absence in every later as-amended edition.")
            elif clause:
                sub,inventory=nested_scope(text,*scope,clause,point)
                result["original_clause_or_point_inventory"]=inventory
                if sub is None:
                    assert row["operation"]=="adds",(target,inventory)
                    result["evidence"].append(witness(source,text,*scope,"complete original Article"+article))
                    result.update(status="ABSENT_ADDED_CLAUSE_IN_ORIGINAL_PARENT",reason="Complete original parent article was checked; clause inventory lacks this added number. Failed old quote matching is not used as absence proof. Later edition reconciliation remains pending.")
                else:
                    result["evidence"].append(witness(source,text,*sub,target))
                    result.update(status="BOUND_ORIGINAL_TARGET_PROVISION",reason="Exact original article/clause/point scope is present. A historical quote not matching this original is not evidence that the provision is missing.")
            else:
                result["evidence"].append(witness(source,text,*scope,target))
                result.update(status="BOUND_ORIGINAL_TARGET_PROVISION",reason="Complete original target article is present and hash/page-bound; historical quote mismatch is independent of existence.")
            historical=prior[row["edge_id"]]["target_quote"].get("quote")
            result["historical_target_quote"]=historical
            result["historical_target_quote_sha256"]=sha(historical.encode()) if historical else None
            result["historical_quote_availability"]="PRESENT" if historical else "NO_HISTORICAL_QUOTE; not a failed text search"
        output.append(result)
    assert len(output)==20
    return output,inputs


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--inspect",action="store_true");parser.add_argument("--render",action="store_true");args=parser.parse_args()
    output,inputs=prepare()
    if args.inspect:
        for row in output:
            print(row["edge_id"],row["target_provisions"],row["operation"],row["status"],[(e["scope"],e["physical_pages_from_selected_markdown"]) for e in row["evidence"]])
        return
    if args.render:
        import fitz
        selected={}
        for row in output:
            if "ABSENT_" not in row["status"]: continue
            e=row["evidence"][0]; pdf=e["pdf_bindings"][0]
            selected.setdefault(pdf["path"],set()).update(e["physical_pages_from_selected_markdown"][-2:])
        visual=HERE/"visual";visual.mkdir(exist_ok=True)
        for path,pages in selected.items():
            doc=fitz.open(ROOT/"data/laws/unified37/v1"/path)
            for page in sorted(pages):doc[page-1].get_pixmap(matrix=fitz.Matrix(1.6,1.6)).save(visual/f"ND-151-2024-p{page}.png")
        print("Rendered original-target absence boundary pages")
        return
    raise SystemExit("Inspect exact target scopes and visual absence boundaries before writing review")


if __name__=="__main__":main()
