"""Render the admitted question revision without modifying its manifest."""
import html
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes


def main():
    source=ROOT/'reports/train382-r26-source-relative-v1'
    out=ROOT/'reports/all33-r26-admitted50-review-v1'
    if out.exists():raise ValueError('immutable_output_exists')
    rows=load_jsonl(source/'new-train.jsonl')
    parts=["<!doctype html><html lang='vi'><meta charset='utf-8'><meta name='viewport' content='width=device-width'><title>50 câu đã admission TRAIN — R26</title>",
           "<style>body{font:16px/1.65 system-ui;max-width:1100px;margin:32px auto;padding:0 18px;background:#f3f6f8;color:#172d40}article{background:white;padding:24px;border:1px solid #d4dee6;border-radius:12px;margin:18px 0}blockquote{margin:12px 0;background:#eff4f8;padding:16px;white-space:pre-wrap}small{color:#546b7b}.pass{color:#147145}a{color:#07549c}</style>",
           '<h1>50 câu đã nhận vào TRAIN — R26</h1><p>Đã rà nguồn và review độc lập positive/negative. Bộ mới: 382 câu / 1.191 cặp. Đây là dữ liệu theo nguồn đã khóa; chưa huấn luyện model mới. Negative khác chủ đề, chưa phải hard negative.</p>']
    for q in rows:
        links=[]
        for pdf in q['pdf_bindings']:
            for page in q['physical_pages']:
                link='/data/laws/unified37/v1/'+pdf['path']+'#page='+str(page)
                links.append("<a target='_blank' href='"+html.escape(link,quote=True)+"'>PDF trang "+str(page)+"</a>")
        part='<article><small>'+html.escape(q['id']+' · '+q['canonical_family'])+'</small><h2>'+html.escape(q['query'])+'</h2><p>'+html.escape(q['expected_answer'])+'</p><p class="pass">PASS admission · positive và 2 negative có review độc lập</p><p>'+' · '.join(links)+'</p><details><summary>Dẫn chứng positive</summary><blockquote>'+html.escape(q['positive_passage'])+'</blockquote></details>'
        for c in q['candidates']:
            if c['label']=='negative':part+='<details><summary>Negative — '+html.escape(c['canonical_family'])+'</summary><blockquote>'+html.escape(c['passage'])+'</blockquote></details>'
        parts.append(part+'</article>')
    parts.append('</html>');out.mkdir(parents=True)
    data='\n'.join(parts).encode('utf-8');(out/'review.html').write_bytes(data)
    manifest={'review_html_sha256':sha_bytes(data),'admitted_train_sha256':sha_bytes((source/'new-train.jsonl').read_bytes()),
              'input_admission_manifest_sha256':sha_bytes((source/'manifest.json').read_bytes()),'questions':len(rows)}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(str(out/'review.html'))


if __name__=='__main__':main()
