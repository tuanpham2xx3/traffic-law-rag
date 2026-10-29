"""Article-scoped comparison with TVPL as the user's reference text."""
import difflib
import hashlib
import html
import json
import re
import unicodedata
from pathlib import Path
from bs4 import BeautifulSoup
from tvpl_html_to_text import legal_html_to_text

BASE=Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1')
MAN=Path('reports/reranker-balanced-v1/full-source-review-input-v2/full-source-review-manifest.json')
sha=lambda s:hashlib.sha256(s.encode()).hexdigest()

def orthographic_key(text):
    text=unicodedata.normalize('NFC',text).casefold()
    for plain,marked in [('o','àáảãạ'),('o','èéẻẽẹ'),('u','ỳýỷỹỵ')]:
        base={'o':'a','u':'y'}[plain] if marked.startswith(('à','ỳ')) else 'e'
        for char in marked:
            tone=unicodedata.normalize('NFD',char)[1:]
            first=unicodedata.normalize('NFC',plain+tone)
            text=text.replace(first+base,plain+char)
    return ''.join(text.split())

def classify_difference(before,after):
    if before and after and orthographic_key(before)==orthographic_key(after):
        return 'equivalent_spacing_or_tone_placement'
    # Only cosmetic punctuation: retain numbers, operators, units and negation.
    if re.fullmatch(r'[\s.‥…“”"\'‘’]*',before+after):
        return 'cosmetic_punctuation'
    return 'needs_review'

def tokens(s):
    s=re.sub(r'<!--.*?-->',' ',s,flags=re.S)
    s=re.sub(r'[#*`|\\]',' ',s)
    return re.findall(r'\w+|[^\w\s]',unicodedata.normalize('NFC',s))

def trim(s):
    return re.split(r'\bNơi\s+nhận\s*:|\bPHỤ\s+LỤC\b|\bBIỂU\s+MỨC\s+THU\b',s,maxsplit=1,flags=re.I)[0]

def main():
    out=BASE/'all-document-comparison-v4';out.mkdir(exist_ok=False)
    manifest=json.loads(MAN.read_text(encoding='utf-8'))
    records=[];cards=[]
    for folder in sorted((BASE/'vietnamese-bodies-v3').iterdir()):
        if not folder.is_dir():continue
        doc=folder.name;soup=BeautifulSoup((folder/'body.html').read_text(encoding='utf-8'),'html.parser')
        anchors=[a for a in soup.select('a[name]') if re.fullmatch(r'dieu_\d+',a.get('name',''))]
        for a in anchors:a.insert_before('\n@@ARTICLE:'+a['name']+'@@\n')
        parts=re.split(r'@@ARTICLE:(dieu_\d+)@@',legal_html_to_text(str(soup)))
        web={parts[i]:parts[i+1] for i in range(1,len(parts),2)}
        if anchors:web[anchors[-1]['name']]=trim(web[anchors[-1]['name']])
        ocr={};bindings=[]
        for src in manifest['sources']:
            if src['doc_id']!=doc and not src['doc_id'].startswith(doc+'-PART'):continue
            path=Path(src['draft_path']);raw=path.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=src['draft_sha256']:raise ValueError('pin mismatch')
            bindings.append({k:src[k] for k in ('doc_id','draft_path','draft_sha256','source_pdf','source_sha256')})
            text=path.read_text(encoding='utf-8')
            matches=list(re.finditer(r'(?m)^\s*(?:#{1,6}\s*|\*\*)?Điều\s+(\d+)\s*[.:]',text))
            for i,m in enumerate(matches):
                piece=text[m.start():matches[i+1].start() if i+1<len(matches) else len(text)]
                if i==len(matches)-1:piece=trim(piece)
                pages=re.findall(r'tc_page:\s*(\d+)',text[:m.start()])
                ocr.setdefault('dieu_'+m.group(1),[]).append({'text':piece,'pdf':src['source_pdf'],'page':int(pages[-1]) if pages else 1,'doc_id':src['doc_id']})
        rows=[];articlecards=[]
        for anchor,w in web.items():
            wt=tokens(w);candidates=ocr.get(anchor,[])
            if not candidates:
                rows.append({'anchor':anchor,'status':'missing_ocr_article'});continue
            ranked=[(difflib.SequenceMatcher(None,tokens(c['text']),wt,autojunk=True).ratio(),c) for c in candidates]
            score,c=max(ranked,key=lambda v:v[0]);ot=tokens(c['text'])
            matcher=difflib.SequenceMatcher(None,ot,wt,autojunk=True)
            diffs=[]
            for op,a,b,x,y in matcher.get_opcodes():
                if op=='equal':continue
                before=' '.join(ot[a:b]);after=' '.join(wt[x:y])
                diffs.append({'operation':op,'ocr':before,'tvpl':after,'classification':classify_difference(before,after),'numeric':bool(re.search(r'\d',before+after)),'ocr_context':' '.join(ot[max(0,a-10):min(len(ot),b+10)]),'tvpl_context':' '.join(wt[max(0,x-10):min(len(wt),y+10)])})
            row={'anchor':anchor,'ocr_doc_id':c['doc_id'],'physical_page_start':c['page'],'web_sha256':sha(w),'ocr_sha256':sha(c['text']),'similarity_diagnostic_only':round(score,5),'diff_count':len(diffs),'differences':diffs,'status':'exact_normalized_match' if not diffs else 'needs_review','reference':'TVPL Vietnamese original-edition candidate; edition equivalence not certified'}
            rows.append(row)
            heading=html.escape(anchor.replace('dieu_','Điều '))
            meaningful=[d for d in diffs if d['classification']=='needs_review']
            row['review_difference_count']=len(meaningful)
            row['automatic_equivalence_count']=len(diffs)-len(meaningful)
            diffhtml=''.join('<tr><td>'+html.escape(d['ocr'])+'</td><td>'+html.escape(d['tvpl'])+'</td></tr>' for d in meaningful)
            if meaningful:
                articlecards.append(f'<details><summary>{heading} — {len(meaningful)} mục cần rà; đã lọc {len(diffs)-len(meaningful)} khác biệt hình thức</summary><p>PDF bắt đầu trang {c["page"]}; {html.escape(c["doc_id"])}</p><table><tr><th>OCR</th><th>TVPL</th></tr>{diffhtml}</table><div class="pair"><pre>{html.escape(c["text"])}</pre><pre>{html.escape(w)}</pre></div></details>')
        record={'doc_id':doc,'bindings':bindings,'web_article_count':len(web),'aligned_articles':sum('ocr_doc_id'in r for r in rows),'exact_articles':sum(r['status']=='exact_normalized_match' for r in rows),'difference_count':sum(r.get('diff_count',0) for r in rows),'articles':rows,'semantic_approved':False,'admitted':False}
        (out/(doc+'.json')).write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8');records.append(record)
        cards.append('<details><summary>'+html.escape(doc)+f' — {len(articlecards)} Điều còn cần rà</summary>'+''.join(articlecards)+'</details>')
    summary={'documents':len(records),'articles':sum(r['web_article_count'] for r in records),'aligned_articles':sum(r['aligned_articles'] for r in records),'exact_normalized_articles':sum(r['exact_articles'] for r in records),'difference_spans':sum(r['difference_count'] for r in records),'semantic_approved':False,'admitted':False,'sources':[{k:r[k] for k in ('doc_id','web_article_count','aligned_articles','exact_articles','difference_count')} for r in records]}
    summary['automatic_equivalence_spans']=sum(a.get('automatic_equivalence_count',0) for r in records for a in r['articles'])
    summary['review_difference_spans']=sum(a.get('review_difference_count',0) for r in records for a in r['articles'])
    (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'review.html').write_text('<!doctype html><meta charset="utf-8"><title>OCR vs TVPL</title><style>body{font:16px system-ui;margin:24px;color:#172f32;background:#f5f8f8}details{padding:12px;margin:10px 0;border:1px solid #cbd8d7;background:white}summary{cursor:pointer;font-weight:650}table{width:100%;border-collapse:collapse}td,th{border:1px solid #ccd;padding:8px;white-space:pre-wrap;overflow-wrap:anywhere}.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px}pre{white-space:pre-wrap;font:14px/1.6 system-ui;max-height:65vh;overflow:auto}@media(max-width:800px){.pair{grid-template-columns:1fr}}</style><h1>Đối chiếu OCR với TVPL</h1><p>TVPL là bản tham chiếu theo yêu cầu. Chênh lệch tự động cần duyệt: có thể do OCR, bảng hoặc khác phiên bản. Bản gốc giữ nguyên.</p>'+''.join(cards),encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k!='sources'}))

if __name__=='__main__':main()
