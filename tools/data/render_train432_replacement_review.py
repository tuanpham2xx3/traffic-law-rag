"""Render a static, offline review page for the 14 replacement drafts."""
from __future__ import annotations

import html
import json
from pathlib import Path

from tools.data.all33_answer_units import ROOT

OUT = ROOT / "reports/train432-ready-to-train-v1/03-replacement-questions"


def render(output_dir: Path = OUT) -> Path:
    questions = [json.loads(line) for line in (output_dir / "questions.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    cards = []
    for q in questions:
        ev = q["positive_evidence"][0]
        cite = ev["citation"]
        cards.append(f'''<article class="card" data-id="{html.escape(q['id'])}">
<header><strong>{html.escape(q['id'])}</strong><span>{html.escape(q['split'])} · thay {html.escape(q['displaces_query_id'])}</span></header>
<h2>Câu hỏi</h2><p>{html.escape(q['query'])}</p>
<h2>Đáp án dự kiến</h2><p>{html.escape(q['expected_answer'])}</p>
<h2>Facts cần đáp ứng</h2><ul>{''.join('<li>'+html.escape(x)+'</li>' for x in q['required_facts'])}</ul>
<h2>Evidence trong văn bản</h2><blockquote>{html.escape(ev['quote'])}</blockquote>
<p class="citation">{html.escape(str(cite['source_edition']))} · Điều {html.escape(str(cite['article']))}, khoản {html.escape(str(cite['clause']))}, trang PDF {cite['official_pdf_page']} · <a target="_blank" rel="noopener" href="{html.escape(cite['official_pdf_page_url'], quote=True)}">Mở PDF đúng trang</a></p>
<label>Quyết định reviewer <select class="decision"><option value="">Chưa review</option><option value="PASS">PASS</option><option value="HOLD">HOLD</option></select></label>
<label>Lý do / ghi chú <textarea class="note" rows="2"></textarea></label>
</article>''')
    document = '''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>TRAIN432 · review 14 câu thay thế</title>
<style>
body{font:16px/1.55 system-ui,Segoe UI,sans-serif;max-width:1050px;margin:24px auto;padding:0 18px;color:#172b3a;background:#f4f8f8}h1{font-size:26px}.notice{background:#fff5d9;border:1px solid #e6c66a;padding:14px;border-radius:10px}.card{background:#fff;border:1px solid #cfdddd;border-radius:12px;padding:18px;margin:18px 0}.card header{display:flex;justify-content:space-between;border-bottom:1px solid #e1eaea;padding-bottom:8px}.card h2{font-size:16px;margin:16px 0 4px}blockquote{white-space:pre-wrap;background:#f3f7f7;padding:12px;border-left:4px solid #73afa4;margin:8px 0}.citation{font-size:14px;color:#506879}label{display:block;margin-top:12px}select,textarea{display:block;width:100%;box-sizing:border-box;padding:9px;border:1px solid #aabbbb;border-radius:7px;font:inherit}button{padding:10px 16px;border:0;border-radius:8px;background:#19796d;color:white;font-weight:650;cursor:pointer}#status{margin-left:12px}
</style><body><h1>TRAIN432 · Review 14 câu thay thế</h1>
<div class="notice"><b>Phạm vi:</b> review source-relative cho đúng phiên bản văn bản ghi trên từng câu; không chứng nhận pháp luật hiện hành. Hãy kiểm tra câu hỏi, đáp án, fact, trích đoạn và PDF/trang. Nút tải tạo receipt để reviewer ký xác nhận; trang này không tự ghi PASS vào corpus.</div>
<p><button id="export">Tải review-decisions.json</button><span id="status"></span></p>
''' + "\n".join(cards) + '''<script>
document.getElementById('export').onclick=()=>{const decisions=[...document.querySelectorAll('.card')].map(c=>({question_id:c.dataset.id,decision:c.querySelector('.decision').value||'PENDING',reason:c.querySelector('.note').value.trim(),reviewer:'',reviewed_at:new Date().toISOString()}));const blob=new Blob([JSON.stringify({schema:'train432-independent-question-review-v1',decisions},null,2)],{type:'application/json'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='review-decisions.json';a.click();URL.revokeObjectURL(a.href);document.getElementById('status').textContent='Đã tải receipt; cần reviewer điền danh tính trước khi nộp.'};
</script></body></html>'''
    path = output_dir / "review.html"
    path.write_text(document, encoding="utf-8")
    return path


if __name__ == "__main__":
    print(render())
