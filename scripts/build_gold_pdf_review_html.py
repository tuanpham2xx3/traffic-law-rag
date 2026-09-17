"""Build a local Gold review page with verified PDF page links."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
from pathlib import Path
from urllib.parse import quote

import yaml


DEFAULT_PDFS = Path("data/laws/workspace_v2/sources/pdfs")
DEFAULT_MANIFEST = Path("data/laws/workspace_v2/manifests/corpus_source_manifest.yaml")


def pdf_for_doc(doc_id: str, pdf_dir: Path) -> Path:
    name = doc_id
    if name.startswith("LAW-TTATGTDB-2024-P"):
        name = name.replace("-P1", "__phan1").replace("-P2", "__phan2")
    elif name.startswith("TT-13-2025-BCA-P"):
        name = name.replace("-P1", "__phan1").replace("-P2", "__phan2")
    return pdf_dir / f"{name}.pdf"


def pdf_href(output: Path, pdf_path: Path, page: int) -> str:
    relative = Path(os.path.relpath(pdf_path, output.parent)).as_posix()
    return quote(relative, safe="/-._~") + f"#page={page}"


def citation_payload(chunk_id: str, by_id: dict[str, dict], pdf_dir: Path, output: Path, pdf_map: dict[str, Path] | None = None) -> dict:
    chunk = by_id.get(chunk_id)
    if not chunk:
        return {"chunk_id": chunk_id, "error": "chunk_id_missing"}
    doc_id = str(chunk.get("doc_id") or "")
    pdf_path = (pdf_map or {}).get(doc_id) or pdf_for_doc(doc_id, pdf_dir)
    page = int(chunk.get("page_start") or 0)
    if not pdf_path.is_file():
        return {"chunk_id": chunk_id, "doc_id": doc_id, "error": "source_pdf_missing"}
    if page < 1:
        return {"chunk_id": chunk_id, "doc_id": doc_id, "error": "source_page_missing"}
    return {
        "chunk_id": chunk_id,
        "doc_id": doc_id,
        "title": str(chunk.get("title") or ""),
        "page_start": page,
        "page_end": int(chunk.get("page_end") or page),
        "href": pdf_href(output, pdf_path, page),
        "excerpt": str(chunk.get("text") or "")[:1400],
    }


def render_case(case: dict, by_id: dict[str, dict], pdf_dir: Path, output: Path, pdf_map: dict[str, Path] | None = None, audit: dict | None = None) -> str:
    case_id = str(case.get("id") or "")
    citations = list(dict.fromkeys(str(value) for value in (
        case.get("expected_citations") or case.get("relevant_chunk_ids") or []
    )))
    for fact in case.get("required_facts") or []:
        if isinstance(fact, dict):
            citations.extend(str(value) for value in fact.get("supported_by") or [])
    citations = list(dict.fromkeys(citations))
    citation_blocks = []
    for chunk_id in citations:
        source = citation_payload(chunk_id, by_id, pdf_dir, output, pdf_map)
        if source.get("error"):
            citation_blocks.append(f'<div class="source error">⚠ {html.escape(chunk_id)}: {source["error"]}</div>')
            continue
        link = html.escape(source["href"], quote=True)
        citation_blocks.append(
            '<div class="source"><div class="source-head">'
            f'<a href="{link}" target="_blank" rel="noopener">Mở PDF — trang {source["page_start"]} ↗</a>'
            f'<span>{html.escape(source["doc_id"])} · {html.escape(source["title"])}</span>'
            '</div>'
            f'<code>{html.escape(chunk_id)}</code><details><summary>Xem đoạn OCR</summary>'
            f'<pre>{html.escape(source["excerpt"])}</pre></details></div>'
        )
    facts = ''.join(
        f'<li>{html.escape(str(fact.get("text") or ""))}</li>'
        for fact in case.get("required_facts") or [] if isinstance(fact, dict)
    )
    audit = audit or {}
    audit_status = str(audit.get("verdict") or "not_audited")
    audit_note = str(audit.get("analysis") or "")
    auto_risk = audit_status not in {"pass", "not_audited"}
    audit_block = (
        f'<p class="audit {"error" if auto_risk else ""}">AI audit: {html.escape(audit_status)}'
        f'{" · " + html.escape(audit_note) if audit_note else ""}</p>'
    )
    return (
        f'<article class="case" data-id="{html.escape(case_id, quote=True)}" data-default="{"risk" if auto_risk else ""}">'
        f'<header><span class="id">{html.escape(case_id)}</span><span>{html.escape(str(case.get("status") or ""))} · {html.escape(str(case.get("domain") or ""))}</span></header>'
        f'<h2>{html.escape(str(case.get("question") or ""))}</h2>'
        f'<p class="answer">{html.escape(str(case.get("expected_answer") or ""))}</p>'
        f'<h3>Fact cần đúng</h3><ol>{facts or "<li>Không có — kiểm tra refusal</li>"}</ol>'
        f'{audit_block}<h3>Nguồn gốc · {len(citation_blocks)} citation</h3>{"".join(citation_blocks)}'
        '<div class="review"><label>Quyết định <select class="verdict">'
        '<option value="">Chưa duyệt</option><option value="approve">Đúng</option>'
        '<option value="risk">Cần kiểm tra</option><option value="reject">Sai</option></select></label>'
        '<label>Ghi chú <textarea class="note" rows="2" placeholder="Sai chỗ nào?"></textarea></label></div>'
        '</article>'
    )


def build_html(cases: list[dict], by_id: dict[str, dict], pdf_dir: Path, output: Path, pdf_map: dict[str, Path] | None = None, audits: dict[str, dict] | None = None) -> str:
    audits = audits or {}
    review_key = "gold_pdf_review_v1_" + hashlib.sha256(
        "|".join(str(case.get("id") or "") for case in cases).encode("utf-8")
    ).hexdigest()[:12]
    blocks = '\n'.join(render_case(case, by_id, pdf_dir, output, pdf_map, audits.get(str(case.get("id") or ""))) for case in cases)
    return f'''<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Duyệt Gold · PDF gốc</title><style>
:root{{font-family:system-ui,Segoe UI,sans-serif;color:#18302c;background:#f3f6f4}}*{{box-sizing:border-box}}body{{margin:0}}
.top{{position:sticky;top:0;background:#123c36;color:white;padding:14px 22px;z-index:2;display:flex;gap:14px;align-items:center;flex-wrap:wrap}}
.top strong{{font-size:18px}}button,select{{padding:8px 12px;border-radius:8px;border:1px solid #b5cbc4;background:white;cursor:pointer}}
button{{background:#bff1d8;color:#123c36;font-weight:700}}main{{max-width:1100px;margin:24px auto;padding:0 18px}}
.case{{background:white;border:1px solid #d6e4de;border-radius:14px;margin:18px 0;padding:22px;box-shadow:0 2px 8px #163e3310}}
.case header{{display:flex;gap:12px;justify-content:space-between;color:#667e74;font-size:13px}}.id{{font-family:monospace}}
h2{{font-size:20px;line-height:1.4}}h3{{font-size:14px;margin-top:22px}}.answer{{white-space:pre-wrap;background:#edf8f1;padding:14px;border-radius:9px;line-height:1.55}}
li{{margin:7px 0;line-height:1.5}}.source{{border-left:3px solid #6bbaa0;padding:8px 12px;margin:8px 0;background:#f8fbf9}}
.source.error{{border-color:#da8549;background:#fff2e8}}.source-head{{display:flex;gap:12px;flex-wrap:wrap;align-items:center}}
.audit{{background:#edf8f1;padding:10px;border-radius:8px}}.audit.error{{background:#fff0e7;color:#873d11;font-weight:600}}
.source a{{font-weight:700;color:#08745b}}.source span{{color:#52685d}}code{{display:block;overflow-wrap:anywhere;font-size:12px;margin-top:5px}}
details{{margin-top:6px}}pre{{white-space:pre-wrap;font:13px/1.5 system-ui;max-height:240px;overflow:auto}}
.review{{display:grid;grid-template-columns:180px 1fr;gap:14px;margin-top:18px;border-top:1px solid #ddd;padding-top:14px}}
label{{display:flex;flex-direction:column;gap:5px;font-size:13px}}textarea{{width:100%;padding:8px;border:1px solid #b5cbc4;border-radius:8px;font:inherit}}
@media(max-width:650px){{.review{{grid-template-columns:1fr}}}}
</style></head><body><div class="top"><strong>Duyệt Gold · PDF gốc</strong><span>{len(cases)} câu · mở PDF đúng trang · AI-generated là bản nháp, chưa xác nhận</span>
<select id="filter"><option value="all">Tất cả</option><option value="pending">Chưa duyệt</option><option value="risk">Cần kiểm tra</option><option value="reject">Sai</option></select>
<button id="export">Xuất decisions.json</button><span id="count"></span></div><main>{blocks}</main>
<script>
const cases=[...document.querySelectorAll('.case')];const key='{review_key}';let saved={{}};try{{saved=JSON.parse(localStorage.getItem(key)||'{{}}')}}catch{{}}
for(const card of cases){{const id=card.dataset.id;card.querySelector('.verdict').value=saved[id]?.verdict||card.dataset.default||'';card.querySelector('.note').value=saved[id]?.note||'';
for(const el of [card.querySelector('.verdict'),card.querySelector('.note')])el.addEventListener('change',()=>{{saved[id]={{verdict:card.querySelector('.verdict').value,note:card.querySelector('.note').value}};localStorage.setItem(key,JSON.stringify(saved));update()}})}}
function update(){{const f=document.querySelector('#filter').value;let visible=0,done=0;for(const card of cases){{const v=card.querySelector('.verdict').value;done+=!!v;card.hidden=f==='pending'?!!v:f==='all'?false:v!==f;if(!card.hidden)visible++}}document.querySelector('#count').textContent=`${{done}}/${{cases.length}} đã duyệt · ${{visible}} đang hiện`}}
document.querySelector('#filter').addEventListener('change',update);document.querySelector('#export').addEventListener('click',()=>{{const rows=cases.map(c=>({{id:c.dataset.id,verdict:c.querySelector('.verdict').value,note:c.querySelector('.note').value}}));const blob=new Blob([JSON.stringify({{schema_version:'gold-pdf-review-v1',decisions:rows}},null,2)],{{type:'application/json'}});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='gold-pdf-review-decisions.json';a.click();URL.revokeObjectURL(a.href)}});update();
</script></body></html>'''


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", required=True, type=Path)
    parser.add_argument("--chunks", required=True, type=Path)
    parser.add_argument("--pdf-dir", type=Path, default=DEFAULT_PDFS)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--audit-decisions", type=Path, action="append", default=[])
    parser.add_argument("--prior-human-verdict", choices=("approve", "risk", "reject"),
                        help="Only show cases with this prior human review verdict.")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    cases = (yaml.safe_load(args.gold.read_text(encoding="utf-8")) or {}).get("cases") or []
    if args.prior_human_verdict:
        cases = [case for case in cases
                 if case.get("prior_human_verdict") == args.prior_human_verdict]
    with args.chunks.open(encoding="utf-8") as handle:
        by_id = {str(row["chunk_id"]): row for line in handle if line.strip() for row in [json.loads(line)]}
    manifest = yaml.safe_load(args.manifest.read_text(encoding="utf-8")) or []
    workspace_root = args.manifest.parent.parent
    pdf_map = {str(item["doc_id"]): workspace_root / str(item["source_pdf"]) for item in manifest}
    audits = {}
    for decisions_path in args.audit_decisions:
        with decisions_path.open(encoding="utf-8") as handle:
            audits.update({str(row["id"]): row for line in handle if line.strip() for row in [json.loads(line)]})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(build_html(cases, by_id, args.pdf_dir, args.out, pdf_map, audits), encoding="utf-8")
    print(f"wrote {args.out} ({len(cases)} cases)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
