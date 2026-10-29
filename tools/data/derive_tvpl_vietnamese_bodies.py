"""Create a language-bound revision from immutable full-page snapshots."""
import hashlib
import json
import re
from pathlib import Path
from bs4 import BeautifulSoup
from tvpl_html_to_text import legal_html_to_text

BASE=Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1')

def main():
    output=BASE/'vietnamese-bodies-v3'
    output.mkdir(exist_ok=False)
    rows=[]
    for folder in sorted((BASE/'verified-browser-v1').iterdir()):
        if not folder.is_dir(): continue
        raw=(folder/'page.html').read_bytes()
        soup=BeautifulSoup(raw,'html.parser')
        candidates=[]
        for index,body in enumerate(soup.select('.content1')):
            # Use a collapsed string only for language identification. The
            # persisted text is serialized block-aware after selecting exactly
            # one Vietnamese legal body.
            text=body.get_text(' ',strip=True)
            if re.search(r'NGHỊ\s+ĐỊNH|THÔNG\s+TƯ',text[:1600]):
                candidates.append((index,body,text))
        if len(candidates)!=1: raise ValueError(f'{folder.name}: ambiguous Vietnamese sections {len(candidates)}')
        index,body,_=candidates[0]
        target=output/folder.name
        target.mkdir()
        html=str(body)
        text=legal_html_to_text(html)
        (target/'body.html').write_text(html,encoding='utf-8')
        (target/'body.txt').write_text(text,encoding='utf-8')
        markers=[{'anchor':a.get('name'),'data_type':a.get('data-type'),'text':a.get_text(' ',strip=True),'outer_html':str(a)} for a in body.select('a[data-type]')]
        (target/'markers.json').write_text(json.dumps(markers,ensure_ascii=False,indent=2),encoding='utf-8')
        record={'doc_id':folder.name,'parent_html_path':str(folder/'page.html'),'parent_html_sha256':hashlib.sha256(raw).hexdigest(),'selector':f'.content1 index {index} (zero-based)','language':'vi','serializer':'lxml-block-aware-v1','body_sha256':hashlib.sha256(text.encode()).hexdigest(),'body_html_sha256':hashlib.sha256(html.encode()).hexdigest(),'characters':len(text),'article_anchors':len(body.select('a[name]')),'amend_guidance_count':sum(m['data_type']=='amend-guidance' for m in markers),'admitted':False,'coverage_complete':False}
        (target/'binding.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
        rows.append(record)
    (output/'summary.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'documents':len(rows),'characters':sum(r['characters'] for r in rows),'markers':sum(r['amend_guidance_count'] for r in rows)}))

if __name__=='__main__': main()
