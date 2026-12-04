from __future__ import annotations

import argparse
from collections import Counter
import difflib
import hashlib
import json
from pathlib import Path
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from tools.data.unified37_bca_quote_rebind import key_offsets

PRIOR = ROOT / "data/laws/unified37/v1/relationships/current-bindings-v1/bindings.jsonl"
QUEUE = ROOT / "reports/unified37-train-ready-controller-v1/bca-source-rebind-v1/bindings.jsonl"
SOURCES = ROOT / "data/laws/unified37/v1/sources.jsonl"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def prepare():
    selected = [r for r in rows(QUEUE) if r["status"] == "BLOCKED_NO_FORMAT_ONLY_MATCH"]
    prior = {r["edge_id"]: r for r in rows(PRIOR)}
    sources = {r["instrument_id"]: r for r in rows(SOURCES) if r["instrument_id"] in ("ND-184-2025", "ND-236-2026")}
    inputs = {str(p.relative_to(ROOT)).replace("\\", "/"): sha(p.read_bytes()) for p in (PRIOR, QUEUE, SOURCES)}
    output = []
    for row in selected:
        source = sources[row["source_doc"]]
        path = ROOT / "data/laws/unified37/v1" / source["markdown_path"]
        data = path.read_bytes()
        assert sha(data) == source["markdown_sha256"]
        inputs[path.relative_to(ROOT).as_posix()] = sha(data)
        text = data.decode("utf-8")
        article = re.match(r"Điều(\d+)", row["source_provision"])[1]
        headings = list(re.finditer(r"(?m)^\s*(?:#{1,6}\s*)?Điều\s+(\d+)\.", text))
        scopes = [(h.start(), headings[i+1].start() if i+1 < len(headings) else len(text)) for i,h in enumerate(headings) if h[1] == article]
        assert len(scopes) == 1, (row["edge_id"], scopes)
        start,end = scopes[0]
        excerpt = text[start:end]
        quote = prior[row["edge_id"]]["source_quote"]["quote"]
        left = key_offsets(quote)[0]
        right, offsets = key_offsets(excerpt)
        a = left.split(); b = right.split()
        matcher = difflib.SequenceMatcher(None,a,b,autojunk=False)
        blocks = [v for v in matcher.get_matching_blocks() if v.size]
        bstart = max(0, blocks[0].b - blocks[0].a)
        blast = min(len(b), blocks[-1].b + blocks[-1].size + len(a)-blocks[-1].a-blocks[-1].size)
        tok = list(re.finditer(r"\S+", right))
        cstart = offsets[tok[bstart].start()]
        cend = offsets[tok[blast-1].end()-1]+1
        candidate = excerpt[cstart:cend]
        ckey = key_offsets(candidate)[0]
        diff = [{"type": op,"historical":" ".join(a[x:y]),"current":" ".join(ckey.split()[u:v])} for op,x,y,u,v in difflib.SequenceMatcher(None,a,ckey.split(),autojunk=False).get_opcodes() if op != "equal"]
        previous_pages = [int(m[1]) for m in re.finditer(r"<!--\s*tc_page:\s*(\d+)[^>]*-->", text[:start+cstart])]
        pages = {int(m[1]) for m in re.finditer(r"<!--\s*tc_page:\s*(\d+)[^>]*-->", text[start+cstart:start+cend])}
        if previous_pages: pages.add(previous_pages[-1])
        assert text.count(candidate)==1
        output.append({"edge_id":row["edge_id"],"source_doc":row["source_doc"],"source_provision":row["source_provision"],"historical_quote":quote,"historical_quote_sha256":sha(quote.encode()),"source_id":source["source_id"],"source_path":path.relative_to(ROOT).as_posix(),"source_sha256":sha(data),"article":article,"article_character_start":start,"article_character_end":end,"article_context":excerpt,"article_context_sha256":sha(excerpt.encode()),"candidate_character_start":start+cstart,"candidate_character_end":start+cend,"current_candidate_quote":candidate,"current_candidate_sha256":sha(candidate.encode()),"physical_pages_from_selected_markdown":sorted(pages),"differences":diff,"unique_current_candidate_match":True,"candidate_only":True,"closure_complete":False,"train_admitted":False})
    return output,inputs


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--inspect",action="store_true"); parser.add_argument("--render",action="store_true"); args=parser.parse_args()
    output,inputs=prepare()
    if args.render:
        import fitz
        sources = {r["instrument_id"]:r for r in rows(SOURCES)}
        for instrument,pages in {"ND-184-2025":[35,36,45],"ND-236-2026":[5,7,8,12,13]}.items():
            source=sources[instrument]
            pdf=source["pdf_bindings"][0]
            path=ROOT/"data/laws/unified37/v1"/pdf["path"]
            assert sha(path.read_bytes())==pdf["sha256"]
            document=fitz.open(path)
            target=HERE/"visual"; target.mkdir(exist_ok=True)
            for page in pages:
                document[page-1].get_pixmap(matrix=fitz.Matrix(1.65,1.65)).save(target/f"{instrument}-p{page}.png")
        print("Rendered eight official source pages; no source modified")
        return
    if args.inspect:
        seen=set()
        for row in output:
            k=(row["source_doc"],row["source_provision"],row["historical_quote_sha256"])
            if k in seen: continue
            seen.add(k)
            print(row["edge_id"],row["source_doc"],row["source_provision"],row["physical_pages_from_selected_markdown"])
            print(json.dumps(row["differences"],ensure_ascii=False))
        return
    decisions={
        ("ND-184-2025","Điều27/khoản3"):("source_bound","Punctuation differs in list separators/end punctuation; words and legal scope match. PDF p45 confirms mixed historical/current punctuation errors; do not reuse either exact quote hash as official-fidelity evidence.",[45],"No substantive text replacement proposed; exact punctuation can be repaired in a new source revision if required."),
        ("ND-236-2026","Điều5"):("substantive_difference","Official PDF p5 reads kết nối and chi tiết; current Markdown reads kết nỗi and chỉ tiết. Source-current lexical OCR errors confirmed visually.",[5],"In a new source revision change kết nỗi→kết nối and chỉ tiết→chi tiết within this exact Article5 scope."),
        ("ND-236-2026","Điều8"):("substantive_difference","Official PDF p7 says cấp; current scoped Markdown has cập. This is a lexical OCR error, not a target-family/parser finding.",[7],"In a new source revision restore cấp in the exact mismatching phrase; preserve all other clause text."),
        ("ND-236-2026","Điều12"):("source_bound","Only terminal quote/full-stop decoration differs; full current counterpart uniquely occurs in Article12.",[],"Rebind exact current excerpt in a derivative; no substantive repair required."),
        ("ND-236-2026","Điều14"):("substantive_difference","Official PDF p13 says kể từ ngày; current Markdown says kế từ ngày. Lexical OCR error confirmed visually.",[13],"In a new source revision change kế từ ngày→kể từ ngày in Article14 clause2."),
        ("ND-236-2026","Điều3/khoản2"):("source_bound","khóa/khoá is orthographic placement of the same Vietnamese word, with no number, legal-point, unit or negation change.",[],"Rebind current exact excerpt; preserve raw historical quote."),
        ("ND-236-2026","Điều7/khoản1"):("source_bound","Only terminal quote/full-stop decoration differs; source counterpart uniquely occurs in Article7.",[],"Rebind current exact excerpt; no substantive repair required."),
        ("ND-236-2026","Điều9/khoản2"):("source_bound","Only terminal quote/full-stop decoration differs; source counterpart uniquely occurs in Article9.",[],"Rebind current exact excerpt; no substantive repair required."),
        ("ND-236-2026","Điều11/khoản1"):("substantive_difference","Official PDF p8 says lắp ráp; current Markdown says lắp rắp. hóa/hoá in the same quote is cosmetic. Lexical OCR error confirmed visually.",[8],"In a new source revision change lắp rắp→lắp ráp within Article11 clause1; no change for hóa/hoá."),
        ("ND-184-2025","Điều21/khoản2"):("structural_scope_mismatch","Standalone35 is the physical page35 running header, not operative clause content. Official PDF p35 confirms page header placement. Colon/semicolon and ending punctuation also differ.",[35,36],"New source revision must remove only the verified page35 running header from this clause; keep 35 in provenance/page locator. Do not change legal numbers by a generic number filter."),
        ("ND-184-2025","Điều21/khoản3"):("substantive_difference","Official PDF p36 says Sửa đổi, bổ sung; selected Markdown says Sửa đối, bổ sung. Lexical OCR error confirmed visually.",[36],"In a new source revision change Sửa đối→Sửa đổi in this exact heading."),
        ("ND-184-2025","Điều21/khoản5/điểmb"):("substantive_difference","Official PDF p36 lists điểm l, điểm m. Selected Markdown has điểm1, điểm m. Lowercase legal point l was OCR-read as digit1; exact glyph confirmed visually.",[36],"In a new source revision restore điểm l in this exact repeal list, then rebind/rejudge all16 atomic edges sharing the clause."),
    }
    for row in output:
        classification,reason,visual_pages,next_action=decisions[(row["source_doc"],row["source_provision"])]
        row.update(classification=classification,review_reason=reason,next_action=next_action,reviewer="Codex /root/bca_remaining_review",provider_calls=0,visual_evidence=[])
        source=next(s for s in rows(SOURCES) if s["instrument_id"]==row["source_doc"])
        pdf=source["pdf_bindings"][0]
        pdfpath=ROOT/"data/laws/unified37/v1"/pdf["path"]
        assert sha(pdfpath.read_bytes())==pdf["sha256"]
        inputs[pdfpath.relative_to(ROOT).as_posix()]=pdf["sha256"]
        for page in visual_pages:
            image=HERE/"visual"/f"{row['source_doc']}-p{page}.png"
            assert image.exists()
            row["visual_evidence"].append({"image_path":image.relative_to(ROOT).as_posix(),"image_sha256":sha(image.read_bytes()),"pdf_path":pdfpath.relative_to(ROOT).as_posix(),"pdf_sha256":pdf["sha256"],"physical_page":page,"render_method":"PyMuPDF1.27.2.3 scale1.65; visually reviewed by Codex /root/bca_remaining_review"})
    summary={"schema":"unified37-bca-content-review-v1","reviewer":"Codex /root/bca_remaining_review","provider_calls":0,"records_reviewed":len(output),"unique_quote_scopes":len({(r["source_doc"],r["source_provision"],r["historical_quote_sha256"]) for r in output}),"classification_counts":dict(Counter(r["classification"] for r in output)),"lexical_legal_point_or_header_affected_edges":sum(r["classification"]!="source_bound" for r in output),"source_mutated":False,"historical_mutated":False,"closure_complete":False,"train_admitted":0,"limitations":["source_bound means unique current scoped counterpart and reviewed cosmetic differences, not inherited quote exact-byte identity","Visual review covers the specific differing glyph/header scopes, not complete-PDF fidelity","No target canonical, legal effect, protected component, or TRAIN gate is certified"]}
    for name,data in (("reviews.jsonl","".join(json.dumps(r,ensure_ascii=False)+"\n" for r in output).encode()),("summary.json",(json.dumps(summary,ensure_ascii=False,indent=2)+"\n").encode())):
        target=HERE/name
        assert not target.exists(),"create-only review artifact"
        target.write_bytes(data)
    outputs={p.relative_to(HERE).as_posix():sha(p.read_bytes()) for p in HERE.rglob("*") if p.is_file() and p.name!="manifest.json"}
    (HERE/"manifest.json").write_bytes((json.dumps({"schema":"unified37-bca-content-review-manifest-v1","inputs":inputs,"outputs":outputs},ensure_ascii=False,indent=2)+"\n").encode())
    print(json.dumps(summary,ensure_ascii=False))


if __name__ == "__main__": main()
