"""Offline lexical retrieval back-check and an honest coverage report for the pilot."""
import heapq
import html
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

from tools.data.pilot_synthetic_questions import CORPUS, ROOT, save, deterministic


def tokens(text):
    # Remove document IDs so copied source names do not inflate retrieval scores.
    text = re.sub(r'\b(?:LAW|ND|TT)-[\w-]+', ' ', text, flags=re.I)
    return re.findall(r'[^\W_]+', text.casefold())


def main():
    corpus = [json.loads(l) for l in CORPUS.read_text(encoding='utf-8').splitlines() if l.strip()]
    rows = json.loads((ROOT/'results.json').read_text(encoding='utf-8'))
    summary = json.loads((ROOT/'summary.json').read_text(encoding='utf-8'))
    for row in rows:
        row['errors'] = deterministic(row['case'], row['source'])
        review = row['review']
        row['auto_pass'] = not row['errors'] and bool(review.get('reasons')) and all(review.get(k) is True for k in ('answerable','answer_complete','facts_supported','scope_correct','style_correct'))
        row['status'] = 'silver_candidate' if row['auto_pass'] else 'quarantine'
    accepted = [r for r in rows if r['auto_pass']]
    summary.update(deterministic_pass=sum(not r['errors'] for r in rows), auto_pass=len(accepted),
                   quarantine=len(rows)-len(accepted),
                   passed_by_doc=dict(Counter(r['source']['doc_id'] for r in accepted)),
                   passed_by_kind=dict(Counter(r['source']['kind'] for r in accepted)),
                   missing_slots=[{'id':r['source']['id'],'doc_id':r['source']['doc_id'],'kind':r['source']['kind']} for r in rows if not r['auto_pass']])
    save('results.json', rows)
    save('summary.json', summary)
    cards = []
    for row in rows:
        source = row['source']
        cards.append('<details><summary>'+html.escape(source['id']+' | '+source['doc_id']+' | '+row['status'])+'</summary><pre>'+html.escape(json.dumps(row,ensure_ascii=False,indent=2))+'</pre></details>')
    (ROOT/'review.html').write_text('<!doctype html><meta charset="utf-8"><title>Synthetic pilot</title><style>body{font:16px system-ui;max-width:1100px;margin:30px auto;padding:16px}pre{white-space:pre-wrap;line-height:1.6}details{border:1px solid #aaa;padding:16px;margin:10px 0}summary{cursor:pointer}</style><h1>Silver pilot — chưa đưa vào train</h1><pre>'+html.escape(json.dumps(summary,ensure_ascii=False,indent=2))+'</pre>'+''.join(cards),encoding='utf-8')
    postings = defaultdict(list)
    lengths = []
    for i, c in enumerate(corpus):
        terms = tokens(c['text'])
        lengths.append(len(terms))
        for term, count in Counter(terms).items():
            postings[term].append((i, count))
    avg = sum(lengths)/len(lengths)
    checks = []
    for row in rows:
        scores = defaultdict(float)
        for term in set(tokens(row['case'].get('question', ''))):
            matches = postings[term]
            idf = math.log(1+(len(corpus)-len(matches)+0.5)/(len(matches)+0.5))
            for i, count in matches:
                scores[i] += idf*count*2.5/(count+1.5*(0.25+0.75*lengths[i]/avg))
        top = heapq.nlargest(50, scores, key=scores.get)
        ids = [corpus[i]['chunk_id'] for i in top]
        target = row['source']['chunk_id']
        checks.append({'id':row['source']['id'], 'source_rank_at50':ids.index(target)+1 if target in ids else None,
                       'top5': ids[:5], 'auto_pass':row['auto_pass']})
    save('lexical-backcheck.json', checks)
    hits = sum(c['source_rank_at50'] is not None for c in checks)
    boilerplate = [r['source']['id'] for r in rows if re.search('vướng mắc|chịu trách nhiệm thi hành', r['case'].get('question',''),re.I)]
    save('coverage-audit.json', {'exact_source_hit_at50':hits,'total':len(checks),
         'boilerplate_question_ids':boilerplate, 'retrieval':'offline BM25 lexical diagnostic, not production BM25/E5 benchmark',
         'semantic_duplicate_check': 'not_run', 'split_leakage_check':'not_run',
         'balance_guarantee':'Preallocated document/style slots only; accepted distribution may have holes.'})
    lines = ['# Pilot sinh câu hỏi và tự kiểm định', '',
             'Trạng thái: hoàn thành thử nghiệm; chưa đưa mẫu nào vào train hoặc Gold.', '',
             f'- Snapshot: {len(corpus)} chunks; {summary["expected_docs"]} mã tài liệu. Đây là mã tài liệu, không phải số PDF vật lý.',
             f'- Kế hoạch: {summary["planned"]} ô, mỗi mã có luật đủ điều kiện 2 ô (direct/natural_language).',
             '- TT-13-2025-BCA-P2 chỉ có biểu mẫu/phụ lục, không có ô luật đủ điều kiện.',
             f'- Sinh: {summary["generated"]}; qua deterministic: {summary["deterministic_pass"]}; qua judge: {summary["auto_pass"]}; cách ly: {summary["quarantine"]}.',
             f'- Gọi provider: {summary["provider_calls"]}; lỗi request: {summary["failed_calls"]}.',
             f'- Token provider báo: {json.dumps(summary["usage"],ensure_ascii=False)}.',
             f'- BM25 lexical tìm lại đúng source trong Top50: {hits}/{len(checks)}. Đây là diagnostic, không phải recall benchmark production.',
             f'- Câu boilerplate cần loại/giảm ở lượt sau: {boilerplate}.', '',
             '## Độ phủ sau lọc', '', '| Mã tài liệu | Đặt trước | Qua tự kiểm định |', '|---|---:|---:|']
    allocation = json.loads((ROOT/'allocation.json').read_text(encoding='utf-8'))
    for doc in allocation['expected_docs']:
        lines.append(f'| {doc} | {summary["planned_by_doc"].get(doc,0)} | {summary["passed_by_doc"].get(doc,0)} |')
    lines += ['', '## Kết luận và bước tiếp theo', '',
              'Phân bổ trước bảo đảm số slot theo văn bản, không bảo đảm chất lượng hoặc toàn bộ nội dung. Cần ma trận chủ đề × điều khoản × phương tiện/chủ thể × loại câu × độ khó trước khi mở rộng. Sau lọc phải sinh bù đúng ô còn thiếu; không hạ tiêu chí để làm đẹp số.', '',
              'Judge dùng cùng Gemini qua cuộc gọi riêng nên có tương quan lỗi; không được xem là chuyên gia pháp lý độc lập. Quote khớp và số có trong nguồn chưa chứng minh đúng quan hệ/ngữ nghĩa. BM25 tìm lại đúng chunk cũng chưa chứng minh đáp án đúng.', '',
              'Gate trước train: review ngữ nghĩa các mẫu rủi ro, kiểm tra trùng gần nghĩa và leakage với Gold, retrieval bằng cấu hình production, xác minh negative không phải positive, rồi mới cấp trạng thái train-admitted. Không có tuyên bố sạch/đúng 100%.', '',
              'Artifacts: allocation.json, author-*.json, judge-*.json, deterministic.json, results.json, summary.json, lexical-backcheck.json, coverage-audit.json, review.html.', '',
              'Lệnh: `py tools/data/pilot_synthetic_questions.py`; `py -m tools.data.report_synthetic_pilot`; `py -m unittest tests.test_synthetic_pilot_validation`.']
    (ROOT/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'lexical_source_hit_at50':hits,'total':len(checks),'boilerplate':boilerplate}))


if __name__ == '__main__':
    main()
