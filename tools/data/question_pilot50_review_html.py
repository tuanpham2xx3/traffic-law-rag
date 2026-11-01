"""Create a compact read-only question/source/label review for the pilot."""
import hashlib
import html
import json
from pathlib import Path


def build(root=Path("reports/unified37-question-pilot50-v1"), filename="review.html"):
    out = root / filename
    if out.exists():
        raise FileExistsError("review_revision_exists")
    rows = []
    paths = [root / "batch01/questions.jsonl", root / "batch02-v2/questions.jsonl"]
    for path in paths:
        for line in path.read_text(encoding="utf-8").splitlines():
            q = json.loads(line)
            facts = "".join("<li>" + html.escape(f["text"]) + "</li>" for f in q["required_facts"])
            passages = []
            for c in q["candidates"]:
                label = {"positive": "Hỗ trợ đáp án", "negative": "Không hỗ trợ đáp án", "partial": "Hỗ trợ một phần"}.get(c["label"], "Chưa có nhãn")
                passage = c["passage"].replace("\r\n", "\n").replace("\r", "\n")
                passages.append(f'<details><summary>{label} · {html.escape(c["chunk_id"])} · trang{c.get("page_start")}</summary><pre>{html.escape(passage)}</pre><p>{html.escape(c.get("review_reason", c.get("label_reason", "")))}</p></details>')
            rows.append(f'<article><small>{html.escape(q["id"])} · {html.escape(q["topic"])}</small><h2>{html.escape(q["query"])}</h2><ul>{facts}</ul>{"".join(passages)}</article>')
    body = '<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Pilot50 câu hỏi</title><style>body{font:17px system-ui;background:#f4f7fa;color:#173047;max-width:1050px;margin:auto;padding:20px}article{background:white;border:1px solid #d7e0e7;border-radius:12px;padding:24px;margin:20px 0}h2{font-size:20px}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:15px system-ui;line-height:1.7}summary{cursor:pointer;padding:10px}li{line-height:1.7}</style><h1>Pilot50 câu hỏi theo nguồn đã khóa</h1><p>Hai lô25; xem câu hỏi, facts và từng đoạn đã gán nhãn. Đây là draft đã kiểm nguồn/nhãn, chưa phải model đã train hay chứng nhận pháp luật hiện hành.</p><input aria-label="Lọc câu hỏi" placeholder="Lọc câu hỏi, chủ đề…" style="width:95%;padding:12px" oninput="const t=this.value.toLocaleLowerCase();for(const a of document.querySelectorAll(\'article\'))a.hidden=!a.textContent.toLocaleLowerCase().includes(t)">' + "".join(rows) + "</html>"
    out.write_text(body, encoding="utf-8", newline="\n")
    return {"questions": len(rows), "path": str(out), "sha256": hashlib.sha256(out.read_bytes()).hexdigest()}


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=True))
