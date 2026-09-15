"""Build a self-contained browser UI for the final OCR manual-review queue.

The generated HTML deliberately stays review-only: it embeds the queue and the
OCR page text, but never rewrites Markdown or the production corpus. Decisions
are kept in browser localStorage and can be exported as a JSON sidecar.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

import yaml


PAGE_MARKER = re.compile(
    r"(?m)^\s*<!--\s*tc_page:\s*(\d+)(?:\s+method:\s*([^>]+?))?\s*-->\s*$",
    re.IGNORECASE,
)

HIGH_RISK_TYPES = {"number_or_unit", "legal_marker", "mojibake"}
MEDIUM_RISK_TYPES = {"garbage_token", "layout_loss", "strange_character"}


def _jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not path.exists():
        return rows
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSONL at {path}:{line_no}: {exc}") from exc
        if isinstance(value, dict):
            rows.append(value)
    return rows


def _frontmatter_and_body(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---", 4)
    if end < 0:
        return {}, text
    raw = text[4:end]
    try:
        metadata = yaml.safe_load(raw) or {}
    except yaml.YAMLError:
        metadata = {}
    return (metadata if isinstance(metadata, dict) else {}), text[end + 4 :].lstrip("\r\n")


def _read_pages(path: Path) -> tuple[dict[str, Any], dict[int, dict[str, Any]]]:
    """Read page blocks while keeping the source marker method and metadata."""

    if not path.exists():
        return {}, {}
    metadata, body = _frontmatter_and_body(path.read_text(encoding="utf-8"))
    matches = list(PAGE_MARKER.finditer(body))
    pages: dict[int, dict[str, Any]] = {}
    if not matches:
        pages[1] = {"text": body.strip(), "method": metadata.get("extract_method", "unknown")}
        return metadata, pages
    for index, match in enumerate(matches):
        page = int(match.group(1))
        end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
        page_text = body[match.end() : end].strip()
        method = (match.group(2) or "unknown").strip()
        pages[page] = {"text": page_text, "method": method}
    return metadata, pages


def _normalise_source(value: str) -> str:
    return str(value or "").replace("\\", "/")


def _page_key(source_md: str, page: int) -> str:
    return f"{_normalise_source(source_md)}::p{page}"


def _context(text: str, original: str, issue_index: int) -> str:
    """Return a short context window, preferring the issue occurrence."""

    if not text:
        return ""
    needle = str(original or "").strip()
    if not needle:
        return text[:1800]
    positions: list[int] = []
    start = 0
    while True:
        found = text.find(needle, start)
        if found < 0:
            break
        positions.append(found)
        start = found + max(1, len(needle))
    pos = positions[min(max(issue_index, 0), len(positions) - 1)] if positions else text.find(needle)
    if pos < 0:
        return text[:1800]
    left = max(0, pos - 850)
    right = min(len(text), pos + max(len(needle), 80) + 850)
    prefix = "…" if left else ""
    suffix = "…" if right < len(text) else ""
    return prefix + text[left:right] + suffix


def _risk(issue_type: str) -> str:
    if issue_type in HIGH_RISK_TYPES:
        return "high"
    if issue_type in MEDIUM_RISK_TYPES:
        return "medium"
    return "low"


def _hash_id(row: dict[str, Any], index: int) -> str:
    stable = "|".join(
        [
            _normalise_source(str(row.get("source_md", ""))),
            str(row.get("page", "")),
            str(row.get("issue_index", "")),
            str(row.get("type", "")),
            str(row.get("original", "")),
            str(row.get("suggestion", "")),
        ]
    )
    # The row index is only a collision guard; in normal queue data the stable
    # fields above already identify an issue.
    return "ocr-" + hashlib.sha256(f"{stable}|{index}".encode("utf-8")).hexdigest()[:20]


def _relative_pdf_href(repo_root: Path, html_path: Path, source_md: Path, metadata: dict[str, Any], page: int) -> str:
    source_pdf = str(metadata.get("source_pdf") or "").strip()
    if not source_pdf:
        return ""
    source_pdf_path = Path(source_pdf.replace("\\", "/"))
    if not source_pdf_path.is_absolute():
        # source_pdf is workspace-relative (sources/pdfs/...). Deriving the
        # workspace from the document path also works if the script is called
        # from another checkout.
        workspace_root = source_md.parent.parent.parent
        source_pdf_path = workspace_root / source_pdf_path
    if not source_pdf_path.exists():
        candidate = repo_root / source_pdf
        if candidate.exists():
            source_pdf_path = candidate
    if not source_pdf_path.exists():
        return ""
    relative = os.path.relpath(source_pdf_path, html_path.parent).replace("\\", "/")
    # PDF viewers commonly honour #page=N. The link remains useful even when
    # a particular browser ignores the fragment.
    return f"{relative}#page={int(page)}"


def build_payload(repo_root: Path, queue_path: Path, manifest_path: Path, html_path: Path) -> dict[str, Any]:
    queue = _jsonl(queue_path)
    manifest: dict[str, Any] = {}
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    source_cache: dict[str, tuple[dict[str, Any], dict[int, dict[str, Any]]]] = {}
    pages: dict[str, dict[str, Any]] = {}
    issues: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for row_index, row in enumerate(queue):
        source_md = _normalise_source(str(row.get("source_md", "")))
        source_path = repo_root / Path(source_md)
        if source_md not in source_cache:
            source_cache[source_md] = _read_pages(source_path)
        metadata, source_pages = source_cache[source_md]
        page = int(row.get("page") or 0)
        key = _page_key(source_md, page)
        if key not in pages:
            page_info = source_pages.get(page, {"text": "", "method": "unknown"})
            pages[key] = {
                "source_md": source_md,
                "doc_id": str(row.get("doc_id") or metadata.get("doc_id") or ""),
                "page": page,
                "text": str(page_info.get("text") or ""),
                "method": str(page_info.get("method") or "unknown"),
                "title": str(metadata.get("title") or ""),
                "source_pdf": str(metadata.get("source_pdf") or ""),
                "pdf_href": _relative_pdf_href(repo_root, html_path, source_path, metadata, page),
            }
        issue_id = _hash_id(row, row_index)
        while issue_id in seen_ids:
            issue_id += "x"
        seen_ids.add(issue_id)
        page_text = str(pages[key].get("text") or "")
        issue_type = str(row.get("type") or "unknown")
        issues.append(
            {
                "id": issue_id,
                "doc_id": str(row.get("doc_id") or pages[key].get("doc_id") or ""),
                "page": page,
                "issue_index": int(row.get("issue_index") or 0),
                "source_md": source_md,
                "page_key": key,
                "folder": Path(source_md).parent.name or "unknown",
                "type": issue_type,
                "risk": _risk(issue_type),
                "original": str(row.get("original") or ""),
                "suggestion": str(row.get("suggestion") or ""),
                "confidence": row.get("confidence"),
                "source_support": str(row.get("source_support") or ""),
                "reason": str(row.get("reason") or ""),
                "queue_status": str(row.get("status") or ""),
                "context": _context(page_text, str(row.get("original") or ""), int(row.get("issue_index") or 0)),
            }
        )

    high_pages = len({issue["page_key"] for issue in issues if issue["risk"] == "high"})
    payload = {
        "schema_version": "ocr-review-html-v1",
        "generated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
        "queue_hash": hashlib.sha256(queue_path.read_bytes()).hexdigest() if queue_path.exists() else "",
        "manifest": {
            "schema_version": manifest.get("schema_version"),
            "source_files": manifest.get("source_files"),
            "pages": manifest.get("pages"),
            "review_queue": manifest.get("review_queue", len(issues)),
            "auto_applied_corrections": manifest.get("auto_applied_corrections", 0),
            "output_root": manifest.get("output_root"),
        },
        "stats": {
            "issues": len(issues),
            "pages_with_issues": len(pages),
            "high_risk_issues": sum(issue["risk"] == "high" for issue in issues),
            "high_risk_pages": high_pages,
        },
        "pages": pages,
        "issues": issues,
    }
    return payload


HTML_TEMPLATE = r'''<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>OCR review — corpus v2</title>
  <style>
    :root { color-scheme: light; --ink:#20302d; --muted:#66736f; --line:#d7e1de; --panel:#fff; --bg:#f4f8f7; --accent:#187d6d; --accent-soft:#e4f3ef; --high:#b42318; --high-soft:#fff0ee; --med:#965b00; --med-soft:#fff7e6; --low:#35617b; --low-soft:#edf7fb; }
    * { box-sizing: border-box; }
    body { margin:0; background:var(--bg); color:var(--ink); font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif; }
    header { position:sticky; top:0; z-index:5; background:rgba(244,248,247,.97); border-bottom:1px solid var(--line); padding:18px clamp(16px,3vw,42px) 14px; backdrop-filter:blur(8px); }
    h1 { margin:0 0 4px; font-size:clamp(20px,3vw,30px); letter-spacing:-.02em; }
    .sub { color:var(--muted); margin-bottom:14px; }
    .notice { background:#fffdf2; border:1px solid #e7d99b; border-radius:10px; padding:9px 12px; color:#554914; max-width:1100px; }
    .toolbar { display:grid; grid-template-columns:minmax(220px,2fr) repeat(5,minmax(120px,1fr)); gap:8px; margin-top:12px; }
    input, select, button { min-height:36px; border:1px solid #c9d6d2; border-radius:8px; background:#fff; color:var(--ink); padding:7px 10px; font:inherit; }
    input:focus, select:focus, button:focus { outline:3px solid #bde6dc; outline-offset:1px; }
    button { cursor:pointer; font-weight:600; }
    button:hover { border-color:var(--accent); }
    .actions { display:flex; gap:8px; flex-wrap:wrap; margin-top:10px; }
    .primary { background:var(--accent); color:#fff; border-color:var(--accent); }
    .summary { display:flex; gap:8px; flex-wrap:wrap; margin:12px 0 0; }
    .metric { background:var(--panel); border:1px solid var(--line); border-radius:9px; padding:8px 12px; min-width:120px; }
    .metric b { display:block; font-size:19px; }
    .metric span { color:var(--muted); font-size:12px; }
    main { max-width:1300px; margin:0 auto; padding:20px clamp(12px,3vw,42px) 60px; }
    #result-note { color:var(--muted); margin:4px 0 12px; }
    .card { background:var(--panel); border:1px solid var(--line); border-left:5px solid #b8c8c3; border-radius:12px; margin:12px 0; padding:14px; box-shadow:0 1px 2px #173a3210; }
    .card.high { border-left-color:var(--high); } .card.medium { border-left-color:#d59120; } .card.low { border-left-color:#6aabc2; }
    .card.done { opacity:.74; }
    .card-head { display:flex; justify-content:space-between; align-items:flex-start; gap:10px; flex-wrap:wrap; }
    .where { font-weight:700; } .where small { color:var(--muted); font-weight:500; }
    .badges { display:flex; gap:5px; flex-wrap:wrap; justify-content:flex-end; }
    .badge { display:inline-block; border-radius:99px; padding:3px 8px; font-size:12px; font-weight:700; background:#edf1f0; color:#52615d; }
    .badge.high { background:var(--high-soft); color:var(--high); } .badge.medium { background:var(--med-soft); color:var(--med); } .badge.low { background:var(--low-soft); color:var(--low); }
    .meta { color:var(--muted); font-size:12px; margin:5px 0 10px; word-break:break-word; }
    .compare { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
    .box { border:1px solid var(--line); border-radius:9px; overflow:hidden; min-width:0; }
    .box h3 { margin:0; padding:7px 10px; font-size:12px; color:var(--muted); background:#f5f8f7; text-transform:uppercase; letter-spacing:.04em; }
    .box pre, details pre { margin:0; padding:10px; white-space:pre-wrap; overflow-wrap:anywhere; font:13px/1.48 ui-monospace,SFMono-Regular,Consolas,monospace; max-height:230px; overflow:auto; }
    .suggestion-empty { color:#8a2822; font-style:italic; }
    .reason { margin:10px 0; color:#4a5c57; } .reason code { background:#eef3f1; padding:2px 4px; border-radius:4px; }
    details { border-top:1px solid var(--line); margin-top:10px; padding-top:9px; } summary { cursor:pointer; color:var(--accent); font-weight:650; }
    .card-actions { display:flex; gap:7px; flex-wrap:wrap; align-items:center; margin-top:11px; }
    .accept { background:#e4f3ef; border-color:#a9d8ce; color:#075d50; } .reject { background:#f8f1f1; border-color:#e1c1c1; color:#8b2828; } .uncertain { background:#fff7e6; border-color:#ead092; color:#795000; }
    .status { margin-left:auto; color:var(--muted); font-size:12px; font-weight:650; }
    .pdf { text-decoration:none; display:inline-flex; align-items:center; min-height:36px; padding:7px 10px; border:1px solid #c9d6d2; border-radius:8px; color:var(--accent); font-weight:650; background:#fff; }
    .empty { text-align:center; padding:50px 12px; color:var(--muted); background:#fff; border:1px dashed var(--line); border-radius:12px; }
    .pager { display:flex; gap:8px; align-items:center; justify-content:center; margin:18px 0; } .pager span { color:var(--muted); }
    @media (max-width:900px) { .toolbar { grid-template-columns:1fr 1fr; } .toolbar input { grid-column:1/-1; } }
    @media (max-width:650px) { .compare { grid-template-columns:1fr; } .status { margin-left:0; width:100%; } }
  </style>
</head>
<body>
  <header>
    <h1>OCR review — corpus v2</h1>
    <div class="sub">Review-only · không tự sửa Markdown hay corpus production</div>
    <div class="notice">Các đề xuất của Gemini/9Router chỉ là gợi ý. Với <b>risk cao</b> (số, điều/khoản, ký hiệu pháp lý, mojibake), luôn mở PDF gốc để đối chiếu trước khi chấp nhận.</div>
    <div class="toolbar">
      <input id="search" type="search" placeholder="Tìm văn bản, nội dung OCR, trang…" aria-label="Tìm kiếm">
      <select id="doc"><option value="">Tất cả văn bản</option></select>
      <select id="folder"><option value="">Tất cả nhóm</option></select>
      <select id="type"><option value="">Tất cả loại lỗi</option></select>
      <select id="risk"><option value="">Tất cả risk</option><option value="high">Cao</option><option value="medium">Trung bình</option><option value="low">Thấp</option></select>
      <select id="status"><option value="">Tất cả trạng thái</option><option value="pending">Chưa review</option><option value="accepted">Đã chấp nhận</option><option value="rejected">Đã từ chối</option><option value="uncertain">Cần xem lại</option></select>
    </div>
    <div class="actions">
      <button id="export" class="primary">Xuất quyết định JSON</button>
      <button id="reset">Xóa toàn bộ đánh dấu trên trình duyệt</button>
    </div>
    <div class="summary">
      <div class="metric"><b id="m-total">0</b><span>Tổng issue chờ review</span></div>
      <div class="metric"><b id="m-filtered">0</b><span>Đang hiển thị</span></div>
      <div class="metric"><b id="m-pending">0</b><span>Chưa quyết định</span></div>
      <div class="metric"><b id="m-high">0</b><span>Risk cao</span></div>
      <div class="metric"><b id="m-pages">0</b><span>Trang có issue</span></div>
    </div>
  </header>
  <main>
    <div id="result-note"></div>
    <div id="list"></div>
    <div class="pager"><button id="prev">← Trang trước</button><span id="page-label"></span><button id="next">Trang sau →</button></div>
  </main>
  <script type="application/json" id="review-data">/*DATA*/</script>
  <script>
  (() => {
    const payload = JSON.parse(document.getElementById('review-data').textContent);
    const issues = payload.issues || [];
    const pages = payload.pages || {};
    // A stable queue hash keeps decisions when the HTML is regenerated, while
    // naturally separating a new review run from an older queue.
    const storageKey = 'ocr-review-decisions-v1:' + (payload.queue_hash || 'local');
    const pageSize = 30;
    const state = { search:'', doc:'', folder:'', type:'', risk:'', status:'', page:1 };
    let decisions = {};
    try { decisions = JSON.parse(localStorage.getItem(storageKey) || '{}') || {}; } catch (_) { decisions = {}; }
    const $ = id => document.getElementById(id);
    const esc = value => String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
    const save = () => { try { localStorage.setItem(storageKey, JSON.stringify(decisions)); } catch (_) {} };
    const issueStatus = id => decisions[id]?.decision || 'pending';
    const riskLabel = r => ({high:'Cao', medium:'Trung bình', low:'Thấp'}[r] || r);
    const typeLabel = t => ({layout_loss:'mất bố cục', word_break:'tách từ', garbage_token:'token rác', strange_character:'ký tự lạ', number_or_unit:'số/đơn vị', legal_marker:'ký hiệu pháp lý', mojibake:'lỗi mã hóa'}[t] || t);
    const reasonLabel = r => ({confidence_below_auto_apply_threshold:'confidence dưới ngưỡng tự động', deletion_requires_manual_review:'xóa nội dung cần người duyệt', protected_legal_field:'trường pháp lý được bảo vệ', patch_rewrites_too_much_text:'đề xuất sửa quá nhiều text', insufficient_source_support:'thiếu đối chiếu nguồn', patch_too_large_for_auto_apply:'patch quá lớn'}[r] || r);
    const fill = (id, values, labelFn) => { const select=$(id); [...new Set(values.filter(Boolean).map(String))].sort((a,b)=>a.localeCompare(b,'vi')).forEach(value => { const option=document.createElement('option'); option.value=value; option.textContent=labelFn ? labelFn(value) : value; select.appendChild(option); }); };
    fill('doc', issues.map(x=>x.doc_id)); fill('folder', issues.map(x=>x.folder), x=>x==='normative'?'Luật / văn bản chính':x==='forms_raw'?'Phụ lục / biểu mẫu':x); fill('type', issues.map(x=>x.type), typeLabel);
    ['search','doc','folder','type','risk','status'].forEach(id => $(id).addEventListener('input', () => { state[id]=$(id).value; state.page=1; render(); }));
    $('prev').addEventListener('click',()=>{ if(state.page>1){state.page--;render();window.scrollTo({top:0,behavior:'smooth'});} });
    $('next').addEventListener('click',()=>{ state.page++; render(); window.scrollTo({top:0,behavior:'smooth'}); });
    $('reset').addEventListener('click',()=>{ if(confirm('Xóa tất cả quyết định đã lưu trên trình duyệt?')){ decisions={}; save(); render(); } });
    $('export').addEventListener('click',()=>{
      const rows=Object.entries(decisions).map(([id,value])=>{ const issue=issues.find(x=>x.id===id)||{}; return {id,...issue,decision:value.decision,comment:value.comment||'',decided_at:value.decided_at}; });
      const out={schema_version:'ocr-review-decisions-v1',generated_at:new Date().toISOString(),source_review:payload.manifest,decisions:rows};
      const blob=new Blob([JSON.stringify(out,null,2)],{type:'application/json;charset=utf-8'}); const url=URL.createObjectURL(blob); const a=document.createElement('a'); a.href=url; a.download='ocr-review-decisions.json'; a.click(); setTimeout(()=>URL.revokeObjectURL(url),1000);
    });
    function filtered(){
      const q=state.search.trim().toLocaleLowerCase('vi');
      return issues.filter(x=>{
        if(state.doc && x.doc_id!==state.doc) return false; if(state.folder && x.folder!==state.folder) return false; if(state.type && x.type!==state.type) return false; if(state.risk && x.risk!==state.risk) return false; if(state.status && issueStatus(x.id)!==state.status) return false;
        if(q && ![x.doc_id,x.source_md,x.original,x.suggestion,x.context,x.reason].join(' ').toLocaleLowerCase('vi').includes(q)) return false; return true;
      }).sort((a,b)=>({high:0,medium:1,low:2}[a.risk]??3)-({high:0,medium:1,low:2}[b.risk]??3) || a.doc_id.localeCompare(b.doc_id,'vi') || a.page-b.page || a.issue_index-b.issue_index);
    }
    function decisionButton(card, issue, decision, text, cls){ const b=document.createElement('button'); b.className=cls; b.textContent=text; b.addEventListener('click',()=>{ const comment=card.querySelector('.comment')?.value||''; decisions[issue.id]={decision,comment,decided_at:new Date().toISOString()}; save(); render(); }); return b; }
    function cardFor(issue){
      const card=document.createElement('article'); const current=issueStatus(issue.id); card.className='card '+issue.risk+(current!=='pending'?' done':'');
      const page=pages[issue.page_key]||{};
      card.innerHTML=`<div class="card-head"><div class="where">${esc(issue.doc_id)} <small>· trang ${esc(issue.page)} · issue #${esc(issue.issue_index+1)}</small></div><div class="badges"><span class="badge ${issue.risk}">Risk ${esc(riskLabel(issue.risk))}</span><span class="badge">${esc(typeLabel(issue.type))}</span></div></div><div class="meta">${esc(issue.folder)} · confidence ${issue.confidence==null?'—':esc(Number(issue.confidence).toFixed(2))} · support <b>${esc(issue.source_support||'—')}</b> · <code>${esc(issue.source_md)}</code></div><div class="compare"><div class="box"><h3>OCR hiện tại</h3><pre>${esc(issue.original)||'<span class="suggestion-empty">(rỗng)</span>'}</pre></div><div class="box"><h3>Gemini đề xuất</h3><pre>${issue.suggestion?esc(issue.suggestion):'<span class="suggestion-empty">(xóa / không có đề xuất)</span>'}</pre></div></div><div class="reason">Lý do giữ lại: <code>${esc(reasonLabel(issue.reason))}</code></div><details><summary>Xem ngữ cảnh quanh issue</summary><pre>${esc(issue.context||'(không tìm thấy trong trang)')}</pre></details><details><summary>Xem toàn trang OCR (trang ${esc(issue.page)})</summary><pre>${esc(page.text||'(không đọc được trang)')}</pre></details>`;
      const actions=document.createElement('div'); actions.className='card-actions';
      if(page.pdf_href){ const a=document.createElement('a'); a.className='pdf'; a.target='_blank'; a.rel='noopener'; a.href=page.pdf_href; a.textContent='Mở PDF gốc trang '+issue.page; actions.appendChild(a); }
      actions.appendChild(decisionButton(card,issue,'accepted','✓ Chấp nhận đề xuất','accept')); actions.appendChild(decisionButton(card,issue,'rejected','✕ Giữ nguyên OCR','reject')); actions.appendChild(decisionButton(card,issue,'uncertain','? Cần đối chiếu thêm','uncertain'));
      const comment=document.createElement('input'); comment.className='comment'; comment.placeholder='Ghi chú (không bắt buộc)'; comment.value=decisions[issue.id]?.comment||''; comment.style.flex='1 1 220px'; actions.appendChild(comment);
      const status=document.createElement('span'); status.className='status'; status.textContent=current==='pending'?'Chưa review':({accepted:'Đã chấp nhận',rejected:'Đã từ chối',uncertain:'Cần xem lại'}[current]||current); actions.appendChild(status); card.appendChild(actions); return card;
    }
    function render(){
      const list=filtered(), totalPages=Math.max(1,Math.ceil(list.length/pageSize)); if(state.page>totalPages) state.page=totalPages; const start=(state.page-1)*pageSize; const visible=list.slice(start,start+pageSize); const root=$('list'); root.replaceChildren(); visible.forEach(issue=>root.appendChild(cardFor(issue))); if(!visible.length){ const e=document.createElement('div'); e.className='empty'; e.textContent='Không có issue nào khớp bộ lọc.'; root.appendChild(e); }
      const pending=issues.filter(x=>issueStatus(x.id)==='pending').length; $('m-total').textContent=issues.length; $('m-filtered').textContent=list.length; $('m-pending').textContent=pending; $('m-high').textContent=issues.filter(x=>x.risk==='high').length; $('m-pages').textContent=payload.stats?.pages_with_issues||Object.keys(pages).length; $('result-note').textContent=`Hiển thị ${visible.length} / ${list.length} issue · trang ${state.page}/${totalPages} · đã đánh dấu ${issues.length-pending}`; $('page-label').textContent=`Trang ${state.page} / ${totalPages}`; $('prev').disabled=state.page<=1; $('next').disabled=state.page>=totalPages;
    }
    render();
  })();
  </script>
</body>
</html>
'''


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--queue", type=Path, default=Path("data/laws/workspace_v2/review/final_9router/review_queue.jsonl"))
    parser.add_argument("--manifest", type=Path, default=Path("data/laws/workspace_v2/review/final_9router/review_manifest.json"))
    parser.add_argument("--output", type=Path, default=Path("data/laws/workspace_v2/review/final_9router/ocr-review.html"))
    args = parser.parse_args()
    repo_root = args.repo_root.resolve()
    queue_path = args.queue if args.queue.is_absolute() else repo_root / args.queue
    manifest_path = args.manifest if args.manifest.is_absolute() else repo_root / args.manifest
    output = args.output if args.output.is_absolute() else repo_root / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = build_payload(repo_root, queue_path, manifest_path, output.resolve())
    data_blob = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    output.write_text(HTML_TEMPLATE.replace("/*DATA*/", data_blob), encoding="utf-8", newline="\n")
    print(json.dumps({"output": str(output), "issues": len(payload["issues"]), "pages": len(payload["pages"]), "high_risk": payload["stats"]["high_risk_issues"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
