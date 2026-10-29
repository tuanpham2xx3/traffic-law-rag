"""Create a separate correction edition and review bundle from pinned evidence."""
import hashlib
import html
import json
import re
from pathlib import Path

BASE=Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1')
MAN=Path('reports/reranker-balanced-v1/full-source-review-input-v2/full-source-review-manifest.json')
sha=lambda b:hashlib.sha256(b).hexdigest()

def main():
    out=BASE/'correction-review-v2'
    out.mkdir(exist_ok=False)
    manifest=json.loads(MAN.read_text(encoding='utf-8'))
    findings=json.loads((BASE/'bca/numeric-source-review-v1/findings.json').read_text(encoding='utf-8'))
    edits={}
    verdicts=[]
    for row in findings:
        if row['finding_id'] in ('bca-numeric-011','bca-numeric-013'): continue
        candidates=row['exact_candidates']
        if len(candidates)!=1: raise ValueError('ambiguous correction '+row['finding_id'])
        c=candidates[0]
        if not re.fullmatch(r'\s*\d+\s*',c['exact_old']): raise ValueError('not page furniture')
        edits.setdefault(row['draft_path'],[]).append((c['span_start'],c['span_end'],'\n\n',row['finding_id']))
        verdicts.append({**row,'reviewer':'Codex','source_verdict':'page_furniture_verified_in_source_header_contact_sheet','new_text':'','manual_review_required':True})
    target=next(s for s in manifest['sources'] if s['doc_id']=='ND-184-2025-PART1')
    original=Path(target['draft_path']).read_text(encoding='utf-8')
    old='d) Thay thế cụm từ “cấp huyện” bằng cụm từ “cấp xã” tại khoản 2 Điều\nĐiều 85;'
    new='d) Thay thế cụm từ “cấp huyện” bằng cụm từ “cấp xã” tại khoản 2 Điều 54, khoản 2 Điều 55, các khoản 1, 2 và 3 Điều 56, khoản 1 Điều 60, khoản 1 Điều 85;'
    if original.count(old)!=1: raise ValueError('omission exact binding mismatch')
    pos=original.index(old)
    edits.setdefault(target['draft_path'],[]).append((pos,pos+len(old),new,'bca-numeric-011'))
    verdicts.append(json.loads((BASE/'bca/nd184-article20-source-verdict-v1.json').read_text(encoding='utf-8')))
    sources=[]
    for source in manifest['sources']:
        path=Path(source['draft_path']);raw=path.read_bytes()
        if sha(raw)!=source['draft_sha256']: raise ValueError('pinned source changed')
        text=path.read_text(encoding='utf-8');before_pages=re.findall(r'<!-- tc_page:.*?-->',text)
        changes=sorted(edits.get(str(path),[]),reverse=True)
        for start,end,replacement,_ in changes: text=text[:start]+replacement+text[end:]
        if re.findall(r'<!-- tc_page:.*?-->',text)!=before_pages: raise ValueError('page map changed')
        folder=out/'drafts'/source['doc_id'];folder.mkdir(parents=True)
        (folder/'review-draft.md').write_text(text,encoding='utf-8')
        sources.append({'doc_id':source['doc_id'],'parent_path':str(path),'parent_sha256':sha(raw),'draft_path':str(folder/'review-draft.md'),'draft_sha256':sha(text.encode()),'correction_count':len(changes),'page_count':source['page_count'],'admitted':False})
    (out/'correction-verdicts.json').write_text(json.dumps(verdicts,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'manifest.json').write_text(json.dumps({'schema':'tvpl-correction-review-v1','sources':sources,'corrections':len(verdicts),'manual_review_required':True,'admitted':False},ensure_ascii=False,indent=2),encoding='utf-8')
    cards=[]
    for folder in sorted((BASE/'vietnamese-bodies-v1').iterdir()):
        if not folder.is_dir():continue
        bindings=[s for s in sources if s['doc_id']==folder.name or s['doc_id'].startswith(folder.name+'-PART')]
        ocr='\n'.join(Path(s['draft_path']).read_text(encoding='utf-8') for s in bindings)
        web=(folder/'body.txt').read_text(encoding='utf-8')
        cards.append(f'<details><summary>{html.escape(folder.name)} — {sum(s["correction_count"] for s in bindings)} sửa đã xác minh</summary><div class="pair"><section><h3>OCR revision đề xuất</h3><pre>{html.escape(ocr)}</pre></section><section><h3>Text TVPL tiếng Việt</h3><pre>{html.escape(web)}</pre></section></div></details>')
    document='<!doctype html><meta charset="utf-8"><title>TVPL — OCR review</title><style>body{font:16px system-ui;margin:24px;background:#f7faf9;color:#18252a}details{background:white;margin:12px 0;padding:16px;border:1px solid #ccd8d5}summary{cursor:pointer;font-weight:700}.pair{display:grid;grid-template-columns:1fr 1fr;gap:20px}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:15px/1.65 system-ui;max-height:75vh;overflow:auto}@media(max-width:800px){.pair{grid-template-columns:1fr}}</style><h1>Đối chiếu OCR — TVPL</h1><p>Bản đề xuất chưa duyệt. Text TVPL được tách đúng tiếng Việt; bảng/phụ lục và hiệu lực còn cần rà. Giữ nguyên edition cũ.</p>'+''.join(cards)
    (out/'review.html').write_text(document,encoding='utf-8')
    print(json.dumps({'pdfs':len(sources),'pages':sum(s['page_count'] for s in sources),'corrections':len(verdicts),'documents':len(cards),'old_editions_unchanged':True}))

if __name__=='__main__':main()
