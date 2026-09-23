import argparse, concurrent.futures, json, os, re, sqlite3, time, urllib.request
from pathlib import Path

MARK = re.compile(r'(?m)^<!-- tc_page: (\d+) method: ([^>]+) -->\s*$')

def call(url, key, model, doc, page, text):
    prompt = f'''Bạn là biên tập viên OCR văn bản pháp luật Việt Nam. Làm sạch trang OCR dưới đây.
QUY TẮC BẮT BUỘC:
- Chỉ sửa lỗi OCR, mojibake, mất dấu, chữ/số nhận nhầm, ký tự rác và header/footer/watermark không thuộc nội dung.
- Giữ nguyên tuyệt đối mọi số tiền, số điều/khoản/điểm, ngày tháng, ký hiệu văn bản và giá trị bảng khi không chắc chắn.
- Không thêm, diễn giải, tóm tắt hoặc bịa nội dung.
- Giữ Markdown và ngắt đoạn dễ đọc; bảng có thể trình bày lại nhưng không đổi dữ liệu.
- Chỉ trả về nội dung đã làm sạch, không giải thích, không code fence.
Tài liệu: {doc}; trang PDF: {page}.

OCR:
{text}'''
    body=json.dumps({'model':model,'messages':[{'role':'user','content':prompt}],'temperature':0,'stream':False}).encode('utf-8')
    req=urllib.request.Request(url+'/chat/completions',data=body,headers={'Content-Type':'application/json','Authorization':'Bearer '+key})
    with urllib.request.urlopen(req,timeout=240) as r:
        raw=r.read().decode('utf-8','replace').strip()
    if not raw:
        raise ValueError('empty 9Router response')
    if raw.startswith('data:'):
        chunks=[]
        for line in raw.splitlines():
            if not line.startswith('data:') or line[5:].strip()=='[DONE]': continue
            try:
                obj=json.loads(line[5:].strip()); chunks.append(obj['choices'][0].get('delta',{}).get('content',''))
            except Exception: pass
        value=''.join(chunks).strip()
        if not value: raise ValueError('empty SSE content')
        return value
    val=json.loads(raw)
    value=val['choices'][0]['message']['content'].strip()
    if not value: raise ValueError('empty completion content')
    return value

def clean_page(url,key,model,doc,page,text):
    # Long pages are split only on paragraph boundaries; this prevents gateway
    # timeouts while preserving original order and avoids empty responses.
    chunks=[]; current=[]; size=0
    for para in re.split(r'\n\s*\n',text):
        if current and size+len(para)>7000:
            chunks.append('\n\n'.join(current)); current=[]; size=0
        current.append(para); size+=len(para)+2
    if current: chunks.append('\n\n'.join(current))
    cleaned=[]
    for index,chunk in enumerate(chunks or [text]):
        last=None
        for attempt in range(4):
            try:
                last=call(url,key,model,doc,f'{page}.{index+1}',chunk); break
            except Exception as exc:
                error=exc; time.sleep(2**attempt)
        if last is None: raise error
        cleaned.append(last)
    return '\n\n'.join(cleaned)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--input',type=Path,required=True); ap.add_argument('--output',type=Path,required=True); ap.add_argument('--base-url',default='http://127.0.0.1:20129/v1'); ap.add_argument('--model',default='ag/gemini-3.8-flash'); ap.add_argument('--workers',type=int,default=4); a=ap.parse_args()
    db=sqlite3.connect(os.path.expandvars(r'%APPDATA%\9router\db\data.sqlite')); key=db.execute('select key from apiKeys where isActive=1 limit 1').fetchone()[0]; db.close()
    jobs=[]; heads={}
    for p in a.input.rglob('*.md'):
        s=p.read_text(encoding='utf-8'); ms=list(MARK.finditer(s)); heads[p]=s[:ms[0].start()] if ms else s
        for i,m in enumerate(ms): jobs.append((p,int(m.group(1)),m.group(2),s[m.end():(ms[i+1].start() if i+1<len(ms) else len(s))].strip()))
    def run(j):
        p,page,method,text=j
        for attempt in range(3):
            try: return p,page,method,clean_page(a.base_url,key,a.model,p.stem,page,text),None
            except Exception as e: err=f'{type(e).__name__}: {e}'
        return p,page,method,text,err
    rows=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
        for future in concurrent.futures.as_completed([ex.submit(run,j) for j in jobs]): rows.append(future.result())
    for p in heads:
        dest=a.output/p.parent.name/p.name; dest.parent.mkdir(parents=True,exist_ok=True)
        parts=[heads[p].rstrip()]
        for _,page,method,text,err in sorted((r for r in rows if r[0]==p),key=lambda r:r[1]): parts += ['',f'<!-- tc_page: {page} method: {method} -->','',text]
        dest.write_text('\n'.join(parts).strip()+'\n',encoding='utf-8')
    errors=[{'doc':r[0].stem,'page':r[1],'error':r[4]} for r in rows if r[4]]
    (a.output/'clean_manifest.json').write_text(json.dumps({'pages':len(rows),'errors':errors,'production_modified':False},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'pages':len(rows),'errors':len(errors)},ensure_ascii=False))
if __name__=='__main__': main()
