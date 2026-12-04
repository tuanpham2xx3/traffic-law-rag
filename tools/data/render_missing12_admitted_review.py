"""Render all50 admitted questions, sources and reviewed negatives together."""
import html
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,write_stage
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest


def main():
    release=ROOT/'reports/train432-missing12-source-relative-v1'
    if errors:=_verify_stage_manifest(release):raise ValueError(errors)
    rows=load_jsonl(release/'new-train.jsonl');h=html.escape
    sections=[]
    for i,q in enumerate(rows,1):
        links=[]
        for pdf in q['pdf_bindings']:
            for page in q['physical_pages']:
                links.append(f'<a target="_blank" rel="noopener" href="/data/laws/unified37/v1/{h(pdf["path"])}#page={page}">PDF trang {page}</a>')
        neg=''.join(f'<details><summary>Negative {j}: {h(c["canonical_family"])}</summary><pre>{h(c["passage"])}</pre></details>' for j,c in enumerate(q['candidates'][1:],1))
        sections.append(f'<article><h2>{i}. {h(q["query"])}</h2><p class="meta">{h(q["instrument_id"])} · source-relative · TRAIN</p><p class="answer">{h(q["expected_answer"])}</p><nav>{" · ".join(links)}</nav><details><summary>Đoạn nguồn đầy đủ</summary><pre>{h(q["positive_passage"])}</pre></details>{neg}</article>')
    doc='''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>50 câu đã nhập TRAIN432</title><style>body{font:16px/1.65 system-ui,sans-serif;color:#172d38;background:#f4f7f8;max-width:1100px;margin:auto;padding:24px}article{background:white;border:1px solid #d5e0e5;border-radius:12px;padding:22px;margin:20px 0}h2{font-size:19px}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit;background:#f1f5f7;padding:16px}.answer{border-left:4px solid #218371;padding:12px}.meta{color:#526a77}a{color:#056ca8}summary{cursor:pointer}</style><h1>50 câu mới đã nhập bộ TRAIN432</h1><p>50 câu từ10 văn bản trước đó chưa có câu TRAIN. Mỗi câu có1positive và2negative được rà độc lập. Chỉ áp dụng theo bản nguồn đã khóa; không chứng nhận pháp luật hiện hành. Hai văn bản TT11/TT73 vẫn được bảo vệ.</p>'''+''.join(sections)+'</html>'
    out=ROOT/'reports/missing12-admitted50-review-v1'
    write_stage(out,{'review-info.json':dict(queries=50,release=release.name)},schema='missing12-admitted-review-v1',inputs=[release/'manifest.json',Path(__file__)],passed=True)
    (out/'review.html').write_bytes(doc.encode('utf-8'))
    print(str(out/'review.html'))


if __name__=='__main__':main()
