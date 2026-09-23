import json, re
from collections import Counter
from pathlib import Path

MARK = re.compile(r'(?m)^<!-- tc_page: (\d+) method: [^>]+ -->\s*$')
NUM = re.compile(r'(?<!\w)\d[\d.,/%-]*(?!\w)')

def pages(path):
    text=path.read_text(encoding='utf-8'); ms=list(MARK.finditer(text)); out={}
    for i,m in enumerate(ms): out[int(m.group(1))]=text[m.end():(ms[i+1].start() if i+1<len(ms) else len(text))]
    return out

src=Path('data/laws/workspace_v2/review/fee_full_9router/human_applied/documents/normative')
dst=Path('data/laws/workspace_v2/review/fee_full_9router/gemini_cleaned_v2/normative')
out=Path('data/laws/workspace_v2/review/fee_full_9router/gemini_cleaned_v2/numeric_risk_queue.jsonl')
rows=[]
for clean in sorted(dst.glob('*.md')):
    original=src/clean.name
    if not original.exists(): continue
    a,b=pages(original),pages(clean)
    for page in sorted(set(a)|set(b)):
        before=Counter(NUM.findall(a.get(page,''))); after=Counter(NUM.findall(b.get(page,'')))
        if before==after: continue
        removed=list((before-after).elements()); added=list((after-before).elements())
        rows.append({'source_md':str(clean).replace('\\','/'),'doc_id':clean.stem,'page':page,'issue_index':0,'type':'number_or_unit','original':'Số/đơn vị trước clean: '+(', '.join(removed) or '(không có)'),'suggestion':'Số/đơn vị sau clean: '+(', '.join(added) or '(không có)'),'confidence':0.0,'source_support':'pdf_required','reason':'Gemini đã làm thay đổi tập số/đơn vị trên trang; cần đối chiếu PDF gốc.'})
out.write_text(''.join(json.dumps(r,ensure_ascii=False)+ '\n' for r in rows),encoding='utf-8')
print(json.dumps({'risk_pages':len(rows),'queue':str(out)},ensure_ascii=False))
